# Re-revision del Plan 3 (informe) tras la enmienda 3495dfd -> 58d663d

Plan revisado: `docs/superpowers/plans/2026-10-23-value-analyst-plan3-report.md` a 58d663d (11 483 lineas). Los
numeros de linea son los de ese fichero. Revisiones anteriores: `plan-review-A.md` y `plan-review-B.md`.

## Veredicto

El plan **no esta listo**. La enmienda cierra de verdad siete de los nueve hallazgos (A-I1, B-C1 en su forma
original, B-C2, B-I1, B-I3, B-I4, B-I6) y deja otros dos a medias (B-I2, B-I5). Ademas, he encontrado **un
hueco critico nuevo**, hermano de B-I4: un comentario HTML mal cerrado hace que `check-note` y `check-pdf` den
`ok` mientras el PDF imprime una cifra que nadie leyo. Contradice la frase del plan «Nada que `check-note` no
vio llega al PDF, por ninguna puerta» (linea 51) y el Review Focus 6 (linea 85).

Todo lo que sigue esta **comprobado** (ejecutado) salvo lo marcado «sospecho» o «leido, no ejecutado».

## Recuento

| Gravedad | Cantidad |
|---|---|
| Critical | 1 |
| Important | 3 |
| Minor | 8 |

## Como lo he comprobado

- Copia limpia de `3cb11d2`; las 17 tareas aplicadas una a una con un aplicador estricto (0 anclas fallidas,
  `ruff check` limpio, **2781** pruebas recogidas y la suite completa en verde). Recuento por tarea (recogidas):
  T9 +38, T11 +95, T13 +36, T14 +44, T15 +26, T17 +17: coinciden con lo que promete el plan; el total, 2781.
- Filas de mutacion corridas sobre el arbol resultante (`tools/mutate.py --task p3-N`, en copias separadas porque
  el script muta ficheros en el sitio):
  - Las nueve filas que cambia la enmienda (p3-2, 3, 7, 9, 11, 13, 14, 15, 17): **todas `KILLED`, ninguna
    `SURVIVED` ni `BROKEN`**, con los recuentos y las causas exactos del «Esperado» del plan:
    p3-2 7 (`6 / 1`), p3-3 7 (`7 / 0`), p3-7 8 (`7 / 1`), p3-9 18 (`16 / 2`), p3-11 44 (`38 / 6`, linea 6367),
    p3-13 19 (`18 / 1`), p3-14 25 (`24 / 1`, la de `URLError`), p3-15 24 (`21 / 3`: `ValueError`, `ValueError`,
    `TypeError`), p3-17 18 (`15 / 3`, linea 11413).
  - Las filas matan lo que el plan dice, pero **ninguna ve los huecos de abajo**: son comportamientos que faltan,
    no codigo que sobra.
- Ataques de extremo a extremo por la CLI real (`render-note`, `check-note`, `render-pdf`, `check-pdf`) sobre el
  mundo de Apple de `tests/run_support.py`, y lectura del texto del PDF con PyMuPDF. Guiones en
  `/tmp/claude-1000/-mnt-c-Users-josemi-OneDrive-Documentos-Obsidian-Vault-Cosas-josemi/032c530a-6771-41bd-94f2-0b1afbfec884/scratchpad/rr3/`
  (`e2e2.py`, `e2e3.py`, `e2e5.py`, `e2e7.py`, `adv4.py`, `adv8.py`, `adv9.py`, `adv10.py`).
- Las correcciones propuestas estan probadas en copias: `cfix` (solo el CSS de I3: las 102 pruebas de PDF,
  incluidas las de oro, siguen en verde) y `cfix2` (C1 + I1 + I2 + M2: `test_tokens`, `test_notecheck`,
  `test_citations`, `test_documents`, `test_snapshots`, `test_check_cli`, `test_citation_cli`, `test_cite_check`,
  `test_notes`, `test_overrides_table_cli`, `test_render_pdf_cli`, `test_report_e2e` y `test_pdf_golden`: 188
  pruebas, todas en verde), y los ataques de abajo pasan a fallar.

## Estado de cada hallazgo anterior

