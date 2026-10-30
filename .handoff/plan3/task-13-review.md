# Revisión tarea 13 (citas literales) — rev13

Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t13`, HEAD `69c90f4` (diff `d05a268..69c90f4`).

## Veredictos

- **Cumplimiento del brief: CUMPLE.**
- **Calidad: CHANGES.** Ningún Critical, pero cinco Important: cinco formas de que una cita falsa, mal ubicada o truncada pase (o de que una cita buena falle). Tres vienen literalmente del brief (el código es idéntico al brief), así que la decisión es del controlador, no del implementador.

Hallazgos: 0 Critical, 5 Important, 8 Minor.

## Cumplimiento

- `src/valor/citations.py`, los tres ficheros de pruebas y el bloque de `tools/mutations.toml` son idénticos byte a byte (salvo espacios finales) a los del brief; comprobado con un script que extrae los bloques del brief y los compara. Los cuatro cambios de `notecheck.py` (docstring, import, cuentas + llamada, `_citations`) están presentes tal cual.
- Solo se tocan los seis ficheros previstos. No sobra nada. Las 36 pruebas nuevas se recogen (`--collect-only`: 36).
- La regla 3 de la spec se cumple en su letra: la cadena citada debe estar en el texto almacenado del documento o snapshot citado, dentro de la página o sección citada. El orden en `check_note` es el pedido (antes de los marcadores externos).
- Discrepancia menor del informe: dice «anchors HEAD: 895 filas»; 895 es el recuento de la base `d05a268`. En HEAD son 914 (895 + las 19 filas nuevas), 0 malas.

## Puerta reproducida (todo verde)

| Paso | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`) | 2720 passed en 716 s |
| `ruff check -q .` | sin salida |
| `mutate --task p3-13` | 18 KILLED por aserción + 1 KILLED por error (AttributeError, el esperado); 0 SURVIVED, 0 BROKEN |
| `anchors.py HEAD` | 914 filas, 0 malas (base: 895) |
| `git status` tras mutate | limpio |

## Ataques que NO colaron (fallan por el lado seguro)

Probados con `verify` y `check_note` sobre textos propios en el temp root:

- Homoglifos: `е` cirílica, latinas de ancho completo, ZWJ dentro de una palabra, `⋯`, puntos suspensivos con espacios (`. . .`), `..`, `....`: todos `citation_quote_not_found` o `citation_malformed`. `normalise_for_match` solo hace NFC + tabla de tipografía + `casefold`, no NFKC, así que no hay equivalencias inesperadas.
- Lo que sí se pliega, y es tipografía de verdad: NBSP, guion suave y espacio de ancho cero (se quitan en la cita; el texto guardado ya viene plegado), comillas/guiones curvos, ligaduras (`ﬁnancial`), mayúsculas.
- Cita de otro documento: `citation_quote_not_found`; documento desconocido: `citation_unknown_document`; texto retocado: `citation_text_changed`; hash y decodificación salen de los mismos bytes leídos (sin TOCTOU).
- Cita en otra página: `p. 1` no ve la página 2; `pp. 1-2` sí; `p. 0`, `p. 4`, `pp. 3-2`: `citation_page_missing`. Documento sin `\f` con `p. 3`: `citation_locator_unsupported`.
- Cita de un trozo de otra sección con `Item 1A`: `citation_quote_elsewhere` (salvo los casos de abajo).
- Comentario HTML con cita dentro (verdadera o inventada): ni cuenta ni falla (decisión 7). Un comentario dentro de la cita (`«… <!-- x --> …»`) hace fallar la cita.
- Una cita con `[Cita: …]` o `[CITA: …]` (mayúsculas), con `**` entre medias, con salto de línea antes del marcador, o con comillas desparejadas: falla (`citation_without_quote`/`quote_without_citation`/`uncited_number`).
- Una cita de un filing sin lugar (`[cita: DOC]`) por `check_note`: `citation_malformed`.

## Hallazgos

### Important

**I1. Una línea que empieza por «Item N» dentro del cuerpo corta la sección real y abre una falsa — CONFIRMADO.**
`src/valor/citations.py:130-151` (`_section`). Cualquier línea que empiece por `Item <otro número>` cuenta como límite (`others`) y cualquiera que empiece por el `Item` pedido cuenta como inicio (`found`), sin exigir que sea un encabezado. Una referencia cruzada al principio de un párrafo basta. Texto de prueba:

```
Item 7. MD&A
Management's discussion starts here and it is long enough.
Item 1A of this Form 10-K describes the risks we face in more detail.
Our biggest customer is leaving us next year and nobody can replace it.
Item 8. Financial Statements
```

- `«Our biggest customer is leaving us next year» [cita: DOC, Item 7]` → `citation_quote_elsewhere` (la cita correcta FALLA, porque la línea de referencia cierra el Item 7).
- La misma cita con `[cita: DOC, Item 1A]` → **pasa** (la línea de referencia abre un «Item 1A» que llega hasta el `Item 8`). Cita mal atribuida que pasa, y la buena que falla.

Los textos de un 10-K salen de `html_to_text` con un bloque por línea, así que un párrafo que empieza por «Item 1A of this report…» o «Item 7, …» es normal. Corrección: un encabezado de familia solo cuenta si la línea es corta (p. ej. ≤ 100 caracteres tras plegar) y tiene la forma `Item N` + separador (`.`, `:`, `-`, fin de línea) + título corto; las líneas largas de prosa no abren ni cierran secciones. Prueba de regresión con el texto de arriba y una fila de mutación para el límite de longitud.

**I2. Una cita de una sola palabra, o solo de una cifra, pasa como cita verificada y blanquea el número — CONFIRMADO.**
`src/valor/citations.py:154-170` (`verify`: el mínimo de `MIN_PIECE_WORDS` solo se aplica si hay más de un trozo) y `src/valor/notecheck.py:334-349` (se blanquea todo el tramo `«…» [cita: …]`). Con el documento de la prueba (contiene «45 days of inventory»):

- `La deuda neta ascendió a «45» [cita: DOC, Item 1A].` → sin hallazgos, `citations_verified=1`, `uncited=0`. Sin la cita: `uncited_number`.
- `Los ingresos fueron «1.2 billion» [cita: DOC, Item 1A].` y `El riesgo es «the» [cita: DOC, Item 1A].` → también pasan.

Es el «cita corta que casa en cualquier sitio»: la cifra existe en la sección, pero la frase del redactor no tiene nada que ver con ella, y la regla 6 queda burlada con un par de comillas. Corrección: un trozo único con marcador exige al menos `MIN_PIECE_WORDS` palabras y al menos una palabra alfabética (nunca solo cifras ni símbolos); mismo mínimo que ya se pide a los trozos con puntos suspensivos. Cambia las pruebas que usan «markets smartphones» (2 palabras). Añadir fila de mutación.

**I3. Los puntos suspensivos unen trozos a cualquier distancia (hasta toda la sección o página) — CONFIRMADO. (Viene de la decisión 4 del brief.)**
`src/valor/citations.py:88-97` (`occurs`): cada trozo se busca desde el final del anterior sin cota de distancia; tres palabras por trozo es un mínimo muy bajo. Con una sección de varias líneas:

```
Revenue grew 12% in the year, but the company is under investigation by the SEC for accounting fraud.
… (otras líneas) …
The auditors have issued an unqualified opinion on the statements.
```

`«the company is under investigation by the SEC ... unqualified opinion on the statements»` → pasa. Cada trozo es literal, la frase compuesta dice algo que el documento no dice. Sobre una página web de 6 MB, o un Item de 100 páginas, los trozos pueden estar a megabytes. Corrección: exigir que los trozos estén dentro de la misma línea (párrafo) del texto almacenado, o a menos de N caracteres (p. ej. 1 500); si el redactor quiere unir párrafos, que use dos citas. Fila de mutación para la cota.

