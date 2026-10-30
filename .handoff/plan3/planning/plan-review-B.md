# Revisión B del Plan 3 (informe): tareas 9 a 17

Plan: `docs/superpowers/plans/2026-10-23-value-analyst-plan3-report.md` (10459 líneas), sobre `main` en `3495dfd`.
Spec: `docs/superpowers/specs/2026-10-21-value-analyst-design.md`. Revisor A (tareas 1-8): `plan-review-A.md`.
Mi parte: cabecera, Global Constraints y Review Focus, y las tareas 9 (corrida y referencias), 10 (`render-note`),
11 (`check-note`), 12 (`snapshot`), 13 (regla de citas), 14 (`render-pdf`), 15 (`check-pdf`), 16 (aceptación) y
17 (tabla de overrides).

## Veredicto

**Aprobable con cambios.** La arquitectura es buena y el código del plan funciona tal como está escrito: apliqué
las 17 tareas a una copia de trabajo (189 bloques, 0 anclas fallidas), la suite completa da 2733 pruebas en verde
(la cifra que promete el plan), `ruff` limpio y las filas de mutación que he corrido matan todas. Pero el `check-note`
que el plan construye tiene **dos huecos por los que un número inventado pasa sin verificar** (C1, C2) y otros
seis que dejan imprimir en el PDF algo que el verificador no vio (I1 a I6). Los dos críticos son baratos de cerrar
(una expresión regular y tres pruebas que hoy fijan el defecto) y conviene cerrarlos antes de ejecutar la Task 11,
porque la Task 13, la 14 y la 16 se apoyan en ella.

## Recuento

| Gravedad | Número |
|---|---|
| Crítico | 2 |
| Importante | 6 |
| Menor | 7 |

## Método

- Extraje los 189 bloques de código del plan con un programa estricto (cada ancla debe aparecer exactamente una
  vez) y los apliqué sobre copias de `src/` y `tests/` bajo el scratchpad de la sesión. El repo no se ha tocado
  salvo este fichero.
- Ejecuté la suite entera (2733 pruebas; `VALOR_REQUIRE_GOLDEN=1`) y las filas de mutación `p3-9` a `p3-17` con
  `tools/mutate.py` sobre esas copias.
- Escribí 12 experimentos contra el `check_note`, `render_pdf` y `check_pdf` resultantes del plan (los números
  de abajo salen de ellos). Donde propongo un arreglo, lo probé en una copia aparte y anoto qué pruebas del plan
  tendrían que cambiar.
- "Comprobado" = lo ejecuté o lo leí en el código. "Sospecho" = lo deduzco y no lo ejecuté.
- No leí `~/.config/valor/config.toml`, no usé red (el único servidor fue uno en `127.0.0.1` para el
  experimento de la imagen, ya parado) y no toqué la Raspberry.

## Hallazgos Críticos

### C1. Un número pegado a letras no es un número: `12B`, `30bps`, `15pp`, `250MM`, `$12K` pasan

- **Plan:** Task 11, `tokens.py`, líneas 5131-5142 (`UNIT` y la mirada hacia delante final de `NUMBER`).
  La regla `(?:(?=[ \t]?{UNIT})|(?![\w]))` exige que el número vaya seguido de una unidad de la lista o de algo
  que no sea carácter de palabra. Si pegas letras que no están en la lista, el token no se genera y la regla 6
  no llega a ver el número. La prueba `test_names_that_contain_digits_are_not_numbers` (plan 4730-4736) fija
  ese comportamiento a propósito para `1A`, `10-K` y `Q3`, pero lo extiende a cualquier sufijo.
- **Comprobado** (experimento 1, `check_note` del plan):
  - `Una deuda de 12B USD.` : `ok=True`, ningún hallazgo.
  - `Subió 30bps, 15pp, 250MM y $12K.` : `ok=True`, ningún hallazgo.
  - Con espacio (`12 B USD`) sí falla (`uncited=['12']`), así que la protección depende de un espacio.
  - Línea base: `El ROCE fue 42,7 %.` falla como debe.