| Hallazgo | Estado | Prueba que fallaria sin el arreglo | Siguiente rodeo |
|---|---|---|---|
| A-I1 (`latest.balance.*`, `latest.market.*` como referencias) | **Corregido.** `render-note`, `check-note`, `render-pdf` y `check-pdf` pasan de punta a punta con las ocho referencias en el mundo de Apple. | Si, filas p3-7 y p3-9 (todas muertas) y la prueba e2e. | Ninguno. |
| B-C1 (numero pegado a letras: `12B`, `30bps`, `250MM`, `$12K`) | **Corregido para letras DETRAS del numero** (`(?!\d)` en `NUMBER`, linea 5479). `test_digits_touching_letters_are_still_a_number` (4978) falla sin el. | Si, matada en p3-11. | **Si hay rodeo: la mirada hacia ATRAS.** Ver **I1**. |
| B-C2 (patrones de plantilla/paginas/listas) | **Corregido** (grupo de captura, `m.span(1 if p.groups else 0)`, linea 5558). | Si, p3-11. | Menor: `M3` (etiquetas con unidad) y `M4` (`5 fuentes` en cualquier contexto). |
| B-I1 (marcador externo cruza lineas) | **Corregido** (`[^\]\n]`, linea 5605). | Si, «an external marker reaches over lines…» muerta. | **Si hay rodeo: el marcador dentro de un comentario cuenta.** Ver **C1**. |
| B-I2 (citas por subcadena) | **A medias.** Palabra entera y trozos de >= 3 palabras: bien (p3-13, 19 muertas). Pero el arreglo **rompe citas legitimas con raya sin espacios**. Ver **I2**. | Si para lo que arregla. | Regresion nueva. |
| B-I3 (`check.json` atado a la corrida) | **Corregido** (`run_sha256`, `_checked` 8911-8930, `_note_findings` 9801-9815). | Si: p3-11 («does not record the run file»), p3-14 y p3-15 (todas muertas). Comprobado ademas por la CLI: tras reescribir el fichero de corrida, `render-pdf` sale con `run_changed_since_check` y `check-pdf` con `pdf_check_failed` + `run_changed_since_check`. | Menores `M1`, `M5`, `M6`. |
| B-I4 (imagen / entidad hexadecimal) | **Corregido en dos capas** (`_md()` con `.disable(["image","entity"])` y `_hidden_markup`). Raw HTML, titulos de enlace, definiciones de enlace, tablas Markdown, entidades con nombre y codigo en linea: **todos fallan en `check-note`** (comprobado, `e2e5.py`). | Si. | **Hermano nuevo: el comentario.** Ver **C1**. |
| B-I5 (Ficha de overrides parte la tabla) | **NO corregido del todo.** Las justificaciones largas de palabras normales ya pasan (`adv8.py`: 12 filas de 200 caracteres, 6 de 600, 30 de 100, todo `ok`). Lo que sigue roto: **cualquier palabra sin cortes mas ancha que su columna**, y la clave real del motor lo es. Ver **I3**. | Parcial. | Si. |
| B-I6 (override retirado calla en la Ficha) | **Corregido** (`_overrides_in_force(include_removed=True)`, `RETIRED_WHY`). p3-17: 18 muertas, `15 / 3`, igual que la linea 11413. | Si. | Ninguno. |

---

## Critical

### C1. Un comentario que abre antes de un ancla (o de una tabla) y cierra despues: `check-note` ve una cosa y el PDF imprime otra

- **Plan:** Task 11, `check_note`, lineas 5757-5772 (el bucle de la linea 5766 `for comment in COMMENT.finditer(live.live())`
  corre **despues** de `_tables`, `_anchors` y `_externals`); `COMMENT`, linea 5607. Task 14, `prose_html`, lineas
  8606-8609 (`_md().render(COMMENT.sub("", markdown))`) y `COMMENT`, linea 8531.
- **Codigo:** el mismo en el arbol resultante: `src/valor/notecheck.py:201-218`, `src/valor/pdfreport.py`
  (`prose_html`).
