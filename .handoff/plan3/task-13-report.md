# Informe tarea 13 (citas literales)

Estado: DONE. Rama feat/plan3-t13.

Hecho: pruebas del brief copiadas literalmente (tests/test_citations.py, test_cite_check.py, test_citation_cli.py), vistas fallar (ModuleNotFoundError valor.citations), luego src/valor/citations.py y los cuatro cambios de src/valor/notecheck.py (docstring, import, cuentas + llamada, _citations) tal cual el brief; 19 filas p3-13 en tools/mutations.toml.

Verificacion: 36 pruebas nuevas en verde; suite completa 2720 passed (592 s); ruff sin salida; mutate p3-13: 18 KILLED por assertion + 1 por error (AttributeError, el esperado); anchors HEAD: 895 filas, 0 malas; git limpio tras mutate.

Desviaciones: ninguna. No se ha tocado notes.py ni cli.py. Para ejecutar con el worktree hay que usar PYTHONPATH=<worktree>/src (el venv apunta al repo principal).

Dudas: ninguna.


## Ronda 1 (rama feat/plan3-t13fix, sobre de575e6)

Estado: DONE_WITH_CONCERNS (ver dudas).

### Delta de 85ab361 (hecho)
- `documents.normalise_for_match`: la raya larga `—` se cambia por ` - ` solo en la comparacion (`non-GAAP` sigue siendo una palabra). Prueba `test_an_em_dash_without_spaces...` y fila de mutacion.
- `MIN_PIECE_WORDS` y trozos de palabras enteras ya estaban; se mantienen. Las otras diferencias del diff (`visible()` frente a blanquear comentarios) las resuelve el codigo actual de la tarea 11: `_citations` usa los comentarios de `_Text` (`live.comments`), no la regex `COMMENT`.

### Los cinco Important (fallo -> arreglo)
1. Encabezado con forma de encabezado: `FAMILY` ahora exige `Item N` + (fin | separador `.:,-` + titulo) y la linea mide como mucho `HEADING_CHARS=100`; una linea de prosa que empieza por «Item 1A of this report» ni abre ni cierra secciones (`_heading`).
2. Cita corta: `verify` devuelve `citation_quote_too_short` si hay menos de `MIN_QUOTE_WORDS=5` palabras con letras (en todos los trozos juntos). En `_citations` una cita no verificada (o corta, o de documento desconocido) ya no exime sus cifras: solo se blanquea el marcador `[cita:]` y la cita se anota en `judged` para no informarla otra vez como `quote_without_citation`. Solo una cita verificada y suficiente blanquea sus numeros.
3. Puntos suspensivos: trozos en orden, cada uno empieza a como mucho `GAP_CHARS=400` del final del anterior y dentro de la misma seccion (`_section` devuelve una lista de tramos, no un texto unido). Busqueda con retroceso iterativa (sin recursion) para que la primera lectura de un trozo no sea la unica.
4. Lugar por encabezado: palabras enteras al principio del titulo (tras quitar `Item N.`), titulo no mas de 15 caracteres mayor que lo pedido, y minimo `MIN_HEADING_CHARS=4`; `Item 1A, Risk Factors` se resuelve como el Item 1A y exige que el titulo coincida (`Item 1A, Legal Proceedings` -> `citation_section_missing`).
5. Final de trozo: `(?![\w'%-]|[.,]\d)`; y por simetria el inicio tampoco puede seguir a un apostrofo (`(?<![\w.,'-])`).

Donde el ruling y 85ab361 difieren, gana lo mas estricto: (a) 85ab361 pedia solo >=3 palabras por trozo; se mantiene y se suma el minimo de 5 palabras de texto de la cita entera; (b) el titulo de `Item 1A, Titulo` se exige (el ruling solo decia que «resuelve»); (c) la cota de 400 se aplica tambien a la busqueda en el documento entero, de modo que una cita con trozos lejanos da `citation_quote_not_found`, no `elsewhere`.