**I4. Un lugar dado como encabezado casa con casi cualquier cosa si es corto — CONFIRMADO.**
`src/valor/citations.py:134` (`elif norm and wanted in norm and len(norm) <= len(wanted) + 15`). Es una búsqueda por subcadena, sin mínimo de longitud: con el texto de prueba, `[cita: DOC, e]`, `[cita: DOC, .]` y `[cita: DOC, n]` hacen pasar una cita del `Item 8` (casan con líneas cortas como `None.`, y la ventana de 40 000 caracteres cubre el resto). Un lugar basura da una verificación «de sección» sin sección. Además, cada línea corta que contenga el encabezado (cabeceras de página repetidas, índices, «See Risk Factors») abre su propia ventana de 40 000 caracteres, y se unen todas. Corrección: mínimo de longitud del encabezado (≥ 4 caracteres y no una sola palabra vacía), exigir que la línea EMPIECE por el encabezado (tras quitar el prefijo `Item N.`) o sea igual, no que lo contenga; documentar que la cota de 40 000 es de «demasiado ancha», no «falla por el lado seguro» como dice la decisión 3 (el lado seguro solo vale cuando la ventana se queda corta).

**I5. El final de un trozo puede cortar una palabra en un apóstrofo, un guion o un `%` — CONFIRMADO.**
`src/valor/citations.py:93`: el inicio prohíbe `[\w.,-]` delante, pero el final solo prohíbe `\w` o `[.,]\d`. Resultado, con texto «The Company can't guarantee future profits…»: `«The Company can»` → pasa (cita truncada con el sentido invertido). Igual: `«… are non»` contra `non-GAAP`, `«We expect cash»` contra `cash-flow`, `«net sales increased 8»` contra `8%`. La prueba del brief cubre `GAAP`/`non-GAAP` solo por el principio. Corrección: simetría en el final: `(?![\w'’%-]|[.,]\d)` (con `fold_typography` el `’` ya es `'`). Casos de prueba: `can`/`can't`, `non`/`non-GAAP`, `8`/`8%`.

### Minor

**M1. Lo que el comprobador no ve como cita — CONFIRMADO. (Decisiones 1 y 6 del brief.)**
`src/valor/citations.py:27-31`, `src/valor/notecheck.py:361-364`. Sin `[cita:]` y sin hallazgo: comillas simples (`‘…’`, `'…'`), `„…“`, `‹…›`, un bloque `>` de Markdown, cursivas, una cita con comillas rectas partida en dos líneas, y cualquier cita de 3-4 palabras («la empresa jamás pagará») porque el umbral es 5 pero el texto de la decisión dice que son énfasis las de «una o dos». Partir una frase falsa en trozos de 4 palabras con comillas contiguas también pasa: `Dijo «la empresa jamás pagará»«ningún dividendo a nadie».` → sin hallazgos. Un `5"` suelto desparea las comillas rectas y deja sin detectar una cita de 5 palabras en la misma línea. Es un riesgo residual aceptado por el brief; conviene que la skill obligue a «…», y valorar marcar `>` y comillas simples de 5+ palabras.

**M2. Huecos de pruebas: 11 mutantes míos sobreviven a las tres suites nuevas, a `test_notecheck.py` y a los CLI — CONFIRMADO.**
Probados en una copia (`.../rev13/copy`, no en el worktree), cada uno aplicado de uno en uno:
1. `_PARAGRAPH` sin la barrera de línea en blanco (una cita ya no se corta en un párrafo).
2. Quitar `[.,;]?` entre la cita y el marcador (`«…». [cita:]` ya no se prueba).
3. `MIN_PIECE_WORDS = 2` (no hay prueba de que un trozo de dos palabras sea `citation_malformed`).
4. Pegar los tramos de sección sin el `\n` (`"".join(spans)`).
5. `own[1] == family[1]` → `own` (un `Part 1` casaría con `Item 1`).
6. `except OSError` → `except FileNotFoundError`.
7. `not source.sha256` suprimido de la comprobación de texto ausente.
8–10. Las tres guardas `visible()` de `_citations` (solo se prueba la última, en `quote_without_citation`): una cita con marcador dentro de un comentario, o un `[cita:]` suelto dentro de un comentario, no tienen prueba aunque la decisión 7 dice «no cuenta ni falla».
11. `d.get("kind", "document")` → `"web"` en `sources_of`: ninguna prueba de `check_note` cita un filing sin lugar, así que la conversión run → `Source.kind` no se ejerce de punta a punta.
(También sobreviven `token[:80]` y el borde `a <= position`, equivalentes o triviales.) Corrección: una prueba por cada uno, y filas de mutación para los 8-11 y 3.

**M3. `int()` revienta con un número de página de más de 4 300 cifras — CONFIRMADO.**
`src/valor/citations.py:109`. `p. 999…9` (5 000 cifras) sobre un texto con páginas: `ValueError: Exceeds the limit (4300 digits)` y traza en vez de un hallazgo. Entrada absurda; limitar `\d{1,6}` en `PAGE`.

**M4. Rendimiento: cada cita relee, rehashea y renormaliza el documento entero — CONFIRMADO.**
`src/valor/citations.py:68-80`, `115-151`, `154-170`. Con un texto sintético de 6,6 MB, una cita tarda ~4 s (`Item 1A`) y ~3 s (encabezado); un 10-K típico (~1 MB) ronda 0,5-1 s, o sea de 20 a 60 s para una nota con 40-60 citas, en cada `check-note`. Cachear por documento dentro de `_citations` (texto, `whole` y las líneas normalizadas).

**M5. `<!--` dentro de un código en línea o un bloque cercado oculta la cita al comprobador — PLAUSIBLE.**
`src/valor/notecheck.py:326-332`. La regex `COMMENT` ignora que Markdown muestra `` `<!-- «…» -->` `` tal cual (dentro de código no es comentario). La semántica ya estaba así desde la tarea 11 para las cifras; esta tarea la hereda para las citas. Depende de cómo pinte el PDF (tarea posterior). Un bloque cercado sin comentario sí se lee (se marca `quote_without_citation`).

**M6. Los saltos de bloque se tratan como espacios: una cita puede unir el final de un párrafo con el principio del siguiente, o un encabezado con su párrafo — CONFIRMADO. (Decisión 4 del brief.)**
`citations.py:75-76`/`normalise_for_match`: `…and do not expect to we are confident that results will improve` (dos párrafos distintos) → pasa; `Item 1A. Risk Factors We have never paid dividends` → pasa. En HTML cada línea es un bloque (no un salto blando como en un PDF), así que unir líneas es más laxo de lo necesario para esas fuentes.

**M7. `[cita: DOC, Item 1A, Risk Factors]` da `citation_section_missing` — CONFIRMADO.**
La prueba de `split_cita` dice que el lugar puede llevar comas, pero `_section` no acepta `Item 1A, Risk Factors` (`FAMILY.fullmatch` falla y el encabezado «item 1a, risk factors» no es subcadena de «item 1a. risk factors»). Falla por el lado seguro; el mensaje («no es el principio de una línea») despista. Aceptar un lugar `Item N` seguido de coma y título (usar solo el `Item N`) o decirlo en el mensaje.

**M8. El informe cita «895 filas» como recuento de anchors de HEAD — CONFIRMADO.** Son 914; 895 es la base. Sin efecto en la puerta.

## Notas

- Todo lo que he lanzado fuera del worktree está en `/home/josemi/.cache/va-pt/rev13` (copia para mutantes, scripts en el scratchpad de la sesión). El worktree queda con `git status` limpio.
- I3, I4 (parte del lado seguro de la decisión 3) y M1/M6 son consecuencias del brief tal cual; el implementador copió el brief sin desviaciones, que era lo que se le pedía. I1, I2 e I5 son fallos del diseño del brief que tampoco cubren sus pruebas.


---

# Re-revisión ronda 1 (tarea 13) — rr13

Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t13fix`, HEAD `d74ed67` (diff `de575e6..d74ed67`, ramas `35706a9` + `d74ed67`). Brief vinculante: `task-13-brief-85ab361.md` + `task-13-amendment.diff`; dictámenes: líneas de la tarea 13 de `progress.md`.

## Veredictos

- **Cumplimiento: CUMPLE.** Los cinco Important, los Minor aplicables, el delta de 85ab361 (raya larga `—` como separador solo en la comparación, trozos de ≥3 palabras, `documents.py` en el alcance), los pendientes arrastrados (`urls`, run a mano sin `engine`/`as_of`) y los cinco dictámenes del controlador están implementados y probados. Cada cifra del informe se reproduce.
- **Calidad: CHANGES.** 0 Critical, **2 Important**, 6 Minor. Ninguno deja pasar texto inventado dentro de una cita verificada, pero uno hace imposible citar el Item 5 de un 10-K estándar (y deja pasar su texto como «Item 4») y el otro convierte la búsqueda con puntos suspensivos en cuadrática.

Hallazgos: 0 Critical, 2 Important, 6 Minor.

## Puerta reproducida

| Paso | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`, pytest en el worktree) | 3374 passed en 620 s |
| `ruff check -q .` | sin salida |
| `mutate --task p3-13` (con `PYTHONPATH=<worktree>/src`) | 68 KILLED (64 por aserción, 4 por error), 0 SURVIVED, 0 BROKEN |
| `anchors.py HEAD` | 1203 filas, 0 malas |
| `git status` del worktree tras mutate | limpio |