- **Que pasa.** `render-note` convierte cada `{{valor:...}}` en `<!--valor:id@ano-->texto<!--/valor-->`. Si el
  autor (una IA) deja una referencia dentro de un comentario de borrador, p. ej.
  `<!-- borrador: {{valor:line.revenue:2022}}; ROCE del 87,3 % -->`, el texto queda
  `<!-- borrador: <!--valor:line.revenue@2022-->394.328,0 M USD ✓<!--/valor-->; ROCE del 87,3 % -->`.
  - `check-note` reclama primero el ancla (la blanquea), y despues `COMMENT` (`<!--.*?-->`) sobre el texto ya
    blanqueado empareja el primer `<!--` con el **ultimo** `-->`: todo el comentario es invisible, incluido
    «87,3 %».
  - `prose_html` aplica `COMMENT.sub` al texto **crudo**: el primer `<!--` se empareja con el **primer** `-->`
    (el del ancla). Sobrevive `394.328,0 M USD ✓; ROCE del 87,3 % -->` y se imprime.
- **Comprobado** (CLI real, `e2e2.py`, mundo de Apple). Los tres con `check-note` code 0, `render-pdf` code 0,
  `check-pdf` code 0 y sin hallazgos:

  | Nota | Texto del PDF |
  |---|---|
  | `<!-- borrador: {{valor:line.revenue:2022}}; ROCE del 87,3 % -->` | `394.328,0 M USD ✓; ROCE del 87,3 % --> Texto.` |
  | `<!-- Ventas {{valor:line.revenue:2022}} y un 12 % mas --> fin` | `394.328,0 M USD ✓ y un 12 % mas --> fin` |
  | `Margen operativo 45 % <!-- [externa, no verificada: http://x.org/a] -->` | `Margen operativo 45 %` |
  | `<!-- borrador`, una linea en blanco, `{{valor-table:accounts_is}}`, otra, `con un ROCE del 87,3 % -->` | `<!-- borrador` y `con un ROCE del 87,3 % --> Texto.` |

  La tercera es la misma causa por el otro lado: `_externals` (5876) corre **antes** de blanquear los
  comentarios, asi que un marcador `[externa...]` dentro de un comentario «cubre» la cifra, y el PDF la
  imprime sin la divulgacion. La cuarta fila es la tabla del motor dentro de un comentario abierto (`e2e8.py`):
  `render-pdf` parte la nota por los bloques de tabla antes de quitar comentarios, asi que el comentario no
  llega a cerrarse en su trozo y se imprime con su contenido.
- **Por que es grave.** Es justo el contrato de la linea 51 y del Review Focus 6: una cifra sin dueno llega al
  PDF con los dos comprobadores en verde. Ademas es una via **natural**, no maliciosa: un comentario de
  borrador con una referencia dentro.
- **Prueba existente que no lo ve:** `test_numbers_hidden_in_comments_and_urls_do_not_count_but_do_not_hide_others`
  (5246) usa un comentario sin nada dentro; `test_anchors_and_comments_of_the_note_are_not_printed_but_their_text_is`
  (8188) usa un comentario simple tras un ancla.
- **Correccion (probada en `cfix2`: las cuatro notas pasan a fallar, y las dos pruebas de abajo pasan alli y fallan en el arbol del plan, un comentario simple sigue pasando y
  `tests/test_notecheck.py` + `tests/test_tokens.py` siguen en verde).** En `check_note`:
  1. Un hallazgo de la regla 6, `comment_nested`, para todo `COMMENT.finditer(text)` **sobre el texto original**
     (el mismo emparejamiento que hace el PDF) cuyo cuerpo contenga otro `<!--`.
  2. Mover el bucle de blanqueo de comentarios **antes** de `_citations` y `_externals`.

  ```python
      _placeholders(live, result)
      for comment in COMMENT.finditer(text):  # the match the PDF drops (pdfreport.prose_html)
          if "<!--" in comment.group()[4:]:
              result.findings.append(Finding(
                  6, "comment_nested", line_of(text, comment.start()), comment.group()[:40],
                  "a comment holds the opening of another (a reference, a table, an anchor): the PDF "
                  "ends it at the first -->, and what follows is printed"))
      _tables(live, run, result, counts)
      _anchors(live, run, result, counts)
      for comment in COMMENT.finditer(live.live()):  # invisible: it cannot carry a figure, nor a mark
          live.blank(comment.start(), comment.end())
      _citations(live, run, result, counts)
      clauses = _externals(live, run, result, counts)
  ```
  Pruebas (Task 11) que fallan sin el arreglo, y fila de mutacion que quita el bucle del paso 1:

  ```python
  def test_a_comment_that_swallows_a_reference_is_a_finding():
      text = render_note("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", run()).text
      assert [c for c, _, _ in codes(text)] == ["comment_nested"]


  def test_a_marker_inside_a_comment_covers_nothing():
      text = "Margen operativo 45 % <!-- [externa, no verificada: https://example.com/x] -->\n"
      assert codes(text) == [("uncited_number", 1, "45")]
  ```
  Y una prueba de Task 14/16 que lo ate al PDF para que no vuelva a divergir: para un conjunto de notas
  hostiles (comentario anidado, comentario que cruza una tabla), todo token numerico del texto que sale de
  `prose_html` + `COMMENT.sub` esta, o bien reclamado por `check-note`, o bien es un hallazgo. Si no se quiere
  la prueba de propiedad, al menos corregir la frase de la linea 51 para que no prometa «ninguna puerta».

