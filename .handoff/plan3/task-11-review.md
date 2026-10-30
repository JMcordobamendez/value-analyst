# Revisión Tarea 11: `valor check-note` (HEAD `ab01217`, base `19a45ab`)

## Veredictos

- **Cumplimiento del encargo: NO CUMPLE.** El código y las pruebas son idénticos byte a byte a los del encargo (comprobado extrayendo los cinco ficheros del `task-11-brief.md` y comparándolos con el árbol; las 44 filas de `mutations.toml` también coinciden). El implementador no se desvió de nada. Pero lo que el encargo pide como propósito («cada número tiene dueño; todo lo demás falla», decisiones 1, 2, 3, 4, 5 y 9) **no se cumple**: hay números inventados que pasan, y varios contradicen frases literales del propio encargo (decisión 2: «las cifras con `<0,1` se comparan con su cota»; decisión 3: un año va «sin unidad»; decisión 9: «un número pegado a letras sigue siendo un número»; decisión 4: un patrón libera «el número que nombra y nada más»). Los defectos vienen de las expresiones regulares del encargo, no del implementador: la corrección hay que hacerla en el plan, no regañarle a él.
- **Calidad: CHANGES.**

Hallazgos: **1 Critical, 9 Important, 6 Minor.**

## Puertas reproducidas (desde el worktree, raíz temporal propia)

| Puerta | Resultado |
|---|---|
| Suite completa, `VALOR_REQUIRE_GOLDEN=1` | `2652 passed in 409.01s` (igual que el informe) |
| `ruff check -q .` en el worktree | sin salida, código 0 |
| `tools/mutate.py --task p3-11` (con `PYTHONPATH=$PWD/src`) | 44 KILLED, 0 SURVIVED/BROKEN; `KILLS by assertion 38, by error 6, unknown 0` (igual que el informe) |
| `anchors.py HEAD` | `HEAD rows 884 bad 0` |
| `git status` tras mutate | limpio |

El informe del implementador es veraz en todo. La puerta de mutación verde **no** significa que la barrera sea estanca: las 44 filas vigilan lo que el encargo previó y los hallazgos de abajo están fuera de ellas (ver M-1: además hay mutantes propios que sobreviven).

## Método

Para no tocar el worktree mientras `mutate` reescribía fuentes, copié `src/` y `tests/` a mi raíz temporal y probé ahí: `check_note` directo con la fixture `run()` de `test_notecheck.py`, y para los efectos visibles el mismo `MarkdownIt("commonmark", {"html": False})` + `COMMENT.sub("", …)` que el plan fija para `render-pdf` (Task 14), de modo que «pasa el check» y «se ve en el PDF» se comprueban juntos. Cada «CONFIRMADO» de abajo es una ejecución real: `check_note(...)` devolvió `ok=True` (o no listó el número) y el texto renderizado lo enseña. Los mutantes propios sobre la copia (`mut.py`) tampoco tocaron el repo.

---

## Critical

### C-1. Un número entre guiones bajos (`_45 %_`, `__45 %__`) no se tokeniza: la cursiva con `_` lo esconde. CONFIRMADO

- `src/valor/tokens.py:28`: `(?<![\w.,])`. `_` es `\w`, así que `4` precedido de `_` no abre token, y el `5` siguiente va precedido de `4` (`\w`) y tampoco.
- Escenario: `El ROCE fue _45 %_ ahora.` -> `check_note(...).ok == True`, `findings == []`; `__45 %__` igual. El PDF dice «El ROCE fue 45 % ahora.» (cursiva/negrita). Con `*45 %*` sí falla (`uncited_number 45`), lo que prueba que es el `_` y no el formato.
- Es el hueco más grave porque no exige mala fe: `_…_` es la segunda forma de cursiva de Markdown y un redactor (humano o modelo) la usa sin pensar. Convierte la barrera en opcional para cualquier cifra enfatizada. También `ROCE_45`.
- Corrección: el borde izquierdo debe distinguir «letra o dígito» de `_`: `(?<![^\W_])` en lugar de `(?<![\w])`. Añadir pruebas con `_45 %_`, `__45__`, `(_45_)`.

---

## Important

### I-1. El número que sigue a `.` o `,` pegado no se tokeniza (`.5 %`, `Total.450 M€`, `total,450 millones`). CONFIRMADO

- `tokens.py:28`, el `.,` del mismo lookbehind. Pensado para no partir `1.234`, pero el número entero ya lo consume la alternativa larga: esa guarda solo tapa números reales.
- Escenario: `El margen es .5 % ahora.`, `Total.450 M€ ahora.`, `Total,450 millones ahora.`, `El margen es ,5 %` -> todos `ok=True`, y el PDF los enseña tal cual (falta de espacio tras el punto, o decimal inglés sin cero).
- Corrección: saltar solo cuando el `.`/`,` va precedido de dígito: `(?<!\d[.,])`. Con el cambio, `.5` y `Total.450` son tokens.

### I-2. Letras antes de las cifras (`x25`, `USD450`, `EUR450`, `ROCE45`, `ROCE-45`) y `450-M€`/`450-MM`/`45-B`/`450-K` pasan. CONFIRMADO

- `tokens.py:28` (`\w` y `(?<![A-Za-z]-)`) y `tokens.py:34` (`(?!-[A-Z]{1,2}\b)`).
- La decisión 9 del encargo cierra «`12B`, `30bps`, `250MM`, `$12K`» porque «sin esto una cifra con sufijo se colaba como si fuera una etiqueta»; el espejo (letras delante) queda abierto con el mismo razonamiento. `Cotiza a x25 beneficios.`, `Pagó USD450 en total.`, `ROCE45 en total.`, `El ROCE-45 % es alto.` -> `ok=True`. `×25` sí falla (el `×` no es `\w`), lo que muestra que es accidental.
- La excepción de formularios está también demasiado ancha: cualquier entero seguido de `-` y una o dos mayúsculas se libera, no solo `10-K`/`20-F`. `Deuda de 450-M€.`, `450-MM`, `45-B USD`, `Ventas 450-K.` -> `ok=True`.
- Corrección: nombrar lo que se admite en vez de «cualquier letra delante»: lista cerrada (`Q[1-4]`, `T[1-4]`, `H[12]`, `FY\d{2,4}`, `COVID-19`, `10-K|10-Q|20-F|8-K|S-1`…), y que lo demás pegado a letras sea número. Prueba con `x25`, `USD450`, `450-M€`.

### I-3. «Año» sin unidad: la lista de unidades es corta y solo mira detrás, con un solo espacio. Cualquier cantidad entre 1990 y 2100 se cuela. CONFIRMADO

- `tokens.py:24` (UNIT), `:38` (`UNIT_AFTER = [ \t]?(...)`), `:52` (`is_year`). La spec y la decisión 3 dicen que un año va «sin separador, signo, decimales ni unidad».
- Escenarios, todos `ok=True` y visibles en el PDF:
  - Espacio no ASCII o doble: `Deuda de 2050 M€.` (NBSP, lo habitual en tipografía española), `2050 M€`, `2050  M€`, `2050\nM€` (nota con saltos duros), `2050 **M€**`, `**2050** M€`.
  - Unidad fuera de la lista o con otra caja: `2050 m€`, `2050 MM`, `2050 Mn`, `2050 million`, `2050 millón`, `2050 Millones`, `2050 billones`, `2050 euros`, `2050 dólares`, `2050 por ciento`, `2050 pb`, `2050 BN`, `2000K`, `2000B`, `2000MM`, `2000bps`, `2000×`.
  - Moneda delante: `Pagó $2000`, `€2050`, `EUR 2000`, `USD450` aparte. El propio `UNIT` lista `$`, `€`, `£`, `USD`, `EUR`, pero solo si van detrás.
  - Cuentas: `Tiene 2050 empleados`, `Compró 2000 acciones`, `Subió 2000 puntos` (en español de cuatro cifras no se pone punto, así que es una forma natural).
- (Las que sí fallan: `2050 M€` con espacio normal, `2050 EUR`, `2050 bn`, `2050 %`, `2050%`, `2050,0`, `-2050`.)
- Corrección: (a) separar con `\s*` de Unicode y saltarse `*`/`_` de énfasis; (b) mirar también la moneda/signo inmediatamente anterior (`[$€£]`, `USD|EUR|GBP…` delante); (c) cualquier letra pegada o separada solo por espacio con valor de unidad, comparada sin distinguir caja, y ampliar la lista (`m€`, `mn`, `mm`, `millón(es)`, `billón(es)`, `trillion`, `euros`, `dólares`, `libras`, `pb`, `bps`, `pp`, `puntos`, `×`); (d) valorar exigir contexto de año (`en|de|del|desde|hasta|FY|año|ejercicio|cierre`…) o, al menos, que un año no vaya seguido de sustantivo de cuenta. Pruebas con una fila por cada unidad (hoy no hay: ver M-1).

### I-4. Un marcador `[externa…]` dentro de un comentario HTML (invisible) cubre números visibles. CONFIRMADO

- `notecheck.py:198-199`: `_externals` corre **antes** de quitar los comentarios.
- Escenario: `Ganó 4,2 M€ <!-- [externa, no verificada: http://x] -->` -> `ok=True`; el PDF (que quita los comentarios con la misma regex antes de renderizar) enseña «Ganó 4,2 M€» sin aviso alguno de que es externa ni sin verificar. El lector recibe una cifra sin dueño y sin la advertencia que la regla 4 existe para dar.
- Corrección: blanquear los comentarios antes de buscar marcadores externos (las tablas y anclas, que son comentarios, ya se reclaman antes). Prueba con el escenario anterior.

### I-5. El cuerpo del marcador externo es libre: `[externa, no verificada: https://x.org ventas 4500 M€ y ROCE 45 %]` esconde cifras. CONFIRMADO

- `notecheck.py:38` (`EXTERNAL`: `([^\]\n]*)`) y el `live.blank(m.start(), m.end())` de `_externals`: lo que va dentro del corchete se borra sin mirar, y en el PDF se ve.
- Escenario: `La cuota es alta [externa, no verificada: https://example.com/x ventas 4500 M€ y ROCE 45 %].` -> `ok=True`, `external_unregistered == ['https://example.com/x']`. Cualquier texto con cifras puede viajar ahí.
- Relacionado y por diseño, pero conviene saberlo: un solo marcador con una URL inventada (`http://x`, `http://a`) legitima todas las cifras de su frase, incluidas cifras del motor tecleadas a mano: `Las ventas fueron 4.500 M€ y el ROCE 45 % [externa, no verificada: http://a].` -> `ok=True`. Eso es la regla 4 («permitido y contado»), pero hace que toda la barrera descanse en que la skill lea `numbers_in_external` y `external_unregistered`.
- Corrección: el cuerpo del marcador debe ser exactamente una URL (tras `strip`); si hay más, `external_malformed`. Opcional: URL con al menos un punto en el host y esquema completo.

