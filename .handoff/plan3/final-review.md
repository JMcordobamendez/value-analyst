# Revisión final de rama — Plan 3 (informe: tablas, comprobación de la nota, PDF)

Revisado: `3e5f0f3` (diff `origin/main...3e5f0f3`, 79 ficheros), extraído con `git archive` en
`/home/user/rvf`. Todo se ha ejecutado allí, sin red, con un HOME desechable. Mundo de pruebas: Apple
construido con `tests/run_support.build_world` (caché dorada, cotización fija), más las corridas
doradas que usan las pruebas.

## Veredicto: **CHANGES**

Recuento: **0 Critical · 2 Important · 11 Minor** (y una observación que no cuenta).

La cadena report-tables → render-note → check-note → render-pdf → check-pdf es sólida. Probé unas
cuarenta notas realistas y ningún número sin dueño llegó al PDF: la segunda puerta (`printed_numbers`
frente al texto del PDF) y el emparejamiento único de comentarios se sostienen. Hay, sin embargo, dos
caminos realistas por los que **una cifra equivocada sale impresa y ninguna de las dos puertas da un
hallazgo**. Los dos se arreglan con poco código y los dos arreglos están probados.

Pruebas de referencia en el árbol sin tocar (verde): `test_notes`, `test_note_cli`, `test_pdfreport`,
`test_pdfcheck`, `test_render_pdf_cli`, `test_check_pdf_cli`, `test_run_cli`, `test_report_e2e`,
`test_http` (485 passed); `test_notecheck`, `test_check_*`, `test_cite_check`, `test_tokens` (verdes).

---

## Important

### I1. Un signo tecleado delante de una referencia cambia la cifra impresa, y las dos puertas pasan

**Dónde:** `src/valor/notecheck.py`, `_scan` (líneas 406-410) y `_anchors` (544-556);
`src/valor/pdfcheck.py`, `_number_findings` (compara sin signo, por diseño).

**Qué pasa.** `_scan` decide de quién es un token mirando solo sus **dígitos**
(`digits = [i ... if _prints_digits(body[i])]`). El signo que `numeric_tokens` pega al token
(`-`, `−`, `+`) no se mira: si queda fuera del ancla da igual, porque los dígitos son del ancla y el
token se da por bueno. `check-pdf` compara «por los dígitos solos, porque un signo puede salir de la
página pegado a una palabra o separado de ella». Así que nadie mira el signo. El ancla dice
96.995,0 y el PDF imprime −96.995,0.

**Camino realista.** Un LLM que redacta una caída, una pérdida o una variación escribe
«fue de -{{valor:…}}», o pone `+` delante de un crecimiento. En una cíclica con pérdidas (Micron) el
signo que pone el redactor y el que trae el motor pueden contradecirse.

**Reproducción** (mundo Apple, `line.net_profit@2023` = 96.995,0 M USD ✓):

```
## Resumen
El beneficio neto de 2023 fue de -{{valor:line.net_profit:2023}}.
{{valor-table:summary_figures}}
## Informe
Texto.
```

render-note 0, check-note 0 (`ok: true`), render-pdf 0, check-pdf 0. Texto del PDF:
`El beneficio neto de 2023 fue de -96.995,0 M USD ✓.` Pasa lo mismo con `−` (U+2212) y con `+`.

**Arreglo propuesto** (probado; con él, 504 pruebas de `test_notecheck`, `test_check_bypasses`,
`test_check_printed`, `test_check_golden`, `test_check_oracle`, `test_check_cli` y `test_cite_check`
siguen verdes, y los tres casos dan hallazgo). En `_anchors`, después de `check_anchor`:

```python
from valor.tokens import SIGNS, YEAR_MAX, YEAR_MIN, ...

        before = live.original[:m.start()].rstrip("*_`")
        if before[-1:] in tuple(SIGNS) and not before[-2:-1].isalnum():
            result.findings.append(Finding(2, "anchor_signed", live.line_of(m.start()),
                                           before[-1] + m[3],
                                           "a sign typed against an engine figure changes it on the "
                                           "page: take it out; the engine writes the sign itself"))