---

## Important

### I1. B-C1 sigue abierto por la mirada hacia ATRAS: un numero precedido de `_`, de letras o de `-` no es un numero

- **Plan:** Task 11, `tokens.py`, lineas 5470-5481: `(?<![\w.,])(?<![A-Za-z]-)` y `(?!-[A-Z]{1,2}\b)`.
- **Comprobado** (CLI real; `check-note` code 0, `check-pdf` code 0, el PDF imprime la cifra):
  - `_394.328 M€ de ventas_ segun el informe.` -> PDF: `394.328 M€ de ventas segun el informe.` (cursiva con
    guion bajo: `_` es `\w`).
  - `Deuda USD394 millones.` -> PDF: `Deuda USD394 millones.`
  - Solo con el tokenizador del plan (`adv10.py`, mismo mecanismo; sin tokens): `__12 %__`, `ROCE42,7 %`,
    `margen-45 %`, `ROCE-45%`, `top-10 %`, `394-MM`, `12-M`.
- **Por que importa:** es la misma clase que B-C1 (una cifra que el modelo escribe en prosa y el comprobador no
  ve), por el otro lado de la cifra. El guion bajo de cursiva delante de una cifra es la forma mas natural.
- **Correccion (probada en `cfix2`):** las nueve formas de arriba pasan a ser token; siguen sin serlo, como
  ahora, `10-K`, `10-Q`, `40-F`, `COVID-19`, `Q3`, `H2O`, `H-1B`, `S-1`, `FY23`; `FY2023` pasa a ser el ano 2023
  (libre). `tests/test_tokens.py` + `tests/test_notecheck.py` (88) siguen en verde y las notas hostiles pasan a
  fallar. Quitar la mirada `(?<![\w.,])(?<![A-Za-z]-)`, dejar `(?<![.,\d])` (el `\d` es necesario: sin el, un
  inicio bloqueado como `...394` produce el token falso `94`), acotar `(?!-...)` a los formularios reales y
  decidir el «nombre» en `numeric_tokens`: una cifra pegada a una letra (o a letra y guion) por la izquierda es
  un nombre **solo** si es corta y desnuda.

  ```python
  (?<![.,\d])                           # not the tail of another number
  ...
  (?!-(?:K|Q|F|KT)\b)                   # 10-K, 20-F: a form, not an amount
  ...
  NAMED = re.compile(r"(?:[^\W\d_]|[^\W\d_][-_])\Z")  # Q3, H2O, COVID-19, overrides_1: a name ending in digits
  ...
          if (NAMED.search(text, max(0, m.start() - 1), m.start())
                  or NAMED.search(text, max(0, m.start() - 2), m.start())) \
                  and not (unit or places or m["body"].count(".") or len(m["body"]) > 2):
              continue  # a name, not an amount; USD394, ROCE42,7 % and ROCE-45% are amounts
  ```
  Ojo con el guion bajo: las pruebas de oro de la Task 16 (`tests/test_pdf_golden.py`) titulan con el nombre de
  la tabla, `### overrides_1`, `### latest_ltm`; si `_` deja de proteger al numero, esas notas fallan
  `check-note` (lo comprobe con un primer prototipo sin `_`: `check-note` salio con codigo 1 en las pruebas de oro de `ko`, `mu` y `wmt`). De ahi el `[-_]` de `NAMED`:
  la letra seguida de `_` o de `-` es un nombre; el `_` suelto de la cursiva (`_394.328 M€_`) no.
  Limite que queda (honesto): `ROCE45`, `top-10` y `USD39` (sin unidad y de uno o dos digitos), y un numero tras
  un punto o coma sin digito delante (`...394`, `x ,394`), siguen sin ser token; `SP500` pasa a serlo. Pruebas
  nuevas en `test_digits_touching_letters_are_still_a_number` (4978): `("_394.328 M€_", ["394.328"])`,
  `("USD394", ["394"])`, `("ROCE42,7 %", ["42,7"])`, `("margen-45 %", ["-45"])` y, en sentido contrario,
  `("el COVID-19 en Q3", [])`, `("el 10-K y el 10-Q", [])`. Fila de mutacion: volver a poner `\w` en la mirada.