- **Por qué importa:** son las formas en que un modelo escribe cifras en inglés (`12B`, `30bps`, `250MM`). El
  propósito de la spec (regla 6: "anything else fails") es que ninguna cifra llegue al informe sin fuente.
- **Corrección propuesta (probada en copia):** en `NUMBER` sustituye la última mirada por `(?!\d)`, de modo que una
  racha de dígitos es siempre un número, y deja `10-K`/`20-F` por su mirada `(?!-[A-Za-z])` y `Q3`/`COVID-19` por
  el `(?<![\w.,])` del principio. Lo que hoy salva `1A` (Item 1A, clase 1A) pasa a una lista explícita de
  identificadores con contexto: `\b(?:clase|class|item|parte|part|nota|note|apartado|sección|section) \d+[A-Za-z]?\b`
  como un patrón `ALLOWED` nuevo. Con esto el experimento 1 da `12`, `30`, `15`, `250` y `12` como `uncited_number`.
  Cambian dos pruebas del plan: el caso `la clase 1A` de `test_names_that_contain_digits_are_not_numbers`
  (4730-4736) pasa a comprobarse con `allowed_spans` o con `check_note`, y hay que añadir un caso `12B`, `30bps`,
  `$12K` que hoy falla. Añadir una fila de mutación que vuelva a poner la mirada vieja.

### C2. Los patrones de "números de plantilla", páginas y listas permiten más de lo que nombran

- **Plan:** Task 11, `tokens.py`, líneas 5196-5203 (`TEMPLATE_NUMBERS` y `ALLOWED`) y pruebas 4739-4750.
  `allowed_spans` perdona **todo el texto** que cubre el patrón, no solo el número de dentro. Tres formas:
  - `(?m)^#{1,6} .*\b10 años\b` perdona la línea de encabezado entera: cualquier número del encabezado queda
    libre si la frase acaba en "10 años".
  - `\bde 7\b`, `\b5 fuentes\b`, `\b15 puntos\b` valen en cualquier sitio de la nota, aunque no sea la plantilla.
  - `\[\d+\]` perdona cualquier número entre corchetes, y `\bpp?\. ?\d+` cualquier número de página.
- **Comprobado** (experimentos 1 y 8, `check_note` del plan, todos con `ok=True` y cero hallazgos):
  - `## Ingresos de 394.328 M€ y ROCE 45 % en 10 años` (dos cifras inventadas en un encabezado).
  - `El ROCE medio es de 7 %.` y `La deuda es de 7 M€.`
  - `El margen subió 15 puntos.`
  - `Ingresos [4500] M€ y [99].`
  - `Los ingresos (p. 450) fueron altos.` (página que no existe en ningún documento).
- **Por qué importa:** la spec (regla 5) dice "dates, page numbers and the template's fixed numbers: allowed by
  pattern"; el planner lo recoge en la decisión 4 como una lista corta y explícita ("añadir uno es una decisión del
  que toca la plantilla, no una sorpresa del que redacta"). Con patrones que dejan pasar el contexto, la lista
  no es corta ni explícita: es una puerta lateral hacia la regla 6.
- **Corrección propuesta (probada en copia):** que cada patrón de plantilla marque **solo el número**, con un grupo de
  captura, y que `allowed_spans` use `m.span(1 if p.groups else 0)`:
  `\bde (7) (?:criterios|pruebas)\b`, `\b(7) criterios\b`, `\b(5) fuentes\b`, `\b(15) puntos del método\b`,
  `(?m)^#{1,6} [^\n]*?\b(10) años\b`; y acotar los corchetes a `\[\d{1,2}\]`. Con esto el experimento da
  `ok=False` y señala `7`, `4500`, `394.328`, `45` y `15`. Las páginas (`p. 450`) siguen pasando: ver M2.
  Cambian dos pruebas: `test_dates_pages_and_the_numbers_of_the_template_need_no_source` (4739-4750) usa hoy las
  frases sueltas "de 7", "5 fuentes" y "15 puntos"; hay que reescribirlas con la frase exacta de la plantilla, y
  añadir los casos de arriba como rechazados. Sin un caso así la mutación "ensanchar el patrón" sobrevive hoy.