### Minors
- Digitos de pagina: `\d{1,6}`; un numero de 5000 cifras da un hallazgo (`citation_section_missing`), no traza.
- Cache: `verify(..., cache=dict)`; `_citations` crea uno por comprobacion; guarda el texto, el normalizado, cada lugar y tambien los fallos (`SourceProblem`). Medido con un texto de 5,7 MB y 12 verificaciones (2 lugares x 6): antes 23,8 s (20,1 s tras los demas cambios, sin cache), despues 3,4 s (el coste unico de leer y normalizar una vez).
- `<!--` dentro de un codigo en linea (`INLINE_CODE`) no oculta la cita.

### Pendientes arrastrados
- `urls`: `_externals` registra `url` y cualquier elemento de `urls` (lista); una cadena en `urls` se ignora. Prueba y fila.
- Run a mano con solo references/tables/order: por CLI ya daba `run_file` (cmd_check_note comprueba engine/as_of; hay pruebas en test_check_bypasses.py). Lo que fallaba era llamar a `check_note` directamente: ahora `run.get("engine", "")`/`as_of`. `snapshots.py` no se toca (tarea 14).

### Pruebas
test_citations.py (de 21 a 37, varias existentes reescritas porque usaban citas de menos de 5 palabras: «markets smartphones», «none at this time», «la deuda bajo»...), test_cite_check.py (de 10 a 21; las que esperaban un solo hallazgo ahora esperan tambien `uncited_number`, porque una cita fallida ya no exime la cifra). Mutantes a mano del revisor (M2) cubiertos con filas: barrera de parrafo, `[.,;]?`, MIN_PIECE_WORDS=2, `own[1]==family[1]`, OSError, `not source.sha256`, las tres guardas de `visible()`, kind por defecto.

### Puerta
- `mutate --task p3-13`: 68 KILLED (64 por aserción, 4 por error: AttributeError, IsADirectoryError, ValueError, KeyError), 0 SURVIVED. Una primera pasada dejo vivo «any long line that mentions the heading starts a section» (la fila reanclada a `len(title)`); se añadio `test_a_long_line_that_begins_with_the_heading_words_is_not_the_heading`.
- ruff limpio. Suite y anchors: ver abajo.

### Dudas
- Una cita sin cita-marcador de 3-4 palabras sigue sin ser cita (M1/M6 aparcados por el ruling).
- Tarea 11: un `<!-- ... -->` escrito dentro de un codigo en linea sigue siendo comentario para las cifras (`comment_spans` no mira el codigo), asi que sus numeros no se ven aunque el PDF los imprima. No lo he tocado (fuera de alcance); conviene verlo.

Suite completa (VALOR_REQUIRE_GOLDEN=1): 3374 passed en 927 s. ruff sin salida. anchors HEAD tras el commit: 0 malas. git limpio tras mutate.


## Ronda 2

Estado: DONE. Solo se tocan `citations.py`, sus pruebas y `tools/mutations.toml`.

- I-1: `HEADING_CHARS=200`. Una linea del texto es encabezado si empieza por `Item N` (o `Part`, `Nota`...) y sigue con separador `. : -` y titulo, con nada, o (solo para `Item`) con un titulo sin puntuacion que empiece en mayuscula en la linea sin plegar; no termina en `. ; : ,`. La coma solo vale al pedir el lugar (`Item 1A, Risk Factors`). Se acepta un prefijo `Part I,` / `PART II` antes de un `Item`. `Section Civil Penalties` no abre seccion. Pruebas con los titulos reales de Item 5 (116) y 12 (103).
- I-2: `occurs` acota la busqueda de cada trozo con `endpos` (400 + largo + 2). Prueba: 600 repeticiones y un segundo trozo ausente, menos de 4 s de CPU (antes mas de 13 s).
- Menores: en un texto con encabezados `Item`, una linea corta sin `Item` no abre seccion; bordes de trozo = espacio o marca de apertura/cierre (`/`, `$`, `.letra` continuan la palabra); la raya no cuenta como palabra del trozo; trozos lejanos dan `citation_pieces_far_apart`; titulo distinto tras `Item N,` lo dice. `in_order` respeta los bordes.
- Mutantes del revisor (startswith->in, found.end()->start(), cableado de la cache en `_citations`): pruebas y filas (la de la cache es una prueba en test_cite_check y una fila sobre notecheck.py, sin editarlo).
- Filas: 102 de p3-13. Ultima pasada: 96 KILLED por aserción + 5 por error (AttributeError, IsADirectoryError, ValueError, KeyError y IndexError de «Item sin puntuacion»), 0 SURVIVED. La primera pasada dejo 4 vivos y 2 rotas (filas mal escritas); se añadieron pruebas del lugar con `:`/`-`/frase y del titulo a mitad de palabra, y se corrigieron las filas. Todos los demas mutantes equivalentes: ninguno.
- Puerta: suite 3392 passed (VALOR_REQUIRE_GOLDEN=1), ruff limpio, anchors HEAD 0 malas, git limpio tras mutate.