### I2. B-I2: el arreglo de las citas rechaza citas literales validas que empiezan despues de una raya sin espacios

- **Plan:** Task 13, `occurs`, lineas 7591-7600: `r"(?<![\w.,-])" + ... + r"(?!\w|[.,]\d)"`. Combinado con
  `normalise_for_match` (`src/valor/documents.py:54`, que pliega la raya `—` a `-` y despues casefold).
- **Codigo:** `src/valor/citations.py` (`occurs`).
- **Comprobado** (`adv6.py`): texto `The company grew sales strongly—driven by services revenue—and margins improved.`
  - cita `driven by services revenue` -> **False**;
  - cita `and margins improved` -> **False**;
  - cita `grew sales strongly` -> True.
  El `-` de la mirada hacia atras, pensado para no aceptar `5` dentro de `-5`, tambien rechaza la raya larga
  plegada. Los 10-K escriben la raya larga **sin espacios** constantemente.
- **Por que importa:** el Review Focus 2 (linea 81) promete que «una cita con diferencias tipograficas pasa» y
  nombra los guiones largos; la unica prueba (`test_typography_case_and_line_breaks_are_not_differences`, 7167)
  prueba la comilla curva y el salto de linea, no la raya. Resultado: una cita honesta falla con
  `citation_quote_not_found` y la IA la «arregla» ampliandola o suprimiendola.
- **Ojo: la correccion obvia no vale.** Quitar el `-` de la mirada hacia atras hace fallar la propia prueba del
  plan `test_a_quotation_is_found_as_whole_words_not_as_a_piece_of_a_number_or_a_word` (la fuente dice
  `non-GAAP` y la cita `GAAP measures exclude one-off items` **debe** fallar). El guion protege palabras y
  numeros; lo que sobra es que la raya larga se pliega a ese mismo guion.
- **Correccion (probada en `cfix2`; `tests/test_citations.py`, `test_citation_cli.py`, `test_cite_check.py`,
  `test_documents.py` y `test_snapshots.py` siguen en verde):** que `normalise_for_match` (solo la comparacion;
  `fold_typography` se usa tambien al guardar el texto y no se toca) trate la raya larga como separacion de
  palabras y no como guion:

  ```python
  def normalise_for_match(text: str) -> str:
      """The one normalisation applied to BOTH a quote and a stored text before comparing."""
      # an em dash is a break between words, not a hyphen joining them (``non-GAAP`` stays one word)
      return re.sub(r"\s+", " ", fold_typography(text.replace("\u2014", " - "))).strip().casefold()
  ```
  Con ello las tres citas de arriba pasan y `GAAP` dentro de `non-GAAP` sigue fallando. La raya corta `–`
  (rangos `2019–2023`) se deja como esta. Prueba nueva en Task 13 (junto a 7167): la cita
  `driven by services revenue` contra `...strongly—driven by services revenue—and...` es `None`; fila de
  mutacion: quitar el `replace`.

---

### I3. B-I5: la Ficha de overrides sigue desbordando la pagina en cuanto una clave real del motor entra en la tabla