### I-6. `<0,1` se compara con `10^-decimales`, no con la cota escrita; y se pierde el signo. CONFIRMADO

- `notecheck.py:122-123` (`tiny`) y `:138-143` (`_matches`): `expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)`. `token.value` no se usa. La decisión 2 dice «las cifras con `<0,1` se comparan con su cota».
- Escenario (celda con valor `0.0004`, texto del motor `<0,1 % ✓`): se aceptan en un ancla `<9,9 % ✓`, `<0,5 % ✓`, `<0,9 % ✓`, `<9 % ✓`, `<5 % ✓` (con 0 decimales) y hasta `<0,0 % ✓`. Es una cifra (`9,9`, `5`) que el motor no dio y que sale con su marca ✓. Además `<0,1 % ✓` pasa para un valor negativo (`-0.0004`, texto `-<0,1 % ✓`) y `-<0,1` para uno positivo: el signo se descarta.
- Corrección: exigir `token.value == Decimal(1).scaleb(-token.places)` y que el signo de la cota (el `-` que precede a `<`) coincida con `expected < 0`. Pruebas con `<9,9`, `<0,5`, `<0,0` y signos cruzados.

### I-7. Cifras en caracteres que no son `\d` no se ven: superíndices, fracciones y números rodeados. CONFIRMADO

- `tokens.py` entero: el tokenizador es `\d`, que solo cubre la categoría Nd. `Vendió ⁴⁵ unidades.`, `Cayó ¾ del total.`, `Hay ④⑤ casos.` -> `ok=True`; el PDF los enseña. (Los dígitos de ancho completo `１２０` y los árabe-índicos `١٢٠` sí se detectan, porque son Nd.)
- Corrección: hallazgo de regla 6 (como `entity_not_allowed`) para cualquier carácter con `unicodedata.category` en `{No, Nl}` (superíndices `⁰¹²³⁴-⁹`, subíndices, `½¼¾`, `①-⑳`, numerales romanos Ⅻ); o normalizarlos antes de tokenizar.
- Observación fuera de alcance (no cuenta): las cifras en palabras («cuarenta y cinco por ciento», «la mitad») no las toca nadie; la spec habla de «tokens numéricos», así que corresponde a la interrogación, pero conviene que la skill lo sepa.

### I-8. Dos «años» pegados por un comentario, o por un carácter de formato, forman una cifra que nadie leyó. CONFIRMADO

- `notecheck.py` (`_Text.blank` sustituye por espacios) y `tokens.py:28` (Cf no es `\w`): el texto vigilado ve dos tokens sueltos de cuatro cifras, el PDF ve uno de ocho.
- Escenario: `Vendió 2000<!-- -->2000 unidades.` -> `ok=True`; el PDF enseña «Vendió 20002000 unidades.» (el mismo `COMMENT.sub("", …)` del plan para `render-pdf` pega los dígitos). Igual con `2000​2000`.
- Alcance real pequeño (necesita dos «años» válidos o fragmentos libres por patrón), pero es la prueba de que borrar con espacios cambia lo que se lee frente a lo que se muestra.
- Corrección: tras quitar comentarios, ancla o URL, dejar un separador que no sea espacio (no `\w`) o hallazgo si un dígito queda pegado a otro a ambos lados de una región borrada; y hallazgo para caracteres Cf (U+200B..U+200D, U+2060, U+FEFF, U+00AD) dentro del texto vivo.

### I-9. Los patrones «libres» liberan cualquier cifra tras su palabra clave, sin validar. CONFIRMADO (mecanismo); bajo riesgo accidental

- `tokens.py:96-102` y `:92`. Todo `ok=True`: `Vendió p. 450 unidades.` (página), `Una parte 45 % más.` y `La nota 45 % más.` (rótulo: `(\d{1,2}…)` libera el `45` aunque le siga un `%`), `Subió 30º grados.` y `Subió 45er.` (ordinal), `42. Vendió algo.` y `99) Vendió algo.` (numeración de lista al principio de línea), `Ganó 99/99/9999.` y `Ganó 4500-12-34.` (fecha: no se valida que sea una fecha), `El 99 de marzo.`
- Es un hueco de «libero lo que nombra», no de «libero la línea»: la decisión 4 se cumple, pero la cifra liberada puede ser arbitraria. Rara vez es accidental; exige que el redactor ponga la palabra gatillo.
- Corrección: validar mes (1-12) y día (1-31) en las fechas; limitar `p.` a números de página razonables o a la forma «p. N» al final de `[cita: …]`; que un rótulo no libere el número si lo sigue una unidad (`%`, `M€`…); que el ordinal exija `º/ª/.º/.er` sin que sea un grado (`30º C`).

---

## Minor

### M-1. Pruebas que no distinguen el código: sobreviven mutantes propios. CONFIRMADO

Sobre la copia, con las tres suites (`test_tokens`, `test_notecheck`, `test_check_cli`), sobreviven:
- **15 de las 16 alternativas de `UNIT`** (`mm`, `bn`, `k`, `$`, `£`, `USD`, `EUR`, `GBP`, `CHF`, `GBX`, `JPY`, `millones`, `miles`, `mil`; solo muere quitar `veces`; `€` no se pudo aislar). Quitar `millones` hace que `1995 millones` sea un año y ninguna prueba lo ve. Es justo el sitio de I-3.
- Quitar el patrón `página N`; cambiar la numeración `[.)]` por `[.]`.
- `line_start = 0` en `_externals` (un marcador cubriría las líneas anteriores; no hay prueba de dos líneas) y quitar `(?=\s)` de `SENTENCE_END` (una frase con `4.500 M€` y marcador; solo hay frases con `31 %`).
- `abs(...)` del neto en `_expected` (la prueba de caja neta usa el texto exacto del motor y entra por el atajo `shown == cell["text"]`; la forma con otros decimales, p. ej. `Caja neta 12 M USD ✓`, no está probada).
- `.removesuffix("-")` del `-<0,1`; el `−` (U+2212) en `[-−+]?`; `counts["numbers_allowed_by_pattern"]`; `engine`/`run_as_of` en `check.json`; el orden `(f.line, f.rule)` frente a `f.line`.
- Equivalentes (no cuentan): `other != (year or CURRENT)`, `same[:3]`, `5 fuentes` sin grupo, `7 pruebas` suelto.
- Corrección: una fila de `mutations.toml` por cada alternativa de `UNIT` y por cada hallazgo de arriba; las pruebas de I-3 las matarían de paso.

### M-2. Falsos positivos sin válvula de escape. CONFIRMADO

`El S&P 500`, `la empresa 3M`, `iPhone 15`, tickers numéricos (`7203.T`, `9988.HK`), `2022,2023` fallan como `uncited_number`, y la única salida es mentir con `[externa, no verificada: …]`. El encargo quiere la lista de plantilla «corta y explícita», pero un analista de valor cita el S&P 500 y empresas con cifra en el nombre. Propuesta: lista explícita de nombres propios en `tokens.py` (como `TEMPLATE_NUMBERS`), decisión de quien toca la plantilla.

### M-3. Una corrida con `format` correcto pero incompleta da `internal: 'engine'`. CONFIRMADO

`{"format": "valor-run/1"}` -> error JSON `internal` con mensaje `'engine'` (KeyError sin traducir). `notecheck.py:190-197` indexa `run["engine"]`, `["as_of"]`, `["tables"]`, `["order"]`, `["references"]` sin validar. Que dé `run_file` con la clave que falta.

### M-4. Pequeñeces de contrato. CONFIRMADO salvo lo marcado

- `tables.matched` repite el nombre si una tabla se pega dos veces (`['summary_figures', 'summary_figures']`), y no es hallazgo.
- El docstring de `notecheck.py:15` lista la regla 3 (citas) como parte de la pasada; no está (la añade la Task 13).
- `cmd_check_note` lee la corrida dos veces (`load_run` y luego `sha256_file`): el hash puede no ser el de lo que se parseó si el fichero cambia en medio. PLAUSIBLE; leer los bytes una vez.
- Si la nota o la corrida no se pueden leer, no se escribe `check.json` y queda el anterior (con otro hash de nota, así que el PDF lo rechaza por el hash; no es un fallo, pero un `check.json` viejo con `ok: true` conviene borrarlo).
- La URL del marcador (`notecheck.py:41`) corta en `)` y arrastra el punto o la coma final: `https://es.wikipedia.org/wiki/X_(y)` se lista como no registrada aunque la instantánea exista. PLAUSIBLE.

### M-5. Los dígitos de una URL suelta o de una autoenlace `<https://…>` no se leen y sí se ven. CONFIRMADO

`Ver https://example.com/ventas-4500-millones hoy.` y `Ver <https://example.com/ventas-4500-millones>` -> `ok=True`; el PDF (CommonMark sin linkify) los pinta como texto. Está en el encargo («se quitan … las URL»), así que es una decisión asumida, pero un redactor puede pintar cifras en una «URL». Opciones: exigir que las URL solo vayan en el destino de un enlace Markdown o dentro de un marcador, o contar los dígitos de la URL fuera de esos sitios.

### M-6. Coste cuadrático con comentarios sin cerrar. CONFIRMADO (medido)

5000 `<!-- x\n` sin cierre (35 KB) tardan 4,94 s en `check_note` (`COMMENT = <!--.*?-->` con `re.S` rastrea hasta el final desde cada apertura). No es un caso real de nota, pero un `<!--` olvidado nunca rompe nada y mil de ellos sí. Anclar la búsqueda: parar en la primera apertura sin cierre.

---

## Intentos que la barrera sí rechaza (para no repetirlos)

- Cifra del motor tecleada a mano, con o sin unidad (`120,0 M USD`): `uncited_number`. Cifra de otro año o de otra línea en un ancla: `anchor_wrong_year` / `anchor_wrong_line`; un dígito cambiado: `anchor_value`; unidad o marca distintas, texto extra delante o dos cifras en el ancla: `anchor_shape`.
- Tabla con un carácter cambiado, con línea de más o de menos, sin cerrar, cerrada sin abrir o con nombre ajeno: hallazgo de regla 1; tabla obligatoria ausente: `table_required`.
- Formatos: `1.998`, `2.050`, `1,998`, `12.5`, `45%`, `−12,5` (U+2212), `-12,5`, `(12,5)`, `12B`, `30bps`, `250MM`, `$12K`, `1 234` (con NBSP, NNBSP o apóstrofo; sus trozos fallan), `10-12 %`, `10–12`, `3/4`, `14:30`, `900-123-456`, `2,5x`, `5×`, `0,5`, `2023,5`, `-2023`, `2023%`, `2023,0`, `30-day`, `Item 450`, `sección 450`, `450. El resto.`, `[4500]`, `[42]`, `[3]` sin línea de pie, `**45**`, `*45 %*`, `` `45 %` ``, `[45 M€](http://…)`, tablas escritas a mano, `<span>45 %</span>`.
- Entidades numéricas (`&#52;`, `&#x34;`) e imágenes (`![x](y)`, `![x][ref]`): `entity_not_allowed` / `image_not_allowed`.
- Comentarios: lo que va dentro de un `<!-- … -->` no cuenta, lo que va fuera sí; coherente con el `COMMENT.sub("", …)` de `render-pdf` del plan (incluidos los comentarios dentro de un código en línea), así que ahí no hay discrepancia.
- Marcador externo: cubre su frase y no la anterior ni las líneas anteriores; sin URL, mal escrito o sin cerrar: `external_without_url` / `external_malformed` (sin cubrir nada).
- Tolerancia: `half-ulp` correcta (`120` y `120,0` valen para `120.0`; `121` y `120,5` no; `120,05` no). El hash: SHA-256 del texto con LF, `run_sha256` presente, `check.json` escrito también al fallar; un `\r\n` se normaliza en `_read_text`.