## Ronda 3 (commit `0f6e9c6`, sobre `f85bc0f`)

Alcance: solo `citations.py`, `documents.py`, `tests/test_citations.py` y `tools/mutations.toml`.

- **I-A (raya larga).** `_FOLD` de `documents.py` mapea U+2014 a `" - "`, así que el texto guardado (HTML y snapshots, que usan `fold_typography`) conserva la separación. Como `fold_typography` ya lo hace, quito el `replace` redundante de `normalise_for_match` (era equivalente y sobrevivía). Prueba de punta a punta: HTML real con raya larga a `html_to_text`, a `verify` con la cita copiada con raya, con ` - ` y recortada (las tres verifican). Los textos ya guardados no cambian (sus hashes siguen valiendo).
- **M-A.** `Item N. Título.` con punto final es encabezado salvo que el título lleve una palabra en minúscula de 4 o más letras (`LOWERCASE_WORD`); `;`, `:` y `,` finales siguen siendo prosa. Con el índice sin punto y el cuerpo con punto, `Item 8` ya no se traga el documento (prueba).
- **M-B.** El lugar admite el prefijo `Part I,` / `Parte I,` y `Item 1A Risk Factors` con solo un espacio (solo para `Item`; `Section Civil Penalties` sigue sin ser familia).
- **M-C.** Se colapsan los espacios Unicode antes de `PART_PREFIX`; prueba de tiempo con 10 000 × U+2003 (cota 1 s de CPU; el mutante tarda ~3 s).
- **M-D.** Pruebas y filas para `stops` (clase), `other_title`, `\f`→"", `Parte`, `[A-Z0-9]`, y filas para los puntos nuevos.
- **M-E.** (a) En un texto con Items, un título sin Item da «este texto está dividido en Items: cita el Item». (b) Un `Item 1A.` con el título en la línea siguiente se encuentra por su título (`Item 1A, Risk Factors`, `Item 1A. Risk Factors`, `Risk Factors`), es decir, se arregla el fallo en vez de solo el mensaje; la línea siguiente cuenta solo si no es encabezado y mide ≤ 200.
- **M-F.** `occurs` memoriza los pares (nivel, inicio) que han fallado: lo que sigue a una coincidencia depende solo de su nivel y de dónde acaba, así que cada par se prueba una vez (coste ≤ piezas × inicios × ventana). Prueba con 5 trozos densos y el último ausente (antes no terminaba).

Puerta: suite con `VALOR_REQUIRE_GOLDEN=1` **3406 passed**; `ruff` limpio; `anchors.py HEAD` 1255 filas, 0 malas; `git status` limpio. `mutate --task p3-13` (timeout 90 s): 112 KILLED por aserción + 5 por error; los 2 TIMEOUT son las filas de la memoización de `occurs` (sin ella la búsqueda es exponencial: es la forma de matarlas). Una fila (`$` de `FAMILY`) sobrevivió en esa pasada; añadí la prueba `test_a_place_that_goes_on_after_its_number_is_not_that_item` y comprobé a mano que el mutante la rompe, pero no repetí la pasada completa de `mutate` (12 minutos) después de añadirla. Seis filas de rondas anteriores se re-anclaron (cambio de `occurs` y de `FAMILY`/`_heading`); la fila de `normalise_for_match` con el `replace` se retiró por equivalente.

Notas: `snapshots.py` (PDF, línea ~100) usa también `fold_typography`, así que se beneficia sin tocarlo. No se tocó `notecheck.py` ni `tokens.py`.