```

El arreglo tiene que mirar el texto original de la nota y no la vista. En la vista solo los dígitos y
los caracteres no ASCII llevan `origin`, así que el `-` ASCII siempre sale sin dueño. Lo probé: un
arreglo hecho en `_scan` rompe las tablas doradas, que tienen negativos dentro del bloque. Faltan una
prueba con los tres signos, una con `\-` y otra con `-**…**`, más una fila de mutación `p3-11`.
Conviene que `render-note` avise también, o que se diga en el catálogo de 0007. Antes de usar el
`.isalnum()` de `before[-2]` hay que normalizar con NFKC: es la misma regla de `numeric_tokens`
(`2020-` es un rango, no un signo).

### I2. «Cumple los 7 criterios de Graham» pasa las dos puertas aunque el motor diga 1 de 7

**Dónde:** `src/valor/tokens.py:274`, `TEMPLATE_NUMBERS`, el patrón suelto
`r"\b(7) (?:criterios|pruebas)\b"`; la prueba `tests/test_notecheck.py:179-183` fija este
comportamiento.

**Relación con lo aparcado.** El plan aparca «los números de la plantilla se liberan en cualquier
contexto» (ejemplo: «Los 5 fuentes de ingresos crecieron», Plan 4). Ese ejemplo es un falso
negativo inocuo. El camino que he encontrado es otro y cambia la gravedad: libera **una cifra del
motor equivocada**, la del recuento de Graham, que tiene su propia referencia (`graham.passed`) y que
la spec pone en el resumen («Graham criteria passed out of seven»).

**Reproducción** (Apple: `graham.passed` = 1, `graham.of` = 7):
`Apple cumple los 7 criterios defensivos de Graham.` en el Resumen da render-note, check-note,
render-pdf y check-pdf en 0, y la frase sale tal cual en la página 1. `Apple supera 7 pruebas de
Graham` pasa igual.

**Arreglo propuesto** (probado: solo fallan las dos pruebas que fijan el comportamiento actual,
`test_tokens.py::...[Mira 5 empresas y 7 criterios nuevos...]` y
`test_notecheck.py::test_dates_pages_years_and_the_template_need_no_source`; las 930 restantes de
tokens, notecheck, check_golden, check_bypasses y check_printed siguen verdes):

```python
TEMPLATE_NUMBERS = (r"\bde (7) (?:criterios|pruebas)\b",   # solo el denominador de «N de 7»
                    r"\b(5) fuentes\b", r"\b(15) puntos de Fisher\b",
                    r"(?m)^#{1,6} [^\n]*?\b(10) años\b")
```

Con este cambio la plantilla escribe «{{valor:graham.passed}} de 7 criterios», o «los siete
criterios», en letra. Hay que actualizar las dos pruebas y añadir una fila de mutación. «5 fuentes»
y «15 puntos de Fisher» son recuentos de juicio, sin referencia del motor, y pueden seguir aparcados
para el Plan 4.

---

## Minor (con los cuatro puntos que la entrega pedía resolver)

### m1. R1: dos mensajes de `--run` en español en una CLI que habla inglés

**Dónde:** `src/valor/cli.py:716-717` (`usage`) y `:723-724` (`run_file`), en `_guard_run_path`.
Todos los demás mensajes de la CLI (más de 60) están en inglés y Plan 4 los lee como texto. El fallo
de una ruta que no es `.json` sale en español, y el de una corrida de otra empresa, tres líneas más
abajo, en inglés. Lo comprobé con `grep` de caracteres acentuados en `cli.py`, `runfile.py` y
`snapshots.py`: solo hay esos dos.

**Arreglo:**

```python
raise CliError("usage", f"--run must be a .json file (the run file, beside the note), not "
                        f"{path}: the note is not touched")