## Resumen para quien corrige

El orden de trabajo recomendado: C-1 e I-1/I-2 son la misma línea (`tokens.py:28`) y se arreglan juntas; I-3 pide una pasada completa de la noción de «año con unidad» y sus pruebas; I-4/I-5 son dos líneas de `notecheck.py`; I-6 es una comparación; I-7/I-8 son hallazgos nuevos de regla 6 (caracteres numéricos Unicode y de formato). Tras cada arreglo, una fila en `tools/mutations.toml` que lo mate, como pide la spec («solo cuenta cuando se le ha visto rechazar»).

Rutas: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t11`; código revisado `src/valor/tokens.py`, `src/valor/notecheck.py`, `src/valor/cli.py` (`cmd_check_note`); pruebas `tests/test_tokens.py`, `tests/test_notecheck.py`, `tests/test_check_cli.py`.

---

# Re-revisión rondas 1-2 (HEAD `3a5a3c8`, base `d05a268`)

## Veredictos

- **Cumplimiento del encargo (85ab361 modificado por los dictámenes): NO CUMPLE.** Los 16 hallazgos originales están arreglados en sus reproducciones exactas (salvo M-5, aplazado a la Task 15 por dictamen, y M-2, aceptado), pero el propósito del encargo («cada número que se imprime tiene dueño») sigue sin cumplirse: hay cifras inventadas que pasan `check-note` y salen en el PDF (hallazgos N-1 a N-5), y el endurecimiento de la ronda 1 hace fallar notas legítimas que el propio plan genera (N-6).
- **Calidad: CHANGES.** Código, pruebas y puertas son sólidos y el informe del implementador es veraz; lo que falla es el modelo: la barrera reimplementa con regex una parte de lo que hace el impresor (enlaces, entidades, listas, separadores) y de ahí salen casi todos los huecos nuevos.

Hallazgos nuevos: **0 Critical, 7 Important, 5 Minor.**

## Puertas reproducidas (raíz temporal propia `rerev11`)

| Puerta | Resultado |
|---|---|
| Suite completa, `VALOR_REQUIRE_GOLDEN=1` | `3184 passed` en 541 s (igual que el informe) |
| `ruff check -q .` | sin salida, código 0 |
| `tools/mutate.py --task p3-11` (`PYTHONPATH=$PWD/src`) | 202 KILLED (189 por aserción, 13 por error), 0 SURVIVED/BROKEN/TIMEOUT |
| `anchors.py HEAD` | `HEAD rows 1053 bad 0` |
| `git status` del worktree tras mutate y al terminar | limpio |

Coste: notas reales renderizadas (AAPL/KO/WMT/MU con todas las referencias y tablas, 114-128 KB) tardan 0,54-0,74 s; una de 232 KB, 1,5 s (máquina con carga 12). Casos patológicos en el apartado Minor.

## Método

Además de repetir las reproducciones del informe original, usé un oráculo diferencial: el mismo `MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image","entity"])` sobre `COMMENT.sub("", nota)` que fija el plan para Task 14, pasado por weasyprint y extraído con pymupdf, y comparé (a) «lo que el PDF imprime» con (b) lo que `check_note` y `printed_numbers` creen que se imprime. Todos los «CONFIRMADO» son ejecuciones reales de `check_note` y del PDF. Los mutantes propios se aplicaron sobre una copia.

## Estado de los hallazgos originales

| Hallazgo | Estado | Comprobación |
|---|---|---|
| C-1 `_45 %_`, `__45__` | **FIXED** | las 6 reproducciones dan `uncited_number` |
| I-1 `.5 %`, `Total.450 M€`, `total,450` | **FIXED** | las 4 dan `uncited_number` |
| I-2 `x25`, `USD450`, `ROCE-45`, `450-M€`, `45-B`, `×25` | **FIXED** | las 10 dan `uncited_number` |
| I-3 año + unidad | **PARTIAL** | todas las reproducciones exactas del informe original se rechazan (NBSP, `\n`, `**`, `MM`, `euros`, `$2000`, `empleados`…); la clase sigue abierta: ver N-1 |
| I-4 marcador dentro de comentario | **FIXED** | el número visible falla |
| I-5 cuerpo libre del marcador | **FIXED** | `external_malformed` y la frase queda sin cubrir |
| I-6 cota `<0,1` y signo | **FIXED** | `<0,5`, `<9`, `<0,0`, `-<0,1` con signo equivocado: `anchor_value` |
| I-7 superíndices, fracciones, `①`, anchos completos, árabe-índicos | **FIXED** | todos dan `uncited_number` |
| I-8 dos años pegados por comentario o carácter Cf | **PARTIAL** | `2000<!-- -->2000` y `2000​2000` se rechazan; otras formas de pegado siguen: N-3 y N-4 |
| I-9 patrones libres sin validar | **FIXED** | las 10 reproducciones se rechazan; el residuo (FY, T3, nota al pie sin chequeo de unidad) está en N-2 |
| M-1 pruebas que no distinguen el código | **FIXED** | los 11 mutantes originales que probé (UNIT `millones`/`USD`/`$`/`k`, `página N`, `line_start`, `(?=\s)`, `abs` de neto, orden, `removesuffix`, contador) mueren; quedan mutantes propios nuevos: ver m-4 |
| M-2 falsos positivos sin válvula | sin cambio, aceptado por dictamen | `S&P 500`, `3M`, `iPhone 15` siguen fallando; la válvula es `[externa…]` |
| M-3 corrida incompleta da `internal: 'engine'` | **FIXED** (CLI) | `run_file` nombra la clave que falta; `check_note` llamado directo sigue dando `KeyError` (sin importancia) |
| M-4 pequeñeces | **FIXED** | `matched` sin repetidos, hash de la corrida comparado antes y después, `check.json` viejo ya no queda |
| M-5 dígitos de una URL | **NOT FIXED** (aplazado a Task 15 por dictamen) | `Ver https://example.com/ventas-4500-millones hoy.` sigue con `ok=True` |
| M-6 coste cuadrático con comentarios sin cerrar | **FIXED** para comentarios (5000 `<!-- x` sin cerrar: 0,26 s); el mismo coste cuadrático aparece con `[externa…` sin cerrar: ver m-2 |

## Important (nuevos)

### N-1. La exención de año depende de una lista negra de unidades y de separadores: lo que no está en la lista, o se separa con `\r`, `\f`, `\v`, U+0085, U+2028 o U+2029, pasa. CONFIRMADO

- `tokens.py` (`UNITS`, `GAP_AFTER`, `Token.is_year`). La decisión 3 dice que un año va sin unidad; la ronda 1 lo cumple para la lista cerrada y no para el resto.
- Todos `ok=True` con `check_note`, y el PDF lo imprime:
  - `Deuda 2050\rM€.`, `Deuda 2050\x0cM€.`, `Deuda 2050\x0bM€.`, `Deuda 2050\x85M€.`, `Deuda 2050 M€.`, `Deuda 2050 M€.` (PDF: «Deuda 2050 M€.»). `_read_text` del CLI solo normaliza `\r\n`, así que un `\r` suelto, `\f`, `\v`, U+0085, U+2028 o U+2029 llegan tal cual (con un `\n` normal sí falla).
  - `En 2050 pesos.` (moneda no listada; también `reales`, `francos`, `rublos`, `coronas`, `won`, comprobados) y cualquier sustantivo fuera de la lista (`filiales`, `sucursales`…).
  - `Deuda –2050.` y `Deuda —2050.` (raya como signo: el signo solo se mira con `-−+`).
- Escenario: el redactor teclea «Ventas de 2050 pesos» o separa con un `\r` suelto y la cifra no tiene dueño.
- Corrección: invertir la lógica. Un año vale solo con contexto positivo (seguido de signo de puntuación, fin de línea, `de`, `y`, `)`; o precedido de `en|de|desde|hasta|FY|año|ejercicio`) y no por ausencia de una unidad conocida. Mientras tanto: normalizar en `normalise` todos los separadores de línea (`\r \x0b \x0c \x85 U+2028 U+2029`) a `\n` y poner `–—` entre los signos.

### N-2. Las exenciones de `FY`, `T3`/`Q3`/`H1`, nota al pie y `p. N` no miran la unidad que sigue. CONFIRMADO

- `tokens.py` (`NAMES`, `FOOTNOTE`, `PAGES`): solo `_label` (rótulos) y `_page` comprueban `unit_after`, y aun así `p. 12 filiales` pasa por el mismo motivo que N-1.
- `ok=True`: `FY 45 %.`, `Margen T3%.`, `Margen[45] %.` con `[45] x` en otra línea (la nota al pie definida libera el `45`), `Ver p. 12 filiales.`
- Escenario: «el ROCE fue FY 45 %» o «margen[45] %» imprime 45 % sin dueño.
- Corrección: aplicar `not unit_after(...)` también a `NAMES` y `FOOTNOTE`, y una marca de nota al pie solo pegada a una palabra y seguida de espacio o puntuación, nunca de `%`/unidad.

### N-3. Los caracteres invisibles por defecto de categoría Mn (no Cf) pegan dígitos en el PDF y `check-note` no los ve. CONFIRMADO

- `tokens.py:normalise` solo descarta la categoría Cf. U+034F (CGJ), U+17B4/U+17B5, U+180B-U+180D, U+FE00-U+FE0F, U+E0100… son Mn y quedan como espacios en blanco inertes para la regex.
- `Ventas 2000͏2000 hoy.` -> `ok=True`; PDF «Ventas 20002000 hoy.» (igual con `︀`, `᠋`, `឴`). Es la clase I-8 con otro carácter.
- Corrección: descartar en `normalise` todo `Default_Ignorable_Code_Point` (no solo Cf) y hacer que el texto vivo con ellos sea hallazgo, o pegar los dígitos que los rodean.

