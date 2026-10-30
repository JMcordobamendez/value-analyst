# Revisión de la Task 15 (`valor check-pdf`), commit 84af3a4 frente a df07b70

## Veredicto

**COMPLIANT. APPROVED.** Críticos 0, Importantes 0, menores 4.

Se revisó en una copia (`git archive 84af3a4`), sin tocar el repositorio ni `wt-mut`. `tests/test_pdfcheck.py` y `tests/test_check_pdf_cli.py` pasan (44 passed) y `ruff check src tests` no da avisos. No se ejecutó la suite completa.

## Reglas y códigos

Los 18 códigos del brief existen en `src/valor/pdfcheck.py`. Aparecen en las pruebas `note_not_checked`, `pdf_without_note_hash`, `note_hash_differs`, `run_changed_since_check`, `summary_missing`, `summary_not_first_page`, `summary_too_long`, `report_missing`, `report_not_on_fresh_page`, `legend_missing`, `table_split`, `table_anchor_missing`, `wide_table_in_portrait`, `fonts_not_embedded`, `text_outside_margins`, `blank_page`, `heading_ends_page` y `footer_wrong`.

También existen y se prueban `pdf_number_unowned`, `pdf_image_found` y `pdf_unreadable`.

Un marcador que falta es un hallazgo y no una excepción. `check_pdf` exige `run_sha256`; sin él da `TypeError`. El veredicto se guarda siempre, salvo en `pdf_unreadable`, `io` y `run_file`, como pide el brief. La salida es 1 con `pdf_check_failed`.

`tools/mutations.toml` tiene 35 filas `p3-15`, como dice el informe. No volví a ejecutar la mutación.

## Los cuatro fallos sembrados

Cada uno tiene prueba que lo rechaza y comprueba que la versión arreglada pasa:

- **Tabla partida entre páginas:** `table_split`, con la tabla `b` y páginas distintas. El PDF partido repite la cabecera, y por eso salen además dos `pdf_number_unowned` (esperado).
- **Resumen una línea más largo:** `longest_summary_that_fits` busca el límite. N líneas pasan y N+1 dan `summary_too_long`, con resumen en `[1, 3]` y informe en 4.
- **Tabla de diez años en vertical:** `wide_table_in_portrait` desde 8 columnas (parametrizado en 7 y 8). Usa `WIDE_COLUMNS` importado por nombre, así que un renderizador que lo cambie no engaña al comprobador.
- **PDF de otra nota:** `note_hash_differs`. En el CLI se guarda el veredicto con `ok:false`.

## Segunda puerta (números de la página)

Probé unas 40 notas realistas con `check_note` y `check_pdf` sobre el PDF real. Ninguna produjo falso positivo ni hueco.

- **Markdown corriente:** definiciones de referencia, enlaces con título, autoenlaces, `<sup>` y `<br>`, bloques HTML, `&nbsp;`, bloques de código, setext, listas ordenadas empezadas en 3 o anidadas, notas al pie, tablas con `\|`, rangos, fechas, puntos suspensivos y dígitos Unicode.
- **Comentarios `<!-- -->`:** en párrafo, en línea propia, en lista, en fence, en código inline, en encabezado, en cita, en celda de tabla, multilínea, dobles, `<!-->` y `<!--->`, y dentro de un enlace.
- **Holgura del contador:** para cada nota calculé, número a número, el conteo de la nota menos lo que imprime la página. En todas fue cero, tanto por exceso como por defecto, así que `printed_numbers` no deja holgura que pueda blanquear un número ajeno.
- **Comentario sin cerrar:** el renderizador lo rechaza con `PdfError`.
- **Falla cerrado:** con `check.json` ausente, ilegible, con `ok:false`, sin `printed_numbers` (formato antiguo) o con `printed_numbers` en forma de lista, el resultado es `note_not_checked`.
- **Hash de la corrida:** si no coincide o falta, `run_changed_since_check`.
- **Imágenes:** `pdf_image_found`.

No encontré una ruta realista, con nota de persona o de LLM o con salida normal de `render-pdf`, que deje pasar un número sin dueño.

## Desviaciones

1. **m-7, marcador solo a `MARKER_PT` (0,1 pt) y solo con marcadores (`is_marker_span`):** sólida. Un marcador escrito a mano en la nota sale a 9 pt, no ancla nada y sus dígitos cuentan. Hay una prueba y una fila de mutación.
2. **`table_base` para `compare_N`:** sólida y probada con la fila de mutación.
3. **`legacy_numbers` y `lax_printer` en lugar de las pruebas ciegas:** equivalen a lo que el brief quería ver. La versión antigua de check-note (comentarios anidados) deja pasar la nota, el renderizador relajado imprime entidades e imágenes, y la página delata los números. Se pierde la prueba contra el `check_note` actual con monkeypatch, pero el endurecimiento de `printview` y del renderizador lo explica.
4. **m-10 como residuo seguro:** acepto. El exceso nunca se informa, la línea ancha falla con `text_outside_margins` y la cifra cortada con `pdf_number_unowned`.

## Menores

**m-1. `footer_wrong` acepta un prefijo del total (`src/valor/pdfcheck.py`, `_page_findings`).** Comprueba `piece in text` con `"pág. N de M"`. Un pie "pág. 1 de 30" en un PDF de 3 páginas contiene "pág. 1 de 3" y pasa.
- *Reproducción:* `synthetic` con pies `pág. {p} de 30` en 3 páginas da cero `footer_wrong`.
- *Arreglo:* comparar con una regex con límite de palabra (`rf"pág\. {n} de {total}\b"`) o con igualdad sobre el trozo del pie. No afecta a PDFs de `render-pdf`.

**m-2. `legend_missing` se satisface con cualquier línea del resumen que contenga "Marcas." (`_summary_findings`).** Es una búsqueda de subcadena entre las páginas del resumen.
- *Reproducción:* con `legend_html` vacío y un resumen "Estas son nuestras Marcas. Más texto." no hay hallazgo.
- *Arreglo:* exigir la línea con la leyenda completa (el título en negrita al inicio de la línea) o un marcador propio de la leyenda.

**m-3. Una tabla sin ningún marcador, o con un nombre que no está en la corrida, no se reporta.**
- *Sin marcadores:* `_table_findings` solo recorre los nombres de los marcadores presentes, así que una tabla con inicio y fin perdidos no genera `table_anchor_missing`. `check.json` trae `tables.matched`, con el que se podría exigir que cada tabla tenga ancla.
- *Nombre desconocido:* con un nombre ausente de `run.tables` y de `table_base`, `columns_of("")` da 0 y se omite `wide_table_in_portrait`. Con `WIDE_COLUMNS=99` y una corrida sin esa tabla, `check_pdf` devuelve `[]`.
- *Alcance:* `check-note` ya rechaza ese caso con `table_unknown`, y el renderizador no deja de escribir anclas, así que es solo defensa en profundidad.
- *Arreglo:* emitir hallazgo cuando una tabla de `tables.matched` no tenga ancla o cuando el nombre no se resuelva.

**m-4. Un veredicto antiguo sobrevive junto a un PDF ilegible.** Si alguien sobrescribe el PDF con basura sin pasar por `render-pdf`, `check-pdf` falla con `pdf_unreadable` sin guardar nada, y el `.pdfcheck.json` anterior (`ok:true`) queda junto al fichero. Lo atenúa que `pdf_sha256` no coincide, y el brief fija esta conducta (decisión 7). Lo señalo solo como cabo suelto. Se arregla borrando o sobrescribiendo el veredicto con `ok:false` en ese error.