- **Plan:** Task 14, hoja de estilos, linea 8584 (`th, td {{ padding: 1pt 2pt; border-bottom: ... }}`); Task 17,
  `OVERRIDE_WRAP = 28` (11037) y `row_lines` (11195-11201, cuenta `ceil(len(celda) / 28)` y por tanto supone que
  toda celda se parte). Las pruebas de la Task 17 usan la clave `acme:SubscriptionRevenue` (24 caracteres).
- **Comprobado** (`adv4.py` contra el arbol del plan; `render_pdf` + `check_pdf`). La clave del motor para los
  ingresos de Apple es `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax` (59 caracteres), y las
  propias pruebas de CLI de la Task 17 (`tests/test_overrides_table_cli.py:62,103`) ya la usan; solo que nunca
  la imprimen a PDF:

  | Escenario | Peso que calcula el plan | `check_pdf` |
  |---|---|---|
  | **1 override**, clave real, motivo de 100 caracteres | 10 | `ok=False`, `text_outside_margins` |
  | 12 overrides, clave real, motivos de 200 caracteres | 30, 30, 30, 33 | `ok=False`: `table_split` x4, `blank_page`, `heading_ends_page` |
  | 6 overrides, clave real, motivos de 600 | 31 x5, 34 | `ok=False`: `table_split`, `blank_page`, `heading_ends_page`, `text_outside_margins` x3 |
  | 20 overrides, clave real, motivos de 60 | 36, 33 | `ok=False`: `text_outside_margins` x2 |
  | 8 retirados con `why` largo, clave real | 32 | `ok=False`: `text_outside_margins` |
  | mismos con clave corta (`aapl:SomeCustomRevenue`) | 24-36 | **`ok=True`** (`adv8.py`) |
  | clave de 50 caracteres | 16 | `ok=True` |
  | clave de 60 caracteres, un override | 9 | `ok=False` (`adv9.py`) |

  Es decir: lo que el plan arregla (texto largo de palabras normales) esta arreglado; lo que queda es una
  palabra sin cortes mas ancha que su columna (clave de >= ~55 caracteres, URL larga). WeasyPrint no parte la
  palabra, se sale por la derecha, y `check-pdf` bloquea la entrega de **toda** la nota de una empresa con una
  sola clave larga (las de `us-gaap:` lo son con frecuencia).
- **Correccion (probada en `cfix`):** una declaracion en la hoja de estilos, que ademas hace cierto el supuesto
  de `row_lines`.

  ```css
  th, td {{ padding: 1pt 2pt; border-bottom: 0.4pt solid #bbb; overflow-wrap: anywhere; }}
  ```
  Con ella, **todos** los escenarios de arriba (incluida la clave de 59 caracteres sola y 12 filas con motivos
  de 200 caracteres) pasan `check_pdf` con `ok=True`, y las 102 pruebas de PDF (`test_pdf_golden`,
  `test_report_e2e`, `test_pdfreport`, `test_pdfcheck`, `test_check_pdf_cli`, `test_render_pdf_cli`,
  `test_report_overrides`, `test_overrides_table_cli`) siguen en verde. Falta la prueba que lo ate: en Task 17,
  construir `overrides_tables` con la clave real de 59 caracteres y un motivo de 100, hacer
  `render_pdf` + `check_pdf` y exigir `ok`; y una fila de mutacion que borre `overflow-wrap: anywhere`. Con la
  clave `acme:SubscriptionRevenue` de las pruebas actuales ninguna de las dos pruebas de peso (10822-10838)
  puede ver el fallo.

---

## Minor

- **M1. `<stem>.pdfcheck.json` caduco** (Task 14 `cmd_render_pdf`, linea 8944; Task 15 `cmd_check_pdf`, 9966-9983).
  `render-pdf` reescribe el PDF y no borra el resultado de `check-pdf` anterior; el JSON no lleva el hash del PDF.
  (Leido en el codigo, no ejecutado.) Flujo: `check-pdf` ok, se edita la nota, se pasa `check-note` y `render-pdf`, **no** se vuelve a pasar
  `check-pdf`: el JSON dice `ok` de un PDF que ya no existe. Correccion: `render-pdf` borra el `.pdfcheck.json` y
  `check-pdf` guarda `pdf_sha256`.