## Hallazgos Importantes

### I1. Un marcador `[externa, no verificada: …]` cruza líneas y párrafos: una sola apertura sin cierre cubre media nota

- **Plan:** Task 11, `notecheck.py`, línea 5252 (`EXTERNAL = re.compile(r"\[externa, no verificada:([^\]]*)\]")`)
  y `_externals`, 5499-5511. `[^\]]*` incluye saltos de línea, así que el marcador se cierra en el siguiente `]` de
  la nota, esté donde esté, y la función lo trata como un solo marcador cuya URL es la que aparece en el
  interior. El contrato del plan (decisión 5, línea 4671) dice que el marcador "cubre la frase en la que termina,
  desde el final de la frase anterior de la misma línea"; esa promesa se rompe si el marcador ocupa varias líneas.
- **Comprobado** (experimento 1):
  - `Ver [externa, no verificada: https://x.org/a` + línea en blanco + `El ROCE fue 42,7 % y el margen 99,9 %.` +
    línea en blanco + `fin] ok.` : `ok=True`. Las dos cifras quedan libres.
  - La versión sin cerrar: un `[externa, no verificada: https://x.org/a` seguido más abajo de una nota al pie
    `- [1] algo` también pasa, con `42,7 %` por medio.
- **Corrección propuesta (probada en copia):** `EXTERNAL = re.compile(r"\[externa, no verificada:([^\]\n]*)\]")` y un
  hallazgo `external_unclosed` para `STRAY_EXTERNAL = re.compile(r"\[externa\b[^\]\n]*(?:\]|$)", re.M)` que no case
  con `EXTERNAL`, igual que ya hace el plan con `STRAY_CITA` para las citas (6950). Con ello el experimento 1
  (casos A y A2) da `uncited_number` en `42,7` y `99,9`. Añadir una prueba y una fila de mutación.

### I2. La regla de citas compara por subcadena, sin límites de palabra, y la elipsis acepta trozos sueltos

- **Plan:** Task 13, `citations.py`, `ELLIPSIS` (6956), `_pieces` (7003), `occurs` (7007-7015) y la prueba
  `test_an_ellipsis_lets_the_pieces_be_apart_but_in_order` (línea 6661). `occurs` usa `haystack.find(piece)`: una
  cita que es prefijo de una cifra del documento ("8" dentro de "8.5%") o un fragmento a mitad de palabra cuenta
  como literal. Y la elipsis (`…`, `...`, `[...]`) permite unir **cualquier** número de trozos, de cualquier tamaño,
  en orden.
- **Comprobado** (experimento 1, documento de pruebas con "Our net sales increased 8.5% in 2023" y "employees were 4500"):
  - `«our net sales increased 8» [cita: …, Item 1A]` : `ok=True`. La cita acorta 8,5 % a 8.
  - `«net sales … 4500» [cita: …, Item 1A]` : `ok=True`. Une dos frases del documento que no son consecutivas ni
    dicen lo que la cita sugiere.
  - Con trozos de una palabra (`«our … 1 … 2 … 99»`) falla solo porque el 99 no está en el documento: la regla no
    pone ningún mínimo al tamaño de un trozo.
- **Por qué importa:** la regla 3 de la spec dice "the quoted string must occur in the cited document's text". Una
  cita con cifras es justo donde el modelo adapta el número; que `8` valga por `8.5` es un número inventado que
  pasa por literal.
- **Corrección propuesta (probada en copia):** en `occurs`, buscar cada trozo con límites
  (`(?<![\w.,])` + `re.escape(piece)` + `(?![\w]|[.,]\d)`) y, si hay más de un trozo, exigir que cada uno tenga
  al menos tres palabras (`len(piece.split()) >= 3`). Con esto D1, D2 y D3 fallan con `citation_quote_not_found` y la
  cita real sigue pasando. La prueba de la línea 6661 usa el trozo suelto `unknown` tras `…`, así que hay que
  cambiarla (un trozo de tres palabras o más) y añadir los dos casos rechazados. Falta además una fila de
  mutación para el límite de palabra.