...
raise CliError("run_file", f"{path} is not a valor run file (not readable JSON): it is not "
                           "overwritten; use another path") from exc
```

Y en `tests/test_run_cli.py:142`: `assert "not a valor run file" in out["message"]`. La regla de
que la CLI habla en inglés y las notas en español conviene apuntarla en 0007 o en el README.

### m2. T10 N3: lo que queda

Comprobado en `3e5f0f3`:

- **Arreglado:** el `.tmp` de `write_text` ya nace en 0600 (`mkstemp`) y recibe el modo después,
  así que el contenido nuevo no queda legible por terceros.
- **Arreglado:** `"references": null` ya da `run_file` (`load_run` comprueba el tipo).
- **Sigue sobreviviendo** el mutante que quita `|$` de `notes.STRAY`. Lo probé:
  `test_notes` y `test_note_cli` pasan con él, 59 passed. Hoy no hay ninguna prueba con una apertura
  de ancla truncada sin `-->` (`x <!--valor:line.revenue@2023 120`). El riesgo es bajo, porque
  `check-note` da `comment_unterminated` en ese caso. Aun así, `render-note` dejaría de avisar en su
  paso. **Arreglo:** añadir esa línea al parametrizado de casi-errores de `test_notes.py:95-111` y una
  fila de mutación. Lo mismo vale para los otros tres mutantes de N3 (`re.M`, `\s*` en la llave
  simple, `{valor:x` sin cierre).
- **Sigue abierto:** `table_not_alone` rechaza `{{valor-table:x}}␠␠` y su mensaje dice «between
  blank lines», cuando no comprueba líneas en blanco (`a\n{{valor-table:x}}\nb` da el mismo
  mensaje). **Arreglo:** que el mensaje diga lo que se comprueba: «a table marker goes alone on its
  line, with nothing before or after it on that line (no trailing spaces)».

### m3. `valor.redact._EMAIL` es cuadrático

**Dónde:** `src/valor/redact.py:11`, código del Plan 1 que `_fail` usa en cada error JSON y en la
traza. Medido aquí: 20.000 caracteres sin `@` (`"a"*20000`) tardan 1,08 s, y 10.000 tardan 0,25 s.
La causa es que cada posición de inicio vuelve a recorrer toda la tira. Cuándo es realista: el
mensaje de `render_failed` junta todas las incidencias, y una nota larga con muchas referencias mal
escritas, o una traza larga, se acerca a ese tamaño. Solo cuesta tiempo; no afecta a la corrección.

**Arreglo lineal**, con la misma salida que el patrón actual en 200.000 cadenas aleatorias del
alfabeto `a.@-+% b_é` (0 diferencias) y 0,000 s en los cinco casos patológicos que probé:

```python
_DOMAIN = re.compile(r"@[\w-]+(?:\.[\w-]+)+")
_LOCAL = re.compile(r"[\w.+%-]")


def _redact_emails(text: str) -> str:
    """``_EMAIL.sub(REDACTED, text)`` in linear time: find each ``@domain``, then walk back over the
    local part (never past the previous match)."""
    out, last = [], 0
    for m in _DOMAIN.finditer(text):
        start = m.start()
        while start > last and _LOCAL.match(text, start - 1):
            start -= 1
        if start == m.start():
            continue  # no local part: not an e-mail
        out += [text[last:start], REDACTED]
        last = m.end()
    out.append(text[last:])
    return "".join(out)
```

La alternativa con lookbehind (`(?<![\w.+%-])[\w...]`) también es lineal, pero deja sin tapar una
dirección pegada justo detrás de otra que acaba en `.` o `+`, así que no la recomiendo. Falta una
prueba de tiempo con margen amplio (20k caracteres en menos de 0,1 s) y la prueba de equivalencia.

### m4. F7: la sintaxis del bloque de tabla vive en cinco sitios, y 0007 dice que en uno

**Dónde:**

- `report.py:170,177` la escribe con f-strings.
- `notes.py:31-32` tiene `TABLE_BLOCK` y `TABLE_OPEN`.
- `notecheck.py:60-61` tiene `TABLE_OPEN` y `TABLE_CLOSE`.
- `pdfreport.py:55-58,160` tiene `TABLE_OPEN`, `BLOCK_OPEN`, `BLOCK_CLOSE`, `TABLE_CLOSE` y una
  f-string.
- `printview` la usa a través de `pdfreport.table_blocks`.

`notes.TABLE_BLOCK` no lo usa nadie en `src`: solo sirve de oráculo en `tests/test_pdfreport.py:468`.
Aun así, 0007 dice: «Table-block syntax is defined once, in `notes.TABLE_BLOCK`, and mirrored by the
parsers…». Hoy las cinco copias coinciden: ningún caso que probé (apertura sin `\n`, cierre a media
línea, apertura anidada) deja que el impresor vea una tabla que `check-note` no ve, porque
`check-note` exige igualdad byte a byte y falla cerrado. Pero la próxima persona que toque el
formato tendrá que cambiarlo en cinco sitios.

**Arreglo:** un módulo hoja sin imports de valor, `valor/tablesyntax.py`. Tiene que ser una hoja
porque `report` no puede importar `notes`: hay un ciclo `notes → references → report`. El módulo
quedaría así:

```python
NAME = r"[a-z0-9_]+"
OPEN = re.compile(rf"<!-- valor-table:({NAME}) -->")
CLOSE = re.compile(rf"<!-- /valor-table:({NAME}) -->")
def open_tag(name: str) -> str: return f"<!-- valor-table:{name} -->"
def close_tag(name: str) -> str: return f"<!-- /valor-table:{name} -->"
def table_blocks(text: str) -> Iterator[tuple[int, int, str]]: ...  # movido desde pdfreport
```

`report`, `notes` (también `TABLE_PLACEHOLDER` con `NAME`), `notecheck`, `pdfreport` y `printview`
importarían de ahí. `TABLE_BLOCK` pasaría a las pruebas como oráculo, y la frase de 0007 se
corregiría.

### m5. `_citations` exime los `<!--` dentro de código, pero el impresor no los exime: docstring falso y código muerto

**Dónde:** `notecheck.py:600-609` (docstring: «unless the `<!--` is written inside a code span (the
printer shows that as it is)») y `inline_code_spans`, `INLINE_CODE`, `BACKTICKS` y `_within`
(559-597), unas 40 líneas.

Desde T14, `strip_comments` quita los comentarios de la nota entera **antes** del Markdown, así que
el impresor también los quita dentro de las comillas invertidas. Lo comprobé:

```
strip_comments("Escribe `<!--` ... «...90.000 millones...» [cita: x, Item 7] ... `-->` cierra.")
→ "Escribe `` cierra."
```

Con esa misma nota, `check-note` da `citation_unknown_document` por una cita que no se imprime. Es un
fallo del lado seguro. Lo que sí es real es el docstring falso y la lógica que sostiene una premisa
que ya no se cumple.

**Arreglo:** `hides = _within(live.comments)`, o directamente `live.in_comment`, y borrar
`inline_code_spans`, `INLINE_CODE` y `BACKTICKS`, junto con su prueba
(`test_check_printed.py:211-218`) y sus filas de mutación.

### m6. Una tabla pegada dos veces: `check-note` la acepta, `render-note` la rechaza y `check-pdf` no ve la segunda copia

**Dónde:**

- `notecheck._tables`, línea 519 («pasted twice, it is still one table of the run»).
- `notes._tables_once`, cuyo motivo es justo «`check-pdf` finds a table by its anchor».
- `pdfmap.read_page_map`, que usa `anchors.setdefault`, así que se queda solo con la primera.

**Reproducción:** `summary_figures` y `accounts_is` pegadas a mano dos veces. check-note 0,
render-pdf 0, check-pdf 0, y `tables` solo da las páginas de la primera copia. Ni `table_split` ni
`wide_table_in_portrait` miran la segunda. Hoy no hay forma realista de partirla, porque todas caben
en el presupuesto, así que es Minor.

**Arreglo:** que `check-note` dé `duplicate_table` (regla 1), con el mismo código y el mismo motivo
que `render-note`.

### m7. `render-pdf` y `check-pdf` leen la configuración sin usarla

**Dónde:** `cli.py`, en el `build_parser` de `render-pdf` y `check-pdf`: tienen `on_files=True`
pero no `no_config=True`. Con `VALOR_OFFLINE=maybe`, render-note y check-note dan 0, mientras que
render-pdf y check-pdf dan `config`. Lo comprobé. Esto contradice la resolución de T10 M6 («los
comandos de ficheros no cargan la configuración»), y una config rota impediría imprimir un informe
ya comprobado.

**Arreglo:** `s.set_defaults(func=cmd_render_pdf, on_files=True, no_config=True)`, lo mismo en
`check-pdf`, y una prueba igual que la de M6.

### m8. `check-note` aprueba notas que `render-pdf` rechaza por su estructura, y los códigos de «comentario sin cerrar» no coinciden

**Reproducción:**

- `## Resumen ejecutivo`, un encabezado muy probable en un LLM: check-note 0, render-pdf
  `note_without_summary`.
- `⟦corchetes⟧` en la prosa: check-note 0, render-pdf `reserved_marker`.

`_printer_refusal` solo replica las negativas que tienen que ver con comentarios. Falla cerrado,
pero Plan 4 hace una vuelta de más y ve el error sin línea, porque `cmd_render_pdf` pierde
`PdfError.at`. Además, el catálogo de 0007 dice que `unclosed_comment` sale en «`render-pdf` (and
`check-note`)», cuando `check-note` da `comment_unterminated` en el caso normal y `unclosed_comment`
solo si el `<!--` aparece al quitar otro comentario.

**Arreglo:** que `_printer_refusal` llame también a `split_summary` y a la comprobación de `⟦`/`⟧`
de `build_html` (extraída a una función `preflight(text, run)` en pdfreport) y las dé como hallazgos
de regla 6 con línea. Que `cmd_render_pdf` pase `line` en el JSON cuando `exc.at` tenga valor. Y que
0007 diga qué código da cada comando.

### m9. Un año seguido de «(» no es año: «el 10-K de 2023 (Item 1A)» falla

**Dónde:** `tokens.followed`, líneas 211-216: un `(` seguido de letra devuelve `"("`, que no está en
`FOLLOWERS`. Los casos que probé, «Según el 10-K de 2023 (Item 1A), …» y «En 2024 (último
ejercicio) mejoró», dan `uncited_number 2023` y `2024`. Es un falso positivo del lado seguro, pero
muy frecuente en una nota de análisis.

**Arreglo:** tratar `(` + palabra que no es unidad como cierre:

```python
if text[p] == "(":
    q = p + 1
    while q < len(text) and text[q] == " ":
        q += 1
    if q < len(text) and (text[q].isdigit() or (text[q].isalpha() and not UNIT.match(text, q))):
        return ""
```

Contrapartida: «2050 (aprox.) tiendas» pasaría como año. El riesgo es comparable al de «2050 y», que
ya se acepta hoy.

### m10. El veredicto de `check-pdf` no tiene la guarda que sí tiene `render-pdf`

**Dónde:** `cmd_check_pdf` (`cli.py:871-894`).

- Escribe `<report>.pdfcheck.json` con `write_json` → `write_text`, que sigue los enlaces simbólicos
  (`path.resolve()`). No comprueba lo que `render-pdf` sí comprueba (`_is_valor_verdict`, el enlace,
  `output_not_ours`), así que un `foo.pdfcheck.json` ajeno, o un enlace a otro fichero, se
  sobrescribe.
- Su `json.loads` del `check.json` no captura `RecursionError`, como sí hace `_checked`: un JSON
  anidado en exceso acaba en `internal`.

Es exótico, pero las dos mitades del mismo contrato tratan los mismos ficheros de forma distinta.

**Arreglo:** usar la guarda de render-pdf antes de escribir y añadir `RecursionError` a la tupla.

### m11. Código muerto, lógica duplicada y docstrings desfasados

- `notecheck.COMMENT` (línea 66) no se usa en `src`: solo lo usa `test_check_bypasses.py:252` para
  afirmar algo de un patrón que el código ya no usa. Sobra él y sobra esa prueba.
- `notecheck.printed_numbers()` solo la llaman las pruebas. `check_note` calcula lo mismo por otro
  camino, con `printed_view(text, live.comments, probes).numbers()`. Hay dos caminos que pueden
  separarse: o lo usa `check_note`, o se mueve a las pruebas.
- Hay tres implementaciones de «¿está la posición dentro de estos tramos ordenados?»:
  `_Spans.holds`, `_within` y `_Text.in_comment`. Basta una.
- `TABLE_OPEN` es idéntico en `notes`, `notecheck` y `pdfreport` (ver m4).
- Docstrings con historia de tareas en vez de contrato: notecheck, línea 5 («the quotations with
  their citations are Task 13's»); pdfreport, línea 4 («`check-pdf` (tarea 15)», además mezcla
  idioma); `_scan`, línea 396 («Task 15 reads them»).
- README: la lista de dueños de un número no menciona `[externa, no verificada: <URL>]`.

---

## Observación (no cuenta como hallazgo)

**El año de la prosa no se coteja con el del ancla.** «En 2022 las ventas fueron
{{valor:line.revenue:2023}}» pasa las dos puertas, y en el PDF aparece 2022 junto a la cifra de
2023. El año del ancla no se ve en la página. La spec lo deja para el interrogatorio (*dato*), y
`check-note` no puede leer la intención. Una ayuda barata para Plan 4 sería que `check.json`
listara, como aviso y no como fallo, las anclas cuya frase nombra un año distinto del suyo y ninguno
igual, para que la skill las revise.

## Lo que comprobé y está bien

- **Emparejamiento de comentarios:** comentario que abre en prosa y cierra dentro o después de una
  tabla, `-->` en una celda, `<!--` escapado por `report.clean`. Siempre falla cerrado
  (`comment_nested`, `table_in_comment`) o coincide con el impresor.
- **Variantes del bloque de tabla:** sin `\n`, cierre a media línea, apertura anidada, dentro de una
  valla, indentado. `check-note` exige igualdad byte a byte y falla cerrado en todas.
- **Anclas:** dentro de enlace, encabezado, énfasis, código o tabla escrita a mano. Dígitos pegados
  por delante o por detrás (`1{{…}}`, `{{…}},5`) dan `uncited_number`.
- **Tolerancia y forma del ancla:** redondeo a menos decimales, unidad, marca, `Caja neta` y el
  falso cero se comportan como dice la spec.
- **Marcas del PDF:** `⟦`/`⟧` se rechazan en la nota y en el pie; la segunda puerta lee lo que se
  imprime.
- **Rendimiento:** una nota de 91.000 caracteres con todas las tablas de Apple tarda 0,37 s en
  `check-note` y 0,05 s en generar el HTML.
- **Contrato JSON de Plan 4:** los campos que lee `test_report_e2e` están, y los códigos de 0007
  existen en el árbol.
- **Cerrojo de la corrida:** `report-tables --run` y `snapshot` lo toman. `check-note`,
  `render-pdf` y `check-pdf` se apoyan en el hash, que basta para lo que comprueban.