- **M2. NBSP / NNBSP delante de la unidad** (Task 11, `UNIT_AFTER`, linea 5482: `[ \t]?`). Comprobado en la CLI:
  `El capex fue de 2000\u00a0M€ en el ano.` -> `check-note` 0, `check-pdf` 0, el PDF imprime `2000 M€`
  (el entero 1990-2100 sin unidad detectada es un «ano»). Con espacio normal falla como debe. Igual con
  `\u202f` y con `m€` en minuscula. Correccion: `UNIT_AFTER = re.compile(rf"[ \t\u00a0\u202f]?({UNIT})")` (probado
  en `cfix2`).
- **M3. Las etiquetas liberan cifras con unidad** (`LABELS`, 5540, y `page`, 5548). `La parte 40 % del negocio`,
  `En la nota 12 M€ de deuda`, `Section 87 %`, `Apartado 3 mil millones` y `pagina 394328 millones` quedan
  libres (comprobado, `adv5.py`). Correccion (sin probar): no liberar si la cifra va seguida de `%` o de una unidad
  (`(?![ \t\u00a0]?(?:%|M|mm|bn|k|€|\$|USD|EUR|millones|miles|mil))`) y acotar `page` a `\d{1,4}`.
- **M4. `5 fuentes`, `7 pruebas`, `7 criterios` y `15 puntos de Fisher` se liberan en cualquier contexto**
  (`TEMPLATE_NUMBERS`, 5536). `Los 5 fuentes de ingresos crecieron` o `Las 7 pruebas de caja` pasan. Residuo
  aceptado de B-C2; si no se quiere, atar a las lineas exactas de la plantilla.
- **M5. `check_pdf(..., run_sha256=None)` falla abierto** para quien lo use como libreria (linea 9913 y 9813:
  `if run_sha256 is not None and ...`). La CLI siempre lo pasa. Hacerlo obligatorio.
- **M6. Lectura doble de la corrida** (sospecho; leido, no ejecutado) (Task 11 `cmd_check_note`, linea 5965: `load_run` y luego
  `sha256_file(run_path)`). Si el fichero cambia entre las dos lecturas, el hash no es el de lo comprobado.
  Calcular el hash sobre los bytes que se parsearon.
- **M7. Cifras en una URL desnuda se imprimen** (`URL` blanqueada en 5769): `Ver https://example.com/ventas-394328-M`
  pasa y el PDF imprime la URL entera (comprobado). Autoenlaces `<https://...>` igual. Aceptable si se decide
  asi; conviene decirlo en la spec/ADR 0007.
- **M8. Entidades con nombre se imprimen tal cual** (`.disable(["entity"])`, 8596): `&amp;` sale como `&amp;` en
  el PDF. Es el precio del arreglo de B-I4; documentarlo en la nota de la plantilla para la skill.

---

## Lo que he mirado y esta bien

- **Firmas y filas de mutacion** que tocan las enmiendas: no se ha roto ninguna firma usada despues
  (`block_lines(block, wrap=None)`, `paged(..., wrap=...)`, `overrides_tables`, `check_pdf(..., run_sha256)`,
  `CheckResult.run_sha256`); `ruff` limpio; 2781 recogidas, todas en verde.
- **«Esperado»** de las nueve filas corridas: los recuentos y las causas (`assertion` / `error`) coinciden con el plan.
- **`_checked` / `check_pdf` ya no se dejan engañar** por una corrida reescrita despues de `check-note`
  (comprobado por la CLI, ver la tabla de estado).
- **HTML en bruto, titulo de enlace, definicion de enlace, tabla Markdown, entidad con nombre, codigo en linea:**
  todos se tokenizan en `check-note` porque `_md()` no interpreta HTML y el comprobador lee el texto crudo.

## Orden de arreglo sugerido

1. C1 (cinco lineas en `check_note`, dos pruebas, una fila de mutacion).
2. I3 (una linea de CSS, una prueba con la clave real, una fila).
3. I1 y M2 (regex de `tokens.py`; las dos van juntas).
4. I2 (dos lineas).
5. El resto, cuando haya prisa.