### N-4. El modelo de enlaces por regex no es el de CommonMark: enlaces de texto vacío con título entre comillas simples o paréntesis, destinos entre `<>` y definiciones dentro de una lista pegan dígitos. CONFIRMADO
- `notecheck.py` (`INLINE_LINK`, `LINK_LABEL`): solo títulos con `"`, sin destinos angulares, definiciones solo a margen izquierdo (`^ {0,3}`).
- `ok=True` y el PDF pega los dígitos:
  - `Ventas 2000[](u 'x')2000 hoy.`, `Ventas 2000[](u (x))2000 hoy.`, `Ventas 2000[](<a b>)2000 hoy.` -> PDF «20002000»; `printed_numbers` dice `{"2000": 2}`.
  - `- [1]: u` seguida de `Ventas 2000[1]2000 hoy.` -> PDF «200012000»; `printed_numbers` dice `{"1": 2, "2000": 2}`.
- Corrección: no modelarlo. Tokenizar el texto que de verdad produce el mismo `MarkdownIt` de Task 14 (que ya es dependencia de la Task 14) en lugar de reproducirlo con expresiones regulares, o rechazar todo enlace cuyo texto sea vacío o cuya forma no sea la canónica `[texto](url)`.

### N-5. Las entidades con nombre se decodifican aunque el impresor las imprime tal cual: `printed_numbers` se queda corto y los dígitos del nombre pasan. CONFIRMADO
- `notecheck.py:undo_markdown` aplica `html.unescape` a `NAMED_ENTITY`; el plan deshabilita `entity` en el impresor, así que el PDF imprime el texto literal (`Ventas &blk14; hoy.` se ve «&blk14;»).
- `Ventas &blk14; hoy.`, `Margen &there4; hoy.` -> `ok=True`, `printed_numbers == {}`; el PDF imprime los dígitos 14 y 4. `Ventas 2000&emsp13;2000 hoy.` -> `ok=True`, PDF «2000&emsp13;2000». Con `&#52;`, `printed_numbers` decodifica algo que el impresor no decodifica (da «44»; el PDF imprime «&#52;»).
- Es un subconteo de `printed_numbers`, que la Task 15 compara con los números extraídos del PDF.
- Corrección: no decodificar entidades con nombre (ni numéricas) en `undo_markdown` ni en `printed_numbers`: son texto literal y sus dígitos se cuentan. Y un `&nombre;` en el texto vivo, hallazgo (`entity_not_allowed`).

### N-6. Falsos positivos nuevos con los nombres de tabla y de referencia que el propio plan imprime. CONFIRMADO (regresión de la ronda 1)

- `### accounts_bs_1`, `### restatements_1` (KO), `### metrics_growth_1` (WMT, MU), `### overrides_1`, `### latest_ltm_2`, `ROCE medio (last5)`: `uncited_number` en el `1`, el `2` o el `5`. En `d05a268` todos pasaban (el `_N` pegado no se tokenizaba: el hueco C-1/I-2); ahora fallan por la misma regla que cierra C-1.
- Reproducido con las plantillas del plan: `full_note` (línea 8626) y el fixture `printed` de la Task 16 (línea 11024) generan `### {name}` por cada tabla. Con las corridas reales: AAPL pasa; **KO falla** (`accounts_bs_1/2`, `restatements_1/2`), **WMT y MU fallan** (`metrics_growth_1/2`). El e2e de la Task 16 («`check-note` sale con 0») se rompe. Con `d05a268` las cuatro pasan.
- (`BPA, CAGR 5 años` falla antes y después: es M-2, no una regresión.)
- Corrección: exención cerrada derivada de la corrida: los nombres de tabla (`run["order"]`) y los ids de referencia (`run["references"]`) son palabras, no números; o que las plantillas de Task 14/16 usen el título legible de la tabla y no el identificador.

### N-7. `printed_numbers` no cuenta como el impresor los marcadores de listas ordenadas: subconteo y sobreconteo. CONFIRMADO
- El impresor numera las listas de forma consecutiva; el texto del origen puede decir otra cosa. `1. a\n1. b\n1. c` -> `printed_numbers == {"1": 3}`, el PDF imprime «1.», «2.», «3.». `5. a\n5. b` -> `{"5": 2}`; el PDF «1.», «2.». `3. a\n7. b` -> `{"3": 1, "7": 1}`; el PDF «1.», «2.».
- Consecuencia: la Task 15 (`check-pdf` compara con `printed_numbers`) rechazaría por «número no esperado» un PDF legítimo, o, si compara por inclusión, deja pasar el que no figura. Subconteo = Important por la regla del encargo.
- Corrección: contar los marcadores como los numera el impresor (consecutivos desde el primero de cada lista) y probarlo con el impresor real.

## Minor (nuevos)

- **m-1. `printed_numbers` cuenta de más lo que el impresor no imprime:** `[7]: http://a.example/2` (línea de definición) -> `{"2": 1, "7": 1}`, el PDF no imprime nada; la autoenlace `2000<https://a.example/x1>2000` pega el `1` de la URL con el `2000` siguiente (PDF «x12000»), pero cuenta `{"1":1,"2000":2}`. Sobreconteo = Minor; el segundo es parte de M-5.
- **m-2. Costes patológicos (no son notas reales).** Medidos con carga 12-16: `[externa, no verificada: https://example.com/x ` repetido sin cerrar en una sola línea: 9 KB 0,2 s, 19 KB 0,66 s, 38 KB 2,6 s (cuadrático; a 204 KB pasa de 45 s); 3500 marcadores cerrados en una línea de 203 KB: 29 s; 8000 elementos de lista ordenada en 40 KB: 17 s (cuadrático); `_tables` con 5000 aperturas sin cierre en 195 KB: 6,9 s; 66 666 hallazgos en 200 KB: 26 s (lineal, 0,4 ms por hallazgo). Corrección: `SENTENCE_END` anclado una vez por línea y acotar el contador de elementos de lista.
- **m-3. Falsos positivos de poca monta:** una definición `> [1]: u` dentro de cita falla cerrado (`uncited_number`) en lugar de entenderla.
- **m-4. Mutantes propios que sobreviven a las suites (13 de 44 probados; mueren 31).** Sobreviven: quitar `Nl` de la clase numérica (`〇`, numerales de Hangzhou); la raya `–` entre letra y número; `first < last` -> `<=` en páginas; `1900` -> `1800` en `_real_date`; `<=` -> `<` en la tolerancia de medio ulp (`N-le`); `<` -> `<=` en la cota `<0,1`; `start + 4` -> `start + 5` en `comment_nested` (`<!--<!--`); quitar `(` de `definition`; quitar la rama `{`-`~` del `ESCAPE` (`\|`, `\~`, `\{`); `^ {0,3}` -> `^` en `LINK_LABEL`; quitar el título de `INLINE_LINK`; dos cercanos a equivalentes (`html.unescape(...) != ...` y el recorte de la URL). Todos tienen la misma pinta: una prueba por rama.
- **m-5. Las pruebas de tiempo de `test_check_bypasses.py` (`< 1 s`, `< 3 s`) dependen de la máquina.** PLAUSIBLE: con carga 7-15 pasaron, pero una CI lenta podría dar un falso rojo.

## Lo que sí aguanta (para no repetirlo)

Cerrados en la ronda 1-2 y comprobados contra el impresor real: énfasis alrededor y entre dígitos (`4*5`, `4_5`, `4**.**5`), el escape `2000\,2000`, `2000&comma;2000`, el comentario entre dos años, dígitos Unicode (`①`, `⁴⁵`, `１２`, `١٢٠`), `%` y unidades separadas por `**`, `\n`, NBSP/NNBSP, cabeceras `## 2. Foso 450`, listas `1. 450`, ordinales `1.º 450`, `p. 12 y 450 M€`, `Q3 450 M€`, `Item 1A 450 M€`, `FY23 450 M€`, fechas con otra cifra pegada, marcadores `[externa…]` dentro de comentarios, `<!--` dentro de un ancla (`comment_nested`) y las imágenes `![](…)` (`image_not_allowed`).

## Resumen para quien corrige

1. **N-6 primero** (rompe el e2e de la Task 16 tal como está escrito): exención cerrada con los nombres de la corrida o títulos legibles en las plantillas.
2. **N-4, N-5, N-7 y m-1 son el mismo defecto:** `check-note` y `printed_numbers` reimplementan con regex lo que hace `MarkdownIt`. La corrección sólida es calcular «lo que se imprime» con el mismo `MarkdownIt` de la Task 14 (comentarios fuera, entidades y enlaces como los trata de verdad, listas numeradas por el impresor) y tokenizar eso; así `printed_numbers` coincide por construcción con lo que mide la Task 15.
3. **N-1, N-2, N-3:** tokenizador; invertir la exención de año a contexto positivo, aplicar `unit_after` a todas las exenciones y descartar `Default_Ignorable_Code_Point`.
4. Una fila de `mutations.toml` por cada mutante de m-4.

Rutas: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t11fix` (HEAD `3a5a3c8`); código `src/valor/tokens.py`, `src/valor/notecheck.py`, `src/valor/notes.py`, `src/valor/cli.py`; pruebas `tests/test_tokens.py`, `tests/test_notecheck.py`, `tests/test_check_bypasses.py`, `tests/test_check_cli.py`.

---

# Re-revisión ronda 3 (HEAD `2200b30`, base `0901710`)

## Veredictos

- **Cumplimiento del encargo (85ab361 modificado por los dictámenes, incluido el de la ronda 3: la vista impresa sale de `pdfreport._md()`): NO CUMPLE.** Los 12 hallazgos de la ronda 1-2 están arreglados en sus reproducciones exactas y el diseño nuevo es el correcto: contra el PDF real, 9 500 notas estructurales dan 0 discrepancias con un oráculo HTML independiente, las cuatro notas reales (AAPL, KO, WMT, MU) imprimen exactamente lo que `printed_numbers` lista, y las plantillas por tabla pasan con 0 hallazgos (N-6). Pero el propósito del encargo («cada número que se imprime tiene dueño») sigue teniendo cuatro agujeros nuevos, todos con una nota que `check-note` da por buena mientras el PDF imprime una cifra sin dueño, y uno de ellos es una regresión con caída (`IndexError`) ante un carácter normal en una nota inmobiliaria (`㎡`). Además, la puerta `mutate --task p3-11` no sale limpia en mi máquina: una fila solo la mata un tope de tiempo.
- **Calidad: CHANGES.** El código es más corto, más sólido y casi todo el sistema de regex de la ronda 2 ha desaparecido. Lo que queda son las exenciones que miden su extensión sobre la nota o sobre el texto sin pasar por el modelo del impresor (autoenlaces de cualquier esquema, la URL desnuda, los dígitos nacidos de NFKC, el bidi), más seis huecos de pruebas.

Hallazgos nuevos: **0 Critical, 5 Important, 4 Minor.** Los cuatro primeros Important tienen una corrección de una o dos líneas, comprobada en una copia mía; el quinto es una prueba.

## Puertas reproducidas (raíz temporal propia `rr11c`)

| Puerta | Resultado |
|---|---|
| Suite completa, `VALOR_REQUIRE_GOLDEN=1` | `3634 passed` en 762 s (igual que el informe) |
| `ruff check -q .` | sin salida, código 0 |
| `anchors.py HEAD` | `HEAD rows 1261 bad 0` |
| `tools/mutate.py --task p3-11` (`PYTHONPATH=$PWD/src`) | **230 KILLED (215 por aserción, 15 por error) y 1 SURVIVED** (fila 163, `an unclosed comment is left in the live text`), en las dos pasadas completas que hice (cargas 10-14 y 7-10). Suelta: 1 KILLED (con la máquina cargada) y 6 SURVIVED. Ver N3-5. El informe dice 231/231 |
| `git status` del worktree antes y después de mutate | limpio (tres veces) |

## Método

Mismo oráculo de las rondas anteriores, ahora aplicado a la implementación nueva: `render_pdf` (weasyprint) + pymupdf, sin el pie, la leyenda ni los marcadores `⟦T:…⟧`/`⟦S:…⟧`, y `numeric_tokens` con el signo quitado, frente a `check_note(...).printed`. Cuatro familias:

1. **Estructural:** 9 500 notas generadas (listas, citas, tablas, comentarios, enlaces, énfasis, código, cabeceras) contra un oráculo HTML independiente (`build_html` a texto con la numeración de listas de WeasyPrint): 0 discrepancias.
2. **Unicode contra el PDF:** 15 080 puntos de código de U+0080 a U+FFFF (sin CJK, hangul ni yi) en `2000<c>2001`, un PDF por tanda: 1 338 discrepan: 1 327 son letras, signos o dígitos de clase bidi R/AL (hallazgo N3-1; son 1 327 de los 1 330 R/AL del rango, y los tres que no son controles de formato ya cubiertos), 3 son letras tagalas sin glifo en ninguna fuente (pymupdf devuelve U+180F: ruido), 7 son más estrictas que el PDF o ya cubiertas (U+0890/1, U+2028/9, RLE, RLO, RLI: `check` pega o rechaza y el PDF separa; falla cerrado) y 1 es ruido de mi segmentación (U+202F). Los Cf no ignorables (U+0600-0605, U+06DD, U+070F, U+08E2) **coinciden con el PDF** (pega), así que la decisión de eliminarlos es correcta.
3. **Caídas:** `check_note` sobre todos los puntos de código de U+0080 a U+10FFFF salvo los bloques CJK, en 4 formas (`1c2`, `c12`, `12c`, ` c `), 400 caracteres por nota y bisección: 0 caídas salvo 80 caracteres, todos de categoría `So` cuyo NFKC lleva dígitos (N3-4).
4. **Notas reales y mutantes propios:** AAPL, KO, WMT y MU con todas las referencias con valor y la plantilla `### {nombre}` de cada tabla; 30 mutantes propios sobre una copia (apartado Minor).

Todos los «CONFIRMADO» son ejecuciones reales de `check_note` y, donde lo digo, del PDF.

## Estado de los hallazgos de la ronda 1-2

| Hallazgo | Estado | Comprobación |
|---|---|---|
| N-1 años por lista negra | **FIXED** | `\r`, `\f`, `\v`, NEL, LS, PS, `pesos`, `reales`, `filiales`, `–2050`, `—2050` fallan; el año ahora se reconoce por lo que le sigue. Residuo de diseño: m-9 (nota abajo) |
| N-2 FY/T3/nota al pie/`p. N` sin mirar la unidad | **FIXED** | `FY 45 %`, `T3%`, `Margen[45] %`, `p. 12 filiales` fallan; `p. 450` sigue pasando (página plausible) y `p. 4500` falla |
| N-3 invisibles de categoría Mn | **FIXED** | U+034F, U+FE00, U+180B, U+17B4 y todo `Default_Ignorable` pegan en el tokenizador. La misma clase («el PDF pega dígitos y `check` no lo ve») reaparece con letras RTL: N3-1 |
| N-4 enlaces por regex | **FIXED** | por construcción (vista de `MarkdownIt`): títulos entre comillas simples y paréntesis, destinos entre `<>`, definiciones en listas dan rechazo o `markup_unplaced`. El autoenlace sigue teniendo un agujero propio: N3-2 |
| N-5 entidades con nombre | **FIXED** | `entity_not_allowed` para toda entidad; `printed_numbers` cuenta sus dígitos tal cual (el PDF las imprime literalmente, comprobado) |
| N-6 falsos positivos con nombres de tabla y referencia | **FIXED** | la plantilla `### {nombre}` de cada tabla, de AAPL, KO, WMT y MU (19, 18, 18 y 13 tablas) pasa con 0 hallazgos; con `_machine_ids` anulada fallan las cuatro (`uncited_number` `1` y `2`). Las ~1 000 referencias con valor de cada empresa, una por una, también pasan |
| N-7 numeración de listas | **FIXED** | `1. 1. 1.` y `1. 2. 3.` pasan; `5. a / 5. b`, `3. a / 7. b` y `42.` dan `list_numbering`; el PDF imprime `1.` en cada lista (comprobado) |
| m-1 sobreconteo | **FIXED** | la definición `[7]: http://a.example/2` no se imprime ni se cuenta; la autoenlace pegada a un número se rechaza |
| m-2 costes patológicos | **FIXED** para el código de `check-note` (medido) | tabla de escalado más abajo; los dos costes que quedan son de `pdfreport.pieces` (Task 14, fuera por dictamen) y del escáner inline de `markdown-it` (lo paga también el impresor) |
| m-3 definición `> [1]: u` | **FIXED** (de rebote, por construcción; el dictamen la dejaba sin tocar) | `> [1]: u` pasa; el PDF no imprime nada |
| m-4 mutantes propios que sobreviven | **FIXED** | los 13 originales tienen fila en `mutations.toml`; los cinco que repliqué a mano sobre el código nuevo (`Nl`, `1900`, `first < last`, medio ulp, `start + 4`) mueren y los de regex han desaparecido con el modelo. La clase reaparece en el código nuevo (m-6) y en una fila de la puerta (N3-5) |
| m-5 pruebas de tiempo dependientes de la máquina | **FIXED** | 10 s y 30 s con margen de 100x sobre lo lineal; las nuevas de `test_check_oracle.py` comparan razones y descuentan el tiempo del propio `markdown-it` |

Escalado de `check_note` medido con carga 7-14 (n y 2n, razón de tiempos; lineal 2, cuadrático 4): comentarios sin cerrar 2,2; marcadores `[externa` sin cerrar 1,5; elementos de lista 0,8; hallazgos (3 000 y 6 000) 2,4; énfasis abiertos 2,7; corchetes 2,1; enlaces 2,6; citas 2,2. Las dos excepciones: 2 000 aperturas de tabla sin cierre (razón 5,6; el 98 % del tiempo está en `pdfreport.pieces`, `TABLE_BLOCK`) y 2 000 marcadores externos cerrados en una línea (razón 4,0; el 75 % está en `markdown-it`, no en `check-note`). Notas reales de 31-38 KB: 0,7-1,5 s con carga 14.

## Important (nuevos)

### N3-1. Las letras y los signos de clase bidi R/AL (hebreo, árabe, sirio, thaana, N'Ko…) pegan dígitos en el PDF y `check-note` no las ve. CONFIRMADO

`notecheck.py:72` (`BIDI`) solo cubre los controles explícitos (U+061C, U+200E/F, U+202A-E, U+2066-9). Una letra fuerte RTL entre dos números, sin espacios, hace que el algoritmo bidi del PDF dibuje juntos los grupos de dígitos (W7/I1: el número que sigue a una letra R sube a nivel 2 y queda pegado).

- `Ventas 2023-01-15א2024-01-15 hoy.` (U+05D0): `ok=True`, `printed` lista `15` y `2024`; el PDF imprime `152024`. Con alef árabe (U+0627): `ok=True`; el PDF imprime `1515`. Con un salto de línea blando en medio, igual.
- Las dos fechas son exentas, así que no hay ningún `uncited_number` que lo pare. El mismo truco con un año suelto sí falla (los años pegados no son años).
- El barrido de 15 080 caracteres lo da para 1 327 de los 1 330 puntos de código R/AL (hebreo, árabe, sirio, thaana, N'Ko con sus 10 dígitos, ligaduras árabes de presentación).
- Un espacio a cada lado de la letra evita el pegado; U+202E (RLO) sí se rechaza como `bidi_control`.

Corrección (comprobada en copia): sustituir `BIDI` por «cualquier carácter no ASCII cuyo `unicodedata.bidirectional` sea R, AL, AN, LRE, LRO, RLE, RLO, PDF, LRI, RLI, FSI o PDI». Un informe en español no lleva texto RTL. Con eso las cuatro reproducciones dan `bidi_control` y el texto con tildes, `ñ`, `¿`, `«»` sigue limpio. Añadir una fila de `mutations.toml` y una prueba con `א` y `ا`.

### N3-2. Una autoenlace de cualquier esquema (`<ab:4500M€>`) libera sus dígitos. CONFIRMADO

`printview.py:175` marca como `autolink` todo enlace con `markup == "autolink"`, y `notecheck.py:374-377` da a esos tramos un dueño propio («los dígitos de una dirección no son una cifra»). CommonMark acepta como autoenlace `<esquema:resto>` con cualquier esquema de 2 a 32 caracteres, y el impresor imprime el texto tal cual.

- `Ventas <ab:4500M€> hoy.`: `ok=True`; el PDF imprime `Ventas ab:4500M€ hoy.`
- Igual con `<ab:ROCE=45%>`, `<ab:4.500M€>`, `<tel:+4500>`, `<ab:$4500M>`. (`<4500@example.com>` sí falla: `markup_unplaced`.)

Corrección (comprobada en copia): `autolink = child.markup == "autolink" and str(child.attrGet("href") or "").lower().startswith(("http://", "https://"))`. Con ella las tres primeras dan `uncited_number` y `<https://a.example/4500>` sigue pasando.

### N3-3. La URL desnuda se extiende sobre caracteres que el PDF dibuja en blanco y se traga la cifra de después. CONFIRMADO

`notecheck.py:65` (`URL = https?://[^\s)\]>]+`, aplicada en `:378` sobre los tramos de texto). Todo lo que no sea espacio Unicode, `)`, `]` o `>` es «parte de la dirección», también U+2800 (braille en blanco) y los rellenos hangul U+3164, U+FFA0, U+115F, que el PDF dibuja como un hueco de 6,6 pt (U+2800) u 8,3 pt (rellenos), frente a los 2,2 pt de un espacio (medido con las cajas de pymupdf).

- `Ventas https://a.example/x⠀4500 M€ en total.` (U+2800): `ok=True`, sin hallazgos; el PDF imprime la dirección, un hueco y `4500 M€`. Con un espacio normal da `uncited_number`.
- Con U+3164, U+FFA0 y U+115F: `ok=True` también (el tokenizador los descarta y ve `x4500`, pero el lector ve el hueco).
- Las demás puntuaciones pegadas (`x,4500`, `x"4500`, `x|4500`) pasan, pero ahí el lector ve una sola dirección: es la ambigüedad propia de una URL escrita sin espacios, no un agujero de este diseño.

Corrección: que la URL termine en cualquier carácter no ASCII que `normalise` descarte o convierta en espacio, en U+2800 y en los rellenos (más sencillo y más cerrado: URL solo con ASCII gráfico, las IRI van codificadas en porcentaje). Mi prueba en copia con `[^\s)\]>\x00-\x20\x7f-\U0010ffff]|[^\W_]` arregla U+2800 pero no U+3164 (categoría Lo, es `\w`), así que hace falta la lista explícita o el límite ASCII.

### N3-4. Los dígitos que nacen del NFKC de un símbolo (`㎡`, `㎥`, `㋀`…) rompen `_scan`: `IndexError`, y con un ancla delante la cifra pasa. CONFIRMADO (regresión: en `3a5a3c8` daban `uncited_number`)

`notecheck.py:384` calcula `digits = [i for i in range(token.start, token.end) if numeric(body[i])]`; `numeric` mira la categoría del carácter original (N*). 80 símbolos de categoría `So` se expanden a dígitos al normalizar (`㎡`→`m2`, `㎥`→`m3`, `㎢`, `㎠`, `㏠`, los meses `㋀`-`㋋`, las horas `㍘`-`㍰`, los días `㏠`-`㏾`): el token existe, `digits` queda vacío y `notecheck.py:389` (`view.line[digits[0]]`) lanza `IndexError`.

- `Ventas ㎡ hoy.`, `4500㎡`, `Ventas ㋀ hoy.`: `IndexError`. `main()` lo convierte en un error `internal` de una línea y `cmd_check_note` no guarda el resultado (el `check.json` anterior, si lo hay, lleva otro hash y `render-pdf` lo rechaza): falla cerrado, pero la nota no puede pasar y el usuario no recibe un hallazgo que le diga qué quitar. El fuzz de caídas da exactamente esos 80 caracteres y ninguno más.
- Con un ancla: `<!--valor:graham.of-->7<!--/valor-->㋀` da `ok=True` y `printed == {"71": 1}`. Los dígitos del token son los del ancla; el `1` de `㋀` no está en `digits`, el token entero cae en «todo dentro de un solo reclamo» y pasa. El PDF imprime `7㋀`.
- `㎡` es un carácter que un modelo escribe de verdad en una nota de inmuebles.

Corrección (comprobada en copia): `digits = [i for i in ... if numeric(body[i]) or any(d.isdecimal() for d in unicodedata.normalize("NFKC", body[i]))]`. Con ella `㎡` da `uncited_number`, `4500㎡` da dos y el ancla seguida de `㋀` da `uncited_number` sobre `71`. Añadir una prueba parametrizada con `㎡` y `㋀`.

### N3-5. `mutate --task p3-11` deja una fila viva (la 163) salvo que la máquina esté cargada: la mata un tope de reloj, no una aserción. CONFIRMADO

La fila `src/valor/notecheck.py`, `self.blank(at, at + 4)` → `pass` («an unclosed comment is left in the live text»), tests `test_notecheck.py` y `test_check_bypasses.py`. Con el mutante, `COMMENT.finditer(live.live())` devuelve exactamente lo mismo (no hay `-->` que empareje un opener sin cerrar): lo único que cambia es el tiempo. La prueba que la debería matar, `test_the_live_text_has_no_unclosed_comment_left_for_a_later_pass_to_scan` (`tests/test_check_bypasses.py:248`), mide `< 10` s y el mutante tarda 7,5 s en mi máquina con poca carga (0,01 s sin el mutante): solo falla si la carga lo empuja por encima de 10 s.

- Dos pasadas completas de la tarea: SURVIVED las dos. La fila sola, en el worktree: 1 KILLED (justo al terminar la otra pasada, con carga alta) y 6 SURVIVED seguidos con carga 3; sobre mi copia, 4 SURVIVED.
- El informe da 231/231 KILLED: lo más probable es que ese resultado saliera de una máquina cargada. La puerta no es reproducible.

Corrección: matarlo por contenido, no por tiempo. Por ejemplo, en esa prueba: `assert live.live().count("<!--") == 1` (queda solo el de `<!-- b -->`), o contar con un envoltorio las veces que se ejecuta `COMMENT`. Y mirar si otra fila depende solo de un tope de reloj (las de `test_check_oracle.py` comparan razones y no tienen este problema).

## Minor (nuevos)

- **m-6. Mutantes propios que sobreviven al código nuevo (6 con diferencia de comportamiento demostrada, de 30 probados; 12 mueren).** Contra los cinco ficheros de prueba de las filas de `mutations.toml` más `test_tokens.py` y `test_check_oracle.py`: (a) quitar `*` de `CONTAINER` (`printview.py:39`): `* 1. Pasan {ancla}` pasa a `markup_unplaced` + `uncited_number`; (b) quitar `>`: lo mismo con `> 1. …`; (c) `[.)]` → `[.]` en `ITEM_NUMBER`: lo mismo con `1) …`; (d) `b <= end` → `b < end` (`printview.py`, recorte de comentarios): una nota que termina en `Hola.<!-- 45 -->` sin salto de línea imprime el `45`; (e) `at = level + 1` → `at = level` (cabeceras): `## Ver https://a.example/x/2024/10` falla con `10`; (f) `if not placed and any(numeric…)` → `if not placed`: `Hola  mundo.` da `markup_unplaced`. No hay una fila ni una prueba para ninguno. De los otros 12 supervivientes, seis son equivalentes (`written` nunca es un no dígito, `start + 4`/`+3`, `start >= 0`, `(?![\w]|\.\w)` frente a `(?![\w])` porque el token entero ya no cabe en la exención, la reasignación de `claims` en autoenlaces, el mutante de control) y seis no cambian nada que yo haya podido observar y no los cuento (`exact` en `_pieces`, `max(places)+1`, `same_shape`, `autolink = False`, `removesuffix` de la valla, el `+ (kind == "fence")`). Corrección: una prueba por rama y su fila.
- **m-7. Cruce con la Task 15 (no se cuenta aquí).** (1) Un `⟦T:accounts_bs_1:start⟧` o `⟦S:summary:end⟧` escrito a mano en la prosa pasa `check-note` si no lleva dígitos y el PDF lo imprime: puede falsear los marcadores de página. (2) Los marcadores que sí pone el impresor imprimen los dígitos del nombre de la tabla en el texto del PDF (`⟦T:accounts_bs_1:start⟧`): la Task 15 tiene que descontarlos (lo hice en mi arnés; sin eso las notas reales dan `{'1': 2, '2': 2}` de más). `pdf_numbers` de `tests/test_check_oracle.py` no los descuenta, pero su CORPUS no lleva tablas con nombre. PLAUSIBLE para (1): no he leído la Task 15.
- **m-8. Falso positivo de poca monta.** `entity_not_allowed` salta con `S&P500;`: el nombre `&P500;` tiene la forma de una entidad. (Una nota CRLF llamada directamente a `check_note` falla `table_changed` en cada tabla, como ya ocurría; la CLI la normaliza a LF en `_read_text` y no afecta.)
- **m-9. Residuo de diseño de la exención de años (N-1).** Un entero de 1990 a 2100 sin unidad ni signo es un año si le sigue fin de línea, de celda, un cierre o una de las palabras de `FOLLOWERS` (que incluye `a`, `de`, `con`, `por`, `para`, `sobre`, `entre`, `según`). `El BPA fue 2050.`, `Pagó 2050 a cada accionista.`, `Tiene 2050 de ventas.`, `Ganó 1995 por acción.` y una celda `| ventas | 2050 |` pasan sin dueño. Es la decisión 3 del dictamen y se pagó con falsos positivos reales («En 2023 Mercadona ganó»); el mensaje con la pista es bueno. Si se quiere cerrar más: pedir también una palabra introductora antes (`en`, `desde`, `hasta`, `de`, `del`, `el`, `año`, `ejercicio`, `FY`) o un cierre, no solo la palabra de después.

## Las expectativas que el implementador cambió

| Cambio | Veredicto |
|---|---|
| «En 2050 veremos» deja de ser un año | **Aceptado.** Cierra N-1 (una palabra fuera de la lista deja el número); el mensaje dice cómo escribirlo |
| `42.` (línea sola) da `list_numbering` | **Aceptado.** CommonMark lo lee como lista con `start=42` y el PDF imprime `1.` (comprobado) |
| Las entidades se imprimen tal cual y son `entity_not_allowed` | **Aceptado.** `disable("entity")` es lo que hace el impresor; el PDF muestra `&comma;` literal. Ver el falso positivo de m-8 |
| Los Cf no ignorables (U+0600-0605, U+06DD, U+070F, U+08E2…) se eliminan y pegan | **Aceptado, y comprobado:** el PDF los pega igual (barrido); solo U+0890/U+0891 se separan en el PDF y `check` las pega (más estricto, falla cerrado) |
| «in 2024 on»: una cita fallida devuelve el año a la regla 6 | **Aceptado.** Falla cerrado y la cita ya informa de su fallo |
| El recuento de patrones libres baja de 17 a 15 | **Aceptado.** Los dos que dejan de contar son el «1.» y el «2.» de la lista de la prueba: ahora son la numeración del impresor (`View.markers`), no un patrón de la nota |
| `Vendió 2000⁠ 2000.` (word joiner + espacio): el primer 2000 deja de ser un año | **Aceptado.** El word joiner se elimina, queda `2000 2000` y el primero va seguido de otra cifra: número, falla cerrado |

## Lo que sí aguanta (para no repetirlo)

Los 12 hallazgos anteriores en sus reproducciones exactas; énfasis y escapes alrededor y entre dígitos; el comentario entre dos números (pega) y el `2000[](u 'x')2000` (20002000); PUA escrito a mano en la nota (`markup_unplaced`, no engaña a las etiquetas); un `[externa…]` dentro del título de un enlace (`external_not_printed`) o de un comentario (el número visible falla); entidades numéricas y con nombre; definiciones fuera y dentro de listas y citas; cabeceras numeradas; `p. N` fuera de bloque (la exención no cruza párrafos); fechas con mes o día imposibles; `Q9`, `H3`, `Item 450`, `nota 450`, `ISO 9001`, `IFRS 16`; CR, CRLF y los separadores raros en el cuerpo; 200 KB hostiles lineales (arriba); `￾`, `\x00` y controles C0/C1 sin caída.

## Resumen para quien corrige

1. **N3-4 primero** (caída con `㎡`, regresión): `digits` debe contar los dígitos que nacen de NFKC.
2. **N3-1, N3-2, N3-3** son el mismo error de forma: una exención o un pegado que se mide con una regla propia (`BIDI` solo explícitos, `autolink` de cualquier esquema, `URL` por «no espacio») en vez de por lo que el impresor y el PDF hacen de verdad. Las tres correcciones son de una a tres líneas y están comprobadas en copia.
3. N3-5: matar la fila 163 con una aserción de contenido y repasar si alguna otra fila depende de un tope de reloj.
4. m-6: una prueba y una fila por mutante superviviente.
5. m-7 se lo llevan la Task 15 (descontar los marcadores) y su revisión.

Rutas: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t11fix3` (HEAD `2200b30`); `src/valor/printview.py`, `src/valor/notecheck.py:65`, `:72`, `:374-389`, `src/valor/tokens.py`; pruebas `tests/test_check_printed.py`, `tests/test_check_bypasses.py`, `tests/test_check_oracle.py`, `tests/test_check_golden.py`, `tests/test_tokens.py`.


---

# Re-revisión ronda 4 (HEAD `8b2c753`, base `2200b30`)

Raíz temporal `rr11d`. Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t11fix3` solo leído; la puerta `mutate` la he corrido sobre una copia (`rsync` sin `.git`) para no tocarlo. Redacto por partes: lo que sigue se va completando.

## Estado de los hallazgos de la ronda 3 (reproducciones del revisor, ejecutadas sobre `8b2c753`)

| Hallazgo | Estado | Evidencia (ejecución de `check_note`) |
|---|---|---|
| N3-1 letras RTL pegan dígitos | **FIXED** (provisional hasta ver el barrido de abajo) | `Ventas 2023-01-15<c>2024-01-15 hoy.` con U+05D0, U+0627, U+0710, U+0780, U+07CA, con y sin salto: `bidi_control` en las 10 (antes `ok=True`) |
| N3-2 autoenlace de cualquier esquema | **FIXED** | `<ab:4500M€>`, `<ab:ROCE=45%>`, `<ab:4.500M€>`, `<tel:+4500>`, `<ab:$4500M>` dan `uncited_number`; `<HTTPS://a.example/v1/2024/45>` y `<https://a.example/4500>` siguen pasando |
| N3-3 URL desnuda se traga la cifra | **FIXED** | `https://a.example/x<c>4500 M€` con U+2800, U+3164, U+FFA0, U+115F: `uncited_number 4500` en las cuatro (antes `ok=True`) |
| N3-4 `IndexError` con `㎡`/`㋀` | **FIXED** | `Ventas ㎡ hoy.` -> `uncited_number 2`; `4500㎡` -> `4500` y `2`; `㋀` -> `1`; el ancla `7` seguida de `㋀` -> `uncited_number 71` (antes `ok=True`) |
| m-6 (a)-(f) | **FIXED** (reproducciones pasan; las filas, ver puerta) | `* 1.`, `> 1.`, `- 1.`, `+ 1.` y `1)` con ancla: `ok=True`; `Hola.<!-- 45 -->`: `ok`, `printed == {}`; `## Ver https://a.example/x/2024/10`: `ok`; parte sin dígito no colocable: `ok` |
| m-8 `S&P500;` | **FIXED** | `El S&P500; sube.` -> solo `uncited_number 500` (ya no `entity_not_allowed`); `&frac12;`, `&#52;` siguen siendo `entity_not_allowed` |

## Puertas reproducidas (raíz temporal propia `rr11d`)

| Puerta | Resultado |
|---|---|
| Suite completa, `VALOR_REQUIRE_GOLDEN=1` | `3754 passed` en 577 s (igual que el informe) |
| `ruff check -q .` | sin salida, código 0 |
| `anchors.py HEAD` | `HEAD rows 1274 bad 0` |
| `mutate --task p3-11` | no repetida entera (el implementador corrió las 244 filas). Corrí solo las 16 filas que la ronda cambió o añadió (las 13 nuevas, las 2 reancladas —`entity` y `bidi`— y la fila 163 de «an unclosed comment is left in the live text»), sobre una copia sin `.git`: **16 KILLED, 16 por aserción, 0 por error, 0 SURVIVED**. La fila 163 muere ahora por contenido (`live.live().count("<!--") == 1`), sin reloj |
| `git status` del worktree | limpio antes y después |

Con esto, **N3-5 queda FIXED**: la aserción no depende del tiempo (el mutante deja dos `<!--` en el texto vivo en vez de uno) y la fila ya no necesita carga alta para morir.

Estado final de los puntos de la ronda 3: N3-1, N3-2, N3-3, N3-4, N3-5, m-6 y m-8 **FIXED** (ver tabla de arriba y comprobaciones más abajo). m-7 va a la Task 15 y m-9 está aparcado; no se cuentan.

## Veredictos de la ronda 4 (provisionales hasta cerrar el apartado de ataque)

- **N3-1 FIXED, N3-2 FIXED, N3-4 FIXED, N3-5 FIXED, m-6 FIXED, m-8 FIXED.**
- **N3-3 PARTIAL.** La URL desnuda ya termina en el primer carácter no ASCII (arreglado y probado), pero la misma comprobación no se aplicó a la autoenlace `<https://…>`: sus tramos siguen reclamándose enteros, con los espacios que el impresor dibuja (NBSP, U+2003, U+3000, U+2800, rellenos hangul), y `check-note` sigue dando por buena la cifra pegada a ellos. Ver N4-1.

## Hallazgos nuevos (verificados)

### N4-1. Una autoenlace `<https://…>` con un espacio no ASCII dentro libera la cifra que el PDF imprime como si fuera texto. CONFIRMADO (resto de N3-3)

`notecheck.py:385-387` (`for a, b in view.autolinks: … owner[a:b] = [claims] * (b - a)`): el tramo entero de la autoenlace es "dirección", sea lo que sea lo que lleve dentro. CommonMark deja en una autoenlace cualquier carácter menos `<`, `>` y `\x00-\x20`, así que NBSP, U+202F, U+2003, U+3000, U+2800 y U+3164 caben. El impresor los dibuja como un hueco y el lector ve una dirección, un hueco y una cifra con su unidad. Es el mismo agujero de N3-3 (la URL desnuda se tragaba `4500` tras U+2800); la ronda 4 lo cerró en `URL` y no en el camino de las autoenlaces.

Reproducción (`check_note` y PDF real con weasyprint + pymupdf, nota con `## Resumen` y `## Informe`):

- `Las ventas fueron <https://a.example/ 4500 M€> hoy.` -> `ok=True`, sin hallazgos, `printed == {'4500': 1}`; el PDF imprime `Las ventas fueron https://a.example/ 4500 M€ hoy.`
- Igual con U+202F, U+2003, U+3000 (el PDF imprime `https://a.example/ 4500 M€`), U+2800 y U+3164 alrededor de la cifra. Solo se necesita el NBSP a un lado: `<https://a.example/ 4500>` pasa también.
- Con espacio normal la autoenlace no existe (CommonMark no la admite) y falla `uncited_number`.

Gravedad: Important por coherencia con N3-3, que la ronda anterior puntuó así con un carácter más exótico (U+2800): aquí basta un NBSP, que los modelos escriben a diario, y la entrada es una salida adversaria plausible (el agente quiere colar `4500 M€`). Ningún camino de redacción normal escribe un NBSP dentro de `<https://…>`.

Corrección (comprobada en una copia mía): en `_scan`, que la autoenlace reclame solo lo que la URL desnuda reclama, es decir ASCII gráfico, y con la escritura de esquema sin distinguir mayúsculas:

```python
for a, b in view.autolinks:
    for url in re.compile(URL.pattern, re.I).finditer(body, a, b):
        claims += 1
        owner[url.start():url.end()] = [claims] * (url.end() - url.start())
```

Con ella `…/ 4500 M€>` y `…/x⠀4500>` dan `uncited_number 4500`, `<https://a.example/v1/2024/45>` y `<HTTPS://a.example/v1/2024/45>` siguen pasando, y el ancla dentro de una autoenlace (`<https://a.example/<ancla>7</ancla>777>`) sigue pasando como antes. Falta una prueba parametrizada con esos caracteres (la de la ronda 4, `test_a_plain_url_ends_at_a_character_the_pdf_draws_blank`, solo ejerce la URL desnuda) y una fila de `mutations.toml`.

### m-10. `printed_numbers` cuenta los dígitos de líneas de código más anchas que la página, y el PDF no los imprime. CONFIRMADO (Minor; cruce con la Task 15)

WeasyPrint no parte las líneas de `pre` (bloque con valla o con sangría de cuatro espacios) y el texto que sale de la página no está en el PDF: pymupdf no lo devuelve y un visor tampoco lo enseña. `printed_numbers` (la vista de `printview`) sí lo cuenta. No puede esconder una cifra (lo que no se ve no engaña), solo sobrecuenta.

- `` ```\n<30 veces "palabra "> en 2023, hoy\n``` ``: `ok=True`, `printed == {'2023': 1}`, PDF `{}`. Con una línea corta, igual en los dos (`{'2023': 1}`).
- Lo mismo con un bloque con sangría. El código en línea (`` `…` ``) sí parte la línea y coincide.
- Lo encontró la tanda aleatoria (una valla `~~~` sin cerrar de verdad, porque `~~~ texto` no cierra) y lo reduje a mano.

Si `check-pdf` exige igualdad entre los números del PDF y `printed_numbers`, una valla con una línea larga haría fallar un PDF legítimo; si solo rechaza los que no figuran en el recuento, es inocuo. Ninguna de las dos lecturas rompe nada en la Task 11; lo anoto para quien revise la 15. Corrección posible en `check-note`: no hace falta; basta con que la 15 compare por inclusión (PDF subconjunto de `printed_numbers`) o que `render-pdf` ponga `white-space: pre-wrap` en `pre` (Task 14).

### m-11. Los controles C0/C1 y DEL se eliminan y pegan los dígitos, pero el PDF los dibuja como un recuadro (`.notdef`) que los separa: un año-par pasa `check-note` y el PDF imprime dos números. CONFIRMADO (Minor: carácter exótico; clase que las rondas anteriores no midieron contra el PDF)

`tokens.py:103` (`elif c < " " and c not in "\t\n" or c == "\x7f": continue`) y `:112` (`category in ("Cf", "Cc", "Zl", "Zp")`) descartan estos caracteres, con el argumento (docstring de `normalise` y `test_tokens.py:258`) de que «el impresor los dibuja como nada». Medido con las cajas de pymupdf y con la imagen de la página: **no es cierto para los controles**. Para U+0001-U+0008, U+000B, U+000C, U+000E-U+001F, U+007F y U+0080-U+009F el PDF dibuja un glifo `.notdef` visible (un recuadro) de 4,71 pt de avance, más ancho que un espacio (2,86 pt); para U+2028/U+2029 parte la línea. Los invisibles de verdad (U+200B, U+2060, U+FEFF, U+00AD, U+034F, U+FFF9-U+FFFB) sí miden 0,0 pt y siguen pegando bien.

- `En 20\x0130, la empresa ganó.` (también `\x0b`, `\x0c`, `\x1f`, `\x7f`, `\x85`, `\x9f`): `ok=True`, sin hallazgos, `printed == {'2030': 1}` (el «2030» es un año libre porque le sigue una coma). El PDF imprime `En 20▯30, la empresa ganó.` y `pdf_numbers == {'20': 1, '30': 1}`. Los dos números del PDF no figuran en `printed_numbers`.
- Con U+2028/U+2029: lo mismo, con el 30 en la línea siguiente.
- Lo que se puede esconder así es poco (pares de dígitos cuya unión es un año, una fecha o una página: los dígitos visibles son los mismos), y la Task 15 vería la discrepancia si compara con `printed_numbers`, así que falla cerrado un paso más tarde. Pero rompe lo que el encargo dice de `printed_numbers` («lo que el PDF imprime») y hace perder a `check-pdf` un PDF que `check-note` dio por bueno.
- La prueba `test_a_line_separator_that_the_pdf_prints_as_nothing_glues_the_digits_it_parts` (`test_tokens.py:258`, `\x0c \x0b \x85 U+2028 U+2029 \x1c`) fija la creencia equivocada. La barrida de PDF de la ronda 3 empezaba en U+0080 y media `2000<c>2001` (la unión 20002001 no es año, así que no se veía el falso «ok»); los C0 no entraron.

Corrección (comprobada en copia): en `normalise`, los `Cc`, `Zl`, `Zp` y los C0 y DEL se convierten en un espacio (no se descartan); los `Cf` e ignorables por defecto siguen eliminándose. Con ella las seis variantes de arriba dan `uncited_number 20` y `uncited_number 30`, y U+200B y U+2060 siguen pegando (`ok=True`). Hay que invertir la prueba citada (ahora esperaría `["2000", "2000"]`) y añadir una fila de `mutations.toml`.

Radio de la corrección de m-11, medido en la copia: de `test_tokens.py`, `test_check_bypasses.py`, `test_notecheck.py` y `test_check_printed.py` solo fallan las seis variantes de esa prueba (`\x0c \x0b \x85 U+2028 U+2029 \x1c`), que es lo que hay que invertir. Medí los 61 controles (C0 salvo tab, salto de línea y CR; DEL; U+0080-U+009F): los 61 dan 4,71 pt.

## Ataque diferencial contra el PDF real (clases que las rondas 1-3 no cubrían)

Oráculo: `render_pdf` (weasyprint) + pymupdf, sin pie, leyenda ni marcadores `⟦…⟧`; comparo `check_note(...).printed` con los números del PDF, y busco en las notas con `ok=True` un dígito del PDF sin dueño. Todo sobre `8b2c753`, sin tocar el worktree.

1. **Canario `7777` en 218 contextos de nota** (valla con cadena de información, títulos y destinos de enlace, definiciones, imágenes, autoenlaces de siete esquemas, HTML en bruto, entidades, cabeceras con cierre, tablas dentro de la prosa, listas que empiezan por 7777, citas con continuación perezosa, énfasis y escapes partiendo cifras, comentarios de todas las formas, marcadores externos pegados a la cifra, URL desnudas con 30 terminaciones distintas, vecinos de cada exención —fechas, páginas, etiquetas, nombres `Q3`/`FY`/`10-K`, plantillas, años con 30 vecinos, anclas pegadas—). 33 dan `ok=True`; en las 33, lo que el PDF imprime con un 7 está dentro de una exención de diseño (dirección `http(s)`, URL desnuda, marcador externo de su frase, nota al pie definida, ancla). Salvo el hueco de N4-1, no sale nada nuevo.
2. **750 notas aleatorias `ok` contra el PDF** (cuatro semillas, 20 + 3 x 250; fragmentos seguros con anclas, tablas del motor, marcadores externos, fechas, citas de lista, bloques `>`/`-`/`1.`/`~~~`, y 25 caracteres raros pegados a los dígitos: NBSP, U+202F, U+2009, ZWJ, VS16, U+0301, U+20E3, U+00AD, U+200B, U+2060, U+FEFF, U+2011, U+2212…): una discrepancia, la de m-10 (línea de código más ancha que la página).
3. **Tabla del motor y sus bordes, 17 formas** (texto o cifras antes y después del abridor y del cerrador, dentro de `>`, de lista, de valla, con sangría, dos veces, dentro de un comentario, con CRLF…): `printed == PDF` en las 17, y los casos que deben fallar fallan (`table_changed`, `table_unterminated`, `comment_nested`, `uncited_number`).
4. **Saltos de línea en el PDF**: 16 formas (fechas, `p. 12-14`, `Q3`, `FY2024`, `10-K`, anclas, URL…) x 24 desplazamientos en un párrafo largo: ningún número se parte; `printed == PDF`.
5. **`_prints_digits` contra `normalise`, los 1 112 000 puntos de código**: ninguno de los que `normalise` convierte en dígito escapa a `_prints_digits` (el `IndexError` de N3-4 no puede volver por otro carácter). 59 caracteres hacen lo contrario (cuentan como dígito y no producen ninguno: cifras romanas, etc.); no pueden quedar dentro del rango de un token, así que no cambian nada.
6. **Coste de `ENTITY`**: la alternación de 2 125 nombres cuesta unos 25 µs por `&` (40 000 `&` = 1 s; `check_note` con 40 000 `&` = 3 s con carga 9). Lineal, sin hallazgo.
7. **Controles y no-caracteres (m-11)** y **autoenlaces con espacios no ASCII (N4-1)** salieron de aquí.

El barrido de PDF del plano suplementario (3 845 caracteres con categoría o clase bidi relevante de U+10000-U+1FFFF y U+E0000-U+E0FFF, contexto `2000<c>2001`) solo llegó a los primeros 400 por falta de tiempo con la máquina a carga 9: hubo 241 que dan dígitos de más en el PDF; los 60 que listé (U+10800 en adelante: cipriota, fenicio…) son todos de clase bidi R y `check-note` los rechaza ya con `bidi_control`; no revisé los otros 181. Lo demás del plano suplementario queda sin barrer contra el PDF; lo cuento como no hecho, no como limpio. Sí está cubierto el recorrido de `check_note` sin caídas por todo el rango (ronda 3) y los ignorables por regla (`IGNORABLE`).

## Veredictos finales de la ronda 4

| Punto de la ronda 3 | Veredicto |
|---|---|
| N3-1 letras RTL | **FIXED** |
| N3-2 autoenlace de cualquier esquema | **FIXED** |
| N3-3 URL desnuda tragándose la cifra | **PARTIAL**: la URL desnuda, arreglada y probada; el mismo agujero sigue abierto en la autoenlace (N4-1) |
| N3-4 `IndexError` con `㎡`/`㋀` | **FIXED** |
| N3-5 fila 163 por reloj | **FIXED** |
| m-6 (a)-(f) | **FIXED** (seis pruebas y seis filas, las seis KILLED por aserción) |
| m-8 `S&P500;` | **FIXED** |

- **Cumplimiento del encargo de la ronda: PARCIAL.** Seis de los siete grupos quedan cerrados y las puertas salen limpias (suite 3754, ruff, anclas 1274/0, 16 de 16 filas cambiadas KILLED por aserción). N3-3 queda a medias: la corrección de una línea que el revisor propuso («la dirección es solo ASCII gráfico») se aplicó a `URL` y no a las autoenlaces, que reclaman su tramo entero.
- **Calidad: CHANGES (menor).** El código nuevo es corto, está bien comentado y cada arreglo tiene su prueba y su fila. Quedan el N4-1 (una prueba parametrizada con NBSP, U+2003, U+3000, U+2800 y U+3164 dentro de `<https://…>` y su fila) y la prueba de `test_tokens.py:258`, que afirma algo que el PDF desmiente (m-11).

**Hallazgos nuevos: 0 Critical, 1 Important (N4-1), 2 Minor (m-10, m-11).** Todos CONFIRMADOS con ejecuciones; las dos correcciones de código (N4-1, m-11) están comprobadas en una copia mía y cada una es de una a tres líneas.

No cuento: m-7 (va a la Task 15), m-9 (aparcado), los residuos de diseño de las exenciones que ya conocía la ronda 3 (URL desnuda con puntuación ASCII pegada, `[45]` con su línea de nota al pie, años con `FOLLOWERS`).

Rutas: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t11fix3` (HEAD `8b2c753`); `src/valor/notecheck.py:385-387` (N4-1), `src/valor/tokens.py:103,112` (m-11), `tests/test_tokens.py:258`, `tests/test_check_printed.py` (prueba de N3-3 solo para la URL desnuda).

**Ampliación de m-11 (misma clase, medida después).**

- Los cuatro rellenos hangul de `IGNORABLE` (`tokens.py:73-75`: U+115F, U+1160, U+3164, U+FFA0) se tratan como invisibles (pegan), y el PDF los dibuja como un hueco de **8,28 pt**: `En 20ㅤ30, la empresa ganó.` (U+3164) da `ok=True`, `printed == {'2030': 1}`, y el PDF imprime `20` y `30` separados. La ronda 3 ya vio el hueco (N3-3) y arregló la URL; el tokenizador sigue pegando a través de ellos. Corrección: sacarlos de `IGNORABLE` y tratarlos como espacio.
- **Por qué no lo vio ningún oráculo de PDF.** pymupdf devuelve el `.notdef` de los controles unas veces como U+0000 y otras como U+10FFFF, y `numeric_tokens` descarta el U+0000 (es un C0), de modo que `pdf_numbers` de `tests/test_check_oracle.py` vuelve a pegar los dígitos y declara «igual». Mi barrido de los 480 caracteres que `check-note` deja pasar en el contexto `En 20<c>30,` (todos los Cf, Cc, Mn, Zl, Zp e ignorables hasta U+10FFFF, excluidos CJK, hangul y PUA) solo marcó U+2028/U+2029 por números; los controles y los rellenos los medí con las cajas de pymupdf (`rawdict`) y con la imagen de la página. Quien repita esto debe medir el hueco entre cajas, no comparar números.
- Medido y que **sí** pega bien (0,0 pt): U+034F, U+17B4/5, U+180B/E, U+2061-U+2064, U+206A-F, U+FE00, U+1D173, U+E0001, U+E0020, U+E0100, U+FFF0, U+FFF8 además de los ya citados. No pude medir con fiabilidad U+180F, U+FE0F ni U+1BCA0-3 (pymupdf los ordena de otro modo en la línea): sin veredicto.