# Ronda 4 (fix13d)

Commit `bba74d8` sobre `0f6e9c6` en `.worktrees/plan3-t13fix`. Solo se tocan `citations.py`, `tests/test_citations.py` y `tools/mutations.toml`.

## Qué se ha hecho

- **M-G.** Regla elegida: una lista cerrada de conectores de título (`TITLE_CONNECTORS`: with, about, from, into, onto, upon, over, under, between, through, throughout, without, within, that, among, against, during, regarding, including, concerning, toward(s), across, after, before, since, than, versus). Esas palabras, solo como palabra entera, no cuentan para `LOWERCASE_WORD`. Hace falta `that` por el título oficial del Item 9C (`Jurisdictions that Prevent Inspections`). No he usado la otra opción («dos palabras de 4 letras o más») porque una frase corta con una sola palabra de prosa volvería a ser encabezado.
- **M-I.** La prueba de M-C baja de 40 000 a 10 000 espacios, con la misma cota de 1 s. Su mutante muere ahora por aserción.
- **M-H.** Aparcado. Solo hay un comentario junto a `PART_PREFIX.sub("", wanted, ...)` en `_section`.

## Pruebas añadidas

- `test_every_standard_10k_item_title_is_a_heading`: los 23 títulos estándar de los Items 1 a 16 (1, 1A, 1B, 1C, 2-6, 7, 7A, 8, 9, 9A, 9B, 9C, 10-16), más las variantes reales `about Market Risk` y `with Accountants`. Cada uno se prueba con y sin punto final, en Title Case y en MAYÚSCULAS (100 casos), y debe dar encabezado con su número.
- `test_a_sentence_after_an_item_is_not_a_heading`: 7 frases que empiezan por `Item N.`, entre ellas frases con conectores (`about`, `with`, `from`, `within`, `through`) y `Item 8. Results understated.`, que comprueba que el conector va como palabra entera.
- `test_a_quote_of_item_9_with_a_period_after_its_title_is_not_in_item_8`: un índice sin punto y un cuerpo con punto. Una cita del Item 9 pasa con `Item 9` y da `citation_quote_elsewhere` con `Item 8` y con `Item 9A`.
- RED comprobado: fallaban las tres variantes con `.` (9C `that`, 7A `about` y 9 `with`) y la prueba del Item 9, que daba `quote_elsewhere` con `Item 9` porque el Item 8 se lo tragaba.

## Mutaciones

- Re-anclada la fila `{4,}`→`{1,}` (el `old` ahora es `[^\W\d_A-Z]{4,}(?![\w'])")`), con la misma intención.
- 4 filas nuevas: quitar la exclusión de conectores, quitar `with`, quitar `that`, y quitar el límite de palabra del conector (`understated`).

## Puerta

- Suite (`VALOR_REQUIRE_GOLDEN=1`): **3514 passed** en 916 s.
- `ruff check -q .`: sin salida.
- `mutate --task p3-13`: 124 filas, **117 KILLED por aserción, 5 por error y 2 TIMEOUT**, los dos de la memoización (`a reading that failed once is not tried again`, `a failed reading is remembered`). 0 SURVIVED. La fila de M-C muere ya por aserción.
- `anchors.py HEAD`: 1259 filas, 0 malas.
- `git status`: limpio tras mutate y tras el commit. Temp root borrado.

## Decisiones y dudas

- La lista de conectores es cerrada. Una frase cuyas palabras en minúscula sean todas conectores (`Item 3. See Note 12 within Part II.`) se tomaría por encabezado. Es improbable y no he encontrado ningún título real que la lista no cubra.
- La prueba de títulos importa `_heading`, que es privada, para probar la regla línea a línea. La conducta de punta a punta la cubre la prueba del Item 9.
- Las reglas comunes dicen que el trailer es «Sonnet 5.5» y el encargo dice «Opus 5.5»: he usado Opus 5.5, como pide el encargo.
- Incidencia de proceso: una primera pasada de la suite corrió a la vez que mutate y con un temp root inexistente (3514 errores). No cuenta; la buena es la de arriba, lanzada sola.