Todo lo demás se ha ejecutado en copias bajo `/home/josemi/.cache/va-pt/rr13` (`copy/` para los ataques, `mcopy/` para mutantes a mano), no en el worktree.

## Estado de cada hallazgo original

| Hallazgo | Estado | Evidencia |
|---|---|---|
| I1 «Item N» en prosa abre/cierra secciones | **FIXED** para el caso del informe; con dos residuos (M-a, M-b) y un efecto nuevo (I-1) | El texto exacto de la revisión: `Item 7` → pasa; `Item 1A` → `citation_section_missing`. La línea `Item 1A of this Form 10-K…` ya no es encabezado (`FAMILY` exige fin de línea o separador + título) |
| I2 cita de una palabra o solo cifras blanquea el número | **FIXED** | `«45»`, `«1.2 billion»`, `«the»`, `«45 days of inventory»` → `citation_quote_too_short`; por `check_note` además `uncited_number` y `citations_verified=0`. La cita fallida ya no exime sus cifras (solo se blanquea el marcador) y no se informa dos veces |
| I3 puntos suspensivos a cualquier distancia | **FIXED según el dictamen** (400 caracteres, mismo tramo, en orden) | Trozos a 400 → pasa; a 401 y a 5000 → `citation_quote_not_found`; desordenados → `not_found`; de secciones distintas → `elsewhere`. Residuo aceptado por el dictamen: ver M-e |
| I4 lugar corto/subcadena | **FIXED según el dictamen** | `e`, `.`, `n`, `ris`, `isk Factors`, `Risk Fact` → `citation_section_missing`; `Risk`, `risk factors` pasan; línea larga que empieza por las palabras no es encabezado. Residuo: M-c |
| I5 final de trozo dentro de una palabra | **FIXED** para `'`, `-`, `%` (y el inicio tras `'`) | `can`/`can't`, `non`/`non-GAAP`, `cash`/`cash-flow`, `8`/`8%`: `not_found`. Residuo: M-d |
| M1 comillas simples, `>`, 3-4 palabras | Aparcado por el dictamen | Sin cambios; las cifras dentro siguen tokenizadas |
| M2 once mutantes vivos | **FIXED** | Todos con prueba y fila; 68/68 KILLED. Pero 3 mutantes nuevos míos sobreviven (M-f) |
| M3 `int()` con 5000 cifras | **FIXED** | `p. 9…9` (5000) → `citation_section_missing`, sin traza |
| M4 rendimiento: releer y renormalizar | **FIXED, con una regresión** en `occurs` (I-2) | Con caché: texto de 5 MB, 12 verificaciones sobre 6 lugares, 2,8 s de CPU en total (~0,4 s por lugar nuevo, ~0 por repetido). Sin caché cada cita releía y renormalizaba |
| M5 `<!--` en código en línea | **PARTIAL** | Código en línea: la cita se lee y falla (`` `<!-- «mala» [cita:…] -->` `` → `citation_quote_not_found`). Bloque cercado: sigue oculta (ver «Solo mención») |
| M6 saltos de bloque como espacios | Aparcado por el dictamen | Ver M-e |
| M7 `Item 1A, Risk Factors` | **FIXED** | Resuelve; `Item 1A, Legal Proceedings` → `section_missing`; `Item 1B, …` → `elsewhere` |
| M8 «895 filas» | Sin objeto | El informe de ronda 1 da 1203/0 malas, que coincide |
| Pendiente `urls` | **FIXED** | Cualquier elemento de la lista `urls` registra la URL externa; una cadena suelta se ignora (prueba y fila) |
| Pendiente run a mano sin `engine`/`as_of` | **FIXED** | `check_note` directo ya no revienta (`.get`); el CLI ya devolvía `run_file` (`cmd_check_note` comprueba las claves) |
| Delta 85ab361 (raya larga) | **FIXED** | `grew sales strongly—driven by services` casa por `driven by services`; `GAAP measures…` no casa con `non-GAAP` |

## Las decisiones de «gana lo más estricto»

- **(a) Mínimo de 5 palabras de texto además de ≥3 por trozo — ACEPTADA.** Es lo que pide el dictamen (2) y no rechaza citas reales de ≥5 palabras. Consecuencia, que no es defecto: una cita con 5 o más elementos `\w+` pero menos de 5 palabras con letras (`«sales were $45 million in 2023»`, 4) obliga a llevar `[cita:]` (umbral `QUOTE_WORDS`) y a la vez no se puede verificar; el redactor debe alargarla y el mensaje se lo dice.
- **(b) El título de `Item 1A, Titulo` debe coincidir — ACEPTADA con reparo de mensaje.** Un título equivocado es un lugar equivocado y falla por el lado seguro. Rechaza abreviaturas y traducciones (`Item 7, MD&A`, `Item 7, Discusión y análisis` → `citation_section_missing`), y el mensaje («is not the start of a line of this text») no dice que el problema es el título. Mejora menor: decir «el título no es el del Item N» o ignorar la parte tras la coma y avisar.
- **(c) Cota de 400 también contra el documento entero (`not_found`, no `elsewhere`) — ACEPTADA con reparo de mensaje.** Coherente con el dictamen (3) (el texto no está donde se dice). El mensaje «the quotation does not occur in DOC» es falso para trozos lejanos (cada uno existe); se lee como «cita inventada». Ver M-e.

## Hallazgos

### Important

**I-1. `HEADING_CHARS = 100` deja fuera los encabezados estándar de Item 5 e Item 12: el Item 5 no se puede citar y su texto pasa como «Item 4» — CONFIRMADO.**
`src/valor/citations.py:39` y `:142` (`_heading`). Tras plegar, el encabezado estándar «Item 5. Market for Registrant's Common Equity, Related Stockholder Matters and Issuer Purchases of Equity Securities» mide **116** caracteres y el de Item 12 («…Beneficial Owners and Management and Related Stockholder Matters»), **103**. Una línea de más de 100 caracteres ya no es encabezado, así que ni abre ni cierra secciones. Probado con un 10-K sintético con los títulos estándar (Item 3, 4, 5, 6):

- `«We have never declared or paid cash dividends on our common stock» [cita: DOC, Item 5]` → `citation_section_missing`. Con `Item 5, Market for Registrant's Common Equity` también, porque la línea no es encabezado; y por las palabras del título tampoco (`len(title) <= len(wanted) + 15`, línea 178, deja fuera un título de 116 caracteres). **No hay forma de citar el Item 5 de un 10-K con el título estándar**, que es donde están los dividendos y las recompras.
- La misma cita como `Item 4` (Mine Safety Disclosures) → **pasa**: la sección 4 se extiende hasta el `Item 6`, porque el 5 no la corta. Con un título del Item 5 acortado a menos de 100, la misma cita como `Item 4` da `citation_quote_elsewhere`, que es lo correcto.
- El código anterior (`FAMILY.match` sin tope) trataba bien estas líneas: es una regresión del arreglo de I1 (el informe de la revisión sugería «p. ej. ≤ 100», pero no con los títulos estándar delante). La prueba `test_a_line_is_a_heading_up_to_one_hundred_characters` fija el 100.

Corrección: subir el tope (160-200) y distinguir la prosa por su forma, no solo por su longitud: un encabezado no acaba en punto, `;` ni `:` (salvo `Item 7.` sola), mientras que `Item 1A. See the risk factors … here.` sí. Prueba de regresión con los títulos reales de Item 5, 7, 9 y 12 en un texto de varios Items, y fila de mutación para el tope.