### I3. El `check.json` no está atado a la corrida: se imprimen cifras viejas con la fecha nueva

- **Plan:** Task 11, `CheckResult.as_dict` (5292-5295: guarda `note_sha256`, `engine` y `run_as_of`, pero ningún
  hash de la corrida) y Task 14, `_checked` (8228-8243: compara solo `ok` y `note_sha256`) y `cmd_render_pdf`
  (8246-8262). `report-tables --run` sobrescribe el mismo fichero de corrida; la nota queda igual, el
  `check.json` viejo sigue "valiendo", y el PDF sale con las tablas de la nota (las antiguas) y el pie de la
  corrida nueva.
- **Comprobado** (experimento 7): nota con la tabla `summary_figures` (`ROCE medio 31,2 % ✓`) comprobada contra la
  corrida 1; se regenera la corrida con otra cifra (18,0 %) y otra fecha (2026-11-30); `render-pdf` imprime sin
  quejarse, `check-pdf` da `ok=True` sin hallazgos, el PDF muestra `31,2` y el pie `2026-11-30`. El
  `check-note` de esa misma nota contra la corrida 2 sí daría `ok=False`; nadie lo vuelve a lanzar.
- **Por qué importa:** es el caso "stale note printed" del encargo: un informe con cifras de ayer y la fecha de hoy,
  que es peor que no tener informe. Pasa en el flujo normal (se vuelve a hacer `fetch` y `report-tables --run` y
  alguien reimprime sin repetir `check-note`).
- **Corrección propuesta:** guardar en `check.json` el SHA-256 del fichero de corrida (`run_sha256`) y comprobarlo en
  `_checked` (código `run_changed_since_check`) y en `check_pdf`; o, más simple, que `report-tables --run` borre el
  `check.json` y el `.pdfcheck.json` vecinos al reescribir la corrida. Prueba: regenerar la corrida con otra
  cifra y esperar el rechazo; fila de mutación que quite la comparación.

### I4. El PDF puede enseñar algo que `check-note` nunca vio: imágenes por URL y entidades hexadecimales

- **Plan:** Task 14, `_md` (7919: `MarkdownIt("commonmark", {"html": False})`), `prose_html` (7923) y `render_pdf`
  (8046). `html: False` cierra el HTML crudo, no la sintaxis Markdown de imagen ni las entidades, y WeasyPrint recibe
  `base_url` y descarga lo que se le pida.
- **Comprobado:**
  - Experimento 12 (servidor en `127.0.0.1`): `![gráfico](http://127.0.0.1:8765/chart.png)` : `check-note`
    `ok=True`, `check-pdf` `ok=True`, y el PDF lleva una imagen en la página 1. Una cifra pintada en el
    gráfico (`ROCE 87,3 %` en mi PNG) no la ve nadie. Con una URL cerrada WeasyPrint lo intenta y solo registra
    un error (experimento 4). Con `file://` markdown-it no emite la imagen (bloquea ese esquema), así que el hueco es
    http/https.
  - Experimentos 2 y 3: `El ROCE medio fue &#x34;&#x32;,7 %.` : `check-note` `ok=True` (el tokenizador no ve
    `42,7` porque los dígitos van en entidades hexadecimales con letra) y el PDF muestra `42,7 %`. Con entidades
    decimales (`&#52;`) sí falla, por casualidad (experimento 1, caso H).
- **Por qué importa:** viola el objetivo de la spec "PDF faithful to the checked note". Es más difícil que ocurra por
  accidente que C1 o C2, pero es un hueco real, y el plan se jacta de que `check-pdf` cierra el ciclo.
- **Corrección propuesta (probada en copia):** `_md()` con `.disable(["image", "entity"])` : la imagen sale como `!`
  más un enlace y las entidades como texto literal (`&amp;#x34;`); y en `render_pdf` pasar a `HTML(...)` un
  `url_fetcher` que solo acepte rutas bajo `FONT_DIR`. En `check-note`, un hallazgo para `![`...`](` y para `&#`/`&…;`
  en el texto vivo. Prueba: las dos notas de arriba deben fallar `check-note` y la imagen no debe llegar al PDF.

