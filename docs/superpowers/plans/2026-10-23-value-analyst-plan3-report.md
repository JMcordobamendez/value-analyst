# value-analyst — Plan 3: la nota comprobada y el informe en PDF (`render-note`, `check-note`, instantáneas web, `render-pdf`, `check-pdf`; vía SEC)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar hechas, deterministas y sin red al leer, las piezas que separan unas tablas del motor de un informe entregable: `valor render-note` (las referencias `{{valor:…}}` de una nota se vuelven cifras del motor con su marca y un ancla invisible), `valor check-note` (cada número de la nota es del motor, está citado, está marcado como externo o no necesita fuente; todo lo demás falla), `valor snapshot` (la fuente web que una nota puede citar), la lista de overrides en vigor como tabla del motor (la Ficha) y el informe en PDF (`valor render-pdf` y `valor check-pdf`, con WeasyPrint según `docs/decisions/0004-weasyprint.md`). Además cierra los siete pendientes que la revisión final del Plan 2 dejó apuntados para este plan.

**Architecture:** Sobre el paquete `valor` de los Planes 1 y 2. El motor escribe, junto a la nota, un **fichero de corrida** (`<nota>.json`, `report-tables --run`) con lo que dijo en esa corrida: las tablas tal cual, cada cifra que una frase puede citar con su año, los documentos guardados con el hash de su texto y las instantáneas web. Los cuatro comandos nuevos leen solo ese fichero y la nota (comandos «de ficheros»: sin almacén y sin el User-Agent de la SEC), así que una nota se comprueba contra las cifras con que se escribió aunque el almacén haya cambiado después. `notes` renderiza, `tokens` y `notecheck` clasifican los números, `citations` verifica las citas literales, `snapshots` guarda las páginas web, `pdfreport` maqueta (HTML con hoja de estilos fija, impreso con WeasyPrint y tipografía empaquetada), `pdfmap` lee el PDF (PyMuPDF) y `pdfcheck` lo juzga. El hash de la nota comprobada viaja dentro del PDF, y `check-pdf` vuelve a leer los números de la página con el tokenizador de `check-note` y los compara con los que `check-note` contó que se imprimen: el PDF no puede llevar un número que las comprobaciones no vieran, ni aunque `check-note` y la impresora lean la nota de forma distinta. Para que ninguna tabla se parta entre páginas, el motor parte las que no caben (`report.paged`) y el maquetador pone las anchas en páginas apaisadas.

**Tech Stack:** el de los Planes 1 y 2 (Python >= 3.11, `httpx`, `lxml`, SQLite, `pytest`, `ruff`) más tres dependencias de ejecución nuevas, todas en la Task 12 o la 14: `weasyprint>=70,<71`, `pymupdf>=2,<3` (hasta ahora solo en el extra `spikes`) y `markdown-it-py>=3`; y la tipografía DejaVu Sans 2.37, empaquetada en `src/valor/data/fonts/`. WeasyPrint necesita Pango en la máquina.

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (secciones «Note check», «PDF report», plantilla y marcas, «Interfaces» y «Testing»). **Base:** `main` en `3cb11d2`, con los Planes 1 y 2 fusionados (2382 pruebas con `VALOR_REQUIRE_GOLDEN=1`). Este plan parte de ese código; donde su texto queda desfasado lo dice la sección «Estado tras el Plan 2».

**Lo que este plan no hace.** No planifica la skill ni la investigación cualitativa ni el interrogatorio (Plan 4): solo deja los comandos que la skill llama, con las interfaces de la spec. Tampoco la revisión visual del PDF (es de la skill: renderiza cada página a PNG y la mira), ni nada de IFRS/ESEF (Plan 5), ni el módulo de Hermes. «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Cómo se ha comprobado este plan.** Cada tarea se **reejecutó tal como está escrita** sobre una copia limpia del código que dejan las anteriores: se aplicaron los pasos «Fichero…», «sustituye… por…» y «añade al final…» con un programa, se corrieron las pruebas de la tarea (los pasos «que fallan» fallan por la razón que dice el texto y los demás pasan), `ruff check` salió limpio, y el árbol resultante se comparó fichero a fichero con el que se había usado para redactar. Con el texto ya ensamblado se repitió de punta a punta: las diecisiete tareas aplicadas en orden con el mismo programa sobre una copia limpia de `main` (`3cb11d2`) dieron un árbol idéntico (salvo el orden de las filas de `tools/mutations.toml`, que son las mismas), `ruff` limpio y la suite completa en verde con `VALOR_REQUIRE_GOLDEN=1` (2837 pruebas). Después se corrió `tools/mutate.py` con las filas de la tarea: **ninguna sobrevive**, y las pocas que mueren por una excepción y no por una aserción (lo que la Task 1 permite ver) están nombradas en el paso de mutaciones de su tarea, con la razón. Lo único que no se demostró aquí: (a) la suite en otra máquina (la medida de páginas depende de que DejaVu Sans sea la 2.37, y la Task 14 lo comprueba con `sha256sum` antes de seguir) y (b) una versión de WeasyPrint distinta de la 70.x. Quien obtenga otra cifra no la da por buena ni toca el código para que coincida: lee el hallazgo. El plan se ha enmendado dos veces tras otras tantas revisiones ciegas; lo que encontraron (un comentario que se cierra donde `check-note` no lo cierra, una raya sin espacios en una cita, una clave larga que se sale de la página, un nombre pegado a una cifra) tiene cada uno su prueba, que falla sin el arreglo, y su fila de mutación. La segunda enmienda añadió además una segunda puerta para los números en `check-pdf`, que se vio fallar contra una `check-note` ciega a propósito y se probó contra los PDF de las cuatro empresas doradas (de ahí que una celda solo pueda partir palabras largas sin cifras, Task 14).

**Cómo se cuentan las pruebas.** La base es **2382**: `VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider` sobre `main` (`3cb11d2`). Los pasos que corren la suite entera dicen «ningún `failed`» y no una cifra, porque el número cambia con cada tarea que se inserte o se reordene; el recuento final del plan, tras la Task 17, es 2837 (suma de los `def test_` nuevos y las filas de `parametrize`; lo que un paso «sustituye» suma 0).

**Pasos solo del controlador.** Ninguno. Este plan no necesita red: los datos dorados (Apple, Coca-Cola, Walmart y Micron) ya están congelados en `tests/golden/` desde el Plan 2, y las páginas web de las pruebas son texto escrito dentro de las propias pruebas y sembrado en la caché. El implementador **no usa la red y no abre `~/.config/valor/config.toml`**.

> **Paralelismo.** Cada tarea dice al principio de sus «Files» qué ficheros toca. Las que no comparten ficheros pueden ir en árboles de trabajo separados; **todas añaden filas al final de `tools/mutations.toml`**, que se une a mano (solo añade) y se vuelve a validar tras unir. El mapa está en «File Structure».

## Prerrequisitos (los pone una persona, no el plan)

1. **Planes 1 y 2 ejecutados y fusionados** (`main` en `3cb11d2`), con las decisiones `0001` a `0006` escritas. La nueva es la `0007`.
2. **Pango y la tipografía en la máquina** para imprimir PDF: WeasyPrint necesita `libpango-1.0-0` (en Debian/Ubuntu, `libpango-1.0-0` y `libpangoft2-1.0-0`) y, para copiar la letra empaquetada en la Task 14, el paquete `fonts-dejavu-core` (2.37). Sin `libharfbuzz-subset0` WeasyPrint avisa «Using fontTools instead of HarfBuzz-Subset»: es inofensivo.
3. **Reinstalar el paquete** tras las tareas 12 y 14, que cambian `pyproject.toml`: `.venv/bin/pip install -q -e ".[dev]"` (los pasos lo dicen). `spikes` queda como un extra vacío para no romper el comando de instalación del Plan 1.
4. **Ninguna tarea abre `~/.config/valor/config.toml` ni usa la red.** Los comandos de ficheros no necesitan el User-Agent de la SEC; las pruebas de la Task 12 siembran la caché del motor con `seed_cache`.

## Global Constraints

Todas las tareas las cumplen implícitamente; las de los Planes 1 y 2 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, nada rellena un hueco con una estimación, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` sin aprobación y visible, la clave de cotizaciones y el User-Agent de la SEC no salen en ningún mensaje, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Este plan añade, con las palabras de la spec:

- **Las cuatro comprobaciones de la nota, sin red:** `check-note` «extracts every numeric token from the note, normalises Spanish formatting (decimal comma, thousands separator, %, M, mm, bn), and classifies each one». Las reglas, por orden:
  1. «inside an engine-rendered table: the table must match what `report-tables` produced for this run, byte for byte»;
  2. «produced by `render-note` from a `{{valor:…}}` reference — the render leaves an invisible anchor with (line, year), and the value must match that engine value within the rounding of the digits shown, so a right number for the wrong line or year fails; a number in prose without such an anchor falls to rule 6»;
  3. «inside a quotation with a `[cita: …]`: the quoted string must occur in the cited document's or web snapshot's stored text within the cited page or section»;
  4. «marked `[externa, no verificada: …]`: allowed and counted»;
  5. «dates, page numbers and the template's fixed numbers: allowed by pattern; a year is only a bare four-digit integer between 1990 and 2100 with no separator or unit ("2.050 M€" or "1.998" are not years)»;
  6. «anything else: **fails**, with the token and its line».
- **El resultado de `check-note` se guarda junto a la nota** y cuenta solo cuando se ha visto rechazar: cada regla tiene una prueba con una nota sembrada de error que falla y la versión arreglada que pasa.
- **El PDF sale solo de la nota final comprobada:** «`check-pdf` verifies that the note's hash is the one recorded in `check.json`, so the PDF cannot carry a number the checks did not see».
- **Maquetación fija:** A4, tipografía incrustada, número de página, compañía y fecha en el pie, la leyenda de las marcas en la página del resumen; hoja de estilos fija; WeasyPrint.
- **El resumen** es «at most two pages», la sección «Resumen», la primera de la nota; «if it does not fit in two pages, the summary is shortened, never the font. The full report starts on a new page after it».
- **Ninguna tabla se parte entre páginas.** «Every table carries `break-inside: avoid` and its caption and header travel with it. The 10-year tables (label column + 10 years) go on landscape pages. A table that cannot fit one page even in landscape is split by the engine, not by pagination, at fixed accounting boundaries […], each part a complete table with its own caption, header, units and marks.»
- **`check-pdf` es determinista (PyMuPDF) y comprueba:** cada tabla, hallada por un ancla invisible, «begins and ends on the same page; pages 1–2 hold the whole summary and nothing else (the report starts on a fresh page); no text outside the margins; no blank page; no heading as the last line of a page; fonts embedded; page count and the table → page map saved in `<report>.pdfcheck.json`. Any failure blocks delivery.»
- **Se comparan mapas de páginas, nunca los bytes del PDF** (llevan fecha de creación; decisión 0004).
- **Los comandos de ficheros** (`render-note`, `check-note`, `snapshot`, `render-pdf`, `check-pdf`) no abren el almacén ni exigen el User-Agent de la SEC. Los errores son JSON por stdout con la forma que ya usa `cli` (`{"error": <código>, "message": …}` más campos propios) y códigos estables; la salida es 1 si hay hallazgos.
- **El PDF entregado es `<Empresa> (<TICKER>) <AAAA-MM-DD>.pdf` junto a la nota**; el comando lo escribe al lado de la nota con ese nombre.
- **Una cifra del motor tecleada a mano falla aunque sea correcta:** la cifra tiene que venir de una referencia o de una tabla pegada sin cambios.
- **Nada que `check-note` no vio llega al PDF, y si llegara, `check-pdf` lo ve:** ni un número tecleado o inventado (también el que se cuela pegado a letras o a una marca de pie, o dentro de un comentario que la impresora cierra donde `check-note` no lo cierra), ni una cita sin comprobar, ni una imagen o una entidad que escribe cifras sin que nadie las lea, ni una corrida que no es la que se comprobó, ni un juicio (override) que las cifras llevan y la Ficha calla. Cada una de esas puertas tiene su prueba y su fila de mutación. Y hay una segunda puerta que no depende de la primera: `check-pdf` lee el texto del PDF y falla (`pdf_number_unowned`) con cualquier número que la nota no muestra, tantas veces como lo muestra, según lo que `check-note` contó a partir de la nota y de la corrida (nunca del PDF); sus pruebas dejan ciego a `check-note` a propósito y comprueban que el PDF se rechaza igual.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas en su cabecera; estas son las que cambian algo que el lector podría dar por hecho.

1. **El fichero de la corrida lo crea `report-tables --run <nota>.json` (Task 9).** La spec fija `run.json` como argumento de cuatro comandos pero no dice quién lo escribe. Un fichero de otra empresa no se pisa; las instantáneas ya registradas sobreviven a una corrida nueva.
2. **Las referencias llevan espacio de nombres** (`line.revenue`, `metric.roce`, `avg.roce.last5`, `market.per`, `latest.ltm.revenue`…) y se acepta el nombre sin espacio cuando es único (Task 9). La spec escribe `{{valor:<line_or_metric>:<FY>}}`, pero una línea y una métrica pueden llamarse igual (`eps_diluted`). Citar una cifra sin valor es un error (`reference_without_value`), no un «—» en la prosa.
3. **La ancla es un comentario HTML alrededor del texto** (`<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->`), en una sola línea. `render-note` escribe la nota en su sitio, de forma atómica, todo o nada, y volver a ejecutarlo refresca el texto de cada ancla (Task 10).
4. **Un número del motor tecleado a mano falla aunque coincida** (Task 11), y los números de la plantilla son una lista corta y explícita (`tokens.TEMPLATE_NUMBERS`), no un patrón abierto: cada patrón libera el número que nombra y nada más de su frase. Un número pegado a letras (`12B`, `30bps`) sigue siendo un número. La regla 4 exige la URL del marcador `[externa, no verificada: <URL>]`; el nivel 3-4 de la fuente que pide la spec **no se comprueba** (lo da `snapshot`, y la skill decide).
5. **`valor snapshot` no está en la lista de interfaces de la spec y se añade (Task 12).** La spec manda guardar toda fuente web citada «en la corrida» pero no nombra el comando. Id `web-<12 hex>` del SHA-256; texto de un PDF página a página con `\f`; un texto de menos de 200 caracteres no es citable (`snapshot_not_storable`); el User-Agent de la web **no** es el de la SEC.
6. **Una cita textual es `«texto» [cita: <documento>, <lugar>]` (Task 13).** La spec no define cómo se delimita lo citado ni cómo es el localizador web. Cinco palabras o más entre comillas sin su `[cita: …]` fallan.
7. **El motor parte las tablas que no caben, con un presupuesto de líneas (`BLOCK_BUDGET = 40`) medido contra WeasyPrint (Task 8).** La decisión 0004 decía que lo haría el renderizador; la spec manda («by the engine, not by pagination») y gana la spec. Una página apaisada a 7 pt admite 43 líneas de tabla: el 40 deja tres de margen.
8. **El resumen es la primera sección «Resumen» de la nota (Task 14).** La spec dice «pages 1–2» pero no cómo se reconoce. Sin él, `note_without_summary`; con la nota vacía, `empty_note` (que `check-note` ya habría rechazado); sin nada tras el resumen, `note_without_report`.
9. **Una tabla de 8 columnas o más va apaisada, a 7 pt; las demás, en vertical a 8 pt (Task 14).** «The 10-year tables go on landscape pages» no dice cuánto es ancho. Los encabezados que cierran un trozo de prosa se van con la tabla ancha que sigue.
10. **El hash de la nota viaja en las palabras clave del PDF** (`valor-note-sha256=<hash>`), porque `check-pdf <report.pdf> <run.json>` no recibe la nota (Task 14). `render-pdf` se niega a imprimir una nota sin `check.json` con `ok: true`, el mismo hash de la nota y el mismo hash de la corrida (`note_not_checked`, `note_changed_since_check`, `run_changed_since_check`); el maquetador en sí no tiene la puerta, para poder probar `check-pdf` contra PDF de otra nota.
11. **Las anclas de tabla se quedan en el PDF entregado,** como texto invisible a 0,1 pt (la decisión 0004 lo dejaba abierto). `check-pdf` las necesita para ser reejecutable sobre el fichero que se entrega. Lo mismo para los marcadores `⟦T:…⟧` (Tasks 14 y 16, decisión 0007).
12. **La tipografía va dentro del paquete (DejaVu Sans 2.37) y WeasyPrint/PyMuPDF se importan al usarlos (Task 14).** El número de páginas depende de las métricas de la letra, y `import valor.cli` sigue costando lo mismo.
13. **`check-pdf` usa la corrida para una regla que la geometría no ve (Task 15).** WeasyPrint no desborda una tabla de diez años en vertical: la comprime y parte las celdas. `wide_table_in_portrait` mira el número de columnas del texto de la corrida. Los demás códigos (`table_split`, `summary_too_long`, `heading_ends_page`, `footer_wrong`…) son estables para que la skill ramifique. El resultado va a `<nombre del PDF sin extensión>.pdfcheck.json` (la spec escribe `<report>.pdfcheck.json`).
14. **La lista de overrides en vigor es una tabla del motor, `overrides` (Task 17).** La plantilla de la spec la pide en la Ficha («with justification, semantic flag…») y la hoja de ruta del Plan 1 se la asigna a este plan; tecleada a mano, sus números (el id de cada override, cuántas cifras tocó) caerían en la regla 6. Los overrides en vigor y, mientras las cifras guardadas los lleven (hasta el siguiente `fetch`), los retirados, marcados como tales; el veredicto del interrogatorio es de la nota (Plan 4).
15. **Los siete pendientes del Plan 2 (Tasks 1 a 8):** el tipo de fallo de `tools/mutate.py` (m7), los registros de `httpx` (clave y contacto), la nota de «cifra derivada» en las métricas anuales (m3), la base del LTM de las líneas derivadas (m1), el motivo `filing_missing` (m4), una sola guarda de «deuda con intereses sin etiquetar» (m6) y los ratios LTM y el balance intermedio en el informe (m5, m7). Cambian los bytes de algunas tablas ya fijadas y las tareas dicen cuáles: la Task 3 añade una nota a toda cifra construida sobre la deuda a corto derivada, y con ella cambian (solo notas y numeración de pies) `summary_figures`, `metrics_returns`, `metrics_solidity`, `metrics_stability`, `market` y `compare` de Apple y de Coca-Cola; la Task 7 añade dos tablas y nombra de otro modo las dos filas de VE de `latest_market`.

16. **`check-note` exige las tablas que la corrida marca como obligatorias** (`summary_figures` y, si hay, `overrides`; Task 9 y Task 11, `table_required`). La spec no dice cuáles son; sin ellas se imprimiría un informe sin las cifras clave o sin la lista de juicios.
17. **`check.json` guarda el hash de la corrida y la lista de URL externas que ninguna instantánea guarda** (Task 11). El primero ata la comprobación a la corrida (`run_changed_since_check` en `render-pdf` y en `check-pdf`); la segunda es para que la skill juzgue la fuente, porque el motor no puede.
18. **`check-pdf` es una segunda puerta para los números (Tasks 11 y 15).** `check-note` y la impresora leen la nota cada uno a su manera, y cada hueco que se ha encontrado era una diferencia entre las dos lecturas (un comentario que abre antes de un ancla, una entidad, una imagen). Para no depender de que no haya otra, `check-note` guarda en `check.json` los números que la nota imprime (`printed_numbers`: los de la nota sin los comentarios que él da por ocultos ni las etiquetas de ancla y de tabla, contados por sus dígitos) y `check-pdf` exige que cada número del texto del PDF, salvo el pie, esté ahí tantas veces como se imprime. Un `check.json` sin ese campo es `note_not_checked`; una imagen en el PDF es `pdf_image_found`. Residuos conocidos, todos del lado seguro, en «Lo que este plan deja fuera».
19. **Un comentario que abre antes de un ancla o de una tabla es un hallazgo (`comment_nested`, Task 11).** La impresora cierra un comentario en el primer `-->`; `check-note` lo cerraba en el último, tras reclamar las anclas. Un comentario de borrador con una referencia dentro dejaba pasar a la página lo que viniera después del ancla. Ahora cualquier `<!--` dentro de un comentario falla, y los comentarios se ocultan antes de buscar citas y marcadores externos.

## Review Focus

Siete entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Una nota retocada después de comprobarse no se imprime ni se entrega, aunque el retoque sea inocente.** Si el PDF saliera de una nota que no es la que vio `check-note`, llevaría números que nadie comprobó. `render-pdf` compara el hash (Task 14: `test_a_note_edited_after_its_check_is_not_printed_even_if_the_edit_is_harmless`) y `check-pdf` lo compara con el del PDF y guarda el resultado aunque falle (Task 15: `test_a_pdf_printed_from_another_note_than_the_checked_one_is_refused_and_the_result_is_saved`).
2. **Una cita con diferencias tipográficas pasa; una palabra cambiada, no.** Un copiar y pegar de una web trae comillas curvas, guiones largos, mayúsculas y saltos de línea; una cita que fallara por eso se acabaría saltando la comprobación, y una que pasara con una palabra cambiada la haría inútil (Task 13: `test_typography_case_and_line_breaks_are_not_differences`; y contra una página guardada, `test_a_quotation_of_a_stored_page_is_checked_against_the_snapshot`).
3. **Una nota vacía, sin «Resumen» o con solo el resumen es un error con nombre, no una traza.** El primer borrador de una nota, o una a la que se le ha borrado la sección, llega a `render-pdf` (Task 14: `test_a_note_that_cannot_be_a_report_is_an_error_not_a_crash` y `test_a_note_without_a_summary_or_without_a_report_is_an_error_not_a_crash`).
4. **El contacto de la SEC no se envía a una web cualquiera.** El User-Agent de la SEC lleva el correo de Josemi; si `snapshot` lo reutilizara, cada página citada lo recibiría, y un sitio que se niega a servir al motor tiene que decirse (Task 12: `test_a_site_that_refuses_is_said_so_and_never_gets_the_sec_contact`).
5. **Volver a ejecutar `report-tables --run` sobre la corrida de otra empresa no la pisa.** Es el error de una ruta equivocada: la corrida de otra nota se perdería con sus instantáneas registradas (Task 9: `test_a_run_file_of_another_company_is_not_overwritten`).
6. **Lo que `check-note` no leyó no se imprime, aunque el comprobador sea correcto.** Una imagen o una entidad numérica pintan cifras que nadie leyó (Task 11: `test_a_picture_and_a_numeric_entity_are_findings_but_not_inside_a_comment` y `test_a_comment_that_swallows_a_reference_is_a_finding`; Task 15: `test_what_check_note_misread_is_stopped_at_the_pdf_even_when_check_note_is_blind`; Task 14: `test_a_picture_and_an_entity_of_the_note_reach_the_page_as_the_text_that_was_typed` y `test_the_pdf_takes_nothing_from_the_network`), y una corrida regenerada o con una instantánea nueva cambia lo que la nota podía citar (Task 14: `test_a_run_file_made_again_after_the_check_is_not_printed`; Task 15: `test_a_run_file_changed_after_the_check_blocks_the_delivery`).
7. **La Ficha no calla un juicio que las cifras aún llevan.** `valor override remove` solo surte efecto en el siguiente `fetch`; hasta entonces el override retirado sale marcado como tal (Task 17: `test_a_retired_override_is_not_hidden_while_figures_still_carry_it`), y una nota sin la tabla de overrides no pasa (Task 11: `test_a_table_the_run_requires_cannot_be_left_out_of_the_note`).

## Estado tras el Plan 2

El Plan 2 está fusionado (`3cb11d2`) y este plan se escribió contra su código real. Lo que su texto (`docs/superpowers/plans/2026-10-21-value-analyst-plan2-metrics.md`) deja desfasado o abierto:

1. **Las siete observaciones de la revisión final** (carry-over) son las Tasks 1 a 8. No se editan los planes anteriores.
2. **`report.py`** ya tiene `TABLE_ORDER`, las anclas `<!-- valor-table:<nombre> -->` y las tablas `latest_quarter`, `latest_ytd` y `latest_ltm`; este plan añade `latest_balance` y `latest_market` (Task 7) y parte las que no caben (Task 8). `marks.LEGEND` existe y es la leyenda del resumen (en inglés: la nota va en español, ver «Lo que este plan deja fuera»).
3. **El `README`** (sección «Not yet») dice que el siguiente plan es el 3; la Task 16 lo pone al día.
4. **Decisiones:** existen `0001` a `0006`; la nueva es `0007-pdf-report-contract.md` (Task 16). `spikes/weasy_probe.py` y `tests/test_weasy_probe.py` **se quedan** (siguen pasando); el extra `spikes` queda vacío.
5. **La spec dice «interest cover» en la tabla de ocho cifras del resumen** y el motor no calcula una cobertura de intereses LTM; la tabla de cifras clave del Plan 2 la lleva anual y en los datos dorados de Apple sale «—». Este plan no la inventa (ver «Lo que este plan deja fuera»).

## File Structure

Todo lo nuevo vive en `src/valor/` salvo las herramientas y las pruebas. La columna «Tarea» dice dónde nace o se toca cada fichero; debajo de la tabla, qué tareas se pueden hacer a la vez.

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `tools/mutate.py`, `tests/test_mutate.py` | el veredicto de una fila muerta lleva el tipo de fallo (aserción o error) leído del informe `--junitxml` | 1 |
| `http.py` | los registros de `httpx` y `httpcore` no cuentan la clave ni el contacto | 2 |
| `calc.py`, `metrics/blocks.py`, `latest.py`, `report.py` | la nota `derived:identity` / `derived:sum` nace en `from_fact`; `ASSUMED_ZERO` pasa a `calc.py` | 3 |
| `derive.py`, `latest.py` | `detail.component_concepts` y la comprobación de base en las líneas derivadas | 4 |
| `model.py`, `calc.py` | `filing_missing`, el motivo de un año sin informe en mitad de la serie | 5 |
| `metrics/blocks.py`, `metrics/graham.py` | `debt_interest_reported`, una sola guarda | 6 |
| `report.py` | `latest_balance` y `latest_market` | 7 |
| `report.py` | `paged`, `block_lines`, `BLOCK_BUDGET`, `SECTION_ENDS`: el motor parte las tablas que no caben | 8 |
| `references.py`, `runfile.py`, `cli.py`, `tests/run_support.py` | las cifras citables, el fichero de la corrida y `report-tables --run`; el mundo de pruebas `aapl_world` | 9 |
| `notes.py` | `render-note`: referencias a cifras con ancla | 10 |
| `tokens.py`, `notecheck.py` | `check-note`: reglas 1, 2, 4, 5 y 6 | 11 |
| `snapshots.py`, `config.py` | `valor snapshot`: la fuente web citable | 12 |
| `citations.py` | regla 3: citas literales | 13 |
| `pdfreport.py`, `pdfmap.py`, `data/fonts/` | el maquetador, el mapa de páginas del PDF y la tipografía | 14 |
| `pdfcheck.py` | `check-pdf` | 15 |
| `tests/test_pdf_golden.py`, `tests/test_report_e2e.py`, `docs/decisions/0007-pdf-report-contract.md`, `README.md` | la prueba de aceptación sobre cuatro empresas, el contrato que lee la skill y la documentación | 16 |
| `report.py` (`overrides_tables`), `cli.py` (`_overrides_in_force`) | la tabla `overrides`: los overrides en vigor con su efecto y su justificación, para la Ficha | 17 |
| `pyproject.toml` | dependencias (`weasyprint`, `pymupdf`, `markdown-it-py`) y la tipografía como datos del paquete | 12, 14 |
| `tools/mutations.toml` | filas `p3-1` a `p3-17` (252 al final), solo se añade | todas |

**Orden y paralelismo.** El orden numérico es el validado. Cadena de `calc`/`latest`/`report`: 3, 4, 5, 6, 7, 8 (comparten ficheros; 4, 5 y 6 son disjuntas entre sí tras la 3, pero se validaron en este orden, así que quien las paralelice corre la suite completa al unir). Independientes de todo: 1 y 2. La 9 espera a la 8. Después, 10 y 12 pueden ir a la vez (se unen en `cli.py`); 11 espera a la 10; 13 espera a la 11 y a la 12; 14 espera a la 11 y a la 12; 15 espera a la 14; 16 espera a todas las anteriores salvo la 17. La 17 (la lista de overrides) solo necesita la 11 y la 14 (su última prueba imprime la tabla): puede ir a la vez que 12 a 16 y se une a mano en `report.py` y `cli.py`; las pruebas de la 16 pasan con ella y sin ella.

---

### Task 1: `tools/mutate.py` dice por qué mata

La revisión final del Plan 2 (m7) midió que `tools/mutate.py` cuenta como `KILLED` cualquier salida 1 de `pytest`, sin mirar el tipo de fallo: sobre una muestra de 30 filas, 29 murieron por una aserción y una por una excepción (`IndexError` en `growth.py`). La excepción era legítima, pero una fila que solo muere por `KeyError` o `TypeError` demuestra que el mutante rompe el código, no que la prueba compruebe lo que debía. Esta tarea hace visible la diferencia sin cambiar el veredicto.

Decisiones fuera de la spec:

1. **El tipo de fallo se lee del informe `--junitxml`, no del resumen corto de `pytest`.** Se probó el resumen (`-rfE`): `pytest` recorta el mensaje al ancho del terminal (80 columnas sin tty, así que con identificadores de test largos el mensaje desaparece) y los identificadores parametrizados llevan espacios y ` - `. El XML trae el mensaje completo en `message=` y no depende de ninguna de las dos cosas. `assertion` si algún test falló por un `assert`, un `pytest.fail` o un `pytest.raises` que no vio nada (el test dijo que el comportamiento estaba mal); `error: KeyError, TypeError` si todos los fallos fueron excepciones que el mutante lanzó en otro sitio; `unknown` si no hay informe o no se puede leer.
2. **Una matanza por error sigue siendo `KILLED` y no hace fallar la ejecución.** Muchas filas legítimas (un mutante que quita una guarda) mueren por excepción, y convertirlas en fallo obligaría a reescribir filas que protegen código real. Lo que cambia es que se ve: cada línea lleva el tipo y la ejecución termina con un recuento. Quien revisa las filas de una tarea mira primero las que dicen `error:`.

**Files:**
- Modify: `tools/mutate.py`, `tests/test_mutate.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: nada de otras tareas.
- Produces: `failure_kind(report_xml: str) -> str` en `tools/mutate.py`; `run_tests(root, tests, timeout, report=None)`; el veredicto de una fila muerta pasa de `KILLED  ` a `KILLED  (assertion)`, `KILLED  (error: KeyError)` o `KILLED  (unknown)`; una línea final `KILLS by assertion A, by error E, unknown U` cuando hubo alguna matanza. Las tareas siguientes citan el tipo en sus pasos de mutaciones.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_mutate.py`, añade al final:

```python
def junit(*cases: str) -> str:
    """A pytest --junitxml report whose failing cases carry these tags."""
    body = "".join(f'<testcase classname="t" name="c{n}">{case}</testcase>'
                   for n, case in enumerate(cases))
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{body}</testsuite></testsuites>'


def failure(message: str, tag: str = "failure") -> str:
    from xml.sax.saxutils import quoteattr
    return f"<{tag} message={quoteattr(message)}>detail</{tag}>"


@pytest.mark.parametrize("cases, kind", [
    ([failure("assert 1 == 2")], "assertion"),
    ([failure("AssertionError: custom message\nassert 1 == 2")], "assertion"),
    ([failure("Failed: DID NOT RAISE ValueError")], "assertion"),
    ([failure("Failed: explicit")], "assertion"),
    ([failure("KeyError: 'x'")], "error: KeyError"),
    ([failure("tests.helpers.NotMeaningful: denominator<=0:ev")], "error: NotMeaningful"),
    ([failure("TypeError: y", "error")], "error: TypeError"),
    ([failure("failed on setup with \"KeyError: 'fx'\"", "error")], "error: KeyError"),
    ([failure("KeyError: 'x'"), failure("TypeError: y", "error"), failure("KeyError: z")],
     "error: KeyError, TypeError"),
    ([failure("KeyError: 'x'"), failure("assert 1 == 2")], "assertion"),
    ([failure("collection failure", "error")], "unknown"),
    ([failure("KeyError: 'x'"), failure("", "failure")], "unknown"),
    (["<skipped/>"], "unknown"),
    ([], "unknown"),
])
def test_the_failure_kind_is_read_from_the_junit_report(cases, kind):
    assert load_mutate().failure_kind(junit(*cases)) == kind


@pytest.mark.parametrize("text", ["", "not xml at all", "<testsuites>"])
def test_a_missing_or_unreadable_report_is_unknown(text):
    assert load_mutate().failure_kind(text) == "unknown"


def test_a_kill_by_an_assertion_is_labelled_and_counted(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    done = run(root)
    assert done.returncode == 0
    assert "KILLED  (assertion) task 1: plus" in done.stdout
    assert "KILLS by assertion 1, by error 0, unknown 0" in done.stdout


def test_a_kill_by_an_exception_is_still_a_kill_but_says_which_error(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new='{}["k"]', note="raises"))
    done = run(root)
    assert done.returncode == 0  # detected: the run does not fail, the line tells the reviewer
    assert "KILLED  (error: KeyError) task 1: raises" in done.stdout
    assert "KILLS by assertion 0, by error 1, unknown 0" in done.stdout


def test_the_kind_survives_a_long_test_name_and_a_parametrized_id_with_spaces(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    (root / "test_m.py").write_text(
        "import pytest\nfrom m import f\n\n\n@pytest.mark.parametrize('case', ['one - two three'])\n"
        "def test_" + "a_very_long_name_" * 8 + "(case):\n    assert f(1) == 2\n")
    done = run(root)
    assert "KILLED  (assertion) task 1: plus" in done.stdout


def test_a_run_with_no_kill_prints_no_kill_summary(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    done = run(root)
    assert done.returncode == 1 and "KILLS" not in done.stdout
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_mutate.py -k "failure_kind or junit or labelled or which_error or long_test or no_kill or unreadable"
```

Esperado: `20 failed, 1 passed`: `AttributeError: module 'mutate_under_test' has no attribute 'failure_kind'` en diecisiete; en otras tres faltan las líneas `KILLED  (assertion)` y `KILLED  (error: KeyError)` (sale `KILLED ` a secas).

- [ ] **Step 3: Implementar**

En `tools/mutate.py`, sustituye:

```python
usage: python tools/mutate.py [--task N|LABEL] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""
```

por:

```python
A KILLED line says how the tests failed, read from pytest's junit report: ``(assertion)``, or
``(error: KeyError)`` when the mutant only made the code raise (still a kill, but read those rows
first: the test may not check what the mutant changed). The run ends with a count of each kind.

usage: python tools/mutate.py [--task N|LABEL] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""
```

En `tools/mutate.py`, sustituye:

```python
import os
import signal
import subprocess
import sys
import threading
import tomllib
from pathlib import Path
```

por:

```python
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
```

En `tools/mutate.py`, sustituye:

```python
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests

```

por:

```python
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests
EXCEPTION_NAME = re.compile(r"(?P<name>[A-Za-z_][\w.]*)(?::|$)")
SET_UP_ERROR = re.compile(r'failed on (?:setup|teardown) with "(?P<inner>.*)"', re.DOTALL)
KILLED_AS = re.compile(r"KILLED  \((?P<kind>assertion|error|unknown)")

```

En `tools/mutate.py`, sustituye:

```python
def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT
              ) -> subprocess.CompletedProcess:
    child = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
```

por:

```python
def failure_kind(report_xml: str) -> str:
    """Why the tests failed, from pytest's ``--junitxml`` report. ``assertion``: some test failed on
    an ``assert``, on ``pytest.fail`` or on a ``pytest.raises`` that saw nothing (the test said the
    behaviour was wrong; an ``assert`` of the code under test that the mutant trips counts the same,
    and so does a guard that raises ``AssertionError`` on purpose). ``error: KeyError, TypeError``:
    every failure was an exception the mutant raised somewhere else, a kill that proves little (the
    mutant broke the code and no test checked what it did). ``unknown``: no readable report, no
    failure in it, or a failure with no message (a collection error)."""
    try:
        cases = ET.fromstring(report_xml).iter()
    except ET.ParseError:
        return "unknown"
    names: list[str] = []
    for element in cases:
        if element.tag not in ("failure", "error"):
            continue
        message = (element.get("message") or "").strip()
        inner = SET_UP_ERROR.fullmatch(message)
        message = inner["inner"] if inner else message
        if message.startswith(("assert ", "AssertionError", "Failed:")):
            return "assertion"
        name = EXCEPTION_NAME.match(message)
        if not name:
            return "unknown"
        names.append(name["name"].rsplit(".", 1)[-1])
    if not names:
        return "unknown"
    return "error: " + ", ".join(dict.fromkeys(names))


def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT,
              report: Path | None = None) -> subprocess.CompletedProcess:
    extra = [f"--junitxml={report}"] if report else []
    child = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *extra, *tests],
```

En `tools/mutate.py`, sustituye:

```python
    try:
        path.write_bytes(original.replace(old, entry["new"].encode()))
        done = run_tests(root, entry["tests"], timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT "
    finally:
        path.write_bytes(original)
    if _stop["signal"] is not None:
        return "INTERRUPTED"
    if done.returncode == 1:
        return "KILLED  "
    if done.returncode == 0:
        return "SURVIVED"
    return f"BROKEN   pytest exited with {done.returncode}"
```

por:

```python
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.xml"
        try:
            path.write_bytes(original.replace(old, entry["new"].encode()))
            done = run_tests(root, entry["tests"], timeout, report)
        except subprocess.TimeoutExpired:
            return "TIMEOUT "
        finally:
            path.write_bytes(original)
        if _stop["signal"] is not None:
            return "INTERRUPTED"
        if done.returncode == 1:
            text = report.read_text(encoding="utf-8", errors="replace") if report.is_file() else ""
            return f"KILLED  ({failure_kind(text)})"
        if done.returncode == 0:
            return "SURVIVED"
        return f"BROKEN   pytest exited with {done.returncode}"
```

En `tools/mutate.py`, sustituye:

```python
    bad = 0
    for entry in chosen:
        if _stop["signal"] is not None:
            break
        verdict = seed(args.root, entry, args.timeout)
        if verdict == "INTERRUPTED":
            break
        bad += not verdict.startswith(("KILLED", "TIMEOUT"))
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    if _stop["signal"] is not None:
        return 128 + _stop["signal"]
    return 1 if bad else 0
```

por:

```python
    bad = 0
    kinds = {"assertion": 0, "error": 0, "unknown": 0}
    for entry in chosen:
        if _stop["signal"] is not None:
            break
        verdict = seed(args.root, entry, args.timeout)
        if verdict == "INTERRUPTED":
            break
        bad += not verdict.startswith(("KILLED", "TIMEOUT"))
        if killed := KILLED_AS.match(verdict):
            kinds[killed["kind"]] += 1
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    if _stop["signal"] is not None:
        return 128 + _stop["signal"]
    if sum(kinds.values()):  # a kill by an exception is seen at a glance, not buried in the lines
        print(f"KILLS by assertion {kinds['assertion']}, by error {kinds['error']}, "
              f"unknown {kinds['unknown']}")
    return 1 if bad else 0
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_mutate.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (las 31 de antes más las nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'if message.startswith(("assert ", "AssertionError", "Failed:")):'
new = 'if message.startswith(("assert ", "AssertionError")):'
tests = ["tests/test_mutate.py"]
note = "a pytest.raises that saw nothing is read as an error, not as an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'return "error: " + ", ".join(dict.fromkeys(names))'
new = 'return "error: " + names[0]'
tests = ["tests/test_mutate.py"]
note = "only the first exception is named"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'return f"KILLED  ({failure_kind(text)})"'
new = 'return "KILLED  (assertion)"'
tests = ["tests/test_mutate.py"]
note = "every kill is called an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = "kinds[killed[\"kind\"]] += 1"
new = 'kinds["assertion"] += 1'
tests = ["tests/test_mutate.py"]
note = "the summary counts every kill as an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'names.append(name["name"].rsplit(".", 1)[-1])'
new = 'names.append(name["name"])'
tests = ["tests/test_mutate.py"]
note = "an exception is named with its module path"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = "        message = inner[\"inner\"] if inner else message\n"
new = ""
tests = ["tests/test_mutate.py"]
note = "an error in a fixture is read as its wrapper text, not as the exception"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-1
```

Esperado: seis líneas `KILLED  (assertion) task p3-1: ...`, ninguna `SURVIVED` ni `BROKEN`, y la línea `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add tools/mutate.py tools/mutations.toml tests/test_mutate.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(mutate): say how a mutant was killed, by assertion or by error"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 2: Los registros de `httpx` no pueden contar la clave ni el contacto

Carry-over 7. `httpx` escribe, a nivel `INFO`, una línea `HTTP Request: GET <url completa> "HTTP/1.1 200 OK"`, y la URL de Alpha Vantage lleva `apikey=...` en la consulta (`quote.py:313`). Hoy no se imprime porque nadie configura `logging`, pero la skill del Plan 4 y cualquier `logging.basicConfig(level=INFO)` lo cambiarían sin que nadie lo note. `httpcore` a nivel `DEBUG` cuenta host y puerto, no cabeceras ni consulta; basta con fijarlo en `WARNING`.

Decisiones fuera de la spec:

1. **Dos defensas, no una:** el nivel de `httpx` y `httpcore` se fija en `WARNING` al importar `valor.http` y otra vez en cada petición (alguien puede bajarlo entre medias), y además el logger `httpx` lleva un filtro que tapa `apikey=`, `token=` y cualquier correo en lo que escriba aunque alguien suba el nivel. El filtro es el cinturón; el nivel, los tirantes.
2. **`quote.http_get` también restablece el nivel.** Es la petición que lleva la clave y la hace `httpx.get` directamente, sin pasar por `valor.http`: un script que solo importe `valor.quote` con `logging.basicConfig(level=INFO)` imprimiría `apikey=...` sin que nadie hubiera instalado el filtro. Por el CLI no ocurre (`cli` importa `valor.http`); la defensa es para quien use el motor como biblioteca.
3. **El filtro cubre solo el logger `httpx`**, que es el único que escribe la URL. Un filtro en `httpcore` no alcanzaría a sus hijos (`httpcore.http11`), y no hace falta porque nunca escribe consultas.

**Files:**
- Modify: `src/valor/http.py`, `src/valor/quote.py`, `tests/test_http.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `valor.redact.redact(text, secrets, tokens=())`.
- Produces: `silence_http_logging() -> None` en `valor.http` (idempotente); `RedactingFilter(logging.Filter)`. Ninguna tarea posterior lo llama; es una defensa de fondo.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_http.py`, sustituye:

```python
from datetime import date, timedelta

import pytest

from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache
```

por:

```python
import logging
from datetime import date, timedelta

import httpx
import pytest

from valor import http as valor_http
from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache
from valor.quote import http_get
```

En `tests/test_http.py`, añade al final:

```python
def _mock_client():
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x")))


def test_importing_the_fetcher_keeps_the_http_libraries_quiet():
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.DEBUG)  # what a verbose configuration does
    valor_http.silence_http_logging()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_a_real_request_resets_the_level_somebody_lowered(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, content=b"x"))
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    valor_http._httpx_transport("https://example.test/q", {})
    assert logging.getLogger("httpx").level == logging.WARNING


def test_the_quote_request_resets_the_level_too(monkeypatch):
    """``fetch_quote`` can be used without the CLI, hence without anyone having imported the fetcher
    first: the request that carries the key keeps the libraries quiet on its own."""
    seen = []

    def get(url, **kwargs):
        seen.append(logging.getLogger("httpx").level)
        return httpx.Response(200, content=b"x")

    monkeypatch.setattr(httpx, "get", get)
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    assert http_get("https://example.test/query?apikey=SECRET123") == b"x"
    assert seen == [logging.WARNING]


def test_httpx_log_lines_never_carry_the_api_key_even_if_the_level_is_raised(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):  # raises the level: the filter is the barrier
        _mock_client().get("https://example.test/q?function=X&apikey=SECRET123&symbol=KO")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "SECRET123" not in caplog.text
    assert "apikey=<redacted>&symbol=KO" in caplog.text  # the rest of the line stays readable


def test_httpx_log_lines_never_carry_an_email(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _mock_client().get("https://example.test/q?contact=jane@example.com")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "jane@example.com" not in caplog.text


def test_silencing_twice_does_not_stack_filters():
    valor_http.silence_http_logging()
    valor_http.silence_http_logging()
    mine = [f for f in logging.getLogger("httpx").filters
            if isinstance(f, valor_http.RedactingFilter)]
    assert len(mine) == 1
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_http.py -k "quiet or lowered or log_lines or silencing"
```

Esperado: `5 failed`: cuatro con `AttributeError: module 'valor.http' has no attribute 'silence_http_logging'` y una con `assert 10 == 30` (tras la petición de cotización el nivel del registro de `httpx` sigue en `DEBUG`).

- [ ] **Step 3: Implementar**

En `src/valor/http.py`, sustituye:

```python
import hashlib
import json
import os
import time
```

por:

```python
import hashlib
import json
import logging
import os
import re
import time
```

En `src/valor/http.py`, sustituye:

```python
def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    try:
```

por:

```python
_QUERY_SECRET = re.compile(r"(?i)\b(apikey|api_key|access_token|token)=[^&\s\"']+")


class RedactingFilter(logging.Filter):
    """httpx logs the full URL of every request at INFO, and the Alpha Vantage URL carries the key in
    its query. Whatever the level somebody sets, the line that leaves has no key and no e-mail."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(_QUERY_SECRET.sub(r"\1=<redacted>", record.getMessage()), [])
        record.args = ()
        return True


def silence_http_logging() -> None:
    """Keep httpx and httpcore at WARNING and put the redacting filter on httpx (once)."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    log = logging.getLogger("httpx")
    if not any(isinstance(f, RedactingFilter) for f in log.filters):
        log.addFilter(RedactingFilter())


silence_http_logging()


def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    silence_http_logging()  # somebody may have lowered the level since the import
    try:
```

En `src/valor/quote.py`, sustituye:

```python
import httpx

TOLERANCE = Decimal("0.01")
```

por:

```python
import httpx

from valor.http import silence_http_logging

TOLERANCE = Decimal("0.01")
```

En `src/valor/quote.py`, sustituye:

```python
    try:
        r = httpx.get(url, timeout=30.0)
```

por:

```python
    silence_http_logging()  # the URL holds the key: whoever lowered the log level cannot print it
    try:
        r = httpx.get(url, timeout=30.0)
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_http.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = 'record.msg = redact(_QUERY_SECRET.sub(r"\1=<redacted>", record.getMessage()), [])'
new = 'record.msg = redact(record.getMessage(), [])'
tests = ["tests/test_http.py"]
note = "the filter leaves the api key in the line"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "    silence_http_logging()  # somebody may have lowered the level since the import\n"
new = ""
tests = ["tests/test_http.py"]
note = "a real request does not reset the level"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "        logging.getLogger(name).setLevel(logging.WARNING)"
new = "        logging.getLogger(name).setLevel(logging.INFO)"
tests = ["tests/test_http.py"]
note = "the libraries are left at INFO"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "    if not any(isinstance(f, RedactingFilter) for f in log.filters):\n        log.addFilter(RedactingFilter())"
new = "    log.addFilter(RedactingFilter())"
tests = ["tests/test_http.py"]
note = "a filter is added on every call"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "        record.args = ()\n"
new = ""
tests = ["tests/test_http.py"]
note = "the original arguments are formatted again over the redacted message"

[[mutation]]
task = "p3-2"
file = "src/valor/quote.py"
old = "    silence_http_logging()  # the URL holds the key: whoever lowered the log level cannot print it\n"
new = ""
tests = ["tests/test_http.py"]
note = "the quote request does not reset the level somebody lowered"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "record.msg = redact(_QUERY_SECRET.sub(r\"\\1=<redacted>\", record.getMessage()), [])"
new = "record.msg = _QUERY_SECRET.sub(r\"\\1=<redacted>\", record.getMessage())"
tests = ["tests/test_http.py"]
note = "the filter leaves a contact e-mail in the line"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-2
```

Esperado: siete líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: TypeError)`: la de los argumentos originales; sin `record.args = ()`, `logging` vuelve a dar formato al mensaje ya redactado con los argumentos de antes, y formatear un texto sin marcadores con ellos lanza `TypeError` en la prueba, no una aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/http.py tests/test_http.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(http): the httpx logs can never carry the API key or a contact"
```

Esperado: todo en verde.

### Task 3: La cifra derivada lleva su nota también en las métricas anuales

Carry-over 1 (m3 de la segunda revisión final). En lo intermedio, `latest._piece` añade una nota `derived:identity` a las cifras que el motor calculó (el beneficio bruto de Walmart) y la tabla la imprime como `calculada por identidad contable`. En lo anual, `Grid.v` no pasa esa información: el margen bruto de Walmart (`Margen bruto | 24,2 % ✓`) y la deuda financiera de Coca-Cola o Apple (suma de filas del balance) se calculan sobre cifras que el motor ha hecho, y la tabla las presenta como si estuvieran impresas. Ningún número cambia; cambia lo que la tabla dice de ellos.

Decisiones fuera de la spec:

1. **La nota nace en `from_fact`, no en `Grid.v` ni en `latest._piece`.** Es el único punto por el que pasan las cifras almacenadas de lo anual y de lo intermedio, y `calc` ya une las notas de las entradas, así que la nota llega sola a toda métrica que dependa de una cifra derivada. `latest._piece` deja de añadirla (se duplicaría).
2. **Dos notas, no una:** `derived:identity` (identidad contable: pasivo total, beneficio bruto, beneficio neto) y `derived:sum` (suma de filas del balance: deuda a corto). Hasta ahora lo intermedio llamaba «identidad» también a la suma de deuda, que no lo es. La tabla las llama `calculada por identidad contable` y `calculada como suma de filas del balance`, que son los textos que ya tenían las tablas de cuentas.
3. **`blocks._judged` ya no confunde «tiene una nota» con «se tomó como 0».** Era `if part.notes`: con la nota nueva, la deuda a corto de Coca-Cola y Apple (derivada) pasaba a ✓J. Solo una nota `assumed_zero:` es un juicio. Lo detectó la suite al probar el cambio (`test_golden_peers`: `✓JN` en lugar de `✓N`), y se fija con una prueba propia.
4. **`ASSUMED_ZERO` pasa de `report.py` a `calc.py`**, junto a las otras dos constantes de notas, para que quien produce la nota y quien la lee compartan el nombre.

**Files:**
- Modify: `src/valor/calc.py`, `src/valor/metrics/blocks.py`, `src/valor/latest.py`, `src/valor/report.py`, `tests/metric_support.py`, `tests/test_calc.py`, `tests/test_blocks.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Fact.detail["derived"]` (lo escribe `derive._build`; empieza por `accounting identity` o es `sum of the reported short-term debt rows…`).
- Produces: `valor.calc.ASSUMED_ZERO`, `DERIVED_IDENTITY = "derived:identity"`, `DERIVED_SUM = "derived:sum"`; `from_fact` añade una de las dos notas a toda cifra con valor cuyo hecho trae `detail.derived`; `report.figure` imprime `calculada por identidad contable` o `calculada como suma de filas del balance`. `latest.DERIVED_NOTE` desaparece. Las tareas 4 y 7 leen estas notas.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/metric_support.py`, sustituye:

```python
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags)
```

por:

```python
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags, detail=c.detail)
```

En `tests/test_calc.py`, sustituye:

```python
from valor.calc import (
    LABEL_COLLISION,
    MARKET,
```

por:

```python
from valor.calc import (
    DERIVED_IDENTITY,
    DERIVED_SUM,
    LABEL_COLLISION,
    MARKET,
```

En `tests/test_calc.py`, añade al final:

```python
IDENTITY = "accounting identity: gross profit = revenue - cost of sales"
SUM = "sum of the reported short-term debt rows of the balance sheet"


def test_a_figure_the_engine_derived_carries_its_kind_as_a_note_that_calc_passes_on():
    [by_identity] = facts_of({"gross_profit": {2023: C(60, detail={"derived": IDENTITY})}})
    [by_sum] = facts_of({"st_debt": {2023: C(5, detail={"derived": SUM})}})
    [filed] = facts_of({"revenue": {2023: C(100)}})
    assert from_fact(by_identity).notes == (DERIVED_IDENTITY,)
    assert from_fact(by_sum).notes == (DERIVED_SUM,)
    assert from_fact(filed).notes == ()
    margin = calc("margin", lambda a, b: a / b, from_fact(by_identity), from_fact(filed))
    assert margin.notes == (DERIVED_IDENTITY,)  # a metric built on it says so
    both = calc("both", lambda a, b: a + b, from_fact(by_identity), from_fact(by_sum))
    assert both.notes == (DERIVED_IDENTITY, DERIVED_SUM)


def test_a_derived_figure_the_engine_refused_has_no_value_and_so_no_derived_note():
    [refused] = facts_of({"st_debt": {2023: C(None, Status.MISSING, reason="component_unusable:x",
                                              detail={"derived": SUM})}})
    assert from_fact(refused).notes == () and from_fact(refused).value is None


def test_every_derivation_the_engine_has_is_classified_and_an_unknown_one_is_an_error():
    from valor import derive

    hows = [getattr(derive, name) for name in dir(derive) if name.endswith("_HOW")]
    assert len(hows) == 4
    for how in hows:
        [fact] = facts_of({"st_debt": {2023: C(5, detail={"derived": how})}})
        assert from_fact(fact).notes in ((DERIVED_IDENTITY,), (DERIVED_SUM,))
    [odd] = facts_of({"st_debt": {2023: C(5, detail={"derived": "difference of two rows"})}})
    with pytest.raises(ValueError, match="unknown derivation"):
        from_fact(odd)  # a new derivation must say what it is, not be printed as a sum


def test_a_derived_note_is_not_an_assumed_zero():
    assert assumed_zero("x", "line@2023").notes == ("assumed_zero:line@2023",)
    assert not any(note.startswith("assumed_zero:") for note in (DERIVED_IDENTITY, DERIVED_SUM))
```

En `tests/test_blocks.py`, añade al final:

```python
def test_a_derived_debt_component_is_not_a_judgement_but_an_assumed_zero_still_is():
    sum_of_rows = "sum of the reported short-term debt rows of the balance sheet"
    g = grid({"st_debt": {2023: C(20, detail={"derived": sum_of_rows})}, "lt_debt": {2023: C(80)}},
             years=[2023])
    debt = financial_debt(g, 2023)
    assert debt.value == 100 and Flag.JUDGEMENT not in debt.flags
    assert debt.notes == ("derived:sum",)  # said, but it is no guess
    zero = grid({"st_debt": {2023: C(None)}, "lt_debt": {2023: C(80)}}, years=[2023])
    assert Flag.JUDGEMENT in financial_debt(zero, 2023).flags
```

En `tests/test_report.py`, sustituye:

```python
    by_identity = cell(9_000_000) | {"notes": ["derived:identity"]}  # a quarter of a derived total
    assert figure(by_identity, "millions", notes) == "9,0 ✓ [1]"
    assert notes.items == ["calculada por identidad contable",
                           "calculada como suma de filas del balance", "calculada: 9M − 6M",
                           "calculada: 6M − 3M"]
```

por:

```python
    by_identity = cell(9_000_000) | {"notes": ["derived:identity"]}  # a quarter of a derived total
    assert figure(by_identity, "millions", notes) == "9,0 ✓ [1]"
    by_sum = cell(4_000_000) | {"notes": ["derived:sum"]}  # a metric built on a sum of rows
    assert figure(by_sum, "millions", notes) == "4,0 ✓ [2]"
    assert notes.items == ["calculada por identidad contable",
                           "calculada como suma de filas del balance", "calculada: 9M − 6M",
                           "calculada: 6M − 3M"]
    mixed = cell(2_000_000) | {"notes": ["derived:identity", "derived:sum"]}
    assert figure(mixed, "millions", Notes()) == "2,0 ✓ [1]"  # one footnote that says both
```

En `tests/test_report_golden.py`, añade al final:

```python
@pytest.mark.parametrize("name", ["AAPL", "KO"])
def test_the_financial_debt_metric_says_it_is_a_sum_of_rows_in_every_year(report, name):
    solidity = report[0][name]["tables"]["metrics_solidity"]
    debt = footnotes(solidity, "| Deuda financiera |")
    assert len(debt) == 9 and set(debt) == {"calculada como suma de filas del balance"}
```

En `tests/test_golden_peers.py`, sustituye:

```python
        assert cell(compare, "Margen bruto", HEADERS[ticker]) == (
            f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"), ticker
```

por:

```python
        margin = f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"
        shown = cell(compare, "Margen bruto", HEADERS[ticker])
        if ticker == "WMT":  # Walmart prints no gross profit: the engine computed it
            assert shown.startswith(margin + " ["), ticker
            assert note_text(compare, "Margen bruto", HEADERS[ticker]) == (
                "calculada por identidad contable")
        else:
            assert shown == margin, ticker
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_blocks.py tests/test_report.py tests/test_report_golden.py tests/test_golden_peers.py -k "derived or sum_of_rows or euro_figures"
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'DERIVED_IDENTITY' from 'valor.calc'` en `test_calc.py`. `pytest` se detiene ahí y no corre ninguna prueba.

- [ ] **Step 3: Implementar**

En `src/valor/calc.py`, sustituye:

```python
__all__ = ["LABEL_COLLISION", "MARKET", "Grid", "NotMeaningful", "Val", "assumed_zero", "calc",
           "div", "from_fact", "missing", "weakest"]
```

por:

```python
__all__ = ["ASSUMED_ZERO", "DERIVED_IDENTITY", "DERIVED_SUM", "LABEL_COLLISION", "MARKET", "Grid",
           "NotMeaningful", "Val", "assumed_zero", "calc", "div", "from_fact", "missing", "weakest"]

# The note of a line the filer does not tag, taken as 0 (``Grid.opt``).
ASSUMED_ZERO = "assumed_zero:"
# The notes of a figure the engine computed from the filer's other lines (``detail.derived`` of the
# stored fact): by an accounting identity (total liabilities, gross profit, net profit) or as a sum
# of balance-sheet rows (short-term debt). Every figure built from one inherits the note.
DERIVED_IDENTITY = "derived:identity"
DERIVED_SUM = "derived:sum"
```

En `src/valor/calc.py`, sustituye:

```python
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact),
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())
```

por:

```python
    how = (fact.detail or {}).get("derived")
    derived = (_derived_note(str(how)),) if how and fact.value is not None else ()
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact), notes=derived,
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())
```

En `src/valor/calc.py`, sustituye:

```python
    return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"assumed_zero:{what}",))
```

por:

```python
    return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"{ASSUMED_ZERO}{what}",))


def _derived_note(how: str) -> str:
    """The note of a derived figure, from how the engine derived it. A derivation this does not know is
    an error, not a guess: it would be printed as something it is not."""
    if how.startswith("accounting identity"):
        return DERIVED_IDENTITY
    if how.startswith("sum of "):
        return DERIVED_SUM
    raise ValueError(f"unknown derivation: {how!r}")
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
from valor.calc import Grid, Val, calc, missing
```

por:

```python
from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if part.notes else part
```

por:

```python
    # only an assumed zero is a judgement; a note that the figure was derived is not
    zero = any(note.startswith(ASSUMED_ZERO) for note in part.notes)
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if zero else part
```

En `src/valor/latest.py`, sustituye:

```python
# A figure the engine computed from an accounting identity (Walmart's gross profit) is not one the
# report prints: it must not look filed.
DERIVED_NOTE = "derived:identity"
DEBT_LINES
```

por:

```python
DEBT_LINES
```

En `src/valor/latest.py`, sustituye:

```python
    notes = (*val.notes, DERIVED_NOTE) if "derived" in fact.detail else val.notes
    return replace(val, inputs=(f"{fact.line_item}@{role}{fact.fiscal_year}",), notes=notes,
                   detail={"sources": [_source(fact)]})
```

por:

```python
    return replace(val, inputs=(f"{fact.line_item}@{role}{fact.fiscal_year}",),
                   detail={"sources": [_source(fact)]})
```

En `src/valor/report.py`, sustituye:

```python
from valor.marks import BASIS_UNKNOWN, mark_of
```

por:

```python
from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM
from valor.marks import BASIS_UNKNOWN, mark_of
```

En `src/valor/report.py`, sustituye:

```python
ASSUMED_ZERO = "assumed_zero:"
DERIVED = "derived:"  # the note of an interim figure the engine computed (``latest``)
DIFFERENCE
```

por:

```python
DIFFERENCE
```

En `src/valor/report.py`, sustituye:

```python
        elif note.startswith(DERIVED):
            texts.append(BY_IDENTITY)
```

por:

```python
        elif note == DERIVED_IDENTITY:
            texts.append(BY_IDENTITY)
        elif note == DERIVED_SUM:
            texts.append(BY_SUM)
```


- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_blocks.py tests/test_report.py tests/test_latest.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_golden_latest.py tests/test_latest_golden.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida. Si `test_golden_peers.py` muestra `✓JN` donde esperaba `✓N`, `blocks._judged` sigue mirando `part.notes` a secas.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-3"
file = "src/valor/metrics/blocks.py"
old = "    zero = any(note.startswith(ASSUMED_ZERO) for note in part.notes)"
new = "    zero = bool(part.notes)"
tests = ["tests/test_blocks.py"]
note = "any note, a derived one included, is read as an assumed zero"

[[mutation]]
task = "p3-3"
file = "src/valor/report.py"
old = "        elif note == DERIVED_SUM:\n            texts.append(BY_SUM)"
new = "        elif note == DERIVED_SUM:\n            texts.append(BY_IDENTITY)"
tests = ["tests/test_report.py"]
note = "a sum of rows is footnoted as an identity"

[[mutation]]
task = "p3-3"
file = "src/valor/report.py"
old = "        elif note == DERIVED_IDENTITY:\n            texts.append(BY_IDENTITY)\n"
new = ""
tests = ["tests/test_report.py"]
note = "the identity note of a quarter of a derived total is no longer footnoted"

[[mutation]]
task = "p3-3"
file = "src/valor/latest.py"
old = "    return replace(val, inputs=(f\"{fact.line_item}@{role}{fact.fiscal_year}\",),\n"
new = "    return replace(val, inputs=(f\"{fact.line_item}@{role}{fact.fiscal_year}\",), notes=(*val.notes, \"derived:identity\"),\n"
tests = ["tests/test_latest.py", "tests/test_golden_latest.py"]
note = "latest adds the derived note a second time, and to every figure"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    if how.startswith(\"accounting identity\"):\n        return DERIVED_IDENTITY\n    if how.startswith(\"sum of \"):\n        return DERIVED_SUM\n"
new = "    if how.startswith(\"accounting identity\"):\n        return DERIVED_SUM\n    if how.startswith(\"sum of \"):\n        return DERIVED_IDENTITY\n"
tests = ["tests/test_calc.py"]
note = "an identity is called a sum and a sum an identity"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    derived = (_derived_note(str(how)),) if how and fact.value is not None else ()"
new = "    derived = (_derived_note(str(how)),) if how else ()"
tests = ["tests/test_calc.py"]
note = "a derived figure the engine refused (no value) carries the note"

[[mutation]]
task = "p3-3"
file = "src/valor/calc.py"
old = "    raise ValueError(f\"unknown derivation: {how!r}\")"
new = "    return DERIVED_SUM"
tests = ["tests/test_calc.py"]
note = "a derivation the engine does not know is printed as a sum of rows"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-3
```

Esperado: siete líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, todas por aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/calc.py src/valor/metrics/blocks.py src/valor/latest.py src/valor/report.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(calc): annual metrics built on a derived figure carry its derived note"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 4: La base del LTM se comprueba también en las líneas derivadas

Carry-over 2 (m1 de la revisión final). `latest._basis_difference` compara `concept` y `unit`, y un hecho derivado tiene `concept = None`, así que dos derivados siempre "coinciden" aunque se hayan calculado con componentes de conceptos distintos. Escenario medido en la revisión: el revenue del acumulado actual pasa a otro concepto; `revenue[ltm]` queda como hueco (`ltm_basis_differs:concept:...`) pero `gross_profit[ltm]`, derivado de ese mismo revenue, sale 180 ✓. La corrección que pidió la revisión: guardar en `detail` los conceptos de los componentes y compararlos.

Decisiones fuera de la spec:

1. **`derive._build` guarda `detail.component_concepts`**: `{componente: concepto}`. Se compara el diccionario entero; el motivo nombra el primer componente que difiere (`component:revenue:us-gaap:Revenues!=us-gaap:SalesRevenueNet`).
2. **Un derivado antiguo, sin `component_concepts`, frente a uno nuevo, difiere** (`components:not_recorded`): es una base que no se puede comprobar y el motor prefiere el hueco. Dos antiguos entre sí siguen coincidiendo, como hasta ahora (una base de datos sin volver a bajar no se rompe). `valor fetch` los regenera todos a la vez, así que el caso mixto solo ocurre con un almacén a medias. **Un almacén bajado antes de este cambio no ve la base cambiada hasta que se vuelve a bajar:** la guarda `stale_data` compara solo las versiones del plan de cuentas y del mapeo, y subirlas obligaría a regenerar la caché dorada. Por eso el README (Task 16) dice «tras actualizar, `valor fetch` de nuevo».
3. **La comprobación vale para las dos rutas que usan `_basis_difference`**: el LTM y el trimestre derivado como acumulado menos acumulado anterior.

**Files:**
- Modify: `src/valor/derive.py`, `src/valor/latest.py`, `tests/test_derive.py`, `tests/test_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Fact.detail["derived"]`; `T3: calc.DERIVED_IDENTITY` no interviene.
- Produces: `Fact.detail["component_concepts"]: dict[str, str | None]` en todo hecho derivado; `latest._basis_difference(a, b)` devuelve además `component:<línea>:<a>!=<b>` o `components:not_recorded`. Los motivos llegan al informe como `ltm_basis_differs:component:...` y `derived_basis_differs:component:...`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_derive.py`, añade al final:

```python
def test_a_derived_figure_records_the_concept_each_component_was_read_from():
    debt = get(derive(debt_lines(commercial_paper=8_000, lt_debt_current=12_000)), "st_debt")
    assert debt.detail["component_concepts"] == {"commercial_paper": "us-gaap:commercial_paper",
                                                 "lt_debt_current": "us-gaap:lt_debt_current"}
    assert list(debt.detail["component_concepts"]) == list(debt.detail["components"])
```

En `tests/test_latest.py`, añade al final:

```python
# ---- task 4: the basis of a derived line is the basis of its components ------------------------

REVENUE_CONCEPT, COST_CONCEPT = "us-gaap:Revenues", "us-gaap:CostOfRevenue"


def derived_gross(period, value, revenue_concept=REVENUE_CONCEPT, *, record=True):
    """A gross profit the engine computed as revenue less cost of sales (no concept of its own)."""
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales"}
    if record:
        detail["component_concepts"] = {"revenue": revenue_concept, "cost_of_sales": COST_CONCEPT}
    return replace(flow("gross_profit", period, value, **detail), concept=None)


def derived_world(revenue_now=REVENUE_CONCEPT, *, record=True):
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, revenue_now, record=record), derived_gross("PN", 110, record=record)]
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales",
              **({"component_concepts": {"revenue": REVENUE_CONCEPT, "cost_of_sales": COST_CONCEPT}}
                 if record else {})}
    yearly = [replace(f, concept=None, detail=detail)
              if (f.line_item, f.fiscal_year) == ("gross_profit", 2021) else f for f in annual()]
    return rows, yearly


def test_a_derived_line_on_one_basis_in_all_three_pieces_has_a_last_twelve_months():
    rows, yearly = derived_world()
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_line_is_refused_when_a_component_changed_concept_in_one_piece():
    rows, yearly = derived_world(revenue_now="us-gaap:SalesRevenueNet")
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None
    assert got["reason"] == ("ltm_basis_differs:component:revenue:"
                             "us-gaap:Revenues!=us-gaap:SalesRevenueNet")


def test_a_derived_line_recorded_before_the_components_were_kept_cannot_be_checked_against_a_new_one():
    rows, yearly = derived_world()
    old, _ = derived_world(record=False)
    rows = [f for f in rows if f.line_item != "gross_profit" or f.detail["months"] != 9
            or f.period_start != "2022-01-01"]
    rows += [f for f in old if f.line_item == "gross_profit" and f.period_start == "2022-01-01"
             and f.detail["months"] == 9]
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None and got["reason"].startswith("ltm_basis_differs:components:not_recorded")


def test_two_derived_lines_recorded_before_the_components_were_kept_still_agree():
    rows, yearly = derived_world(record=False)
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_quarter_is_refused_when_its_two_year_to_date_figures_differ_in_a_component():
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, "us-gaap:SalesRevenueNet"), derived_gross("H", 82)]
    got = line(run(rows), "quarter", "gross_profit")
    assert got["value"] is None
    assert got["reason"].startswith("derived_basis_differs:component:revenue:")
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_derive.py tests/test_latest.py -k "records_the_concept or derived_line or two_derived or derived_quarter_is_refused"
```

Esperado: `4 failed, 2 passed`: `KeyError: 'component_concepts'` y tres `AssertionError` con un valor (`Decimal('180')`, `Decimal('48')`) donde se esperaba un hueco.

- [ ] **Step 3: Implementar**

En `src/valor/derive.py`, sustituye:

```python
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        "documents": documents,
```

por:

```python
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        # the basis of a derived figure is the basis of what it was computed from: ``latest`` compares it
        "component_concepts": {name: f.concept for name, f in parts},
        "documents": documents,
```

En `src/valor/latest.py`, sustituye:

```python
def _basis_difference(a: Fact, b: Fact) -> str | None:
    if a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    return None
```

por:

```python
def _basis_difference(a: Fact, b: Fact) -> str | None:
    if a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    # a derived figure has no concept of its own (both None above): its basis is its components'
    mine = (a.detail or {}).get("component_concepts")  # ``detail`` is None on a hand-built fact
    theirs = (b.detail or {}).get("component_concepts")
    if mine == theirs:
        return None
    if mine is None or theirs is None:  # recorded before the components were kept: cannot be told
        return "components:not_recorded"
    for name in sorted(mine.keys() | theirs.keys()):
        if mine.get(name) != theirs.get(name):
            return f"component:{name}:{mine.get(name)}!={theirs.get(name)}"
    return None
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_derive.py tests/test_latest.py tests/test_golden_latest.py tests/test_latest_golden.py tests/test_report_golden.py tests/test_golden_walmart.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-4"
file = "src/valor/derive.py"
old = "        \"component_concepts\": {name: f.concept for name, f in parts},\n"
new = ""
tests = ["tests/test_derive.py"]
note = "a derived figure forgets the concepts of its components"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "    if mine == theirs:\n        return None\n"
new = "    if mine == theirs or mine is None or theirs is None:\n        return None\n"
tests = ["tests/test_latest.py"]
note = "an unrecorded derived figure is taken to agree with a recorded one"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "    if mine is None or theirs is None:  # recorded before the components were kept: cannot be told\n        return \"components:not_recorded\"\n"
new = ""
tests = ["tests/test_latest.py"]
note = "an unrecorded derived figure and a recorded one fail with an AttributeError instead of a reason"

[[mutation]]
task = "p3-4"
file = "src/valor/latest.py"
old = "        if mine.get(name) != theirs.get(name):\n            return f\"component:{name}:{mine.get(name)}!={theirs.get(name)}\""
new = "        if mine.get(name) != theirs.get(name) and name != \"revenue\":\n            return f\"component:{name}:{mine.get(name)}!={theirs.get(name)}\""
tests = ["tests/test_latest.py"]
note = "a change of the revenue concept inside a derived line is not seen"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-4
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Dos salen `KILLED (error: …)`: la primera (`KeyError`, el mutante olvida `component_concepts` y la prueba lo pide) y la tercera (`AttributeError`, sin la guarda el código usa como diccionario el `None` de lo que no se guardó). Son legítimas: el mutante rompe el camino que la prueba cubre. El final dice `KILLS by assertion 2, by error 2, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/derive.py src/valor/latest.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(latest): the LTM and derived quarters compare the components of a derived line"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 5: Un año sin informe en mitad de la serie tiene su propio motivo

Carry-over 3 (m4 de la revisión final, M8 del Plan 2). Un año al que le falta el informe entre años que sí lo tienen (una serie 2019-2023 sin 2021) deja nulas las cifras que lo leen: el ROIC de 2022 usa el balance de 2021, el FCF de 2022 usa su circulante. Hoy el motivo sale `insufficient_history:ppe_net@2021`, que dice «historia corta» cuando la historia es larga y lo que falta es un informe. El hueco es honesto; el motivo engaña, y es el que acaba en la nota a pie de la tabla.

Decisiones fuera de la spec:

1. **El motivo nace en `Grid.v`, la hoja por la que entra toda cifra almacenada,** no en `windows.py`: la misma confusión afecta a cualquier métrica de un año que lee el anterior (ROIC, variación interanual), y arreglar solo las ventanas dejaría el motivo engañoso en las tablas de métricas anuales. Es el mismo patrón que `label_collision` en el Plan 2.
2. **Nombre `filing_missing`** (hoja) y `filing_missing:<cifra>` cuando se propaga, igual que `label_collision`. «Entre años que sí lo tienen» es: `Grid.years[0] < año < Grid.years[-1]`, con `Grid.years` los años con algún informe. Antes del primero, o después del último, el motivo sigue siendo `no_filing_for_year` (una historia corta de verdad).
3. **`windows.trim_history` no cambia:** solo recorta los años iniciales que son historia corta, y `filing_missing` nunca lo es. Una ventana con un hueco así queda anulada nombrando el motivo propio.

**Files:**
- Modify: `src/valor/model.py`, `src/valor/calc.py`, `tests/test_calc.py`, `tests/test_windows.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid.years`, `calc._null_from`.
- Produces: `valor.model.FILING_MISSING = "filing_missing"`; `Grid.v(line, year)` devuelve un `Val` nulo de motivo `filing_missing` para un año sin informe entre dos con informe; toda cifra que lo lee tiene el motivo `filing_missing:<cifra>`; `windows.mean_over` y `mean_meaningful` lo dejan pasar tal cual.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_calc.py`, añade al final:

```python
FILINGS = {"revenue": {2019: 10, 2020: 11, 2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13,
                       2023: 14}}


def test_a_year_with_no_filing_between_years_that_have_one_is_a_missing_filing_not_a_short_history():
    g = Grid(facts_of(FILINGS, years=[2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]  # 2021 is not a year with a report
    gap = g.v("revenue", 2021)
    assert (gap.value, gap.status, gap.reason) == (None, Status.MISSING, "filing_missing")
    out = calc("growth@2022", lambda before, now: now - before, gap, g.v("revenue", 2022))
    assert out.reason == "filing_missing:revenue@2021"
    assert calc("outer", lambda x: x, out).reason == out.reason  # the root cause travels up


def test_a_year_with_no_filing_before_the_first_or_after_the_last_is_still_a_short_history():
    lines = {"revenue": {2019: C(None, reason=NO_FILING_FOR_YEAR), 2020: 11, 2021: 12,
                         2022: C(None, reason=NO_FILING_FOR_YEAR)}}
    g = Grid(facts_of(lines, years=[2019, 2020, 2021, 2022]))
    assert g.years == [2020, 2021]
    assert g.v("revenue", 2019).reason == NO_FILING_FOR_YEAR
    assert g.v("revenue", 2022).reason == NO_FILING_FOR_YEAR
    assert calc("x", lambda a: a, g.v("revenue", 2019)).reason == "insufficient_history:revenue@2019"
```

En `tests/test_windows.py`, sustituye:

```python
import pytest

from valor.calc import Val, calc, missing
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
from valor.model import Flag, Status
```

por:

```python
import pytest
from metric_support import C, facts_of

from valor.calc import Grid, Val, calc, missing
from valor.metrics import growth
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
from valor.model import NO_FILING_FOR_YEAR, Flag, Status
```

En `tests/test_windows.py`, añade al final:

```python
def growth_pairs():
    """Revenue growth 2019-2023 of a company with no filing for 2021: 2019 has no prior year at
    all (a short history), 2022 would need the filing that is missing."""
    lines = {"revenue": {2018: C(None, reason=NO_FILING_FOR_YEAR), 2019: 10, 2020: 11,
                         2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13, 2023: 14}}
    g = Grid(facts_of(lines, years=[2018, 2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]
    return [(y, growth.yoy(g, y, growth.revenue, "revenue")) for y in g.years]


def test_a_missing_filing_in_the_middle_of_a_window_is_named_not_called_a_short_history():
    pairs = growth_pairs()
    assert pairs[0][1].reason == "insufficient_history:revenue@2018"  # 2019: truly no history
    out = mean_over("growth_mean", pairs)
    assert out.value is None and out.reason == "filing_missing:revenue@2021"
    assert out.detail == {"years_used": []}


def test_a_missing_filing_voids_an_average_of_a_ratio_too():
    out = mean_meaningful("growth_avg", growth_pairs())
    assert out.value is None and out.reason == "filing_missing:revenue@2021"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_windows.py -k "no_filing or missing_filing"
```

Esperado: `3 failed, 1 passed`: en dos, `insufficient_history:revenue@2021` donde se esperaba `filing_missing:revenue@2021` (las ventanas); en la otra, `no_filing_for_year` donde se esperaba `filing_missing`.

- [ ] **Step 3: Implementar**

En `src/valor/model.py`, sustituye:

```python
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
```

por:

```python
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
# The same absence BETWEEN two years that have a report: not a short history, a report that is
# missing (``Grid.v`` tells them apart).
FILING_MISSING = "filing_missing"
```

En `src/valor/calc.py`, sustituye:

```python
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Status
```

por:

```python
from valor.model import (
    FILING_MISSING,
    INSUFFICIENT_HISTORY,
    NO_FILING_FOR_YEAR,
    NOT_TAGGED,
    Fact,
    Flag,
    Status,
)
```

En `src/valor/calc.py`, sustituye:

```python
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
```

por:

```python
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:",
                          f"{FILING_MISSING}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
    if reason == FILING_MISSING:
        return Val(name, None, Status.MISSING, f"{FILING_MISSING}:{culprit.name}")
```

En `src/valor/calc.py`, sustituye:

```python
        fact = self._facts.get((line, year))
        return self._absent(line, year) if fact is None else from_fact(fact)
```

por:

```python
        fact = self._facts.get((line, year))
        if fact is None:
            return self._absent(line, year)
        found = from_fact(fact)
        if found.reason == NO_FILING_FOR_YEAR and self.years and self.years[0] < year < self.years[-1]:
            # no report for a year between two that have one: a report is missing, not a short history
            return Val(found.name, None, found.status, FILING_MISSING)
        return found
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_calc.py tests/test_windows.py tests/test_growth.py tests/test_analysis.py tests/test_graham.py tests/test_golden_real.py tests/test_golden_walmart.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida. Si alguna prueba antigua esperaba `insufficient_history` para un año intermedio, el motivo correcto es ahora `filing_missing` y se corrige en esa prueba.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "self.years and self.years[0] < year < self.years[-1]:"
new = "self.years:"
tests = ["tests/test_calc.py"]
note = "every year without a filing is a missing filing, a real short history too"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "self.years[0] < year < self.years[-1]:"
new = "self.years[0] < year <= self.years[-1] + 1:"
tests = ["tests/test_calc.py"]
note = "the year after the last report is a missing filing"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = '                          f"{FILING_MISSING}:")):'
new = "                          )):"
tests = ["tests/test_calc.py", "tests/test_windows.py"]
note = "a missing-filing reason is wrapped again by the next metric"

[[mutation]]
task = "p3-5"
file = "src/valor/calc.py"
old = "    if reason == FILING_MISSING:\n        return Val(name, None, Status.MISSING, f\"{FILING_MISSING}:{culprit.name}\")\n"
new = ""
tests = ["tests/test_calc.py", "tests/test_windows.py"]
note = "the leaf reason is not turned into the named one"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-5
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/model.py src/valor/calc.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(calc): a missing filing in the middle of a series has its own reason"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 6: Una sola guarda de «deuda sin etiquetar con intereses»

Carry-over 4 (m6 de la revisión final). La pregunta «¿declara el emisor intereses de deuda, o de una forma que no sabemos leer?» está escrita dos veces con el mismo predicado (`blocks.financial_debt` y `graham._long_term_debt`) y una tercera vez es su ENTRADA en lo intermedio (`latest._balance` mete el gasto por intereses en la cuadrícula del balance intermedio para que dispare la guarda de `blocks`). Hoy coinciden; el riesgo es que alguien cambie una y no la otra, y el efecto sería una deuda tomada como 0 ✓J en un sitio y un hueco en otro.

Decisiones fuera de la spec:

1. **Un predicado, `blocks.debt_interest_reported(g, y)`,** que usan los dos. Se queda en `blocks.py` (Graham ya importa `_judged` de ahí). Cada uno conserva su condición de disparo: `financial_debt` solo cuando faltan las dos deudas, Graham con la deuda a largo plazo sola (más conservadora a propósito; el comentario lo dice).
2. **`latest._balance` no se toca,** porque no repite el predicado: aporta el dato. Se fija su coherencia con una prueba que pasa los mismos casos por `latest._balance` + `blocks.financial_debt` y por `graham._long_term_debt`.

**Files:**
- Modify: `src/valor/metrics/blocks.py`, `src/valor/metrics/graham.py`, `tests/test_blocks.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `Grid.v("interest_expense_debt", y)`.
- Produces: `valor.metrics.blocks.debt_interest_reported(g: Grid, y: int) -> bool`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_blocks.py`, sustituye:

```python
from metric_support import C, grid

from valor.chart import load_chart
from valor.metrics.blocks import (
    capital_employed,
    financial_debt,
```

por:

```python
from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, grid

from valor.chart import load_chart, load_us_gaap
from valor.latest import SYNTHETIC_YEAR, _balance
from valor.metrics.blocks import (
    capital_employed,
    debt_interest_reported,
    financial_debt,
```

En `tests/test_blocks.py`, sustituye:

```python
from valor.model import Flag, Status
```

por:

```python
from valor.metrics.graham import _long_term_debt
from valor.model import Fact, Flag, Source, Status
```

En `tests/test_blocks.py`, añade al final:

```python
# interest on debt: a positive amount, a zero, not tagged at all, tagged but unusable (a conflict)
INTEREST_CASES = [
    pytest.param(C(7), True, id="interest paid"),
    pytest.param(C(0), False, id="zero interest"),
    pytest.param(C(None), False, id="not tagged"),
    pytest.param(C(None, Status.CONFLICT, reason="conflict:concepts"), True, id="unusable"),
]


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_the_filer_reports_interest_on_debt_when_it_is_paid_or_cannot_be_read(interest, reported):
    g = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert debt_interest_reported(g, 2023) is reported


def interim_financial_debt(interest):
    """The debt of an interim balance sheet that tags none, with the last fiscal year's interest."""
    end = date(2022, 9, 30)
    at = [Fact("c", "cash", 2022, end.isoformat(), Source.SEC_XBRL, Status.OFFICIAL,
               value=Decimal(5), unit="USD", currency="USD", concept="us-gaap:Cash",
               flags=(Flag.INTERIM,))]
    last_year = {}
    if interest.value is not None or interest.status != Status.OFFICIAL:
        last_year["interest_expense_debt"] = Fact(
            "c", "interest_expense_debt", 2021, "2021-12-31", Source.SEC_XBRL, interest.status,
            value=None if interest.value is None else Decimal(str(interest.value)),
            reason=interest.reason, unit="USD", currency="USD")
    grid_ = _balance(at, end, load_us_gaap()[0], 9, last_year)
    return financial_debt(grid_, SYNTHETIC_YEAR)


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_annual_interim_and_graham_debt_agree_on_whether_untagged_debt_is_a_gap(interest, reported):
    annual = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert (financial_debt(annual, 2023).value is None) is reported
    assert (_long_term_debt(annual, 2023).value is None) is reported
    assert (interim_financial_debt(interest).value is None) is reported


def test_the_financial_debt_guard_only_fires_when_both_debt_lines_are_untagged():
    g = grid({"st_debt": [None, None], "lt_debt": [80, 70], "interest_expense_debt": [5, 5]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 70 and Flag.JUDGEMENT in debt.flags  # the missing line is a judged zero
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_blocks.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'debt_interest_reported' from 'valor.metrics.blocks'` (todo el fichero falla en la importación).

- [ ] **Step 3: Implementar**

En `src/valor/metrics/blocks.py`, sustituye:

```python
def financial_debt(g: Grid, y: int) -> Val:
```

por:

```python
def debt_interest_reported(g: Grid, y: int) -> bool:
    """Does the filer report interest on debt, or in a way that cannot be read? Then an untagged
    debt line is a gap ("no lo sé"), never an assumed zero. The one guard ``financial_debt``, the
    Graham liquidity test and the interim balance sheet (``latest._balance`` supplies the interest
    fact, this reads it) all use.

    Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
    InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
    interest cannot rule debt out. The cost: a debt-free filer whose total holds other finance
    costs gets a gap (pinned in tests/test_interest_totals.py). Unusable (a conflict, an unmapped
    concept) is not "no interest" either."""
    interest = g.v("interest_expense_debt", y)
    return (interest.value is not None and interest.value > 0) or (
        interest.value is None and interest.reason != NOT_TAGGED)


def financial_debt(g: Grid, y: int) -> Val:
```

En `src/valor/metrics/blocks.py`, sustituye:

```python
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        # Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
        # InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
        # interest cannot rule debt out, and a gap ("no lo sé") beats an assumed-zero debt. The cost: a
        # debt-free filer whose total holds other finance costs gets a gap here (pinned in
        # tests/test_interest_totals.py).
        # reported, or unusable (a conflict, an unmapped concept): either way not "no interest"
        if (interest.value is not None and interest.value > 0) or (
                interest.value is None and interest.reason != NOT_TAGGED):
            return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                                 "(not_tagged_but_interest_expense_reported)")
```

por:

```python
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                             "(not_tagged_but_interest_expense_reported)")
```

En `src/valor/metrics/graham.py`, sustituye:

```python
from valor.metrics.blocks import _judged
```

por:

```python
from valor.metrics.blocks import _judged, debt_interest_reported
```

En `src/valor/metrics/graham.py`, sustituye:

```python
    if found.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        # Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
        # InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
        # interest cannot rule debt out, and a gap ("no lo sé") beats an assumed-zero debt. The cost: a
        # debt-free filer whose total holds other finance costs gets a gap here (pinned in
        # tests/test_interest_totals.py).
        if (interest.value is not None and interest.value > 0) or (
                interest.value is None and interest.reason != NOT_TAGGED):
            return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                           "(not_tagged_but_interest_expense_reported)")
    return _judged(g.opt("lt_debt", y))
```

por:

```python
    if found.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                       "(not_tagged_but_interest_expense_reported)")
    return _judged(g.opt("lt_debt", y))
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_blocks.py tests/test_interest_totals.py tests/test_graham.py tests/test_latest.py tests/test_golden_peers.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida (si `NOT_TAGGED` queda sin usar en `blocks.py` o `graham.py`, `ruff` lo dirá: `NOT_TAGGED` se sigue usando en ambos).

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    return (interest.value is not None and interest.value > 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
new = "    return interest.value is not None and interest.value > 0"
tests = ["tests/test_blocks.py"]
note = "an unusable interest (a conflict) is read as no interest"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    return (interest.value is not None and interest.value > 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
new = "    return (interest.value is not None and interest.value >= 0) or (\n        interest.value is None and interest.reason != NOT_TAGGED)"
tests = ["tests/test_blocks.py"]
note = "a zero interest counts as interest paid"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/graham.py"
old = "    if found.reason == NOT_TAGGED and debt_interest_reported(g, y):"
new = "    if found.reason == NOT_TAGGED and not debt_interest_reported(g, y):"
tests = ["tests/test_blocks.py"]
note = "Graham's liquidity test reads the guard the wrong way round"

[[mutation]]
task = "p3-6"
file = "src/valor/metrics/blocks.py"
old = "    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):"
new = "    if short.reason == NOT_TAGGED and debt_interest_reported(g, y):"
tests = ["tests/test_blocks.py", "tests/test_interest_totals.py"]
note = "the financial-debt guard fires on the short-term line alone"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-6
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/metrics/blocks.py src/valor/metrics/graham.py tests/test_blocks.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "refactor(metrics): one guard for untagged debt with interest reported"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 7: El balance intermedio y los ratios LTM en el informe (`latest_balance`, `latest_market`)

Carry-over 6 (m5 y m7 de la revisión final). Hoy `valor latest` calcula el balance intermedio (deuda, liquidez, deuda neta, ratio corriente, activo total) y los ratios sobre los últimos doce meses (`per_cap_ltm`, `adjusted_ev`, `ev_ebit_ltm`, `ev_with_leases`, `fcf_yield_ltm`), pero `report-tables` solo pinta trimestre, acumulado y LTM de flujos: los ratios LTM y la rentabilidad FCF sobre el LTM, que la spec pide (líneas 555-556), no llegan a ninguna tabla y por tanto no pueden entrar en una nota. La **cobertura de intereses** ya se pinta (en `metrics_solidity` y en `summary_figures`); el motor no calcula una cobertura LTM, y la spec tampoco la pide. Lo que falta es fijarla con una prueba, para que nadie la quite sin que salte algo.

Decisiones fuera de la spec:

1. **Dos tablas nuevas, `latest_balance` y `latest_market`,** a continuación de `latest_ltm` en `TABLE_ORDER`. Aparecen solo cuando hay informe intermedio (como las otras `latest_*`). `latest_market` es la variante LTM de `market`: lleva el precio y la fecha de la cotización (la misma cotización, tomada de `analysis["market"]`), el desfase del balance y el aviso de datos pendientes.
2. **Si el balance intermedio no existe** (`balance_sheet` trae solo `{date, reason}`), la tabla sale con todas las filas en `—` y una sola nota con el motivo, en lugar de desaparecer: un hueco se dice, no se esconde.
3. **El aviso de `per_share_guard` no se repite** en `latest_market`: lo que rechaza es el PER de los informes, y el PER LTM se construye sobre la capitalización.
4. **No se añade a esta tarea la explicación de las notas de juicio** (`floor_binds`, `left_out:YYYY`, `basis_break:...`...) bajo un ✓J: cambiaría los bytes de todas las tablas ya fijadas y el criterio de qué se explica pertenece a «Lo que no sé» (Plan 4). Queda en «Lo que este plan deja fuera».
5. **Las dos filas de VE de `latest_market` dicen de qué balance son.** Se llaman «VE ajustado, balance intermedio (M)» y «VE con arrendamientos, balance intermedio (M)»: `market` imprime filas con los nombres «VE ajustado (M)» y «VE con arrendamientos (M)» y cifras distintas (la de `market` usa el último balance anual; la de `latest_market`, el intermedio), y la spec pide las dos variantes «both labelled». Que se llamen distinto evita que una cifra de una tabla se tome por la de la otra.

**Files:**
- Modify: `src/valor/report.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tests/test_golden_latest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `latest()["balance_sheet"]` (`{date, financial_debt, liquid, net_debt, current_ratio, total_assets}` o `{date, reason}`), `latest()["market"]` (`shares`, `market_cap`, `per_cap_ltm`, `adjusted_ev`, `ev_ebit_ltm`, `ev_with_leases`, `fcf_yield_ltm`), `_price_line`, `_balance_lines`, `table`, `figure`.
- Produces: `report.latest_balance_table(latest) -> str`, `report.latest_market_table(latest, analysis) -> str`, `report.latest_market_tables(latest, analysis) -> dict[str, str]` (vacío sin informe intermedio), `BALANCE_ROWS`, `LATEST_MARKET_ROWS`, y los nombres `latest_balance` y `latest_market` en `TABLE_ORDER` y en `report_tables`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_report.py`, sustituye:

```python
    graham_table,
    latest_tables,
```

por:

```python
    graham_table,
    latest_market_tables,
    latest_tables,
```

En `tests/test_report.py`, sustituye:

```python
def latest_stub(ytd=True):
```

por:

```python
def interim_cell(value, mark="QJ"):
    out = cell(value, mark)
    out["detail"] = {"balance_sheet_date": "2026-06-27", "lag_months": "3.8"}
    return out


def latest_stub(ytd=True):
```

En `tests/test_report.py`, sustituye:

```python
    return {"available": True, "currency": "USD",
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}}}
```

por:

```python
    return {"available": True, "currency": "USD", "xbrl_lag": None,
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}},
            "balance_sheet": {"date": "2026-06-27", "financial_debt": cell(80_000_000),
                              "liquid": cell(50_000_000), "net_debt": cell(30_000_000),
                              "current_ratio": cell("1.4"), "total_assets": cell(900_000_000)},
            "market": {"per_share_guard": None, "shares": cell(100_000_000, "✓"),
                       "market_cap": cell(1_000_000_000, "Q"), "per_cap_ltm": cell("12.5", "Q"),
                       "adjusted_ev": interim_cell(1_030_000_000),
                       "ev_ebit_ltm": interim_cell("9.5"),
                       "ev_with_leases": interim_cell(1_060_000_000),
                       "fcf_yield_ltm": interim_cell("0.05")}}
```

En `tests/test_report.py`, añade al final:

```python
BALANCE_PIN = "\n".join([
    "<!-- valor-table:latest_balance -->",
    "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**",
    "",
    "| Línea | Valor |",
    "|---|---:|",
    "| Deuda financiera | 80,0 ✓ |",
    "| Liquidez | 50,0 ✓ |",
    "| Deuda financiera neta | 30,0 ✓ |",
    "| Ratio corriente | 1,4x ✓ |",
    "| Activo total | 900,0 ✓ |",
    "<!-- /valor-table:latest_balance -->"])
LTM_MARKET_PIN = "\n".join([
    "<!-- valor-table:latest_market -->",
    "**Ratios a precio de hoy sobre los últimos doce meses (USD)**",
    "",
    "| Ratio | Valor |",
    "|---|---:|",
    "| Acciones (M) | 100,0 ✓ |",
    "| Capitalización (M) | 1.000,0 Q |",
    "| PER (últimos doce meses) | 12,5x Q |",
    "| VE ajustado, balance intermedio (M) | 1.030,0 QJ |",
    "| VE / EBIT (últimos doce meses) | 9,5x QJ |",
    "| VE con arrendamientos, balance intermedio (M) | 1.060,0 QJ |",
    "| Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses) | 5,0 % QJ |",
    "",
    "- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente "
    "(price_given_by_hand, price_not_checked)",
    "- Balance del 2026-06-27 (desfase de 3,8 meses respecto al precio): "
    "VE ajustado, balance intermedio (M); "
    "VE / EBIT (últimos doce meses); VE con arrendamientos, balance intermedio (M); "
    "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)",
    "<!-- /valor-table:latest_market -->"])


def test_the_interim_balance_and_the_ltm_ratios_are_two_tables_after_the_ltm_flows():
    tables = latest_market_tables(latest_stub(), market_world())
    assert list(tables) == ["latest_balance", "latest_market"]
    assert tables["latest_balance"] == BALANCE_PIN
    assert tables["latest_market"] == LTM_MARKET_PIN
    order = list(TABLE_ORDER)
    assert order[order.index("latest_ltm") + 1:order.index("latest_ltm") + 3] == [
        "latest_balance", "latest_market"]
    assert latest_market_tables({"available": False, "note": "no interim"}, market_world()) == {}


def test_a_negative_interim_net_debt_is_net_cash():
    latest = latest_stub()
    latest["balance_sheet"]["net_debt"] = cell(-10_000_000)
    assert "| Deuda financiera neta | Caja neta 10,0 ✓ |" in latest_market_tables(
        latest, market_world())["latest_balance"]


def test_without_an_interim_balance_sheet_every_row_is_a_gap_with_the_one_reason():
    latest = latest_stub()
    latest["balance_sheet"] = {"date": "2026-06-27", "reason": "no_interim_balance_sheet"}
    text = latest_market_tables(latest, market_world())["latest_balance"]
    rows = [x for x in text.splitlines() if x.startswith("| ") and "Línea" not in x]
    assert len(rows) == 5 and all(x.endswith("| — [1] |") for x in rows)
    assert text.count("- [1] no_interim_balance_sheet") == 1 and "[2]" not in text


def test_an_ev_that_is_a_gap_makes_its_ratios_gaps_and_leaves_no_balance_line():
    latest = latest_stub()
    gap = cell(None, reason="missing_input:marketable_current@interim")
    latest["market"].update(adjusted_ev=gap, ev_ebit_ltm=gap, ev_with_leases=gap, fcf_yield_ltm=gap)
    text = latest_market_tables(latest, market_world())["latest_market"]
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in text
    assert "- [1] missing_input:marketable_current@interim" in text
    assert "| Capitalización (M) | 1.000,0 Q |" in text and "Balance del" not in text


def test_the_ltm_ratios_say_when_the_latest_filing_is_not_in_the_data_yet():
    latest = latest_stub()
    latest["xbrl_lag"] = {"form": "10-Q", "filed": "2026-08-01"}
    assert "- Datos pendientes: el 10-Q presentado el 2026-08-01 aún no está en los datos XBRL" in (
        latest_market_tables(latest, market_world())["latest_market"])

```

En `tests/test_report_golden.py`, sustituye:

```python
import pytest
from golden_support import golden_cache
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli
```

por:

```python
import pytest
from golden_support import M, golden_cache
from golden_tables import APPLE_FY2025, KO_FY2025
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli
```

En `tests/test_report_golden.py`, sustituye:

```python
    assert answer["order"][-5:] == ["latest_quarter", "latest_ytd", "latest_ltm", "graham", "compare"]
```

por:

```python
    assert answer["order"][-7:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                                    "latest_market", "graham", "compare"]
```

En `tests/test_report_golden.py`, añade al final:

```python
def number(text):
    """A figure printed in Spanish format, read back."""
    return D(text.replace(".", "").replace(",", "."))


def test_apple_ltm_ratios_are_the_hand_calculation_on_the_interim_balance_sheet(report):
    tables = report[0]["AAPL"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(250) * D(14_594_180_000)  # the price against the share count of the 10-Q cover
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    # profit of the last twelve months: FY2025 + nine months - the same nine months a year ago
    profit = (D(APPLE_FY2025["net_profit_attrib"][2025]) + 101_464 - 84_544) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    # the yield is the free cash flow of the last twelve months (136.683 M) over the EV that counts
    # the leases, which the same table prints
    leases_ev = re.search(r"\| VE con arrendamientos, balance intermedio \(M\) \| ([\d.,]+) QJ", market)
    ev = number(leases_ev[1]) * M
    assert ev > cap
    assert (f"| Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses) | "
            f"{spanish(D(136_683) * M / ev * 100, 1)} % QJ") in market
    assert "- Balance del 2026-06-27 (desfase de" in market
    assert balance.splitlines()[1] == (
        "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**")
    assert "| Activo total | 383.266,0 ✓ |" in balance  # printed in the 10-Q


def test_coca_cola_ltm_ratios_are_gaps_that_name_the_interim_concept_and_the_balance_too(report):
    tables = report[0]["KO"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(70) * D(4_302_482_418)
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    profit = (D(KO_FY2025["net_profit_attrib"][2025]) + 3_924 - 3_330) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    reason = "missing_input:marketable_current@interim(ambiguous_concept:us-gaap:MarketableSecurities)"
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in market
    assert f"- [1] {reason}" in market and "Balance del" not in market
    assert "| Activo total | 104.217,0 ✓ |" in balance
    assert "| Liquidez | — [2] |" in balance and "| Deuda financiera neta | — [2] |" in balance
    assert f"- [2] {reason}" in balance


def test_the_interest_cover_of_every_year_is_in_the_solidity_table_and_the_last_in_the_summary(report):
    tables, metrics = report[0]["AAPL"]["tables"], report[3]
    series = metrics["series"]["solidity"]["interest_cover"]
    row = next(x for x in tables["metrics_solidity"].splitlines()
               if x.startswith("| Cobertura de intereses |"))
    cells = [c.strip() for c in row.strip("|").split("|")[1:]]
    assert len(cells) == len(metrics["fiscal_years"])
    for text, year in zip(cells, metrics["fiscal_years"], strict=True):
        cover = series[str(year)]
        if cover["value"] is None:
            assert text.startswith("— ["), year
        else:
            assert text == f"{spanish(D(cover['value']), 1)}x {cover['mark']}", year
    for name in ("AAPL", "KO"):  # the summary shows the last year's, the same as the table
        shown = report[0][name]["tables"]
        last = next(x for x in shown["metrics_solidity"].splitlines()
                    if x.startswith("| Cobertura de intereses |")).strip("|").split("|")[-1].strip()
        assert f"| Cobertura de intereses | {last.split(' [')[0]}" in shown["summary_figures"]  # [n]: own
```

En `tests/test_golden_peers.py`, sustituye:

```python
               "latest_ltm", "graham", "compare"]
```

por:

```python
               "latest_ltm", "latest_balance", "latest_market", "graham", "compare"]
```

En `tests/test_golden_peers.py`, sustituye:

```python
def test_the_report_tables_are_seventeen_anchored_blocks_and_the_same_every_time(built):
```

por:

```python
def test_the_report_tables_are_nineteen_anchored_blocks_and_the_same_every_time(built):
```

En `tests/test_golden_peers.py`, sustituye:

```python
    assert got["order"] == TABLE_NAMES  # the sixteen of every report plus `restatements`
```

por:

```python
    assert got["order"] == TABLE_NAMES  # the eighteen of every report plus `restatements`
```

En `tests/test_golden_latest.py`, sustituye:

```python
from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026
```

por:

```python
import pytest
from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026

from valor.report import BALANCE_ROWS, LATEST_MARKET_ROWS
```

En `tests/test_golden_latest.py`, añade al final:

```python
@pytest.mark.parametrize("ticker", ["AAPL", "KO", "WMT"])
def test_the_report_has_a_row_for_every_figure_of_the_interim_balance_and_the_ltm_ratios(
        capsys, tmp_path, ticker):
    out = latest_of(capsys, tmp_path, ticker)
    assert {k for k in out["balance_sheet"] if k != "date"} == {k for k, _, _ in BALANCE_ROWS}
    assert {k for k in out["market"] if k != "per_share_guard"} == {
        k for k, _, _ in LATEST_MARKET_ROWS}
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_golden.py tests/test_golden_latest.py tests/test_golden_peers.py 2>&1 | tail -8
```

Esperado: `2 errors` de recogida: `ImportError: cannot import name 'latest_market_tables' from 'valor.report'` en `test_report.py` e `ImportError ... 'BALANCE_ROWS'` en `test_golden_latest.py`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

```python
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "graham",
    "compare")
```

por:

```python
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
    "latest_market", "graham", "compare")
```

En `src/valor/report.py`, sustituye:

```python
# ---- Graham and the competition --------------------------------------------------------------
```

por:

```python
BALANCE_ROWS = (
    ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
    ("net_debt", "Deuda financiera neta", "net_millions"), ("current_ratio", "Ratio corriente", "times"),
    ("total_assets", "Activo total", "millions"))
LATEST_MARKET_ROWS = (
    ("shares", "Acciones (M)", "millions"), ("market_cap", "Capitalización (M)", "millions"),
    ("per_cap_ltm", "PER (últimos doce meses)", "times"),
    ("adjusted_ev", "VE ajustado, balance intermedio (M)", "millions"),
    ("ev_ebit_ltm", "VE / EBIT (últimos doce meses)", "times"),
    ("ev_with_leases", "VE con arrendamientos, balance intermedio (M)", "millions"),
    ("fcf_yield_ltm", "Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)", "pct"))
EV_BASED_LATEST = ("adjusted_ev", "ev_ebit_ltm", "ev_with_leases", "fcf_yield_ltm")


def _gap(reason: str) -> dict[str, Any]:
    return {"value": None, "reason": reason}


def latest_balance_table(latest: dict[str, Any]) -> str:
    """The interim balance sheet: debt, liquidity and assets at the date of the report. When the
    record has no balance sheet of that date, every row is a gap with the one reason."""
    balance, notes = latest["balance_sheet"], Notes()
    rows = [[label, figure(balance.get(key) or _gap(balance.get("reason", "not_computed")), kind,
                           notes)] for key, label, kind in BALANCE_ROWS]
    return table("latest_balance",
                 f"Balance intermedio del {clean(balance['date'])} (millones de {latest['currency']}; "
                 "cifras intermedias no auditadas)", ["Línea", "Valor"], rows, notes)


def latest_market_table(latest: dict[str, Any], analysis: dict[str, Any]) -> str:
    """The current-price ratios on the last twelve months, the variant of the ``market`` table
    (which is on the last fiscal year); the price is the one of ``analysis``, the same quote. The
    per-share guard is not repeated: it refuses the PER of the reports, and this one is built over
    the market capitalization."""
    market, notes = latest["market"], Notes()
    rows = [[label, figure(market[key], kind, notes)] for key, label, kind in LATEST_MARKET_ROWS]
    ev_based = [(label, market[key]) for key, label, _ in LATEST_MARKET_ROWS if key in EV_BASED_LATEST]
    extra = [*_price_line({"market": analysis["market"], "xbrl_lag": latest.get("xbrl_lag")},
                          [cell for _, cell in ev_based]),
             *_balance_lines(ev_based)]
    return table("latest_market", f"Ratios a precio de hoy sobre los últimos doce meses "
                                  f"({latest['currency']})", ["Ratio", "Valor"], rows, notes, extra)


def latest_market_tables(latest: dict[str, Any], analysis: dict[str, Any]) -> dict[str, str]:
    """The interim balance sheet and the LTM ratios; none when there is no interim report."""
    if not latest.get("available"):
        return {}
    return {"latest_balance": latest_balance_table(latest),
            "latest_market": latest_market_table(latest, analysis)}


# ---- Graham and the competition --------------------------------------------------------------
```

En `src/valor/report.py`, sustituye:

```python
                             "market": market_table(analysis), **latest_tables(latest),
                             "graham": graham_table(graham)}
```

por:

```python
                             "market": market_table(analysis), **latest_tables(latest),
                             **latest_market_tables(latest, analysis),
                             "graham": graham_table(graham)}
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_latest.py tests/test_golden_peers.py tests/test_golden_tables.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "    (\"ev_with_leases\", \"VE con arrendamientos, balance intermedio (M)\", \"millions\"),\n    (\"fcf_yield_ltm\", \"Rentabilidad FCF sobre VE con arrendamientos (últimos doce meses)\", \"pct\"))\n"
new = "    (\"ev_with_leases\", \"VE con arrendamientos, balance intermedio (M)\", \"millions\"),\n)\n"
tests = ["tests/test_report.py", "tests/test_golden_latest.py"]
note = "the free cash flow yield of the last twelve months is not rendered"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "(\"net_debt\", \"Deuda financiera neta\", \"net_millions\"), (\"current_ratio\""
new = "(\"net_debt\", \"Deuda financiera neta\", \"millions\"), (\"current_ratio\""
tests = ["tests/test_report.py"]
note = "a negative interim net debt is shown as a negative figure, not as net cash"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "balance.get(key) or _gap(balance.get(\"reason\", \"not_computed\"))"
new = "balance.get(key)"
tests = ["tests/test_report.py"]
note = "a missing interim balance sheet loses its reason"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "             *_balance_lines(ev_based)]\n    return table(\"latest_market\""
new = "             ]\n    return table(\"latest_market\""
tests = ["tests/test_report.py", "tests/test_report_golden.py"]
note = "the balance sheet date and its lag behind the quote are not said under the LTM ratios"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "\"xbrl_lag\": latest.get(\"xbrl_lag\")}"
new = "\"xbrl_lag\": None}"
tests = ["tests/test_report.py"]
note = "the pending-filing warning is lost under the LTM ratios"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "\"latest_ltm\", \"latest_balance\",\n    \"latest_market\", \"graham\", \"compare\")"
new = "\"latest_ltm\", \"latest_market\",\n    \"latest_balance\", \"graham\", \"compare\")"
tests = ["tests/test_golden_peers.py", "tests/test_report.py"]
note = "the LTM ratios come before the interim balance sheet they rest on"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "        (\"Cobertura de intereses\", \"times\", series[\"solidity\"][\"interest_cover\"][last]),\n"
new = ""
tests = ["tests/test_report_golden.py"]
note = "the summary drops the interest cover of the last year"

[[mutation]]
task = "p3-7"
file = "src/valor/report.py"
old = "        (\"interest_cover\", \"Cobertura de intereses\", \"times\"),\n"
new = ""
tests = ["tests/test_report_golden.py"]
note = "the solidity table drops the interest cover of every year"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-7
```

Esperado: ocho líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: StopIteration)`: la de la tabla de solidez que pierde la cobertura de intereses de cada año; la prueba busca esa fila con `next(...)` y, al faltar, lo que ve es la excepción, no una aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/report.py tests/test_report.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_golden_latest.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): interim balance sheet and LTM ratios as tables"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 8: Tablas que caben en una página: el motor las parte

La spec (líneas 839-846) dice que ninguna tabla se parte entre páginas y que, si una no cabe ni apaisada, **la parte el motor, no la paginación**, en límites contables fijos (el balance en activo / resto, el flujo de caja en explotación / inversión / financiación), y cada parte es una tabla completa con su pie, cabecera, unidades y marcas. El spike 0004 (línea «The renderer cuts any table longer than a page into sections») lo ponía en el renderizador: **manda la spec**, porque `check-note` compara las tablas de la nota byte a byte con `report-tables` y un corte hecho después del motor no estaría en la nota. Hoy el motor entrega la tabla entera: en los datos congelados, las reexpresiones de Coca-Cola son 55 filas y su balance (29 filas y notas largas) no cabe en una página apaisada.

Decisiones fuera de la spec:

1. **Qué es «no cabe»: un presupuesto de líneas del bloque ya renderizado** (`BLOCK_BUDGET = 40`, `block_lines`): el pie, la cabecera, una línea por fila y cada nota o línea extra por su longitud (110 caracteres por línea impresa). Se midió contra WeasyPrint en una página A4 apaisada con la hoja de estilos de T14 (tablas anchas a 7 pt, DejaVu Sans): caben 43 líneas de tabla, es decir 37 filas con 3 notas; 40 deja tres líneas de margen para una nota que se parte. **Las constantes de esa hoja de estilos son las de la medida**: T14 la fija con una prueba (`test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`) y T16 comprueba el presupuesto con el PDF real de cuatro empresas (subir `BLOCK_BUDGET` a 60 hace fallar `check-pdf` en Coca-Cola).
2. **Cortes en límites contables cuando se puede:** `SECTION_ENDS` (balance tras `total_assets`; flujo de caja tras `sbc`, `cfi` y `cff`; resultados tras `ebit` y `net_profit_attrib`). Si una sección sola no cabe, se corta por filas; las reexpresiones se cortan entre líneas (los años de una misma línea no se separan).
3. **Nombres `<tabla>_<n>`** solo cuando hay más de una parte; una tabla que cabe conserva su nombre y sus bytes (los informes que ya cabían no cambian). El orden del informe se mantiene por el nombre base (`table_base`). Cada parte numera sus notas desde 1 y el pie de la última lleva las líneas de cierre (`Sin dato en ningún año`, ASC 606...), que se cuentan en el peso de todas las partes (lado seguro).
4. **Solo se parten** `accounts_*`, `metrics_*` y `restatements`, que son los que crecen con los datos. `summary_figures`, `market`, `graham`, `latest_*`, `compare` y `metrics_stability` tienen un tamaño acotado por el motor; si alguna llegase a no caber, `check-pdf` (T15) la rechaza y se parte entonces.
5. **`restatements_table` pasa a `restatements_tables`** (devuelve un diccionario, vacío si no hay reexpresiones). Los tests que usaban el nombre viejo pasan por un ayudante `restated_one`.

**Files:**
- Create: `tests/test_report_paging.py`
- Modify: `src/valor/report.py`, `tests/test_report.py`, `tests/test_report_golden.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.Notes`, `report.table`, `report.figure`.
- Produces: `report.paged(name, caption, header, rows, extra=(), ends=(), text_columns=()) -> dict[str, str]`, `report.block_lines(block: str) -> int`, `report.table_base(name: str) -> str`, `report.restatements_tables(accounts) -> dict[str, str]`, `BLOCK_BUDGET`, `SECTION_ENDS`, y `Row = Callable[[Notes], list[str]]`. `report_tables` devuelve las partes en el orden de su tabla base. T9 (run.json) y T14 (PDF) tratan todos los nombres de tabla como cadenas `[a-z0-9_]+` sin suponer cuáles existen.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Primero se cambia el nombre de la función en las pruebas existentes (el ayudante `restated_one` se define más abajo):

```bash
sed -i 's/\brestatements_table(/restated_one(/g' tests/test_report.py
```

Fichero `tests/test_report_paging.py`:

```python
"""Tables that do not fit one page are cut by the engine into parts, each a complete table."""

import re

from test_report import cell, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    accounts_tables,
    block_lines,
    paged,
    report_tables,
    restatements_tables,
    table_base,
)

HEADER = ["Línea", "2023"]


def plain(label, note=None):
    """A row that points to a footnote of its own when it has a note."""
    def build(notes):
        return [label, "1,0 ✓" + (f" [{notes.ref(note)}]" if note else "")]
    return build


def labels(block):
    return [x.split("|")[1].strip() for x in block.splitlines() if x.startswith("| ")][1:]


def test_a_table_that_fits_is_one_table_with_its_own_name():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(10)], ["Nota final"])
    assert list(out) == ["t"]
    assert out["t"].startswith("<!-- valor-table:t -->\n**Cuenta (M)**\n")
    assert out["t"].endswith("- Nota final\n<!-- /valor-table:t -->")


def test_a_table_with_no_rows_is_still_one_table():
    assert list(paged("t", "Cuenta (M)", HEADER, [])) == ["t"]


def test_a_long_table_is_cut_into_complete_parts_that_keep_the_rows_in_order():
    rows = [plain(f"r{i}") for i in range(90)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert list(out) == ["t_1", "t_2", "t_3"]
    assert [labels(b) for b in out.values()] == [
        [f"r{i}" for i in range(0, 37)], [f"r{i}" for i in range(37, 74)], [f"r{i}" for i in range(74, 90)]]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    assert [b.splitlines()[1] for b in out.values()] == [
        "**Cuenta (M) — parte 1 de 3**", "**Cuenta (M) — parte 2 de 3**", "**Cuenta (M) — parte 3 de 3**"]
    assert all("| Línea | 2023 |" in b for b in out.values())  # every part has its header


def test_the_parts_are_cut_at_the_boundary_when_the_sections_fit():
    rows = [plain(f"r{i}") for i in range(45)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ends=(20,))
    assert [len(labels(b)) for b in out.values()] == [20, 25]


def test_a_section_too_long_on_its_own_is_cut_by_rows():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(45)], ends=(44,))
    assert [len(labels(b)) for b in out.values()] == [37, 8]


def test_the_notes_weigh_and_each_part_numbers_its_own():
    rows = [plain(f"r{i}", note=f"reason {i}") for i in range(30)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert len(out) > 1 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    second = out["t_2"].splitlines()
    first_row = next(x for x in second if x.startswith("| r"))
    assert first_row.endswith("| 1,0 ✓ [1] |") and any(
        x.startswith("- [1] reason ") for x in second)  # numbered again from one
    kept = [x for b in out.values() for x in re.findall(r"^- \[\d+\] (reason \d+)$", b, re.M)]
    assert kept == [f"reason {i}" for i in range(30)]  # every note in exactly one part


def test_a_long_note_weighs_by_its_length():
    block = "| a |\n|---|\n| b |\n- [1] " + "x" * 300
    assert block_lines(block) == 2 + 1 + 1 + 3  # caption, header, row, 306 characters in three lines


def test_the_closing_lines_go_in_the_last_part_only():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(60)], ["Nota final"])
    assert [b.count("- Nota final") for b in out.values()] == [0, 1]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())


def test_the_closing_lines_count_toward_the_page_of_the_part_that_carries_them():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(37)], ["x" * 300])
    assert len(out) == 2 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())  # 37 rows fit alone


def test_the_name_of_a_part_has_the_table_it_belongs_to_for_its_base():
    assert [table_base(n) for n in ("accounts_bs", "accounts_bs_2", "restatements_10", "latest_ltm")] == [
        "accounts_bs", "accounts_bs", "restatements", "latest_ltm"]
    assert not any(re.search(r"_\d+$", name) for name in TABLE_ORDER)


def line(item, label, statement, values, flags=(), detail=None):
    return {"line_item": item, "label": label, "statement": statement, "unit": "currency",
            "values": {y: cell(v) | ({"flags": list(flags), "detail": detail or {}} if flags else {})
                       for y, v in values.items()}}


def big_balance(n=45):
    """A balance of ``n`` lines whose total assets is the 20th."""
    lines = [line("total_assets" if i == 19 else f"b{i}", f"Linea {i}", "bs",
                  {"2022": 1_000_000 * (i + 1), "2023": 2_000_000 * (i + 1)}) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": lines}


def test_a_balance_too_tall_for_a_page_is_cut_after_total_assets():
    tables = accounts_tables(big_balance())
    assert list(tables) == ["accounts_is", "accounts_bs_1", "accounts_bs_2", "accounts_cf"]
    assert labels(tables["accounts_bs_1"])[-1] == "Linea 19" and len(labels(tables["accounts_bs_1"])) == 20
    assert labels(tables["accounts_bs_2"])[0] == "Linea 20"
    assert tables["accounts_bs_2"].splitlines()[1] == (
        "**Balance (millones de USD, salvo por acción) — parte 2 de 2**")


def restated(n):
    detail = {"original_value": "500000", "original_document": "10-K 2021", "restated_in": "10-K 2023"}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is" if i < 30 else "bs", {"2022": 1_000_000 + i},
                  flags=("restated",), detail=detail) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022], "lines": lines}


def test_a_long_list_of_restatements_is_cut_between_lines_and_none_is_lost():
    assert restatements_tables({"currency": "USD", "fiscal_years": [2022], "lines": []}) == {}
    tables = restatements_tables(restated(60))
    assert list(tables) == ["restatements_1", "restatements_2"]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in tables.values())
    assert [x for b in tables.values() for x in labels(b)] == [f"Reexpresada {i}" for i in range(60)]
    assert list(restatements_tables(restated(5))) == ["restatements"]


def test_the_years_of_one_restated_line_stay_in_one_part():
    detail = {"original_value": "500000", "original_document": "A", "restated_in": "B"}
    years = {str(y): 1_000_000 * (y - 2018) for y in range(2019, 2024)}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is", years, flags=("restated",), detail=detail)
             for i in range(16)]  # 80 rows, 5 per line: a cut at the budget would fall inside a line
    tables = restatements_tables({"currency": "USD", "fiscal_years": list(range(2019, 2024)),
                                  "lines": lines})
    assert len(tables) == 3
    shown = [set(labels(b)) for b in tables.values()]
    assert not (shown[0] & shown[1]) and not (shown[1] & shown[2])
    assert all(len(labels(b)) % 5 == 0 for b in tables.values())


def test_the_parts_come_in_the_order_of_the_table_they_belong_to():
    args = (full_analysis(), {**big_balance(), "lines": big_balance()["lines"] + restated(60)["lines"]},
            graham_stub(), latest_stub(), None)
    order = list(report_tables(*args))
    assert [table_base(n) for n in order] == sorted((table_base(n) for n in order),
                                                    key=TABLE_ORDER.index)
    assert order[order.index("accounts_bs_1") + 1] == "accounts_bs_2"
    assert order.index("restatements_1") == order.index("accounts_cf") + 1
```

En `tests/test_report.py`, sustituye:

```python
            "market": market_table(analysis), "restatements": restated_one(accounts)}
```

por:

```python
            "market": market_table(analysis), **restatements_tables(accounts)}
```

En `tests/test_report.py`, sustituye:

```python
    balance = accounts_tables(accounts)["accounts_bs"]
    assert f"Marketable securities, non-current ({reason})" in balance  # a whole line of gaps is still said
```

por:

```python
    balance = "\n".join(text for name, text in accounts_tables(accounts).items()
                        if table_base(name) == "accounts_bs")  # the balance may come in two parts
    assert f"Marketable securities, non-current ({reason})" in balance  # a whole line of gaps is still said
```

En `tests/test_report.py`, sustituye:

```python
    accounts, _ = real
    text = restated_one(accounts)
    assert re.search(
```

por:

```python
    accounts, _ = real
    text = "\n".join(restatements_tables(accounts).values())  # a long list comes in parts
    assert re.search(
```

En `tests/test_report.py`, sustituye:

```python
    summary_figures,
    window_label,
)
```

por:

```python
    summary_figures,
    table_base,
    window_label,
)
```

En `tests/test_report.py`, sustituye:

```python
    restatements_table,
```

por:

```python
    restatements_tables,
```

En `tests/test_report.py`, sustituye:

```python
def accounts_stub():
```

por:

```python
def restated_one(accounts):
    """The one table of restatements, or None when nothing was restated."""
    tables = restatements_tables(accounts)
    assert list(tables) in ([], ["restatements"])
    return tables.get("restatements")


def accounts_stub():
```

En `tests/test_report_golden.py`, sustituye:

```python
from valor.report import TABLE_ORDER, spanish
```

por:

```python
from valor.report import BLOCK_BUDGET, TABLE_ORDER, block_lines, spanish, table_base
```

En `tests/test_report_golden.py`, sustituye:

```python
        assert [n for n in TABLE_ORDER if n in answer["order"]] == answer["order"]
```

por:

```python
        assert sorted(answer["order"], key=lambda n: TABLE_ORDER.index(table_base(n))) == answer["order"]
```

En `tests/test_report_golden.py`, sustituye:

```python
    balance = report[0]["KO"]["tables"]["accounts_bs"]
```

por:

```python
    tables = report[0]["KO"]["tables"]
    balance = tables["accounts_bs_1"] + tables["accounts_bs_2"]  # too tall for one page: two parts
```

En `tests/test_report_golden.py`, añade al final:

```python
def parts_of(answer, base):
    return [answer["tables"][n] for n in answer["order"] if table_base(n) == base]


def test_no_table_of_a_real_report_is_taller_than_a_page_and_the_long_ones_come_in_parts(report):
    for name in ("AAPL", "KO"):
        answer = report[0][name]
        for base in ("accounts_is", "accounts_bs", "accounts_cf", "restatements", "metrics_returns",
                     "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share"):
            assert all(block_lines(b) <= BLOCK_BUDGET for b in parts_of(answer, base)), (name, base)
    apple, coca = report[0]["AAPL"], report[0]["KO"]
    assert len(parts_of(apple, "accounts_bs")) == 1  # 29 lines and 3 notes: one page
    first, second = parts_of(coca, "accounts_bs")  # 29 lines and notes that wrap: two
    assert first.count("\n| ") and "| Total assets |" in first and "| Total assets |" not in second
    assert "parte 1 de 2" in first.splitlines()[1] and "parte 2 de 2" in second.splitlines()[1]
    restated = parts_of(coca, "restatements")
    assert len(restated) >= 2  # 55 restated figures
    rows = [x for b in restated for x in b.splitlines() if re.match(r"\| .* \| \d{4} \| ", x)]
    assert len(rows) == 55
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_paging.py tests/test_report.py tests/test_report_golden.py 2>&1 | tail -8
```

Esperado: `3 errors` de recogida: `ImportError: cannot import name 'restatements_tables' from 'valor.report'` en `test_report.py` y en `test_report_golden.py`, y `... 'BLOCK_BUDGET'` en `test_report_paging.py`.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

```python
from collections.abc import Collection, Iterable, Sequence
```

por:

```python
from collections.abc import Callable, Collection, Iterable, Sequence
```

En `src/valor/report.py`, sustituye:

```python
def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    out = {}
    for name, statement, title in STATEMENTS:
        notes, rows, omitted = Notes(), [], []
        shown = [line for line in accounts["lines"] if line["statement"] == statement]
        for line in shown:
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["label"], cells))
                continue
            kind = UNIT_KIND[line["unit"]]
            rows.append([line["label"], *(figure(c, kind, notes) for c in cells)])
        extra = [f"Sin dato en ningún año: {'; '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            check = accounts.get("share_count_check", "ok")
            if check != "ok":  # the ✓ of a per-share line would overstate it
                extra.append(SPLIT_WARNING.format(check=clean(check)))
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows,
                          notes, extra)
    return out
```

por:

```python
def _line_row(label: str, cells: Sequence[dict[str, Any] | None], kind: str) -> Row:
    return lambda notes: [label, *(figure(c, kind, notes) for c in cells)]


def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    out = {}
    for name, statement, title in STATEMENTS:
        rows, ends, omitted = [], [], []
        shown = [line for line in accounts["lines"] if line["statement"] == statement]
        for line in shown:
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["label"], cells))
                continue
            rows.append(_line_row(line["label"], cells, UNIT_KIND[line["unit"]]))
            if line.get("line_item") in SECTION_ENDS[name]:
                ends.append(len(rows))
        extra = [f"Sin dato en ningún año: {'; '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            check = accounts.get("share_count_check", "ok")
            if check != "ok":  # the ✓ of a per-share line would overstate it
                extra.append(SPLIT_WARNING.format(check=clean(check)))
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows, extra,
                     ends)
    return out
```

En `src/valor/report.py`, sustituye:

```python
def restatements_table(accounts: dict[str, Any]) -> str | None:
    """One row per restated figure, with the original value and the two reports; ``None`` if no
    figure was restated. What the record does not give is ``—`` with a footnote, like anywhere."""
    notes, rows, shown = Notes(), [], []
    for line in accounts["lines"]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            shown.append(line)
            detail = cell.get("detail") or {}
            original = detail.get("original_value")
            as_printed = detail.get("original_as_printed")
            if original is None and detail.get("original_basis_unknown") and as_printed is not None:
                # the engine could not tell the per-share basis: the figure as the old report printed it
                value = Decimal(str(as_printed))
                original_text = (f"{spanish(value / scale, places)} "
                                 f"{mark_of(value, Status.OFFICIAL, (BASIS_UNKNOWN,))} "
                                 f"[{notes.ref('original_basis_unknown')}]")
            elif original is None:
                original_text = f"{NO_VALUE} [{notes.ref('original_value_not_recorded')}]"
            else:
                value = Decimal(str(original))
                original_text = f"{spanish(value / scale, places)} {mark_of(value, Status.OFFICIAL, ())}"
            rows.append([
                line["label"], year, original_text, figure(cell, kind, notes),
                clean(detail["original_document"]) if detail.get("original_document")
                else f"{NO_VALUE} [{notes.ref('original_document_not_recorded')}]",
                clean(detail["restated_in"]) if detail.get("restated_in")
                else f"{NO_VALUE} [{notes.ref('restated_in_not_recorded')}]"])
    if not rows:
        return None
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return table("restatements",
                 f"Cifras reexpresadas ({_units(accounts, shown)})",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, notes, extra, text_columns=(4, 5))
```

por:

```python
def _restated_row(line: dict[str, Any], year: str, cell: dict[str, Any]) -> Row:
    def row(notes: Notes) -> list[str]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        detail = cell.get("detail") or {}
        original = detail.get("original_value")
        as_printed = detail.get("original_as_printed")
        if original is None and detail.get("original_basis_unknown") and as_printed is not None:
            # the engine could not tell the per-share basis: the figure as the old report printed it
            value = Decimal(str(as_printed))
            original_text = (f"{spanish(value / scale, places)} "
                             f"{mark_of(value, Status.OFFICIAL, (BASIS_UNKNOWN,))} "
                             f"[{notes.ref('original_basis_unknown')}]")
        elif original is None:
            original_text = f"{NO_VALUE} [{notes.ref('original_value_not_recorded')}]"
        else:
            value = Decimal(str(original))
            original_text = f"{spanish(value / scale, places)} {mark_of(value, Status.OFFICIAL, ())}"
        return [
            line["label"], year, original_text, figure(cell, kind, notes),
            clean(detail["original_document"]) if detail.get("original_document")
            else f"{NO_VALUE} [{notes.ref('original_document_not_recorded')}]",
            clean(detail["restated_in"]) if detail.get("restated_in")
            else f"{NO_VALUE} [{notes.ref('restated_in_not_recorded')}]"]
    return row


def restatements_tables(accounts: dict[str, Any]) -> dict[str, str]:
    """One row per restated figure, with the original value and the two reports; nothing if no
    figure was restated. What the record does not give is ``—`` with a footnote, like anywhere. A
    long list is cut between lines (never inside the years of one line) into parts that fit a page."""
    rows, ends, shown = [], [], []
    for line in accounts["lines"]:
        before = len(rows)
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            shown.append(line)
            rows.append(_restated_row(line, year, cell))
        if len(rows) > before:
            ends.append(len(rows))
    if not rows:
        return {}
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return paged("restatements", f"Cifras reexpresadas ({_units(accounts, shown)})",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, extra, ends, text_columns=(4, 5))
```

En `src/valor/report.py`, sustituye:

```python
        notes = Notes()
        rows = [[label, *(figure(analysis["series"][group][key].get(y), kind, notes)
                          for y in years)] for key, label, kind in rows_def]
        extra = []
        if name == "metrics_per_share" and guard:
            extra.append(SHARES_WARNING.format(guard=clean(guard)))
        if name in REVENUE_TABLES:
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({unit})", ["Métrica", *years], rows, notes, extra)
    return out
```

por:

```python
        rows = [_line_row(label, [analysis["series"][group][key].get(y) for y in years], kind)
                for key, label, kind in rows_def]
        extra = []
        if name == "metrics_per_share" and guard:
            extra.append(SHARES_WARNING.format(guard=clean(guard)))
        if name in REVENUE_TABLES:
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({unit})", ["Métrica", *years], rows, extra)
    return out
```

En `src/valor/report.py`, sustituye:

```python
    restated = restatements_table(accounts)
    if restated is not None:
        built["restatements"] = restated
    if comparison is not None:
        built["compare"] = compare_table(comparison)
    return {name: built[name] for name in TABLE_ORDER if name in built}
```

por:

```python
    built.update(restatements_tables(accounts))
    if comparison is not None:
        built["compare"] = compare_table(comparison)
    rank = {base: i for i, base in enumerate(TABLE_ORDER)}
    return dict(sorted(built.items(), key=lambda item: rank[table_base(item[0])]))
```

En `src/valor/report.py`, sustituye:

```python
# ---- the accounts and the metrics, line by years ---------------------------------------------
```

por:

```python
# ---- tables that fit one page ----------------------------------------------------------------

Row = Callable[[Notes], list[str]]  # a row of a table, given the footnotes of the part it lands in
# A table is cut when its block takes more lines than this. A landscape A4 page holds 43 lines of the
# size the PDF prints tables at (measured: 37 rows with 3 notes, 31 rows with 10), so 40 leaves a
# margin for a note that wraps.
BLOCK_BUDGET = 40
BLOCK_OVERHEAD = 2  # the caption, and the gap before the notes
NOTE_CHARS = 110  # characters of a note per printed line
# The lines after which an accounting statement may be cut: the balance into assets and the rest, the
# cash flow into operating, investing and financing, the income statement at EBIT and at the profit.
SECTION_ENDS: dict[str, tuple[str, ...]] = {
    "accounts_is": ("ebit", "net_profit_attrib"), "accounts_bs": ("total_assets",),
    "accounts_cf": ("sbc", "cfi", "cff")}


def table_base(name: str) -> str:
    """``accounts_bs_2`` is the second part of ``accounts_bs``: the name the order is kept by."""
    return re.sub(r"_\d+$", "", name)


def text_lines(text: str) -> int:
    return max(1, -(-len(text) // NOTE_CHARS))


def block_lines(block: str) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row, and each
    note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(1 if line.startswith("| ") else text_lines(line) if line.startswith("- ")
                                else 0 for line in block.splitlines())


def paged(name: str, caption: str, header: Sequence[str], rows: Sequence[Row],
          extra: Sequence[str] = (), ends: Collection[int] = (),
          text_columns: Collection[int] = ()) -> dict[str, str]:
    """The table, or its parts when it would not fit one page: each part a complete table with its
    caption (``— parte i de n``), header and its own footnotes, numbered again. ``ends`` are the
    numbers of rows after which a fixed boundary falls: the parts are cut there if they can be, by
    rows if a section alone is too long. ``extra`` closes the last part. Parts are named
    ``<name>_1``, ``<name>_2``..."""

    def render(part: Sequence[Row], label: str, text: str, closing: Sequence[str]) -> str:
        notes = Notes()
        cells = [row(notes) for row in part]
        return table(label, text, header, cells, notes, closing, text_columns)

    def fits(part: Sequence[Row]) -> bool:  # the extra lines counted in every part: on the safe side
        return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET

    units, start = [], 0
    for stop in sorted({*ends, len(rows)}):
        if stop > start:
            units.append(rows[start:stop])
            start = stop
    parts: list[list[Row]] = []
    current: list[Row] = []
    for unit in units:
        if fits([*current, *unit]):
            current += unit
            continue
        if current:
            parts.append(current)
            current = []
        if fits(unit):
            current = list(unit)
            continue
        for row in unit:  # a section too long on its own is cut by rows
            if current and not fits([*current, row]):
                parts.append(current)
                current = []
            current.append(row)
    if current:
        parts.append(current)
    if len(parts) <= 1:
        return {name: render(rows, name, caption, extra)}
    return {f"{name}_{i}": render(part, f"{name}_{i}", f"{caption} — parte {i} de {len(parts)}",
                                  extra if i == len(parts) else ())
            for i, part in enumerate(parts, start=1)}


# ---- the accounts and the metrics, line by years ---------------------------------------------
```

El cierre del gráfico de líneas (`tests/test_chart_closure.py`) clasifica cada línea según quién la lee. Ahora el informe nombra `cfi` y `cff` para cortar el flujo de caja, así que dejan de ser «solo soporte».

En `tests/test_chart_closure.py`, sustituye:

```python
    "cfi": ("support", ("cf_net_change",)),
```

por:

```python
    "cfi": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
```

En `tests/test_chart_closure.py`, sustituye:

```python
    "cff": ("support", ("cf_net_change",)),
```

por:

```python
    "cff": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_paging.py tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_chart_closure.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "BLOCK_BUDGET = 40"
new = "BLOCK_BUDGET = 400"
tests = ["tests/test_report_paging.py"]
note = "no table is ever cut, whatever its height"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "            if line.get(\"line_item\") in SECTION_ENDS[name]:\n                ends.append(len(rows))\n"
new = ""
tests = ["tests/test_report_paging.py"]
note = "a statement is cut by rows, not at its accounting boundary"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "\"accounts_bs\": (\"total_assets\",)"
new = "\"accounts_bs\": (\"total_liabilities\",)"
tests = ["tests/test_report_paging.py"]
note = "the balance is cut after the wrong line"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "extra if i == len(parts) else ()"
new = "extra"
tests = ["tests/test_report_paging.py"]
note = "the closing lines are repeated in every part"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "text_lines(line) if line.startswith(\"- \")"
new = "1 if line.startswith(\"- \")"
tests = ["tests/test_report_paging.py"]
note = "a long note counts as one line"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "NOTE_CHARS = 110"
new = "NOTE_CHARS = 1100"
tests = ["tests/test_report_paging.py"]
note = "a note weighs one line however long it is"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET"
new = "return block_lines(render(part, name, caption, ())) <= BLOCK_BUDGET"
tests = ["tests/test_report_paging.py"]
note = "the closing lines do not count toward the page"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "        if len(rows) > before:\n            ends.append(len(rows))\n"
new = ""
tests = ["tests/test_report_paging.py"]
note = "a restated line is cut between its years"

[[mutation]]
task = "p3-8"
file = "src/valor/report.py"
old = "key=lambda item: rank[table_base(item[0])]"
new = "key=lambda item: rank.get(item[0], 0)"
tests = ["tests/test_report_paging.py"]
note = "the parts of a table jump to the top of the report"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-8
```

Esperado: nueve líneas `KILLED (assertion)`, ninguna `SURVIVED` ni `BROKEN`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/report.py tests/test_report.py tests/test_report_golden.py tests/test_chart_closure.py tests/test_report_paging.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the engine cuts the tables that would not fit a page"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 9: El fichero de la corrida y las cifras que una nota puede citar

Hasta ahora `report-tables` entrega las tablas por la salida estándar y nada más. Las tareas 10 a 15 necesitan, junto a la nota, un fichero que diga **qué dijo el motor en esta corrida**: las tablas tal cual, cada cifra que una frase puede citar con su año, los documentos guardados y las instantáneas web. `render-note`, `check-note`, `render-pdf` y `check-pdf` leen solo ese fichero (la spec: «`<run.json>`»), sin base de datos y sin red, y una nota se comprueba contra las cifras con que se escribió aunque el almacén haya cambiado después. Esta tarea lo crea, define las referencias `{{valor:…}}` y deja listo el mundo de pruebas (Apple desde la caché congelada) que usan todas las tareas siguientes.

Decisiones fuera de la spec:

1. **El fichero de la corrida es `<nota>.json`, a su lado**, y lo escribe `valor report-tables <empresa> --run <ruta>`. La spec dice «el JSON del motor y el resultado de la comprobación junto a la nota (mismo nombre, `.json` y `.check.json`)» y fija `run.json` como argumento de los comandos, pero no dice quién lo crea; `report-tables` es el único comando que ya calcula todo lo que contiene. Sin `--run` no escribe nada y su salida no cambia.
2. **Un fichero de otra empresa en esa ruta no se pisa** (`run_of_another_company`): sería la corrida de otra nota. Un fichero que no es una corrida (basura, formato viejo) se reescribe. Las instantáneas ya registradas (tarea 12) **sobreviven** a una corrida nueva: lo guardado no es del motor para olvidarlo.
3. **Las ids llevan espacio de nombres** (`line.revenue`, `metric.roce`, `avg.roce.last5`, `stability.roic.stdev`, `market.per`, `graham.passed`, `latest.quarter.revenue.current`, `latest.ltm.revenue`, `latest.balance.net_debt`, `latest.market.adjusted_ev`). La spec escribe `{{valor:<line_or_metric>:<FY>}}` sin espacio de nombres, pero una línea del balance y una métrica pueden llamarse igual (`eps_diluted` es las dos). Se acepta también el nombre sin espacio cuando es único (`{{valor:revenue:2023}}`); si no lo es, `ambiguous_reference` con las ids posibles. Una cifra por año exige año (`year_required`) y una de hoy lo rechaza (`year_not_applicable`), que es la distinción de la spec entre `{{valor:<id>:<FY>}}` y `{{valor:<id>}}`.
4. **Citar una cifra sin valor es un error** (`reference_without_value`, con el motivo del motor), no un «—» en la frase: una nota que dice «el margen de 2019 fue —» esconde un hueco; el redactor tiene que decir en la prosa que falta y por qué.
5. **El texto de una cifra en una frase es número, unidad y marca** (`383.285,0 M USD ✓`, `15,3 % ✓`, `Caja neta 12,0 M USD ✓`). Lo que el motor tiene que decir de ella (un cero supuesto, una cifra calculada) va aparte, en `caveats`, para quien redacta; la marca avisa de que hay algo que leer. Meterlo entre paréntesis hacía frases de 200 caracteres.
6. **`documents`**: cada documento guardado de la empresa con su id (el accession de un filing, o `doc-<sha12>` si no lo tiene), su URL, el camino de su texto y el **hash del texto**. `check-note` (tarea 13) lo comprueba antes de buscar una cita, para que un texto cambiado en disco no valide nada.
7. **Toda cifra que una tabla del motor imprime se puede citar.** Las dos tablas de la Task 7 (`latest_balance`, `latest_market`) tienen sus ids (`latest.balance.<fila>`, `latest.market.<fila>`, las mismas filas que imprimen `report.BALANCE_ROWS` y `LATEST_MARKET_ROWS`; las acciones en `shares`, no en dinero); sin ellas una nota que quisiera escribir en la prosa el VE del balance intermedio no tendría cómo y caería en la regla 6. Una prueba fija los doce ids, su texto y el hueco de la fila que el balance no trae.
8. **La corrida dice qué tablas son obligatorias** (`required`: `summary_figures`, y `overrides` si la corrida la tiene). `check-note` (Task 11) falla una nota que no las trae: sin ellas se imprimiría un informe sin las cifras clave o sin la lista de juicios con que se leyeron. Lo decide el motor al escribir la corrida y no la nota.
9. **El mundo de pruebas `aapl_world` es de sesión** (una sola carga de Apple para todas las tareas 9 a 16, unos 3 s) y solo se lee: quien necesite cambiar el fichero lo copia con `World.copy_to`.

**Files:**
- Create: `src/valor/references.py`, `src/valor/runfile.py`, `tests/run_support.py`, `tests/test_references.py`, `tests/test_run_cli.py`
- Modify: `src/valor/cli.py`, `tests/conftest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.METRIC_GROUPS`, `STABILITY_ROWS`, `LATEST_ROWS`, `BALANCE_ROWS`, `LATEST_MARKET_ROWS`, `KINDS`, `UNIT_KIND`, `Notes`, `figure`, `spanish`; `store.Store.documents`; `report_tables` y `latest` tal como los llama `cmd_report_tables`.
- Produces: `valor.references.build_references(analysis, accounts, graham, latest) -> dict[id, entry]` con `entry = {"label", "kind", "unit", "scale", "series", "values": {año o "current": {"value": str|None, "mark", "text", "caveats", "reason"}}}`; `resolve(references, name, year) -> (id, cell)` o `RefError(code)`; `inline_text(cell, kind, unit, currency)`; `CURRENT = "current"`. `valor.runfile`: `RUN_FORMAT = "valor-run/1"`, `REQUIRED_TABLES`, `build_run(...)` (la corrida lleva `required`), `write_json(path, payload)` (atómico), `load_run(path)` (o `RunFileError`), `snapshots_of(path)`, `document_entries(documents)`, `document_id(doc)`, `check_path(run_path)` (`<stem>.check.json`), `sha256_file`. `valor report-tables ... --run PATH`. En las pruebas: la fixture de sesión `aapl_world` (`World.data_dir`, `.run_path`, `.answer`, `.run`, `.copy_to(folder)`) y `run_support.report_tables(data_dir, *args)`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Primero el mundo de pruebas, que usarán las tareas siguientes:

Fichero `tests/run_support.py`:

```python
"""Apple, fetched once from the frozen cache with a stored quote, and its run file: the world the
note commands (render, check, PDF) are tried in. Offline, at a fixed date, no network."""

from __future__ import annotations

import json
import shutil
import socket
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

APPLE = "sec:0000320193"
NOW = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
PRICE_DATE = date(2026, 10, 20)
NOTE_NAME = "Apple (AAPL) 2026-10-22"


@dataclass(frozen=True)
class World:
    data_dir: Path
    run_path: Path
    answer: dict  # what `valor report-tables` printed
    run: dict  # what it wrote to the run file

    def copy_to(self, folder: Path) -> Path:
        """The run file in another folder, to be changed there; returns its path."""
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / self.run_path.name
        shutil.copy(self.run_path, target)
        return target


def build_world(root: Path) -> World:
    shutil.copytree(golden_cache("AAPL"), root / "cache")
    run_cli(root, "fetch", "AAPL", "--years", "12")
    store = Store(root / "valor.sqlite")
    store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    store.add_quote(QuoteRow(APPLE, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD",
                             PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    run_path = root / "notes" / f"{NOTE_NAME}.json"
    answer = report_tables(root, "--run", str(run_path))
    return World(root, run_path, answer, json.loads(run_path.read_text(encoding="utf-8")))


def report_tables(data_dir: Path, *args: str) -> dict:
    """``valor report-tables AAPL --years 10`` plus ``args``, at the fixed date and offline."""
    def no_network(*a, **k):
        raise AssertionError("a note command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: NOW)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        return run_cli(data_dir, "report-tables", "AAPL", "--years", "10", *args)
```

En `tests/conftest.py`, sustituye:

```python
    _isolate(monkeypatch, tmp_path_factory.mktemp("home"))
```

por:

```python
    _isolate(monkeypatch, tmp_path_factory.mktemp("home"))


@pytest.fixture(scope="session")
def aapl_world(tmp_path_factory):
    """Apple fetched once for the whole session (see ``run_support``): read it, never change it;
    copy the run file (``World.copy_to``) to try a change."""
    from run_support import build_world

    return build_world(tmp_path_factory.mktemp("aapl-world"))
```

Fichero `tests/test_references.py`:

```python
"""The quotable figures of a run: ids, the text a sentence gets, and the refusals."""

from decimal import Decimal

import pytest

from valor.references import (
    CURRENT,
    RefError,
    build_references,
    candidates,
    caveats,
    inline_text,
    resolve,
)
from valor.report import BALANCE_ROWS, LATEST_MARKET_ROWS, METRIC_GROUPS, STABILITY_ROWS

D = Decimal


def cell(value, mark="✓", reason=None, **extra):
    if value is None:
        return {"value": None, "mark": "—", "reason": reason or "not_tagged"}
    return {"value": D(str(value)), "mark": mark, **extra}


@pytest.mark.parametrize("value, kind, unit, text", [
    ("394328000000", "millions", "currency", "394.328,0 M USD ✓"),
    ("0.1534", "pct", "", "15,3 % ✓"),
    ("1.25", "times", "", "1,3x ✓"),
    ("6.11", "plain", "per_share", "6,11 USD ✓"),
    ("15552752000", "millions", "shares", "15.552,8 M acc. ✓"),
    ("-12000000", "net_millions", "currency", "Caja neta 12,0 M USD ✓"),
    ("12000000", "net_millions", "currency", "12,0 M USD ✓"),
    ("0.0004", "pct", "", "<0,1 % ✓"),
])
def test_a_figure_reads_as_number_unit_and_mark(value, kind, unit, text):
    assert inline_text(cell(value), kind, unit, "USD") == text


def test_a_figure_without_a_value_has_no_text():
    assert inline_text(cell(None), "millions", "currency", "USD") is None
    assert inline_text(None, "millions", "currency", "USD") is None


def test_a_count_has_neither_unit_nor_mark():
    assert inline_text({"value": D(3), "mark": ""}, "int", "", "USD") == "3"


def test_what_the_engine_says_about_a_figure_is_beside_it_not_inside_the_sentence():
    zero = cell("5000000", "✓J", notes=["assumed_zero:minorities_bs@2023"])
    assert inline_text(zero, "millions", "currency", "USD") == "5,0 M USD ✓J"
    assert caveats(zero, "millions") == ["tratada como 0: minorities_bs"]
    assert caveats(cell("5000000"), "millions") == []
    assert caveats(cell(None), "millions") == []


def stubs(years=(2022, 2023)):
    ys = [str(y) for y in years]
    accounts = {"currency": "USD", "fiscal_years": list(years), "lines": [
        {"line_item": "revenue", "label": "Ventas", "statement": "is", "unit": "currency",
         "values": {"2022": cell("100000000"), "2023": cell("120000000")}},
        {"line_item": "eps_diluted", "label": "BPA diluido", "statement": "is", "unit": "per_share",
         "values": {"2022": cell("1.5"), "2023": cell(None, reason="not_tagged")}}]}
    series = {group: {key: {y: cell("0.1") for y in ys} for key, _, _ in rows}
              for _, (_, group, rows) in METRIC_GROUPS.items()}
    series["per_share"]["eps_diluted"]["2023"] = cell("1.6")
    analysis = {
        "currency": "USD", "fiscal_years": list(years), "series": series,
        "averages": {"roce": {"last5": cell("0.2"), "full": cell("0.18")},
                     "roic": {"last5": cell("0.15"), "full": cell(None)}},
        "stability": {key: {part: cell("0.05") for part in ("stdev", "min", "max")}
                      for key, _ in STABILITY_ROWS},
        "market": {"price": cell("250", "Q"), "market_cap": cell("3500000000000", "Q"),
                   "ev": {"adjusted": cell("3600000000000", "Q")},
                   "ratios": {"per": cell("30", "Q"), "ev_ebit": cell("25", "Q"),
                              "price_book": cell("40", "Q")},
                   "yields": {"fcf_yield_adjusted_last5": cell("0.03", "Q")}}}
    graham = {"passed": 3, "covered": 1, "failed": 2, "unknown": 1, "of": 7}
    return analysis, accounts, graham, {"available": False}


def test_every_kind_of_figure_has_an_id_with_its_namespace():
    refs = build_references(*stubs())
    assert {"line.revenue", "metric.roce", "avg.roce.last5", "stability.roic.stdev", "market.price",
            "market.ev_adjusted", "market.per", "market.fcf_yield_adjusted_last5",
            "graham.passed", "graham.of"} <= set(refs)
    assert list(refs) == sorted(refs)  # the same data always gives the same file
    assert not [i for i in refs if i.startswith("latest.")]  # no interim report, no latest


def test_a_figure_per_year_has_a_column_for_each_year_and_the_others_one_current_value():
    refs = build_references(*stubs())
    assert refs["line.revenue"]["series"] and list(refs["line.revenue"]["values"]) == ["2022", "2023"]
    assert not refs["market.price"]["series"] and list(refs["market.price"]["values"]) == [CURRENT]
    assert refs["line.revenue"]["values"]["2023"] == {
        "value": "120000000", "mark": "✓", "text": "120,0 M USD ✓", "caveats": [], "reason": None}
    assert refs["line.revenue"]["scale"] == "1000000" and refs["line.revenue"]["unit"] == "M USD"


def test_a_missing_figure_keeps_the_reason_of_the_engine():
    gap = build_references(*stubs())["line.eps_diluted"]["values"]["2023"]
    assert gap["value"] is None and gap["text"] is None and gap["reason"] == "not_tagged"


def test_a_share_count_is_quoted_in_shares_and_not_in_money():
    refs = build_references(*stubs())
    assert refs["metric.shares_diluted"]["unit"] == "M acc."
    assert refs["metric.eps_diluted"]["unit"] == "USD"
    assert refs["metric.shares_change"]["unit"] == "%"


def test_the_metrics_of_the_report_have_one_id_each():
    keys = [key for _, (_, _, rows) in METRIC_GROUPS.items() for key, _, _ in rows]
    assert len(keys) == len(set(keys))  # `metric.<key>` would otherwise hide one of two figures


def test_the_latest_period_is_quotable_when_there_is_one():
    analysis, accounts, graham, _ = stubs()
    line = {"revenue": {"current": cell("109417000000"), "prior": cell("94036000000"),
                        "change": cell("0.1635")}}
    latest = {"available": True, "currency": "USD", "quarter": {"lines": line}, "year_to_date": None,
              "ltm": {"lines": {"revenue": cell("466823000000")}},
              "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.quarter.revenue.current"]["values"][CURRENT]["text"] == "109.417,0 M USD ✓"
    assert refs["latest.quarter.revenue.change"]["values"][CURRENT]["text"] == "16,4 % ✓"
    assert refs["latest.ltm.revenue"]["values"][CURRENT]["value"] == "466823000000"
    assert not [i for i in refs if i.startswith("latest.ytd")]


def test_the_ltm_ratios_and_the_interim_balance_are_quotable_too():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}},
              "balance_sheet": {"date": "2026-06-27", "net_debt": cell("-12000000000"),
                                "liquid": cell("48000000000"), "current_ratio": cell("1.1")},
              "market": {"shares": cell("15000000000"), "market_cap": cell("3700000000000", "Q"),
                         "per_cap_ltm": cell("33", "Q"), "adjusted_ev": cell("3690000000000", "Q"),
                         "ev_ebit_ltm": cell("29", "Q"), "ev_with_leases": cell("3690000000000", "Q"),
                         "fcf_yield_ltm": cell("0.05", "Q")}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.market.fcf_yield_ltm"]["values"][CURRENT]["text"] == "5,0 % Q"
    assert refs["latest.market.shares"]["values"][CURRENT]["text"] == "15.000,0 M acc. ✓"
    assert refs["latest.balance.net_debt"]["values"][CURRENT]["text"] == "Caja neta 12.000,0 M USD ✓"
    gap = refs["latest.balance.financial_debt"]["values"][CURRENT]  # the balance has no such row
    assert gap["value"] is None and gap["reason"] == "not_computed"
    assert {i for i in refs if i.startswith(("latest.balance.", "latest.market."))} == {
        *(f"latest.balance.{key}" for key, _, _ in BALANCE_ROWS),
        *(f"latest.market.{key}" for key, _, _ in LATEST_MARKET_ROWS)}


def test_a_balance_the_record_does_not_have_gives_every_row_its_reason():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}}, "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.balance.liquid"]["values"][CURRENT]["reason"] == "no_balance_sheet"


def test_a_name_that_is_unique_without_its_namespace_stands_for_its_id():
    refs = build_references(*stubs())
    assert candidates(refs, "revenue") == ["line.revenue"]
    assert candidates(refs, "line.revenue") == ["line.revenue"]
    assert candidates(refs, "roce.last5") == ["avg.roce.last5"]
    assert candidates(refs, "per") == ["market.per"]
    assert candidates(refs, "nothing") == []
    assert resolve(refs, "revenue", "2023")[0] == "line.revenue"
    assert resolve(refs, "per", None)[1]["text"] == "30,0x Q"


@pytest.mark.parametrize("name, year, code", [
    ("nothing", "2023", "unknown_reference"),
    ("eps_diluted", "2023", "ambiguous_reference"),   # a line and a metric of the same name
    ("line.revenue", None, "year_required"),
    ("market.price", "2023", "year_not_applicable"),
    ("line.revenue", "2031", "year_not_available"),
    ("line.eps_diluted", "2023", "reference_without_value"),
    ("avg.roic.full", None, "reference_without_value"),
])
def test_a_reference_that_cannot_be_resolved_says_why_with_a_code(name, year, code):
    with pytest.raises(RefError) as err:
        resolve(build_references(*stubs()), name, year)
    assert err.value.code == code


def test_the_message_of_an_ambiguous_name_lists_the_ids_and_that_of_a_gap_gives_the_reason():
    refs = build_references(*stubs())
    with pytest.raises(RefError, match=r"line\.eps_diluted, metric\.eps_diluted"):
        resolve(refs, "eps_diluted", "2023")
    with pytest.raises(RefError, match=r"not_tagged.*missing in the text"):
        resolve(refs, "line.eps_diluted", "2023")
```

Fichero `tests/test_run_cli.py`:

```python
"""``valor report-tables --run``: the file of a run, beside the note, on Apple."""

import hashlib
import json
from pathlib import Path

from run_support import report_tables

from valor.cli import main
from valor.runfile import build_run


def test_the_run_file_holds_the_tables_exactly_as_printed(aapl_world):
    run, answer = aapl_world.run, aapl_world.answer
    assert run["format"] == "valor-run/1"
    assert run["tables"] == answer["tables"] and run["order"] == answer["order"]
    assert answer["run"] == str(aapl_world.run_path)
    assert (run["company"], run["ticker"], run["company_id"]) == (
        "Apple Inc.", "AAPL", "sec:0000320193")
    assert run["as_of"] == "2026-10-22"
    assert run["params"] == {"years": 10, "peers": [], "fcf_window": None, "lynch": None,
                             "min_revenue_eur": "2000"}
    assert run["engine"].startswith("valor 0.1.0; chart ")
    assert run["snapshots"] == []


def test_the_engine_figures_of_apple_are_quotable_with_their_year(aapl_world):
    refs = aapl_world.run["references"]
    # the frozen 10-K of fiscal 2023: 383.285 M of net sales, 96.995 M of net income, 6.13 of EPS
    revenue = refs["line.revenue"]["values"]["2023"]
    assert (revenue["value"], revenue["text"]) == ("383285000000", "383.285,0 M USD ✓")
    assert refs["line.net_profit_attrib"]["values"]["2023"]["text"] == "96.995,0 M USD ✓"
    assert refs["line.eps_diluted"]["values"]["2023"]["text"] == "6,13 USD ✓"
    assert refs["market.price"]["values"]["current"]["text"] == "250,00 USD Q"


def test_the_text_of_a_quotable_figure_is_the_cell_of_the_table_plus_its_unit(aapl_world):
    table = aapl_world.run["tables"]["accounts_is"]
    assert "383.285,0 ✓" in table  # the table writes the same number, without the unit
    assert aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"] == "383.285,0 M USD ✓"


def test_the_stored_documents_are_listed_with_the_hash_of_their_text(aapl_world):
    docs = aapl_world.run["documents"]
    assert docs and all(d["id"] and d["kind"] == "sec_filing" for d in docs)
    for doc in docs:
        assert doc["text_sha256"] == hashlib.sha256(Path(doc["text_path"]).read_bytes()).hexdigest()


def test_two_runs_over_the_same_data_write_the_same_bytes(aapl_world, tmp_path):
    again = tmp_path / "again.json"
    report_tables(aapl_world.data_dir, "--run", str(again))
    assert again.read_bytes() == aapl_world.run_path.read_bytes()


def test_the_snapshots_already_in_a_run_file_survive_a_new_run(aapl_world, tmp_path):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["snapshots"] = [{"id": "web-0123456789ab", "url": "https://example.test/a", "tier": "B"}]
    path.write_text(json.dumps(run), encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["snapshots"] == run["snapshots"]


def test_a_run_file_of_another_company_is_not_overwritten(aapl_world, tmp_path, capsys):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["company_id"] = "sec:0000021344"
    path.write_text(json.dumps(run), encoding="utf-8")
    before = path.read_bytes()
    code = main(["report-tables", "AAPL", "--years", "10", "--run", str(path)],
                env={"VALOR_DATA_DIR": str(aapl_world.data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "run_of_another_company"
    assert path.read_bytes() == before


def test_a_file_that_is_not_a_run_is_replaced(aapl_world, tmp_path):
    path = tmp_path / "x.json"
    path.write_text("not json", encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == "valor-run/1"


def test_the_run_names_the_tables_a_note_cannot_go_without(aapl_world):
    assert aapl_world.run["required"] == ["summary_figures"]  # Apple has no overrides: none is required
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                      order=["summary_figures", "overrides", "accounts_is"],
                      tables={"summary_figures": "a", "overrides": "b", "accounts_is": "c"},
                      references={}, documents=[], snapshots=[], engine="test")
    assert built["required"] == ["summary_figures", "overrides"]


def test_without_run_nothing_is_written_and_the_answer_has_no_run_key(aapl_world, tmp_path):
    answer = report_tables(aapl_world.data_dir)
    assert "run" not in answer and answer["tables"] == aapl_world.answer["tables"]
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_references.py tests/test_run_cli.py
```

Esperado: `2 errors` de recogida: `ModuleNotFoundError: No module named 'valor.references'` y `No module named 'valor.runfile'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/references.py`:

```python
"""The figures a note may quote: every one has an id, a year (or none) and the text the engine writes.

A note never types an engine figure: it writes ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a
figure of today, such as a price ratio) and ``valor render-note`` puts in the text kept here, with
its mark. ``valor check-note`` reads the same entries back to see that a number is the one the
engine gave for that line and that year. Pure: it only reads the answers of ``analyse``,
``graham``, ``latest`` and the accounts, the same ones ``report_tables`` reads.

Ids have a namespace (``line.revenue``, ``metric.roce``, ``avg.roce.last5``, ``stability.roic.stdev``,
``market.per``, ``graham.passed``, ``latest.quarter.revenue.current``). The spec writes the id
without it; a name that is unique without its namespace (``{{valor:revenue:2023}}``) also works.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from valor.report import (
    BALANCE_ROWS,
    KINDS,
    LATEST_MARKET_ROWS,
    LATEST_ROWS,
    METRIC_GROUPS,
    NET_CASH,
    STABILITY_ROWS,
    UNIT_KIND,
    Notes,
    figure,
    spanish,
)

CURRENT = "current"  # the key of the only value of a figure that has no year
SHARES_UNIT = " M acc."
LATEST_KIND = {key: kind for key, _, kind in LATEST_ROWS}
LATEST_BLOCKS = (("quarter", "latest.quarter"), ("year_to_date", "latest.ytd"))


class RefError(Exception):
    """A reference that cannot be resolved; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def unit_text(kind: str, unit: str, currency: str) -> str:
    """What follows the number: ``%`` and ``x`` come with the kind; an amount says its currency."""
    suffix = KINDS[kind][2]
    if suffix:
        return suffix
    if unit == "shares":
        return SHARES_UNIT
    if kind in ("millions", "net_millions"):
        return f" M {currency}"
    if kind == "plain":
        return f" {currency}"
    return ""


def inline_text(cell: dict[str, Any] | None, kind: str, unit: str, currency: str) -> str | None:
    """The figure as it reads inside a sentence: number, unit and mark. ``None`` when there is no
    value. What the engine had to say about it (a zero it assumed, a figure it computed) is in
    ``caveats``, for whoever writes the sentence; the mark says there is something to read."""
    if cell is None or cell.get("value") is None:
        return None
    scale, places, _ = KINDS[kind]
    value = Decimal(str(cell["value"])) / scale
    prefix = ""
    if kind.startswith("net_") and value < 0:
        value, prefix = -value, f"{NET_CASH} "
    text = f"{prefix}{spanish(value, places)}{unit_text(kind, unit, currency)}"
    if cell.get("mark"):
        text += f" {cell['mark']}"
    return text


def caveats(cell: dict[str, Any] | None, kind: str) -> list[str]:
    """What the tables would footnote beside this figure, worded as they word it."""
    if cell is None or cell.get("value") is None:
        return []
    notes = Notes()
    figure(cell, kind, notes)
    return notes.items


def _entry(label: str, kind: str, unit: str, currency: str, cells: dict[str, dict[str, Any] | None],
           *, series: bool) -> dict[str, Any]:
    values: dict[str, dict[str, Any]] = {}
    for key, cell in cells.items():
        has = cell is not None and cell.get("value") is not None
        values[key] = {
            "value": format(Decimal(str(cell["value"])), "f") if has else None,
            "mark": cell["mark"] if has and cell.get("mark") else None,
            "text": inline_text(cell, kind, unit, currency), "caveats": caveats(cell, kind),
            "reason": None if has else (cell or {}).get("reason") or "not_computed"}
    return {"label": label, "kind": kind, "unit": unit_text(kind, unit, currency).strip(),
            "scale": format(KINDS[kind][0], "f"), "series": series, "values": values}


def _count(value: int) -> dict[str, Any]:
    return {"value": Decimal(value), "mark": ""}


def build_references(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                     latest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every figure of the run a note can quote, by id. Sorted by id, so the same stored data
    always gives the same file."""
    refs: dict[str, dict[str, Any]] = {}
    currency = accounts["currency"]
    years = [str(y) for y in accounts["fiscal_years"]]
    for line in accounts["lines"]:
        refs[f"line.{line['line_item']}"] = _entry(
            line["label"], UNIT_KIND[line["unit"]], line["unit"], currency,
            {y: line["values"].get(y) for y in years}, series=True)
    metric_years = [str(y) for y in analysis["fiscal_years"]]
    for _, (_, group, rows) in METRIC_GROUPS.items():
        for key, label, kind in rows:
            # a share count is the one "millions" row of the metrics that is not money
            unit = ("shares" if key.startswith("shares_") and kind == "millions"
                    else "per_share" if kind == "plain" else "currency")
            refs[f"metric.{key}"] = _entry(
                label, kind, unit, analysis["currency"],
                {y: analysis["series"][group][key].get(y) for y in metric_years}, series=True)
    for name, windows in analysis["averages"].items():
        for window, cell in windows.items():
            refs[f"avg.{name}.{window}"] = _entry(
                f"{name.upper()} medio ({window})", "pct", "", currency, {CURRENT: cell}, series=False)
    for key, label in STABILITY_ROWS:
        for part, cell in analysis["stability"][key].items():
            refs[f"stability.{key}.{part}"] = _entry(
                f"{label}, {part}", "pct", "", currency, {CURRENT: cell}, series=False)
    market = analysis["market"]
    market_rows = [("price", "Precio", "plain", "per_share", market["price"]),
                   ("market_cap", "Capitalización", "millions", "currency", market["market_cap"]),
                   *[(f"ev_{k}", f"VE {k}", "millions", "currency", c) for k, c in market["ev"].items()],
                   *[(k, k, "times", "", c) for k, c in market["ratios"].items()],
                   *[(k, k, "pct", "", c) for k, c in market["yields"].items()]]
    for key, label, kind, unit, cell in market_rows:
        refs[f"market.{key}"] = _entry(label, kind, unit, analysis["currency"], {CURRENT: cell},
                                       series=False)
    for key in ("passed", "covered", "failed", "unknown", "of"):
        refs[f"graham.{key}"] = _entry(f"Graham: {key}", "int", "", currency,
                                       {CURRENT: _count(graham[key])}, series=False)
    if latest.get("available"):
        for block, prefix in LATEST_BLOCKS:
            if latest.get(block):
                for key, cells in latest[block]["lines"].items():
                    for side in ("current", "prior", "change"):
                        if cells.get(side) is not None:
                            kind = "pct" if side == "change" else LATEST_KIND.get(key, "millions")
                            refs[f"{prefix}.{key}.{side}"] = _entry(
                                f"{key} ({prefix}, {side})", kind, "currency", latest["currency"],
                                {CURRENT: cells[side]}, series=False)
        for key, cell in latest["ltm"]["lines"].items():
            refs[f"latest.ltm.{key}"] = _entry(
                f"{key} (últimos doce meses)", LATEST_KIND.get(key, "millions"), "currency",
                latest["currency"], {CURRENT: cell}, series=False)
        balance = latest["balance_sheet"]
        for key, label, kind in BALANCE_ROWS:
            refs[f"latest.balance.{key}"] = _entry(
                f"{label} (balance intermedio)", kind, "currency", latest["currency"],
                {CURRENT: balance.get(key) or {"value": None,
                                               "reason": balance.get("reason", "not_computed")}},
                series=False)
        for key, label, kind in LATEST_MARKET_ROWS:
            refs[f"latest.market.{key}"] = _entry(
                f"{label} (últimos doce meses)", kind, "shares" if key == "shares" else "currency",
                latest["currency"], {CURRENT: latest["market"][key]}, series=False)
    return dict(sorted(refs.items()))


def candidates(references: dict[str, dict[str, Any]], name: str) -> list[str]:
    """The ids a name stands for: the id itself, or the ids that are ``name`` once the namespace
    is taken off."""
    if name in references:
        return [name]
    return [i for i in references if i.partition(".")[2] == name]


def resolve(references: dict[str, dict[str, Any]], name: str, year: str | None) -> tuple[str, dict[str, Any]]:
    """``(id, cell)`` of ``{{valor:name:year}}``. Every refusal is a ``RefError`` with a code
    a caller can branch on; one that cannot be told apart from another is a bug of the caller."""
    found = candidates(references, name)
    if not found:
        raise RefError("unknown_reference", f"{name!r} is not a figure of this run")
    if len(found) > 1:
        raise RefError("ambiguous_reference",
                              f"{name!r} could be {', '.join(found)}: write the namespace")
    entry = references[found[0]]
    if entry["series"] and year is None:
        raise RefError("year_required", f"{found[0]} is a figure per year: "
                                               f"write {{{{valor:{found[0]}:<FY>}}}}")
    if not entry["series"] and year is not None:
        raise RefError("year_not_applicable", f"{found[0]} has no year: write "
                                                     f"{{{{valor:{found[0]}}}}}")
    key = year if entry["series"] else CURRENT
    cell = entry["values"].get(str(key))
    if cell is None:
        raise RefError("year_not_available", f"{found[0]} has no column for {year}: "
                                                    f"{', '.join(entry['values'])}")
    if cell["value"] is None:
        raise RefError("reference_without_value", f"{found[0]} has no value"
                              f"{f' for {year}' if year else ''} ({cell['reason']}): say it is "
                              "missing in the text instead")
    return found[0], cell
```

Fichero `src/valor/runfile.py`:

```python
"""The file of a run (``<note>.json``): what the engine said, kept beside the note.

``valor report-tables --run PATH`` writes it; ``render-note``, ``check-note``, ``render-pdf`` and
``check-pdf`` read it and nothing else from the engine, so they need no database and no network, and
a note is checked against the figures it was written from even if the store has moved on since.
The check result sits beside it: ``<stem>.json`` and ``<stem>.check.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from valor.store import Document

RUN_FORMAT = "valor-run/1"
# The tables a note cannot go without: the key figures and the mapping overrides (a judgement, J) the
# figures were read with. ``check-note`` fails a note that lacks one the run has.
REQUIRED_TABLES = ("summary_figures", "overrides")
CHECK_SUFFIX = ".check.json"


class RunFileError(Exception):
    """The run file is missing, is not JSON or is not a run of this engine."""


def document_id(doc: Document) -> str:
    """The name a note cites a stored document by: the accession of a filing, or the folder name the
    document was stored under when it has none."""
    return doc.accession or f"doc-{hashlib.sha256(doc.url.encode()).hexdigest()[:12]}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document_entries(documents: Iterable[Document]) -> list[dict[str, Any]]:
    """What a citation may point at: id, kind, URL, filing date, the stored text and its hash. A
    text that is not on disk any more is listed without a hash, so a citation to it fails loudly."""
    out = []
    for doc in documents:
        path = Path(doc.text_path)
        out.append({"id": document_id(doc), "kind": doc.kind, "url": doc.url, "filed": doc.filed,
                    "text_path": str(path),
                    "text_sha256": sha256_file(path) if path.is_file() else None})
    return sorted(out, key=lambda entry: entry["id"])


def build_run(*, company: str, ticker: str | None, company_id: str, as_of: str,
              params: dict[str, Any], order: list[str], tables: dict[str, str],
              references: dict[str, dict[str, Any]], documents: list[dict[str, Any]],
              snapshots: list[dict[str, Any]], engine: str) -> dict[str, Any]:
    return {"format": RUN_FORMAT, "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "references": references, "documents": documents,
            "snapshots": snapshots}


def write_json(path: Path, payload: object) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_run(path: Path) -> dict[str, Any]:
    try:
        run = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RunFileError(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    except ValueError as exc:
        raise RunFileError(f"{path}: not valid JSON ({exc})") from exc
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        found = run.get("format") if isinstance(run, dict) else type(run).__name__
        raise RunFileError(f"{path}: not a run file of this engine (format {found!r}, "
                           f"expected {RUN_FORMAT!r}): run `valor report-tables ... --run {path}`")
    return run


def snapshots_of(path: Path) -> list[dict[str, Any]]:
    """The snapshots already registered in the run file at ``path``, if there is one: a new
    ``report-tables --run`` keeps them, because what was stored is not the engine's to forget."""
    try:
        return list(load_run(path)["snapshots"])
    except (RunFileError, KeyError):
        return []


def check_path(run_path: Path) -> Path:
    """``<stem>.check.json`` beside ``<stem>.json``."""
    return run_path.with_name(run_path.stem + CHECK_SUFFIX)
```

En `src/valor/cli.py`, sustituye:

```python
from decimal import Decimal, InvalidOperation
from typing import Any
```

por:

```python
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
```

En `src/valor/cli.py`, sustituye:

```python
import valor.quote as market
from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
```

por:

```python
import valor.quote as market
from valor import __version__
from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
```

En `src/valor/cli.py`, sustituye:

```python
from valor.redact import redact
from valor.report import report_tables, restrict_years
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
```

por:

```python
from valor.redact import redact
from valor.references import build_references
from valor.report import report_tables, restrict_years
from valor.runfile import (
    RunFileError,
    build_run,
    document_entries,
    load_run,
    snapshots_of,
    write_json,
)
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
```

En `src/valor/cli.py`, sustituye:

```python
        out["latest_note"] = recent["note"]
    _emit(out)
```

por:

```python
        out["latest_note"] = recent["note"]
    if args.run:
        path = Path(args.run)
        _guard_run_path(path, company)
        write_json(path, build_run(
            company=company.name, ticker=company.ticker, company_id=company.company_id,
            as_of=today.isoformat(),
            params={"years": args.years, "peers": list(args.peers), "fcf_window": args.fcf_window,
                    "lynch": args.lynch, "min_revenue_eur": format(minimum, "f")},
            order=list(tables), tables=tables,
            references=build_references(analysis, accounts, defensive, recent),
            documents=document_entries(ctx.store.documents(company.company_id)),
            snapshots=snapshots_of(path),
            engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}"))
        out["run"] = str(path)
    _emit(out)


def _guard_run_path(path: Path, company: Company) -> None:
    """A run file of another company at that path is somebody else's note: never overwritten."""
    if not path.exists():
        return
    try:
        other = load_run(path)["company_id"]
    except (RunFileError, KeyError):
        return  # not a run file (or a broken one): this command writes it afresh
    if other != company.company_id:
        raise CliError("run_of_another_company", f"{path} holds the run of {other}, not of "
                                                 f"{company.company_id}: use another path")
```

En `src/valor/cli.py`, sustituye:

```python
                   help="as in `valor graham`")
    s.set_defaults(func=cmd_report_tables)
```

por:

```python
                   help="as in `valor graham`")
    s.add_argument("--run", metavar="PATH",
                   help="also write the run file (<note>.json) the note commands read: tables, "
                        "quotable figures and stored documents")
    s.set_defaults(func=cmd_report_tables)
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_references.py tests/test_run_cli.py tests/test_report_cli.py tests/test_report_golden.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (38 pruebas nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if entry[\"series\"] and year is None:"
new = "if False:"
tests = ["tests/test_references.py"]
note = "a figure per year can be quoted without a year"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if not entry[\"series\"] and year is not None:"
new = "if False:"
tests = ["tests/test_references.py"]
note = "a figure of today can be quoted with a year"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "return [i for i in references if i.partition(\".\")[2] == name]"
new = "return [i for i in references if name in i]"
tests = ["tests/test_references.py"]
note = "a name matches every id that contains it"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if len(found) > 1:"
new = "if len(found) > 5:"
tests = ["tests/test_references.py"]
note = "an ambiguous name picks the first id"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "    if cell.get(\"mark\"):\n        text += f\" {cell['mark']}\"\n    return text"
new = "    return text"
tests = ["tests/test_references.py"]
note = "the text of a figure has no mark"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if kind.startswith(\"net_\") and value < 0:"
new = "if False and value < 0:"
tests = ["tests/test_references.py"]
note = "a net cash is shown as a negative debt"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "return dict(sorted(refs.items()))"
new = "return refs"
tests = ["tests/test_references.py"]
note = "the ids are not in a fixed order"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if cell[\"value\"] is None:\n        raise"
new = "if False:\n        raise"
tests = ["tests/test_references.py"]
note = "a figure with no value is quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "return list(load_run(path)[\"snapshots\"])"
new = "return []"
tests = ["tests/test_run_cli.py"]
note = "a new run forgets the stored snapshots"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "\"text_sha256\": sha256_file(path) if path.is_file() else None"
new = "\"text_sha256\": None"
tests = ["tests/test_run_cli.py"]
note = "a document is listed without the hash of its text"

[[mutation]]
task = "p3-9"
file = "src/valor/cli.py"
old = "if other != company.company_id:"
new = "if False:"
tests = ["tests/test_run_cli.py"]
note = "a run file of another company is overwritten"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "            unit = (\"shares\" if key.startswith(\"shares_\") and kind == \"millions\""
new = "            unit = (\"shares\" if False"
tests = ["tests/test_references.py"]
note = "a share count is quoted in money"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "for key, label, kind in BALANCE_ROWS:\n            refs[f\"latest.balance.{key}\"]"
new = "for key, label, kind in ():\n            refs[f\"latest.balance.{key}\"]"
tests = ["tests/test_references.py"]
note = "the interim balance cannot be quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "for key, label, kind in LATEST_MARKET_ROWS:\n            refs[f\"latest.market.{key}\"]"
new = "for key, label, kind in ():\n            refs[f\"latest.market.{key}\"]"
tests = ["tests/test_references.py"]
note = "the ratios over the last twelve months cannot be quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "\"shares\" if key == \"shares\" else \"currency\""
new = "\"currency\""
tests = ["tests/test_references.py"]
note = "the share count of the last twelve months is quoted in money"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "\"reason\": balance.get(\"reason\", \"not_computed\")}"
new = "\"reason\": \"not_computed\"}"
tests = ["tests/test_references.py"]
note = "a balance sheet the record lacks loses its reason"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "\"required\": [name for name in REQUIRED_TABLES if name in tables],"
new = "\"required\": [],"
tests = ["tests/test_run_cli.py"]
note = "a run that names no required table lets a note without its figures through"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "REQUIRED_TABLES = (\"summary_figures\", \"overrides\")"
new = "REQUIRED_TABLES = (\"summary_figures\",)"
tests = ["tests/test_run_cli.py"]
note = "the overrides table is not required: a note may leave out the judgements"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-9
```

Esperado: dieciocho líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Dos salen `KILLED (error: KeyError)`: las del balance intermedio y las de los ratios de los últimos doce meses, cuyo mutante quita las referencias y la prueba que las cita pide una que ya no está. El final dice `KILLS by assertion 16, by error 2, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/references.py src/valor/runfile.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): report-tables --run writes the run file with the figures a note can cite"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 10: `valor render-note`: las referencias se vuelven cifras del motor

La spec (paso 6 y 7 del procedimiento) dice que toda cifra del motor en la prosa se escribe como referencia, nunca como número tecleado, y que `render-note` «sustituye cada referencia por el valor del motor y su marca» dejando un ancla invisible con (línea, año). Esta tarea es ese comando y el primero que trabaja sobre ficheros: no abre el almacén ni pide el User-Agent de la SEC.

Decisiones fuera de la spec:

1. **La ancla es un comentario HTML alrededor del texto**: `<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->` (sin año: `<!--valor:market.per-->`). No se ve en Markdown ni en el PDF, sobrevive a cualquier editor y `check-note` (tarea 11) la lee con una sola expresión regular. Va en una línea: una ancla que cruza un salto no se reconoce.
2. **Se escribe la nota en su sitio**, de forma atómica, y solo si cambia. Es lo que dice la spec (`render-note <note.md> <run.json>` sin salida aparte) y deja un único fichero que el redactor sigue editando: las referencias ya hechas son anclas, y volver a ejecutar el comando **refresca** el texto de cada ancla desde la corrida. Las tablas ya pegadas **no** se refrescan: que una tabla pegada difiera de la del motor es justo lo que `check-note` tiene que ver.
3. **Todo o nada, y todos los errores a la vez.** Si una referencia no se resuelve, la nota no se toca y el error JSON (`render_failed`) trae la lista `issues` con línea, texto, código y mensaje de cada una (códigos de la tarea 9, más `unknown_table` y `malformed_reference`). Una pasada del redactor las arregla todas.
4. **`{{valor-table:<nombre>}}` inserta la tabla de la corrida**, con sus anclas de tabla. La spec dice «tablas del motor pegadas sin cambios»; pegarlas a mano desde la salida de `report-tables` sigue valiendo, el marcador evita el copiar y pegar.
5. **Los comandos sobre ficheros no construyen el contexto** (`on_files=True` en el parser): `render-note`, y después `check-note`, `snapshot`, `render-pdf` y `check-pdf`. Con el contexto, un comando de ficheros habría abierto la base de datos y exigido `VALOR_SEC_USER_AGENT` sin necesitar ninguna de las dos.
6. **Las notas se leen con saltos de línea LF**: una nota guardada por un editor de Windows (la bóveda vive en OneDrive) con `\r\n` se lee igual y se escribe con `\n`. Un solo formato evita que una comparación byte a byte falle por los saltos.

**Files:**
- Create: `src/valor/notes.py`, `tests/test_notes.py`, `tests/test_note_cli.py`
- Modify: `src/valor/cli.py`, `src/valor/runfile.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `references.resolve`, `RefError`; `runfile.load_run`, `write_json`.
- Produces: `valor.notes`: `REFERENCE`, `TABLE_PLACEHOLDER`, `ANCHOR`, `TABLE_BLOCK` (expresiones regulares de la sintaxis; la tarea 11 las reutiliza), `anchor(ref_id, year, text)`, `line_of(text, position)`, `render_note(text, run) -> Rendered(text, references, refreshed, tables)`, `RenderError(issues)`, `RenderIssue(line, text, code, message)`. `runfile.write_text(path, text)` (atómico). En `cli`: `_read_text(path, what)` (LF) y el comando `render-note` con `on_files=True`; el error JSON `run_file` para un fichero de corrida ilegible.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_notes.py`:

```python
"""``render-note``: references in, anchors and tables out."""

import pytest
from test_references import stubs

from valor.notes import ANCHOR, RenderError, render_note
from valor.references import build_references

TABLE = "<!-- valor-table:summary_figures -->\n**Cifras**\n\n| a | b |\n<!-- /valor-table:summary_figures -->"


def run():
    return {"references": build_references(*stubs()), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"]}


def test_a_reference_becomes_an_anchor_with_the_text_of_the_engine():
    out = render_note("Las ventas fueron {{valor:line.revenue:2023}} en 2023.", run())
    assert out.text == ("Las ventas fueron <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> "
                        "en 2023.")
    assert (out.references, out.refreshed, out.tables) == (1, 0, [])


def test_a_figure_of_today_has_no_year_in_its_anchor():
    out = render_note("PER {{valor:market.per}}.", run())
    assert out.text == "PER <!--valor:market.per-->30,0x Q<!--/valor-->."


def test_the_name_without_namespace_is_written_in_full_in_the_anchor():
    out = render_note("{{valor:revenue:2022}}", run())
    assert out.text == "<!--valor:line.revenue@2022-->100,0 M USD ✓<!--/valor-->"


def test_a_table_placeholder_is_the_table_of_the_run_to_the_letter():
    out = render_note("Antes\n\n{{valor-table:summary_figures}}\n\nDespués", run())
    assert out.text == f"Antes\n\n{TABLE}\n\nDespués" and out.tables == ["summary_figures"]


def test_rendering_a_rendered_note_changes_nothing():
    once = render_note("{{valor:line.revenue:2023}} y {{valor:market.per}}\n{{valor-table:summary_figures}}",
                       run())
    twice = render_note(once.text, run())
    assert twice.text == once.text and twice.references == 0 and twice.refreshed == 2


def test_an_anchor_that_went_stale_is_written_again_from_the_run():
    stale = "<!--valor:line.revenue@2023-->999,0 M USD ✓<!--/valor-->"
    out = render_note(stale, run())
    assert out.text == "<!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->" and out.refreshed == 1


def test_a_pasted_table_is_not_touched_even_if_it_is_not_the_one_of_the_run():
    pasted = TABLE.replace("| a | b |", "| a | c |")
    assert render_note(pasted, run()).text == pasted  # check-note is the one that compares it


def test_every_problem_is_reported_on_its_line_and_none_is_rendered():
    note = ("uno {{valor:line.revenue:2023}}\n"
            "dos {{valor:nothing:2023}}\n"
            "tres {{valor:line.revenue}}\n"
            "cuatro {{valor:line.eps_diluted:2023}}\n"
            "cinco {{valor-table:nope}}\n"
            "seis {{valor:Revenue:2023}}\n"
            "siete {{ valor:line.revenue:2023 }}\n")
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    got = [(i.line, i.code) for i in err.value.issues]
    assert got == [(2, "unknown_reference"), (3, "year_required"), (4, "reference_without_value"),
                   (5, "unknown_table"), (6, "malformed_reference"), (7, "malformed_reference")]
    assert "line 2" in str(err.value)


def test_the_lines_reported_are_those_of_the_note_even_after_a_table_was_inserted():
    note = "{{valor-table:summary_figures}}\n{{valor:nothing:2023}}"
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    assert [i.line for i in err.value.issues] == [2]


def test_an_anchor_is_a_single_line_so_a_stray_close_cannot_swallow_a_paragraph():
    text = "<!--valor:line.revenue@2023-->\n120,0 M USD ✓<!--/valor-->"
    assert not ANCHOR.search(text)
```

Fichero `tests/test_note_cli.py`:

```python
"""``valor render-note`` on Apple: in place, all or nothing, and without the store."""

import json

from run_support import World

from valor.cli import main

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
        "{{valor-table:summary_figures}}\n")


def render(world: World, tmp_path, note_text=NOTE, run_path=None, env=None):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(note_text, encoding="utf-8")
    run = run_path or world.copy_to(tmp_path)
    env = env or {"VALOR_DATA_DIR": str(tmp_path / "nowhere")}
    return note, main(["render-note", str(note), str(run)], env=env)


def test_the_note_is_rewritten_in_place_with_the_figures_and_tables_of_the_run(aapl_world, tmp_path, capsys):
    note, code = render(aapl_world, tmp_path)
    out = json.loads(capsys.readouterr().out)
    text = note.read_text(encoding="utf-8")
    assert code == 0 and out == {"note": str(note), "references_rendered": 1, "anchors_refreshed": 0,
                                 "tables_inserted": ["summary_figures"]}
    assert "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->" in text
    assert aapl_world.run["tables"]["summary_figures"] in text
    assert "{{" not in text and not (tmp_path / "Apple (AAPL) 2026-10-22.md.tmp").exists()


def test_it_needs_neither_the_store_nor_the_sec_user_agent(aapl_world, tmp_path, capsys):
    _, code = render(aapl_world, tmp_path, env={"VALOR_DATA_DIR": str(tmp_path / "no-data")})
    capsys.readouterr()
    assert code == 0 and not (tmp_path / "no-data").exists()  # not even the folder of the database


def test_a_note_with_a_bad_reference_is_left_exactly_as_it_was(aapl_world, tmp_path, capsys):
    text = NOTE + "y {{valor:line.revenue:1999}}\n"
    note, code = render(aapl_world, tmp_path, text)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "render_failed"
    assert out["issues"] == [{"line": 6, "text": "{{valor:line.revenue:1999}}",
                              "code": "year_not_available", "message": out["issues"][0]["message"]}]
    assert note.read_text(encoding="utf-8") == text


def test_a_run_file_that_is_not_one_is_said_so(aapl_world, tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text('{"format": "other"}', encoding="utf-8")
    _, code = render(aapl_world, tmp_path, run_path=bad)
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    _, code = render(aapl_world, tmp_path, run_path=tmp_path / "missing.json")
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"


def test_a_note_that_does_not_exist_is_an_io_error(aapl_world, tmp_path, capsys):
    code = main(["render-note", str(tmp_path / "none.md"), str(aapl_world.run_path)],
                env={"VALOR_DATA_DIR": str(tmp_path)})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "io"


def test_a_note_saved_with_windows_line_ends_is_read_and_written_with_unix_ones(aapl_world, tmp_path, capsys):
    note = tmp_path / "n.md"
    note.write_bytes(b"uno {{valor:line.revenue:2023}}\r\ndos\r\n")
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    capsys.readouterr()
    assert code == 0 and b"\r" not in note.read_bytes()


def test_rendering_twice_writes_nothing_the_second_time(aapl_world, tmp_path, capsys):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()
    first = note.stat().st_mtime_ns
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and (out["references_rendered"], out["anchors_refreshed"]) == (0, 1)
    assert note.stat().st_mtime_ns == first
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_notes.py tests/test_note_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.notes'`; `pytest` se detiene ahí y no corre las del comando.

- [ ] **Step 3: Implementar**

Fichero `src/valor/notes.py`:

```python
"""The syntax of a note and ``render-note``: references in, anchors and tables out.

A note is Markdown written in Spanish. The engine's figures never appear in it as typed numbers:

* ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a figure of today) becomes
  ``<!--valor:<id>@<FY>-->383.285,0 M USD ✓<!--/valor-->``: the text is the engine's, the comment
  is the invisible anchor ``check-note`` reads back (which line, which year);
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``).

Rendering again is harmless: an anchor already there is refreshed from the run, a table already
pasted is left as it is (``check-note`` compares it byte for byte).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from valor.references import RefError, resolve

ID = r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*"
REFERENCE = re.compile(r"\{\{valor:(" + ID + r")(?::(\d{4}))?\}\}")
TABLE_PLACEHOLDER = re.compile(r"\{\{valor-table:([a-z0-9_]+)\}\}")
ANCHOR = re.compile(r"<!--valor:(" + ID + r")(?:@(\d{4}))?-->(.*?)<!--/valor-->")
ANCHOR_OPEN = "<!--valor:{id}{at}-->"
ANCHOR_CLOSE = "<!--/valor-->"
TABLE_BLOCK = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->\n.*?\n<!-- /valor-table:\1 -->", re.S)
ANY_PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}\}?")  # anything that looks like one


@dataclass(frozen=True)
class RenderIssue:
    line: int
    text: str
    code: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"line": self.line, "text": self.text, "code": self.code, "message": self.message}


class RenderError(Exception):
    """Nothing was rendered: ``issues`` says why, all of them, so one pass fixes the note."""

    def __init__(self, issues: list[RenderIssue]):
        super().__init__(f"{len(issues)} reference(s) cannot be rendered: "
                         + "; ".join(f"line {i.line}: {i.text} ({i.code})" for i in issues))
        self.issues = issues


@dataclass(frozen=True)
class Rendered:
    text: str
    references: int  # placeholders turned into anchors
    refreshed: int  # anchors that were already there, written again from the run
    tables: list[str]  # the tables inserted, by name


def anchor(ref_id: str, year: str | None, text: str) -> str:
    at = f"@{year}" if year else ""
    return ANCHOR_OPEN.format(id=ref_id, at=at) + text + ANCHOR_CLOSE


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def render_note(text: str, run: dict[str, Any]) -> Rendered:
    """The note with every reference an anchor, every anchor fresh and every table placeholder the
    table of the run. The passes that keep the number of lines come first, so every issue is
    reported on the line it has in the note as it was written."""
    issues: list[RenderIssue] = []
    references, tables = run["references"], run["tables"]
    done = {"references": 0, "refreshed": 0}
    inserted: list[str] = []

    def figure(kind: str):
        def handle(match: re.Match[str], line: int) -> str:
            try:
                ref_id, cell = resolve(references, match[1], match[2])
            except RefError as exc:
                issues.append(RenderIssue(line, match[0], exc.code, str(exc)))
                return match[0]
            done[kind] += 1
            return anchor(ref_id, match[2], cell["text"])
        return handle

    def table(match: re.Match[str], line: int) -> str:
        if match[1] not in tables:
            issues.append(RenderIssue(line, match[0], "unknown_table",
                                      f"{match[1]!r} is not a table of this run: "
                                      f"{', '.join(run['order'])}"))
            return match[0]
        inserted.append(match[1])
        return tables[match[1]]

    out = _pass(ANCHOR, text, figure("refreshed"))  # before the new ones: those are fresh already
    out = _pass(REFERENCE, out, figure("references"))
    for stray in ANY_PLACEHOLDER.finditer(out):
        if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):
            issues.append(RenderIssue(line_of(out, stray.start()), stray[0], "malformed_reference",
                                      "a reference is {{valor:<id>:<FY>}}, {{valor:<id>}} or "
                                      "{{valor-table:<name>}}, all in lower case"))
    out = _pass(TABLE_PLACEHOLDER, out, table)
    if issues:
        raise RenderError(sorted(issues, key=lambda i: i.line))
    return Rendered(out, done["references"], done["refreshed"], inserted)


def _pass(pattern: re.Pattern[str], text: str, handle) -> str:
    return pattern.sub(lambda m: handle(m, line_of(text, m.start())), text)
```

En `src/valor/runfile.py`, sustituye:

```python

def write_json(path: Path, payload: object) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
```

por:

```python

def write_text(path: Path, text: str) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    os.replace(tmp, path)


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.overrides import (
```

por:

```python
from valor.normalise import NormaliseError
from valor.notes import RenderError, render_note
from valor.overrides import (
```

En `src/valor/cli.py`, sustituye:

```python
    write_json,
)
```

por:

```python
    write_json,
    write_text,
)
```

En `src/valor/cli.py`, sustituye:

```python
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    sqlite3.Error: "database", OSError: "io",
```

por:

```python
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    RunFileError: "run_file",
    sqlite3.Error: "database", OSError: "io",
```

En `src/valor/cli.py`, sustituye:

```python

# ---- entry point -----------------------------------------------------------------------------
```

por:

```python

# ---- the commands on files: the note and the run file, no store, no network -------------------


def _read_text(path: Path, what: str) -> str:
    """A note or a run file as text with LF line ends, whatever editor saved it."""
    try:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except OSError as exc:
        raise CliError("io", f"{what} {path} cannot be read ({exc.strerror or exc})") from exc
    except UnicodeDecodeError as exc:
        raise CliError("io", f"{what} {path} is not UTF-8 text ({exc.reason})") from exc


def cmd_render_note(config: Config, args: argparse.Namespace) -> None:
    """Write the note again with every ``{{valor:...}}`` reference an anchor and the engine's text,
    every anchor refreshed from the run and every ``{{valor-table:...}}`` the table of the run.
    All or nothing: if one reference cannot be resolved the note is not touched."""
    note, run = Path(args.note), load_run(Path(args.run))
    text = _read_text(note, "the note")
    try:
        rendered = render_note(text, run)
    except RenderError as exc:
        raise CliError("render_failed", str(exc), issues=[i.as_dict() for i in exc.issues]) from exc
    if rendered.text != text:
        write_text(note, rendered.text)
    _emit({"note": str(note), "references_rendered": rendered.references,
           "anchors_refreshed": rendered.refreshed, "tables_inserted": rendered.tables})


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_status)
    return p
```

por:

```python
    s.set_defaults(func=cmd_status)
    s = sub.add_parser("render-note", help="put the engine's figures and tables into a note")
    s.add_argument("note", help="the Markdown note, rewritten in place")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_note, on_files=True)
    return p
```

En `src/valor/cli.py`, sustituye:

```python
        tokens.append(config.alpha_vantage_key)  # a key has no "@": replaced whatever its length
        ctx = build_context(config)
        try:
            args.func(ctx, args)
        finally:
            ctx.store.close()
    except CliError as exc:
```

por:

```python
        tokens.append(config.alpha_vantage_key)  # a key has no "@": replaced whatever its length
        if getattr(args, "on_files", False):  # a note and a run file: no store, no network
            args.func(config, args)
        else:
            ctx = build_context(config)
            try:
                args.func(ctx, args)
            finally:
                ctx.store.close()
    except CliError as exc:
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_notes.py tests/test_note_cli.py tests/test_run_cli.py tests/test_references.py
.venv/bin/ruff check -q .
```

Esperado: 17 pruebas nuevas pasan, las anteriores siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "out = _pass(ANCHOR, text, figure(\"refreshed\"))"
new = "out = text"
tests = ["tests/test_notes.py"]
note = "an anchor that went stale is never refreshed"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "    out = _pass(ANCHOR, text, figure(\"refreshed\"))  # before the new ones: those are fresh already\n    out = _pass(REFERENCE, out, figure(\"references\"))"
new = "    out = _pass(REFERENCE, text, figure(\"references\"))\n    out = _pass(ANCHOR, out, figure(\"refreshed\"))"
tests = ["tests/test_notes.py"]
note = "the anchors just written are counted as refreshed"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "raise RenderError(sorted(issues, key=lambda i: i.line))"
new = "raise RenderError(issues)"
tests = ["tests/test_notes.py"]
note = "the issues are not in the order of the note"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):"
new = "if False:"
tests = ["tests/test_notes.py"]
note = "a malformed reference is left in the note"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "return text.count(\"\\n\", 0, position) + 1"
new = "return text.count(\"\\n\", 0, position)"
tests = ["tests/test_notes.py"]
note = "the lines are counted from zero"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "if match[1] not in tables:"
new = "if match[1] not in tables and False:"
tests = ["tests/test_notes.py"]
note = "an unknown table placeholder fails with a KeyError"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = "if rendered.text != text:\n        write_text(note, rendered.text)"
new = "if True:\n        write_text(note, rendered.text)"
tests = ["tests/test_note_cli.py"]
note = "a note that did not change is written again"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = "if getattr(args, \"on_files\", False):"
new = "if False:"
tests = ["tests/test_note_cli.py"]
note = "render-note opens the store and asks for the SEC user agent"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = ".decode(\"utf-8\").replace(\"\\r\\n\", \"\\n\")"
new = ".decode(\"utf-8\")"
tests = ["tests/test_note_cli.py"]
note = "a note with Windows line ends keeps them"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-10
```

Esperado: nueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. La de la tabla desconocida sale `KILLED (error: KeyError)`: el mutante hace que el camino de error lance una excepción, que es lo que la prueba del error pone a prueba.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/notes.py src/valor/runfile.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): render-note puts the engine's figures and tables into a note"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 11: `valor check-note`: cada número de la nota tiene dueño

Es la barrera que la spec pone entre la redacción y el informe: «cada número de la nota es del motor, está citado, está marcado como externo o no necesita fuente; todo lo demás falla». Esta tarea cubre las reglas 1, 2, 4, 5 y 6 de la spec y el fichero `check.json`; la regla 3 (citas literales) es la tarea 13 y entra en el mismo `check_note` antes de las externas. Lee la nota y el fichero de corrida y nada más: ni almacén, ni red, ni documentos.

Decisiones fuera de la spec:

1. **Orden de la pasada.** Primero se reclama lo que el motor escribió (tablas y anclas) y se **borra con espacios** del texto, de modo que las posiciones y las líneas no se mueven; luego los marcadores externos; luego se quitan los comentarios HTML y las URL; lo que queda se separa en números y cada uno es permitido por patrón, año, cubierto por un marcador externo o un fallo `uncited_number` con su línea. Una cifra del motor tecleada a mano **falla aunque sea correcta**: la spec exige que se escriba como referencia.
2. **Ancla y cifra.** El texto de una ancla vale si es idéntico al del motor o si, leído, tiene la forma del motor (prefijo `Caja neta` solo si el neto es negativo, la unidad exacta, la marca exacta) y su número coincide con el valor del motor **a la precisión de los decimales escritos** (±medio dígito). Las cifras con `<0,1` se comparan con su cota. Si no coincide, el mensaje dice cuál de los dos fallos de la spec es: `anchor_wrong_year` (es el valor de esa línea en otro año), `anchor_wrong_line` (es el valor de otra línea con la misma unidad en ese año) o `anchor_value` (ninguno: un dígito cambiado).
3. **Un año es un entero de cuatro cifras, entre 1990 y 2100, sin separador, signo, decimales ni unidad.** `2050` es un año; `2.050 M€` y `1.998` son importes y necesitan fuente. El punto antes de exactamente tres cifras es separador de miles, la coma es el decimal, y un punto tras otras cifras (`12.5`) es un decimal inglés.
4. **Los números de la plantilla son una lista corta y explícita** en `tokens.TEMPLATE_NUMBERS` (`de 7 criterios`, `7 pruebas`, `5 fuentes`, `15 puntos de Fisher` y el `10 años` de un encabezado), más la numeración de listas y encabezados y las marcas de pie `[n]` cuando la nota tiene esa línea de pie. **Cada patrón libera el número que nombra y nada más de su frase ni de su línea:** «subió 15 puntos» o «un 7 %» no son la plantilla, y un encabezado que acaba en «10 años» no libera las otras cifras de su línea. Añadir un patrón es una decisión del que toca la plantilla, no una sorpresa del que redacta.
5. **Un marcador `[externa, no verificada: <URL>]` cubre la frase en la que termina**, desde el final de la frase anterior de la misma línea (`.`, `!` o `?` seguidos de espacio) o el principio de la línea. Exige una URL; la spec pide además un tier 3-4 y eso no se comprueba aquí (el tier lo da `snapshot`, tarea 12). Un marcador abierto y no cerrado en su línea, o mal escrito, es `external_malformed` (no cubre nada). La URL que **ninguna instantánea de la corrida guarda** no falla, pero `check.json` la lista en `external_unregistered`: el nivel y la fuente los juzga la skill, y esto es lo que necesita ver.
6. **Una tabla del motor ausente en la nota no es un fallo, salvo las obligatorias**: `tables.missing` lista las que faltan, y una nota puede ser corta. Las que la corrida marca como `required` (Task 9: `summary_figures` y, si hay, `overrides`) sí tienen que estar: sin ellas el informe saldría sin las cifras clave o sin la lista de juicios con que se leyeron, y `check-note` da `table_required`. Una tabla presente pero alterada es `table_changed`, no además `table_required`.
7. **El resultado se guarda siempre** junto a la corrida, `<nota>.check.json`, también cuando falla (con `ok: false` y los hallazgos), con el hash SHA-256 de la nota con saltos LF. El PDF (tarea 14) se niega a salir sin un `check.json` con `ok: true` y el mismo hash. El código de salida es 1 si hay hallazgos, y el error JSON `note_check_failed` los trae todos.
8. **Referencias sin renderizar** (`{{valor:…}}`, `{{valor-table:…}}`) y anclas mal formadas (abiertas sin cerrar, partidas en dos líneas) son hallazgos, no se ignoran.
9. **Un número pegado a letras sigue siendo un número** (`12B`, `30bps`, `250MM`, `$12K`): los nombres con cifras se distinguen por lo que los precede (`Q3`, `COVID-19`), por la forma que cierran (`10-K`, `20-F`) o por un patrón que los nombra (`Item 1A`, `1.º`). Sin esto, una cifra con sufijo se colaba como si fuera una etiqueta.
10. **Una imagen (`![](…)`) y una entidad numérica (`&#x34;`) son hallazgos** (`image_not_allowed`, `entity_not_allowed`) fuera de los comentarios: una cifra pintada en una imagen o escrita con entidades no la leería nadie. `render-pdf` tampoco las interpreta (Task 14).
11. **El resultado lleva el hash de la corrida** (`run_sha256`): la comprobación vale para esa corrida y no para otra con el mismo nombre (Task 14, Task 15).

**Files:**
- Create: `src/valor/tokens.py`, `src/valor/notecheck.py`, `tests/test_tokens.py`, `tests/test_notecheck.py`, `tests/test_check_cli.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notes.ANCHOR`, `notes.line_of`; `references.CURRENT`; `runfile.load_run`, `write_json`, `check_path`; `cli._read_text`.
- Produces: `valor.tokens`: `Token(start, end, text, value, places, grouped, unit)` con `is_year`, `parse_number(body)`, `numeric_tokens(text)`, `allowed_spans(text)`, `TEMPLATE_NUMBERS`. `valor.notecheck`: `CHECK_FORMAT = "valor-check/1"`, `note_hash(text) -> str`, `Finding(rule, code, line, token, message)`, `CheckResult` (`note_sha256`, `run_sha256`, `findings`, `counts`, `tables_matched`, `tables_missing`, `unregistered_urls`, `ok`, `as_dict()`), `check_anchor(...)` y `check_note(text, run) -> CheckResult`. Códigos de hallazgo: `unrendered_reference`, `table_unterminated`, `table_unknown`, `table_changed`, `anchor_unknown`, `anchor_shape`, `anchor_wrong_year`, `anchor_wrong_line`, `anchor_value`, `anchor_malformed`, `external_without_url`, `external_malformed`, `table_required`, `image_not_allowed`, `entity_not_allowed`, `uncited_number` (los de la regla 3 los añade la Task 13). En `cli`: el comando `check-note <note> <run>` (`on_files=True`) y el error JSON `note_check_failed`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_tokens.py`:

```python
"""The numbers of a text as a Spanish note writes them, and the few that need no source."""

from decimal import Decimal

import pytest

from valor.tokens import allowed_spans, numeric_tokens, parse_number

D = Decimal


def values(text):
    return [t.value for t in numeric_tokens(text)]


@pytest.mark.parametrize("body, value, places, grouped", [
    ("12", D(12), 0, False),
    ("12,5", D("12.5"), 1, False),
    ("12.5", D("12.5"), 1, False),            # an English decimal: a dot after other than 3 digits
    ("1.998", D(1998), 0, True),              # a dot before exactly three digits is a thousands mark
    ("1.234.567,80", D("1234567.80"), 2, True),
])
def test_a_number_is_read_the_spanish_way(body, value, places, grouped):
    assert parse_number(body) == (value, places, grouped)


def test_a_sign_a_unit_and_the_digits_after_the_comma_are_kept():
    (token,) = numeric_tokens("cayó un -12,5 % en el año")
    assert (token.value, token.places, token.unit, token.is_year) == (D("-12.5"), 1, "%", False)
    assert [t.unit for t in numeric_tokens("5x, 10 M€ y 3 veces")] == ["x", "M€", "veces"]


@pytest.mark.parametrize("text, year", [
    ("en 2050", True), ("en 2023", True), ("en 1990", True), ("en 2100", True),
    ("en 1989", False), ("en 2101", False), ("en FY2023", True),
    ("2.050 M€", False),                      # an amount: a separator and a unit
    ("1.998", False),                         # an amount with a thousands mark
    ("2050 M€", False), ("2023,5", False), ("-2023", False),
    ("2000\u00a0M€", False), ("2000\u202fM€", False), ("2000\u00a0%", False),  # a no-break space is a space
    ("2000 m€", False), ("2000 MM USD", False), ("2000 mn", False),
])
def test_only_a_bare_four_digit_integer_between_1990_and_2100_is_a_year(text, year):
    (token,) = numeric_tokens(text)
    assert token.is_year is year


@pytest.mark.parametrize("text", ["el 10-K de 2023", "una 20-F", "el 10-Q", "el trimestre Q3", "COVID-19",
                                  "http://x.org/a1b2", "H2O y H-1B y S-1", "el FY23", "### overrides_1",
                                  "### latest_ltm_2", "el COVID-19 en Q3"])
def test_names_that_contain_digits_are_not_numbers(text):
    assert [t.text for t in numeric_tokens(text) if t.text != "2023"] == []


@pytest.mark.parametrize("text, found", [
    ("una deuda de 12B USD", ["12"]), ("subió 30bps", ["30"]), ("unos 15pp", ["15"]),
    ("250MM de ventas", ["250"]), ("$12K", ["12"]), ("la red 5G", ["5"]), ("a 30-day", ["30"]),
    ("12B y 7M", ["12", "7"]),
    # the same thing from the other side: what is before the figure does not hide it
    ("_394.328 M€_ de ventas", ["394.328"]), ("__12 %__", ["12"]), ("Deuda USD394 millones", ["394"]),
    ("ROCE42,7 %", ["42,7"]), ("margen-45 %", ["-45"]), ("ROCE-45%", ["-45"]), ("top-10 %", ["-10"]),
    ("394-MM", ["394"]), ("12-M", ["12"]), ("SP500", ["500"]),
])
def test_digits_touching_letters_are_still_a_number(text, found):
    assert [t.text for t in numeric_tokens(text)] == found


def free_numbers(text):
    """The numeric tokens of ``text`` that no pattern frees."""
    spans = allowed_spans(text)
    return [t.text for t in numeric_tokens(text)
            if not any(a <= t.start and t.end <= b for a, b, _ in spans)]


def test_dates_pages_and_the_numbers_of_the_template_need_no_source():
    text = ("Cierre el 2023-09-30 y el 22 de octubre de 2026 (30/09/2023), p. 45 y págs. 3-4.\n"
            "## 2. Foso\nEl negocio cumple 3 de 7 pruebas; mira 5 fuentes y 15 puntos de Fisher.\n"
            "## Cifras de 10 años\n1. Primero\nSegún la fuente [3].\n[3] Memoria anual\n")
    # left over: the year of the long date (a year needs no source on its own) and the engine's count
    # of "cumple 3 de 7", which must be a reference
    assert free_numbers(text) == ["2026", "3"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"date", "page", "template"}


def test_a_number_outside_those_patterns_is_not_allowed():
    assert free_numbers("Compraron 120 acciones el 3 de marzo.") == ["120"]


def test_a_place_or_an_order_is_not_an_amount_but_only_up_to_two_digits():
    text = "Ver la clase 1A, el Item 1A y la Nota 12; el 1.º trimestre y el 3.er año; la sección 450."
    assert free_numbers(text) == ["450"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"label"}


@pytest.mark.parametrize("text, left", [
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", ["394.328", "45"]),  # only the 10 is freed
    ("El ROCE medio es de 7 %.", ["7"]),
    ("La deuda es de 7 M€.", ["7"]),
    ("El margen subió 15 puntos.", ["15"]),
    ("Mira 5 empresas y 7 criterios nuevos de Graham.", ["5"]),
    ("Ingresos [4500] M€ y [99].", ["4500", "99"]),  # no footnote has those numbers
    ("La parte 40 % del negocio.", ["40"]),  # a label or a page frees no amount: a unit follows it
    ("En la nota 12 M€ de deuda.", ["12"]), ("Sección 87 %.", ["87"]), ("Apartado 3 mil millones.", ["3"]),
    ("En la página 394328 millones.", ["394328"]), ("Mira p. 394328 y págs. 12345.", ["394328", "12345"]),
    ("El ROCE fue [42].", ["42"]),
    ("450. El resto.", ["450"]),
])
def test_a_pattern_of_the_template_frees_its_number_and_no_more(text, left):
    assert free_numbers(text) == left


def test_a_footnote_mark_is_free_only_when_the_note_has_that_footnote():
    assert free_numbers("Dato [2].\n\n[2] Informe anual, p. 10\n") == []
    assert free_numbers("Dato [2].\n\n- [2] Informe anual\n") == []
    assert free_numbers("Dato [2] y [3].\n\n[2] Informe anual\n") == ["3"]
```

Fichero `tests/test_notecheck.py`:

```python
"""``check-note``: what the engine gave, what is sourced, what needs no source, and the rest."""

import copy

import pytest
from test_references import stubs

from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.references import build_references

TABLE = ("<!-- valor-table:summary_figures -->\n**Cifras**\n\n| Ventas | 120,0 |\n| EBIT | 30,0 |\n"
         "<!-- /valor-table:summary_figures -->")


def run():
    refs = build_references(*stubs())
    ebit = copy.deepcopy(refs["line.revenue"])  # another line in the same unit: 25 and 30
    ebit["label"] = "EBIT"
    for year, value in (("2022", "25000000"), ("2023", "30000000")):
        ebit["values"][year] = {"value": value, "mark": "✓", "text": f"{int(value) // 10**6},0 M USD ✓",
                                "caveats": [], "reason": None}
    refs["line.ebit"] = ebit
    return {"references": dict(sorted(refs.items())), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"], "engine": "valor test", "as_of": "2026-10-22"}


def anchored(ref_id, year, text):
    where = f"{ref_id}@{year}" if year else ref_id
    return f"<!--valor:{where}-->{text}<!--/valor-->"


def codes(text):
    return [(f.code, f.line, f.token) for f in check_note(text, run()).findings]


def test_a_note_made_of_references_and_words_passes_and_says_what_it_counted():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} y el PER "
              "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
    text = render_note(source, run()).text
    result = check_note(text, run())
    assert result.ok and result.findings == []
    assert result.tables_matched == ["summary_figures"] and result.tables_missing == []
    assert result.counts["anchors"] == 2 and result.counts["tables"] == 1
    assert result.counts["years"] == 1 and result.counts["uncited"] == 0
    assert result.as_dict()["format"] == CHECK_FORMAT and result.as_dict()["ok"] is True
    assert result.note_sha256 == note_hash(text)


def test_an_invented_number_fails_with_its_line():
    assert codes("Hola.\n\nLa empresa gana 4,2 M USD al año.\n") == [("uncited_number", 3, "4,2")]


def test_an_engine_figure_typed_by_hand_fails_even_when_it_is_right():
    assert codes("Las ventas fueron 120,0 M USD en 2023.") == [("uncited_number", 1, "120,0")]


def test_the_right_number_of_another_year_is_named_as_such():
    text = "Ventas: " + anchored("line.revenue", "2023", "100,0 M USD ✓")  # 100,0 is 2022
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_year")
    assert "line.revenue in 2022" in found.message


def test_the_right_number_of_another_line_is_named_as_such():
    text = "EBIT: " + anchored("line.ebit", "2023", "120,0 M USD ✓")  # 120,0 is revenue 2023
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_line")
    assert "line.revenue" in found.message


def test_a_transposed_digit_is_a_wrong_value():
    text = "Ventas: " + anchored("line.revenue", "2023", "210,0 M USD ✓")
    (found,) = check_note(text, run()).findings
    assert found.code == "anchor_value" and "120,0 M USD ✓" in found.message


def test_the_digits_shown_may_be_fewer_but_must_round_to_the_engine():
    ok = "Ventas: " + anchored("line.revenue", "2023", "120 M USD ✓")
    off = "Ventas: " + anchored("line.revenue", "2023", "121 M USD ✓")
    assert check_note(ok, run()).ok
    assert [f.code for f in check_note(off, run()).findings] == ["anchor_value"]


@pytest.mark.parametrize("shown", ["120,0 M USD", "120,0 M EUR ✓", "120,0 ✓", "unas 120,0 M USD ✓"])
def test_the_unit_and_the_mark_of_the_engine_are_part_of_the_figure(shown):
    (found,) = check_note("V " + anchored("line.revenue", "2023", shown), run()).findings
    assert found.code == "anchor_shape"


def test_an_anchor_for_a_figure_the_run_does_not_have_fails():
    for ref, year in (("line.nothing", "2023"), ("line.revenue", "1999"), ("line.eps_diluted", "2023"),
                      ("market.per", "2023"), ("line.revenue", None)):
        found = check_note("x " + anchored(ref, year, "1,0"), run()).findings
        assert [f.code for f in found] == ["anchor_unknown"], (ref, year)


def test_a_figure_too_small_for_its_digits_is_checked_against_its_bound():
    refs = run()
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.0004", text="<0,1 % ✓")
    assert check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.04", text="4,0 % ✓")
    assert not check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok


def test_net_cash_is_shown_without_sign_and_with_its_prefix():
    refs = run()
    cash = {"label": "Caja neta", "kind": "net_millions", "unit": "M USD", "scale": "1000000",
            "series": False, "values": {"current": {"value": "-12000000", "mark": "✓", "reason": None,
                                                     "text": "Caja neta 12,0 M USD ✓", "caveats": []}}}
    refs["references"]["market.net_cash"] = cash
    def check(shown):
        return [f.code for f in check_note("x " + anchored("market.net_cash", None, shown), refs).findings]

    assert check("Caja neta 12,0 M USD ✓") == []
    assert check("Caja neta 12,5 M USD ✓") == ["anchor_value"]
    assert check("12,0 M USD ✓") == ["anchor_shape"]


def test_an_anchor_that_is_not_closed_on_its_line_is_malformed():
    text = "a <!--valor:line.revenue@2023-->120,0 M USD ✓\n<!--/valor--> b"
    # its figure is then nobody's: it is reported as uncited too
    assert [f.code for f in check_note(text, run()).findings] == [
        "anchor_malformed", "uncited_number", "anchor_malformed"]


def test_a_reference_that_was_not_rendered_fails():
    assert codes("Ventas {{valor:line.revenue:2023}}.\nOtra {{valor-table:summary_figures}}") == [
        ("unrendered_reference", 1, "{{valor:line.revenue:2023}}"),
        ("unrendered_reference", 2, "{{valor-table:summary_figures}}")]


def test_a_table_pasted_with_one_changed_character_fails_on_its_line():
    changed = TABLE.replace("| Ventas | 120,0 |", "| Ventas | 120,5 |")
    (found,) = check_note("# Nota\n\n" + changed + "\n", run()).findings
    assert (found.rule, found.code, found.line) == (1, "table_changed", 6)
    assert "| Ventas | 120,0 |" in found.message and found.token == "| Ventas | 120,5 |"


def test_a_table_with_an_extra_or_a_missing_line_fails():
    more = TABLE.replace("| EBIT | 30,0 |\n", "| EBIT | 30,0 |\n| Otra | 1 |\n")
    fewer = TABLE.replace("| EBIT | 30,0 |\n", "")
    assert [f.code for f in check_note(more, run()).findings] == ["table_changed"]
    assert [f.code for f in check_note(fewer, run()).findings] == ["table_changed"]


def test_a_table_that_is_never_closed_fails_and_hides_nothing_after_it():
    text = "<!-- valor-table:summary_figures -->\n**Cifras**\n\nAdemás ganó 99,9 M USD."
    assert [f.code for f in check_note(text, run()).findings] == ["table_unterminated", "uncited_number"]


def test_a_table_opened_again_before_it_is_closed_fails_on_the_first_opening():
    text = "<!-- valor-table:summary_figures -->\nIntro\n" + TABLE
    assert [(f.code, f.line) for f in check_note(text, run()).findings] == [("table_unterminated", 1)]


def test_a_table_closed_but_never_opened_and_a_table_the_run_does_not_have_fail():
    assert [f.code for f in check_note("x\n<!-- /valor-table:summary_figures -->", run()).findings] \
        == ["table_unterminated"]
    other = "<!-- valor-table:nothing -->\n| 1 |\n<!-- /valor-table:nothing -->"
    assert [f.code for f in check_note(other, run()).findings] == ["table_unknown"]


def test_the_tables_of_the_run_that_the_note_does_not_have_are_listed_not_failed():
    result = check_note("Una nota corta.\n", run())
    assert result.ok and result.tables_missing == ["summary_figures"] and result.tables_matched == []


def test_a_table_the_run_requires_cannot_be_left_out_of_the_note():
    required = {**run(), "required": ["summary_figures"]}
    result = check_note("Una nota corta.\n", required)
    assert [(f.code, f.token) for f in result.findings] == [("table_required", "summary_figures")]
    assert check_note(TABLE + "\n", required).ok
    # a table that is there but altered is the changed-table finding, not also a missing one
    changed = TABLE.replace("120,0", "121,0")
    assert [f.code for f in check_note(changed, required).findings] == ["table_changed"]


def test_dates_pages_years_and_the_template_need_no_source():
    text = ("## 2. Foso\n\nEn 2023, el 22 de octubre de 2026 (2026-10-22), según el 10-K, p. 45.\n"
            "Cumple los 7 criterios del Graham y las 5 fuentes del foso.\n")
    result = check_note(text, run())
    assert result.ok and result.counts["years"] == 2


@pytest.mark.parametrize("text, token", [
    ("Una deuda de 12B USD.", "12"), ("Subió 30bps.", "30"), ("Subió 15pp.", "15"),
    ("Vendió por 250MM.", "250"), ("Pagó $12K.", "12"),
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", "394.328"),
    ("El ROCE medio es de 7 %.", "7"), ("El margen subió 15 puntos.", "15"),
    ("Ingresos [4500] M€.", "4500"), ("El ROCE fue [42].", "42"),
])
def test_a_figure_cannot_get_past_the_check_by_touching_a_letter_or_borrowing_a_pattern(text, token):
    assert token in [t for _, _, t in codes(text)]


def test_a_picture_and_a_numeric_entity_are_findings_but_not_inside_a_comment():
    assert [c for c, _, _ in codes("![gráfico](http://127.0.0.1:8765/chart.png)\n")] == ["image_not_allowed"]
    assert [c for c, _, _ in codes("![gráfico][ref]\n\n[ref]: http://x.org/c.png\n")] == ["image_not_allowed"]
    found = codes("El ROCE medio fue &#x34;&#x32;,7 % y &#52;&#50;.\n")
    assert [c for c, _, _ in found] == ["entity_not_allowed"] * 4
    assert codes("<!-- ![x](y) &#52; -->\nUn [enlace](http://x.org) y AT&T.\n") == []


def test_2050_is_a_year_but_2_050_m_euros_is_an_amount():
    assert check_note("En 2050 veremos.", run()).ok
    assert codes("Deuda de 2.050 M€.") == [("uncited_number", 1, "2.050")]
    assert codes("Compró 1.998 acciones.") == [("uncited_number", 1, "1.998")]


def test_numbers_hidden_in_comments_and_urls_do_not_count_but_do_not_hide_others():
    text = "<!-- borrador 4,2 -->\nVer https://example.com/a/12345 y 7,7 M USD.\n"
    assert codes(text) == [("uncited_number", 2, "7,7")]


def test_a_comment_that_swallows_a_reference_is_a_finding():
    text = render_note("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", run()).text
    assert [c for c, _, _ in codes(text)] == ["comment_nested"]
    # the PDF ends that comment at the anchor's first --> and prints the figures that follow it:
    # none of them is among the numbers the result says the PDF will print
    assert check_note(text, run()).printed == {}


def test_a_comment_that_swallows_a_table_is_a_finding():
    text = f"<!-- borrador\n\n{TABLE}\n\ncon un ROCE del 87,3 % -->\n"
    assert [c for c, _, _ in codes(text)] == ["comment_nested"]
    assert [c for c, _, _ in codes("<!-- a <!-- b -->\n")] == ["comment_nested"]
    assert codes("<!-- a -->\nTexto <!-- b -->\n") == []


def test_a_marker_inside_a_comment_covers_nothing():
    text = "Margen operativo 45 % <!-- [externa, no verificada: https://example.com/x] -->\n"
    assert codes(text) == [("uncited_number", 1, "45")]
    assert check_note(text, run()).counts["external_markers"] == 0


def test_the_result_counts_the_numbers_the_pdf_prints_and_not_those_of_tags_and_comments():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} (p. 7).\n\n"
              "<!-- nota 99 -->\n\n{{valor-table:summary_figures}}\n")
    result = check_note(render_note(source, run()).text, run())
    assert result.ok
    # 2023 once: the anchor's @2023 is a tag; 120,0 twice (the anchor and the table), 99 not at all
    assert result.printed == {"120,0": 2, "2023": 1, "30,0": 1, "7": 1}
    assert result.as_dict()["printed_numbers"] == result.printed


def test_the_tags_of_a_table_are_not_printed_but_its_rows_are():
    block = "<!-- valor-table:fy_2023 -->\n**Cifras**\n\n| Ventas | 120,0 |\n<!-- /valor-table:fy_2023 -->"
    held = {**run(), "tables": {"fy_2023": block}, "order": ["fy_2023"]}
    assert check_note(block + "\n", held).printed == {"120,0": 1}


def test_printed_numbers_pairs_comments_as_the_printer_does_and_undoes_the_escapes():
    assert printed_numbers("a 1,5 <!-- 2,5 --> b 3\\.5\n") == {"1,5": 1, "3.5": 1}
    # from each <!-- to the first -->: what is left of this one is " 5 -->", and the 5 is printed
    assert printed_numbers("<!-- a <!-- 4 --> 5 -->") == {"5": 1}
    assert printed_numbers("margen -45 % y 45 y +7") == {"45": 2, "7": 1}  # by the digits alone


def test_an_external_figure_with_its_url_covers_its_own_sentence_only():
    text = ("La cuota es del 31 % según el mercado [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas más.\n")
    result = check_note(text, run())
    assert [(f.code, f.token) for f in result.findings] == [("uncited_number", "12")]
    assert result.counts["external_markers"] == 1 and result.counts["numbers_in_external"] == 1


def test_an_external_url_that_no_snapshot_holds_is_listed_for_the_skill_not_failed():
    text = ("La cuota es del 31 % [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas [externa, no verificada: https://stored.example/y]. "
            "Y 9 más [externa, no verificada: https://example.com/x].\n")
    held = {**run(), "snapshots": [{"id": "web-000000000001", "url": "https://stored.example/y"}]}
    result = check_note(text, held)
    assert result.ok and result.unregistered_urls == ["https://example.com/x"]  # once, in order
    assert result.as_dict()["external_unregistered"] == ["https://example.com/x"]
    assert check_note(text, run()).unregistered_urls == ["https://example.com/x", "https://stored.example/y"]


def test_an_external_marker_covers_the_sentence_it_ends_not_the_one_before_it():
    text = "Tenía 12 tiendas. La cuota es del 31 % [externa, no verificada: https://example.com/x].\n"
    assert [(f.code, f.token) for f in check_note(text, run()).findings] == [("uncited_number", "12")]


def test_an_external_marker_that_is_never_closed_covers_nothing_and_is_a_finding():
    text = ("Ver [externa, no verificada: https://example.com/a\n\nEl ROCE fue 42,7 % y el margen "
            "99,9 %.\n\nfin] ok.\n")
    assert codes(text) == [("external_malformed", 1, "[externa, no verificada: https://example.com/a"),
                           ("uncited_number", 3, "42,7"), ("uncited_number", 3, "99,9")]
    assert codes("Cuota 31 % [externa: https://example.com/a].") == [
        ("external_malformed", 1, "[externa: https://example.com/a]"), ("uncited_number", 1, "31")]


def test_an_external_marker_without_a_url_fails_and_covers_nothing_extra():
    (found,) = [f for f in check_note("Cuota 31 % [externa, no verificada: web].", run()).findings
                if f.rule == 4]
    assert found.code == "external_without_url"


def test_findings_come_in_the_order_of_the_note():
    text = "a 1,5 b\n" + anchored("line.revenue", "2023", "210,0 M USD ✓") + "\nc 2,5\n"
    assert [(f.line, f.code) for f in check_note(text, run()).findings] == [
        (1, "uncited_number"), (2, "anchor_value"), (3, "uncited_number")]


def test_the_hash_is_of_the_text_and_changes_with_a_character():
    assert note_hash("a\n") == note_hash("a\n") != note_hash("b\n")
    assert len(note_hash("a")) == 64
    assert check_note("a", run()).note_sha256 == note_hash("a")


def test_a_figure_inside_an_anchor_is_not_counted_again_as_uncited():
    text = "V " + anchored("line.revenue", "2023", "120,0 M USD ✓")
    result = check_note(text, run())
    assert result.ok and result.counts["uncited"] == 0 and result.counts["anchors"] == 1


def test_a_run_with_a_gap_year_cannot_be_anchored():
    # eps_diluted has no value in 2023 in this run: an anchor to it is unknown, not a crash
    refs = run()
    refs["references"]["line.eps_diluted"]["values"]["2023"] = {
        "value": None, "mark": "—", "text": None, "caveats": [], "reason": "not_tagged"}
    (found,) = check_note("x " + anchored("line.eps_diluted", "2023", "1,6 USD"), refs).findings
    assert found.code == "anchor_unknown" and "not_tagged" in found.message
```

Fichero `tests/test_check_cli.py`:

```python
"""``valor check-note`` on Apple: render, check, and the failures a careless edit makes."""

import json

from run_support import World

from valor.cli import main
from valor.runfile import sha256_file

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}; el PER es "
        "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
NO_STORE = "no-store"


def prepare(world: World, tmp_path, text=NOTE):
    """The note rendered beside a copy of the run file; returns (note path, run path)."""
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}) == 0
    return note, run


def check(note, run, tmp_path):
    return main(["check-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)})


def test_a_rendered_note_passes_and_the_result_is_saved_beside_the_run(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert code == 0 and out["ok"] is True and out["check"] == str(tmp_path / f"{run.stem}.check.json")
    assert saved["ok"] is True and saved["findings"] == []
    assert saved["printed_numbers"] and out["printed_numbers"] == saved["printed_numbers"]
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert saved["tables"] == {"matched": ["summary_figures"], "missing": others} and others
    assert saved["note_sha256"] == out["note_sha256"] and saved["format"] == "valor-check/1"
    assert saved["run_sha256"] == sha256_file(run) == out["run_sha256"]  # the run it was checked against
    assert not (tmp_path / NO_STORE).exists()  # no store, no user agent: the note and the run are enough


def test_a_figure_typed_in_after_rendering_fails_and_is_saved_as_failed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "note_check_failed"
    (found,) = out["findings"]
    assert (found["rule"], found["code"], found["token"]) == (6, "uncited_number", "99,9")
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_figure_changed_inside_its_anchor_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    text = note.read_text(encoding="utf-8")
    note.write_text(text.replace("383.285,0 M USD", "383.825,0 M USD"), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert found["code"] == "anchor_value" and found["line"] == 3


def test_a_table_of_the_engine_with_one_digit_changed_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    table = aapl_world.run["tables"]["summary_figures"]
    row = next(line for line in table.split("\n") if "Ventas" in line and any(c.isdigit() for c in line))
    digit = next(c for c in row if c.isdigit() and c != "9")
    changed = row.replace(digit, "9", 1)
    note.write_text(note.read_text(encoding="utf-8").replace(row, changed, 1), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed") and found["token"] == changed[:120]


def test_a_note_with_windows_line_ends_is_the_same_note(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_bytes(note.read_bytes().replace(b"\n", b"\r\n"))
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0


def test_a_run_file_that_is_not_one_and_a_missing_note_are_errors_not_crashes(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    bad = tmp_path / "other.json"
    bad.write_text("[]", encoding="utf-8")
    capsys.readouterr()
    assert check(note, bad, tmp_path) == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert check(tmp_path / "none.md", run, tmp_path) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "io"
    assert not (tmp_path / "other.check.json").exists()


def test_an_empty_note_fails_for_lack_of_the_required_tables_but_a_short_one_may_omit_the_rest(
        aapl_world, tmp_path, capsys):
    assert aapl_world.run["required"] == ["summary_figures"]
    note, run = prepare(aapl_world, tmp_path, text="")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    saved = json.loads(run.with_name(run.stem + ".check.json").read_text(encoding="utf-8"))
    assert [(f["code"], f["token"]) for f in saved["findings"]] == [("table_required", "summary_figures")]
    note, run = prepare(aapl_world, tmp_path, text="{{valor-table:summary_figures}}\n")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0
    out = json.loads(capsys.readouterr().out)
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert out["tables"]["matched"] == ["summary_figures"] and out["tables"]["missing"] == others
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tokens.py tests/test_notecheck.py tests/test_check_cli.py
```

Esperado: `2 errors` de recogida: `ModuleNotFoundError: No module named 'valor.tokens'` y `'valor.notecheck'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/tokens.py`:

```python
"""The numbers in a text, read the way a Spanish note writes them, and the few that need no source.

``check-note`` classifies every numeric token of a note; this module finds them and says which ones
are allowed by pattern (spec, rule 5): dates, page numbers, the numbers of the template, and a
year, which is only a bare four-digit integer between 1990 and 2100 with no separator and no unit
(``2.050 M€`` and ``1.998`` are amounts, not years).

A run of digits is a number whatever letters touch it, before or after (``12B``, ``30bps``, ``250MM``,
``$12K``, ``USD394``, ``_394.328 M€_``): the names that hold digits are told apart by a short bare
number that closes a name (``Q3``, ``H2O``, ``COVID-19``, ``overrides_1``), by the form they close
(``10-K``) or by a pattern that names them (``Item 1A``, ``1.º``). Every allowed pattern frees the
number it names and nothing else of its phrase or of its line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

YEAR_MIN, YEAR_MAX = 1990, 2100
MONTHS = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|"
          "diciembre")
# What may follow a number to make it an amount (a unit) rather than a bare count or year.
UNIT = (r"(?:%|x(?![A-Za-z])|[Mm]€|M(?![A-Za-z])|MM(?![A-Za-z])|[Mm]n(?![A-Za-z])|mm(?![A-Za-z])|"
        r"bn(?![A-Za-z])|k(?![A-Za-z])|€|\$|£|USD|EUR|GBP|CHF|GBX|JPY|millones|miles|mil(?![A-Za-z])|"
        r"veces)")
NUMBER = re.compile(
    r"""
    (?<![.,\d])                         # not the tail of another number (a letter before is judged below)
    (?P<sign>[-−+]?)
    (?P<body>\d{1,3}(?:\.\d{3})+(?:,\d+)?   # 1.234.567,8 and 1.998
            |\d+,\d+                            # 12,5
            |\d+\.\d+                           # 12.5
            |\d+)
    (?!-(?:K|Q|F|KT)\b)                  # 10-K, 10-Q, 20-F: a form, not an amount
    (?!\d)                              # the whole run of digits, whatever letters follow it
    """, re.X)
THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
# A name that ends in digits (Q3, H2O, COVID-19, overrides_1): one letter, or a letter and a dash or an
# underscore, right before the number. The underscore alone is the italic of Markdown (``_394 M€_``).
NAMED = re.compile(r"(?:[^\W\d_]|[^\W\d_][-_])\Z")
# A unit follows its figure after a space, a tab or a no-break space (the thin one included).
UNIT_AFTER = re.compile(rf"[ \t\u00a0\u202f]?({UNIT})")


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    text: str
    value: Decimal
    places: int  # digits after the decimal comma, as written
    grouped: bool  # written with thousands separators
    unit: str  # the unit that follows it, "" if none

    @property
    def is_year(self) -> bool:
        """A bare four-digit integer between 1990 and 2100: no sign, separator, decimals or unit."""
        body = self.text.lstrip("-−+")
        return (body == self.text and re.fullmatch(r"\d{4}", body) is not None
                and YEAR_MIN <= int(body) <= YEAR_MAX and not self.unit)


def parse_number(body: str) -> tuple[Decimal, int, bool]:
    """``(value, places, grouped)`` of a number written Spanish style: a dot before exactly three
    digits is a thousands separator (``1.998`` is 1998), the comma is the decimal mark, and a dot
    after other digits (``12.5``) is an English decimal."""
    if THOUSANDS.fullmatch(body):
        whole, _, fraction = body.partition(",")
        return Decimal(whole.replace(".", "") + ("." + fraction if fraction else "")), len(fraction), True
    if "," in body:
        fraction = body.partition(",")[2]
        return Decimal(body.replace(",", ".")), len(fraction), False
    if "." in body:
        return Decimal(body), len(body.partition(".")[2]), False
    return Decimal(body), 0, False


def numeric_tokens(text: str) -> list[Token]:
    found = []
    for m in NUMBER.finditer(text):
        value, places, grouped = parse_number(m["body"])
        unit = UNIT_AFTER.match(text, m.end())
        if NAMED.search(text, max(0, m.start() - 2), m.start()) and not (
                unit or places or grouped or len(m["body"]) > 2):
            continue  # a short bare number that closes a name: Q3, H2O, COVID-19 (USD394 is an amount)
        negative = m["sign"] in ("-", "−")
        found.append(Token(m.start(), m.end(), m[0], -value if negative else value, places, grouped,
                           unit[1] if unit else ""))
    return found


# ---- what needs no source -----------------------------------------------------------------------

# The numbers of the template: the Graham criteria, the five sources of a moat, Fisher's points and
# the ten years of the two headings. Each pattern is the exact phrase of the template and its group
# marks the number alone: «subió 15 puntos» or «un 7 %» are not the template, and a heading that ends
# in «10 años» frees that 10 and not the other figures of its line. Anything else the template says is
# a word.
TEMPLATE_NUMBERS = (r"\bde (7) (?:criterios|pruebas)\b", r"\b(7) (?:criterios|pruebas)\b",
                    r"\b(5) fuentes\b", r"\b(15) puntos de Fisher\b",
                    r"(?m)^#{1,6} [^\n]*?\b(10) años\b")
# The numbers that name a place or an order, not an amount: «Item 1A», «clase 1A», «1.º», «3.er».
LABELS = (r"(?i)\b(?:clase|class|[ií]tem|item|parte|part|nota|note|apartado|secci[oó]n|section|"
          r"art[ií]culo|article|cap[ií]tulo|chapter|anexo|exhibit)[ \t]+(\d{1,2}[A-Za-z]?)\b",
          r"\b(\d{1,2})(?:\.?[ºª]|\.?er\b)")
ALLOWED = {
    "date": [r"\b\d{4}-\d{2}-\d{2}\b", r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
             rf"\b\d{{1,2}} de (?:{MONTHS})\b"],
    "page": [r"\bpp?\. ?(\d{1,4}(?:[-–]\d{1,4})?)", r"\bpágs?\. ?(\d{1,4}(?:[-–]\d{1,4})?)",
             r"\bpágina (\d{1,4})"],
    "template": [*TEMPLATE_NUMBERS, r"(?m)^#{1,6} +(\d{1,2})\.", r"(?m)^[ \t]*(\d{1,2})[.)] "],
    "label": [*LABELS],
}
ALLOWED_RE = {kind: [re.compile(p) for p in patterns] for kind, patterns in ALLOWED.items()}
# A footnote mark ``[3]`` is a number only if the note has the line of that footnote (``[3] ...``).
FOOTNOTE = re.compile(r"\[(\d{1,2})\]")
FOOTNOTE_LINE = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?\[(\d{1,2})\]")


# A place or a page is not an amount: «la nota 12 M€ de deuda» and «sección 87 %» borrow the words of a label.
NO_UNIT_AFTER = ("page", "label")


def allowed_spans(text: str) -> list[tuple[int, int, str]]:
    """``(start, end, kind)`` of what needs no source. A pattern with a group frees that group only, and
    a page or a label frees nothing that a unit follows."""
    found = [(*m.span(1 if p.groups else 0), kind)
             for kind, patterns in ALLOWED_RE.items() for p in patterns for m in p.finditer(text)
             if not (kind in NO_UNIT_AFTER and UNIT_AFTER.match(text, m.end(1 if p.groups else 0)))]
    defined = {m[1] for m in FOOTNOTE_LINE.finditer(text)}
    found += [(*m.span(1), "template") for m in FOOTNOTE.finditer(text) if m[1] in defined]
    return sorted(found)
```

Fichero `src/valor/notecheck.py`:

```python
"""``valor check-note``: every number of a note is one the engine gave, one that is sourced, or one that
needs no source (spec, "Note check").

The note is read once. What the engine rendered is claimed first and blanked out of the text (the
tables, the anchored figures), then what is sourced (a quotation with its citation, a figure marked as
external), and every numeric token still left is classified: allowed by pattern, a bare year, or a
failure with the token and its line. Nothing here reaches the store or the network: the note and the
run file are all it reads.

The result also says which numbers the PDF will print of the note (``printed_numbers``, counted): the
note without the comments and the anchor tags that the PDF drops, and nothing else. ``check-pdf``
reads the printed page back and fails on any number that is not in that count, so a way of writing a
note that ``check-note`` and the printer read differently cannot put a figure in the report.

The rules, numbered as the spec numbers them:

1. a table between its anchors equals the table of the run, byte for byte;
2. an anchored figure (``render-note``) carries the value the engine gave for that line and year,
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited text (``citations``, when the run has any);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from valor.notes import ANCHOR, line_of
from valor.references import CURRENT
from valor.tokens import Token, allowed_spans, numeric_tokens

CHECK_FORMAT = "valor-check/1"
TABLE_OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->")
TABLE_CLOSE = re.compile(r"<!-- /valor-table:([a-z0-9_]+) -->")
STRAY_ANCHOR = re.compile(r"<!--/?valor:?[^>]*-->")
PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}?\}?")
EXTERNAL = re.compile(r"\[externa, no verificada:([^\]\n]*)\]")
STRAY_EXTERNAL = re.compile(r"\[externa\b[^\]\n]*(?:\]|$)", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
URL = re.compile(r"https?://[^\s)\]>]+")
SENTENCE_END = re.compile(r"[.!?](?=\s)")
NET_PREFIX = "Caja neta"
IMAGE = re.compile(r"!\[[^\]\n]*\](?:\(|\[)")  # ![alt](url) and ![alt][ref]
ENTITY = re.compile(r"&#(?:[0-9]+|[xX][0-9a-fA-F]+);")  # a numeric character reference
ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")  # a Markdown backslash escape: the PDF prints the character alone


def note_hash(text: str) -> str:
    """The hash the check and the PDF agree on: of the note as text with LF line ends."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def printed_numbers(text: str, unprinted: list[tuple[int, int]] | None = None) -> dict[str, int]:
    """The numbers the PDF prints of ``text``, each counted: the numeric tokens of the note without the
    spans the printer drops (``unprinted``; by default every comment, paired the way the printer pairs
    them, from each ``<!--`` to the first ``-->``) and with the Markdown escapes undone. Counted by the
    digits alone, because a sign can come out of the page glued to a word or apart from it."""
    chars = list(text)
    for start, end in unprinted if unprinted is not None else [m.span() for m in COMMENT.finditer(text)]:
        for i in range(start, end):
            if chars[i] != "\n":
                chars[i] = " "
    counts = Counter(t.text.lstrip("-−+") for t in numeric_tokens(ESCAPE.sub(r"\1", "".join(chars))))
    return dict(sorted(counts.items()))


@dataclass(frozen=True)
class Finding:
    rule: int
    code: str
    line: int
    token: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"rule": self.rule, "code": self.code, "line": self.line, "token": self.token,
                "message": self.message}


@dataclass
class CheckResult:
    note_sha256: str
    findings: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    tables_matched: list[str] = field(default_factory=list)
    tables_missing: list[str] = field(default_factory=list)
    engine: str = ""
    as_of: str = ""
    run_sha256: str = ""  # of the run file the check was made against (the command fills it)
    unregistered_urls: list[str] = field(default_factory=list)  # external URLs no snapshot holds
    printed: dict[str, int] = field(default_factory=dict)  # the numbers the PDF prints of the note

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "note_sha256": self.note_sha256,
                "run_sha256": self.run_sha256, "engine": self.engine, "run_as_of": self.as_of,
                "findings": [f.as_dict() for f in self.findings], "counts": self.counts,
                "external_unregistered": self.unregistered_urls,
                "printed_numbers": self.printed,
                "tables": {"matched": self.tables_matched, "missing": self.tables_missing}}


class _Text:
    """The note as it is blanked: a claimed span becomes spaces, so offsets and lines never move."""

    def __init__(self, text: str):
        self.original, self.chars = text, list(text)
        self.unprinted: list[tuple[int, int]] = []  # what the PDF drops: comments and the engine's tags

    def live(self) -> str:
        return "".join(self.chars)

    def unprint(self, start: int, end: int) -> None:
        self.unprinted.append((start, end))

    def blank(self, start: int, end: int) -> None:
        for i in range(start, end):
            if self.chars[i] != "\n":
                self.chars[i] = " "


def _tolerance(places: int) -> Decimal:
    return Decimal(1).scaleb(-places) / 2


def _expected(entry: dict[str, Any], cell: dict[str, Any]) -> Decimal:
    value = Decimal(cell["value"]) / Decimal(entry["scale"])
    return abs(value) if entry["kind"].startswith("net_") else value


def _shown(entry: dict[str, Any], cell: dict[str, Any], text: str) -> tuple[str | None, Token | None, bool]:
    """``(problem, number, tiny)`` of an anchored text: what is wrong with its shape (``None`` if
    nothing), the number it shows and whether it is the ``<0,1`` of a figure too small for its digits."""
    tokens = numeric_tokens(text)
    if len(tokens) != 1:
        return f"expected one number, found {len(tokens)}", None, False
    token = tokens[0]
    prefix = text[:token.start].strip()
    tiny = prefix.endswith("<")
    if tiny:
        prefix = prefix.removesuffix("<").removesuffix("-").strip()
    net = entry["kind"].startswith("net_") and Decimal(cell["value"]) < 0
    if prefix != (NET_PREFIX if net else ""):
        return f"unexpected text {prefix!r} before the number", token, tiny
    rest = text[token.end:].lstrip()
    unit = entry["unit"]
    if unit and not rest.startswith(unit):
        return f"expected the unit {unit!r} after the number", token, tiny
    after = rest[len(unit):].strip()
    if after != (cell["mark"] or ""):
        return f"expected the mark {cell['mark'] or '(none)'!r}, found {after or '(none)'!r}", token, tiny
    return None, token, tiny


def _matches(entry: dict[str, Any], cell: dict[str, Any], token: Token, tiny: bool) -> bool:
    if cell["value"] is None:
        return False
    expected = _expected(entry, cell)
    if tiny:  # "<0,1": the engine's value is not zero and is below the digit shown
        return expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)
    return abs(token.value - expected) <= _tolerance(token.places)


def _elsewhere(references: dict[str, Any], ref_id: str, year: str | None, token: Token) -> tuple[str, str]:
    """When the figure is wrong, whether it is the right one for another year or another line: the
    two mistakes the spec asks to see rejected. ``(code, how it reads in the message)``."""
    entry = references[ref_id]
    for other, cell in entry["values"].items():
        if other != (year or CURRENT) and _matches(entry, cell, token, False):
            return "anchor_wrong_year", f"; it is the value of {ref_id} in {other}"
    key = year or CURRENT
    same = [i for i, e in references.items() if i != ref_id and e["unit"] == entry["unit"]
            and key in e["values"] and _matches(e, e["values"][key], token, False)]
    if same:
        return "anchor_wrong_line", f"; it is the value of {', '.join(same[:3])}"
    return "anchor_value", ""


def check_anchor(references: dict[str, Any], ref_id: str, year: str | None, shown: str, line: int,
                 token_text: str) -> Finding | None:
    entry = references.get(ref_id)
    if entry is None:
        return Finding(2, "anchor_unknown", line, token_text, f"{ref_id!r} is not a figure of this run")
    key = year if entry["series"] else CURRENT
    if entry["series"] != (year is not None) or key not in entry["values"]:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} in this run")
    cell = entry["values"][key]
    if cell["value"] is None:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} ({cell['reason']})")
    if shown == cell["text"]:
        return None
    problem, token, tiny = _shown(entry, cell, shown)
    if problem is None and token is not None and _matches(entry, cell, token, tiny):
        return None
    where = f"{ref_id}{'@' + year if year else ''}"
    if problem is not None:
        return Finding(2, "anchor_shape", line, token_text,
                       f"{where}: {problem}; the engine's text is {cell['text']!r}")
    assert token is not None
    code, hint = _elsewhere(references, ref_id, year, token)
    return Finding(2, code, line, token_text,
                   f"{where}: the note shows {shown!r}, the engine's value is {cell['text']!r}{hint}")


def check_note(text: str, run: dict[str, Any]) -> CheckResult:
    result = CheckResult(note_hash(text), engine=run["engine"], as_of=run["as_of"])
    live = _Text(text)
    counts = {"anchors": 0, "tables": 0, "external_markers": 0, "numbers_allowed_by_pattern": 0,
              "years": 0, "numbers_in_external": 0, "uncited": 0}
    _placeholders(live, result)
    _nested_comments(text, result)
    _tables(live, run, result, counts)
    _anchors(live, run, result, counts)
    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker
        live.unprint(comment.start(), comment.end())
        live.blank(comment.start(), comment.end())
    clauses = _externals(live, run, result, counts)
    _hidden_markup(live, result)
    for url in URL.finditer(live.live()):
        live.blank(url.start(), url.end())
    body = live.live()
    allowed = allowed_spans(body)
    for token in numeric_tokens(body):
        if any(a <= token.start and token.end <= b for a, b, _ in allowed):
            counts["numbers_allowed_by_pattern"] += 1
        elif token.is_year:
            counts["years"] += 1
        elif any(a <= token.start and token.end <= b for a, b in clauses):
            counts["numbers_in_external"] += 1
        else:
            counts["uncited"] += 1
            line = line_of(text, token.start)
            result.findings.append(Finding(
                6, "uncited_number", line, token.text,
                "a number with no source: write it as {{valor:<id>:<FY>}}, cite it with "
                "[cita: <documento>, <lugar>] after its quotation, or mark it "
                "[externa, no verificada: <URL>]"))
    result.counts = counts
    result.printed = printed_numbers(text, live.unprinted)
    result.findings.sort(key=lambda f: (f.line, f.rule))
    return result


def _nested_comments(text: str, result: CheckResult) -> None:
    """Rule 6: a comment that holds the opening of another one (a reference, a table, an anchor). The
    printer ends a comment at its first ``-->`` and prints what follows; the claiming of the anchors
    would read the whole as one comment, and a figure after the first ``-->`` would be printed unread."""
    for comment in COMMENT.finditer(text):
        if "<!--" in comment[0][4:]:
            result.findings.append(Finding(
                6, "comment_nested", line_of(text, comment.start()), comment[0][:40],
                "a comment holds the opening of another (a reference, a table, an anchor): the PDF "
                "ends it at the first -->, and what follows is printed"))


def _hidden_markup(live: _Text, result: CheckResult) -> None:
    """Rule 6: what the PDF could show without ``check-note`` having read it. A picture may hold a
    number as an image, and a numeric entity writes digits the tokenizer does not see."""
    for pattern, code, message in (
            (IMAGE, "image_not_allowed", "a picture is not part of a report: write the figure as a "
             "reference or a table of the engine"),
            (ENTITY, "entity_not_allowed", "write the character itself, not its numeric code")):
        for m in pattern.finditer(live.live()):
            result.findings.append(Finding(6, code, line_of(live.original, m.start()), m[0][:80], message))
            live.blank(m.start(), m.end())


def _placeholders(live: _Text, result: CheckResult) -> None:
    for m in PLACEHOLDER.finditer(live.live()):
        result.findings.append(Finding(2, "unrendered_reference", line_of(live.original, m.start()),
                                       m[0], "a reference that render-note has not rendered"))
        live.blank(m.start(), m.end())


def _tables(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.original
    opens, closes = list(TABLE_OPEN.finditer(text)), list(TABLE_CLOSE.finditer(text))
    used: set[int] = set()
    for opener in opens:
        name = opener[1]
        line = line_of(text, opener.start())
        closer = next((c for c in closes if c.start() > opener.end() and c[1] == name
                       and c.start() not in used), None)
        nxt = next((o for o in opens if o.start() > opener.start()), None)
        if closer is None or (nxt is not None and nxt.start() < closer.start()):
            result.findings.append(Finding(1, "table_unterminated", line, opener[0],
                                           f"the table {name} is never closed"))
            continue
        used.add(closer.start())
        block = text[opener.start():closer.end()]
        live.blank(opener.start(), closer.end())
        live.unprint(opener.start(), opener.end())  # the two lines of tags are not printed, the table is
        live.unprint(closer.start(), closer.end())
        counts["tables"] += 1
        expected = run["tables"].get(name)
        if expected is None:
            result.findings.append(Finding(1, "table_unknown", line, name,
                                           f"{name!r} is not a table of this run"))
        elif block != expected:
            result.findings.append(_table_difference(name, block, expected, line))
        else:
            result.tables_matched.append(name)
    for closer in closes:
        if closer.start() not in used:
            result.findings.append(Finding(1, "table_unterminated", line_of(text, closer.start()),
                                           closer[0], f"the table {closer[1]} is closed, never opened"))
    result.tables_missing = [n for n in run["order"] if n not in result.tables_matched]
    named = {o[1] for o in opens}
    for name in run.get("required", []):  # the note may be short, but not without these tables
        if name not in named:
            result.findings.append(Finding(1, "table_required", 1, name,
                                           f"the note must carry the table {name} of the run"))


def _table_difference(name: str, block: str, expected: str, line: int) -> Finding:
    """The first line where the pasted table departs from the engine's."""
    mine, theirs = block.split("\n"), expected.split("\n")
    for i, (a, b) in enumerate(zip(mine, theirs, strict=False)):
        if a != b:
            return Finding(1, "table_changed", line + i, a[:120],
                           f"table {name}, line {i + 1} of the table: the engine's is {b[:120]!r}")
    longer = "more" if len(mine) > len(theirs) else "fewer"
    return Finding(1, "table_changed", line, name, f"table {name} has {longer} lines than the engine's")


def _anchors(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.live()
    for m in ANCHOR.finditer(text):
        counts["anchors"] += 1
        found = check_anchor(run["references"], m[1], m[2], m[3], line_of(live.original, m.start()), m[3])
        if found:
            result.findings.append(found)
        live.blank(m.start(), m.end())
        live.unprint(m.start(), m.start(3))  # the two tags are not printed, the text between them is
        live.unprint(m.end(3), m.end())
    for m in STRAY_ANCHOR.finditer(live.live()):
        result.findings.append(Finding(2, "anchor_malformed", line_of(live.original, m.start()), m[0],
                                       "an anchor that is not <!--valor:id@year-->text<!--/valor--> "
                                       "on one line"))
        live.blank(m.start(), m.end())


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
               counts: dict[str, int]) -> list[tuple[int, int]]:
    """The spans of the sentences an external marker covers (rule 4). The URL of a marker that no
    snapshot of the run holds is listed in the result, not failed: the tier and the source are for the
    skill to judge, and this is what it needs to see."""
    text, clauses = live.live(), []
    stored = {s.get("url") for s in run.get("snapshots", [])}
    for m in EXTERNAL.finditer(text):
        counts["external_markers"] += 1
        url = URL.search(m[1])
        if not url:
            result.findings.append(Finding(4, "external_without_url", line_of(text, m.start()),
                                           m[0][:80], "an external figure needs the URL it came from"))
        elif url[0] not in stored and url[0] not in result.unregistered_urls:
            result.unregistered_urls.append(url[0])
        line_start = text.rfind("\n", 0, m.start()) + 1
        ends = [e.end() for e in SENTENCE_END.finditer(text, line_start, m.start())]
        clauses.append(((ends[-1] if ends else line_start), m.start()))
        live.blank(m.start(), m.end())
    for m in STRAY_EXTERNAL.finditer(live.live()):  # opened and never closed on its line, or misspelt
        result.findings.append(Finding(4, "external_malformed", line_of(text, m.start()), m[0][:80],
                                       "an external marker is [externa, no verificada: <URL>] on one line"))
        live.blank(m.start(), m.end())
    return clauses
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.notes import RenderError, render_note
```

por:

```python
from valor.normalise import NormaliseError
from valor.notecheck import check_note
from valor.notes import RenderError, render_note
```

En `src/valor/cli.py`, sustituye:

```python
    build_run,
    document_entries,
```

por:

```python
    build_run,
    check_path,
    document_entries,
```

En `src/valor/cli.py`, sustituye:

```python
    load_run,
    snapshots_of,
```

por:

```python
    load_run,
    sha256_file,
    snapshots_of,
```

En `src/valor/cli.py`, sustituye:

```python

# ---- entry point -----------------------------------------------------------------------------
```

por:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
    """Check every number of a rendered note against the run (spec, "Note check"). The result is
    saved beside the run file (``<stem>.check.json``) whether it passes or not; the exit code is 1
    when it does not, with the findings in the JSON line."""
    run_path = Path(args.run)
    run = load_run(run_path)
    result = check_note(_read_text(Path(args.note), "the note"), run)
    result.run_sha256 = sha256_file(run_path)
    saved = check_path(run_path)
    write_json(saved, result.as_dict())
    if not result.ok:
        raise CliError("note_check_failed", f"{len(result.findings)} problem(s) in the note; "
                       f"the first, on line {result.findings[0].line}: {result.findings[0].message}",
                       check=str(saved), findings=[f.as_dict() for f in result.findings])
    _emit({**result.as_dict(), "check": str(saved)})


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    return p
```

por:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
    s.add_argument("note", help="the rendered Markdown note")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_note, on_files=True)
    return p
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tokens.py tests/test_notecheck.py tests/test_check_cli.py tests/test_notes.py tests/test_note_cli.py
.venv/bin/ruff check -q .
```

Esperado: 130 pruebas nuevas pasan, las anteriores siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "elif token.is_year:"
new = "elif token.is_year or True:"
tests = ["tests/test_notecheck.py"]
note = "every number is taken for a year"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return Decimal(1).scaleb(-places) / 2"
new = "return Decimal(1).scaleb(-places)"
tests = ["tests/test_notecheck.py"]
note = "a figure off by a whole unit of its last digit passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return \"anchor_wrong_year\", f\"; it is the value of {ref_id} in {other}\""
new = "return \"anchor_value\", \"\""
tests = ["tests/test_notecheck.py"]
note = "the right number of another year is not told from a wrong one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    if same:\n"
new = "    if False:\n"
tests = ["tests/test_notecheck.py"]
note = "the right number of another line is not told from a wrong one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)"
new = "return expected != 0"
tests = ["tests/test_notecheck.py"]
note = "a \"<0,1\" is accepted for any value"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if prefix != (NET_PREFIX if net else \"\"):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "net cash may lose its prefix"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if unit and not rest.startswith(unit):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "the unit of an anchored figure is not checked"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if after != (cell[\"mark\"] or \"\"):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "the mark of an anchored figure is not checked"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    if shown == cell[\"text\"]:\n        return None"
new = "    if True:\n        return None"
tests = ["tests/test_notecheck.py"]
note = "every anchored text passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "elif block != expected:"
new = "elif False:"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "a changed table passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return Finding(1, \"table_changed\", line + i, a[:120],"
new = "return Finding(1, \"table_changed\", line, a[:120],"
tests = ["tests/test_notecheck.py"]
note = "a changed table is reported on its first line, not on the line that changed"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if closer is None or (nxt is not None and nxt.start() < closer.start()):"
new = "if closer is None:"
tests = ["tests/test_notecheck.py"]
note = "a table opened twice is taken for one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "result.tables_missing = [n for n in run[\"order\"] if n not in result.tables_matched]"
new = "result.tables_missing = []"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "the tables that the note lacks are not listed"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "clauses.append(((ends[-1] if ends else line_start), m.start()))"
new = "clauses.append((line_start, m.start()))"
tests = ["tests/test_notecheck.py"]
note = "an external marker covers the whole line, not its sentence"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "            result.findings.append(Finding(4, \"external_without_url\", line_of(text, m.start()),\n                                           m[0][:80], \"an external figure needs the URL it came from\"))\n"
new = "            pass\n"
tests = ["tests/test_notecheck.py"]
note = "an external marker without a URL passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for comment in COMMENT.finditer(live.live()):"
new = "for comment in []:"
tests = ["tests/test_notecheck.py"]
note = "the numbers of a comment count"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for url in URL.finditer(live.live()):"
new = "for url in []:"
tests = ["tests/test_notecheck.py"]
note = "the digits of a URL count"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "result.findings.sort(key=lambda f: (f.line, f.rule))"
new = "result.findings.sort(key=lambda f: 0)"
tests = ["tests/test_notecheck.py"]
note = "the findings are not in the order of the note"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = ".hexdigest()"
new = ".hexdigest()[:63]"
tests = ["tests/test_notecheck.py"]
note = "the hash of the note is cut"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "YEAR_MIN, YEAR_MAX = 1990, 2100"
new = "YEAR_MIN, YEAR_MAX = 1991, 2099"
tests = ["tests/test_tokens.py"]
note = "the range of years shrinks"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "if THOUSANDS.fullmatch(body):"
new = "if False:"
tests = ["tests/test_tokens.py"]
note = "1.998 is read as a decimal"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "and not self.unit)"
new = ")"
tests = ["tests/test_tokens.py"]
note = "2050 M€ is taken for a year"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    write_json(saved, result.as_dict())\n    if not result.ok:"
new = "    if result.ok:\n        write_json(saved, result.as_dict())\n    if not result.ok:"
tests = ["tests/test_check_cli.py"]
note = "a failed check leaves no result file"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    if not result.ok:\n        raise CliError(\"note_check_failed\""
new = "    if False:\n        raise CliError(\"note_check_failed\""
tests = ["tests/test_check_cli.py"]
note = "a note that fails the check exits 0"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "    (?!\\d)                              # the whole run of digits, whatever letters follow it\n"
new = "    (?![\\w])\n"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a number touching letters (12B, 30bps) is not a number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "(?!-(?:K|Q|F|KT)\\b)"
new = "(?!-[A-Za-z])"
tests = ["tests/test_tokens.py"]
note = "30-day is taken for the name of a form"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "m.span(1 if p.groups else 0)"
new = "m.span()"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a pattern of the template frees the whole phrase around its number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "if m[1] in defined]"
new = "if True]"
tests = ["tests/test_tokens.py"]
note = "a footnote mark with no footnote is free"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\bde (7) (?:criterios|pruebas)\\b\""
new = "r\"\\bde (7)\\b\""
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "every \"de 7\" is the template"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\b(15) puntos de Fisher\\b\""
new = "r\"\\b(15) puntos\\b\""
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "15 percentage points are Fisher's points"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"(?m)^#{1,6} [^\\n]*?\\b(10) años\\b\")"
new = "r\"(?m)^#{1,6} [^\\n]*?\\b10 años\\b\")"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a heading that ends in \"10 años\" frees its other figures"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "(\\d{1,2}[A-Za-z]?)\\b\","
new = "(\\d+[A-Za-z]?)\\b\","
tests = ["tests/test_tokens.py"]
note = "\"sección 450\" is a label, not an amount"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\b(\\d{1,2})(?:\\.?[ºª]|\\.?er\\b)\")"
new = "r\"(?!x)x(\\d)\")"
tests = ["tests/test_tokens.py"]
note = "an ordinal (1.º) is an amount"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "no verificada:([^\\]\\n]*)\\]\")"
new = "no verificada:([^\\]]*)\\]\")"
tests = ["tests/test_notecheck.py"]
note = "an external marker reaches over lines and covers the figures in between"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for m in STRAY_EXTERNAL.finditer(live.live()):"
new = "for m in []:"
tests = ["tests/test_notecheck.py"]
note = "an external marker that is never closed is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "\"run_sha256\": self.run_sha256, "
new = ""
tests = ["tests/test_check_cli.py"]
note = "the check result does not say which run file it saw"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    result.run_sha256 = sha256_file(run_path)\n"
new = ""
tests = ["tests/test_check_cli.py"]
note = "check-note does not record the run file it checked against"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    _hidden_markup(live, result)\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "a picture or an entity in a note is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "ENTITY = re.compile(r\"&#(?:[0-9]+|[xX][0-9a-fA-F]+);\")"
new = "ENTITY = re.compile(r\"&#(?:[0-9]+);\")"
tests = ["tests/test_notecheck.py"]
note = "a hexadecimal entity writes digits unseen"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for name in run.get(\"required\", []):"
new = "for name in []:"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "a note without a required table passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        if name not in named:\n            result.findings.append(Finding(1, \"table_required\""
new = "        if name not in result.tables_matched:\n            result.findings.append(Finding(1, \"table_required\""
tests = ["tests/test_notecheck.py"]
note = "an altered required table is reported twice: as changed and as missing"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        elif url[0] not in stored and url[0] not in result.unregistered_urls:"
new = "        elif url[0] not in result.unregistered_urls:"
tests = ["tests/test_notecheck.py"]
note = "a URL a snapshot holds is listed as unregistered"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    stored = {s.get(\"url\") for s in run.get(\"snapshots\", [])}\n"
new = "    stored = set()\n"
tests = ["tests/test_notecheck.py"]
note = "the snapshots of the run are not looked at"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "                \"external_unregistered\": self.unregistered_urls,\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the check result does not say which external URLs no snapshot holds"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        if \"<!--\" in comment[0][4:]:\n"
new = "        if False:\n"
tests = ["tests/test_notecheck.py"]
note = "a comment that holds the opening of another is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker\n        live.unprint(comment.start(), comment.end())\n        live.blank(comment.start(), comment.end())\n    clauses = _externals(live, run, result, counts)\n"
new = "    clauses = _externals(live, run, result, counts)\n    for comment in COMMENT.finditer(live.live()):\n        live.unprint(comment.start(), comment.end())\n        live.blank(comment.start(), comment.end())\n"
tests = ["tests/test_notecheck.py"]
note = "an external marker inside a comment still covers the figure of its sentence"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(m.start(), m.start(3))  # the two tags are not printed, the text between them is\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the tag of an anchor counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(opener.start(), opener.end())  # the two lines of tags are not printed, the table is\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the opening tag of a table counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(closer.start(), closer.end())\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the closing tag of a table counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(comment.start(), comment.end())\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "a figure in a comment counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "ESCAPE.sub(r\"\\1\", \"\".join(chars))"
new = "\"\".join(chars)"
tests = ["tests/test_notecheck.py"]
note = "an escaped dot (1\\.5) is not the number the page prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "t.text.lstrip(\"-−+\")"
new = "t.text"
tests = ["tests/test_notecheck.py"]
note = "the sign of a printed number tells it from the same number unsigned"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "[m.span() for m in COMMENT.finditer(text)]"
new = "[]"
tests = ["tests/test_notecheck.py"]
note = "the comments of a bare note are printed"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "    (?<![.,\\d])                         # not the tail of another number (a letter before is judged below)\n"
new = "    (?<![\\w.,])(?<![A-Za-z]-)\n"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a figure right after a letter, an underscore or a dash (USD394, _394 M€_, margen-45 %) is not a number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "        if NAMED.search(text, max(0, m.start() - 2), m.start()) and not (\n                unit or places or grouped or len(m[\"body\"]) > 2):\n"
new = "        if False and not (\n                unit or places or grouped or len(m[\"body\"]) > 2):\n"
tests = ["tests/test_tokens.py"]
note = "Q3, H2O and COVID-19 are numbers"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "unit or places or grouped or len(m[\"body\"]) > 2):"
new = "unit or places or grouped):"
tests = ["tests/test_tokens.py"]
note = "SP500 closes a name like Q3"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "UNIT_AFTER = re.compile(rf\"[ \\t\\u00a0\\u202f]?({UNIT})\")"
new = "UNIT_AFTER = re.compile(rf\"[ \\t]?({UNIT})\")"
tests = ["tests/test_tokens.py"]
note = "a no-break space between a figure and its unit hides the unit"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "|[Mm]€|M(?![A-Za-z])|MM(?![A-Za-z])|[Mm]n(?![A-Za-z])|"
new = "|M€|M(?![A-Za-z])|"
tests = ["tests/test_tokens.py"]
note = "2000 m€, 2000 MM and 2000 mn are taken for the year 2000"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "\n             if not (kind in NO_UNIT_AFTER and UNIT_AFTER.match(text, m.end(1 if p.groups else 0)))]"
new = "]"
tests = ["tests/test_tokens.py"]
note = "a label or a page frees an amount that a unit follows"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\bpp?\\. ?(\\d{1,4}(?:[-–]\\d{1,4})?)\""
new = "r\"\\bpp?\\. ?(\\d+(?:[-–]\\d+)?)\""
tests = ["tests/test_tokens.py"]
note = "a page number has any number of digits"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-11
```

Esperado: sesenta líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 54, by error 6, unknown 0`. Seis salen `KILLED (error: …)`: el mutante rompe un camino y la prueba que lo vigila lo ve como excepción. `ValueError` (tres: la unidad y la marca de una cifra anclada y el marcador externo sin URL) al desempaquetar el hallazgo que ya no sale; `FileNotFoundError` al no escribirse el `check.json` de una nota que falla; `KeyError` (dos) al pedir al `check.json` las claves `run_sha256` y `external_unregistered` que el mutante no escribe.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/tokens.py src/valor/notecheck.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): check-note finds every number of a note that has no owner"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 12: `valor snapshot`: las fuentes web que una nota puede citar

La spec (investigación cualitativa, «Snapshots») dice que toda página web o documento citado se descarga y se guarda en la corrida (texto normalizado, URL, fecha de descarga, fecha de publicación si la declara, tier), para que `check-note` verifique la cita y para que Josemi pueda releerla; y que una fuente no almacenable (muro de pago, página dinámica) «no se puede citar, solo enlazar como contexto». La spec no nombra el comando que lo hace y su lista de interfaces no lo incluye; el Plan 4 lo necesita, así que lo define esta tarea: `valor snapshot <url> --run RUN --tier A|B|C|D [--published AAAA-MM-DD]`.

Decisiones fuera de la spec:

1. **Id `web-<12 hex>` del SHA-256 de los bytes.** La misma página da el mismo id (registrar dos veces no duplica), una página que cambió da otro, y la nota cita `[cita: web-1a2b3c4d5e6f, …]`. El localizador de una fuente web es ese id, como dice la spec.
2. **Se guarda fuera de la base de datos** (`<datos>/snapshots/<id>/raw.html|pdf` y `text.txt`) y se registra en el fichero de corrida, `snapshots[]`, con id, URL, tier, fecha de publicación, fecha de descarga, tipo, páginas, ruta y SHA-256 del texto, y `stale`. Es lo que la spec llama «en la corrida». `report-tables --run` ya conserva `snapshots` (tarea 9).
3. **Texto de un PDF página a página, con un salto de página (`\f`) entre una y otra.** Es lo que permitirá a la tarea 13 comprobar `p. N` contra la página N. El HTML pasa por `documents.html_to_text`, la misma normalización que los documentos de la SEC.
4. **Se rechaza lo que no da texto citable** (menos de 200 caracteres: un muro de pago, una página montada con scripts, un escaneo) con `snapshot_not_storable` y el mensaje «link it as context instead». No se intenta adivinar un muro de pago más listo que eso: la regla es objetiva y el redactor decide qué hace con el aviso.
5. **`stale` es cierto si la fuente tiene más de tres años** al descargarla (la spec: «anything older than 3 years supporting a current claim is flagged») y nulo si no declara fecha; la nota debe decir entonces que la fecha no consta. El tier lo da quien llama; el motor no juzga la fuente, y las fuentes excluidas (resúmenes de IA, granjas de contenido) son decisión de la skill.
6. **El User-Agent para la web no es el de la SEC.** El de la SEC lleva el correo de Josemi y se enviaría a cualquier sitio; la web recibe `Mozilla/5.0 (compatible; valor-snapshot/0.1; personal research)`. Una prueba lo vigila.
7. **Un comando de ficheros más** (`on_files=True`): sin almacén ni User-Agent de la SEC. El fichero de corrida se lee **antes** de descargar nada, y se escribe de forma atómica al final; una descarga que falla no deja ni carpeta ni entrada.
8. **`pymupdf` pasa de `spikes` a dependencias:** ahora lo importa el motor (y, en la tarea 15, `check-pdf`). Tras el cambio hay que reinstalar el paquete.
9. **Descargas con la caché del motor (`max_age_days=0`)**: la misma página en el mismo día sale de la caché; con `VALOR_OFFLINE=1` (como en las pruebas) solo sirve lo que está en ella y una URL no cacheada es el error `fetch`.

**Files:**
- Create: `src/valor/snapshots.py`, `tests/test_snapshots.py`, `tests/test_snapshot_cli.py`
- Modify: `src/valor/cli.py`, `src/valor/config.py`, `pyproject.toml`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `runfile.load_run`, `write_json`; `documents.html_to_text`, `fold_typography`, `DocumentTooLarge`; `http.CachedFetcher`, `SourceRefused`, `seed_cache` (en las pruebas).
- Produces: `Config.snapshots_dir`. `valor.snapshots`: `TIERS`, `MIN_TEXT`, `STALE_YEARS`, `WEB_USER_AGENT`, `ID_PATTERN`, `SnapshotError(code)`, `snapshot_id(raw)`, `check_url(url)`, `parse_published(text)`, `is_stale(published, fetched_on)`, `extract(raw) -> Extracted(kind, text, pages)`, `store(folder, url, raw, found, *, tier, published, fetched_on) -> entry`, `register(run, entry) -> run`. Códigos de error JSON: `snapshot_url`, `snapshot_not_storable`, `snapshot_unreadable`, `snapshot_refused`, `usage`, `fetch`, `run_file`. La entrada de `snapshots[]`: `{id, url, tier, published, fetched_on, kind, pages, text_path, text_sha256, text_chars, stale}`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_snapshots.py`:

```python
"""Web snapshots: what is stored, what is refused, and the ids a note cites."""

from datetime import date

import pymupdf
import pytest

from valor.snapshots import (
    SnapshotError,
    check_url,
    extract,
    is_stale,
    parse_published,
    register,
    snapshot_id,
    store,
)

LONG = ("La compañía publicó resultados récord y anunció un programa de recompra de acciones de "
        "diez mil millones. " * 4)


def page(body: str) -> bytes:
    return f"<html><head><title>x</title></head><body><h1>Resultados</h1><p>{body}</p></body></html>".encode()


def pdf(*pages: str) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    return doc.tobytes()


def test_the_id_is_web_and_twelve_hex_digits_of_the_bytes():
    ident = snapshot_id(b"abc")
    assert ident == "web-ba7816bf8f01" and snapshot_id(b"abc") == ident != snapshot_id(b"abd")


def test_a_page_gives_its_text_without_markup():
    found = extract(page(LONG))
    assert found.kind == "html" and found.pages is None
    assert "Resultados" in found.text and "<p>" not in found.text and "recompra" in found.text


def test_a_pdf_gives_one_text_per_page_split_by_a_form_feed():
    found = extract(pdf("Primera pagina. " + "Texto uno. " * 15, "Segunda pagina. " + "Texto dos. " * 15))
    assert (found.kind, found.pages) == ("pdf", 2)
    first, second = found.text.split("\f")
    assert "Primera pagina" in first and "Segunda pagina" in second and "Segunda" not in first


@pytest.mark.parametrize("raw", [b"", page("corto"), pdf("poco"), b"%PDF-1.7 truncated"])
def test_a_source_with_no_text_worth_quoting_is_refused(raw):
    with pytest.raises(SnapshotError) as caught:
        extract(raw)
    assert caught.value.code in ("snapshot_not_storable", "snapshot_unreadable")


def test_a_paywall_notice_is_not_storable_and_says_to_link_it():
    with pytest.raises(SnapshotError, match="link it as context") as caught:
        extract(page("Suscríbete para seguir leyendo."))
    assert caught.value.code == "snapshot_not_storable"


@pytest.mark.parametrize("url", ["ftp://x.org/a", "x.org/a", "https://", "file:///etc/passwd", ""])
def test_only_http_urls_are_snapshotted(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_url"
    assert check_url("https://example.com/a?b=1") == "https://example.com/a?b=1"


def test_the_publication_date_is_a_date_or_nothing():
    assert parse_published(None) is None and parse_published("2024-02-29") == date(2024, 2, 29)
    for bad in ("2024-13-01", "29/02/2024", "ayer"):
        with pytest.raises(SnapshotError) as caught:
            parse_published(bad)
        assert caught.value.code == "usage"


@pytest.mark.parametrize("published, expected", [
    (None, None), (date(2023, 10, 22), False), (date(2023, 10, 21), True),
    (date(2020, 2, 29), True), (date(2023, 2, 28), True)])
def test_a_source_older_than_three_years_is_flagged(published, expected):
    assert is_stale(published, date(2026, 10, 22)) is expected


def test_a_leap_day_has_a_limit_in_a_year_without_one():
    assert is_stale(date(2024, 2, 29), date(2027, 2, 28)) is False
    assert is_stale(date(2024, 2, 29), date(2027, 3, 1)) is True


def test_the_files_and_the_entry_of_a_stored_page(tmp_path):
    raw = page(LONG)
    entry = store(tmp_path / "snapshots", "https://example.com/r", raw, extract(raw), tier="B",
                  published=date(2026, 10, 1), fetched_on=date(2026, 10, 22))
    folder = tmp_path / "snapshots" / entry["id"]
    assert (folder / "raw.html").read_bytes() == raw
    assert (folder / "text.txt").read_text(encoding="utf-8") == extract(raw).text
    assert entry["text_path"] == str(folder / "text.txt") and len(entry["text_sha256"]) == 64
    assert {k: entry[k] for k in ("url", "tier", "published", "fetched_on", "kind", "stale")} == {
        "url": "https://example.com/r", "tier": "B", "published": "2026-10-01",
        "fetched_on": "2026-10-22", "kind": "html", "stale": False}
    assert entry["text_chars"] == len(extract(raw).text)
    assert sorted(p.name for p in folder.iterdir()) == ["raw.html", "text.txt"]  # no .tmp left


def test_a_pdf_is_kept_as_a_pdf(tmp_path):
    raw = pdf("Una pagina. " + "Texto largo de prueba. " * 12)
    entry = store(tmp_path, "https://example.com/r.pdf", raw, extract(raw), tier="A", published=None,
                  fetched_on=date(2026, 10, 22))
    assert (tmp_path / entry["id"] / "raw.pdf").read_bytes() == raw
    assert (entry["kind"], entry["pages"], entry["published"], entry["stale"]) == ("pdf", 1, None, None)


def test_registering_twice_replaces_and_never_duplicates():
    run = {"snapshots": [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]}
    first = register(run, {"id": "web-aaaaaaaaaaaa", "tier": "B"})
    again = register(first, {"id": "web-aaaaaaaaaaaa", "tier": "A"})
    assert [(s["id"], s["tier"]) for s in again["snapshots"]] == [
        ("web-aaaaaaaaaaaa", "A"), ("web-bbbbbbbbbbbb", "C")]
    assert run["snapshots"] == [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]  # the argument is not changed
```

Fichero `tests/test_snapshot_cli.py`:

```python
"""``valor snapshot``: from a cached page to an entry in the run file, offline."""

import json

import pymupdf
from run_support import World

import valor.cli
from valor.cli import main
from valor.http import SourceRefused, seed_cache
from valor.runfile import load_run

URL = "https://example.com/results"
BODY = ("<html><body><h1>Resultados</h1><p>" + "La compañía publicó resultados récord y anunció una "
        "recompra de acciones. " * 5 + "</p></body></html>").encode()


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def seed(tmp_path, url=URL, body=BODY):
    seed_cache(tmp_path / "data" / "cache", url, body, "2026-10-22")


def snapshot(world: World, tmp_path, *extra, url=URL):
    run = world.copy_to(tmp_path)
    return run, main(["snapshot", url, "--run", str(run), *extra], env=env(tmp_path))


def test_a_cached_page_is_stored_and_registered_in_the_run_file(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", "--published", "2026-10-01")
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["id"].startswith("web-") and len(out["id"]) == 16
    assert (out["tier"], out["published"], out["fetched_on"], out["kind"], out["stale"]) == (
        "B", "2026-10-01", "2026-10-22", "html", False)
    assert out["run"] == str(run)
    (entry,) = load_run(run)["snapshots"]
    assert entry == {k: v for k, v in out.items() if k != "run"}
    folder = tmp_path / "data" / "snapshots" / out["id"]
    assert "recompra" in (folder / "text.txt").read_text(encoding="utf-8") and (folder / "raw.html").is_file()


def test_the_other_parts_of_the_run_file_are_left_as_they_were(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "C")
    capsys.readouterr()
    after = load_run(run)
    assert {k: v for k, v in after.items() if k != "snapshots"} == {
        k: v for k, v in aapl_world.run.items() if k != "snapshots"}


def test_the_same_page_twice_is_one_entry_and_a_changed_page_is_another(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "B")
    main(["snapshot", URL, "--run", str(run), "--tier", "A"], env=env(tmp_path))
    assert [(s["tier"]) for s in load_run(run)["snapshots"]] == ["A"]
    seed(tmp_path, body=BODY.replace(b"anunci", b"retir"))
    main(["snapshot", URL, "--run", str(run), "--tier", "A"], env=env(tmp_path))
    capsys.readouterr()
    assert len(load_run(run)["snapshots"]) == 2


def test_a_pdf_keeps_its_pages(aapl_world, tmp_path, capsys):
    doc = pymupdf.open()
    for n in ("uno", "dos"):
        text = f"Pagina {n}. " + "Texto de prueba. " * 20
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    seed(tmp_path, "https://example.com/r.pdf", doc.tobytes())
    _, code = snapshot(aapl_world, tmp_path, "--tier", "A", url="https://example.com/r.pdf")
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and (out["kind"], out["pages"]) == ("pdf", 2)
    assert (tmp_path / "data" / "snapshots" / out["id"] / "raw.pdf").is_file()


def test_an_old_publication_date_is_flagged_in_the_entry(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    snapshot(aapl_world, tmp_path, "--tier", "C", "--published", "2019-05-01")
    assert json.loads(capsys.readouterr().out)["stale"] is True


def test_the_refusals_are_json_errors_and_leave_nothing_behind(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    seed(tmp_path, "https://example.com/paywall", b"<html><body>Suscribete.</body></html>")
    cases = [
        (["--tier", "E"], URL, "usage"),
        ([], URL, "usage"),
        (["--tier", "B", "--published", "2026-13-01"], URL, "usage"),
        (["--tier", "B"], "ftp://example.com/x", "snapshot_url"),
        (["--tier", "B"], "https://example.com/paywall", "snapshot_not_storable"),
        (["--tier", "B"], "https://example.com/not-cached", "fetch"),
    ]
    for extra, url, error in cases:
        run, code = snapshot(aapl_world, tmp_path, *extra, url=url)
        out = json.loads(capsys.readouterr().out)
        assert (code, out["error"]) == (1, error), (extra, url, out)
        assert load_run(run)["snapshots"] == []
    assert not (tmp_path / "data" / "snapshots").exists()


def test_a_file_that_is_not_a_run_is_refused_before_anything_is_fetched(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    bad = tmp_path / "x.json"
    bad.write_text("{}", encoding="utf-8")
    code = main(["snapshot", URL, "--run", str(bad), "--tier", "B"], env=env(tmp_path))
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert not (tmp_path / "data" / "snapshots").exists()


def test_it_needs_neither_the_store_nor_the_sec_user_agent(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    _, code = snapshot(aapl_world, tmp_path, "--tier", "B")
    capsys.readouterr()
    assert code == 0 and not (tmp_path / "data" / "valor.sqlite").exists()


class Refusing:
    """A fetcher whose site says 403, and a record of the User-Agent it was built with."""

    agents: list = []

    def __init__(self, cache_dir, *, user_agent=None, offline=False):
        self.agents.append(user_agent)

    def get(self, url, *, max_age_days=7):
        raise SourceRefused(f"{url}: HTTP 403; the source refused the request (check VALOR_SEC_USER_AGENT)")


def test_a_site_that_refuses_is_said_so_and_never_gets_the_sec_contact(aapl_world, tmp_path, capsys,
                                                                       monkeypatch):
    monkeypatch.setattr(valor.cli, "CachedFetcher", Refusing)
    run = aapl_world.copy_to(tmp_path)
    contact = {**env(tmp_path), "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.org"}
    code = main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=contact)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "snapshot_refused" and "link it as context" in out["message"]
    assert "VALOR_SEC_USER_AGENT" not in out["message"]
    assert Refusing.agents and all(a and "@" not in a and "jane" not in a.lower() for a in Refusing.agents)
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_snapshots.py tests/test_snapshot_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.snapshots'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/snapshots.py`:

```python
"""Web snapshots: a page or document that a note quotes, stored so the quote can be checked.

``valor snapshot <url> --run RUN --tier A|B|C|D`` fetches the URL, keeps the bytes and a normalised
text beside the data folder (``snapshots/<id>/``) and registers the snapshot in the run file, which
is where ``check-note`` finds it (spec, "Snapshots"). The id is ``web-`` and twelve hex digits of the
SHA-256 of the bytes: the same page gives the same id, a page that changed gives a new one, and a
note cites ``[cita: web-1a2b3c4d5e6f, ...]``. A PDF is read page by page, with a form feed
(``\\f``) between pages, so a locator ``p. N`` can be checked against page N. A source that gives no
text (a paywall, a page built by scripts, a scan) is refused: it can be linked, never quoted.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pymupdf

from valor.documents import DocumentTooLarge, fold_typography, html_to_text

TIERS = ("A", "B", "C", "D")
MIN_TEXT = 200  # characters: under this there is nothing worth quoting
STALE_YEARS = 3  # spec, "Recency": older than this supporting a current claim is flagged
WEB_USER_AGENT = "Mozilla/5.0 (compatible; valor-snapshot/0.1; personal research)"
ID_PREFIX = "web-"
ID_PATTERN = re.compile(r"web-[0-9a-f]{12}")


class SnapshotError(Exception):
    """A source that cannot be stored; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Extracted:
    kind: str  # "html" | "pdf"
    text: str
    pages: int | None


def snapshot_id(raw: bytes) -> str:
    return ID_PREFIX + hashlib.sha256(raw).hexdigest()[:12]


def check_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise SnapshotError("snapshot_url", f"{url!r} is not an http(s) URL")
    return url


def parse_published(text: str | None) -> date | None:
    if text is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise SnapshotError("usage", f"--published must be YYYY-MM-DD, not {text!r}") from None


def is_stale(published: date | None, fetched_on: date) -> bool | None:
    """``None`` when the page states no date: the note must say so, not guess."""
    if published is None:
        return None
    try:
        limit = published.replace(year=published.year + STALE_YEARS)
    except ValueError:  # 29 February
        limit = published.replace(year=published.year + STALE_YEARS, day=28)
    return fetched_on > limit


def _pdf_text(raw: bytes) -> Extracted:
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise SnapshotError("snapshot_unreadable", "the PDF is encrypted")
            pages = []
            for page in doc:
                lines = (re.sub(r"[ \t\r\v]+", " ", fold_typography(line)).strip()
                         for line in page.get_text("text").split("\n"))
                pages.append("\n".join(line for line in lines if line))
    except SnapshotError:
        raise
    except Exception as exc:  # pymupdf raises its own family for a broken file
        raise SnapshotError("snapshot_unreadable", f"the PDF cannot be read ({exc})") from exc
    return Extracted("pdf", "\f".join(pages) + "\n", len(pages))


def extract(raw: bytes) -> Extracted:
    """The text of what was fetched, and refuse what has none worth quoting."""
    try:
        found = _pdf_text(raw) if raw.lstrip()[:5] == b"%PDF-" else Extracted("html", html_to_text(raw), None)
    except DocumentTooLarge as exc:
        raise SnapshotError("snapshot_not_storable", f"the document is too large to store ({exc})") from exc
    if len(found.text.replace("\f", "").strip()) < MIN_TEXT:
        raise SnapshotError(
            "snapshot_not_storable",
            f"only {len(found.text.strip())} characters of text: a paywall, a page built by scripts or "
            "a scan. It cannot be quoted; link it as context instead")
    return found


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def store(folder: Path, url: str, raw: bytes, found: Extracted, *, tier: str, published: date | None,
          fetched_on: date) -> dict[str, Any]:
    """Write ``<folder>/<id>/raw.<ext>`` and ``text.txt``; the entry to register in the run."""
    ident = snapshot_id(raw)
    where = folder / ident
    _write_bytes(where / f"raw.{'pdf' if found.kind == 'pdf' else 'html'}", raw)
    text = found.text.encode("utf-8")
    _write_bytes(where / "text.txt", text)
    return {"id": ident, "url": url, "tier": tier,
            "published": published.isoformat() if published else None,
            "fetched_on": fetched_on.isoformat(), "kind": found.kind, "pages": found.pages,
            "text_path": str(where / "text.txt"), "text_sha256": hashlib.sha256(text).hexdigest(),
            "text_chars": len(found.text), "stale": is_stale(published, fetched_on)}


def register(run: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    """The run with ``entry`` in its snapshots: replacing the one with its id, never duplicating."""
    kept = [s for s in run["snapshots"] if s["id"] != entry["id"]]
    return {**run, "snapshots": sorted([*kept, entry], key=lambda s: s["id"])}
```

En `src/valor/config.py`, sustituye:

```python
        return self.data_dir / "documents"
```

por:

```python
        return self.data_dir / "documents"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"
```

En `pyproject.toml`, sustituye:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62", "pymupdf>=1.24"]
```

por:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "pymupdf>=1.24"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62"]
```

En `src/valor/cli.py`, sustituye:

```python
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError
from valor.latest import latest
```

por:

```python
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.latest import latest
```

En `src/valor/cli.py`, sustituye:

```python
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
```

por:

```python
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.snapshots import (
    TIERS,
    WEB_USER_AGENT,
    SnapshotError,
    check_url,
    extract,
    parse_published,
    register,
    store,
)
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def cmd_snapshot(config: Config, args: argparse.Namespace) -> None:
    """Fetch a web page or document, keep it, and register it in the run file so a note can quote
    it with ``[cita: <id>, ...]``. The run file is read first: nothing is fetched or stored for a
    run that is not one."""
    if args.tier not in TIERS:
        raise CliError("usage", f"--tier must be one of {', '.join(TIERS)}, not {args.tier!r}")
    run_path = Path(args.run)
    run = load_run(run_path)
    try:
        published = parse_published(args.published)
        url = check_url(args.url)
        fetcher = CachedFetcher(config.cache_dir, user_agent=WEB_USER_AGENT, offline=config.offline)
        try:
            got = fetcher.get(url, max_age_days=0)
        except SourceRefused as exc:
            raise SnapshotError(
                "snapshot_refused", f"{url}: the site refused the request (HTTP 403 or 429); it cannot "
                "be stored, so it cannot be quoted: link it as context") from exc
        entry = store(config.snapshots_dir, url, got.body, extract(got.body), tier=args.tier,
                      published=published, fetched_on=got.fetched_on)
    except SnapshotError as exc:
        raise CliError(exc.code, str(exc)) from exc
    write_json(run_path, register(run, entry))
    _emit({**entry, "run": str(run_path)})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("snapshot", help="store a web page or document so a note can quote it")
    s.add_argument("url", help="the page or document to fetch and store")
    s.add_argument("--run", required=True, help="the run file written by `report-tables --run`")
    s.add_argument("--tier", required=True, help="source tier: A official, B company, C independent, "
                                                  "D voices of customers and employees")
    s.add_argument("--published", help="publication date, YYYY-MM-DD, when the page states it")
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

```bash
.venv/bin/pip install -q -e ".[dev]"
```

Esperado: termina sin errores (si `pymupdf` ya estaba instalado, no cambia nada).

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_snapshots.py tests/test_snapshot_cli.py tests/test_config.py
.venv/bin/ruff check -q .
```

Esperado: 32 pruebas nuevas pasan, las de configuración siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "hashlib.sha256(raw).hexdigest()[:12]"
new = "hashlib.sha256(raw).hexdigest()[:11]"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "the id is one digit short"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "if len(found.text.replace(\"\\f\", \"\").strip()) < MIN_TEXT:"
new = "if False:"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "a page with no text is stored"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "\"\\f\".join(pages)"
new = "\"\\n\".join(pages)"
tests = ["tests/test_snapshots.py"]
note = "the pages of a PDF are not told apart"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "return fetched_on > limit"
new = "return fetched_on >= limit"
tests = ["tests/test_snapshots.py"]
note = "a source of exactly three years is flagged"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "limit = published.replace(year=published.year + STALE_YEARS, day=28)"
new = "limit = published.replace(year=published.year + STALE_YEARS, day=29)"
tests = ["tests/test_snapshots.py"]
note = "a leap day crashes three years later"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "kept = [s for s in run[\"snapshots\"] if s[\"id\"] != entry[\"id\"]]"
new = "kept = list(run[\"snapshots\"])"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "the same snapshot is registered twice"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "if parts.scheme not in (\"http\", \"https\") or not parts.netloc:"
new = "if not parts.netloc and False:"
tests = ["tests/test_snapshots.py"]
note = "any scheme is fetched"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "    run = load_run(run_path)\n    try:\n        published = parse_published(args.published)"
new = "    run = {\"snapshots\": []}\n    try:\n        published = parse_published(args.published)"
tests = ["tests/test_snapshot_cli.py"]
note = "a file that is not a run is fetched for and overwritten"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "if args.tier not in TIERS:"
new = "if False:"
tests = ["tests/test_snapshot_cli.py"]
note = "any tier is accepted"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "except SourceRefused as exc:"
new = "except KeyError as exc:"
tests = ["tests/test_snapshot_cli.py"]
note = "a refusing site is reported as a plain fetch error"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "user_agent=WEB_USER_AGENT"
new = "user_agent=config.sec_user_agent"
tests = ["tests/test_snapshot_cli.py"]
note = "the SEC contact address goes to any website"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-12
```

Esperado: once líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Tres salen `KILLED (error: …)`: el mutante rompe el camino y la prueba lo ve como excepción (`ValueError` al partir un texto sin saltos de página y al calcular el límite de un 29 de febrero, `KeyError` al saltarse la validación del tier).

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/snapshots.py src/valor/config.py src/valor/cli.py pyproject.toml tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(snapshots): valor snapshot stores a web source so a note can quote it"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 13: Citas literales: una cita está donde dice que está

Es la regla 3 de la spec: «dentro de una cita con `[cita: …]`: la cadena citada debe aparecer en el texto almacenado del documento o snapshot citado, dentro de la página o sección citada». Entra en `check_note` (tarea 11) justo antes de los marcadores externos, y usa los textos que guardan `fetch` (documentos de la SEC, en `run.documents`) y `snapshot` (tarea 12, en `run.snapshots`).

Decisiones fuera de la spec:

1. **La sintaxis de una cita textual** es `«texto» [cita: <documento>, <lugar>]`, con comillas angulares, curvas o rectas, y la cita a continuación de las comillas (se admite un `.`, `,` o `;` en medio). La spec no define cómo se delimita lo citado; estas tres formas cubren lo que escribe un redactor en español y la comprobación no tiene que adivinar dónde empieza una cita.
2. **El documento es el id de la corrida**: la accesión de un documento de la SEC (`0000320193-23-000106`), o `web-<12 hex>` de un snapshot. El lugar es `p. N` / `pp. N-M` (si el texto tiene páginas, separadas por `\f`), una sección de un documento (`Item 1A`, `Parte II`, `Nota 5`) o el texto de un encabezado (`Risk Factors`). Para una fuente web el lugar es el propio id (como dice la spec: «el id del snapshot») o se omite; un documento de la SEC exige lugar.
3. **Una sección `Item 1A` va de su línea hasta el siguiente `Item` de otro número**; la línea del índice del documento también cuenta como inicio, pero dura una línea y no contiene citas, así que no oculta la sección real. Un encabezado que no es de esa familia va hasta la siguiente línea con las mismas palabras o 40 000 caracteres; es una cota deliberada, no una afirmación sobre el documento: cuando es floja, la cita falla por el lado seguro con `citation_quote_elsewhere`.
4. **La comparación usa `documents.normalise_for_match` en los dos lados** (mayúsculas, comillas y guiones tipográficos, espacios, saltos de línea): una diferencia tipográfica no es una diferencia; una palabra cambiada o quitada sí. **La raya larga `—` separa palabras** (la comparación la cambia por ` - `), porque los 10-K la escriben sin espacios (`strongly—driven by services`) y el guion que une (`non-GAAP`) no puede volverse un separador: la cita `driven by services` es de esa frase, y `GAAP` no es de `non-GAAP`. Unos puntos suspensivos (`...`, `…`, `[...]`) dentro de la cita permiten que sus trozos estén separados, en orden: es lo que hace cualquiera al citar un párrafo largo. **Cada trozo tiene al menos tres palabras** (`MIN_PIECE_WORDS`; si no, `citation_malformed`): los puntos suspensivos unen frases, no palabras sueltas sacadas de ellas, y con un trozo de una palabra cualquier frase "estaría" en el documento. **Un trozo se busca como palabras enteras:** `8` no está en `8,5 %` ni `GAAP` en `non-GAAP`.
5. **El texto guardado debe ser el que la corrida registró**: si su hash no coincide (`citation_text_changed`) o ya no está (`citation_text_missing`), falla. Una cita no vale contra un fichero que alguien retocó después.
6. **Dos cosas más fallan**: un `[cita: …]` sin comillas delante (`citation_without_quote`) y una cita textual de **cinco palabras o más** sin su `[cita: …]` (`quote_without_citation`; la spec dice que toda cita lleva su cita, y las comillas de una o dos palabras («ventaja competitiva») son énfasis, no citas). Los números de dentro de una cita verificada no necesitan otra fuente; los de una cita sin marcador fallan además como `uncited_number`.
7. **Un comentario HTML no se lee**: una cita dentro de `<!-- … -->` no cuenta ni falla.

**Files:**
- Create: `src/valor/citations.py`, `tests/test_citations.py`, `tests/test_cite_check.py`, `tests/test_citation_cli.py`
- Modify: `src/valor/documents.py`, `src/valor/notecheck.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `documents.normalise_for_match` (que esta tarea ajusta para la raya larga); las entradas `documents` (`id`, `kind`, `text_path`, `text_sha256`) y `snapshots` de la corrida; `notecheck.Finding`, `COMMENT`, `line_of`.
- Produces: `valor.citations`: `CITA`, `QUOTE`, `QUOTED`, `STRAY_CITA`, `QUOTE_WORDS`, `SECTION_CHARS`, `MIN_PIECE_WORDS`, `Source(id, kind, path, sha256)`, `SourceProblem(code)`, `sources_of(run)`, `split_cita(inner) -> (document, locator)`, `load_text(source)`, `occurs(pieces, haystack)`, `verify(quote, source, locator) -> (code, message) | None`. En `notecheck`: `_citations(live, run, result, counts)`, las cuentas `citations` y `citations_verified`, y los hallazgos de regla 3: `citation_unknown_document`, `citation_without_quote`, `citation_malformed`, `quote_without_citation`, `citation_text_missing`, `citation_text_changed`, `citation_locator_unsupported`, `citation_page_missing`, `citation_section_missing`, `citation_quote_elsewhere`, `citation_quote_not_found`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_citations.py`:

```python
"""A quotation against the stored text it cites: page, section, snapshot, and what makes it fail."""

import hashlib

import pytest

from valor.citations import Source, split_cita, verify

FILING = """Item 1. Business
Apple designs, manufactures and markets smartphones.
Item 1A. Risk Factors
The Company's business, reputation, results of operations, financial condition and stock price can be
affected by a number of factors, whether currently known or unknown.
The Company depends on component and product manufacturing provided by outsourcing partners.
Item 1B. Unresolved Staff Comments
None at this time.
"""
FILING_WITH_CONTENTS = ("Item 1. Business\nItem 1A. Risk Factors\nItem 1B. Unresolved Staff Comments\n\f"
                        + FILING)
PAPER = "Primera pagina: la caja neta crecio.\fSegunda pagina: la deuda bajo.\fTercera: sin cambios."


def source(tmp_path, text, ident="0000320193-23-000106", kind="sec_filing", sha=None):
    path = tmp_path / f"{ident}.txt"
    data = text.encode("utf-8")
    path.write_bytes(data)
    return Source(ident, kind, str(path), sha or hashlib.sha256(data).hexdigest())


def code(result):
    return result[0] if result else None


def test_the_cita_is_a_document_and_a_locator_that_may_have_commas():
    assert split_cita(" 0000320193-23-000106 , Item 1A, Risk Factors ") == (
        "0000320193-23-000106", "Item 1A, Risk Factors")
    assert split_cita("web-0123456789ab") == ("web-0123456789ab", "")
    assert split_cita("") == ("", "")


def test_a_quotation_in_the_cited_section_is_verified(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert verify("results of operations, financial condition", src, "item 1a") is None


def test_typography_case_and_line_breaks_are_not_differences(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company’s business, reputation, RESULTS OF OPERATIONS", src, "Item 1A") is None
    assert verify("stock price can be affected by a number", src, "Item 1A") is None  # across a line end


def test_an_em_dash_without_spaces_separates_words_and_a_hyphen_still_joins_them(tmp_path):
    text = "The company grew sales strongly\u2014driven by services revenue\u2014and margins improved.\n"
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("grew sales strongly", "driven by services revenue", "and margins improved",
                  "sales strongly\u2014driven by services revenue", "sales strongly - driven by services"):
        assert verify(quote, src, "") is None, quote
    hyphen = source(tmp_path, "The non-GAAP measures exclude one-off items.\n", "web-0123456789ac", "web")
    assert code(verify("GAAP measures exclude one-off items", hyphen, "")) == "citation_quote_not_found"


def test_one_word_changed_or_missing_is_not_the_quotation(tmp_path):
    src = source(tmp_path, FILING)
    assert code(verify("whether currently known", src, "Item 1A")) is None
    for altered in ("whether currently unknown or known", "whether not currently known or unknown",
                    "whether currently known and unknown"):
        assert code(verify(altered, src, "Item 1A")) == "citation_quote_not_found", altered


def test_a_quotation_from_another_section_is_there_but_not_where_it_says(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("markets smartphones", src, "Item 1A")
    assert code(result) == "citation_quote_elsewhere" and "Item 1A" in result[1]
    assert code(verify("markets smartphones", src, "Item 1")) is None


def test_an_item_ends_where_the_next_item_begins(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("none at this time", src, "Item 1B") is None
    assert code(verify("none at this time", src, "Item 1A")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 1B")) == "citation_quote_elsewhere"


def test_a_heading_that_is_no_item_covers_a_bounded_stretch(tmp_path):
    far = "Resumen ejecutivo\n" + "relleno de texto. " * 3000 + "\nfrase lejana del final del documento\n"
    src = source(tmp_path, "Resumen ejecutivo\nfrase cercana al principio\n" + far)
    assert verify("frase cercana al principio", src, "Resumen ejecutivo") is None
    assert code(verify("frase lejana del final", source(tmp_path, far), "Resumen ejecutivo")) \
        == "citation_quote_elsewhere"


def test_the_section_of_the_contents_does_not_hide_the_real_one(tmp_path):
    src = source(tmp_path, FILING_WITH_CONTENTS)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert code(verify("markets smartphones", src, "Item 1A")) == "citation_quote_elsewhere"


def test_a_section_may_be_named_by_its_heading(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Risk Factors") is None
    assert code(verify("whether currently known", src, "Business")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 9")) == "citation_section_missing"
    assert code(verify("whether currently known", src, "Legal Proceedings")) == "citation_section_missing"


def test_an_ellipsis_lets_the_pieces_be_apart_but_in_order(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company's business ... whether currently known", src, "Item 1A") is None
    assert verify("The Company's business [...] known or unknown", src, "Item 1A") is None
    assert verify("The Company's business … known or unknown", src, "Item 1A") is None
    assert code(verify("whether currently known ... The Company's business", src, "Item 1A")) \
        == "citation_quote_not_found"


WEB = ("Our net sales increased 8.5% in 2023. The non-GAAP measures exclude one-off items.\n"
       "Employees were 4500 at year end, up from 1,234,567 shares.")


def test_a_quotation_is_found_as_whole_words_not_as_a_piece_of_a_number_or_a_word(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% in 2023", src, "") is None
    assert code(verify("our net sales increased 8", src, "")) == "citation_quote_not_found"
    assert code(verify("net sales increased 8.5% in 20", src, "")) == "citation_quote_not_found"
    assert code(verify("GAAP measures exclude one-off items", src, "")) == "citation_quote_not_found"
    assert code(verify("5% in 2023. The non-GAAP measures", src, "")) == "citation_quote_not_found"
    assert code(verify("ales increased 8.5% in 2023", src, "")) == "citation_quote_not_found"
    assert code(verify("measures exclude one-off ite", src, "")) == "citation_quote_not_found"
    assert code(verify("were 4500 at year end, up from 1,234", src, "")) == "citation_quote_not_found"
    assert verify("the non-GAAP measures exclude one-off items", src, "") is None


def test_the_pieces_around_an_ellipsis_are_sentences_not_words(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% ... employees were 4500 at year end", src, "") is None
    for quote in ("our net sales … 4500", "our net sales increased 8.5% … 1,234,567 shares … in"):
        assert code(verify(quote, src, "")) == "citation_malformed", quote


def test_a_page_is_checked_against_that_page_only(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert verify("la caja neta crecio", src, "p. 1") is None
    assert verify("la deuda bajo", src, "p. 2") is None
    assert code(verify("la deuda bajo", src, "p. 1")) == "citation_quote_elsewhere"
    assert verify("la caja neta crecio. Segunda pagina", src, "pp. 1-2") is None
    assert verify("sin cambios", src, "pág. 3") is None


def test_a_page_that_does_not_exist_or_a_text_without_pages(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert code(verify("la caja", src, "p. 4")) == "citation_page_missing"
    assert code(verify("la caja", src, "p. 0")) == "citation_page_missing"
    assert code(verify("la caja", src, "pp. 3-2")) == "citation_page_missing"
    flat = source(tmp_path, FILING)
    assert code(verify("whether currently known", flat, "p. 3")) == "citation_locator_unsupported"


def test_the_stored_text_must_be_the_one_the_run_recorded(tmp_path):
    src = source(tmp_path, FILING, sha="0" * 64)
    assert code(verify("whether currently known", src, "Item 1A")) == "citation_text_changed"
    gone = Source("0000320193-23-000106", "sec_filing", str(tmp_path / "none.txt"), "0" * 64)
    assert code(verify("whether currently known", gone, "Item 1A")) == "citation_text_missing"
    nothing = Source("x", "sec_filing", None, None)
    assert code(verify("whether currently known", nothing, "Item 1A")) == "citation_text_missing"


def test_a_filing_is_cited_with_a_place_and_a_web_source_with_its_id_or_nothing(tmp_path):
    filing = source(tmp_path, FILING)
    assert code(verify("whether currently known", filing, "")) == "citation_malformed"
    web = source(tmp_path, FILING, "web-0123456789ab", "web")
    assert verify("whether currently known", web, "") is None
    assert verify("whether currently known", web, "web-0123456789ab") is None
    assert verify("markets smartphones", web, "Item 1") is None
    assert code(verify("markets smartphones", web, "Item 1A")) == "citation_quote_elsewhere"


@pytest.mark.parametrize("quote", ["", "...", "[...]", " … "])
def test_a_quotation_with_no_words_is_malformed(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, FILING), "Item 1A")) == "citation_malformed"
```

Fichero `tests/test_cite_check.py`:

```python
"""Rule 3 of ``check-note``: a quotation is where its citation says it is."""

import hashlib

from test_notecheck import run as engine_run

from valor.notecheck import check_note

DOC = "0000320193-23-000106"
TEXT = """Item 1. Business
The Company designs smartphones.
Item 1A. Risk Factors
The Company expects to spend $1.2 billion in 2024 on new facilities, and 45 days of inventory.
Item 1B. Unresolved Staff Comments
None.
"""


def run_with(tmp_path, text=TEXT):
    path = tmp_path / "doc.txt"
    path.write_text(text, encoding="utf-8")
    run = engine_run()
    run["documents"] = [{"id": DOC, "kind": "sec_filing", "url": "https://x", "filed": "2023-11-03",
                         "text_path": str(path), "text_sha256": hashlib.sha256(text.encode()).hexdigest()}]
    run["snapshots"] = []
    return run


def codes(note, run):
    return [(f.rule, f.code, f.line) for f in check_note(note, run).findings]


QUOTE = "The Company expects to spend $1.2 billion in 2024 on new facilities"


def test_a_quotation_in_its_section_passes_and_its_numbers_need_no_other_source(tmp_path):
    run = run_with(tmp_path)
    result = check_note(f"Dice la empresa: «{QUOTE}» [cita: {DOC}, Item 1A].\n", run)
    assert result.ok and result.counts["citations"] == 1 and result.counts["citations_verified"] == 1
    assert result.counts["uncited"] == 0


def test_the_three_kinds_of_quotation_marks_are_quotations(tmp_path):
    run = run_with(tmp_path)
    for left, right in (("«", "»"), ("“", "”"), ('"', '"')):
        note = f"{left}{QUOTE}{right} [cita: {DOC}, Item 1A]\n"
        assert codes(note, run) == [], left


def test_a_quotation_that_is_not_in_the_cited_section_fails_on_its_line(tmp_path):
    run = run_with(tmp_path)
    note = f"Intro.\n\n«{QUOTE}» [cita: {DOC}, Item 1]\n"
    assert codes(note, run) == [(3, "citation_quote_elsewhere", 3)]


def test_a_quotation_with_a_changed_figure_fails_even_if_the_citation_is_right(tmp_path):
    run = run_with(tmp_path)
    altered = QUOTE.replace("$1.2 billion", "$1.5 billion")
    assert codes(f"«{altered}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_quote_not_found", 1)]


def test_a_citation_of_a_document_the_run_does_not_have_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: 0000000000-00-000000, Item 1A]\n", run) == [
        (3, "citation_unknown_document", 1)]
    assert codes(f"«{QUOTE}» [cita: , Item 1A]\n", run) == [(3, "citation_unknown_document", 1)]


def test_a_citation_without_its_quotation_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"Cierto [cita: {DOC}, Item 1A].\n", run) == [(3, "citation_without_quote", 1)]


def test_a_citation_that_is_not_closed_is_malformed(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A\n", run)[0][1] == "citation_malformed"


def test_a_long_quotation_without_citation_fails_and_a_short_one_does_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Su «ventaja competitiva» es amplia.\n", run) == []
    assert codes("Dijo «la empresa gasta mucho en nuevas fábricas».\n", run) == [
        (3, "quote_without_citation", 1)]


def test_five_words_is_a_quotation_that_needs_its_citation_and_four_is_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Es «una empresa muy bien gestionada».\n", run) == [(3, "quote_without_citation", 1)]
    assert codes("Es «una empresa bien gestionada».\n", run) == []


def test_a_quotation_with_a_number_and_no_citation_fails_twice(tmp_path):
    run = run_with(tmp_path)
    found = codes("Dijo «gastará 1,2 mil millones en nuevas instalaciones».\n", run)
    assert sorted(f[1] for f in found) == ["quote_without_citation", "uncited_number"]


def test_a_quotation_inside_a_comment_is_not_read(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"<!-- «{QUOTE}» sin cita -->\nTexto.\n", run) == []


def test_the_text_the_run_recorded_must_still_be_the_stored_one(tmp_path):
    run = run_with(tmp_path)
    (tmp_path / "doc.txt").write_text(TEXT + "Item 2.\n", encoding="utf-8")
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_text_changed", 1)]


def test_a_snapshot_is_cited_by_its_id(tmp_path):
    run = run_with(tmp_path)
    run["snapshots"] = [{"id": "web-0123456789ab", "text_path": run["documents"][0]["text_path"],
                         "text_sha256": run["documents"][0]["text_sha256"]}]
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab]\n", run) == []
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab, web-0123456789ab]\n", run) == []
```

Fichero `tests/test_citation_cli.py`:

```python
"""Snapshot, cite, check: the whole path of a web source, offline, on the run file of Apple."""

import json

import pymupdf
from run_support import World

from valor.cli import main
from valor.http import seed_cache

PAGE = ("<html><body><h1>Resultados del trimestre</h1><p>La compañía publicó unos resultados récord "
        "y anunció un programa de recompra de acciones por valor de diez mil millones. "
        "Los ingresos crecieron con fuerza en todas las regiones del grupo.</p></body></html>")
QUOTE = "anunció un programa de recompra de acciones"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def snapshot(world: World, tmp_path, url, body, run=None):
    seed_cache(tmp_path / "data" / "cache", url, body, "2026-10-22")
    run = run or world.copy_to(tmp_path)
    assert main(["snapshot", url, "--run", str(run), "--tier", "B"], env=env(tmp_path)) == 0
    return run


def check(tmp_path, run, text, capsys):
    note = tmp_path / "nota.md"
    note.write_text("{{valor-table:summary_figures}}\n\n" + text, encoding="utf-8")  # a note carries it
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    capsys.readouterr()
    code = main(["check-note", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def snapshot_id(run):
    return json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["id"]


def test_a_quotation_of_a_stored_page_is_checked_against_the_snapshot(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    capsys.readouterr()
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 0 and out["ok"] and out["counts"]["citations_verified"] == 1
    code, out = check(tmp_path, run, f"«{QUOTE.replace('recompra', 'venta')}» [cita: {ident}]\n", capsys)
    assert code == 1 and [(f["rule"], f["code"]) for f in out["findings"]] == [
        (3, "citation_quote_not_found")]


def test_a_page_of_a_stored_pdf_is_the_page_of_the_pdf(aapl_world, tmp_path, capsys):
    doc = pymupdf.open()
    for text in ("Primera pagina. La caja neta crecio durante el ejercicio de forma sostenida. " * 3,
                 "Segunda pagina. La deuda financiera bajo durante el ejercicio de forma clara. " * 3):
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    run = snapshot(aapl_world, tmp_path, "https://example.com/r.pdf", doc.tobytes())
    ident = snapshot_id(run)
    where = f"[cita: {ident}, p. "
    code, _ = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}2]\n", capsys)
    assert code == 0
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}1]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_quote_elsewhere"
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}7]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_page_missing"


def test_a_snapshot_whose_file_was_edited_after_the_run_is_caught(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    text_file = tmp_path / "data" / "snapshots" / ident / "text.txt"
    text_file.write_text(text_file.read_text(encoding="utf-8") + "Un parrafo añadido a mano.\n",
                         encoding="utf-8")
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_text_changed"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_citations.py tests/test_cite_check.py tests/test_citation_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.citations'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/citations.py`:

```python
"""Citations: a quotation in a note, the document it says it comes from, and whether it is there.

A quotation is written ``«text» [cita: <document>, <locator>]`` (curly or straight double quotes
work too). ``<document>`` is the id of a filing in the run (``documents``: its accession number) or
of a web snapshot (``snapshots``: ``web-...``). ``<locator>`` is ``p. N`` (or ``pp. N-M``) for a
text with pages, a section for a filing (``Item 1A``, or the text of its heading), or, for a web
source, the snapshot id again or nothing at all. ``check-note`` calls ``verify`` for each one: the
quoted words must occur, in order, in the text the engine stored, inside the cited page or section.
Both sides go through ``normalise_for_match`` (case, quotes, dashes, spaces), so a typographic
difference is not a difference; a missing word is. An ellipsis (``...``, ``…``, ``[...]``) inside a
quotation lets its pieces be apart, in order; each piece has at least ``MIN_PIECE_WORDS`` words, so
that the ellipsis joins sentences and not words picked out of them. A piece is found as whole words:
``8`` is not in ``8.5 %`` and ``GAAP`` is not in ``non-GAAP``.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.documents import normalise_for_match

CITA = re.compile(r"\[cita:([^\]\n]*)\]")
_PARAGRAPH = r"(?:(?!\n[ \t]*\n)[^%s])+"
QUOTE = re.compile(rf'«{_PARAGRAPH % "»"}»|“{_PARAGRAPH % "”"}”|"[^"\n]+"')
QUOTED = re.compile(rf"(?P<quote>{QUOTE.pattern})[ \t]*[.,;]?[ \t]*(?P<cita>{CITA.pattern})")
STRAY_CITA = re.compile(r"\[cita\b[^\]\n]*(?:\]|$)", re.M)
QUOTE_WORDS = 5  # a quotation of this many words or more must carry its citation
MIN_PIECE_WORDS = 3  # the pieces of a quotation with an ellipsis
SECTION_CHARS = 40_000  # a section named by a heading of its own runs this far at most
PAGE = re.compile(r"(?:pp?|págs?)\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?", re.I)
FAMILY = re.compile(r"(item|part|section|chapter|note|article|parte|sección|capítulo|nota|artículo)"
                    r"\s+([0-9]+[a-z]?|[ivxlc]+)\b")
ELLIPSIS = re.compile(r"\[?\s*(?:\.\.\.|…)\s*\]?")


def split_cita(inner: str) -> tuple[str, str]:
    """``(document, locator)`` of what is inside ``[cita: ...]``; the locator may be empty."""
    document, _, locator = inner.partition(",")
    return document.strip(), locator.strip()


@dataclass(frozen=True)
class Source:
    id: str
    kind: str  # the kind of document, or "web"
    path: str | None
    sha256: str | None


class SourceProblem(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sources_of(run: dict[str, Any]) -> dict[str, Source]:
    found = {d["id"]: Source(d["id"], d.get("kind", "document"), d.get("text_path"), d.get("text_sha256"))
             for d in run.get("documents", [])}
    for s in run.get("snapshots", []):
        found[s["id"]] = Source(s["id"], "web", s.get("text_path"), s.get("text_sha256"))
    return found


def load_text(source: Source) -> str:
    """The stored text, or the reason it cannot be trusted: it is gone, or it is not the text the run
    was made with."""
    if not source.path or not source.sha256:
        raise SourceProblem("citation_text_missing", f"{source.id} has no stored text in this run")
    try:
        data = Path(source.path).read_bytes()
    except OSError as exc:
        raise SourceProblem("citation_text_missing",
                            f"{source.id}: the stored text cannot be read ({exc.strerror or exc})") from exc
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise SourceProblem("citation_text_changed", f"{source.id}: the stored text is not the one the run "
                            "recorded (its hash differs); fetch the document again and rerun report-tables")
    return data.decode("utf-8")


def _pieces(quote: str) -> list[str]:
    return [p for p in (normalise_for_match(part) for part in ELLIPSIS.split(quote)) if p]


def occurs(pieces: list[str], haystack: str) -> bool:
    """Every piece in ``haystack`` (already normalised), each after the end of the one before. A piece
    does not start inside a word or a number and does not end inside one (``8`` is not in ``8.5``)."""
    position = 0
    for piece in pieces:
        found = re.compile(r"(?<![\w.,-])" + re.escape(piece) + r"(?!\w|[.,]\d)").search(haystack, position)
        if found is None:
            return False
        position = found.end()
    return True


def _pages(text: str, locator: str) -> str | None:
    """The normalised text of the cited pages; ``None`` if the locator is not a page."""
    m = PAGE.fullmatch(locator)
    if not m:
        return None
    pages = text.split("\f")
    if len(pages) == 1:
        raise SourceProblem("citation_locator_unsupported",
                            "this text has no page breaks: cite the section instead of a page")
    first, last = int(m[1]), int(m[2] or m[1])
    if not 1 <= first <= last <= len(pages):
        raise SourceProblem("citation_page_missing", f"{locator}: the text has {len(pages)} pages")
    return normalise_for_match(" ".join(pages[first - 1:last]))


def _section(text: str, locator: str) -> str:
    """The normalised text of the cited section. ``Item 1A`` (or ``Part``, ``Nota``...) is the line that
    starts so; a heading (``Risk Factors``) is a short line that holds those words. A section that
    starts at ``Item 1A`` runs to the next ``Item`` of another number; one that starts at a line with
    no such number runs to the next line with the same words, or ``SECTION_CHARS`` at most. When the
    heading is also in the table of contents, every occurrence counts: the one of the contents is a
    line long and holds no quotation."""
    wanted = normalise_for_match(locator)
    flat = text.replace("\f", "\n")
    family = FAMILY.fullmatch(wanted)
    found: list[tuple[int, Any]] = []  # (offset, the family match of that line, if any)
    others: list[tuple[int, Any]] = []
    offset = 0
    for line in flat.split("\n"):
        norm = normalise_for_match(line)
        own = FAMILY.match(norm)
        if family:
            if own and own[1] == family[1]:
                (found if own[2] == family[2] else others).append((offset, own))
        elif norm and wanted in norm and len(norm) <= len(wanted) + 15:
            found.append((offset, own))
        elif own:
            others.append((offset, own))
        offset += len(line) + 1
    if not found:
        raise SourceProblem("citation_section_missing",
                            f"{locator!r} is not the start of a line of this text")
    spans = []
    for start, own in found:
        if own:  # the line says "Item 1A": the section is the item
            stops = [o for o, m in [*others, *found] if o > start and m and m[1] == own[1] and m[2] != own[2]]
            limit = len(flat)
        else:
            stops = [o for o, _ in found if o > start]
            limit = min(len(flat), start + SECTION_CHARS)
        spans.append(flat[start:min([*stops, limit])])
    return normalise_for_match("\n".join(spans))


def verify(quote: str, source: Source, locator: str) -> tuple[str, str] | None:
    """``None`` if the quotation is in the cited place; otherwise ``(code, message)``."""
    pieces = _pieces(quote)
    if not pieces:
        return "citation_malformed", "the quotation has no words"
    short = [p for p in pieces if len(p.split()) < MIN_PIECE_WORDS]
    if len(pieces) > 1 and short:
        return "citation_malformed", (f"each piece around an ellipsis needs {MIN_PIECE_WORDS} words at "
                                      f"least ({short[0]!r} has fewer): quote the sentence, not words "
                                      "picked out of it")
    try:
        text = load_text(source)
        whole = normalise_for_match(text.replace("\f", " "))
        if not locator or locator == source.id:
            if source.kind != "web":
                return "citation_malformed", f"{source.id}: a filing is cited with a page or a section"
            place = whole
        else:
            place = _pages(text, locator)
            if place is None:
                place = _section(text, locator)
    except SourceProblem as exc:
        return exc.code, str(exc)
    if occurs(pieces, place):
        return None
    if occurs(pieces, whole):
        return ("citation_quote_elsewhere",
                f"the quotation is in {source.id}, but not in {locator}: cite where it is")
    return "citation_quote_not_found", f"the quotation does not occur in {source.id}"
```

En `src/valor/documents.py`, sustituye:

```python
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip().casefold()
```

por:

```python
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    # an em dash is a break between words, not a hyphen joining them (``non-GAAP`` stays one word); only
    # the comparison does this: ``fold_typography`` also cleans the text that is stored
    return re.sub(r"\s+", " ", fold_typography(text.replace("\u2014", " - "))).strip().casefold()
```

En `src/valor/notecheck.py`, sustituye:

```python
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited text (``citations``, when the run has any);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
```

por:

```python
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited page or section of the stored text of a
   document or snapshot of the run (``citations``);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
```

En `src/valor/notecheck.py`, sustituye:

```python

from valor.notes import ANCHOR, line_of
```

por:

```python

from valor.citations import (
    CITA,
    QUOTE,
    QUOTE_WORDS,
    QUOTED,
    STRAY_CITA,
    sources_of,
    split_cita,
    verify,
)
from valor.notes import ANCHOR, line_of
```

En `src/valor/notecheck.py`, sustituye:

```python
    counts = {"anchors": 0, "tables": 0, "external_markers": 0, "numbers_allowed_by_pattern": 0,
              "years": 0, "numbers_in_external": 0, "uncited": 0}
```

por:

```python
    counts = {"anchors": 0, "tables": 0, "citations": 0, "citations_verified": 0, "external_markers": 0,
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0}
```

En `src/valor/notecheck.py`, sustituye:

```python
        live.blank(comment.start(), comment.end())
    clauses = _externals(live, run, result, counts)
```

por:

```python
        live.blank(comment.start(), comment.end())
    # after the comments (a quotation in one is not read) and before the marks
    _citations(live, run, result, counts)
    clauses = _externals(live, run, result, counts)
```

En `src/valor/notecheck.py`, sustituye:

```python

def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
```

por:

```python

def _citations(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 3: each quotation with its ``[cita: ...]`` is in the cited page or section of the stored text.
    A claimed quotation is blanked, with its marker, so the numbers inside it need no other source."""
    sources = sources_of(run)
    text = live.live()

    def report(code: str, position: int, token: str, message: str) -> None:
        result.findings.append(Finding(3, code, line_of(live.original, position), token[:80], message))

    for m in QUOTED.finditer(text):
        counts["citations"] += 1
        document, locator = split_cita(CITA.fullmatch(m["cita"])[1])
        source = sources.get(document)
        if source is None:
            report("citation_unknown_document", m.start(), m["cita"],
                   f"{document or '(nothing)'!r} is neither a document nor a snapshot of this run")
        elif problem := verify(m["quote"][1:-1], source, locator):
            report(problem[0], m.start(), m["cita"], problem[1])
        else:
            counts["citations_verified"] += 1
        live.blank(m.start(), m.end())
    text = live.live()
    for m in CITA.finditer(text):
        report("citation_without_quote", m.start(), m[0],
               "a [cita: ...] must come right after the quotation it supports, in «...»")
        live.blank(m.start(), m.end())
    text = live.live()
    for m in STRAY_CITA.finditer(text):
        report("citation_malformed", m.start(), m[0],
               "a citation is [cita: <documento>, <lugar>] on one line")
        live.blank(m.start(), m.end())
    text = live.live()
    for m in QUOTE.finditer(text):
        if len(re.findall(r"\w+", m[0])) >= QUOTE_WORDS:
            report("quote_without_citation", m.start(), m[0],
                   "a quotation of five words or more needs its [cita: <documento>, <lugar>]")


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_citations.py tests/test_cite_check.py tests/test_citation_cli.py tests/test_notecheck.py tests/test_check_cli.py
.venv/bin/ruff check -q .
```

Esperado: las 37 pruebas nuevas pasan, las de las tareas 11 y 12 siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "    if len(pages) == 1:"
new = "    if False:"
tests = ["tests/test_citations.py"]
note = "a page is cited in a text that has no pages"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if not 1 <= first <= last <= len(pages):"
new = "if not first <= last:"
tests = ["tests/test_citations.py"]
note = "a page that does not exist is an empty page"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if hashlib.sha256(data).hexdigest() != source.sha256:"
new = "if False:"
tests = ["tests/test_citations.py", "tests/test_citation_cli.py"]
note = "a stored text that changed is trusted"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "pages[first - 1:last]"
new = "pages[first - 1:]"
tests = ["tests/test_citations.py"]
note = "a page citation covers every page after it"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "        position = found.end()"
new = "        position = 0"
tests = ["tests/test_citations.py"]
note = "the pieces of an elided quotation may come in any order"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "    if occurs(pieces, whole):"
new = "    if False:"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation from elsewhere is reported as missing"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "m[1] == own[1] and m[2] != own[2]]"
new = "False]"
tests = ["tests/test_citations.py"]
note = "an item runs to the end of the document"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "limit = min(len(flat), start + SECTION_CHARS)"
new = "limit = len(flat)"
tests = ["tests/test_citations.py"]
note = "a heading's section has no bound"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "len(norm) <= len(wanted) + 15"
new = "len(norm) <= len(wanted) + 1500"
tests = ["tests/test_citations.py"]
note = "any long line that mentions the heading starts a section"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "            counts[\"citations_verified\"] += 1\n        live.blank(m.start(), m.end())"
new = "            counts[\"citations_verified\"] += 1"
tests = ["tests/test_cite_check.py"]
note = "the numbers of a verified quotation need another source"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "len(re.findall(r\"\\w+\", m[0])) >= QUOTE_WORDS"
new = "len(re.findall(r\"\\w+\", m[0])) > QUOTE_WORDS"
tests = ["tests/test_cite_check.py"]
note = "five words is not yet a quotation"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "for m in STRAY_CITA.finditer(text):"
new = "for m in []:"
tests = ["tests/test_cite_check.py"]
note = "an unclosed citation is ignored"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "        if source is None:\n            report(\"citation_unknown_document\""
new = "        if False:\n            report(\"citation_unknown_document\""
tests = ["tests/test_cite_check.py"]
note = "a citation of an unknown document passes"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker\n"
new = "    for comment in []:\n"
tests = ["tests/test_cite_check.py"]
note = "a quotation inside a comment is read"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "    _citations(live, run, result, counts)\n"
new = ""
tests = ["tests/test_cite_check.py", "tests/test_citation_cli.py"]
note = "citations are not checked"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "+ r\"(?!\\w|[.,]\\d)\")"
new = "+ \"\")"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation may end in the middle of a word or of a number"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "r\"(?<![\\w.,-])\" + "
new = ""
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation may start in the middle of a word or of a number"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "MIN_PIECE_WORDS = 3"
new = "MIN_PIECE_WORDS = 1"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "an ellipsis may join words picked out of a text"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if len(pieces) > 1 and short:"
new = "if False:"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a short piece around an ellipsis passes"

[[mutation]]
task = "p3-13"
file = "src/valor/documents.py"
old = "fold_typography(text.replace(\"\\u2014\", \" - \"))"
new = "fold_typography(text)"
tests = ["tests/test_citations.py"]
note = "an em dash without spaces glues the words it separates"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-13
```

Esperado: veinte líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: AttributeError)`: sin la rama del documento desconocido, el código intenta usar `None` como fuente.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/citations.py src/valor/notecheck.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): check-note verifies each quotation in the page or section it cites"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 14: El informe en PDF: `valor render-pdf`

Es la parte de impresión de la spec («PDF report») y de la decisión 0004: el informe, la nota ya comprobada, impresa con WeasyPrint. Esta tarea escribe el maquetador y el comando; la verificación de las páginas (`check-pdf`) es la tarea 15 y lee lo que aquí se deja escrito en el PDF.

Decisiones fuera de la spec:

1. **El resumen es la primera sección «Resumen» de la nota** (con o sin número o negrita en el encabezado: `## 0. Resumen`, `## **Resumen**`), hasta el siguiente encabezado de su nivel o superior; los encabezados dentro de un bloque de tabla no cuentan. Va primero, con la leyenda de las marcas al final, y el informe empieza en una página nueva. La spec dice «páginas 1-2» pero no cómo se reconoce; sin «Resumen» el comando falla con `note_without_summary`, con la nota vacía con `empty_note` y con solo el resumen con `note_without_report`: un error con nombre en vez de una traza. (Una nota vacía ni siquiera llega: `check-note` la rechaza por falta de las tablas obligatorias; el error es del propio maquetador, que se prueba llamándolo directamente.)
2. **Una tabla de 8 columnas o más (etiqueta y siete años) va en páginas apaisadas, a 7 pt; las demás, en vertical a 8 pt.** La spec manda «tablas anchas en páginas apaisadas» sin decir cuánto es ancha; las tablas de diez años del motor son las que no caben en vertical. Los encabezados que cierran un trozo de prosa se van con la tabla ancha que sigue: solos al pie de una página vertical serían su última línea, justo lo que `check-pdf` rechaza.
3. **El presupuesto del motor deja holgura.** Medido con DejaVu Sans, una página apaisada a 7 pt admite 43 líneas de tabla (37 filas, la cabecera, el título y tres notas caben; con 38 filas ya se parte). `report.BLOCK_BUDGET` es 40: tres líneas de margen, que es lo que aguanta que una nota de pie se ajuste a más de una línea. Las pruebas fijan los dos extremos.
4. **Los marcadores son texto invisible del PDF**: `⟦T:<tabla>:start⟧` y `⟦T:<tabla>:end⟧` dentro del envoltorio de cada tabla, `⟦S:summary:start/end⟧` y `⟦S:report:start⟧` alrededor del resumen y del informe. PyMuPDF los lee con `get_text()`; es lo que la decisión 0004 pide («anclas dentro del envoltorio apaisado») y evita comparar bytes: se comparan mapas de páginas.
5. **El hash de la nota viaja en las palabras clave del PDF** (`valor-note-sha256=<hash>`). `check-pdf <report.pdf> <run.json>` no recibe la nota, y la spec quiere que el PDF sea de la nota comprobada; así `check-pdf` compara ese valor con el de `<stem>.check.json` sin tener que abrir el Markdown.
6. **`render-pdf` se niega a imprimir una nota que no ha pasado `check-note`**: `note_not_checked` si falta el resultado, no es de este motor o dice `ok: false`; `note_changed_since_check` si el hash de la nota no es el que se comprobó, y `run_changed_since_check` si el fichero de la corrida no es el contra el que se comprobó (`check.json` guarda su `run_sha256`): una corrida nueva, o una instantánea registrada después, cambian lo que la nota puede citar, y la comprobación ya no vale. La spec dice que el PDF sale de la nota comprobada; aquí se hace cumplir. El maquetador (`render_pdf`) no tiene la puerta, para que las pruebas puedan imprimir cualquier nota y `check-pdf` se pruebe contra PDF de otra nota.
7. **La tipografía va dentro del paquete** (`src/valor/data/fonts/`: DejaVu Sans normal y negrita, con su licencia), porque el número de páginas depende de las métricas de la letra (decisión 0004) y no puede depender de las fuentes de la máquina. WeasyPrint (`>=70,<71`) y `markdown-it-py` pasan a ser dependencias de ejecución; `spikes` queda vacío para no romper el comando de instalación de la fase 1.
8. **WeasyPrint y PyMuPDF se importan al usarlos** (~2 s y ~1 s): `import valor.cli` sigue costando 0,25 s y los comandos que no imprimen no los cargan; una prueba lo fija con un subproceso. Para que `snapshots.py` no los cargue al importarse, su `import pymupdf` baja a `_pdf_text`.
9. **El HTML de la nota no se interpreta**: un `<script>` o una etiqueta suelta en el Markdown sale como texto, y tampoco se dibujan las imágenes ni se decodifican las entidades numéricas (`check-note` ya las rechaza; el maquetador no las hace posibles aunque se le llame con otra nota). Los comentarios (y con ellos los dos de cada ancla `<!--valor:...-->`) se quitan: lo que queda es la cifra.
10. **El PDF no toca la red.** WeasyPrint recibe un `URLFetcher(allowed_protocols=("file",))`: solo lee las fuentes de su hoja de estilos. Una URL en la nota sale como texto y nunca se descarga (una imagen remota sería una cifra que nadie leyó).
11. **WeasyPrint propaga el nombre de página a los hermanos sin nombre**, así que todo el informe va en `div.wide` (`page: wide`) o `div.port` (`page: port`); sin los dos, una tabla apaisada arrastraba el texto siguiente y el pie de la página vertical.
12. **Una palabra más ancha que su columna se parte, pero solo esa celda** (`td.long`, `overflow-wrap: anywhere`): la clave de un override del motor (`us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, 59 caracteres) no tiene dónde cortarse, y sin esto la Ficha de overrides se sale por la derecha y `check-pdf` bloquea la entrega de toda la nota. El arreglo obvio (`anywhere` en todas las celdas) se probó y es peor: deja la anchura mínima de cada columna en un carácter, la maquetación automática las aprieta y parte `2017` en `201` y `7` y los números de registro de la SEC de la tabla de reexpresiones; con la puerta de los números de la Task 15 serían cifras sin dueño en el informe de Apple. Por eso `mark_long_cells` marca solo las celdas con una palabra de 30 caracteres o más (`LONG_WORD`) **sin ninguna cifra**: ni una cifra ni un número de registro (20 caracteres) ni `insufficient_history:9_of_10_years` (34, de la tabla `compare` de Apple, Coca-Cola y Walmart, donde una primera versión de este arreglo partía el `10` en `1` y `0` y `check-pdf` lo veía como una cifra sin dueño). Una palabra larga con cifras en una celda estrecha no se parte y puede salirse de la página: `text_outside_margins`, que bloquea la entrega, que es el lado seguro.

**Files:**
- Create: `src/valor/pdfreport.py`, `src/valor/pdfmap.py`, `src/valor/data/fonts/DejaVuSans.ttf`, `src/valor/data/fonts/DejaVuSans-Bold.ttf`, `src/valor/data/fonts/DejaVu-LICENSE.txt`, `tests/test_pdfreport.py`, `tests/test_render_pdf_cli.py`
- Modify: `pyproject.toml`, `src/valor/runfile.py`, `src/valor/snapshots.py`, `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notecheck.CHECK_FORMAT`, `notecheck.note_hash`; `notes.TABLE_BLOCK`; `marks.LEGEND`; `runfile.load_run`, `check_path`; la corrida (`company`, `ticker`, `as_of`).
- Produces: `valor.pdfreport`: `PdfError(code)`, `render_pdf(text, run) -> bytes`, `url_fetcher()`, `build_html(text, run) -> str`, `split_summary(text) -> (summary, report)`, `pieces`, `columns_of`, las constantes `WIDE_COLUMNS`, `WIDE_TABLE_PT`, `HASH_KEY`, `MARKER`. `valor.pdfmap`: `PageMap(pages, anchors, landscape, fonts_embedded, note_sha256)` con `page_of(kind, name, edge)` y `tables()`, `read_page_map(pdf: bytes)`, `note_hash_of(keywords)`. `runfile.write_bytes`. El comando `valor render-pdf <note.md> <run.json>`: escribe `<note>.pdf` y devuelve `pdf`, `pages`, `landscape_pages`, `tables` (tabla a página de inicio) y `note_sha256`; errores `note_not_checked`, `note_changed_since_check`, `run_changed_since_check`, `empty_note`, `note_without_summary`, `note_without_report`, `run_file`, `io`.

- [ ] **Step 1: Instalar las dependencias nuevas y copiar la tipografía**

Edita `pyproject.toml` (paso 3) antes de instalar. La tipografía es DejaVu Sans 2.37, la del paquete `fonts-dejavu-core` de Debian y Ubuntu.

```bash
mkdir -p src/valor/data/fonts
cp /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf src/valor/data/fonts/
cp /usr/share/doc/fonts-dejavu-core/copyright src/valor/data/fonts/DejaVu-LICENSE.txt
sha256sum src/valor/data/fonts/*
```

Esperado: tres líneas; las de las dos `.ttf` acaban en `b4c632e3…419c` (normal) y `e1d733af…7d23` (negrita). Si la máquina no tiene el paquete, `sudo apt install fonts-dejavu-core`; con otra versión de la letra las pruebas de página pueden dar otro resultado y hay que repetir la medición del presupuesto (prueba `test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`).

- [ ] **Step 2: Escribir las pruebas, que fallan**

Fichero `tests/test_pdfreport.py`:

```python
"""The PDF report: where the summary, the tables and the landscape pages land, and what the file says."""

import pytest

from valor import pdfreport
from valor.notecheck import note_hash
from valor.pdfmap import note_hash_of, read_page_map
from valor.pdfreport import (
    PdfError,
    build_html,
    columns_of,
    pieces,
    render_pdf,
    split_summary,
)
from valor.report import BLOCK_BUDGET, Notes, block_lines, table

RUN = {"company": "Acme Corp", "ticker": "ACM", "as_of": "2026-10-22"}


def block(name, rows, columns=3, notes=0, caption="Cuenta de resultados"):
    """An engine table of ``columns`` columns, ``rows`` rows and ``notes`` footnotes."""
    footnotes = Notes()
    footnotes.items.extend(f"nota {i}: tratada como 0: concepto_a, concepto_b" for i in range(notes))
    header = ["Línea", *(str(2016 + c) for c in range(columns - 1))]
    body = [[f"Línea {r}", *["103,9 % ✓J [1]"] * (columns - 1)] for r in range(rows)]
    return table(name, caption, header, body, footnotes)


def note(*parts, summary="Resumen corto de la empresa."):
    return "# Acme Corp (ACM)\n\n## Resumen\n\n" + summary + "\n\n## Informe\n\n" + "\n\n".join(parts) + "\n"


def prose(n):
    return "\n\n".join(f"Párrafo {i} del informe con algo de texto que ocupa sitio." for i in range(n))


# ---- the note, cut up ------------------------------------------------------------------------


def test_the_summary_is_the_first_section_up_to_the_next_heading_of_its_level():
    text = "# Acme\n\n## 0. Resumen\n\nUno.\n\n### Detalle\n\nDos.\n\n## Ficha\n\nTres.\n"
    summary, report = split_summary(text)
    assert "Dos." in summary and "Detalle" in summary and "Ficha" not in summary
    assert report.startswith("## Ficha") and "Uno." not in report


@pytest.mark.parametrize("heading", ["# Resumen", "## **Resumen**", "### 0. Resumen", "## RESUMEN"])
def test_the_summary_heading_may_be_numbered_bold_or_in_capitals(heading):
    summary, report = split_summary(f"{heading}\n\nUno.\n\n{heading[:2].replace('#', '#')} Otra\n\nDos.\n")
    assert "Uno." in summary and "Dos." not in summary


def test_a_heading_inside_a_table_block_does_not_end_the_summary():
    inside = "<!-- valor-table:t -->\n# no es un encabezado\n<!-- /valor-table:t -->"
    summary, report = split_summary(f"## Resumen\n\nUno.\n\n{inside}\n\nDos.\n\n## Ficha\n\nTres.\n")
    assert "Dos." in summary and report.startswith("## Ficha")


@pytest.mark.parametrize("text, code", [
    ("", "empty_note"), ("   \n\n", "empty_note"),
    ("# Acme\n\nSin resumen.\n", "note_without_summary"),
    ("## Resumen\n\nSolo el resumen.\n", "note_without_report"),
])
def test_a_note_that_cannot_be_a_report_is_an_error_not_a_crash(text, code):
    with pytest.raises(PdfError) as caught:
        build_html(text, RUN)
    assert caught.value.code == code


def test_a_table_block_is_kept_apart_from_the_prose_around_it():
    text = "Antes.\n\n" + block("t", 3) + "\n\nDespués.\n"
    assert [(p.kind, p.name) for p in pieces(text)] == [("prose", ""), ("table", "t"), ("prose", "")]
    assert columns_of(block("t", 3, columns=10)) == 10 and columns_of("sin tabla") == 0


# ---- the HTML ---------------------------------------------------------------------------------


def test_the_html_has_the_summary_then_the_report_with_the_hash_of_the_note():
    text = note(block("t", 3))
    html = build_html(text, RUN)
    assert html.index("section class=\"summary\"") < html.index("<main>")
    assert html.index("⟦S:summary:start⟧") < html.index("Resumen corto") < html.index("⟦S:summary:end⟧")
    assert html.index("⟦S:summary:end⟧") < html.index("⟦S:report:start⟧")
    assert f"valor-note-sha256={note_hash(text)}" in html
    assert "Marcas." in html[:html.index("⟦S:summary:end⟧")]  # the legend is on the summary page


def test_every_table_is_one_wrapper_with_its_markers_inside():
    html = build_html(note(block("t", 3), block("u", 4)), RUN)
    for name in ("t", "u"):
        start, end = html.index(f"⟦T:{name}:start⟧"), html.index(f"⟦T:{name}:end⟧")
        opening = html.rindex('<div class="tbl">', 0, start)
        assert opening < start < end < html.index("</div>", end) and "<table>" in html[start:end]


def test_a_wide_table_and_the_headings_before_it_go_on_a_landscape_run():
    text = note(block("p", 3), "Texto.\n\n### Cuenta\n\n#### Detalle", block("w", 5, columns=10),
                block("n", 5), summary="Resumen.")
    html = build_html(text, RUN)
    run = html.index('<div class="wide">')
    assert html.index("⟦T:p:end⟧") < html.index("Texto.") < run
    assert run < html.index("<h3>Cuenta</h3>") < html.index("<h4>Detalle</h4>") < html.index("⟦T:w:start⟧")
    back = html.index('<div class="port">', html.index("⟦T:w:end⟧"))
    assert back < html.index("⟦T:n:start⟧")


def test_a_wide_table_inside_the_summary_stays_on_the_portrait_page():
    html = build_html(note("Informe.", summary=block("s", 3, columns=10)), RUN)
    assert 'class="wide"' not in html


def test_raw_html_in_a_note_is_text_not_markup():
    html = build_html(note("<script>alert(1)</script> y <b>negrita</b>"), RUN)
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_a_picture_and_an_entity_of_the_note_reach_the_page_as_the_text_that_was_typed():
    html = build_html(note("Ver ![gráfico](http://127.0.0.1:9/c.png) y &#x34;&#x32;,7 % de AT&amp;T."), RUN)
    assert "<img" not in html and "&amp;#x34;&amp;#x32;,7 %" in html and "AT&amp;amp;T" in html
    assert "<a href=" in html  # the picture is a link to nothing that is fetched


def test_the_pdf_takes_nothing_from_the_network():
    from valor.pdfreport import url_fetcher
    for url in ("http://127.0.0.1:9/chart.png", "https://example.com/a.css", "data:image/png;base64,AAAA"):
        with pytest.raises(ValueError):
            url_fetcher().fetch(url)


def test_render_pdf_goes_through_the_fetcher_that_refuses_the_network(monkeypatch):
    from weasyprint.urls import URLFetcher

    seen = []

    class Spy(URLFetcher):
        def fetch(self, url, headers=None):
            seen.append(url)
            return super().fetch(url, headers)

    monkeypatch.setattr(pdfreport, "url_fetcher", lambda: Spy(allowed_protocols=("file",)))
    render_pdf(note("Un texto."), RUN)
    assert seen and all(url.startswith("file:") for url in seen)  # the fonts, and nothing else


def test_anchors_and_comments_of_the_note_are_not_printed_but_their_text_is():
    text = note("Ventas <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> y <!-- nota -->más.")
    html = build_html(text, RUN)
    assert "120,0 M USD ✓" in html and "valor:line" not in html and "nota -->" not in html


def test_a_comment_ends_at_its_first_closing_mark_and_what_follows_is_printed():
    """What ``check-note`` forbids (``comment_nested``): the printer pairs each ``<!--`` with the first
    ``-->``, so a comment that holds an anchor leaves its tail on the page."""
    html = build_html(note("<!-- borrador: <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->; "
                           "ROCE 87,3 % -->"), RUN)
    assert "120,0 M USD ✓" in html and "87,3 %" in html and "borrador" not in html


# ---- the PDF ----------------------------------------------------------------------------------


def test_the_summary_is_page_one_and_the_report_starts_on_a_fresh_page():
    pages = read_page_map(render_pdf(note(block("t", 5)), RUN))
    assert pages.page_of("S", "summary", "start") == 1 == pages.page_of("S", "summary", "end")
    assert pages.page_of("S", "report", "start") == 2 and pages.page_of("T", "t", "start") == 2


def test_a_long_summary_runs_over_to_a_second_page_and_the_report_still_starts_after_it():
    pages = read_page_map(render_pdf(note(block("t", 5), summary=prose(60)), RUN))
    assert pages.page_of("S", "summary", "end") == 2 and pages.page_of("S", "report", "start") == 3


def test_a_ten_year_table_is_on_a_landscape_page_and_the_text_before_it_is_not():
    text = note("Un texto de introducción.", block("w", 6, columns=10))
    pages = read_page_map(render_pdf(text, RUN))
    assert pages.page_of("T", "w", "start") in pages.landscape and 1 not in pages.landscape
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def test_prose_after_a_landscape_table_goes_back_to_a_portrait_page():
    text = note(block("w", 6, columns=10), "Texto final del informe.\n\n" + block("n", 4))
    pages = read_page_map(render_pdf(text, RUN))
    assert pages.page_of("T", "n", "start") not in pages.landscape and pages.pages >= 3


@pytest.mark.parametrize("rows, notes", [(BLOCK_BUDGET - 1 - 2 - 3, 3), (BLOCK_BUDGET - 1 - 2 - 10, 10)])
def test_a_table_at_the_engines_page_budget_fits_one_landscape_page(rows, notes):
    wide = block("w", rows, columns=10, notes=notes)
    assert block_lines(wide) == BLOCK_BUDGET
    pages = read_page_map(render_pdf(note("Texto.", wide), RUN))
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with():
    wide = block("w", 37, columns=10, notes=3)  # 2 + 38 + 3 = 43 lines
    assert block_lines(wide) == 43
    pages = read_page_map(render_pdf(note("Texto.", wide), RUN))
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def test_a_table_that_would_straddle_a_page_moves_whole_to_the_next_one():
    pages = read_page_map(render_pdf(note(block("a", 30), block("b", 30), block("c", 30)), RUN))
    for name in "abc":
        assert pages.page_of("T", name, "start") == pages.page_of("T", name, "end")
    assert [pages.page_of("T", name, "start") for name in "abc"] == [2, 3, 4]


def test_a_word_wider_than_its_column_breaks_instead_of_leaving_the_page():
    """The key of a mapping override is 59 characters without a place to cut it: in a table of seven
    columns it used to push the table out of the right margin."""
    import pymupdf

    key = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    row = ["1", key, "revenue", "2019-2023", "no", "ventas sube",
           "Aumentado tras revisar el contrato marco de servicios con el principal cliente"]
    header = ["Id", "Clave", "Línea", "Periodo", "Semántico", "Efecto", "Justificación"]
    text = note(table("ficha", "Ficha", header, [row], Notes()))
    with pymupdf.open(stream=render_pdf(text, RUN), filetype="pdf") as doc:
        right = max(block[2] for page in doc for block in page.get_text("blocks"))
        assert right <= doc[1].rect.width - 16 * 72 / 25.4 + 1, right  # the right margin of the page, 16 mm
        page = doc[1].get_text()
        assert key in "".join(page.split())  # broken over lines, none of it lost
        assert {"Línea", "Semántico", "Periodo"} <= set(page.split())  # the other cells keep theirs


def test_only_a_cell_with_a_long_word_that_has_no_digit_may_break_it():
    marked = pdfreport.mark_long_cells(
        "<tr><td>us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax</td>"
        "<td>insufficient_history:9_of_10_years</td><td style=\"text-align:right\">103,9 %</td>"
        "<td>una <em>justificación</em> normal</td></tr>")
    assert marked.count('class="long"') == 1 and marked.startswith('<tr><td class="long">us-gaap')


def test_the_pdf_carries_its_note_its_fonts_and_the_same_page_map_every_time():
    text = note(block("t", 5), block("w", 6, columns=10))
    first, second = read_page_map(render_pdf(text, RUN)), read_page_map(render_pdf(text, RUN))
    assert first == second and first.fonts_embedded and first.note_sha256 == note_hash(text)


def test_a_figure_with_a_mark_prints_only_in_the_bundled_font():
    import pymupdf

    doc = pymupdf.open(stream=render_pdf(note(block("t", 2)), RUN), filetype="pdf")
    names = {font[3] for page in doc for font in page.get_fonts()}
    assert all(name.endswith(("ValorSans", "ValorSans-Bold")) for name in names), names
    assert any(name.endswith("+ValorSans") for name in names), names  # the regular face, not only the bold
    assert "✓" in doc[1].get_text()


def test_the_footer_has_the_company_the_date_and_the_page_number():
    import pymupdf

    doc = pymupdf.open(stream=render_pdf(note(block("t", 2)), RUN), filetype="pdf")
    text = doc[0].get_text()
    assert "Acme Corp (ACM)" in text and "2026-10-22" in text and "pág. 1 de 2" in text


# ---- reading a PDF back -----------------------------------------------------------------------


def test_the_hash_is_found_among_other_keywords_and_absent_when_there_is_none():
    assert note_hash_of("informe,valor-note-sha256=abc123 otra") == "abc123"
    assert note_hash_of("informe") is None and note_hash_of("valor-note-sha256=") is None
    assert note_hash_of(None) is None


def test_a_font_that_is_not_embedded_is_seen_as_such():
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "sin fuente propia", fontname="helv")
    assert read_page_map(doc.tobytes()).fonts_embedded is False
    assert read_page_map(doc.tobytes()).pages == 1 and read_page_map(doc.tobytes()).anchors == {}
```

Fichero `tests/test_render_pdf_cli.py`:

```python
"""``valor render-pdf`` on Apple: only a checked note is printed, and the tables land whole."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from run_support import World

import valor
from valor.cli import main
from valor.notecheck import note_hash
from valor.pdfmap import read_page_map
from valor.pdfreport import PdfError, render_pdf

NO_STORE = "no-store"
SUMMARY = ("# Apple (AAPL)\n\n## Resumen\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
           "{{valor-table:summary_figures}}\n\n## Informe\n\n")


def full_note(world: World) -> str:
    """The summary and then every other table of the run, each under its own heading."""
    names = [name for name in world.run["order"] if name != "summary_figures"]
    return SUMMARY + "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in names) + "\n"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}


def prepare(world: World, tmp_path, text=None, *, check=True):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(full_note(world) if text is None else text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    if check:
        assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 0
    return note, run


def render(note, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["render-pdf", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_a_checked_note_is_printed_beside_itself_and_the_output_says_where_the_tables_are(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    code, out = render(note, run, tmp_path, capsys)
    pdf = note.with_suffix(".pdf")
    assert code == 0 and out["pdf"] == str(pdf) and pdf.is_file() and not list(tmp_path.glob("*.tmp"))
    assert out["note_sha256"] == note_hash(note.read_text(encoding="utf-8"))
    assert out["tables"]["summary_figures"] == 1 and out["pages"] >= 5
    assert set(out["tables"]) == set(aapl_world.run["order"]) and out["landscape_pages"]
    assert not (tmp_path / NO_STORE).exists()  # the note, the check and the run are enough


def test_printing_again_removes_the_verdict_on_the_pdf_it_replaces(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    old_verdict = note.with_name(note.stem + ".pdfcheck.json")
    old_verdict.write_text('{"ok": true}', encoding="utf-8")  # what check-pdf left for the first PDF
    assert render(note, run, tmp_path, capsys)[0] == 0
    assert note.with_suffix(".pdf").is_file() and not old_verdict.exists()


def test_no_table_of_apple_is_cut_across_two_pages(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    assert render(note, run, tmp_path, capsys)[0] == 0
    pages = read_page_map(note.with_suffix(".pdf").read_bytes())
    assert pages.tables() and all(pages.page_of("T", name, "start") == pages.page_of("T", name, "end")
                                  for name in pages.tables())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):  # ten years: landscape
        assert pages.page_of("T", name, "start") in pages.landscape


def test_a_note_never_checked_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, check=False)
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_whose_check_failed_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_edited_after_its_check_is_not_printed_even_if_the_edit_is_harmless(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nUna frase más.\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_run_file_made_again_after_the_check_is_not_printed(aapl_world, tmp_path, capsys):
    """A new `report-tables --run` (other data, other date) or a `snapshot` changes the run file; the
    note would be printed with the footer of the new run and the tables of the old one."""
    note, run = prepare(aapl_world, tmp_path)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "run_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_check_result_that_is_not_one_is_the_same_as_none(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    (tmp_path / f"{run.stem}.check.json").write_text("[1, 2]", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"


def test_a_note_without_a_summary_or_without_a_report_is_an_error_not_a_crash(
        aapl_world, tmp_path, capsys):
    table = "{{valor-table:summary_figures}}\n"
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\nSolo texto, sin resumen.\n\n" + table)
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_without_summary"
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\n## Resumen\n\nSolo el resumen.\n\n" + table)
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_without_report"


def test_an_empty_note_never_reaches_the_printer(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, "\n", check=False)
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1  # it lacks the key figures
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"
    with pytest.raises(PdfError) as raised:  # and the printer would refuse it on its own
        render_pdf("\n", aapl_world.run)
    assert raised.value.code == "empty_note"


def test_a_run_file_that_is_not_one_is_an_error(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    run.write_text("{}", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "run_file"


def test_the_heavy_libraries_load_only_when_a_pdf_is_made():
    code = ("import sys, valor.cli; print('weasyprint' in sys.modules, 'pymupdf' in sys.modules)")
    here = {**os.environ, "PYTHONPATH": str(Path(valor.__file__).parents[1])}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=here)
    assert done.stdout.split() == ["False", "False"]
```

- [ ] **Step 3: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfreport.py tests/test_render_pdf_cli.py
```

Esperado: `2 errors` de recogida: `ImportError: cannot import name 'pdfreport' from 'valor'` y `ModuleNotFoundError: No module named 'valor.pdfmap'`.

- [ ] **Step 4: Implementar**

Las dependencias y los datos del paquete:

En `pyproject.toml`, sustituye:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "pymupdf>=1.24"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62"]
```

por:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "markdown-it-py>=3", "pymupdf>=2,<3", "weasyprint>=70,<71"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = []
```

En `pyproject.toml`, sustituye:

```toml
[tool.setuptools.package-data]
valor = ["data/*.toml"]
```

por:

```toml
[tool.setuptools.package-data]
valor = ["data/*.toml", "data/fonts/*"]
```

```bash
.venv/bin/pip install -q -e ".[dev]"
.venv/bin/python -c "import weasyprint, pymupdf, markdown_it; print(weasyprint.__version__)"
```

Esperado: `70.x`.

Fichero `src/valor/pdfreport.py`:

```python
"""The PDF report: the checked note, printed (spec, "PDF report").

``render_pdf(text, run)`` turns the note into HTML with a fixed stylesheet and prints it with
WeasyPrint (decision 0004). What the spec asks of the page is built in, and ``check-pdf`` (tarea 15)
reads it back:

* the first section of the note, «Resumen», is the summary: pages 1-2, followed by a page break, with
  the marks legend at its end; the rest of the report starts on a fresh page;
* every engine table (the block between ``<!-- valor-table:NAME -->`` and its closing comment) is one
  ``div.tbl`` with its caption and footnotes, never broken across pages (``break-inside: avoid``);
  the engine already cut the ones that would not fit a page (``report.BLOCK_BUDGET``);
* a table of ``WIDE_COLUMNS`` columns or more (the ten-year tables) goes on landscape pages, with the
  headings that introduce it;
* an invisible marker ``⟦T:<name>:start⟧`` / ``⟦T:<name>:end⟧`` is written inside each table's wrapper,
  and ``⟦S:summary:start/end⟧`` and ``⟦S:report:start⟧`` around the summary and the report, so
  PyMuPDF can say on which page each begins and ends;
* the hash of the note travels in the PDF's keywords, so ``check-pdf`` can tell the PDF was made from
  the note the check saw.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

from valor import __version__
from valor.marks import LEGEND
from valor.notecheck import note_hash
from valor.notes import TABLE_BLOCK

FONT_DIR = Path(__file__).parent / "data" / "fonts"
WIDE_COLUMNS = 8  # a table with this many columns or more (label + seven years) goes landscape
WIDE_TABLE_PT = 7  # their type size: a landscape page holds 43 lines of it (see report.BLOCK_BUDGET)
LONG_WORD = 30  # a word this long, with no digit in it, may break anywhere: no column can hold it
CELL = re.compile(r"<(t[dh])([^>]*)>(.*?)</\1>")
HASH_KEY = "valor-note-sha256="
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
TRAILING_HEADINGS = re.compile(r"(?:<h[1-6]>.*?</h[1-6]>\s*)+\Z", re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
TABLE_OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->")
TABLE_CLOSE = re.compile(r"<!-- /valor-table:([a-z0-9_]+) -->")


class PdfError(Exception):
    """The note cannot be printed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def marker(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟧</span>'


def css_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def stylesheet(run: dict[str, Any], footer_date: str) -> str:
    left = f"{run['company']}" + (f" ({run['ticker']})" if run.get("ticker") else "")
    return f"""
@font-face {{ font-family: "ValorSans"; src: url("{(FONT_DIR / 'DejaVuSans.ttf').as_uri()}"); }}
@font-face {{ font-family: "ValorSans"; font-weight: bold;
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-left {{ content: {css_string(left)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: 7.5pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: 18mm 16mm 20mm 16mm; }}
@page port {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
h1 {{ font-size: 16pt; margin: 0 0 6pt; }}
h2 {{ font-size: 13pt; margin: 14pt 0 5pt; }}
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: 9.5pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
p {{ margin: 0 0 5pt; orphans: 2; widows: 2; }}
ul, ol {{ margin: 0 0 5pt; padding-left: 14pt; }}
blockquote {{ margin: 0 0 5pt 8pt; padding-left: 8pt; border-left: 1.5pt solid #bbb; color: #333; }}
code {{ font-family: "ValorSans"; background: #f2f2f2; }}
a {{ color: inherit; text-decoration: none; }}
section.summary {{ break-after: page; }}
.legend {{ margin-top: 8pt; font-size: 7pt; line-height: 1.3; color: #444; }}
.anchor {{ font-size: 0.1pt; color: transparent; }}
div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}
main > div.wide {{ page: wide; }}
div.tbl > p:first-of-type {{ font-weight: bold; margin: 0 0 3pt; break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8pt; line-height: 1.2; }}
div.wide table {{ font-size: {WIDE_TABLE_PT}pt; }}
th, td {{ padding: 1pt 2pt; border-bottom: 0.4pt solid #bbb; }}
td.long, th.long {{ overflow-wrap: anywhere; }}
th {{ border-bottom: 0.8pt solid #444; text-align: left; }}
div.tbl ul {{ margin: 3pt 0 0; padding-left: 10pt; font-size: 7pt; line-height: 1.2; color: #333; }}
main > div.port {{ page: port; }}
"""


def _md() -> MarkdownIt:
    """The Markdown of the note: CommonMark with tables, and nothing that shows what ``check-note`` did
    not read. Raw HTML is off; a picture (``![](url)``) is not drawn, because a number painted in it
    would be one nobody read; an entity (``&#x34;``) is not decoded, because it could write a digit
    that the tokenizer did not see. Both come out as the text that was typed."""
    return MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image", "entity"])


def url_fetcher():
    """The PDF reads files (the bundled fonts of its stylesheet) and takes nothing from the network."""
    from weasyprint.urls import URLFetcher

    return URLFetcher(allowed_protocols=("file",))


def prose_html(markdown: str) -> str:
    """A piece of the note as HTML. The comments go, and with them the two that make an anchor, so what
    is left of ``<!--valor:...-->120 M USD ✓<!--/valor-->`` is the text between them."""
    return _md().render(COMMENT.sub("", markdown))


def columns_of(block: str) -> int:
    for line in block.splitlines():
        if line.startswith("|"):
            return len(line.strip().strip("|").split("|"))
    return 0


def mark_long_cells(rendered: str) -> str:
    """A cell that holds a word of ``LONG_WORD`` characters or more and no digit gets ``class="long"``,
    and only in those may a word break anywhere (the stylesheet). A figure never breaks, however narrow
    its column, and neither does a word that has one inside (``insufficient_history:9_of_10_years``, in
    the comparison table): ``check-pdf`` reads the numbers back from the page, and half a number is not
    the number."""
    def mark(match: re.Match[str]) -> str:
        words = html.unescape(re.sub(r"<[^>]*>", "", match[3])).split()
        if any(len(word) >= LONG_WORD and not re.search(r"\d", word) for word in words):
            return f'<{match[1]}{match[2]} class="long">{match[3]}</{match[1]}>'
        return match[0]

    return CELL.sub(mark, rendered)


def table_html(name: str, block: str) -> str:
    inner = "\n".join(block.splitlines()[1:-1])
    return (f'<div class="tbl">{marker("T", name, "start")}'
            f'{mark_long_cells(_md().render(inner))}{marker("T", name, "end")}</div>')


@dataclass(frozen=True)
class Piece:
    kind: str  # "prose" | "table"
    text: str  # the Markdown, or the table block
    name: str = ""


def pieces(text: str) -> list[Piece]:
    out, last = [], 0
    for m in TABLE_BLOCK.finditer(text):
        if text[last:m.start()].strip():
            out.append(Piece("prose", text[last:m.start()]))
        out.append(Piece("table", m[0], m[1]))
        last = m.end()
    if text[last:].strip():
        out.append(Piece("prose", text[last:]))
    return out


def body_html(text: str, *, allow_wide: bool, lead: str = "") -> str:
    """The pieces of a part of the note as HTML, in runs: a run of wide tables (and the headings that
    introduce them) is one ``div.wide``, on landscape pages, and everything else one ``div.port``.
    The headings that end a prose piece go with a wide table that follows: left alone at the foot
    of a portrait page they would be its last line. ``lead`` (the marker where the report starts) goes
    inside the first run: outside it, it would be a page of its own."""
    parts = pieces(text)
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text)
            if allow_wide and nxt and nxt.kind == "table" and columns_of(nxt.text) >= WIDE_COLUMNS:
                tail = TRAILING_HEADINGS.search(rendered)
                if tail:
                    chunks += [("port", rendered[:tail.start()]), ("wide", tail[0])]
                    continue
            chunks.append(("port", rendered))
        else:
            wide = allow_wide and columns_of(piece.text) >= WIDE_COLUMNS
            chunks.append(("wide" if wide else "port", table_html(piece.name, piece.text)))
    runs: list[list[Any]] = []
    for orientation, chunk in chunks:
        if runs and runs[-1][0] == orientation:
            runs[-1][1] += chunk
        elif chunk.strip():
            runs.append([orientation, chunk])
    if not allow_wide:
        return lead + "".join(chunk for _, chunk in runs)
    if not runs:
        runs.append(["port", ""])
    runs[0][1] = lead + runs[0][1]
    return "".join(f'<div class="{orientation}">{chunk}</div>' for orientation, chunk in runs)


def title_of(line: str) -> str:
    return re.sub(r"^[\d.\s)-]+", "", re.sub(r"[*_`]", "", line)).strip().casefold()


def split_summary(text: str) -> tuple[str, str]:
    """``(summary, report)``: the note up to the end of its «Resumen» section, and the rest. The
    headings inside a table block are not headings of the note."""
    lines = text.split("\n")
    inside, start, level, end = False, None, 0, len(lines)
    for i, line in enumerate(lines):
        if TABLE_OPEN.match(line):
            inside = True
        elif TABLE_CLOSE.match(line):
            inside = False
        elif not inside and (m := HEADING.match(line)):
            if start is None:
                if title_of(m[2]) == "resumen":
                    start, level = i, len(m[1])
            elif len(m[1]) <= level:
                end = i
                break
    if start is None:
        raise PdfError("note_without_summary", "the note has no «Resumen» section: its first section "
                       "is the summary, pages 1-2 of the report")
    return "\n".join(lines[:end]), "\n".join(lines[end:])


def legend_html() -> str:
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>Marcas.</b> {items}</div>'


def build_html(text: str, run: dict[str, Any]) -> str:
    if not text.strip():
        raise PdfError("empty_note", "the note is empty")
    summary, report = split_summary(text)
    if not report.strip():
        raise PdfError("note_without_report", "the note is only its «Resumen»: the report starts after it")
    title = f"{run['company']} ({run['ticker']}) {run['as_of']}" if run.get("ticker") else \
        f"{run['company']} {run['as_of']}"
    css = stylesheet(run, f"datos a {run['as_of']}")
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<meta name="keywords" content="{HASH_KEY}{note_hash(text)}">'
            f'<meta name="generator" content="valor {__version__}"><style>{css}</style></head><body>'
            f'<section class="summary">{marker("S", "summary", "start")}'
            f'{body_html(summary, allow_wide=False)}{legend_html()}{marker("S", "summary", "end")}</section>'
            f'<main>{body_html(report, allow_wide=True, lead=marker("S", "report", "start"))}</main>'
            "</body></html>")


def render_pdf(text: str, run: dict[str, Any]) -> bytes:
    """The PDF of ``text`` (LF line ends). No gate here: ``render-pdf`` refuses a note that has not
    passed ``check-note``; this function only prints, so a test can print a note that was changed."""
    from weasyprint import HTML  # two seconds to load: only this command needs it
    from weasyprint.text.fonts import FontConfiguration

    return HTML(string=build_html(text, run), base_url=str(FONT_DIR), url_fetcher=url_fetcher()).write_pdf(
        font_config=FontConfiguration())
```

Fichero `src/valor/pdfmap.py`:

```python
"""What a printed report says about itself: its pages, where each marker landed, its fonts, its note.

``pdfreport`` writes invisible markers into the PDF (``⟦T:<table>:start⟧``, ``⟦S:summary:end⟧``...) and
the hash of the note into its keywords; this module reads them back with PyMuPDF. ``check-pdf`` builds
its verdict on it and the tests of the renderer use it to see where things landed. Pure reading: no
rule about what is right lives here.
"""

from __future__ import annotations

from dataclasses import dataclass

from valor.pdfreport import HASH_KEY, MARKER


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape: tuple[int, ...]
    fonts_embedded: bool
    note_sha256: str | None

    def page_of(self, kind: str, name: str, edge: str) -> int | None:
        return self.anchors.get((kind, name, edge))

    def tables(self) -> list[str]:
        """The tables that have a start marker, in order of the page they start on."""
        starts = [(page, name) for (kind, name, edge), page in self.anchors.items()
                  if kind == "T" and edge == "start"]
        return [name for _, name in sorted(starts)]


def note_hash_of(keywords: str | None) -> str | None:
    for word in (keywords or "").replace(",", " ").split():
        if word.startswith(HASH_KEY):
            return word[len(HASH_KEY):] or None
    return None


def read_page_map(pdf: bytes) -> PageMap:
    import pymupdf  # a second to load: only the commands that read a PDF need it

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        anchors: dict[tuple[str, str, str], int] = {}
        landscape: list[int] = []
        embedded = True
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
            if page.rect.width > page.rect.height:
                landscape.append(number)
            for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
                if font[0] == 0 or not font[1] or font[1] == "n/a":
                    embedded = False
        meta = doc.metadata or {}
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")))
```

En `src/valor/runfile.py`, sustituye:

```python

def write_json(path: Path, payload: object) -> None:
```

por:

```python

def write_bytes(path: Path, data: bytes) -> None:
    """Whole or not at all, for a file that is not text (the PDF)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_json(path: Path, payload: object) -> None:
```

En `src/valor/snapshots.py`, sustituye:

```python
from urllib.parse import urlsplit

import pymupdf
```

por:

```python
from urllib.parse import urlsplit
```

En `src/valor/snapshots.py`, sustituye:

```python
def _pdf_text(raw: bytes) -> Extracted:
    try:
```

por:

```python
def _pdf_text(raw: bytes) -> Extracted:
    import pymupdf  # a second to load: only a PDF needs it, not every command

    try:
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.notecheck import check_note
from valor.notes import RenderError, render_note
```

por:

```python
from valor.normalise import NormaliseError
from valor.notecheck import CHECK_FORMAT, check_note, note_hash
from valor.notes import RenderError, render_note
```

En `src/valor/cli.py`, sustituye:

```python
)
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
```

por:

```python
)
from valor.pdfmap import read_page_map
from valor.pdfreport import PdfError, render_pdf
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
```

En `src/valor/cli.py`, sustituye:

```python
    snapshots_of,
    write_json,
```

por:

```python
    snapshots_of,
    write_bytes,
    write_json,
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def _checked(run_path: Path, text: str) -> None:
    """The gate of the PDF: the note in hand is the one ``check-note`` passed."""
    saved = check_path(run_path)
    try:
        result = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        result = None
    if not isinstance(result, dict) or result.get("format") != CHECK_FORMAT:
        raise CliError("note_not_checked", f"{saved} is missing or is not a check result: run "
                       "`valor check-note <note> <run>` first")
    if not result.get("ok"):
        raise CliError("note_not_checked", f"the last check-note of this run failed ({saved}): fix the "
                       "note, run check-note again and print only when it passes")
    if result.get("note_sha256") != note_hash(text):
        raise CliError("note_changed_since_check", "the note is not the one check-note passed (its hash "
                       "differs): run check-note again before printing")
    if result.get("run_sha256") != sha256_file(run_path):
        raise CliError("run_changed_since_check", "the run file is not the one check-note checked the "
                       "note against (its hash differs, as after a new `report-tables --run` or a "
                       "`snapshot`): run check-note again before printing")


def cmd_render_pdf(config: Config, args: argparse.Namespace) -> None:
    """Print the note as a PDF beside it, only if it is the one ``check-note`` passed. The result
    says where the tables landed, so the skill can look at the pages; ``check-pdf`` decides."""
    note, run_path = Path(args.note), Path(args.run)
    run = load_run(run_path)
    text = _read_text(note, "the note")
    _checked(run_path, text)
    try:
        pdf = render_pdf(text, run)
    except PdfError as exc:
        raise CliError(exc.code, str(exc)) from exc
    target = note.with_suffix(".pdf")
    write_bytes(target, pdf)
    target.with_name(target.stem + ".pdfcheck.json").unlink(missing_ok=True)  # it judged the old PDF
    pages = read_page_map(pdf)
    _emit({"pdf": str(target), "pages": pages.pages, "landscape_pages": list(pages.landscape),
           "tables": {name: pages.page_of("T", name, "start") for name in pages.tables()},
           "note_sha256": pages.note_sha256})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("render-pdf", help="print the checked note as the PDF report")
    s.add_argument("note", help="the note, as check-note passed it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

- [ ] **Step 5: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfreport.py tests/test_render_pdf_cli.py tests/test_snapshots.py
.venv/bin/ruff check -q .
```

Esperado: las 48 pruebas nuevas pasan (con un aviso de WeasyPrint sobre `HarfBuzz-Subset`, que es de la instalación y no afecta al resultado), las de `snapshots` siguen pasando y `ruff` sin salida.

- [ ] **Step 6: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "WIDE_COLUMNS = 8"
new = "WIDE_COLUMNS = 99"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a ten-year table is printed in portrait"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}"
new = "div.tbl {{ margin: 0 0 8pt; }}"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a table may be cut across two pages"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "elif not inside and (m := HEADING.match(line)):"
new = "elif (m := HEADING.match(line)):"
tests = ["tests/test_pdfreport.py"]
note = "a heading inside a table block ends the summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "elif len(m[1]) <= level:"
new = "elif len(m[1]) < level:"
tests = ["tests/test_pdfreport.py"]
note = "the summary runs through the next section of its own level"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "{\"html\": False}"
new = "{\"html\": True}"
tests = ["tests/test_pdfreport.py"]
note = "raw HTML of the note reaches the page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "chunks += [(\"port\", rendered[:tail.start()]), (\"wide\", tail[0])]"
new = "chunks += [(\"port\", rendered)]"
tests = ["tests/test_pdfreport.py"]
note = "a heading is left at the foot of a portrait page, away from its landscape table"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "runs[0][1] = lead + runs[0][1]"
new = "pass"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the marker of the start of the report is lost"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "if not report.strip():"
new = "if False:"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a note that is only its summary is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "    if not text.strip():\n        raise PdfError(\"empty_note\""
new = "    if False:\n        raise PdfError(\"empty_note\""
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "an empty note is reported as having no summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "content=\"{HASH_KEY}{note_hash(text)}\""
new = "content=\"{HASH_KEY}{note_hash(report)}\""
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the PDF carries the hash of a part of the note"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "{legend_html()}{marker(\"S\", \"summary\", \"end\")}"
new = "{marker(\"S\", \"summary\", \"end\")}{legend_html()}"
tests = ["tests/test_pdfreport.py"]
note = "the legend of the marks is outside the summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "(FONT_DIR / 'DejaVuSans.ttf').as_uri()"
new = "(FONT_DIR / 'Missing.ttf').as_uri()"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the page falls back to a font of the machine"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "WIDE_TABLE_PT = 7"
new = "WIDE_TABLE_PT = 9"
tests = ["tests/test_pdfreport.py"]
note = "a wide table at the budget no longer fits one page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "main > div.wide {{ page: wide; }}"
new = "main > div.wide {{ page: auto; }}"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "wide tables stay on portrait pages"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "if page.rect.width > page.rect.height:"
new = "if False:"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "no page is ever landscape"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "if font[0] == 0 or not font[1] or font[1] == \"n/a\":"
new = "if False:"
tests = ["tests/test_pdfreport.py"]
note = "a font that is not embedded is not noticed"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "(keywords or \"\").replace(\",\", \" \").split()"
new = "(keywords or \"\").split()"
tests = ["tests/test_pdfreport.py"]
note = "a hash after a comma is not found"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "if result.get(\"note_sha256\") != note_hash(text):"
new = "if False:"
tests = ["tests/test_render_pdf_cli.py"]
note = "a note edited after its check is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "    if not result.get(\"ok\"):\n        raise CliError(\"note_not_checked\""
new = "    if False:\n        raise CliError(\"note_not_checked\""
tests = ["tests/test_render_pdf_cli.py"]
note = "a note whose check failed is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "target = note.with_suffix(\".pdf\")"
new = "target = note.with_name(\"report.pdf\")"
tests = ["tests/test_render_pdf_cli.py"]
note = "the PDF is not beside the note under its name"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "if result.get(\"run_sha256\") != sha256_file(run_path):"
new = "if False:"
tests = ["tests/test_render_pdf_cli.py"]
note = "a note is printed against a run file made after its check"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ".enable(\"table\").disable([\"image\", \"entity\"])"
new = ".enable(\"table\").disable([\"entity\"])"
tests = ["tests/test_pdfreport.py"]
note = "a picture of the note is drawn in the PDF"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ".enable(\"table\").disable([\"image\", \"entity\"])"
new = ".enable(\"table\").disable([\"image\"])"
tests = ["tests/test_pdfreport.py"]
note = "a numeric entity of the note is decoded in the PDF"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "URLFetcher(allowed_protocols=(\"file\",))"
new = "URLFetcher()"
tests = ["tests/test_pdfreport.py"]
note = "the PDF may fetch from the network"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ", url_fetcher=url_fetcher()"
new = ""
tests = ["tests/test_pdfreport.py"]
note = "the PDF is made with the default fetcher"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "td.long, th.long {{ overflow-wrap: anywhere; }}"
new = ""
tests = ["tests/test_pdfreport.py"]
note = "a word wider than its column leaves the page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "LONG_WORD = 30"
new = "LONG_WORD = 99"
tests = ["tests/test_pdfreport.py"]
note = "the key of an override is not long enough to be allowed to break"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "        if any(len(word) >= LONG_WORD and not re.search(r\"\\d\", word) for word in words):\n"
new = "        if True:\n"
tests = ["tests/test_pdfreport.py"]
note = "every cell may break its words, the figures of the narrow ones too"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "    target.with_name(target.stem + \".pdfcheck.json\").unlink(missing_ok=True)  # it judged the old PDF\n"
new = ""
tests = ["tests/test_render_pdf_cli.py"]
note = "the verdict on a PDF outlives the PDF it judged"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-14
```

Esperado: veintinueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: URLError)`: la que deja al PDF pedir recursos a la red: la prueba pone una imagen en `http://127.0.0.1:9/…`, donde no escucha nadie, y la petición que el mutante deja pasar lanza `URLError`; es la prueba de que lo intentó. Tardan unos cuatro minutos: cada una imprime varios PDF.

- [ ] **Step 7: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add pyproject.toml src/valor tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): render-pdf prints the checked note with WeasyPrint and DejaVu Sans"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 15: `valor check-pdf`: el PDF visto rechazar lo que la spec enumera

Es la verificación determinista del PDF (spec, «PDF report», `valor check-pdf`) y los cuatro fallos sembrados de la sección de pruebas: una tabla a caballo entre dos páginas, un resumen una línea más largo que dos páginas, una tabla de diez años en vertical y un PDF de una nota con otro hash. Cada uno se rechaza y la versión arreglada pasa.

Decisiones fuera de la spec:

1. **Reglas y códigos.** La spec enumera las comprobaciones; aquí cada una tiene un código estable que el skill puede ramificar: `note_not_checked`, `pdf_without_note_hash`, `note_hash_differs`, `run_changed_since_check`, `summary_missing`, `summary_not_first_page`, `summary_too_long`, `report_missing`, `report_not_on_fresh_page`, `legend_missing`, `table_split`, `table_anchor_missing`, `wide_table_in_portrait`, `fonts_not_embedded`, `text_outside_margins`, `blank_page`, `heading_ends_page`, `footer_wrong`. Un marcador que falta es un hallazgo, no una excepción (la decisión 0004 avisaba de `KeyError` y `ValueError`). `run_changed_since_check` es el de la corrida: el hash de `<stem>.json` tal como está ahora tiene que ser el que `check-note` guardó (`run_sha256`); si se volvió a escribir la corrida o se registró una instantánea después de comprobar la nota, el PDF puede citar lo que la comprobación no vio.
2. **`wide_table_in_portrait` usa el texto de la tabla en la corrida.** WeasyPrint no desborda una tabla de diez años en vertical: la comprime y parte las celdas en dos líneas, y el resultado cabe en la página. No hay un desbordamiento que medir; lo que sí se sabe es cuántas columnas tiene la tabla, porque `run.tables` guarda su texto. Por eso `check-pdf` recibe la corrida, y por eso la regla es: una tabla de 8 columnas o más (`WIDE_COLUMNS`, importado por nombre en el comprobador, de modo que un renderizador que lo cambie no engaña a quien lo vigila) debe empezar en una página apaisada.
3. **El pie se comprueba.** La spec pide compañía, fecha y número de página en el pie; `footer_wrong` dice qué página no lo cumple. El pie se reconoce por su tamaño (7,5 pt, que ningún otro texto del informe usa) y por estar en el margen inferior.
4. **Un encabezado es una línea en negrita de 9,5 pt o más** (`HEADING_PT`, el h4); los pies de tabla y los títulos de tabla (9 pt) no lo son. El «último renglón» de la página es el de más abajo, sin contar el pie ni los marcadores.
5. **Los márgenes se miden contra los del propio CSS** (`MARGIN_MM`, compartidos con el renderizador) con una tolerancia de 1 pt. El cuerpo del documento tiene 6 pt de margen propio dentro de la página: un desbordamiento real pasa de esa tolerancia de sobra.
6. **El resultado se guarda siempre** en `<informe>.pdfcheck.json` (con el mapa de tablas a páginas, las páginas apaisadas, el resumen, el hash) y el código de salida es 1 si hay algún hallazgo, como `check-note`. La spec dice `<report>.pdfcheck.json`; se toma el nombre del PDF sin la extensión, igual que `<stem>.check.json`.
7. **Un fichero que no es un PDF** (o uno que PyMuPDF no puede abrir) es el error `pdf_unreadable`; uno que falta, `io`. Un PDF recortado que PyMuPDF logra reparar se juzga como cualquier otro, y falla por lo que le falte.
8. **El resultado del `check-note` de la corrida es parte de la entrada.** Si `<stem>.check.json` no existe o dice `ok: false`, es `note_not_checked` en el propio informe de `check-pdf`, no un error aparte: el skill recibe una sola lista de lo que impide entregar.
9. **La segunda puerta: los números de la página.** `check-note` y la impresora leen la nota por separado (uno con sus expresiones regulares, la otra con Markdown), y cada vez que se ha encontrado un hueco ha sido una diferencia entre las dos lecturas: un comentario que abre antes de un ancla, una entidad, una imagen. `check-pdf` ya no se fía de que no haya más: lee el texto del PDF, lo separa en números con el mismo tokenizador que `check-note` y exige que **cada número que la página imprime, tantas veces como lo imprime, esté en `printed_numbers`** del `check.json` (`pdf_number_unowned`, con la página). `printed_numbers` lo calcula `check-note` **a partir de la nota y de la corrida, nunca del PDF**: los números de la nota sin los comentarios que él mismo da por ocultos y sin las etiquetas de ancla y de tabla, con los escapes de Markdown deshechos y contados por sus dígitos (el signo puede salir de la página pegado a la palabra o separado de ella). No cuenta el pie. Cubre los números del motor (tablas y anclas, que están en la nota), los de las referencias, los de la plantilla, los de dentro de una cita verificada y los de un marcador externo, porque todos están escritos en la nota. Un `check.json` sin ese campo (de un `check-note` anterior) es `note_not_checked`. Además, `pdf_image_found` si alguna página lleva una imagen: sus cifras no se leen del texto.
10. **Residuos conocidos de esa puerta, todos del lado seguro (fallan, no pasan).** Una lista ordenada que numera todos sus elementos con `1.` se imprime como 1., 2., 3.: la página tiene números que la nota no escribió y `check-pdf` lo dice (hay que numerar la lista). Una celda tan estrecha que parta una cifra a medias (`overflow-wrap: anywhere`) da una cifra sin dueño. Y un hueco que no es de esta puerta: ni `check-note` ni `check-pdf` pueden saber si la nota usa bien un número que sí está en ella (eso es la regla de la fuente, de `check-note`).
11. **`check_pdf` exige el hash de la corrida y `check-pdf` guarda el hash del PDF.** Quien use `check_pdf` como biblioteca sin pasar `run_sha256` fallaba abierto; ahora es obligatorio. `pdf_sha256` en el `.pdfcheck.json` dice de qué PDF es el veredicto, y `render-pdf` borra el veredicto anterior al imprimir (Task 14), de modo que un `.pdfcheck.json` que sobrevive es siempre de un PDF que existe.

**Files:**
- Create: `src/valor/pdfcheck.py`, `tests/test_pdfcheck.py`, `tests/test_check_pdf_cli.py`
- Modify: `src/valor/pdfreport.py` (constantes compartidas), `src/valor/pdfmap.py` (`Line`, `read_lines`), `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notecheck.printed_numbers` (en las pruebas) y el campo `printed_numbers` del `check.json`; `tokens.numeric_tokens`; `pdfmap.read_page_map`, `PageMap`; `pdfreport.WIDE_COLUMNS`, `columns_of`, `FOOTER_PT`, `HEADING_PT`, `LEGEND_TITLE`, `MARGIN_MM`; `runfile.load_run`, `check_path`, `write_json`.
- Produces: `valor.pdfmap.Line(page, x0, y0, x1, y1, size, bold, text)` y `read_lines(pdf) -> (sizes, lines)`. `valor.pdfcheck`: `CHECK_FORMAT = "valor-pdfcheck/1"`, `SUMMARY_PAGES = 2`, `PdfCheckError(code)`, `PdfFinding(code, message, page, table)` con `as_json()`, `PdfCheck` (`findings`, `ok`, `pages`, `landscape_pages`, `summary_pages`, `report_start`, `tables`, `fonts_embedded`, `note_sha256`, `pdf_sha256`, `as_json()`), `check_pdf(pdf: bytes, check: dict | None, run: dict, run_sha256: str) -> PdfCheck` (el comando pasa el hash de la corrida; es obligatorio), y `PdfCheck.pdf_sha256`. `pdfmap.PageMap` gana `images` (las páginas con una imagen). El comando `valor check-pdf <report.pdf> <run.json>`: guarda `<report stem>.pdfcheck.json`, imprime el mismo JSON con `check` (la ruta) y sale con 1 y `error: pdf_check_failed` (más `findings`) si hay algún hallazgo; `pdf_unreadable`, `io` y `run_file` son errores sin resultado guardado.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_pdfcheck.py`:

```python
"""``check-pdf`` seen to reject: each failure of the spec made on purpose, and the fixed version passing."""

import pymupdf
import pytest
from markdown_it import MarkdownIt
from test_notecheck import TABLE
from test_notecheck import run as engine_run
from test_pdfreport import RUN, block, note

from valor import notecheck, pdfreport
from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.pdfcheck import CHECK_FORMAT as PDF_CHECK_FORMAT
from valor.pdfcheck import check_pdf
from valor.pdfmap import read_lines
from valor.pdfreport import FONT_DIR as FONTS
from valor.pdfreport import render_pdf
from valor.report import Notes, table

RUN_SHA = "a" * 64


def passed(text):
    """What ``check.json`` says of a note that passed ``check-note``: the hash of the note and of the
    run, and the numbers that the note prints (counted the way ``check-note`` counts them)."""
    return {"format": CHECK_FORMAT, "ok": True, "note_sha256": note_hash(text), "run_sha256": RUN_SHA,
            "printed_numbers": printed_numbers(text), "findings": []}


def judge(pdf, check, run):
    """``check_pdf`` against the run file whose hash ``passed`` carries."""
    return check_pdf(pdf, check, run, RUN_SHA)


def verdict(text, *, printed=None, check="passed"):
    """check-pdf on the PDF of ``printed`` (the note itself unless said otherwise), against the check
    of ``text``. Returns the codes found and the whole result."""
    pdf = render_pdf(text if printed is None else printed, RUN)
    result = judge(pdf, passed(text) if check == "passed" else check, RUN)
    return [f.code for f in result.findings], result


def codes_of(pdf, text="x"):
    return [f.code for f in judge(pdf, passed(text), RUN).findings]


GOOD = note(block("a", 5), block("w", 6, columns=10), block("b", 5), "Texto final.")


def test_a_report_made_from_the_checked_note_passes_and_the_result_says_where_everything_is():
    codes, result = verdict(GOOD)
    assert codes == [] and result.ok and result.as_json()["format"] == PDF_CHECK_FORMAT
    assert result.summary_pages == [1, 1] and result.report_start == 2
    assert set(result.tables) == {"a", "w", "b"} and all(a == b for a, b in result.tables.values())
    assert result.fonts_embedded and result.note_sha256 == note_hash(GOOD)
    assert result.tables["w"][0] in result.landscape_pages and result.pages >= 3


# ---- the failures of the spec's list ----------------------------------------------------------


@pytest.fixture
def tables_may_split(monkeypatch):
    plain = pdfreport.stylesheet
    monkeypatch.setattr(pdfreport, "stylesheet",
                        lambda run, date: plain(run, date).replace("break-inside: avoid; margin", "margin"))


def test_a_table_that_straddles_a_page_break_is_found_and_the_fixed_version_passes(tables_may_split,
                                                                                    monkeypatch):
    text = note(block("a", 30), block("b", 30), block("c", 30))
    codes, result = verdict(text)
    # the header of a table that goes on to the next page is repeated there, and its years are printed twice
    assert codes == ["table_split", "pdf_number_unowned", "pdf_number_unowned"]
    finding = result.findings[0]
    assert finding.table == "b" and result.tables["b"][0] != result.tables["b"][1]
    monkeypatch.undo()  # the stylesheet of the engine: the tables move whole
    assert verdict(text)[0] == []


def longest_summary_that_fits(low=5, high=300):
    """The most one-line paragraphs a summary can have and still end on page 2, by search."""
    def fits(n):
        return verdict(note("Informe.", summary="\n\n".join(f"Línea {i} del resumen." for i in range(n))))[1]
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle).summary_pages[1] <= 2 else (low, middle)
    return low


def test_a_summary_one_line_too_long_is_found_and_one_line_shorter_passes():
    n = longest_summary_that_fits()
    def with_lines(count):
        return note("Informe.", summary="\n\n".join(f"Línea {i} del resumen." for i in range(count)))
    assert verdict(with_lines(n))[0] == []
    codes, result = verdict(with_lines(n + 1))
    assert codes == ["summary_too_long"] and result.summary_pages == [1, 3]
    assert result.report_start == 4 and result.findings[0].page == 3


def test_a_ten_year_table_printed_in_portrait_is_found_and_in_landscape_passes(monkeypatch):
    wide = block("w", 12, columns=11)
    text, run = note(wide), {**RUN, "tables": {"w": wide}}
    assert judge(render_pdf(text, run), passed(text), run).ok
    monkeypatch.setattr(pdfreport, "WIDE_COLUMNS", 99)  # the renderer forgets that it is wide
    result = judge(render_pdf(text, run), passed(text), run)
    (finding,) = [f for f in result.findings if f.code == "wide_table_in_portrait"]
    assert finding.table == "w" and finding.page == result.tables["w"][0] not in result.landscape_pages


@pytest.mark.parametrize("columns, flagged", [(8, True), (7, False)])
def test_a_table_is_wide_from_eight_columns_on(monkeypatch, columns, flagged):
    table = block("t", 6, columns=columns)
    text, run = note(table), {**RUN, "tables": {"t": table}}
    monkeypatch.setattr(pdfreport, "WIDE_COLUMNS", 99)
    codes = [f.code for f in judge(render_pdf(text, run), passed(text), run).findings]
    assert ("wide_table_in_portrait" in codes) is flagged


def test_a_check_made_against_another_run_file_is_found():
    pdf = render_pdf(GOOD, RUN)
    assert check_pdf(pdf, passed(GOOD), RUN, RUN_SHA).ok
    assert [f.code for f in check_pdf(pdf, passed(GOOD), RUN, "b" * 64).findings] \
        == ["run_changed_since_check"]
    unsaid = {key: value for key, value in passed(GOOD).items() if key != "run_sha256"}
    assert [f.code for f in check_pdf(pdf, unsaid, RUN, RUN_SHA).findings] \
        == ["run_changed_since_check"]  # a check that does not say which run it saw
    with pytest.raises(TypeError):  # the hash of the run is not optional: nothing fails open
        check_pdf(pdf, passed(GOOD), RUN)


def test_a_pdf_made_from_another_note_than_the_checked_one_is_found():
    other = GOOD.replace("Texto final.", "Texto final, cambiado.")
    codes, result = verdict(GOOD, printed=other)
    assert codes == ["note_hash_differs"] and result.note_sha256 == note_hash(other)
    assert verdict(GOOD)[0] == []


# ---- the second door: the numbers of the page ---------------------------------------------------

PROSE = """Un párrafo con **FY2023**, _p. 7_ y `10-K`, y una nota [3]. Ver https://example.com/a/12345 y el
[enlace](https://example.com/p/678).

> Una cita: nada de 99.

- Primero: 2024.
- Segundo: 15 de marzo.

1. Uno
2. Dos
3. Tres

### 3. Riesgos

| Autor | Línea |
| --- | --- |
| Equipo | un margen de -45 % y 3\\.5 |
"""


def test_ordinary_markdown_is_not_a_false_positive():
    assert verdict(note(PROSE))[0] == []


def test_a_number_printed_more_often_than_the_check_counted_it_is_found_once_per_number():
    text = note("Margen 45 % y de nuevo 45 %; también 77 y 77 y 77.")
    assert verdict(text)[0] == []
    short = {**passed(text), "printed_numbers": {"45": 1, "77": 3}}
    codes, result = verdict(text, check=short)
    assert codes == ["pdf_number_unowned"] and "'45'" in result.findings[0].message
    assert result.findings[0].page == 2  # the report starts on a fresh page
    none = {**passed(text), "printed_numbers": {}}
    assert verdict(text, check=none)[0] == ["pdf_number_unowned"] * 2
    # the sign is not part of the key: a minus comes out of the page glued to a word or apart from it
    signed = note("Margen -45 % y 45 %.")
    assert verdict(signed, check={**passed(signed), "printed_numbers": {"45": 2}})[0] == []


def test_the_footer_and_the_legend_are_not_numbers_of_the_note():
    codes, result = verdict(note("Sin ninguna cifra."))
    assert codes == [] and result.ok


def test_a_check_that_does_not_count_the_printed_numbers_is_not_a_check():
    old = {key: value for key, value in passed(GOOD).items() if key != "printed_numbers"}
    assert verdict(GOOD, check=old)[0] == ["note_not_checked"]
    assert verdict(GOOD, check={**old, "printed_numbers": []})[0] == ["note_not_checked"]


ENGINE = {**engine_run(), "company": "Acme Corp", "ticker": "ACM"}


def engine_note(source):
    """A note as the engine leaves it: the references resolved into anchors, the tables pasted in."""
    return render_note(note(source), ENGINE).text


def blind(monkeypatch):
    """``check-note`` blind to nested comments and to hidden markup, and a renderer that decodes
    entities and draws pictures: the two readings of the note as far apart as they can be."""
    monkeypatch.setattr(notecheck, "_nested_comments", lambda text, result: None)
    monkeypatch.setattr(notecheck, "_hidden_markup", lambda live, result: None)
    monkeypatch.setattr(pdfreport, "_md", lambda: MarkdownIt("commonmark", {"html": False}).enable("table"))


def whole_chain(text):
    """What ``check-note`` says of ``text`` and what ``check-pdf`` says of its PDF, given that answer."""
    checked = check_note(text, ENGINE)
    result = judge(render_pdf(text, ENGINE), {**checked.as_dict(), "run_sha256": RUN_SHA}, ENGINE)
    return checked, result


def unowned_by(result):
    """The numbers that the findings of ``pdf_number_unowned`` name, and nothing else found."""
    assert {f.code for f in result.findings} == {"pdf_number_unowned"}
    return sorted(f.message.split("'")[1] for f in result.findings)


MISREAD = [
    # (what the author writes, what an honest check-note says of it, what the PDF prints that nobody read)
    ("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", {"comment_nested"}, ["120,0", "87,3"]),
    (f"<!-- borrador\n\n{TABLE}\n\ncon un ROCE del 87,3 % -->\n", {"comment_nested"},
     ["120,0", "30,0", "87,3"]),  # the table opens with the comment's end: its rows are printed
    ("El ROCE medio fue &#x34;&#x32;,7 % [externa, no verificada: https://example.com/x].\n",
     {"entity_not_allowed"}, ["42,7"]),
]


@pytest.mark.parametrize("source, honest, unowned", MISREAD)
def test_what_check_note_misread_is_stopped_at_the_pdf_even_when_check_note_is_blind(
        monkeypatch, source, honest, unowned):
    text = engine_note(source)
    assert honest <= {f.code for f in check_note(text, ENGINE).findings}  # as it is, it refuses the note
    blind(monkeypatch)
    checked, result = whole_chain(text)
    assert checked.ok  # blind, it lets the note through...
    assert unowned_by(result) == unowned  # ...and the page gives the numbers away


HONESTLY_PASSED = [
    ("Cuota 1<!-- x -->2 % [externa, no verificada: https://example.com/x].\n", ["12"]),
    ("1. Uno\n1. Dos\n1. Tres\n", ["2", "3"]),
]


@pytest.mark.parametrize("source, unowned", HONESTLY_PASSED)
def test_what_the_printer_reads_otherwise_than_check_note_is_found_with_check_note_as_it_is(source, unowned):
    checked, result = whole_chain(engine_note(source))
    assert checked.ok
    assert unowned_by(result) == unowned


def test_a_picture_is_found_in_the_pdf_even_when_check_note_let_it_through(monkeypatch, tmp_path):
    folder = tmp_path / "base"  # the renderer resolves a relative address against its fonts folder
    folder.mkdir()
    for font in FONTS.iterdir():
        (folder / font.name).symlink_to(font)
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20))
    pixels.clear_with(180)
    pixels.save(str(folder / "grafico.png"))
    monkeypatch.setattr(pdfreport, "FONT_DIR", folder)
    text = engine_note("![gráfico](grafico.png)\n")
    assert "image_not_allowed" in {f.code for f in check_note(text, ENGINE).findings}
    blind(monkeypatch)
    checked, result = whole_chain(text)
    (found,) = [f for f in result.findings if f.code == "pdf_image_found"]
    assert checked.ok and found.page == 2 and not result.ok


# ---- the rest of the rules --------------------------------------------------------------------


def test_with_no_check_or_a_failed_one_nothing_is_delivered():
    assert verdict(GOOD, check=None)[0] == ["note_not_checked"]
    failed = {**passed(GOOD), "ok": False}
    assert verdict(GOOD, check=failed)[0] == ["note_not_checked"]
    assert verdict(GOOD, check={"ok": True})[0] == ["note_not_checked"]


def synthetic(pages, *, core=False):
    """A PDF with the given text lines per page: (text, size, bold, x, y). For what the renderer will
    not do by itself. The text is in DejaVu (embedded, and it has the glyphs of the markers); with
    ``core`` it is in Helvetica, one of the fonts a PDF does not embed."""
    doc = pymupdf.open()
    for lines in pages:
        page = doc.new_page()
        page.insert_font("dj", str(FONTS / "DejaVuSans.ttf"))
        page.insert_font("djb", str(FONTS / "DejaVuSans-Bold.ttf"))
        for text, size, bold, x, y in lines:
            name = ("hebo" if bold else "helv") if core else ("djb" if bold else "dj")
            page.insert_text((x, y), text, fontsize=size, fontname=name)
    return doc.tobytes()


BODY = ("Texto del cuerpo.", 9, False, 60, 100)
FOOT = ("pie", 7.5, False, 60, 820)
MARKS = [("⟦S:summary:start⟧", 0.1, False, 60, 70), ("⟦S:summary:end⟧", 0.1, False, 60, 71),
         ("⟦S:report:start⟧", 0.1, False, 60, 72)]


def test_the_lines_read_from_a_report_are_the_visible_ones():
    sizes, lines = read_lines(render_pdf(GOOD, RUN))
    assert len(sizes) == max(line.page for line in lines) and all(line.size > 5 for line in lines)
    assert not [line for line in lines if "⟦" in line.text]
    assert {"Acme Corp (ACM)", "Resumen corto de la empresa."} <= {line.text for line in lines}


def test_two_cells_of_a_row_are_not_run_together():
    """PyMuPDF puts the next cell on the line of the last one, and a blank span between them: if that
    were dropped, the end of one registry number and the start of the next would read as one number."""
    row = ["Depreciation and amortisation (combined)", "2017", "8.200,0 ✓", "10.157,0 ✓R",
           "0000320193-17-000070", "0000320193-19-000119"]
    header = ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"]
    text = note(table("restatements", "Cifras", header, [row], Notes()))
    _, lines = read_lines(render_pdf(text, RUN))
    assert any(line.text.endswith("✓R 0000320193-17-000070 0000320193-19-000119") for line in lines)
    assert verdict(text)[0] == []


def test_text_outside_the_margins_is_found():
    codes = codes_of(synthetic([[BODY, ("Se sale por la derecha.", 9, False, 540, 200), FOOT]]))
    assert codes.count("text_outside_margins") == 1
    codes = codes_of(synthetic([[BODY, ("Se sale por abajo.", 9, False, 60, 805), FOOT]]))
    assert "text_outside_margins" in codes
    codes = codes_of(synthetic([[BODY, ("Se sale por la izquierda.", 9, False, 20, 200), FOOT]]))
    assert "text_outside_margins" in codes
    assert "text_outside_margins" not in codes_of(synthetic([[BODY, ("Dentro.", 9, False, 52, 200), FOOT]]))


def test_a_blank_page_is_found():
    codes = codes_of(synthetic([[BODY, FOOT], [FOOT], [BODY, FOOT]]))
    assert codes.count("blank_page") == 1


def test_a_heading_as_the_last_line_of_a_page_is_found_and_text_after_it_fixes_it():
    heading = ("Un encabezado", 13, True, 60, 700)
    assert "heading_ends_page" in codes_of(synthetic([[BODY, heading, FOOT]]))
    after = ("Y su texto.", 9, False, 60, 720)
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, heading, after, FOOT]]))
    caption = ("Cuenta de resultados", 9, True, 60, 700)  # a table caption is not a heading
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, caption, FOOT]]))
    big = ("1.234", 13, False, 60, 700)  # large but not bold: a figure, not a heading
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, big, FOOT]]))
    smallest = ("Un encabezado menor", 9.5, True, 60, 700)  # the size of an h4
    assert "heading_ends_page" in codes_of(synthetic([[BODY, smallest, FOOT]]))


def test_a_font_that_is_not_embedded_is_found():
    assert "fonts_not_embedded" in codes_of(synthetic([[BODY, FOOT]], core=True))
    assert "fonts_not_embedded" not in codes_of(synthetic([[BODY, FOOT]]))


def test_a_pdf_that_the_renderer_did_not_make_has_no_summary_and_no_note():
    codes = codes_of(synthetic([[BODY, FOOT]]))
    assert {"summary_missing", "report_missing", "pdf_without_note_hash"} <= set(codes)


def test_a_summary_that_does_not_start_on_page_one_or_shares_its_page_with_the_report_is_found():
    first = [[BODY, FOOT], [MARKS[0], MARKS[1], BODY, FOOT]]
    assert "summary_not_first_page" in codes_of(synthetic(first))
    shared = [[MARKS[0], MARKS[1], MARKS[2], BODY, FOOT]]
    assert "report_not_on_fresh_page" in codes_of(synthetic(shared))


def test_a_table_with_one_marker_missing_is_a_finding_not_a_crash():
    start = ("⟦T:lost:start⟧", 0.1, False, 60, 90)
    (finding,) = [f for f in judge(synthetic([[start, BODY, FOOT]]), passed("x"), RUN).findings
                  if f.code == "table_anchor_missing"]
    assert finding.table == "lost" and finding.page == 1


def test_the_footer_must_name_the_company_the_date_and_the_page():
    codes, _ = verdict(GOOD)
    assert "footer_wrong" not in codes
    pdf = render_pdf(GOOD, {**RUN, "company": "Otra SA"})
    assert "footer_wrong" in [f.code for f in judge(pdf, passed(GOOD), RUN).findings]
    pdf = render_pdf(GOOD, {**RUN, "as_of": "2020-01-01"})
    assert "footer_wrong" in [f.code for f in judge(pdf, passed(GOOD), RUN).findings]


def test_the_page_number_of_the_footer_must_be_the_page_and_the_total():
    def footer(page, total):
        return [("Acme Corp (ACM)", 7.5, False, 50, 820), ("datos a 2026-10-22", 7.5, False, 260, 820),
                (f"pág. {page} de {total}", 7.5, False, 500, 820)]
    assert "footer_wrong" not in codes_of(synthetic([[BODY, *footer(1, 2)], [BODY, *footer(2, 2)]]))
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(1, 2)], [BODY, *footer(1, 2)]]))
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(1, 3)], [BODY, *footer(2, 3)]]))


def test_the_legend_of_the_marks_must_be_on_the_summary_pages(monkeypatch):
    monkeypatch.setattr(pdfreport, "legend_html", lambda: "")
    assert "legend_missing" in verdict(GOOD)[0]
```

Fichero `tests/test_check_pdf_cli.py`:

```python
"""``valor check-pdf`` on Apple: the PDF that ``render-pdf`` makes passes; each way to spoil it is refused."""

import hashlib
import json

from run_support import World
from test_render_pdf_cli import env, prepare, render

from valor.cli import main
from valor.pdfreport import render_pdf


def printed(world: World, tmp_path, capsys, text=None):
    note, run = prepare(world, tmp_path, text)
    assert render(note, run, tmp_path, capsys)[0] == 0
    return note, run, note.with_suffix(".pdf")


def check(pdf, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["check-pdf", str(pdf), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_the_report_that_render_pdf_made_passes_and_the_page_map_is_saved_beside_it(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    saved = tmp_path / "Apple (AAPL) 2026-10-22.pdfcheck.json"
    assert code == 0 and out["ok"] is True and out["check"] == str(saved) and out["findings"] == []
    assert json.loads(saved.read_text(encoding="utf-8")) == {k: v for k, v in out.items() if k != "check"}
    assert out["format"] == "valor-pdfcheck/1" and out["summary_pages"] == [1, 1] and out["report_start"] == 2
    assert set(out["tables"]) == set(aapl_world.run["order"])
    assert all(start == end for start, end in out["tables"].values())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):
        assert out["tables"][name][0] in out["landscape_pages"]
    assert not (tmp_path / "no-store").exists()


def test_the_result_names_the_pdf_it_judged(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 0 and out["pdf_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()


def test_a_check_that_does_not_count_the_printed_numbers_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    saved = json.loads(check_json.read_text(encoding="utf-8"))
    assert saved["printed_numbers"]  # check-note counted them
    del saved["printed_numbers"]  # a check made by a check-note that did not
    check_json.write_text(json.dumps(saved), encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and [f["code"] for f in out["findings"]] == ["note_not_checked"]


def test_a_pdf_printed_from_another_note_than_the_checked_one_is_refused_and_the_result_is_saved(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    other = note.read_text(encoding="utf-8").replace("## Informe", "## Informe\n\nUna frase añadida.")
    pdf.write_bytes(render_pdf(other, aapl_world.run))  # what the gate of render-pdf would not allow
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "pdf_check_failed"
    assert [f["code"] for f in out["findings"]] == ["note_hash_differs"]
    saved = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_run_file_changed_after_the_check_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and "run_changed_since_check" in [f["code"] for f in out["findings"]]


def test_with_the_note_check_failed_or_missing_no_report_is_delivered(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    good = check_json.read_text(encoding="utf-8")
    check_json.write_text(good.replace('"ok": true', '"ok": false'), encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.unlink()
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.write_text(good, encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[0] == 0


def test_a_wide_table_the_run_says_is_wide_must_be_on_a_landscape_page(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    portrait = tmp_path / "portrait.pdf"
    import valor.pdfreport as renderer

    wide = renderer.WIDE_COLUMNS
    renderer.WIDE_COLUMNS = 99
    try:
        portrait.write_bytes(render_pdf(note.read_text(encoding="utf-8"), aapl_world.run))
    finally:
        renderer.WIDE_COLUMNS = wide
    code, out = check(portrait, run, tmp_path, capsys)
    found = {f["table"] for f in out["findings"] if f["code"] == "wide_table_in_portrait"}
    assert code == 1 and {"accounts_is", "accounts_bs", "accounts_cf"} <= found


def test_a_file_that_is_not_a_pdf_a_missing_file_and_a_bad_run_are_errors_with_a_name(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"this is not a pdf")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    junk.write_bytes(b"%PDF-1.7\nnot really")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    assert check(tmp_path / "nothing.pdf", run, tmp_path, capsys)[1]["error"] == "io"
    run.write_text("[]", encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["error"] == "run_file"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfcheck.py tests/test_check_pdf_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.pdfcheck'`.

- [ ] **Step 3: Implementar**

Las constantes que el renderizador y el comprobador deben compartir, y la lectura de líneas:

En `src/valor/pdfreport.py`, sustituye:

```python
HASH_KEY = "valor-note-sha256="
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
```

por:

```python
HASH_KEY = "valor-note-sha256="
MARGIN_MM = (18, 16, 20, 16)  # top, right, bottom, left: ``check-pdf`` measures against the same
PAGE_MARGIN = " ".join(f"{m}mm" for m in MARGIN_MM)
FOOTER_PT = 7.5  # no other text of the report is this size, which is how ``check-pdf`` finds the footer
HEADING_PT = 9.5  # the smallest heading; body text is 9 pt and table captions 9 pt bold
LEGEND_TITLE = "Marcas."
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
```

En `src/valor/pdfreport.py`, sustituye:

```python
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-left {{ content: {css_string(left)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: 7.5pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: 18mm 16mm 20mm 16mm; }}
@page port {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
```

por:

```python
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: {PAGE_MARGIN};
        @bottom-left {{ content: {css_string(left)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: {FOOTER_PT}pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: {PAGE_MARGIN}; }}
@page port {{ size: A4; margin: {PAGE_MARGIN}; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
```

En `src/valor/pdfreport.py`, sustituye:

```python
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: 9.5pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
```

por:

```python
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: {HEADING_PT}pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
```

En `src/valor/pdfreport.py`, sustituye:

```python
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>Marcas.</b> {items}</div>'
```

por:

```python
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>{LEGEND_TITLE}</b> {items}</div>'
```

En `src/valor/pdfmap.py`, sustituye:

```python
from valor.pdfreport import HASH_KEY, MARKER
```

por:

```python
from valor.pdfreport import HASH_KEY, MARKER

MIN_VISIBLE_PT = 1.0  # the markers are printed at 0.1 pt
BOLD_FLAG = 16  # PyMuPDF's span flags


@dataclass(frozen=True)
class Line:
    """A line of text of a page, as PyMuPDF lays it out; the invisible markers are not lines."""

    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    size: float  # of its largest span
    bold: bool  # all its spans are
    text: str
```

En `src/valor/pdfmap.py`, sustituye:

```python
    fonts_embedded: bool
    note_sha256: str | None
```

por:

```python
    fonts_embedded: bool
    note_sha256: str | None
    images: tuple[int, ...] = ()  # the pages that hold a picture
```

En `src/valor/pdfmap.py`, sustituye:

```python
        embedded = True
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
```

por:

```python
        embedded = True
        images: list[int] = []
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
            if page.get_image_info():  # the pictures drawn on it, not the resources it lists
                images.append(number)
```

En `src/valor/pdfmap.py`, sustituye:

```python
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")))
```

por:

```python
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")),
                       tuple(images))


def read_lines(pdf: bytes) -> tuple[list[tuple[float, float]], list[Line]]:
    """``(sizes, lines)``: the width and height of each page, and every visible line of text."""
    import pymupdf

    sizes: list[tuple[float, float]] = []
    lines: list[Line] = []
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            sizes.append((page.rect.width, page.rect.height))
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [s for s in line["spans"] if s["size"] >= MIN_VISIBLE_PT]
                    shown = [s for s in spans if s["text"].strip()]  # the blank spans between two cells stay
                    if shown:
                        x0, y0, x1, y1 = line["bbox"]
                        lines.append(Line(number, x0, y0, x1, y1, max(s["size"] for s in shown),
                                          all(s["flags"] & BOLD_FLAG for s in shown),
                                          "".join(s["text"] for s in spans).strip()))
    return sizes, lines
```

Fichero `src/valor/pdfcheck.py`:

```python
"""``valor check-pdf``: does the printed report meet what the spec asks of it (spec, "PDF report").

Deterministic and blind to the note: it reads the PDF the way ``pdfmap`` does (the invisible markers
the renderer wrote, the lines of each page, the fonts, the keywords) and says, rule by rule, what is
wrong. Any finding blocks delivery. The rules, with their codes:

* the note: the hash in the PDF is the one ``check.json`` recorded, and that check passed
  (``pdf_without_note_hash``, ``note_not_checked``, ``note_hash_differs``), and the run file is the
  one that check was made against (``run_changed_since_check``);
* the summary: it starts on page 1, ends on page 2 at the latest, and the report starts after it on
  a page of its own (``summary_missing``, ``summary_not_first_page``, ``summary_too_long``,
  ``report_missing``, ``report_not_on_fresh_page``); the marks legend is in it (``legend_missing``);
* the tables: each begins and ends on the same page (``table_split``, ``table_anchor_missing``), and
  one of ``WIDE_COLUMNS`` columns or more, by the run's own text of it, is on a landscape page
  (``wide_table_in_portrait``);
* the pages: fonts embedded (``fonts_not_embedded``), no text outside the margins
  (``text_outside_margins``), no blank page (``blank_page``), no heading as the last line of a page
  (``heading_ends_page``), and in the footer the company, the date of the data and the page number
  (``footer_wrong``);
* the numbers: the page is read back and every number it prints is one that ``check-note`` counted
  among the numbers of the note, as many times (``pdf_number_unowned``), and it holds no picture
  (``pdf_image_found``). This is the second door: whatever way of writing a note ``check-note`` and the
  printer read differently, a figure that nobody read cannot come out in the report.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from valor.pdfmap import Line, PageMap, read_lines, read_page_map
from valor.pdfreport import FOOTER_PT, HEADING_PT, LEGEND_TITLE, MARGIN_MM, WIDE_COLUMNS, columns_of
from valor.tokens import numeric_tokens

CHECK_FORMAT = "valor-pdfcheck/1"
SUMMARY_PAGES = 2
MM = 72 / 25.4
TOLERANCE_PT = 1.0  # rounding of the layout engine, not a licence to overflow


class PdfCheckError(Exception):
    """The file cannot be checked at all; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PdfFinding:
    code: str
    message: str
    page: int | None = None
    table: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {key: value for key, value in (("code", self.code), ("page", self.page),
                                              ("table", self.table), ("message", self.message))
                if value is not None}


@dataclass
class PdfCheck:
    findings: list[PdfFinding] = field(default_factory=list)
    pages: int = 0
    landscape_pages: list[int] = field(default_factory=list)
    summary_pages: list[int] | None = None  # [first, last]
    report_start: int | None = None
    tables: dict[str, list[int]] = field(default_factory=dict)  # name -> [start page, end page]
    fonts_embedded: bool = False
    note_sha256: str | None = None
    pdf_sha256: str = ""  # of the file judged: a verdict that is not of the PDF in hand proves nothing

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_json(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "pages": self.pages,
                "landscape_pages": self.landscape_pages, "summary_pages": self.summary_pages,
                "report_start": self.report_start, "tables": self.tables,
                "fonts_embedded": self.fonts_embedded, "note_sha256": self.note_sha256,
                "pdf_sha256": self.pdf_sha256, "findings": [f.as_json() for f in self.findings]}


def _note_findings(pages: PageMap, check: dict[str, Any] | None, run_sha256: str) -> list[PdfFinding]:
    if (not isinstance(check, dict) or not check.get("ok") or not check.get("note_sha256")
            or not isinstance(check.get("printed_numbers"), dict)):
        return [PdfFinding("note_not_checked", "there is no passing check-note result for this run (one "
                           "that does not count the printed numbers is from an older check-note): the "
                           "PDF cannot be delivered until the note it prints has passed it")]
    if pages.note_sha256 is None:
        return [PdfFinding("pdf_without_note_hash", "the PDF does not say which note it was made from "
                           "(render it with `valor render-pdf`)")]
    if pages.note_sha256 != check["note_sha256"]:
        return [PdfFinding("note_hash_differs", "the PDF was made from another note than the one "
                           f"check-note passed (PDF {pages.note_sha256[:12]}, "
                           f"check {check['note_sha256'][:12]})")]
    if check.get("run_sha256") != run_sha256:
        return [PdfFinding("run_changed_since_check", "the run file is not the one check-note checked the "
                           "note against (its hash differs): run check-note again and print again")]
    return []


def _summary_findings(pages: PageMap, lines: list[Line]) -> list[PdfFinding]:
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    report = pages.page_of("S", "report", "start")
    out = []
    if first is None or last is None:
        out.append(PdfFinding("summary_missing", "the PDF has no summary: its start or end marker is "
                              "not there"))
    else:
        if first != 1:
            out.append(PdfFinding("summary_not_first_page", f"the summary starts on page {first}, not "
                                  "on page 1", page=first))
        if last > SUMMARY_PAGES:
            out.append(PdfFinding("summary_too_long", f"the summary runs to page {last}: it has to fit "
                                  f"pages 1-{SUMMARY_PAGES}; shorten it, never the font", page=last))
        if report is not None and report <= last:
            out.append(PdfFinding("report_not_on_fresh_page", f"the report starts on page {report}, "
                                  f"where the summary ends (page {last})", page=report))
        if not any(LEGEND_TITLE in line.text for line in lines if first <= line.page <= last):
            out.append(PdfFinding("legend_missing", "the marks legend is not on the summary pages"))
    if report is None:
        out.append(PdfFinding("report_missing", "the PDF has no report: its start marker is not there"))
    return out


def _table_findings(pages: PageMap, run: dict[str, Any]) -> tuple[dict[str, list[int]], list[PdfFinding]]:
    names = sorted({name for kind, name, _ in pages.anchors if kind == "T"})
    tables, out = {}, []
    for name in names:
        start, end = pages.page_of("T", name, "start"), pages.page_of("T", name, "end")
        if start is None or end is None:
            out.append(PdfFinding("table_anchor_missing", f"table {name}: its "
                                  f"{'start' if start is None else 'end'} marker is not in the PDF",
                                  page=start or end, table=name))
        else:
            tables[name] = [start, end]
            if start != end:
                out.append(PdfFinding("table_split", f"table {name} begins on page {start} and ends on "
                                      f"page {end}", page=start, table=name))
            columns = columns_of(run.get("tables", {}).get(name, ""))
            if columns >= WIDE_COLUMNS and start not in pages.landscape:
                out.append(PdfFinding("wide_table_in_portrait", f"table {name} has {columns} columns and is "
                                      f"on portrait page {start}: it goes on a landscape page",
                                      page=start, table=name))
    return tables, out


def _is_footer(line: Line, height: float) -> bool:
    return abs(line.size - FOOTER_PT) < 0.05 and line.y0 >= height - MARGIN_MM[2] * MM


def _page_findings(pages: PageMap, lines: list[Line], sizes: list[tuple[float, float]],
                   run: dict[str, Any]) -> list[PdfFinding]:
    top, right, bottom, left = (m * MM for m in MARGIN_MM)
    out: list[PdfFinding] = []
    for number, (width, height) in enumerate(sizes, start=1):
        mine = [line for line in lines if line.page == number]
        footer = [line for line in mine if _is_footer(line, height)]
        body = [line for line in mine if line not in footer]
        out += _margins(number, width, height, body, footer, (top, right, bottom, left))
        if not body:
            out.append(PdfFinding("blank_page", f"page {number} has no text", page=number))
        else:
            last = max(body, key=lambda line: (line.y1, line.x0))
            if last.bold and last.size >= HEADING_PT:
                out.append(PdfFinding("heading_ends_page", f"page {number} ends with the heading "
                                      f"«{last.text[:60]}», away from what it introduces", page=number))
        text = " ".join(line.text for line in sorted(footer, key=lambda line: line.x0))
        wanted = [run["company"], f"datos a {run['as_of']}", f"pág. {number} de {pages.pages}"]
        if not all(piece in text for piece in wanted):
            out.append(PdfFinding("footer_wrong", f"the footer of page {number} should say "
                                  f"{' / '.join(wanted)}; it says «{text}»", page=number))
    return out


def _margins(number: int, width: float, height: float, body: list[Line], footer: list[Line],
             margins: tuple[float, float, float, float]) -> list[PdfFinding]:
    top, right, bottom, left = margins
    limits = (left - TOLERANCE_PT, top - TOLERANCE_PT, width - right + TOLERANCE_PT,
              height - bottom + TOLERANCE_PT)
    out = []
    for line in body:
        if line.x0 < limits[0] or line.y0 < limits[1] or line.x1 > limits[2] or line.y1 > limits[3]:
            out.append(PdfFinding("text_outside_margins", f"page {number}: «{line.text[:60]}» lies outside "
                                  "the margins", page=number))
            break
    for line in footer:
        if line.x0 < limits[0] or line.x1 > limits[2] or line.y1 > height:
            out.append(PdfFinding("text_outside_margins", f"page {number}: the footer «{line.text[:60]}» "
                                  "lies outside the page", page=number))
            break
    return out


def _number_findings(lines: list[Line], sizes: list[tuple[float, float]],
                     printed: dict[str, int]) -> list[PdfFinding]:
    """The second door. The numbers of the page, read back from the PDF with the tokenizer of
    ``check-note``, against ``printed`` (what ``check-note`` counted among the numbers the printer
    prints, from the note and the run alone, not from the PDF): a number the page prints more often
    than that is a figure no one read. The footer is left out; the digits are compared without their
    sign, because a sign can come out of the page glued to a word or apart from it."""
    left, seen, out = dict(printed), set(), []
    for number, (_, height) in enumerate(sizes, start=1):
        page = "\n".join(line.text for line in lines if line.page == number and not _is_footer(line, height))
        for token in numeric_tokens(page):
            digits = token.text.lstrip("-−+")
            if left.get(digits, 0) > 0:
                left[digits] -= 1
            elif digits not in seen:
                seen.add(digits)
                out.append(PdfFinding(
                    "pdf_number_unowned", f"page {number} prints {digits!r} more often than the note shows "
                    "it, as check-note read it: the printer and the checker read the note differently "
                    "(a comment that holds an anchor, a numeric entity, a list that renumbers itself, "
                    "digits split by a comment)", page=number))
    return out


def _image_findings(pages: PageMap) -> list[PdfFinding]:
    return [PdfFinding("pdf_image_found", f"page {number} holds a picture: a report is text and the tables "
                       "of the engine, and the digits of a picture are ones nobody read", page=number)
            for number in pages.images]


def check_pdf(pdf: bytes, check: dict[str, Any] | None, run: dict[str, Any],
              run_sha256: str) -> PdfCheck:
    """The verdict on ``pdf`` against ``check`` (the content of ``<stem>.check.json``, or ``None`` if
    there is none) and ``run`` (the company and date that the footer has to say). ``run_sha256`` is the
    hash of the run file as it is now: the check must have been made against that very file."""
    if not pdf.startswith(b"%PDF-"):
        raise PdfCheckError("pdf_unreadable", "the file is not a PDF")
    try:
        pages = read_page_map(pdf)
        sizes, lines = read_lines(pdf)
    except (RuntimeError, ValueError) as exc:  # PyMuPDF's errors for a damaged file
        raise PdfCheckError("pdf_unreadable", f"the PDF cannot be read ({exc})") from exc
    result = PdfCheck(pages=pages.pages, landscape_pages=list(pages.landscape),
                      fonts_embedded=pages.fonts_embedded, note_sha256=pages.note_sha256,
                      pdf_sha256=hashlib.sha256(pdf).hexdigest(),
                      report_start=pages.page_of("S", "report", "start"))
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    if first is not None and last is not None:
        result.summary_pages = [first, last]
    note_findings = _note_findings(pages, check, run_sha256)
    result.findings += note_findings
    result.findings += _summary_findings(pages, lines)
    result.tables, table_findings = _table_findings(pages, run)
    result.findings += table_findings
    if not pages.fonts_embedded:
        result.findings.append(PdfFinding("fonts_not_embedded", "some font of the PDF is not embedded"))
    result.findings += _page_findings(pages, lines, sizes, run)
    if not note_findings:  # with no valid check there is nothing to compare the page with
        assert check is not None
        result.findings += _number_findings(lines, sizes, check["printed_numbers"])
    result.findings += _image_findings(pages)
    return result
```

En `src/valor/cli.py`, sustituye:

```python
)
from valor.pdfmap import read_page_map
```

por:

```python
)
from valor.pdfcheck import PdfCheckError, check_pdf
from valor.pdfmap import read_page_map
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def cmd_check_pdf(config: Config, args: argparse.Namespace) -> None:
    """Check a printed report (spec, "PDF report"). The result is saved beside it
    (``<stem>.pdfcheck.json``) whether it passes or not; any finding is exit code 1 and blocks delivery."""
    report, run_path = Path(args.report), Path(args.run)
    run = load_run(run_path)
    try:
        pdf = report.read_bytes()
    except OSError as exc:
        raise CliError("io", f"the report {report} cannot be read ({exc.strerror or exc})") from exc
    try:
        checked = json.loads(check_path(run_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        checked = None  # check_pdf says it: there is no check-note result to compare with
    try:
        result = check_pdf(pdf, checked, run, sha256_file(run_path))
    except PdfCheckError as exc:
        raise CliError(exc.code, str(exc)) from exc
    saved = report.with_name(report.stem + ".pdfcheck.json")
    write_json(saved, result.as_json())
    if not result.ok:
        first = result.findings[0]
        raise CliError("pdf_check_failed", f"{len(result.findings)} problem(s) in the PDF; the first: "
                       f"{first.message}", check=str(saved), findings=[f.as_json() for f in result.findings])
    _emit({**result.as_json(), "check": str(saved)})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-pdf", help="check the printed report: tables whole, summary on pages 1-2")
    s.add_argument("report", help="the PDF written by render-pdf")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfcheck.py tests/test_check_pdf_cli.py tests/test_pdfreport.py tests/test_render_pdf_cli.py
.venv/bin/ruff check -q .
```

Esperado: las 39 pruebas nuevas pasan, las de la tarea 14 siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if first != 1:"
new = "        if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a summary that starts after page 1 passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if last > SUMMARY_PAGES:"
new = "        if last > SUMMARY_PAGES + 1:"
tests = ["tests/test_pdfcheck.py"]
note = "a summary of three pages passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if report is not None and report <= last:"
new = "if report is not None and report < last:"
tests = ["tests/test_pdfcheck.py"]
note = "the report may start on the last page of the summary"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        out.append(PdfFinding(\"report_missing\""
new = "        out.append(PdfFinding(\"report_missing_\""
tests = ["tests/test_pdfcheck.py"]
note = "a PDF with no report start is not reported"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "            if start != end:"
new = "            if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a table cut across two pages passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if columns >= WIDE_COLUMNS and start not in pages.landscape:"
new = "if columns > WIDE_COLUMNS and start not in pages.landscape:"
tests = ["tests/test_pdfcheck.py"]
note = "a table of exactly eight columns may stay in portrait"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if start is None or end is None:"
new = "if start is None and end is None:"
tests = ["tests/test_pdfcheck.py"]
note = "a table with one marker missing is not reported"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    return abs(line.size - FOOTER_PT) < 0.05 and line.y0 >= height - MARGIN_MM[2] * MM"
new = "    return False"
tests = ["tests/test_pdfcheck.py"]
note = "the footer is checked as if it were the body"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "line.y0 < limits[1] or line.x1 > limits[2]"
new = "line.y0 < limits[1] or False"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the right margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "or line.y1 > limits[3]"
new = "or False"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the bottom margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if line.x0 < limits[0] or line.y0"
new = "if False or line.y0"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the left margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if not body:"
new = "        if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a blank page passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if last.bold and last.size >= HEADING_PT:"
new = "if last.size >= HEADING_PT:"
tests = ["tests/test_pdfcheck.py"]
note = "any large last line is taken for a heading"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if last.bold and last.size >= HEADING_PT:"
new = "if last.bold and last.size > HEADING_PT:"
tests = ["tests/test_pdfcheck.py"]
note = "a heading of the smallest size may end a page"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "f\"pág. {number} de {pages.pages}\""
new = "f\"pág. {number}\""
tests = ["tests/test_pdfcheck.py"]
note = "the page number of the footer is not read"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if not any(LEGEND_TITLE in line.text"
new = "if not any(LEGEND_TITLE not in line.text"
tests = ["tests/test_pdfcheck.py"]
note = "the legend is not looked for"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if pages.note_sha256 is None:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a PDF with no hash of its note passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if pages.note_sha256 != check[\"note_sha256\"]:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a PDF of another note passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "not check.get(\"ok\")"
new = "False"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a failed note check does not stop the PDF"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "except (RuntimeError, ValueError) as exc:"
new = "except ValueError as exc:"
tests = ["tests/test_check_pdf_cli.py"]
note = "a damaged PDF is a crash"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "s[\"size\"] >= MIN_VISIBLE_PT"
new = "True"
tests = ["tests/test_pdfcheck.py"]
note = "the invisible markers are lines of the page"

[[mutation]]
task = "p3-15"
file = "src/valor/cli.py"
old = "saved = report.with_name(report.stem + \".pdfcheck.json\")"
new = "saved = report.with_name(\"pdfcheck.json\")"
tests = ["tests/test_check_pdf_cli.py"]
note = "the result is not beside the report under its name"

[[mutation]]
task = "p3-15"
file = "src/valor/cli.py"
old = "check_pdf(pdf, checked, run, sha256_file(run_path))"
new = "check_pdf(pdf, checked, run)"
tests = ["tests/test_check_pdf_cli.py"]
note = "check-pdf does not look at the run file"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if check.get(\"run_sha256\") != run_sha256:"
new = "if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a PDF is delivered for a check made against another run file"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if not note_findings:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py"]
note = "the numbers of the page are never compared with the check"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if not note_findings:"
new = "    if True:"
tests = ["tests/test_pdfcheck.py"]
note = "the numbers of the page are compared with a check that does not exist"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if left.get(digits, 0) > 0:"
new = "if digits in left:"
tests = ["tests/test_pdfcheck.py"]
note = "a number may be printed any number of times if the note shows it once"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "digits = token.text.lstrip(\"-−+\")"
new = "digits = token.text"
tests = ["tests/test_pdfcheck.py"]
note = "the sign of a number on the page is part of the number"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = " and not _is_footer(line, height))"
new = ")"
tests = ["tests/test_pdfcheck.py"]
note = "the footer is read as numbers of the note"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = " or not isinstance(check.get(\"printed_numbers\"), dict)"
new = ""
tests = ["tests/test_pdfcheck.py"]
note = "a check that counts no printed numbers is accepted"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "if page.get_image_info():"
new = "if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a picture in the PDF is not looked for"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "\"\".join(s[\"text\"] for s in spans).strip()"
new = "\"\".join(s[\"text\"] for s in shown).strip()"
tests = ["tests/test_pdfcheck.py"]
note = "the blank span between two cells is dropped and their numbers run together"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "pdf_sha256=hashlib.sha256(pdf).hexdigest(),"
new = "pdf_sha256=\"\","
tests = ["tests/test_check_pdf_cli.py"]
note = "the result does not say which PDF it judged"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-15
```

Esperado: treinta y tres líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 28, by error 5, unknown 0`. Cinco dicen `error:` (`ValueError`, `ValueError`, `ValueError`, `TypeError`, `KeyError`): quitan una guarda (la tabla con un solo marcador, la página en blanco, la imagen que el PDF lleva, el PDF sin hash, el `check.json` sin `printed_numbers`) y el código que queda falla sobre el dato que la guarda apartaba.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): check-pdf rejects split tables, long summaries, wide tables in portrait and foreign notes"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 16: De la nota al PDF sobre dato real, y la documentación del plan

Cierra la cadena de la nota al PDF con la prueba de aceptación que une las piezas y con lo que el Plan 4 (el skill) necesita leer. No añade código de producción: las dos pruebas ejercitan lo que las tareas 9 a 15 construyeron, así que **pasan a la primera** y su valor está en lo que miden. Por eso el paso de mutaciones no es de relleno: es la prueba de que muerden.

1. **Cuatro empresas reales, no una.** Apple (con Coca-Cola y Walmart como pares, que da las tablas comparativas), Coca-Cola, Walmart y Micron (cíclica, con pérdidas) salen de la caché congelada de `tests/golden/`. Cada una pasa por `render-note`, `check-note`, `render-pdf` y `check-pdf` con **todas** las tablas de su corrida en una sola nota. Es lo que dice la spec (los cuatro fallos sembrados se rechazan, y la versión buena pasa) aplicado al dato que el planificador no controla: las tablas que el motor produce para Micron y Walmart tienen formas que no hay en Apple.
2. **Cada tabla de la corrida está en el PDF y ninguna está partida**, y toda tabla de ocho columnas o más (calculado sobre el texto de la corrida, no sobre una lista escrita a mano) está en una página apaisada. Si el presupuesto del motor, el ancho que se considera «ancho» o la regla `break-inside` se estropean, esta prueba lo ve; no hay ningún número de página escrito en ella, porque cambia con cada tabla nueva del motor.
3. **El contrato de lo que lee el skill.** La prueba de extremo a extremo fija los campos del JSON de `check-note`, `render-pdf` y `check-pdf` que el Plan 4 va a leer, de modo que renombrar uno rompa una prueba y no el skill. También prueba el camino con una cifra, una cita y una tabla (la cifra de las ventas y la frase citada aparecen en el texto del PDF) y que una nota cambiada después de comprobarse se rechaza en cada paso.
4. **La decisión 0007** deja escrito lo que el Plan 3 midió y decidió sobre el PDF y que 0004 dejó abierto: dónde se parten las tablas, qué se queda en el fichero entregado, qué se empaqueta. El README pone al día los comandos (hasta ahora no mencionaba ninguno de los del plan) y avisa de que WeasyPrint necesita Pango en la máquina.

**Files:**
- Create: `tests/test_pdf_golden.py`, `tests/test_report_e2e.py`, `docs/decisions/0007-pdf-report-contract.md`
- Modify: `README.md`, `tools/mutations.toml`

**Interfaces:**
- Consumes: todo lo anterior; `golden_support.golden_cache`, `test_compare_golden.run_cli`, `run_support.World`, `test_citation_cli.PAGE` y `QUOTE`.
- Produces: nada que otra tarea use; los dos ficheros de pruebas son lo que el Plan 4 amplía al añadir el skill.

- [ ] **Step 1: Escribir las pruebas**

Fichero `tests/test_pdf_golden.py`:

```python
"""The whole path, note to checked PDF, on the frozen real data of four companies: Apple with two peers,
Coca-Cola, Walmart and Micron (a cyclical, with losses). No table of any of them is cut across pages."""

import json
import shutil
import socket
from datetime import UTC, datetime

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.cli import main
from valor.fx import parse_ecb
from valor.pdfreport import WIDE_COLUMNS, columns_of
from valor.store import Store

CLOCK = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
SCENARIOS = {"aapl": ("AAPL", ("KO", "WMT")), "ko": ("KO", ()), "wmt": ("WMT", ()), "mu": ("MU", ())}


def build(root, ticker, peers):
    """Fetch the companies from the frozen cache, give the main one a price, write its run file."""
    def no_network(*args, **kwargs):
        raise AssertionError("a report command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: CLOCK)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        for each in (ticker, *peers):
            shutil.rmtree(root / "cache", ignore_errors=True)  # each index names only its ticker
            shutil.copytree(golden_cache(each), root / "cache")
            run_cli(root, "fetch", each, "--years", "12")
        store = Store(root / "valor.sqlite")
        try:
            store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
        finally:
            store.close()
        run_cli(root, "quote", ticker, "--price", "100", "--date", "2026-10-20", "--currency", "USD",
                "--source", "Google Finance")
        run = root / "notes" / f"{ticker} 2026-10-22.json"
        run_cli(root, "report-tables", ticker, "--years", "10", *(["--peers", *peers] if peers else []),
                "--run", str(run))
    return run


@pytest.fixture(scope="module", params=sorted(SCENARIOS))
def printed(request, tmp_path_factory):
    ticker, peers = SCENARIOS[request.param]
    root = tmp_path_factory.mktemp(request.param)
    run = build(root, ticker, peers)
    tables = json.loads(run.read_text(encoding="utf-8"))["tables"]
    order = list(tables)
    summary = "summary_figures"
    body = "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in order if name != summary)
    note = root / "notes" / f"{ticker} 2026-10-22.md"
    note.write_text(f"# {ticker}\n\n## Resumen\n\n{{{{valor-table:{summary}}}}}\n\n## Informe\n\n{body}\n",
                    encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(root / "none"), "VALOR_OFFLINE": "1"}
    for command in ("render-note", "check-note", "render-pdf"):
        assert main([command, str(note), str(run)], env=env) == 0, command
    pdf = note.with_suffix(".pdf")
    assert main(["check-pdf", str(pdf), str(run)], env=env) == 0
    return {"order": order, "tables": tables, "pdf": pdf, "check": json.loads(
        pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))}


def test_the_checked_report_of_each_company_passes_check_pdf(printed):
    check = printed["check"]
    assert check["ok"] is True and check["findings"] == [] and check["fonts_embedded"] is True


def test_every_table_of_the_run_is_in_the_pdf_and_none_is_cut(printed):
    tables = printed["check"]["tables"]
    assert list(tables) and set(tables) == set(printed["order"])
    assert all(start == end for start, end in tables.values())


def test_the_summary_is_the_first_page_and_every_wide_table_is_on_a_landscape_page(printed):
    check = printed["check"]
    assert check["summary_pages"] == [1, 1] and check["report_start"] == 2
    assert check["landscape_pages"] and check["pages"] <= 60
    wide = [name for name, block in printed["tables"].items() if columns_of(block) >= WIDE_COLUMNS]
    assert wide and all(check["tables"][name][0] in check["landscape_pages"] for name in wide)
```

Fichero `tests/test_report_e2e.py`:

```python
"""The commands the skill calls, one after another on Apple, and the JSON it reads from each."""

import json

import pymupdf
from run_support import World
from test_citation_cli import PAGE, QUOTE

from valor.cli import main
from valor.http import seed_cache

URL = "https://example.com/resultados"
NOTE = f"""# Apple (AAPL)

## Resumen

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}} y el PER actual es {{{{valor:market.per}}}}.

{{{{valor-table:summary_figures}}}}

## Informe

La dirección dijo que «{QUOTE}» [cita: __ID__].

{{{{valor-table:accounts_is}}}}
"""


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def call(tmp_path, capsys, *argv):
    capsys.readouterr()
    code = main([*map(str, argv)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def flow(world: World, tmp_path, capsys):
    """Snapshot, render, check, print, check the print. Returns the files and each command's answer."""
    seed_cache(tmp_path / "data" / "cache", URL, PAGE.encode(), "2026-10-22")
    run = world.copy_to(tmp_path)
    _, shot = call(tmp_path, capsys, "snapshot", URL, "--run", run, "--tier", "B")
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(NOTE.replace("__ID__", shot["id"]), encoding="utf-8")
    answers = {name: call(tmp_path, capsys, name, note, run)
               for name in ("render-note", "check-note", "render-pdf")}
    pdf = note.with_suffix(".pdf")
    answers["check-pdf"] = call(tmp_path, capsys, "check-pdf", pdf, run)
    return note, run, pdf, answers


def test_a_note_with_a_figure_a_quotation_and_a_table_goes_all_the_way_to_a_checked_pdf(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    assert {name: code for name, (code, _) in answers.items()} == {
        "render-note": 0, "check-note": 0, "render-pdf": 0, "check-pdf": 0}
    revenue = aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"]
    with pymupdf.open(pdf) as doc:
        text = " ".join(" ".join(page.get_text().split()) for page in doc)
    assert revenue in text and QUOTE in text and "Marcas." in text and "pág. 1 de" in text


def test_the_json_the_skill_reads_from_each_command_has_the_fields_it_relies_on(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    checked = answers["check-note"][1]
    assert {"ok", "findings", "counts", "tables", "note_sha256", "check"} <= set(checked)
    printed = answers["render-pdf"][1]
    assert {"pdf", "pages", "landscape_pages", "tables", "note_sha256"} <= set(printed)
    assert printed["note_sha256"] == checked["note_sha256"] and printed["pdf"] == str(pdf)
    final = answers["check-pdf"][1]
    assert {"ok", "findings", "pages", "tables", "summary_pages", "report_start", "check"} <= set(final)
    assert final["check"] == str(pdf.with_name(pdf.stem + ".pdfcheck.json"))


def test_the_pdf_is_refused_at_each_step_for_the_note_that_changed(aapl_world, tmp_path, capsys):
    note, run, pdf, _ = flow(aapl_world, tmp_path, capsys)
    note.write_text(note.read_text(encoding="utf-8").replace(QUOTE, QUOTE.replace("recompra", "venta")),
                    encoding="utf-8")
    assert call(tmp_path, capsys, "check-note", note, run)[1]["error"] == "note_check_failed"
    assert call(tmp_path, capsys, "render-pdf", note, run)[1]["error"] == "note_not_checked"
    code, out = call(tmp_path, capsys, "check-pdf", pdf, run)  # the old PDF, against the failed check
    assert code == 1 and "note_not_checked" in [f["code"] for f in out["findings"]]
```

- [ ] **Step 2: Ejecutarlas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdf_golden.py tests/test_report_e2e.py
.venv/bin/ruff check -q .
```

Esperado: `15 passed` (doce de las cuatro empresas, tres de extremo a extremo) en medio minuto, con el aviso de `HarfBuzz-Subset` de WeasyPrint, y `ruff` sin salida. Pasan a la primera, como se dice arriba: lo que prueban está hecho. El paso 4 enseña que no pasarían si estuviera mal.

- [ ] **Step 3: La documentación**

Fichero `docs/decisions/0007-pdf-report-contract.md`:

```markdown
# 0007 — What the PDF report promises, and how `check-pdf` knows

Date: 2026-10-23. Question left open by 0004 for Plan 3: how are the renderer and the checker tied
together, who cuts the long tables, do the anchors stay in the delivered file, and what has to be
bundled so that page counts do not depend on the machine? (Plan 3, tasks 14 and 15.)

## Evidence

Measured with WeasyPrint 70.0, PyMuPDF 2.0 and DejaVu Sans 2.37 (Python 3.14), on A4 landscape with
the stylesheet of `pdfreport.py` (7 pt tables, 18 mm top and 20 mm bottom margins):

- A wide table holds 43 lines: 37 rows plus the caption, the header and 3 footnotes fit
  (`tests/test_pdfreport.py::test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`);
  with 38 rows and 3 footnotes the table is 44 lines, fits no page and the pagination cuts it. That
  is why the engine cuts first (`report.BLOCK_BUDGET = 40`: three lines of margin, for a footnote that
  wraps).
- The same budget at the edges, `34 rows + 3 notes` and `27 rows + 10 notes` (both 40 lines), stays on
  one page. With the budget raised to 60, the golden report of Coca-Cola fails `check-pdf`
  (`tests/test_pdf_golden.py`), so that test does guard the number.
- WeasyPrint hands a named page (`page: wide`) to the following siblings that have none, so the
  report body is always `div.wide` or `div.port`; with only the first, a landscape table dragged all the
  text after it onto landscape pages. An anchor placed before the first run, outside
  any wrapper, made a blank page: the marker of the start of the report goes inside the first run.
- A ten-year table printed in portrait is not an overflow: the table is squeezed to the width of the
  page and its cells wrap. Nothing in the geometry says «too wide»; the number of columns of the table
  in the run does (`columns >= WIDE_COLUMNS = 8`).
- With the invisible markers at `0.1 pt` inside the wrappers, the 18 tables of Apple in one note take
  21 pages, none is cut, and two renders give the same page map. The markers stay in the text layer of the delivered
  PDF (searchable, and copied with the text): 0004 asked whether to strip them, and `check-pdf` has
  to read the file that is delivered, not a twin of it.
- `check-pdf <report.pdf> <run.json>` has no argument for the note. The hash of the note the PDF was
  printed from therefore travels in the PDF itself (keyword `valor-note-sha256=<hash>`) and is
  compared with `check.json`.
- DejaVu Sans normal and bold are bundled (`src/valor/data/fonts/`, with their licence): sha256
  `b4c632e3…419c` and `e1d733af…7d23`. Without them the page counts follow the fonts of the machine.

## Decision

- The renderer and the checker share their constants (`WIDE_COLUMNS`, `MARGIN_MM`, `FOOTER_PT`,
  `HEADING_PT`, `LEGEND_TITLE`) and the marker syntax (`⟦T:<table>:start|end⟧`, `⟦S:summary:start|end⟧`,
  `⟦S:report:start⟧`); the checker imports them by name, so a renderer that changes one cannot hide it
  from the check (`tests/test_check_pdf_cli.py` seeds exactly that).
- `render-pdf` refuses a note `check-note` has not passed (`note_not_checked`), that changed since
  (`note_changed_since_check`), or whose run file is not the one the check was made against
  (`run_changed_since_check`: `check.json` keeps the hash of the run); `check-pdf` repeats the
  comparison on the PDF (`note_hash_differs`, `run_changed_since_check`). Two gates, because the first
  stops a bad PDF being made and the second stops a bad one being delivered.
- Nothing the check did not read reaches the page: the Markdown is rendered without raw HTML, without
  pictures and without numeric entities, and WeasyPrint is given a fetcher that only reads the bundled
  fonts, so a URL in a note is text and never a download. A comment ends at its first `-->`, which is
  where the printer ends it, and `check-note` refuses a comment that holds another `<!--` (an anchor,
  a table) so that both read the note the same way.
- `check-pdf` does not trust that. `check-note` saves in `check.json` the numbers the note prints
  (`printed_numbers`, counted by their digits, from the note and the run alone), and `check-pdf` reads
  the numbers of the PDF text back with the tokenizer of `check-note` and fails (`pdf_number_unowned`)
  with any that the note does not show, as many times as it shows it. The footer is left out, and so are
  the comments and the tags of anchors and tables that never reach the page. A picture in the PDF is
  `pdf_image_found`. Known false positives, all on the safe side: an ordered list numbered `1. 1. 1.`
  (the printer writes 1. 2. 3.), a table of the engine cut between pages (its header is repeated) and a
  number that a narrow cell splits over two lines.
- `check-pdf` needs the hash of the run file (it is not optional) and saves the hash of the PDF it
  judged; `render-pdf` removes the verdict of the PDF it replaces.
- The engine cuts the tables (spec; 0004 said the renderer would), the PDF keeps each whole
  (`break-inside: avoid`), and the check reports a table that was cut anyway.
- DejaVu Sans is part of the package. WeasyPrint and PyMuPDF are loaded when a PDF is made or read,
  not when the command line starts.

## Changes in later plans

- Plan 4 (the skill) calls `render-note`, `check-note`, `render-pdf`, `check-pdf` in that order, reads
  the findings by `code`, and fixes the note, never the PDF. A defect found in the visual review is
  fixed in the stylesheet or in the table layout and the report is printed and checked again.
- A new company with other table shapes (IFRS in Plan 5) is covered by the same rules; if a table
  does not fit, the engine's budget or the cut points are what change, not the checker.
- WeasyPrint needs Pango on the machine (`libpango-1.0-0`, `libpangoft2-1.0-0`); it warns that
  HarfBuzz-Subset (`libharfbuzz-subset0`) will be required by a future version.
```

En `README.md`, sustituye:

```markdown
    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it
```

por:

```markdown
    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    sudo apt install libpango-1.0-0 libpangoft2-1.0-0         # WeasyPrint prints the PDF report with them
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it
```

En `README.md`, sustituye:

```markdown

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
```

por:

```markdown

    valor report-tables AAPL --run notes/AAPL.json      # also writes the run file the next commands read
    valor snapshot https://example.com/page --run notes/AAPL.json --tier B   # store a web source to cite
    valor render-note notes/AAPL.md notes/AAPL.json     # {{valor:...}} references -> the engine's figures
    valor check-note notes/AAPL.md notes/AAPL.json      # every number has an owner; writes AAPL.check.json
    valor render-pdf notes/AAPL.md notes/AAPL.json      # only a note that passed check-note; writes AAPL.pdf
    valor check-pdf notes/AAPL.pdf notes/AAPL.json      # tables whole, summary on pages 1-2; writes AAPL.pdfcheck.json

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
```

En `README.md`, sustituye:

```markdown
`symbol_not_mapped`): market ratios say `missing_input:price`, they are never filled in.
```

por:

```markdown
`symbol_not_mapped`): market ratios say `missing_input:price`, they are never filled in.

The report. A note is Markdown with the engine's figures written as `{{valor:<line_or_metric>:<FY>}}`
(or `{{valor:<id>}}` for a figure of today) and its tables as `{{valor-table:<name>}}`; `render-note`
turns them into anchors `<!--valor:ID@YEAR-->text<!--/valor-->` and the tables of the run, and
`check-note` finds every number that has no owner (an engine figure, a quotation checked against the
stored text of the filing or snapshot it cites with `«...» [cita: <document>, <place>]`, a date, a page,
a year) and every figure typed in by hand. The run file `report-tables --run` writes (`valor-run/1`)
holds what the checks compare with, so none of these commands needs the database or the network.
A note cannot go without the key figures (`summary_figures`) or, when the run has any, the list of
overrides (`overrides`, the judgements the figures were read with). After upgrading from an earlier
version run `valor fetch` again: a derived figure now records the concepts of its components, and a
store downloaded before cannot tell that the basis of a quarterly figure changed.
`render-pdf` prints the note with WeasyPrint only if it is the one `check-note` passed (errors
`note_not_checked`, `note_changed_since_check`, `run_changed_since_check`): the first section, «Resumen», is the summary (pages
1-2, with the marks legend), the report starts on a new page, a table is never cut across pages, and
tables of eight columns or more go on landscape pages. `check-pdf` reads the PDF back (invisible
markers, fonts, margins, footer) and lists what is wrong by `code`; any finding is exit code 1. See
`docs/decisions/0007-pdf-report-contract.md`.
```

En `README.md`, sustituye:

```markdown
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3: `render-note`, `check-note`, web snapshots, the PDF
report. Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

por:

```markdown
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3 is done for SEC companies (`render-note`, `check-note`, web snapshots, quotations checked
against the stored text, the PDF report). Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

- [ ] **Step 4: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-16"
file = "src/valor/report.py"
old = "BLOCK_BUDGET = 40"
new = "BLOCK_BUDGET = 60"
tests = ["tests/test_pdf_golden.py"]
note = "the engine lets a table grow past the page of the PDF"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "WIDE_COLUMNS = 8"
new = "WIDE_COLUMNS = 99"
tests = ["tests/test_pdf_golden.py"]
note = "the ten-year tables of real companies are printed in portrait"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}"
new = "div.tbl {{ margin: 0 0 8pt; }}"
tests = ["tests/test_pdf_golden.py"]
note = "a real table is cut across two pages"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "WIDE_TABLE_PT = 7"
new = "WIDE_TABLE_PT = 10"
tests = ["tests/test_pdf_golden.py"]
note = "wide tables of real companies no longer fit a landscape page"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-16
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; las cuatro mueren por aserción (la del `fixture`, donde el `check-pdf` de la empresa falla antes de que corra ningún test). Tarda unos dos minutos.

- [ ] **Step 5: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add tests docs README.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(report): note to checked PDF on four real companies; decision 0007 and README"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 17: La lista de overrides en vigor para la Ficha: la tabla `overrides`

La plantilla de la spec (sección 1, «Ficha») pide los «overrides used (with justification, semantic flag and interrogation verdict)», y la hoja de ruta del Plan 1 le asigna a este plan «la lista de overrides con su justificación y su marca `semantic` en la Ficha». El motor la tiene (`valor accounts` la imprime en JSON) pero no sale en `report-tables`: quien redacta la Ficha tendría que teclearla, y sus números (el id de cada override, cuántas cifras tocó) caerían en la regla 6 de `check-note` o se quedarían fuera de la Ficha. Una tabla del motor, pegada sin cambios, lo resuelve con las mismas garantías que las demás.

Decisiones fuera de la spec:

1. **Los overrides en vigor y, mientras sus cifras sigan guardadas, los retirados.** La spec dice «the Ficha lists them all». `valor override remove` solo surte efecto en el siguiente `valor fetch`: hasta entonces las cifras guardadas llevan el valor que dio el override, con su marca `J`, y la Ficha no puede callarlo. Un retirado cuyas cifras aún lo llevan sale como `retirado: N cifras lo llevan aún`, con una nota que manda volver a bajar los datos antes de imprimir; desaparece solo cuando el `fetch` las devuelve al valor mapeado. Lo que cada uno hizo a las cifras guardadas viene de `overrides.override_effects`, el mismo cálculo que ya usa `valor accounts`: `aplicado en N cifras`, o `sin efecto` con el motivo exacto del motor en una nota al pie (una errata en el concepto, un rango sin informes, un `fetch` pendiente). Nunca se dice «aplicado» sin una cifra que lo use.
2. **El veredicto del interrogatorio no está en la tabla.** Es de la skill (Plan 4) y se escribe en la nota; la tabla lo dice en su última línea para que nadie lo busque aquí.
3. **La tabla va entre `summary_figures` y las cuentas** (la Ficha es la sección 1) y solo existe si hay algún override: ninguna salida de las que ya hay cambia, y las tablas doradas de Apple, Coca-Cola, Walmart y Micron no se tocan. Lleva siete columnas, así que va en vertical, y pasa por `paged` como las demás (una lista muy larga se corta por filas en tablas completas).
4. **La justificación es texto libre de una persona:** una barra vertical rompería la tabla (`\|`) y un `<!--` abriría un comentario HTML (lo neutraliza `clean`, como en las demás tablas). Una prueba imprime la tabla con una barra y comprueba que sale en una sola celda.
5. **Una justificación larga se pesa por las líneas que ocupa** (`OVERRIDE_WRAP`, 28 caracteres por línea en la columna): `paged` corta la tabla por líneas impresas y no por filas, o una lista de justificaciones largas se desbordaría de la página aunque tuviera pocas filas. Una prueba lo fija con sesenta overrides y otra con una justificación de tres líneas.
6. **Las columnas de texto van alineadas a la izquierda** y las celdas no llevan marcas: no son cifras. El título lleva la `J`, que es lo que son.

**Files:**
- Create: `tests/test_report_overrides.py`, `tests/test_overrides_table_cli.py`
- Modify: `src/valor/report.py`, `src/valor/cli.py`, `tests/test_report.py`, `tests/test_report_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `overrides.overrides_for`, `override_effects`, `Override`; `report.paged`, `Row`, `Notes`, `clean`; `run_support.build_world`, `report_tables`; `pdfreport.build_html` (Task 14); `render-note` y `check-note` (Tasks 10 y 11).
- Produces: `report.overrides_tables(overrides: Sequence[dict]) -> dict[str, str]` (vacío sin overrides; los elementos llevan `id`, `key`, `line`, `from`, `to`, `semantic`, `reason`, `figures`, `effect`, `why`), `report.cell_text`, `EFFECT_TEXT` (con `removed`), `OVERRIDE_WRAP`, `report.row_lines` y el parámetro `wrap` de `paged` y `block_lines` (la Task 8 los dejó sin él), el nombre `overrides` en `TABLE_ORDER` (segundo) y un parámetro `overrides=()` en `report_tables`; `cli._overrides_in_force(ctx, company, facts)`. `report-tables` y su fichero de corrida llevan la tabla `overrides` cuando hay alguno.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Las tres pruebas (dos en `tests/test_report.py` y una en `tests/test_report_cli.py`) que comparan el orden con `TABLE_ORDER` aceptan ya que `overrides` falte cuando no hay ninguno (siguen pasando; son las que dejarían de pasar con el cambio del paso 3).

En `tests/test_report.py`, sustituye:

```python
    assert first == second
    assert list(first) == [n for n in TABLE_ORDER if n != "restatements"]  # none is restated here
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    no_interim = report_tables(args[0], args[1], args[2], {"available": False, "note": "x"}, None)
```

por:

```python
    assert first == second
    # none is restated here and no override is in force
    assert list(first) == [n for n in TABLE_ORDER if n not in ("restatements", "overrides")]
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    no_interim = report_tables(args[0], args[1], args[2], {"available": False, "note": "x"}, None)
```

En `tests/test_report.py`, sustituye:

```python
    order = list(report_tables(*args))
    assert order == list(TABLE_ORDER)
    assert order[order.index("accounts_cf") + 1] == "restatements"
```

por:

```python
    order = list(report_tables(*args))
    assert order == [n for n in TABLE_ORDER if n != "overrides"]
    assert order[order.index("accounts_cf") + 1] == "restatements"
```

En `tests/test_report_cli.py`, sustituye:

```python
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    assert first["company"] == "Acme Corp"
```

por:

```python
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there; `overrides`
    # only if one is in force (none here)
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    assert first["company"] == "Acme Corp"
```

Fichero `tests/test_report_overrides.py`:

```python
"""The ``overrides`` table: the judgement the sheet of the note lists, with what each one did."""

import re

from test_report import accounts_stub, compare_stub, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    OVERRIDE_WRAP,
    TABLE_ORDER,
    block_lines,
    overrides_tables,
    report_tables,
)

APPLIED = {"id": 3, "key": "acme:SubscriptionRevenue", "line": "Revenue", "from": "2019-09-30",
           "to": "2023-09-30", "semantic": False, "reason": "Tagged as an extension of us-gaap",
           "figures": 5, "effect": "applied", "why": None}
IDLE = {**APPLIED, "id": 4, "key": "acme:Typo", "semantic": True, "figures": 0, "effect": "no_effect",
        "why": "no figure uses it: check its spelling", "reason": "Wrong spelling"}
CELL_SPLIT = re.compile(r"(?<!\\)\|")

PINNED = "\n".join([
    "<!-- valor-table:overrides -->",
    "**Overrides de mapeo (J)**",
    "",
    "| Id | Clave | Línea | Periodo | Semántico | Efecto | Justificación |",
    "|---|---|---|---|---|---|---|",
    "| 3 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no | aplicado en 5 cifras "
    "| Tagged as an extension of us-gaap |",
    "| 4 | acme:Typo | Revenue | 2019-09-30 a 2023-09-30 | sí | sin efecto [1] | Wrong spelling |",
    "",
    "- [1] no figure uses it: check its spelling",
    "- Los overrides vigentes y, hasta el siguiente `valor fetch`, los retirados cuyas cifras aún los "
    "llevan; «semántico» es el que cambia lo que significa la cifra, no solo su nombre; el veredicto "
    "del interrogatorio va en la nota, no aquí",
    "<!-- /valor-table:overrides -->"])


def test_no_override_in_force_means_no_table():
    assert overrides_tables([]) == {}


def test_an_override_is_a_row_with_its_range_its_effect_and_its_justification():
    assert overrides_tables([APPLIED, IDLE]) == {"overrides": PINNED}


RETIRED = {**APPLIED, "id": 5, "figures": 3, "effect": "removed",
           "why": "undone, but the stored figures keep the value it gave"}


def test_a_retired_override_whose_figures_still_carry_it_is_listed_as_retired():
    table = overrides_tables([APPLIED, RETIRED])["overrides"]
    assert "| 5 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no " \
           "| retirado: 3 cifras lo llevan aún [1] | Tagged as an extension of us-gaap |" in table
    assert "- [1] undone, but the stored figures keep the value it gave" in table
    one = overrides_tables([{**RETIRED, "figures": 1}])["overrides"]
    assert "retirado: 1 cifra lo lleva aún [1]" in one


def test_one_figure_is_not_written_in_the_plural():
    table = overrides_tables([{**APPLIED, "figures": 1}])["overrides"]
    assert "aplicado en 1 cifra |" in table and "en 1 cifras" not in table


def test_a_pipe_in_the_justification_does_not_add_a_column():
    text = overrides_tables([{**APPLIED, "reason": "a | b"}])["overrides"]
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    assert "a \\| b" in rows[1]
    assert {len(CELL_SPLIT.split(line)) for line in rows} == {9}  # 7 cells between 8 bars + the ends


def test_a_justification_cannot_open_an_html_comment():
    text = overrides_tables([{**APPLIED, "reason": "see <!-- valor-table:x -->"}])["overrides"]
    assert text.count("<!--") == 2  # the opening and closing anchors of the table, nothing else


def test_a_long_list_is_cut_into_complete_tables_that_fit_a_page():
    many = [{**APPLIED, "id": n} for n in range(1, 61)]
    tables = overrides_tables(many)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3", "overrides_4"]  # two lines a row
    assert all(block_lines(block, OVERRIDE_WRAP) <= BLOCK_BUDGET for block in tables.values())
    assert sum(block.count("| acme:SubscriptionRevenue |") for block in tables.values()) == 60
    assert all(block.count("| Id |") == 1 for block in tables.values())  # each part has its header


def test_a_long_justification_weighs_by_the_lines_it_takes_and_cuts_the_table_before_a_page_overflows():
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters
    items = [{**APPLIED, "id": n, "reason": long} for n in range(1, 4)]
    tables = overrides_tables(items)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3"]  # one each: 50 lines apiece
    assert all(block.count("| acme:SubscriptionRevenue |") == 1 for block in tables.values())
    short = overrides_tables([{**APPLIED, "id": n, "reason": "corta"} for n in range(1, 4)])
    assert list(short) == ["overrides"]  # a short one is a row, as before
    one = tables["overrides_1"]
    assert block_lines(one) < BLOCK_BUDGET < block_lines(one, OVERRIDE_WRAP)  # the old count saw a row


def test_the_table_comes_right_after_the_summary_figures_when_there_are_overrides():
    args = (full_analysis(), accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    assert list(report_tables(*args, [APPLIED]))[:2] == ["summary_figures", "overrides"]
    assert "overrides" not in report_tables(*args)  # none in force, no table
    assert TABLE_ORDER[:2] == ("summary_figures", "overrides")
```

Fichero `tests/test_overrides_table_cli.py`:

```python
"""``valor report-tables --run`` lists the overrides in force, and a note can paste that table."""

import json
import re

import pytest
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.cli import main
from valor.notecheck import CHECK_FORMAT, note_hash, printed_numbers
from valor.pdfcheck import check_pdf
from valor.pdfreport import build_html, render_pdf
from valor.report import overrides_tables

NO_STORE = "no-store"
RUN_SHA = "a" * 64


def passing(text):
    """What ``check.json`` says of a note that passed ``check-note``, as ``check-pdf`` reads it."""
    return {"format": CHECK_FORMAT, "ok": True, "note_sha256": note_hash(text), "run_sha256": RUN_SHA,
            "printed_numbers": printed_numbers(text), "findings": []}


@pytest.fixture(scope="module")
def with_override(tmp_path_factory):
    """Apple fetched, then an override that no figure uses (the concept does not exist), then its
    run file: built once for the module."""
    root = tmp_path_factory.mktemp("override-world")
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "Typo | in the concept", "--semantic")
    path = root / "notes" / "with.json"
    answer = report_tables(root, "--run", str(path))
    return answer, json.loads(path.read_text(encoding="utf-8")), path


def test_a_company_without_overrides_has_no_overrides_table(aapl_world):
    assert "overrides" not in aapl_world.run["tables"]
    assert "overrides" not in aapl_world.answer["order"]


def test_the_override_in_force_is_listed_with_its_effect_and_its_justification(with_override):
    answer, run, _ = with_override
    assert answer["order"][:2] == ["summary_figures", "overrides"] == run["order"][:2]
    table = run["tables"]["overrides"]
    assert answer["tables"]["overrides"] == table
    assert "| 1 | us-gaap:NoSuchConcept | Revenue | 2019-09-28 a 2023-09-30 | sí | sin efecto [1] " \
           "| Typo \\| in the concept |" in table
    assert "- [1] no figure uses it" in table


def test_a_removed_override_is_no_longer_listed(with_override, tmp_path):
    _, _, path = with_override
    root = path.parent.parent
    run_cli(root, "override", "AAPL", "us-gaap:SecondTry", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "A second attempt")
    both = report_tables(root, "--run", str(tmp_path / "both.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" in both and "us-gaap:NoSuchConcept" in both
    run_cli(root, "override", "remove", "2")
    one = report_tables(root, "--run", str(tmp_path / "one.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" not in one and "us-gaap:NoSuchConcept" in one


def test_a_retired_override_is_not_hidden_while_figures_still_carry_it(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    run_cli(root, "fetch", "AAPL", "--years", "12")  # the figures are read with the override
    run_cli(root, "override", "remove", "1")  # taken back, but nothing has been fetched again
    kept = report_tables(root, "--run", str(tmp_path / "kept.json"))["tables"]["overrides"]
    assert re.search(r"\| retirado: [1-9]\d* cifras lo llevan aún \[1\] \|", kept)
    assert "- [1] undone, but the stored figures keep the value it gave" in kept
    run_cli(root, "fetch", "AAPL", "--years", "12")  # now the figures are back to the mapped value
    assert "overrides" not in report_tables(root, "--run", str(tmp_path / "gone.json"))["tables"]


def test_the_table_pasted_in_a_note_passes_check_note_and_a_changed_one_does_not(
        with_override, tmp_path, capsys):
    _, run, path = with_override
    env = {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}
    note, copy = tmp_path / "Apple (AAPL) 2026-10-22.md", tmp_path / "with.json"
    copy.write_bytes(path.read_bytes())
    both = "# Apple\n\n{{valor-table:summary_figures}}\n\n{{valor-table:overrides}}\n"
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 0
    assert json.loads(capsys.readouterr().out)["tables"]["matched"] == ["summary_figures", "overrides"]
    note.write_text(both.replace("\n\n{{valor-table:overrides}}", ""), encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 1  # the judgements cannot be left out
    (missing,) = json.loads(capsys.readouterr().out)["findings"]
    assert (missing["code"], missing["token"]) == ("table_required", "overrides")
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    note.write_text(note.read_text(encoding="utf-8").replace("2019-09-28", "2019-09-27"), encoding="utf-8")
    assert main(["check-note", str(note), str(copy)], env=env) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed")


def test_an_override_that_a_figure_uses_says_how_many_after_the_next_fetch(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    before = report_tables(root, "--run", str(tmp_path / "before.json"))["tables"]["overrides"]
    assert "sin efecto [1]" in before  # stored, but no figure was read with it yet
    run_cli(root, "fetch", "AAPL", "--years", "12")
    after = report_tables(root, "--run", str(tmp_path / "after.json"))["tables"]["overrides"]
    assert re.search(r"\| aplicado en [1-9]\d* cifras? \|", after) and "sin efecto" not in after


def test_long_justifications_are_printed_in_tables_that_each_fit_their_page(with_override):
    _, run, _ = with_override
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters a justification
    item = {"id": 1, "key": "acme:Revenue", "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30",
            "semantic": True, "reason": long, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, 4)])
    assert len(tables) == 3
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


@pytest.mark.parametrize("count, length", [(1, 100), (12, 200), (6, 600)])
def test_the_real_key_of_the_engine_does_not_take_the_table_off_the_page(with_override, count, length):
    """``us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`` is 59 characters with nowhere to
    cut: it is the key of Apple's revenue, and the tests above only used a short one."""
    _, run, _ = with_override
    reason = " ".join(["Se ajusta la línea de ingresos porque el contrato marco lo pide así."] * 9)[:length]
    item = {"id": 1, "key": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30", "semantic": True,
            "reason": reason, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, count + 1)])
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


def test_a_pipe_in_the_justification_is_one_cell_of_the_printed_page(with_override):
    _, run, _ = with_override
    html = build_html("## Resumen\n\nx\n\n## Ficha\n\n" + run["tables"]["overrides"] + "\n", run)
    assert "<td>Typo | in the concept</td>" in html
    assert html.count("<tr>") == 2  # the header and the one override
```

- [ ] **Step 2: Ejecutarlas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_overrides.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'OVERRIDE_WRAP' from 'valor.report'`.

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_overrides_table_cli.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'overrides_tables' from 'valor.report'`. Una vez escrita la tabla, estas pruebas comprueban que una empresa sin overrides no tiene tabla `overrides` y que las demás la tienen. (Tardan unos seis segundos: Apple se carga de la caché congelada.)

- [ ] **Step 3: La tabla y su conexión con el comando**

En `src/valor/report.py`, sustituye:

```python

# ``restatements``, ``latest_*`` and ``compare`` exist only when there is something to show.
TABLE_ORDER = (
    "summary_figures", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
```

por:

```python

# ``overrides``, ``restatements``, ``latest_*`` and ``compare`` exist only when there is something
# to show.
TABLE_ORDER = (
    "summary_figures", "overrides", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
```

En `src/valor/report.py`, sustituye:

```python
                 rows, extra, ends, text_columns=(4, 5))
```

por:

```python
                 rows, extra, ends, text_columns=(4, 5))


# ---- the overrides in use, for the sheet of the note ------------------------------------------

EFFECT_TEXT = {"applied": "aplicado", "no_effect": "sin efecto", "inactive": "inactivo",
               "removed": "retirado"}
# Characters of a justification per printed line of its column, measured on the portrait page (30):
# the table is cut by the lines the text takes, not by the rows, or a long justification overflows.
OVERRIDE_WRAP = 28


def cell_text(text: str) -> str:
    """Free text (a justification the person typed) as one cell: a ``|`` would add a column."""
    return clean(text).replace("|", "\\|")


def _override_row(item: dict[str, Any]) -> Row:
    def row(notes: Notes) -> list[str]:
        effect = EFFECT_TEXT.get(item["effect"], cell_text(item["effect"]))
        count = f"{item['figures']} {'cifra' if item['figures'] == 1 else 'cifras'}"
        if item["effect"] == "applied":
            effect = f"{effect} en {count}"
        elif item["effect"] == "removed":  # taken back, but figures not fetched again still carry it
            carry = "lo lleva" if item["figures"] == 1 else "lo llevan"
            effect = f"{effect}: {count} {carry} aún [{notes.ref(item['why'])}]"
        elif item.get("why"):
            effect = f"{effect} [{notes.ref(item['why'])}]"
        return [str(item["id"]), cell_text(item["key"]), cell_text(item["line"]),
                f"{item['from']} a {item['to']}", "sí" if item["semantic"] else "no", effect,
                cell_text(item["reason"])]
    return row


def overrides_tables(overrides: Sequence[dict[str, Any]]) -> dict[str, str]:
    """The mapping overrides in force (a judgement, J), one row each with its key, line, range of
    periods, whether it changes what the figure means, what it did to the stored figures and the
    justification the person gave; and a retired one while the stored figures still carry it (it
    stops mattering at the next ``fetch``). Nothing if there are none. A long list is cut between rows."""
    if not overrides:
        return {}
    extra = ["Los overrides vigentes y, hasta el siguiente `valor fetch`, los retirados cuyas cifras aún los "
             "llevan; «semántico» es el que cambia lo que significa la cifra, no solo su nombre; el "
             "veredicto del interrogatorio va en la nota, no aquí"]
    return paged("overrides", "Overrides de mapeo (J)",
                 ["Id", "Clave", "Línea", "Periodo", "Semántico", "Efecto", "Justificación"],
                 [_override_row(item) for item in overrides], extra, text_columns=range(1, 7),
                 wrap=OVERRIDE_WRAP)
```

En `src/valor/report.py`, sustituye:

```python
def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None) -> dict[str, str]:
    """Every table of the report by name, in report order."""
```

por:

```python
def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None,
                  overrides: Sequence[dict[str, Any]] = ()) -> dict[str, str]:
    """Every table of the report by name, in report order."""
```

En `src/valor/report.py`, sustituye:

```python
    built.update(restatements_tables(accounts))
    if comparison is not None:
```

por:

```python
    built.update(restatements_tables(accounts))
    built.update(overrides_tables(overrides))
    if comparison is not None:
```

En `src/valor/cli.py`, sustituye:

```python
from valor.metrics.graham import MIN_REVENUE_EUR, graham
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Source
from valor.normalise import NormaliseError
```

por:

```python
from valor.metrics.graham import MIN_REVENUE_EUR, graham
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Source
from valor.normalise import NormaliseError
```

En `src/valor/cli.py`, sustituye:

```python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison)
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
```

por:

```python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison,
                           _overrides_in_force(ctx, company, [*main_entry.facts, *interim]))
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
```

En `src/valor/cli.py`, sustituye:

```python
        out["run"] = str(path)
    _emit(out)
```

por:

```python
        out["run"] = str(path)
    _emit(out)


RETIRED_WHY = ("undone, but the stored figures keep the value it gave until the next `valor fetch`: "
               "fetch again before the report is printed")


def _overrides_in_force(ctx: Context, company: Company, facts: Sequence[Fact]) -> list[dict[str, Any]]:
    """The overrides not removed, with what each did to the stored figures, and the removed ones whose
    figures still carry them (``valor override remove`` takes effect at the next ``fetch``): the rows of
    the ``overrides`` table of the report. A retired override is never hidden while it shows."""
    every = overrides_for(ctx.store, company.company_id, include_removed=True)
    effects = override_effects([o for o in every if o.active], facts)
    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], facts)
    rows = []
    for o in every:
        if o.active:
            effect = effects[o.id]
        elif pending[o.id]["figures"]:
            effect = {"figures": pending[o.id]["figures"], "effect": "removed", "why": RETIRED_WHY}
        else:
            continue
        rows.append({"id": o.id, "key": o.key, "line": ctx.chart.line(o.line_item).label,
                     "from": str(o.from_period), "to": str(o.to_period), "semantic": o.semantic,
                     "reason": o.reason, **effect})
    return rows
```

En `src/valor/report.py`, sustituye:

```python
def block_lines(block: str) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row, and each
    note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(1 if line.startswith("| ") else text_lines(line) if line.startswith("- ")
                                else 0 for line in block.splitlines())
```

por:

```python
def row_lines(row: str, wrap: int | None) -> int:
    """The lines a table row takes: one, or with ``wrap`` (the characters of a cell per printed line)
    as many as its longest cell needs. Only a table that holds free text asks for it."""
    if wrap is None:
        return 1
    cells = re.split(r"(?<!\\)\|", row)[1:-1]
    return max([1, *(-(-len(cell.strip()) // wrap) for cell in cells)])


def block_lines(block: str, wrap: int | None = None) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row (more if its
    text wraps, see ``row_lines``), and each note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(row_lines(line, wrap) if line.startswith("| ")
                                else text_lines(line) if line.startswith("- ") else 0
                                for line in block.splitlines())
```

En `src/valor/report.py`, sustituye:

```python
          text_columns: Collection[int] = ()) -> dict[str, str]:
    """The table, or its parts when it would not fit one page:
```

por:

```python
          text_columns: Collection[int] = (), wrap: int | None = None) -> dict[str, str]:
    """The table, or its parts when it would not fit one page:
```

En `src/valor/report.py`, sustituye:

```python
        return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET
```

por:

```python
        return block_lines(render(part, name, caption, extra), wrap) <= BLOCK_BUDGET
```

En `src/valor/cli.py`, sustituye:

```python
from dataclasses import asdict, dataclass
```

por:

```python
from dataclasses import asdict, dataclass, replace
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_cli.py tests/test_report_overrides.py tests/test_overrides_table_cli.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (20 pruebas nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "    if not overrides:\n        return {}\n"
new = "    if False:\n        return {}\n"
tests = ["tests/test_report_overrides.py"]
note = "an empty list of overrides still prints a table"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return clean(text).replace(\"|\", \"\\\\|\")"
new = "return clean(text)"
tests = ["tests/test_report_overrides.py"]
note = "a pipe in a justification adds a column"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "{'cifra' if item['figures'] == 1 else 'cifras'}"
new = "{'cifras'}"
tests = ["tests/test_report_overrides.py"]
note = "one figure is written in the plural"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "\"sí\" if item[\"semantic\"] else \"no\""
new = "\"no\""
tests = ["tests/test_report_overrides.py"]
note = "a semantic override is shown as not semantic"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "        elif item.get(\"why\"):\n"
new = "        elif False:\n"
tests = ["tests/test_report_overrides.py"]
note = "an override with no effect does not say why"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "    \"summary_figures\", \"overrides\", \"accounts_is\","
new = "    \"summary_figures\", \"accounts_is\", \"overrides\","
tests = ["tests/test_report_overrides.py"]
note = "the overrides come after the accounts, not before them"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "extra, text_columns=range(1, 7),"
new = "extra,"
tests = ["tests/test_report_overrides.py"]
note = "the text columns are right-aligned like figures"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "text_columns=range(1, 7),\n                 wrap=OVERRIDE_WRAP)"
new = "text_columns=range(1, 7))"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "the overrides table is cut by rows, whatever its justifications take"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "OVERRIDE_WRAP = 28"
new = "OVERRIDE_WRAP = 1000"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "a long justification weighs one line"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return max([1, *(-(-len(cell.strip()) // wrap) for cell in cells)])"
new = "return 1"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "a row weighs one line whatever its cells hold"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return block_lines(render(part, name, caption, extra), wrap) <= BLOCK_BUDGET"
new = "return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "paged() does not pass the wrap on"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "        elif pending[o.id][\"figures\"]:\n"
new = "        elif False:\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override whose figures still carry it is left out of the Ficha"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "\"effect\": \"removed\", \"why\": RETIRED_WHY}"
new = "\"effect\": \"applied\", \"why\": RETIRED_WHY}"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override is listed as if it were in force"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "            carry = \"lo lleva\" if item[\"figures\"] == 1 else \"lo llevan\"\n"
new = "            carry = \"lo llevan\"\n"
tests = ["tests/test_report_overrides.py"]
note = "a retired override with one figure is said in the plural"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    effects = override_effects([o for o in every if o.active], facts)\n"
new = "    effects = override_effects([o for o in every if o.active], [])\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the effect of an override is computed over no figures"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    every = overrides_for(ctx.store, company.company_id, include_removed=True)\n"
new = "    every = overrides_for(ctx.store, company.company_id)\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the retired overrides are not even asked for"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "        elif pending[o.id][\"figures\"]:\n"
new = "        elif True:\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override that no figure carries any more is still listed"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], facts)\n"
new = "    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], [])\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the figures a retired override still touches are looked for in no figures"

[[mutation]]
task = "p3-17"
file = "src/valor/pdfreport.py"
old = "td.long, th.long {{ overflow-wrap: anywhere; }}"
new = ""
tests = ["tests/test_overrides_table_cli.py"]
note = "the real key of an override takes the table off the page"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-17
```

Esperado: diecinueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 16, by error 3, unknown 0`. Tres salen `KILLED (error: KeyError)`: las que hacen desaparecer de la Ficha al override retirado que aún llevan las cifras (no se pide, se omite o se busca en cero cifras); la prueba pide la tabla `overrides` y, sin ese override, la empresa de la prueba no tiene ninguna (`KeyError: 'overrides'`), que es justo lo que el mutante esconde.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the overrides in force as a table of the report, for the sheet of the note"
```

Esperado: ningún `failed` y `ruff` sin salida.


---

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Quién lo recoge |
|---|---|
| La skill: redactar la nota con referencias `{{valor:…}}`, la plantilla en español, la investigación cualitativa, el interrogatorio, «Lo que no sé» y el veredicto de cada override. Este plan deja los comandos con las interfaces de la spec; la skill los llama. | Plan 4 |
| La revisión visual del PDF (renderizar cada página a PNG, mirarla, arreglar la hoja de estilos o la tabla y volver a imprimir). `check-pdf` hace lo que el código puede ver; la legibilidad no. | Plan 4 (la skill) |
| Explicar bajo un `✓J` las notas de juicio del motor (`floor_binds`, `left_out:AAAA`, `basis_break:…`): cambiaría los bytes de todas las tablas ya fijadas (Task 7, decisión 4). | Plan 4, dentro de «Lo que no sé», sin tocar las tablas |
| El nivel 3-4 de la fuente en `[externa, no verificada: …]`: la spec lo pide, `check-note` solo exige una URL (Task 11, decisión 5). El nivel lo registra `snapshot`; juzgar la fuente es de la skill. | Plan 4 |
| La cobertura de intereses de la tabla de ocho cifras del resumen: el motor la calcula anual, no LTM, y sobre Apple sale «—»; los CAGR a diez años de ingresos y BPA también salen «—» cuando faltan años. La spec no pide inventarlos. | Plan 4 al escribir el resumen (lo que no hay se dice), o un plan de métricas si Josemi quiere la cobertura LTM |
| La leyenda de las marcas (`marks.LEGEND`) está en inglés y el informe va en español; el PDF la imprime tal cual. Traducirla cambia la salida de `valor accounts --table` y las pruebas que la fijan. | Plan 4 (decide con la plantilla) |
| Una tabla acotada (`summary_figures`, `market`, `graham`, `latest_*`, `compare`, `metrics_stability`) que algún día no cupiera en una página: hoy `check-pdf` la rechazaría con `table_split` y el motor no la parte (Task 8, decisión 4). | Quien la ensanche, con su prueba de `block_lines` |
| WeasyPrint distinto de la 70.x o una tipografía distinta de DejaVu Sans 2.37: hay que volver a medir las 43 líneas por página apaisada y el `BLOCK_BUDGET` (Task 14, decisión 3). | Quien suba la versión (la decisión 0007 dice cómo) |
| Empresas fuera de la SEC (IFRS, ESEF, páginas de un informe en PDF de la UE, `snapshot` de fuentes europeas), la moneda que no es USD en el informe. | Planes 5 y 6 |
| El servidor MCP de solo lectura (`render-note` y `check-note` entre sus operaciones) y Pluxee como prueba final con la comparación ciega. | Plan 7 |
| Hermes (fase 2): usa solo `check-pdf`; su revisión visual es de su propia spec. | Fase 2 |
| Tres punteros del libro del Plan 2 que no son de los siete: si las series de ganancias y dividendos de Graham se muestran, que la nota lea `latest_note` (`report-tables` ya la emite y nada la traslada a la nota) y que `leases_inside_debt` tiene dos significados. | Plan 4, al escribir la plantilla |
| Un año suelto (`Emplea a 2000 empleados`, `El beneficio fue 2050`) pasa como año: es lo que define la spec (un entero de cuatro cifras entre 1990 y 2100 sin unidad). Se podría exigir una preposición de fecha delante. | Plan 4 (la revisión de la skill mira los años que no son fechas) |
| Un número de página (`p. 1200`) no se acota con el número de páginas del documento citado. | Plan 4 |
| `_section` toma como principio de sección cualquier línea que empiece por «Item N»: una referencia cruzada («Item 1A. Risk Factors») en mitad del Item 7 abre una sección falsa. El efecto es pequeño (la cita sí está en el documento) y la sección citada puede ser la equivocada. | Quien endurezca la regla 3 (exigir que el encabezado sea la línea entera) |
| Las tablas escritas a mano en la prosa (sin cifras, que las cifras no pasarían) no se protegen: ni van enteras ni se ponen apaisadas por ancho, así que una de 30 filas puede partirse entre páginas. Envolverlas exige decidir cómo se agrupan los encabezados en las páginas apaisadas, que hoy solo sabe hacer el motor con las suyas. | Plan 4 (la skill no las escribe: las tablas son del motor) |
| `snapshot` guarda la URL pedida, no la final tras las redirecciones, y no pone tope al tamaño de lo que descarga; arreglarlo toca `http.py`, que usa también la SEC. | El plan que toque `http.py` (Plan 5) |
| La Task 3 cambia los bytes de seis tablas de Apple y de Coca-Cola (solo notas y pies), y la suite no las fija celda a celda: una aserción dorada sobre la nota de «ROIC medio» y de «Deuda financiera neta / EBIT» la dejaría fija. | Quien toque `summary_figures` |
| Los números de la plantilla (`5 fuentes`, `7 pruebas`, `7 criterios`, `15 puntos de Fisher`) se liberan en cualquier contexto: `Los 5 fuentes de ingresos crecieron` pasa (Task 11, decisión 4). Atarlos a las líneas exactas de la plantilla exige que la skill las fije. | Plan 4 (la plantilla) |
| `check-note` y `check-pdf` leen la corrida dos veces (`load_run` y `sha256_file`): si el fichero cambia entre las dos lecturas, el hash no es el de lo que se comprobó. No es del modelo de amenazas (el siguiente `render-pdf` y el siguiente `check-pdf` vuelven a calcular el hash y lo comparan), pero se arregla calculándolo sobre los bytes que se parsearon. | Quien toque `runfile.py` |
| Las cifras de una URL desnuda (`Ver https://example.com/ventas-394328-M`) no se comprueban, porque `check-note` blanquea las URL, pero se imprimen: entran en `printed_numbers`. Es la regla de las URL, no un hueco de `check-pdf`. | Plan 4 (decide si la plantilla prohíbe las URL desnudas) |
| Las entidades con nombre (`&amp;`) salen en el PDF como se teclean, sin decodificar: es el precio de no decodificar las numéricas (Task 14, `_md()`). No llevan cifras. | Plan 4: que la plantilla le diga a la skill que escriba el carácter |
| Un nombre que lleva una o dos cifras tras una letra (`ROCE45`, `top-10`, `USD39`) no es un número para `check-note` ni para `check-pdf`; tres o más (`USD394`) sí lo son. Un año seguido de una unidad que no está en la lista pasa como año. | Plan 4 (la revisión de la skill mira estas frases) |
| `check-pdf` da falsos positivos, del lado seguro, en tres casos que ninguna nota del plan produce: una lista ordenada que numera todos sus elementos con `1.` (la impresora escribe 1., 2., 3.: hay que numerarla), una tabla del motor que se parte entre páginas (WeasyPrint repite el encabezado y sus años salen dos veces; ya es `table_split`) y una cifra que una celda estrecha parta en dos líneas (`overflow-wrap`; solo las palabras largas sin cifras pueden partirse). | Quien los encuentre en una nota real |
| Una palabra larga en un párrafo (una URL de 120 caracteres) se sale del margen derecho: es `text_outside_margins`, no un número sin dueño. | Plan 4 (la skill la pone en un enlace) |

## Autorrevisión

**1. Cobertura de la spec.** Cada requisito de las secciones que este plan implementa tiene tarea:

| Spec | Tarea |
|---|---|
| Note check, regla 1 (tabla del motor, byte a byte) | 9 (la corrida guarda las tablas), 11 (`table_changed`) |
| Regla 2 (referencia → ancla (línea, año), cifra dentro del redondeo; el número correcto de la línea o el año equivocado falla; sin ancla cae en la regla 6) | 9, 10, 11 (`anchor_wrong_year`, `anchor_wrong_line`, `anchor_value`) |
| Regla 3 (cita literal en la página o sección citada) | 12 (snapshots), 13 |
| Regla 4 (`[externa, no verificada: …]` permitida y contada) | 11 (el nivel de la fuente queda fuera: «Lo que este plan deja fuera») |
| Regla 5 (fechas, páginas, números de la plantilla; un año es un entero de cuatro cifras entre 1990 y 2100) | 11 (`tokens.py`) |
| Regla 6 (todo lo demás falla, con el token y su línea); sin imágenes ni entidades que escriban cifras sin leerse, y con las tablas obligatorias | 11 |
| El resultado se guarda junto a la nota y cuenta cuando se ha visto rechazar | 11 (`<nota>.check.json`, notas sembradas), 13, 16 |
| `render-note`: sustituir cada referencia por el valor y la marca, dejando un ancla | 10 |
| Instantáneas web («Snapshots»: texto normalizado, URL, fecha, fecha de publicación, nivel; lo no almacenable no se cita) | 12 |
| PDF: se genera solo de la nota final comprobada; `check-pdf` compara el hash con `check.json` | 14 (`note_not_checked`, `note_changed_since_check`, hash en las palabras clave), 15 |
| PDF: A4, tipografía incrustada, número de página, compañía y fecha en el pie, leyenda de las marcas en el resumen | 14 (maqueta), 15 (`fonts_not_embedded`, `footer_wrong`, `legend_missing`) |
| El resumen: como mucho dos páginas, primera sección «Resumen», el informe empieza en página nueva | 14, 15 (`summary_too_long`, `summary_not_first_page`, `report_not_on_fresh_page`) |
| Ninguna tabla se parte; las de diez años, apaisadas; la que no cabe, partida por el motor en límites contables, cada parte completa | 8 (el motor), 14 (CSS y páginas apaisadas), 15 (`table_split`, `wide_table_in_portrait`), 16 (sobre cuatro empresas reales) |
| `check-pdf`: anclas de inicio y fin en la misma página; nada fuera de márgenes; ninguna página en blanco; ningún encabezado como última línea; el mapa tabla → página en `.pdfcheck.json` | 14 (anclas), 15 |
| Los cuatro fallos sembrados del PDF (tabla a caballo, resumen una línea de más, tabla de diez años en vertical, PDF de otra nota) y su versión arreglada | 15 |
| La segunda puerta: `check-pdf` falla con un número del PDF que `check-note` no contó (`pdf_number_unowned`), aunque `check-note` esté ciego | 11 (`printed_numbers`), 15 |
| Los siete fallos sembrados de la nota (número inventado, el correcto en otro año o en otra línea, un dígito traspuesto, cita que no está, número sin citar, «2.050 M€» como año) | 11 y 13 |
| Interfaces (`render-note`, `check-note`, `render-pdf`, `check-pdf` con esos argumentos) | 10, 11, 14, 15 (más `snapshot` y `report-tables --run`, que la spec no lista: 9 y 12) |
| La Ficha: overrides usados con su justificación y su marca `semantic` (también los retirados cuyas cifras aún los llevan) | 17 |
| Último periodo en el informe (spec «Latest period») | 7 (`latest_balance`, `latest_market`; el resto ya estaba) |
| Los siete pendientes del Plan 2 | 1 a 8 |

**2. Búsqueda de huecos.** Sobre el texto ensamblado se buscaron las marcas de relleno habituales (pendientes sin rellenar, «igual que la tarea N», los huecos de cifras que dejaba esta redacción) y no queda ninguna; ningún paso dice «escribe las pruebas» sin el código, y cada bloque de código de cada tarea se aplicó con un programa estricto (un ancla que no aparece exactamente una vez es un error) sobre el árbol que dejan las anteriores. La única parte que una persona hace a mano es copiar los dos `.ttf` del paquete `fonts-dejavu-core` (Task 14, paso 3), con su `sha256sum` para comprobarlos: un binario no cabe en un plan.

**3. Coherencia de nombres y tipos entre tareas.** Cada nombre que una tarea consume lo define una anterior y aparece una sola vez como definición: `paged`, `block_lines`, `BLOCK_BUDGET` (8) → `overrides_tables` (17) y las pruebas de la 16; `load_run`, `write_json`, `check_path`, `RUN_FORMAT` (9) → 10 a 15; `ANCHOR`, `TABLE_BLOCK`, `line_of` (10) → 11, 13, 14; `CHECK_FORMAT`, `note_hash`, `Finding` (11) → 13, 14, 15; `Source`, `occurs`, `verify` (13) → `notecheck._citations`; `PageMap`, `read_page_map`, `Line`, `read_lines` (14) → 15; `WIDE_COLUMNS`, `columns_of` (14) → 15; `FOOTER_PT`, `HEADING_PT`, `MARGIN_MM`, `LEGEND_TITLE` (15, en `pdfreport`); `printed_numbers` y `numeric_tokens` (11) → 15 (y el campo `printed_numbers` de `check.json`); `mark_long_cells` (14), que la prueba de la clave real de la 17 ejerce a través de `render_pdf`; `build_html` (14) → 17; `REQUIRED_TABLES` (9) → `notecheck` (11); `run_sha256` (11) → `_checked` (14) y `check_pdf` (15). Los códigos de error y de hallazgo que una tarea cita de otra están en la tabla de su tarea. Como cada tarea se reejecutó sobre el código de las anteriores y la suite completa quedó en verde al final, un nombre mal escrito entre tareas habría roto una importación.

**4. Review Focus.** Las siete entradas tienen su prueba en la tarea que posee el código, con el nombre exacto de la función (comprobado: existen en los fragmentos de las Tasks 9, 11, 12, 13, 14, 15 y 17). Seis de las siete tienen además una fila de mutación que las hace morir: la 1, «a note edited after its check is printed» y «a note whose check failed is printed» (Task 14); la 3, «an empty note is reported as having no summary» y «a note that is only its summary is printed» (Task 14); la 4, «the SEC contact address goes to any website» (Task 12); la 5, «a run file of another company is overwritten» (Task 9); la 6, «a picture of the note is drawn in the PDF», «a numeric entity of the note is decoded in the PDF», «the PDF may fetch from the network» y «a note is printed against a run file made after its check» (Tasks 11 y 14); la 7, «a retired override whose figures still carry it is left out of the Ficha» (Task 17) y «a note without a required table passes» (Task 11). La 2 (tipografía de una cita) la fijan las pruebas de la Task 13 y sus quince filas de mutación cubren el resto de la regla 3 (documento desconocido, página inexistente, texto cambiado, secciones, comentarios).