**I-2. `occurs` es cuadrático en el número de lecturas del primer trozo: un 10-K o una página web con una frase repetida cuelga o tarda minutos — CONFIRMADO. (Regresión de este arreglo: el código anterior era lineal.)**
`src/valor/citations.py:107-121`. La cota de 400 solo se aplica después de encontrar el siguiente trozo (`found.start() > limits[-1]`); `finditer(haystack, found.end())` recorre el resto del texto para cada lectura del trozo anterior cuando el siguiente trozo no está cerca o no existe. Medido con tiempo de CPU (`process_time`), frase de 3 palabras repetida cada ~10 frases y un segundo trozo que no existe:

| Texto | Lecturas del trozo 1 | `occurs` actual | `occurs` anterior |
|---|---|---|---|
| 100 KB | 47 | 0,09 s | 0,00 s |
| 400 KB | 185 | 1,16 s | 0,01 s |
| 300 KB | 297 | 3,6 s | – |
| 600 KB | 590 | 13,7 s | – |

Es cuadrático (×4 el texto, ×13 el tiempo); con 3 MB y ~3 000 lecturas serían minutos por cita, y `verify` lo repite sobre `whole` si falla. Alcanza también a citas que pasan, cuando el trozo bueno es la lectura número N. Un 10-K típico (300-700 KB) con una frase de tres palabras repetida unas cien veces cuesta ≈1 s; una página web con menús repetidos, mucho más.

Corrección probada: acotar la búsqueda de cada trozo siguiente con `endpos`: `patterns[k].finditer(haystack, found.end(), found.end() + GAP_CHARS + len(piece) + 2)` (los 2 caracteres extra son para la mirada hacia delante `(?![\w'%-]|[.,]\d)`), conservando la comprobación `start <= end + GAP_CHARS`. En una versión recursiva equivalente: 0,04 s en el caso de 600 KB (7,99 s antes en la misma máquina) y 0 diferencias frente al `occurs` actual en 20 000 casos aleatorios con `GAP_CHARS = 12`. Añadir una prueba de rendimiento acotado (p. ej. 200 KB con 200 lecturas y un segundo trozo ausente, con un límite holgado de tiempo o contando llamadas) y una fila de mutación que quite el `endpos`.

### Minor

**M-a. Una línea de prosa con coma sigue siendo encabezado — CONFIRMADO.** `src/valor/citations.py:44-45` (`FAMILY`). El separador `,` se añadió para leer el lugar `Item 1A, Risk Factors`, pero se usa también para las líneas del documento. `Item 1A, "Risk Factors," of this Form 10-K describes the risks we face in more detail.` (85 caracteres) abre un «Item 1A» y cierra el Item 7: con el texto de I1 así escrito, la cita buena como `Item 7` → `citation_quote_elsewhere` y como `Item 1A` → pasa. Es I1 con una coma. Corrección: una expresión para las líneas del documento (`.`, `:`, `-` o fin, sin coma) y otra para el lugar pedido.

**M-b. Un encabezado sin puntuación (`Item 1A Risk Factors`, `ITEM 7 MANAGEMENT'S…`) ya no es encabezado — CONFIRMADO en sintético; frecuencia real PLAUSIBLE.** `src/valor/citations.py:44-45`. Antes (`FAMILY.match`) se reconocía; ahora no. En un documento todo sin puntuación ningún Item se puede citar (`Item 1` y `Item 1A` → `section_missing`, lado seguro); en uno mixto el Item anterior se traga al siguiente, con el mismo efecto que I-1. Corrección: aceptar `Item N` + espacio + título que empiece en mayúscula (decidirlo con la línea sin plegar, no con la plegada) mientras sea corta; así `Item 1A of this report…` (minúscula) sigue sin serlo.

**M-c. Un encabezado falso y corto abre una ventana de 40 000 caracteres — CONFIRMADO.** `src/valor/citations.py:178`. Un `Risk Factors` suelto en una línea del Item 7 (un viñeta, una referencia) hace que una cita del Item 7 pase como `[cita: DOC, Risk Factors]`; sin esa línea da `citation_quote_elsewhere`. El arreglo (empieza por las palabras, ≥4 caracteres) cierra la subcadena, no esto; el dictamen (4) no pedía más. Aviso: la cota de 40 000 sigue siendo «demasiado ancha», no «falla por el lado seguro». Mejorar sería exigir que el lugar por palabras coincida con una línea que no esté repetida en el cuerpo, o que no admita más de una ocurrencia sin avisar.

**M-d. Más caracteres pegados al borde de un trozo — CONFIRMADO.** `src/valor/citations.py:107`. El borde solo mira `\w`, `'`, `%`, `-` y `[.,]\d`. Pasan: `we may pay cash and` contra «cash and/or stock» (el sentido cambia), `…We sell in the U` contra «U.S.», `5/share in 2023…` contra «$5/share» (inicio tras `$`), `or stock in future years` contra «and/or stock». Corrección: definir el borde por espacios o signos de cierre/apertura (`^|[\s("«\[]` delante; `$|[\s)"»\].,;:!?]` detrás, sin `/`, `&`, `$`, `.letra`).

**M-e. Detalles de los puntos suspensivos — CONFIRMADO.** (1) La raya larga se cambia por ` - ` y ese guion cuenta como una palabra del trozo: `Net sales for the year rose ... growth—driven` pasa el mínimo de 3 palabras con dos palabras reales (`growth driven` sin raya da `citation_malformed`). (2) Con 400 caracteres los trozos pueden seguir uniendo párrafos contiguos: dos frases de líneas distintas, a 314 caracteres y con cuatro líneas de por medio (la acusación de fraude y la opinión del auditor del informe original), siguen pasando como una sola frase; es la decisión del dictamen y el aparcado M6, pero conviene que la skill obligue a dos citas. (3) El mensaje de trozos lejanos («does not occur in DOC») es falso: cada trozo existe. Un código aparte (`citation_pieces_far_apart`) o una frase que cite los 400 lo arreglaría. (4) Pre-existente, no regresión: `....` (cuatro puntos) y `(…)` no son puntos suspensivos; un redactor español los usa y recibe `not_found`.

**M-f. Tres mutantes míos sobreviven a las suites nuevas, a `test_notecheck.py` y al CLI — CONFIRMADO.** Probados uno a uno en `mcopy/` (no en el worktree), con 19 mutantes en total (16 muertos):
1. `title.startswith(wanted)` → `wanted in title` en `_starts_with_words` (un lugar `Factors` o `Staff Comments` no debería nombrar `Risk Factors`/`Unresolved Staff Comments`; la prueba solo tiene fragmentos del principio o del final cortados dentro de una palabra).
2. `finditer(haystack, found.end())` → `found.start()` en `occurs`: los trozos podrían solaparse. Con el código actual `alpha beta gamma delta ... delta epsilon zeta` contra «alpha beta gamma delta epsilon zeta eta theta» da `not_found` (bien), pero ninguna prueba lo exige.
3. `_citations` sin pasar `cache` a `verify`: no cambia ningún resultado y ninguna prueba del `check_note` cuenta lecturas, así que el cableado de la caché no está probado (la prueba de `verify` sí).
Corrección: una prueba por cada uno y filas de mutación 1 y 2.

## Solo mención (Tarea 11, ya en cola)