### I5. La tabla de overrides de la Ficha se parte en el PDF con justificaciones largas: `BLOCK_BUDGET` cuenta filas, no líneas

- **Plan:** Task 8, `block_lines` (2964-2968) y `paged` (2971); Task 17, `_override_row` (10190), `overrides_tables`
  (10203-10213) y su aviso de que "una lista larga se corta entre filas".
  `block_lines` cuenta una línea por fila `| …` (más las notas a 110 caracteres por línea), pero la columna
  `Justificación` es texto libre de una persona y puede ocupar muchas líneas en la página.
- **Comprobado** (experimentos 9 y 10, `overrides_tables` + `render_pdf` + `check_pdf` del plan):
  - 7 overrides con una justificación de 924 caracteres : el motor da una sola tabla de 12 líneas (presupuesto 40),
    y `check-pdf` falla con `table_split`, `blank_page` y `heading_ends_page`.
  - 3 overrides con 1398 caracteres cada una: 8 líneas para el motor, y los mismos tres fallos.
  - 5 overrides de 699 caracteres : 10 líneas, los mismos fallos. Con 3 overrides de 699 caracteres, o con 8 de
    233 caracteres (13 líneas), todo pasa.
- **Por qué importa:** la spec (Ficha, líneas 208-220 y 893-900) pide que cada override salga con su justificación
  y evidencia; el propio flujo del skill ("applies overrides itself") produce justificaciones largas. El fallo
  es de cierre seguro (`check-pdf` lo ve), pero deja al skill sin salida: ninguna acción suya parte la tabla, y
  el mutador `p3-17` no lo ve porque sus pruebas usan frases cortas.
- **Corrección propuesta:** que `block_lines` (o `paged`) pese las celdas de texto por su longitud
  (`ceil(len(celda) / caracteres_por_línea_de_la_columna)`, con un ancho fijo por columna conocido en
  `overrides_tables`) y parta por filas cuando el peso supere el presupuesto; la partición ya existe, solo
  necesita una medida mejor. Añadir en la Task 17 una prueba con tres justificaciones de 1400 caracteres que
  exija varias tablas completas y `check-pdf` en verde.

### I6. La lista de overrides pierde un override retirado cuya cifra sigue en los datos, y nada obliga a que la tabla esté en la nota

- **Plan:** Task 17, `_overrides_in_force` (10295-10302), y la decisión 6 de la Task 11 (línea 4672).
- **Comprobado por lectura del código** (no ejecuté el escenario completo): `_overrides_in_force` llama a
  `overrides_for(ctx.store, company.company_id)` con `include_removed=False` (`src/valor/overrides.py:132-139`), así
  que un override retirado desaparece de la tabla. Pero `cmd_override remove` avisa de que sus cifras solo vuelven
  al valor mapeado en el siguiente `valor fetch` (`src/valor/cli.py:286`, `:306`), y `override_effects` tiene una
  rama `removed` (`overrides.py:161`) que el plan nunca alcanza. Entre el `remove` y el `fetch`, el informe lleva cifras
  con la marca J cuya fila no está en la Ficha. La spec (líneas 208-220) pide que "the Ficha lists them all" y que un
  override que el juez da por no respaldado se retire y sus cifras vuelvan a `missing:no_mapping`.
- **Además:** la decisión 6 (4672) dice "qué tablas son obligatorias para el PDF lo decide la tarea 14", pero
  ni la Task 14 ni la 15 deciden nada (comprobado: no hay regla de tabla obligatoria; el test de la línea 4928
  asegura que una tabla ausente da `ok`). Así, una nota sin la tabla `overrides` ni `summary_figures` se imprime.
- **Corrección propuesta:** (a) `report-tables` debe negarse (error `stale_overrides`) si hay un override retirado
  y cifras que aún lo llevan, o listar el retirado con su efecto `removed` y el número de cifras contado desde los
  hechos; (b) en `check-note`, un hallazgo `table_required` si la corrida tiene tabla `overrides` y la nota no la
  trae (y lo mismo con `summary_figures`); o bien borrar de la decisión 6 la promesa que la Task 14 no cumple.

## Hallazgos Menores

- **M1. Un año es cualquier entero entre 1990 y 2100 sin unidad** (spec 805-806, y plan 5159). `Emplea a 2000
  empleados.` y `El beneficio fue 2050.` pasan (experimentos 1 y 8). Es lo que pide la spec, así que no lo trato como
  defecto del plan; una mitigación barata: que un año suelto solo valga si va precedido de una preposición de
  fecha (`en`, `de`, `desde`, `FY`, `ejercicio`) o dentro de un paréntesis o una tabla de años.
- **M2. Los números de página no se acotan** (`ALLOWED["page"]`, 5200-5201): `p. 1200` pasa aunque el documento
  tenga 80 páginas. Comparar contra el número de páginas del documento citado cuando hay `[cita:]` a su lado.
- **M3. `_section` toma como principio de sección cualquier línea que empiece por "Item N"** (7033-7069). En el
  experimento 11, una referencia cruzada "Item 1A. Risk Factors" en mitad del Item 7 abre una sección falsa y una
  cita del Item 7 colocada bajo "Item 1A" pasa. El efecto es pequeño (la cita sí está en el documento), pero la
  sección citada no es la que se dice. Exigir que el encabezado de ítem sea la línea entera y no vaya seguido de
  texto de párrafo, o comprobar que sale de la tabla de contenidos.
- **M4. Las tablas escritas a mano en la prosa no se protegen**: ni van enteras (`div.tbl` solo envuelve las del
  motor, 7907 y 7936) ni se ponen en horizontal por ancho. Experimento 5: una tabla de 30 filas de texto se parte
  entre las páginas 2 y 3 y una de 11 columnas sale en vertical, sin hallazgos de `check-pdf`. Sin números no
  inventan cifras, pero contradicen "Tables are never split". Basta con envolver todo `<table>` de la prosa en
  `div.tbl` y, si hay más de 8 columnas, en `div.wide`.
- **M5. El marcador externo acepta cualquier URL**: no se comprueba que esté en una instantánea guardada ni su nivel
  (spec 765-768 y 778; el plan lo declara fuera en 4671 y 10419 y lo entrega a la skill). Aceptable como
  decisión consciente, pero queda un hueco: una URL inventada cubre toda una frase. Mínimo útil ahora: contar y
  listar en `check.json` las URL externas que no están en `run["snapshots"]` para que la skill las vea.
- **M6. `snapshot` descarga con `http.py`** (`src/valor/http.py:76-80`: `follow_redirects=True`, sin tope de
  tamaño). **Sospecho** (no ejecutado) que una redirección a otro anfitrión se guarda bajo la URL pedida y que una
  página enorme se carga entera en memoria. Guardar la URL final junto a la pedida y poner un tope de bytes.
- **M7. Las filas de mutación solo cubren lo que el planner pensó**: 25 filas en la Task 11 y 15 en la 13, y ninguna para
  ensanchar `TEMPLATE_NUMBERS`, quitar el límite de palabra, abrir `EXTERNAL` a saltos de línea o dejar de comparar
  la corrida. Los arreglos de C1 a I3 no tienen fila hoy: una mutación que vuelva al código sin el arreglo sobreviviría. Añadir una fila por cada arreglo de
  arriba.

## Dictamen sobre cada decisión del planner