- Un `<!--` dentro de un bloque cercado (```` ``` ````) oculta la cita al comprobador y también sus cifras: `` ```\n<!-- «…9.9 billion…» [cita: …] -->\n``` `` → sin hallazgos, `citations=0`. El arreglo de esta ronda cubre solo el código en línea (`INLINE_CODE`), y en él las cifras dentro del comentario siguen sin verse (` `<!-- 9.9 billion -->` ` → sin hallazgos), como avisa el informe. Entra en la ronda 3 de la Tarea 11 junto con `strip_comments`.

## Cosas comprobadas que están bien

- Comentarios HTML: una cita falsa entera dentro de un comentario no cuenta ni falla (decisión 7); con solo el marcador en el comentario, la cita queda sin marcador (`quote_without_citation` + `uncited_number`); con un comentario justo detrás del marcador o dentro de la cita, se verifica y falla (`citation_quote_not_found`).
- Un `<!--` abierto en código y cerrado fuera, o al revés: la cita se lee y falla.
- Cita con número alterado y el marcador correcto: `citation_quote_not_found` + `uncited_number`; con documento desconocido o texto retocado, igual; sin doble informe de `quote_without_citation`.
- Un lugar con cifras (`Item 1A 9.9 billion`) no blanquea `9.9`: `citation_section_missing` + `uncited_number`.
- `occurs` frente a un oráculo de fuerza bruta (20 000 casos aleatorios, `GAP_CHARS = 12`): solo difiere en 2 casos con trozos que se solapan a sí mismos (`b b b` en `b b b b`), por el lado seguro.
- Caché: guarda también los fallos (`SourceProblem`) y los repite en cada cita; la clave incluye el lugar.
- `normalise_for_match` solo la usa `citations.py`; el cambio de la raya larga no afecta a otros módulos (`test_documents` en verde).
- Las filas de mutación reflejan los 11 mutantes de la ronda 0 más las nuevas; ninguna fila decorativa (todas KILLED, también las 4 por error).

## Notas

- El worktree queda con `git status` limpio. Los ataques, la copia de `src` y los mutantes están en `/home/josemi/.cache/va-pt/rr13` (se borra al terminar).
- Mediciones de CPU tomadas con la máquina cargada por otros agentes (carga 7-13 en 4 núcleos); se dan en tiempo de CPU, no de reloj.


---

# Re-revisión ronda 2 (tarea 13) — rr13b

Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t13fix`, HEAD `f85bc0f` (diff `d74ed67..f85bc0f`, cuatro ficheros: `citations.py`, `test_citations.py`, `test_cite_check.py`, `tools/mutations.toml`). Dictámenes del controlador para esta ronda (últimas líneas de la tarea 13 en `progress.md` y el encargo): prefijo `Part I, Item 1.` aceptado; encabezado sin puntuación solo si la línea empieza por `Item <N>`; títulos sin `Item` ignorados en un 10-K; párrafos contiguos dentro de 400 caracteres aceptados.

## Veredictos

- **Cumplimiento: CUMPLE** con lo que se pedía en esta ronda (I-1, I-2 y los menores, salvo lo aceptado). Solo se tocan `citations.py`, sus pruebas y `mutations.toml`; no se toca `notecheck.py` ni `tokens.py`. Con una salvedad que no es de esta ronda y que corrijo de la mía anterior: el delta de la raya larga (85ab361) no funciona de punta a punta (ver I-A).
- **Calidad: CHANGES, pero ligero.** 0 Critical, **1 Important** (heredado de la ronda 1, no regresión de esta), **6 Minor**. Los dos Important de la ronda 1 están resueltos y no he encontrado ninguna cita inventada que pase por lo nuevo (el único caso de cita mal atribuida que pasa está en M-A).

Hallazgos: 0 Critical, 1 Important, 6 Minor.

## Puerta reproducida (todo verde)

| Paso | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`, pytest en el worktree) | 3392 passed en 919 s |
| `ruff check -q .` | sin salida |
| `mutate --task p3-13` (`PYTHONPATH=<worktree>/src`) | 102 KILLED (97 por aserción, 5 por error), 0 SURVIVED, 0 BROKEN (el informe dice 96+5; son 97+5, mismo total) |
| `anchors.py HEAD` | 1237 filas, 0 malas |
| `git status` del worktree tras mutate | limpio |

Todo lo demás se ha ejecutado sobre una copia (`git archive f85bc0f`) en `/home/josemi/.cache/va-pt/rr13b/copy` (ataques con scripts del scratchpad, mutantes a mano en `mcopy/`), nunca sobre el worktree. En una incidencia mía, un `find /` buscando 10-K de ejemplo empezó a recorrer `/mnt/c` (solo nombres de fichero, no se leyó nada) y lo corté al instante; no hay 10-K reales en el repo (el único HTML de `tests/golden` es solo una cabecera iXBRL).

## Estado de cada hallazgo de la ronda 1

| Hallazgo | Estado | Evidencia ejecutada |
|---|---|---|
| **I-1** `HEADING_CHARS=100` deja fuera Item 5 e Item 12 | **FIXED** | 10-K sintético con los títulos estándar (Item 1, 1A, 1B, 2, 3, 4, 5 de 116 caracteres, 6, 7 de ~97, 7A, 8, 9, 12 de 103) en 6 maquetaciones (más la de punto final, ver M-A): título en la misma línea, `Item N.` y título en líneas separadas, MAYÚSCULAS, sin puntuación (`Item 1A Risk Factors`), con guion, y `Part I, Item N.` en una línea; todas con `PART I` suelta y con índice con números de página (`Item 1A. Risk Factors 8`, `Item 5. … Equity Securities 23`). En las seis las 11 citas buenas pasan y las 7 citas mal atribuidas (1A→1, 1A→1B, 5→4, 5→7, 7→5, 9→8, 12→9) fallan con `citation_quote_elsewhere`. El caso del informe (la cita del Item 5 se colaba como «Item 4») ya no ocurre. |
| **I-2** `occurs` cuadrático | **FIXED** | 3 palabras repetidas cada ~10 frases y 2.º trozo ausente: 100 KB 0,015 s; 400 KB 0,08 s; 600 KB (687 lecturas) 0,07 s; 3 MB (3431 lecturas) 0,34 s. Lineal (antes 13,7 s a 600 KB). Frente a un oráculo de fuerza bruta con `GAP_CHARS=12`: 30 000 casos aleatorios (5 463 positivos), **0 diferencias** (el `+2` de la ventana es justo: las filas `+0` y `+1` mueren). Caveat menor en M-F. |
| **M-a** prosa con coma abre sección | **FIXED** | `Item 1A, "Risk Factors," of this Form 10-K…`, `Part II, Item 1A, "Risk Factors," …`, `Item 1A of this …`, `Item 1A Risk Factors in this … describes …` ya no son encabezado: `Item 7` pasa, `Item 1A` → `citation_section_missing`. |
| **M-b** encabezado sin puntuación | **FIXED** | `Item 1A Risk Factors`, `ITEM 1A RISK FACTORS`, `Item 1A—Risk Factors`, `Item 7 Management's Discussion and Analysis` son encabezado; `Item 1A of …`, `Item 1A describes …`, `Section Civil Penalties`, `Note 5 describes …`, `Section 404 of the …` no. (Residuos de forma: `Item 6 [Reserved]` sin puntuación no es encabezado porque `[` no es mayúscula; prosa sin punto final con mayúscula tras el número, p. ej. `Item 1A Risk Factors describe the risks we face`, sí lo es; ambos raros.) |
| **M-c** encabezado falso abre ventana de 40 000 | **FIXED en 10-K** | En un texto con `Item`, un `Risk Factors` suelto dentro del Item 7 ya no abre sección (`Risk Factors` → `citation_quote_elsewhere`). En una página web sin `Item` sigue abriéndose (no se puede distinguir; aceptado por el dictamen). |
| **M-d** más bordes de trozo | **FIXED** | `and/or`, `U.S.`, `$5/share`, `can't`, `non-GAAP`, `8%`, `8.5`: los recortes por dentro dan `citation_quote_not_found`; las citas completas pasan. Diferencial con 1 837 subcadenas alineadas a palabra de 20 frases de 10-K (paréntesis, comillas, `%`, `$`, `/`, `;`, `:`, `(1)`, `—`): **0 citas legítimas que el patrón de la ronda 1 aceptaba y el nuevo rechaza**. Lo único que se rechaza ahora y antes no: empezar tras `$`, `/`, `&`, `*` o acabar antes de `/`, `&`, `*`, `(`, `®`, `™` (`net sales of iPhone` contra `iPhone®`), que es lo que pide el dictamen. |
| **M-e (1)** raya cuenta como palabra | **FIXED** | `rose … growth—driven` → `citation_malformed`; con 3 palabras reales pasa. |
| **M-e (2)** trozos unen párrafos contiguos | Aceptado por dictamen | Sin cambios (400 caracteres). |
| **M-e (3)** mensaje de trozos lejanos | **FIXED** | Trozos a >400 en la misma sección → `citation_pieces_far_apart` con mensaje correcto; desordenados o ausentes → `citation_quote_not_found`; en secciones distintas → `citation_quote_elsewhere`. |
| **M-e (4)** `....` y `(…)` | Sin tocar (preexistente) | Siguen dando `citation_quote_not_found`. No se pedía. |
| **M-f** tres mutantes vivos | **FIXED** | `startswith`→`in`, `found.end()`→`found.start()` y cableado de la caché: con fila y prueba, los tres KILLED. |
| M5 `<!--` en bloque cercado | Tarea 11 | Sin cambios aquí. |
| **Delta 85ab361 (raya larga)** | **PARTIAL** (corrijo mi FIXED de la ronda 1) | Ver I-A. |

## Hallazgos

### Important

**I-A. La raya larga no separa palabras con un texto guardado de verdad: el delta de 85ab361 solo funciona en las pruebas — CONFIRMADO. (Preexistente de la ronda 1, no regresión de esta; lo di por bueno porque las pruebas escriben `—` directamente en el texto.)**
`src/valor/documents.py:127` (`html_to_text`) y `:49-51` (`fold_typography`, `_FOLD` mapea U+2014 a `-`). El texto que guarda el motor ya trae la raya larga plegada a un guion, así que `normalise_for_match` (que cambia `—` por ` - `) no la ve nunca en el lado del documento. Con `html_to_text(b"<p>Services grew strongly—driven by iPhone sales across all regions this year.</p>")` el texto guardado es `Services grew strongly-driven by iPhone sales…` y:

- `driven by iPhone sales across all regions this year` (exactamente la cita que el amendment dice que debe casar) → `citation_quote_not_found`.
- `Services grew strongly—driven by iPhone sales across all regions` (copiada del filing renderizado) → `citation_quote_not_found`.
- Solo pasa la versión con guion pegado (`strongly-driven by …`). Con el texto escrito a mano con `—` (como las pruebas) → pasa.

Cae por el lado seguro (rechaza, no acepta), pero es justo el rechazo de citas legítimas que el amendment quería quitar. Corrección (en `documents.py`, que entra en el alcance de la ronda): que el texto guardado conserve la separación: p. ej. `_FOLD` mapea U+2014 a ` - ` (o no lo pliega y `normalise_for_match` ya lo trata), con una prueba de punta a punta `html_to_text` → `verify`. Solo cambia los documentos que se registren después (los hashes viejos no se tocan).

### Minor

**M-A. Un encabezado `Item N. Título.` con punto final ya no es encabezado: regresión frente a la ronda 1, y el último elemento del índice se traga el documento — CONFIRMADO el mecanismo, frecuencia real PLAUSIBLE.** `src/valor/citations.py:182` (`norm[-1] in ".;:,"`). El tope se puso para que `Item 1A. See the risk factors described here.` no lo sea, pero también descarta `Item 3. Legal Proceedings.` (la ronda 1 lo aceptaba). Con un 10-K cuyos encabezados del cuerpo acaban en punto (índice sin punto): las 11 citas buenas fallan (`citation_quote_elsewhere` / `citation_section_missing`, lado seguro), pero además `Item 8` (el último del índice, cuyo tramo no encuentra ya ningún `Item` posterior que lo corte) acepta cualquier cita del documento: la cita del Item 1 y la del Item 9 pasan como `Item 8`. Lo corriente (Apple, KO, WMT, MU) no lleva punto, así que no afecta a lo que se analiza hoy. Corrección propuesta: rechazar el punto final solo si el título tiene alguna palabra de 4 o más letras en minúscula (prosa: `see the risk factors described here`), y aceptarlo si está en Title Case (`Legal Proceedings.`, `Management's Discussion and Analysis of Financial Condition and Results of Operations.`).

**M-B. El lugar `Part I, Item 1A` (la forma natural de citar un 10-K) da un error que despista — CONFIRMADO.** `FAMILY` lee `Part I, Item 1A` como `Part I` con título `item 1a`; los encabezados del documento sí aceptan el prefijo (`PART_PREFIX`) pero el lugar pedido no. Resultado: `citation_section_missing: … the text has part i, but under another title: cite it by its number alone` (consejo equivocado: «cita `Part I`»). Igual con `Part II, Item 7`, `PART I, ITEM 1A`. Falla por el lado seguro. Corrección: quitar `PART_PREFIX` también de `wanted` antes de `FAMILY.match`. Variante del mismo estilo: `Item 1A Risk Factors` (solo espacio) se acepta como línea del documento pero no como lugar (`section_missing`).

**M-C. `PART_PREFIX.sub` es cuadrático con una línea larga de espacios Unicode — CONFIRMADO, solo adversarial.** `src/valor/citations.py:172`. `PART_PREFIX` (`\s*[,.:-]?\s+`) se aplica a la línea sin colapsar espacios. `Part I` + N × U+2003: N=500 → 0,008 s; 1 000 → 0,03 s; 2 000 → 0,13 s; 4 000 → 0,45 s; 40 000 → ~45 s. `html_to_text` solo colapsa `[ \t\r\f\v]+`, no U+2003/U+2002/U+3000, así que un fichero de terceros (una web instantánea) lo provoca; `check-note` se queda colgado. La ronda 1 no lo tenía (todo iba sobre texto ya colapsado). Corrección: colapsar `\s+` a un espacio antes del `sub` (o hacerlo sobre `norm`, y dejar el casing para `CAPITALISED` con una segunda pasada).

**M-D. Tres mutantes míos no equivalentes sobreviven a las suites nuevas — CONFIRMADO** (`copy/`, uno a uno, `test_citations.py` + `test_cite_check.py`; comprobado que cambian el resultado con un script):
1. `stops` sin la condición de clase (`m[0] == own[0]`): un `Note 1.` o `PART II` dentro del Item 8 lo cortaría; con el texto «Item 8 / Note 1. … / Item 9» y lugar `Financial Statements`, la cita bajo la Nota pasa a `citation_quote_elsewhere`. Línea de ronda 2.
2. `if not found and other_title` → `if other_title`: un `Item 1A.` suelto (cabecera) al lado de `Item 1A. Risk Factors` hace fallar `Item 1A, Risk Factors` con `section_missing`. Línea de ronda 2.
3. `flat = text.replace("\f", "\n")` → `""` (preexistente): un `Item 8.` al principio de página en un PDF se pega a la última línea de la anterior y deja de ser encabezado; con `Item 7 … \f Item 8 …` la cita del Item 8 pasa como `Item 7`.
Además (triviales): `(?i:parte?)` → `part` (el prefijo `Parte II` en castellano no tiene prueba) y `[A-Z0-9]` → `[A-Z]` en `CAPITALISED`. Corrección: una prueba por cada uno y filas de mutación para 1-3.

**M-E. Mensajes que despistan por los dictámenes de la ronda — CONFIRMADO.** (a) En un 10-K, `Liquidity and Capital Resources` o `Critical Accounting Estimates` (subtítulos sin `Item`, ignorados por el dictamen) devuelven `'…' is not the start of a line of this text`, que es falso (sí es una línea); debería decir «este texto tiene Items: cita el Item». (b) Con el título en la línea siguiente a `Item 1A.` (maquetación partida), `Item 1A, Risk Factors`, `Item 1A. Risk Factors` y `Risk Factors` solo encuentran la línea del índice y dan `citation_quote_elsewhere` («la cita está en el documento pero no en…»), cuando el problema es que el lugar no se encuentra. `Item 1A` solo sí funciona. Seguro, pero confuso.

**M-F. `occurs` sigue siendo explosivo con muchos trozos densos y repetidos — CONFIRMADO en sintético.** Con 100 KB de `a a a a …` y una cita de 3 trozos `a a a ... a a a ... zzz zzz zzz`: 40 s; con 2 trozos 0,6 s. Crece como (lecturas)^(trozos−1) porque la ventana acota cada trozo pero no memoriza los fallos. En un texto real (cientos de repeticiones) es instantáneo; hace falta un texto adversarial o un menú repetido miles de veces. Corrección barata: memorizar los pares (k, posición) ya fallidos.

## Notas

- **Plazos en documentos grandes** (CPU, máquina con carga ~10): texto de 6,2 MB y 13 000 líneas, 6 lugares nuevos: 8,9 s (6,7 s en `d74ed67`); 1 MB: 1,8 s. Texto de 6,2 MB con 200 000 líneas cortas: 3-5 s por lugar nuevo (2-3 s antes). Cada lugar distinto reclasifica todas las líneas (no se cachea por documento); proporcionado, pero es la parte cara si hay muchas citas a lugares distintos. Citas repetidas al mismo lugar: 10-60 ms.
- **Fuzz**: 4 000 textos/lugares/citas aleatorios (con `\f`, espacios Unicode, comillas, guiones, `…`, mezcla de `Item`/`Part`/`Nota`): 0 excepciones.
- **Ruido de pruebas nuevo**: `test_a_phrase_that_occurs_many_times_does_not_make_the_search_slow` mide `process_time < 4 s` (con 600 repeticiones: 0,07 s ahora, más de 13 s antes); es sólido para CPU, no depende de la carga.
- Preexistente y fuera de esta tarea: los elementos de 8-K con decimales (`Item 2.02`/`2.03`) comparten número `2`, pero el motor no guarda 8-K.
- El worktree queda con `git status` limpio; todo lo demás está en `/home/josemi/.cache/va-pt/rr13b` (se borra al terminar).


---

# Re-revisión ronda 3 (tarea 13) — rr13c

Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t13fix`, HEAD `0f6e9c6` (diff `f85bc0f..0f6e9c6`: `citations.py`, `documents.py`, `tests/test_citations.py`, `tools/mutations.toml`). Alcance respetado: no se toca `notecheck.py`, `tokens.py` ni `snapshots.py`. Todo lo que no es la puerta se ha ejecutado sobre copias (`git archive` de `0f6e9c6` y de `f85bc0f`) en `/home/josemi/.cache/va-pt/rr13c`; el worktree solo lo ha tocado `mutate` y queda con `git status` limpio.

## Veredictos

- **Cumplimiento: CUMPLE.** I-A y M-A..M-F están hechos como dictaminó el controlador, con prueba y fila de mutación cada uno; solo se tocan los ficheros permitidos.
- **Calidad: CHANGES, muy ligero.** 0 Critical, 0 Important, **3 Minor** (M-G, M-H, M-I) y notas. Dos de los tres Minor son consecuencia de mi propia propuesta de la ronda 2 (M-A y M-B), no del implementador.

Hallazgos: 0 Critical, 0 Important, 3 Minor.

## Puerta reproducida

| Paso | Resultado |
|---|---|
| Suite (`VALOR_REQUIRE_GOLDEN=1`, en el worktree) | **3406 passed** en 495 s |
| `ruff check -q .` | sin salida |
| `anchors.py HEAD` | 1255 filas, 0 malas |
| `mutate --task p3-13 --timeout 120` (`PYTHONPATH=<worktree>/src`, carga ~11 en 4 núcleos) | 120 filas: **112 KILLED por aserción + 5 por error + 3 TIMEOUT**, 0 SURVIVED, 0 BROKEN. TIMEOUT cuenta como matado. Los 5 de error son los mismos de la ronda 2. |
| `git status` del worktree tras todo | limpio |

El implementador informó de 2 TIMEOUT; yo veo 3: las dos filas de la memoización (`if (level, found.start()) in failed` y `failed.add(...)`, que sin memo no terminan: es la forma de matarlas) y la fila de M-C (ver M-I). La fila de `$` de `FAMILY` que sobrevivió en su pasada está ahora KILLED (`an Item followed by a sentence is a heading`). No hay ningún SURVIVED.

## Estado de cada hallazgo de la ronda 2

| Hallazgo | Estado | Evidencia ejecutada |
|---|---|---|
| **I-A** raya larga de punta a punta | **FIXED** | Ver el apartado siguiente. |
| **M-A** `Item N. Título.` con punto final | **FIXED** (como se dictaminó) | Título en Title Case con punto final es encabezado (`Legal Proceedings.`, `Management's Discussion and Analysis … Operations.`); `;`, `:` y `,` finales y `See the risk factors described here.` siguen siendo prosa. Índice sin punto y cuerpo con punto: `Item 8` ya no se traga el documento. Queda un residuo en M-G. |
| **M-B** `Part I, Item 1A` e `Item 1A Risk Factors` como lugar | **FIXED** | Los seis lugares de la prueba pasan, también `Parte I, Item 1A`; `Section Civil Penalties` sigue sin ser familia. Residuo en M-H. |
| **M-C** `PART_PREFIX.sub` cuadrático | **FIXED** | `Part I` + N espacios Unicode: N=64 000 → 0,01-0,02 s con U+2003, U+3000, U+2009 y NBSP (antes 2,45 s a 10 000, 13,5 s a 20 000, >50 s a 40 000). Otros 17 patrones patológicos de una línea de 100 000 caracteres (`part i ` repetido, `item 1` + puntos, guiones, rayas, apóstrofos, números de 100 000 cifras…): ninguno pasa de 0,5 s. 18 000 verificaciones aleatorias con espacios Unicode, rayas y mezclas de `Item`/`Part`/`Nota`: 0 excepciones, 0 lentas. |
| **M-D** mutantes vivos | **FIXED** | `stops` por clase (`a Note inside an Item does not end it`), `other_title`, `\f`→"", `Parte`, `[A-Z0-9]`: cada uno con prueba y fila, todos KILLED por aserción. |
| **M-E (a)** subtítulo sin Item en un 10-K | **FIXED** | `Liquidity and Capital Resources` → `citation_section_missing: this text is divided in Items…` (ya no «not the start of a line»). |
| **M-E (b)** `Item 1A.` con el título en la línea siguiente | **FIXED, sin colar citas mal atribuidas** | Ver más abajo. |
| **M-F** `occurs` explosivo | **FIXED** | Correcta y polinómica; ver más abajo. |

### I-A de punta a punta

- **HTML real** (`html_to_text` con `—` literal, `&mdash;`, `&#8212;`, `&#x2014;` y `<span>—</span>` suelto): el texto guardado trae `strongly - driven`. Pasan `driven by iPhone sales across all regions this year`, la cita copiada con `—`, la de ` - ` y la recortada; `The non-GAAP measure—defined above—excludes charges…` pasa; `GAAP measure defined above…` falla (el guion que une sigue sin ser separador). La misma batería en `f85bc0f` fallaba en 10 de las 12 líneas.
- **PDF real** (fuente con glifo de raya larga, `snapshots.extract` → `store`): `strongly - driven`; las cuatro citas pasan; en `f85bc0f` la de la página 1 daba `citation_quote_not_found`.
- **¿Cambia otra cosa `fold_typography`?** Tres llamadores: `html_to_text` (`documents.py:126`), `_pdf_text` (`snapshots.py:100`) y `_heading` (`citations.py`). `normalise_for_match` queda idéntica: 200 000 cadenas aleatorias (rayas, marcas combinantes, espacios raros, `…`) → 0 diferencias entre `f85bc0f` y `0f6e9c6`. Ningún código asume que el pliegue conserve la longitud. Los encabezados con raya (`Item 1A—Risk Factors`, `Item 1A — Risk Factors`) siguen siéndolo.
- **Textos y hashes ya guardados:** `text_sha256` es el hash de los bytes del fichero guardado (`runfile.sha256_file`, `snapshots.store`), nunca de una reextracción, y el id de un snapshot sale de los bytes crudos. Un texto guardado antes del cambio y su hash se verifican con el código nuevo con resultados idénticos a los del viejo (batería de 5 citas, mismas respuestas). Una cita con `—` contra un texto guardado antes (`strongly-driven`) sigue sin encontrarse, como en la ronda 2: ese límite desaparece al volver a guardar.
- **Matiz de despliegue (CONFIRMADO, no es un fallo de la ronda):** volver a guardar lo mismo después del cambio reescribe `text.txt` con ` - `. `snapshots.store` con los mismos bytes crudos da el mismo id y otro hash, y la entrada de una corrida anterior pasa a `citation_text_changed: … fetch the document again and rerun report-tables` (cierra por el lado seguro y dice el remedio). `store_document` reescribe el texto del 10-K en cada `fetch` por el mismo camino (PLAUSIBLE para filings; lo demostrado es el de snapshots). Conviene saberlo: las corridas anteriores al despliegue hay que rehacerlas si se vuelve a traer la misma página.

### M-E (b): el título en la línea siguiente no cuela citas mal atribuidas

- 5 maquetaciones (título en la misma línea; `Item N.` + título en la línea siguiente; mayúsculas; índice con números de página + cuerpo; mezcla), 12 Items de un 10-K, 5-6 formas de lugar por Item (`Item N`, `Item N, Título`, `Item N. Título`, `Item N: Título`, `Part I, Item N`, `Título`) y cada cita de cada Item contra cada lugar: **12 780 combinaciones, 0 desajustes** (pasa si y solo si el Item es el de la cita). En `f85bc0f`: 529 desajustes, todos del prefijo `Part`.
- Con un título equivocado (`Item 1A, Properties`, `Item 1A, Business`, `Item 1B, Risk Factors`) → `citation_section_missing`; una cita de otro Item pedida por el título (`Risk Factors`) → `citation_quote_elsewhere`; un `Item 2.` sin línea de título (el cuerpo sigue directamente) se sigue encontrando por el número. La razón de fondo: el tramo siempre empieza en una línea `Item N.` real y acaba en el siguiente Item de otro número, y el título solo añade una condición de búsqueda; no puede ensanchar un tramo.

### M-F: memoización

- **Correcta.** (nivel, inicio) determina la continuación (el trozo es literal, así que el fin es inicio + largo, y la ventana depende solo del fin), luego un par agotado no puede triunfar por otro camino. Se marca solo cuando la lectura hija se agota y nunca antes de `return True`. Fuzz: 130 000 casos (GAP_CHARS 12, 15, 25, 40, 60; 1-6 trozos; textos de hasta 70 fichas) comparando con la versión sin memo de `f85bc0f`: **0 diferencias**. Contra un oráculo de fuerza bruta con ocurrencias solapadas: **0 falsos positivos** y 8 falsos negativos, todos con un trozo que se solapa consigo mismo (`b b` en `b b b`: `finditer` no devuelve la segunda ocurrencia); idénticos en `f85bc0f`, es preexistente (ver notas).
- **Mutantes a mano sobre la memo** (`test_citations.py` + `test_cite_check.py`): podar de más (marcar todos los inicios del nivel; podar por nivel) → matados por pruebas existentes; clave desplazada un nivel o por el fin → TIMEOUT (sin poda real, exponencial); el único vivo (comprobar `failed` antes del `return True` del último nivel) es equivalente, porque un par del último nivel nunca entra en `failed`.
- **Polinómica.** CPU: `a a a …` denso con 5 trozos buenos y el último ausente, 4 000 / 8 000 / 16 000 / 32 000 / 64 000 caracteres → 0,16 / 0,37 / 0,79 / 1,35 / 2,34 s (lineal en el texto); 16 000 caracteres con 3 / 6 / 12 / 24 trozos → 0,18 / 0,57 / 2,77 / 3,56 s; frase repetida 4 000 veces (133 000 caracteres) con 5 trozos → 0,19 s. La prueba nueva tarda 0,7 s (cota 5 s).

### Citas legítimas de un filing real que ahora se rechazan

Diferencial con generador de 10-K (13 Items, ToC con números de página, 6 estilos de encabezado: una línea, `Item N.` + título, raya larga con y sin espacios, MAYÚSCULAS, sin puntuación; mezcla por Item; con y sin punto final; trampas `Item 1A of this report describes…`; raya larga y `8.5%` dentro de las frases; todo pasando por `html_to_text`): con el título del Item 9 en la forma `Disagreements With Accountants`, **17 172 comprobaciones, 0 falsos rechazos y 0 falsos aceptados**. Con la forma `Disagreements with Accountants` y punto final: 6 504 comprobaciones, 32 rechazos falsos y 3 aceptados falsos, todos del Item 9 (frente a 634 y 56 en `f85bc0f`); es M-G. Fuera de eso no he encontrado ninguna cita legítima que se rechace ahora y se aceptara antes. Lo único nuevo que se rechaza: una cita escrita con guion pegado (`strongly-driven`) contra un texto con raya larga (antes, con el texto plegado a `-`, pasaba); es lo que pide la enmienda (el guion une, la raya separa).

## Hallazgos

### Minor

**M-G. Un título con punto final y una palabra en minúscula de 4 o más letras no es encabezado, y el Item anterior se traga al siguiente — CONFIRMADO el mecanismo; la frecuencia real, PLAUSIBLE (solo filers cuyos títulos acaban en punto).** `src/valor/citations.py:198` (`LOWERCASE_WORD`). El título real del Item 9 lleva `with` (`Changes in and Disagreements with Accountants on Accounting and Financial Disclosure.`) y el del 7A suele llevar `about`. Con ToC sin punto y cuerpo con punto:
- cita del Item 9 pedida como `Item 8` → **PASA** (`Item 9` → `citation_quote_elsewhere`, `Item 9A` → `elsewhere`);
- cita del Item 7A pedida como `Item 7` → **PASA** (`Item 7A` → `citation_section_missing`);
- con `With` en mayúscula: todo correcto.
En `f85bc0f` la misma maqueta también fallaba (allí la cita del Item 9 pasaba como `Item 9A`), así que no es una regresión de abierto/cerrado; es el residuo de la regla que propuse yo. Cae en una maqueta rara (Apple, KO, WMT y MU no llevan punto) y la cita es texto real del mismo documento, solo con el Item vecino. Corrección: que haga falta **al menos dos** palabras en minúscula de 4+ letras para considerarlo prosa (`See the risk factors described here.` tiene cuatro; un título real tiene una, el conector), o una lista cerrada de conectores de título (`with`, `about`, `from`, `into`, `over`, `upon`, `under`) que no cuentan. Añadir una prueba con el Item 9 y su fila.

**M-H. La parte del lugar se descarta sin comprobarla: `Part II, Item 2` acepta la cita de `Part I, Item 2` — CONFIRMADO el mecanismo, relevancia PLAUSIBLE.** `src/valor/citations.py:219` (`PART_PREFIX.sub("", wanted)`). En un 10-Q, cuyos Items se repiten entre partes (Part I Item 2 MD&A, Part II Item 2 ventas de valores), con las dos partes presentes `Part II, Item 2` y `Part I, Item 2` encuentran los dos tramos y aceptan la cita de cualquiera de los dos (antes: `citation_section_missing`, lado seguro). En un 10-K los números no se repiten, así que ahí solo se acepta una parte equivocada (`Part II, Item 1A`) con el Item correcto. El motor solo guarda 10-K, así que solo afectaría a un snapshot web de un 10-Q. Corrección: si el lugar lleva parte y el texto tiene líneas `Part …`, limitar los `found` al tramo de esa parte; si no, ignorarla como ahora.

**M-I. La prueba de M-C usa 40 000 espacios y el mutante cuesta más de 50 s de CPU; el informe dice 10 000 — CONFIRMADO.** `tests/test_citations.py` (`test_the_part_prefix_is_not_slow_on_a_long_run_of_unicode_spaces`: `" " * 40_000` con U+2003). Medido sobre el código sin colapsar: 10 000 → 2,45 s, 20 000 → 13,5 s, 40 000 → más de 50 s. Con carga alta, `mutate --timeout 120` lo da como TIMEOUT y no como KILLED por aserción (es el tercer TIMEOUT). Se mata igual, pero con 10 000 (2,5 s frente a 0,01 s del código bueno y una cota de 1 s) lo mataría por aserción en segundos y sin depender del tiempo de espera.

## Notas (no son hallazgos de esta ronda)

- **Preexistente, ocurrencias que se solapan:** `finditer` no devuelve una segunda ocurrencia que solape la primera, así que un trozo auto-solapado (`b b` en `b b b`) que dependa de ella para que el siguiente trozo quede dentro de los 400 caracteres se rechaza (8 de 130 000 casos aleatorios, todos en `f85bc0f` también). Cae por el lado seguro y en texto real es casi imposible.
- **Preexistente, cuadrático en el número de líneas de encabezado repetidas:** 2 000 líneas `Item 1A. Risk Factors` intercaladas con texto → 8 s en `f85bc0f` y en `0f6e9c6`; 4 000 `Item 1A.` sueltas → 8 s. Solo con un documento adversarial; un 10-K real tiene dos o tres.
- **Sin prueba por la vía PDF:** la raya larga se prueba solo con HTML (`html_to_text`); la ruta de `snapshots._pdf_text` la he comprobado yo con un PDF real, pero ninguna prueba del repo la cubre, y la fila de mutación solo lista `tests/test_citations.py`. No pide arreglo.
- Se retira con razón la fila de `normalise_for_match` con el `replace`: es equivalente (0 diferencias en 200 000 cadenas) y la sustituye la fila de `_FOLD`.
- Temp root `/home/josemi/.cache/va-pt/rr13c` borrado al terminar.