| Decisión | Dictamen |
|---|---|
| Ids de referencia con espacio de nombres | De acuerdo. `candidates` resuelve el nombre corto cuando es único y falla si es ambiguo. Confirmo el Important I1 de la revisión A: `build_references` (3538-3706) no genera `latest.balance.*` ni `latest.market.*`, así que las cifras de las tablas nuevas de la Task 7 no se pueden citar con `{{valor:…}}` y caerían a la regla 6. |
| Anclas como comentarios HTML | De acuerdo. La lógica del lado del motor es sólida: línea y año equivocados, valor fuera del redondeo y ancla mal formada fallan. El único hueco es el de lo que queda fuera del ancla (C1, C2). |
| Una cifra del motor escrita a mano falla aunque sea igual | De acuerdo: es la regla 2 de la spec ("a number in prose without such an anchor falls to rule 6"). Hoy se puede sortear con C1 y C2. |
| `valor snapshot` | De acuerdo con añadirlo (spec 771-783 exige instantáneas en la corrida). Reservas: I2 (la regla de citas sobre el texto guardado) y M6. |
| Sintaxis `«…» [cita: doc, lugar]` | De acuerdo. `STRAY_CITA` evita una cita mal escrita; I2 es el defecto de la comparación, no de la sintaxis. |
| El motor parte las tablas largas con `BLOCK_BUDGET=40` | De acuerdo con el principio (spec 839-846), pero la unidad es la equivocada para texto libre (I5). |
| Tablas de 8 o más columnas, en horizontal | De acuerdo: el proxy de "10 años = etiqueta + 10 columnas" funciona, y `wide_table_in_portrait` lo vigila. Las tablas de la prosa quedan fuera (M4). |
| Hash de la nota en las palabras clave del PDF | De acuerdo. Pero un hash de la nota no basta para decir que el PDF es fiel a las tablas del motor (I3). |
| `render-pdf` se niega sin `check.json` correcto | De acuerdo, y las pruebas lo matan (filas "a note edited after its check is printed" y "a note whose check failed is printed", ambas `KILLED`). Falta atarlo a la corrida (I3) y a la lista de tablas obligatorias (I6). |

## Lo que he comprobado y está bien

- Las 17 tareas se aplican a la copia sin una sola ancla fallida; la suite completa da 2733 pruebas en verde y
  `ruff` está limpio. Una prueba de la Task 14 (`test_the_heavy_libraries_load_only_when_a_pdf_is_made`) falla
  en mi copia por cómo preparé `PYTHONPATH`, no por el plan: con `markdown_it` en `src/` pasa (10 pruebas).
- Mutación (`tools/mutate.py`, mis copias): `p3-9` 12/12, `p3-10` 9/9, `p3-11` 25/25, `p3-12` 11/11, `p3-13` 15/15,
  `p3-14` 20/20, `p3-15` 22/22, `p3-16` 4/4 y `p3-17` 9/9, todas `KILLED`; ningún `SURVIVED` ni `BROKEN`. Los
  recuentos coinciden con los que el plan promete (la fila "a PDF of another note passes" de la Task 15 vigila
  solo el hash de la nota, no el de la corrida: ver I3).
- El contrato de la CLI coincide con la spec (927-956): `render-note`, `check-note`, `render-pdf`, `check-pdf`
  con los argumentos de la spec, más `snapshot` y `report-tables --run`, que el plan declara añadidos.
- Las firmas del plan contra `src/` casan: `overrides_for(store, company_id, *, include_removed=False)`
  (`overrides.py:132`), `override_effects` (`overrides.py:161`), `report.report_tables`, `Chart.line(id).label`,
  `_entry`/`cmd_report_tables` en `cli.py`. Ningún fixture citado falta.
- Sin marcadores de posición: no encontré "TBD", pasos sin código ni "igual que la tarea N" en las tareas 9-17.
- La Task 17 funciona como se describe: sin overrides no hay tabla (la prueba lo vigila) y las filas de mutación
  matan.

## Orden sugerido de arreglos

1. C1 y C2 (una edición de `tokens.py` y tres pruebas), antes de la Task 11.
2. I1 e I2 (`notecheck.py` y `citations.py`), en las Tasks 11 y 13.
3. I3 e I4 (`_checked`, `check_path`, `_md`), en las Tasks 11 y 14.
4. I5 e I6 en la Task 17 (y la decisión 6 de la Task 11).
5. Los menores, en el orden que prefiera el planner; M7 se resuelve añadiendo una fila por cada arreglo anterior.
