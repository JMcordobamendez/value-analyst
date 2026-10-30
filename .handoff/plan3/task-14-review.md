# Revisión Tarea 14: `valor render-pdf` (afade01..7b273b3)

Revisor: rev14. Árbol: `.worktrees/plan3-t14` en 7b273b3, solo lectura (`git status` limpio al terminar). Fecha: 2026-10-24.

## Veredictos

- **Cumplimiento del brief: CUMPLE.** `pdfreport.py`, `pdfmap.py` y los dos ficheros de pruebas son idénticos byte a byte a los bloques del brief (comparado con un script), las 29 filas de `mutations.toml` también, las dos `.ttf` tienen los sha256 pedidos y hay 48 pruebas nuevas, como dice el brief. Las dos desviaciones (`monkeypatch.setattr("pymupdf.open", ...)` en `test_snapshots.py` y `config: Config | None`) son correctas y necesarias.
- **Calidad: CHANGES.** Un hallazgo Important (un comentario HTML que cruza una tabla o la frontera Resumen/Informe esconde cifras a `check-note` y el maquetador las imprime) y varios Minor. El defecto de fondo está en el diseño del brief, no en la copia.

## Conteo de hallazgos

| Gravedad | Nº |
|---|---|
| Critical | 0 |
| Important | 1 |
| Minor | 11 |

## Puerta reproducida

| Puerta | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`) | 2852 passed en 1101 s (18 min con la máquina cargada por otros agentes) |
| `ruff check -q .` | sin salida |
| `mutate.py --task p3-14` (en una copia del árbol, para no tocar el worktree) | 29 KILLED (28 por aserción, 1 por error `URLError`, la que el brief anuncia), 0 SURVIVED, 0 BROKEN |
| `anchors.py HEAD` | 999 filas, 0 malas |
| `git status` del worktree | limpio |

Mutaciones propias añadidas por mí (6 filas en una copia, `--task rev14x`): **las 6 sobreviven** (hallazgo M7).

## Hallazgos

### Important

**I1. Un comentario que cruza un bloque de tabla o la frontera Resumen/Informe: `check-note` lo da por invisible, el PDF imprime su texto con sus cifras. CONFIRMADO.**

- Código: `pdfreport.py:121-124` (`prose_html` quita los comentarios pieza a pieza, después de cortar la nota por bloques de tabla y por el encabezado) y `pdfreport.py:213` (`split_summary` corta por líneas sin saber de comentarios). `notecheck.py:199` busca los comentarios sobre el texto con los bloques de tabla ya borrados a espacios (`_tables` corre antes), de modo que un `<!-- ... -->` puede saltar por encima de una tabla.
- Escenario 1 (reproducido con `check-note` y `render-pdf` reales sobre una corrida con una tabla `t`):

  ```
  ## Informe

  <!-- nota privada con 99,9 M USD

  {{valor-table:t}}

  fin -->
  ```

  `check-note` sale 0 sin hallazgos; `render-pdf` sale 0 y el PDF contiene `<!-- nota privada con 99,9 M USD` como texto visible. Mismo resultado con `77,7` tras la tabla (`<!-- 77,7 M USD ... {{valor-table:t}} ... -->`). Una tabla editada dentro del comentario sí la rechaza `check-note` (`table_changed`), así que lo que se cuela es la prosa.
- Escenario 2: `Texto. <!-- borrador con 66,6 M USD` al final del Resumen y `... -->` después de `## Informe`. `check-note` pasa; el PDF imprime `66,6` en la página 1.
- Por qué importa: es el invariante del plan («Nada que `check-note` no vio llega al PDF, por ninguna puerta»; Review Focus 6). Comentar un borrador que contiene una tabla es algo que alguien hace sin querer. El PDF saldría con una cifra sin dueño. `check-pdf` (Tarea 15) puede pararlo después, pero esta puerta es la primera.
- Corrección: quitar los comentarios de la nota entera, con el mismo criterio que `check-note` (bloques de tabla protegidos con un centinela, comentarios fuera, bloques repuestos), antes de `split_summary` y `pieces`. Alternativa: que `check-note` rechace un comentario que contenga una marca `valor-table`. Añadir la prueba de cada escenario y una fila de mutación. (Ojo: la prueba `test_a_comment_ends_at_its_first_closing_mark_and_what_follows_is_printed` fija hoy que la cola de un comentario anidado se imprime; con la corrección hay que revisarla, porque `check-note` ya prohíbe ese caso con `comment_nested`.)

### Minor

**M1. `write_bytes`: nombre temporal predecible que sigue symlinks, sin limpieza si falla, y sin la protección que `write_text` ya tiene. CONFIRMADO (symlink y limpieza); PLAUSIBLE (carrera).** `runfile.py:94-96`.
- Con `N.pdf.tmp` enlazado a `victim.txt`, `render-pdf` deja `victim.txt` empezando por `%PDF-1.7`: `tmp.write_bytes` sigue el enlace.
- Con `os.replace` forzado a fallar (`ENOSPC`), queda `N.pdf.tmp` en la carpeta; `write_text` limpia siempre (commit ad90ecf, que justo cambió a `mkstemp` por esto).
- Dos `render-pdf` a la vez sobre la misma nota comparten el temporal: uno puede renombrar el fichero que el otro está escribiendo. Cuatro procesos en paralelo, tres rondas, no lo dispararon (la ventana es de microsegundos): lo dejo como plausible.
- `N.pdf` como symlink no es problema: `os.replace` sustituye el enlace y el destino queda intacto (D1).
- Corrección: `tempfile.mkstemp(dir=..., prefix=f".{name}.", suffix=".tmp")` y `try/except BaseException: unlink` como `write_text`.

**M2. Nombre de salida y sobrescritura sin cuidado. CONFIRMADO.** `cli.py:791-793`.
- Una nota que se llama `x.pdf` (con Markdown dentro; pasa `check-note`) se **sustituye por el PDF**: el destino es la propia nota. No hay comprobación `target == note`.
- `note.with_suffix(".pdf")` corta un nombre sin extensión que lleve un punto: la nota `Apple Inc. 2026` produce `Apple Inc.pdf`.
- Un `N.pdf` ajeno (por ejemplo el informe anual descargado con el mismo nombre) se pisa sin avisar; la salida no dice si reemplazó algo.
- Si una reimpresión se rechaza (`note_changed_since_check`, etc.), el PDF anterior y su `.pdfcheck.json` se quedan junto a la nota: un lector que mire solo «el PDF de la nota» entrega el viejo. Y en el camino feliz el veredicto viejo se borra *después* de cambiar el PDF: si el proceso muere entre medias queda el veredicto de otro PDF junto al nuevo. Mejor borrar el veredicto antes.
- Corrección: error con nombre si `target == note`; no pisar un `.pdf` que no lleve `valor-note-sha256=` en sus palabras clave (o decirlo en la salida: `replaced: true`); borrar el veredicto antes de escribir.

**M3. Anclas falsificables desde el texto de la nota. CONFIRMADO.** `pdfreport.py:42`, `pdfmap.py:50`.
- Una nota con `⟦T:t:start⟧ ⟦T:t:end⟧` en prosa antes de la tabla `t`: `read_page_map` da `t` en la página 2 (la del texto), la tabla real está en la 3. `anchors.setdefault` se queda con la primera aparición. Si la tabla real se partiera entre páginas, un par falso antes taparía el corte a `check-pdf`.
- Corrección: `build_html` rechaza `⟦` y `⟧` en el texto de la nota (`PdfError("reserved_marker")`), o `check-note` los marca como hallazgo.

**M4. Caracteres de control bidireccionales: `check-note` los deja pasar y el PDF imprime la cifra al revés. CONFIRMADO.**
- Una nota con U+202E justo antes de `{{valor:line.revenue:2023}}` pasa `check-note` (el ancla es exacta) y la página 1 sale con `✓ DSU M 0,582.383`. Es una cifra que `check-note` no vio.
- Atenuante: `check-pdf` (Tarea 15) leerá `0,582.383` y debería verla como cifra sin dueño; no está en este diff.
- Corrección: `check-note` rechaza U+202A-202E, U+2066-2069, U+200E/F, U+061C (o el maquetador las quita).

**M5. El `fetcher` admite cualquier `file:` y los campos de la corrida entran sin escapar en el `<style>`. CONFIRMADO con una corrida fabricada.** `pdfreport.py:118` y `pdfreport.py:62`, `:252`.
- `css_string` escapa comillas y barras pero no `<`. Con `company = "Evil</style><img src=file:///ruta/pic.png width=200><style>"` en el fichero de la corrida, el HTML se parte, WeasyPrint pide `file:///ruta/pic.png` (el fetcher la deja pasar: solo filtra el protocolo) y la imagen queda **incrustada en el PDF** (`page.get_images()` = 1 en cada página). `company`, `ticker` y `as_of` vienen de la corrida y no de la nota, y la corrida es de confianza (nombre de registrante de la SEC), así que es endurecimiento, no una puerta abierta. Pero es exactamente lo que el brief dice evitar («un PDF no debe traer ficheros locales»).
- La nota no llega a eso: con `html: False` y las imágenes desactivadas, unas 14 construcciones hostiles (`![](file://...)`, `<img>`, `<link>`, `@import`, `url()`, `<iframe>`, `<object>`, `<svg>`, referencias, autoenlaces) no produjeron ninguna petición: servidor HTTP local con 0 visitas y el `fetcher` espía solo vio las dos `.ttf`.
- Corrección: un `fetcher` que solo acepte URL bajo `FONT_DIR.as_uri()`, y escapar `<` (`\3C `) y `\r`/`\f` en `css_string`.

**M6. La puerta es más laxa de lo que parece. CONFIRMADO.** `cli.py:768` y `cli.py:765`.
- `ok` se evalúa por verdad: con los hashes buenos, `"ok": "false"`, `"no"`, `1` y `[0]` imprimen; también `ok: true` con `findings` no vacíos. Solo `false`, `null`, `0` y `{}` frenan. Corrección: `result.get("ok") is not True` y `result.get("findings") == []`.
- Un `check.json` con los hashes reales calculados a mano se acepta (la prueba: nota con `99,9 M USD` sin fuente, `check-note` sale 1, se escribe un `check.json` con `ok: true` y los dos hashes, `render-pdf` imprime). No hay forma de evitarlo sin un secreto, y el brief no lo pide, pero debería constar en la decisión 0007 (Tarea 16): la puerta protege de descuidos, no de quien escribe el fichero. Es relevante porque quien lo ejecuta es un agente.
- Un `check.json` con anidación profunda (`[` × 100000) da `internal` (RecursionError) en lugar de `note_not_checked`. Rechaza igualmente.

**M7. Huecos de pruebas en la puerta y en el escape. CONFIRMADO con 6 mutaciones propias que sobreviven.** Copia del árbol, `mutate.py --root --file extra.toml`:
1. quitar `or result.get("format") != CHECK_FORMAT` (`cli.py:765`): SURVIVED. Solo se prueba `[1, 2]`.
2. `except (OSError, ValueError)` a `except OSError` (`cli.py:763`): SURVIVED. Ninguna prueba escribe un `check.json` que no sea JSON.
3. `write_bytes` escribiendo en sitio en vez de temporal + `os.replace`: SURVIVED. No hay prueba de `write_bytes`.
4. `<title>{html.escape(title)}</title>` sin escapar: SURVIVED.
5. `css_string` sin escapar: SURVIVED (ninguna prueba con una comilla o una barra en el nombre de la empresa).
6. `setdefault` por última aparición gana: SURVIVED (equivalente salvo anclas repetidas; solo importa con M3).
- Corrección: una prueba por cada una (`check.json` de otro formato con los hashes buenos; `{no json`; `write_bytes` con un `os.replace` que falla y comprobar que no queda `.tmp`; compañía `A"B\C</style>`).

**M8. Las tipografías que faltan en DejaVu caen en fuentes de la máquina y `fonts_embedded` sigue en True. CONFIRMADO.**
- Una nota con `日本語 ₿ Ω ﷽` usa `Noto-Sans-CJK-JP`, `Noto-Sans-Arabic` y `Noto-Sans` (están embebidas, así que el chequeo pasa). La decisión 7 del brief dice que el número de páginas no puede depender de las fuentes de la máquina; para esos glifos sí depende, y en otra máquina saldrá un recuadro vacío o un recuento de páginas distinto. Apple no tiene ningún carácter fuera de DejaVu (comprobado con `fontTools`).
- La prueba `test_a_figure_with_a_mark_prints_only_in_the_bundled_font` solo mira una tabla pequeña. Sugerencia para la Tarea 15: que `check-pdf` exija que todos los nombres de fuente acaben en `ValorSans`/`ValorSans-Bold`, no solo que estén embebidas.

**M9. `split_summary` no sabe de comentarios ni de bloques de código y manda al resumen lo que precede a «Resumen». CONFIRMADO.** `pdfreport.py:43`, `:213`.
- `<!--\n## Resumen\nviejo\n-->` antes del Resumen real: la página 1 sale solo con el título y el resumen verdadero pasa al informe.
- Una línea `## Ejemplo` dentro de un bloque ```` ``` ```` parte el resumen en mitad del bloque.
- Una sección «Contexto» anterior a «Resumen» entra entera en el resumen.
- La corrección de I1 resuelve lo primero; lo segundo pide saltar las vallas; lo tercero es una decisión (¿error?).

**M10. El presupuesto del motor cuenta una línea por fila; una tabla con filas que se parten sale partida o deja páginas en blanco. CONFIRMADO con una tabla sintética.** `report.py:237`, `pdfreport.py` (apilado).
- Tabla `overrides` de 7 columnas con justificación larga, 37 filas (`block_lines` = 40, justo el presupuesto): empieza en la página 4 y acaba en la 5. Con 30 filas (33 líneas): las páginas 2 y 3 quedan casi vacías (la 2, solo el marcador invisible; la 3, solo el encabezado «Informe»), la tabla en la 4. Con 29 filas cabe en la 2.
- El barrido normal (0 a 59 párrafos delante, tabla de 45 filas vertical y de 30 filas × 10 columnas apaisada) no dio ningún encabezado huérfano, ninguna tabla partida ni página en blanco, y Apple sale en 14 páginas (8 apaisadas) con las 14 tablas enteras y todo el texto dentro de los márgenes de 16 mm. El fallo exige filas que se envuelvan.
- `check-pdf` lo bloqueará, pero el arreglo está en el motor (contar las líneas por fila según el ancho). Apuntarlo en la decisión 0007.

**M11. `markdown_it` se importa al cargar `valor.cli`. CONFIRMADO, efecto pequeño.** `pdfreport.py:29`.
- `import valor.cli` ya trae `markdown_it` (≈170 ms acumulados con la máquina cargada). La decisión 8 del brief habla de 0,25 s «y los comandos que no imprimen no los cargan»; la prueba solo vigila `weasyprint` y `pymupdf`. Para ser fiel, importar `MarkdownIt` dentro de `_md()`.

## Intentos de saltar la puerta (todos contra `cli.main`, corrida mínima, `HOME` propio)

| Intento | Resultado |
|---|---|
| Nota editada tras `check-note` (añadir línea, espacio final, BOM, una `е` cirílica) | `note_changed_since_check`, sin PDF |
| Nota guardada con CRLF tras el check | imprime (el hash normaliza CRLF; mismo texto): correcto |
| Corrida tocada (`as_of`, un byte más, `snapshots`) | `run_changed_since_check`, sin PDF |
| Corrida solo con otro mtime | imprime: correcto (el hash es de contenido) |
| `check.json` con `ok: false` | `note_not_checked` |
| `check.json` de otro formato, JSON roto, no UTF-8, vacío, ausente | `note_not_checked` |
| `check.json` copiado de otra corrida | `run_changed_since_check` |
| La nota A tras comprobar la nota B con la misma corrida | `note_changed_since_check` |
| Copia byte a byte de la corrida con su `check.json` | imprime: correcto, es lo mismo |
| `check.json` forjado con los hashes reales | imprime (límite de diseño, M6) |
| `ok` = `"false"`, `"no"`, `1`, `[0]` | imprime (M6) |
| Symlink en `N.pdf` | el enlace se sustituye, el destino queda intacto |
| Symlink en `N.pdf.tmp` | el destino se sobrescribe (M1) |
| Nota como symlink; `check.json` como symlink | se siguen; el PDF sale junto al enlace |
| Nota que es un bucle de enlaces o un directorio | `io` |
| Nombres con espacios, paréntesis, comillas, `ñ`, `☃`, `#`, `%20`, `?`, salto de línea, puntos | todos bien; la ruta nunca llega al HTML ni al CSS |
| Nota `x.pdf`; nota `Apple Inc. 2026` | se pisa la nota; sale `Apple Inc.pdf` (M2) |

## Otras comprobaciones pedidas

- **Red y ficheros locales:** servidor HTTP local, 0 visitas; el `fetcher` espía solo vio `DejaVuSans.ttf` y `DejaVuSans-Bold.ttf`. Los enlaces Markdown a `http` quedan como anotación de enlace del PDF (sin descargar); `file:` no se convierte en enlace. Excepción: M5 (corrida fabricada).
- **Inyección en la nota:** `<script>`, `<img>`, `<link>`, `<style>@import`, `<iframe>`, `<object>`, `<svg>` salen como texto (`html: False`); imágenes y entidades desactivadas; metadatos del PDF: título, palabras clave con el hash, `creator` y `producer`, sin fecha.
- **Fuentes:** en Apple, solo `ValorSans` y `ValorSans-Bold`, todas embebidas. Ver M8 para glifos fuera de DejaVu.
- **Tablas partidas y pies:** ver M10; pie de empresa, fecha y «pág. n de N» presente en páginas verticales y apaisadas.
- **Fuera de alcance (observaciones):** en `restatements` de Apple, columnas estrechas parten «116.866,0 ✓» en dos líneas y dejan una marca sola; el ancla invisible deja una línea en blanco encima de cada título de tabla (la decisión 0004 ya lo avisaba). Es para la revisión visual de la skill.

## Cumplimiento de las decisiones del brief

| Decisión | Verificación |
|---|---|
| 1 Resumen primero, errores con nombre | código idéntico; pruebas del brief; ver M9 para los bordes |
| 2 Apaisado desde 8 columnas, 7 pt | Apple: 8 páginas apaisadas, tablas de diez años enteras |
| 3 Presupuesto 40 / 43 líneas | las dos pruebas pasan y las mata `WIDE_TABLE_PT = 9` |
| 4 Marcadores en el texto invisible | presentes; falsificables (M3) |
| 5 Hash en las palabras clave | `valor-note-sha256=<hash>` en `keywords` |
| 6 Puerta de `render-pdf` | `note_not_checked`, `note_changed_since_check`, `run_changed_since_check`; ver M6 |
| 7 Tipografía en el paquete | sha256 correctos, licencia presente (Debian `copyright`, texto Bitstream Vera) |
| 8 Importación diferida | WeasyPrint y PyMuPDF sí; `markdown_it` no (M11) |
| 9 HTML sin interpretar | confirmado con unas 14 construcciones |
| 10 Sin red | confirmado; M5 para `file:` |
| 11 `div.wide` / `div.port` | página apaisada y vertical correctas, sin arrastre |
| 12 `td.long` | `LONG_WORD = 30` sin cifras; prueba y mutaciones lo fijan |

## Método

Para no tocar el worktree, `mutate.py` corrió sobre copias en `/home/josemi/.cache/va-pt/rev14/`. Los ataques se hicieron con `cli.main` y una corrida construida con `build_run`, y con el fixture `aapl_world` en una copia aparte. `HOME` apuntaba a una carpeta propia, sin leer la configuración real. La carpeta temporal se borra al terminar.

---

# Re-revisión ronda 1 (d962b83..e49009c)

Revisor: rr14 (re-revisión acotada). Árbol: `.worktrees/plan3-t14fix` en e49009c, solo lectura (`git status` limpio al terminar; los `mutate` corrieron sobre copias en `/home/josemi/.cache/va-pt/rr14/`, ya borradas). Fecha: 2026-10-24.

## Veredictos

- **Cumplimiento de la ronda: CHANGES.** De los 9 puntos del informe, 7 están ARREGLADOS y 2 PARCIALES: el 3 (la salida distinta de la nota sí; pero el borrado del PDF viejo se lleva cualquier fichero ajeno, y antes de la puerta) y el 6 (el rechazo de `⟦T:` se salta con `⟦**T**:` o con un comentario en medio).
- **Calidad: CHANGES.** 2 Important y 5 Minor nuevos, todos verificados. El grueso de la ronda (I1, `write_bytes`, `ok is True`, fetcher, escape de `company`, `split_summary`, importación perezosa) está bien hecho y bien probado.

| Gravedad | Nº |
|---|---|
| Critical | 0 |
| Important | 2 |
| Minor | 5 |

## Puerta reproducida

| Puerta | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`) | 2936 passed en 807 s (máquina con carga 14 por otros agentes) |
| `ruff check -q .` | sin salida |
| `mutate.py --task p3-14` (en copia del árbol) | 46 KILLED (45 por aserción, 1 por error: la fila «formato distinto», que muere con `KeyError` porque la prueba lee `out["error"]` de una salida que ya no es un error; mata igual), 0 SURVIVED, 0 BROKEN |
| `anchors.py HEAD` | 1032 filas, 0 malas |
| `git status` del worktree | limpio |
| Mutantes propios (2 lotes, 20 filas, en copias) | 20 mutantes míos: 12 KILLED, 8 SURVIVED (3 equivalentes o redundantes, 5 huecos reales: N6) |

## Estado de los 9 puntos del informe

| # | Punto | Estado | Evidencia |
|---|---|---|---|
| 1 | `strip_comments` sobre la nota entera | ARREGLADO | PDFs reales con pymupdf: ver abajo. Las 10 entradas de comentario (cruza tabla, cruza la frontera, sin cerrar) sobre d962b83 (extraído con `git archive`) imprimen la cifra; sobre e49009c, ninguna |
| 2 | `write_bytes` | ARREGLADO | mkstemp (O_EXCL, O_NOFOLLOW de CPython), mismo directorio, limpieza ante cualquier `BaseException`, modo heredado; `N.pdf` enlace se sustituye y el destino queda intacto |
| 3 | Salida distinta de la nota; PDF y veredicto viejos fuera | PARCIAL | `x.pdf` rechazada antes de borrar: bien. El borrado funciona, pero borra cualquier fichero (N2) |
| 4 | `ok is True` | ARREGLADO | `"false"`, `"no"`, `1`, `[0]`, `{"a":1}`, `null` cerrados; `[` x 100000 da `note_not_checked` |
| 5 | Fetcher solo con las dos fuentes; `company` escapado | ARREGLADO | fetcher espía: solo las dos `.ttf`; 12 combinaciones de `company`/`ticker`/`as_of` hostiles (`</style><img src=file://...>`, `" ; } @import`, `\22`, U+2028, NUL, `</STYLE ><link>`): 0 imágenes, 0 peticiones ajenas, el texto sale literal en el pie |
| 6 | `⟦T:` / `⟦S:` rechazado | PARCIAL | se salta (N1) |
| 7 | `split_summary` ignora comentarios y vallas | ARREGLADO | PDF real: `<!-- ## Resumen viejo -->` antes del bueno, valla de tres acentos graves con `## Ejemplo`, valla `~~~~` con `~~~` dentro: resumen en la pág. 1, informe en la 2, «viejo» en ningún sitio. Rareza menor en N5 |
| 8 | `markdown_it` perezoso | ARREGLADO | subproceso: tras `import valor.cli`, `weasyprint`, `pymupdf`, `fontTools`, `pydyf` y `markdown_it` no están en `sys.modules`; tampoco tras importar `valor.pdfmap` y `valor.pdfreport`. El mutante «`import markdown_it` arriba» lo mata la prueba |
| 9 | Mutaciones | ARREGLADO | los 6 supervivientes de la primera revisión mueren (formato del check, `except OSError`, escritura en sitio, `<title>`, `css_string`, `setdefault`); 46 KILLED y 0 SURVIVED con la tabla. Mis mutantes nuevos: N6 |

## Hallazgos nuevos (de más a menos grave)

### Important

**N1. `⟦T:` / `⟦S:` se rechaza mirando el texto literal de la nota, y se falsifica con Markdown o con un comentario. CONFIRMADO con PDF real.** `pdfreport.py:290-293` (`build_html`).
- Escenario: la nota lleva, antes de la tabla real `t`, el texto `⟦**T**:t:start⟧ ⟦**T**:t:end⟧` (o `⟦*T*:...`, o `⟦T<!-- x -->:t:start⟧ ⟦T<!-- y -->:t:end⟧`). Ninguna contiene `⟦T:` literal, así que `build_html` no la rechaza; `check-note` la deja pasar (no hay cifras). El Markdown pone en negrita la T, o `strip_comments` junta los trozos, y el PDF contiene `⟦T:t:start⟧` en la página 2. `read_page_map(...).anchors` da `('T','t','start') = 2` y `('T','t','end') = 2` aunque la tabla real esté después: `setdefault` se queda con la primera. Es el escenario de M3 sin cerrar.
- Gravedad: junto con N3 (un comentario puede llevarse una tabla del motor y `render-pdf` sale 0) el par falso hace que la tabla «exista» para `check-pdf` sin estar en el PDF.
- Corrección: rechazar el carácter, no la secuencia: `if "⟦" in text or "⟧" in text: raise PdfError("reserved_marker", ...)`. Es completa: las entidades están desactivadas, el Markdown no fabrica U+27E6 y quitar comentarios solo junta caracteres que ya estaban. No hay uso legítimo (solo `pdfreport.py`, `pdfmap.py`, una prueba y los planes lo escriben; la corrida de Apple no lo contiene). Pruebas: las tres variantes.

**N2. `render-pdf` borra el fichero que haya en `<nota>.pdf` antes de la puerta, sea de quien sea. CONFIRMADO.** `cli.py:795-797`.
- Escenario 1: junto a `Apple.md` hay un `Apple.pdf` ajeno (por ejemplo un PDF exportado a mano con el nombre de la nota, o el informe anual descargado con ese nombre). `render-pdf` con la nota sin comprobar sale 1 con `note_not_checked` y **el `Apple.pdf` ya no existe**. Con la nota comprobada, lo sustituye sin avisar.
- Escenario 2: `Apple.pdf` es un enlace a un PDF importante: el enlace desaparece (también si la orden se rechaza), el destino queda intacto.
- Contra el brief: el brief solo pedía escribir `<nota>.pdf` y quitar el veredicto del PDF anterior; el dictamen del controlador dice «el PDF viejo» (el que hizo valor). Nada autoriza a destruir un fichero que valor no escribió, y menos en una orden que acaba rechazada.
- Comportamiento seguro propuesto, tras `output_is_note` y antes de la puerta:
  1. si `target` existe y `os.path.samefile(target, note)`: `output_is_note` (más fiable que `resolve()`, que no añade nada sobre comparar rutas porque `with_suffix` conserva la grafía; PLAUSIBLE, no demostrado: en una carpeta sin distinción de mayúsculas, como las de `/mnt/c`, una nota `Informe.PDF` y su salida `Informe.pdf` son el mismo fichero y hoy se borraría la nota);
  2. si `target` es un enlace, o existe y no es de valor (no se abre con pymupdf, o sus palabras clave no llevan `valor-note-sha256=`; las palabras clave van en un flujo comprimido, no se pueden buscar en los bytes): `CliError("output_not_ours", "... existe y no lo hizo render-pdf: muévelo o renombra la nota")`, sin tocar nada, ni el veredicto;
  3. si es de valor: `unlink` del PDF y del veredicto, como ahora.
  Probado el detector en un PDF de valor (True), uno ajeno (False) y un fichero corrupto con cabecera `%PDF` (False). Pruebas: ajeno + rechazada, ajeno + comprobada, enlace, y el de valor que sigue desapareciendo.

### Minor

**N3. Un comentario que cruza una tabla del motor se la lleva y `render-pdf` sale 0 sin decirlo. CONFIRMADO por CLI.** `pdfreport.py:147-156`. Con `<!-- ... {{valor-table:accounts_is}} ... -->` en una nota de Apple, `check-note` sale 0, `render-pdf` sale 0 y `tables` tiene 17 de 18 (falta `accounts_is`); sin error. El invariante se cumple (se imprime menos, no más), pero una tabla obligatoria desaparece en silencio. Corrección: `PdfError("table_in_comment")` cuando un comentario contiene un bloque de tabla (el barrido lineal de N4 da los tramos), o que la salida lleve `tables_missing`.

**N4. Tiempo cuadrático, confirmado, y ahora también en `strip_comments`. CONFIRMADO.** Medido con la máquina a carga 14 (los números absolutos sobran, la forma no): `pieces` sobre N aperturas de tabla sin cierre: 1000 → 0,40 s, 2000 → 1,56, 4000 → 6,34, 8000 → 30,05 s (el informe decía 38 s). `strip_comments` sobre lo mismo: 8000 → 29,1 s (`TABLE_BLOCK.finditer` en `pdfreport.py:147`). Y con `<!-- 5\n` sin cerrar: 8000 → 14,5 s, 16000 → 83 s (`COMMENT.finditer` y `COMMENT.sub` en `:152-156`: con muchos `<!--` sin cierre cada uno relee hasta el final); `build_html` con 8000: 21,6 s. Este último sí llega por la CLI: una nota con `<!--` sin cerrar y sin cifras pasa `check-note` hoy y entra en `strip_comments`.
- Corrección lineal (prototipo en el scratch, igual que las expresiones regulares en 30 000 cadenas aleatorias, 0 diferencias; 8000 aperturas: 0,012 s; 128 000: 0,22 s):
  - comentarios: bucle con `text.find("<!--", i)` y `text.find("-->", a + 4)`; si no hay cierre, se para ahí (sin releer);
  - bloques de tabla: un `CLOSE = re.compile(r"\n<!-- /valor-table:([a-z0-9_]+) -->")` recorrido una vez para guardar, por nombre, el último cierre; luego `OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->\n")` con `.search(text, pos)`: si `last[name] < o.end()` se salta en O(1); si no, `text.find("\n<!-- /valor-table:NAME -->", o.end())` y se sigue tras el cierre. Misma semántica que `TABLE_BLOCK`; se puede poner en `notes.py` y usar desde `pieces` y `strip_comments`.

**N5. `FENCE` abre valla con una línea que empieza por tres acentos graves, texto y otros tres acentos graves. CONFIRMADO.** `pdfreport.py:44`. En CommonMark la información de una valla de acentos graves no puede llevar acentos graves: esa línea es código en línea, no una valla. Una nota válida con una línea así tras el «Resumen» deja `## Informe` «dentro de la valla»: `split_summary` devuelve el informe vacío y `build_html` falla con `note_without_report`. Corrección: para los acentos graves, información `([^`]*)`; para las tildes, como está.

**N6. Pruebas que no matan lo que dicen. CONFIRMADO con mutantes propios que sobreviven.** Ocho de mis 20 filas (`mutate.py --root` sobre una copia, `--file` con mis filas) sobreviven: cinco por huecos reales y tres por ser equivalentes o código sobrante.
- `cli.py:790` `target.resolve() == note.resolve()` por `target == note`: sobrevive. Solo se prueba la misma grafía; ver N2 (`samefile`).
- `pdfreport.py:261` `closing[1][0] == fence[0]` por `True`: sobrevive (una valla de tildes cierra una de acentos graves).
- `pdfreport.py:262` `and not closing[2].strip()` por `and True`: sobrevive (una línea con tres acentos graves y «python» cierra una valla).
- `pdfreport.py:44` `^ {0,3}` por `^ *`: sobrevive (un bloque de código sangrado abre una valla).
- `pdfreport.py:68` `[\r\n\f]` por `[\n]`: sobrevive; el dictamen pedía escapar `\r` y `\f` y ninguna prueba los usa.
- Equivalentes o sobrantes: (a) `pdfreport.py:294` `shown = strip_comments(text)` por `shown = text` sobrevive porque `split_summary` ya quita los comentarios por dentro: la nota se limpia dos veces (el doble de tiempo en N4); basta una de las dos llamadas; (b) no blanquear el último carácter de un bloque de tabla; (c) comprobar el `<!--` sin cerrar sobre el texto crudo en vez del blanqueado (mismo resultado en las entradas que probé).
Corrección: una prueba por cada hueco (los tres de la valla caben en un solo texto de `split_summary`; el de `css_string` con `company="A\rB\fC"`; el de `output_is_note`, junto con N2).

**N7. `with_suffix` sigue cortando un nombre sin extensión con punto. CONFIRMADO, resto de M2 fuera del dictamen.** `cli.py:789`. La nota `Apple Inc. 2026` da `Apple Inc.pdf`; con el borrado previo, `Apple Inc. 2026` y `Apple Inc. 2027` se pisan el PDF. Las notas del flujo son `.md`; si se quiere cerrar: `note.with_name(note.name + ".pdf")` cuando la extensión no es `.md`, o exigir `.md` (`output_name`).

## Para el cableado de `check-note` (no cuenta contra esta ronda)

`strip_comments` dice leer los comentarios «como `check-note`». Hoy no es verdad: `check-note` (`notecheck.py:196-200`) borra primero anclas, marcadores externos y marcadores sin renderizar, y luego busca comentarios. Dos entradas que pasan el `check-note` actual (comprobado con la CLI sobre Apple) y cuyo PDF imprime lo que él dio por invisible o por otra cosa:
- `<!-- oculto [externa, no verificada: https://x.com/a-->b] 55,5 M USD -->`: `check-note` sale 0 (el `-->` queda dentro del marcador externo, el comentario llega al final); el PDF imprime `55,5`.
- `Año 2023<!-- -->2024`: `check-note` ve dos años; el PDF imprime `20232024` (quitar el comentario junta los trozos).
Las dos se cierran cuando `check-note` llame a `strip_comments` sobre la nota cruda antes que a nada y tokenice el texto ya sin comentarios (la rama t11fix3 parece hacerlo: su `comment_spans` empareja sobre el texto crudo «como el maquetador»; no la he ejecutado). Conviene que el encargo del cableado traiga estas dos entradas como pruebas. Por cierto, la prueba `test_a_comment_ends_at_its_first_closing_mark...` fija que la cola de un comentario anidado se imprime: depende de que `check-note` lo rechace (`comment_nested` no está en este árbol).

## Respuestas a las preguntas del encargo

- **Invariante, el maquetador solo.** Con PDFs reales leídos con pymupdf: un comentario que cruza una tabla (con la cifra antes o después de la tabla), que cruza la frontera Resumen/Informe (cifra a un lado o al otro), que cruza dos tablas, y un `<!--` sin cerrar (en el resumen, en el informe, tras la última tabla, tras otro comentario cerrado, dentro de una valla): ninguna cifra llega al PDF; los sin cerrar dan `unclosed_comment`. Sobre d962b83, las mismas 10 entradas la imprimían. Pegar un comentario que forma un `<!--` nuevo al quitar el anterior (`<!<!-- c -->-- 55,5 -->`) también se rechaza, por efecto de la comprobación sobre el texto ya limpio; la afirmación «aplicarla dos veces da lo mismo» se cumple. Excepción: N1 (marcadores), y que se pierde la tabla en silencio (N3).
- **Borrado previo a la puerta:** no es seguro tal como está (N2); propuesta arriba.
- **Fetcher y `company`:** bien (punto 5). El fetcher funciona con una ruta de instalación con espacios, tilde, `#` y `%41` (se copió el paquete a una carpeta así: fuentes `ValorSans` incrustadas).
- **`write_bytes`:** bien (punto 2). Una prueba mía con un enlace en el nombre temporal viejo (`n.pdf.tmp`) deja la víctima intacta; con `os.replace` forzado a fallar no queda ningún `.tmp`.
- **`ok is True`:** bien (punto 4).
- **Imports perezosos en subproceso:** bien (punto 8).
- **Tiempo:** N4.

---

# Re-revisión ronda 2 (e49009c..11b3092)

Revisor: rr14b (re-revisión acotada). Árbol: `.worktrees/plan3-t14fix` en 11b3092, solo lectura. Las pruebas propias corrieron en una copia (`git archive HEAD`) bajo `/home/josemi/.cache/va-pt/rr14b/`, que se borra al terminar. Fecha: 2026-10-28.

(Borrador escrito pronto por si se corta la luz; se completa más abajo.)

## Avance 1: N2 (verificado con la CLI, `cli.main`, en la copia)

- PDF ajeno (pymupdf, palabras clave «informe»), con la nota sin comprobar y comprobada: `output_not_ours`, el fichero queda byte a byte igual, el veredicto se queda.
- Fichero corrupto con cabecera `%PDF` (sin xref ni páginas): `output_not_ours`, intacto; stdout es un solo JSON (pymupdf no escribe nada).
- Enlace simbólico a un PDF de valor: `output_not_ours`, el enlace y el destino se quedan. Enlace colgante: igual.
- Directorio con contenido: `output_not_ours`, intacto.
- La propia nota: `Z.pdf` enlace a `Z.md` y `W.pdf` enlace duro de `W.md`: `output_is_note`, la nota se queda. Nota `x.pdf` o `Y.PDF`: la salida es `x.pdf.pdf` / `Y.PDF.pdf`, la nota no se toca.
- Veredicto: ver hallazgos (el veredicto no tiene la misma guarda).

## Avance 2: N1, N3, N4, N5, N7 (borrador)

- **N1**: PDFs reales (`render_pdf` + pymupdf) con 19 variantes en el texto de la nota: `⟦T:` literal, `⟦**T**:`, `⟦*T*:`, `⟦T<!-- x -->:`, `⟧` suelto, dentro de comentario, de valla, de código en línea, de texto de enlace, de URL de enlace, de alt de imagen, de tabla, de HTML, tras barra invertida: todas `reserved_marker`. Las entidades (`&#x27E6;`, `&#10214;`, `&lbrack;`) y los corchetes de otros planos (U+FF3B, U+301A) no producen ancla: el texto del PDF solo tiene `S:summary:start/end` y `S:report:start`. Por la CLI con Apple completo, `⟦**T**:accounts_is:start⟧` da `reserved_marker`, exit 1. Resto: los valores de la corrida (`company`, `ticker`, `as_of`) no se miran: ver hallazgo M1.
- **N3**: por la CLI (nota de Apple con un comentario abierto antes de `accounts_is` y cerrado después, tras `render-note`): `check-note` sale 0, `render-pdf` sale 1 `table_in_comment`, y no queda el PDF viejo de valor. Un comentario normal entre tablas sigue imprimiéndose: 14 páginas, 18 tablas, «nota privada» no está en el PDF.
- **N4**: ver «Tiempo» más abajo.
- **N7**: por la CLI, `Apple Inc. 2026` y `Apple Inc. 2027` (sin extensión) dan `Apple Inc. 2026.pdf` y `Apple Inc. 2027.pdf`, distintos; reimprimir sustituye el suyo.

## Avance 3: hallazgos nuevos (verificados; borrador, sin numerar aún)

- **Veredicto del PDF sin guarda** (`cli.py`, `verdict.unlink(missing_ok=True)`): con un PDF de valor, un `Informe.pdfcheck.json` ajeno se borra; un enlace en su sitio se borra (el destino se salva); un directorio da `io` (`Errno 21`) con el PDF de valor ya borrado; sin PDF, un fichero con ese nombre también se borra. CONFIRMADO con la CLI.
- **`⟦…⟧` por la corrida**: `company`, `ticker` o `as_of` con `⟦T:t:start⟧` salen en el pie de cada página y `read_page_map` da `('T','t','start')` en la pág. 1. CONFIRMADO con `render_pdf`. Premisa irreal (nombre de SEC), arreglo de una línea.
- **`_is_note`, rama de mayúsculas, inalcanzable**: 300 000 nombres al azar, 0 casos en que `_pdf_of(n).name.casefold() == n.name.casefold()`; solo la prueba que llama a `_is_note` a pelo la ejerce.
- **Dos huecos reales de prueba en código nuevo** (mutantes míos en copia, sobreviven a `test_pdfreport.py`): `blanked.find("-->", a + 4)` por `a + 3` (entrada `Hola <!---> 55,5 M USD -->`: el original la oculta entera, como `check-note`; el mutante imprime `55,5 M USD -->`) y `"<!--" in "".join(outside)` por `outside[-1]` (entrada `Hola <!<!-- c -->-- 55,5 M USD -->`: el original da `unclosed_comment`; el mutante devuelve `Hola <!-- 55,5 M USD -->` y aplicarla otra vez da `Hola `, no idempotente). El generador de la prueba de equivalencia no tiene fichas que formen un `<!--` al quitar un comentario ni `<!--->`.
- **Preexistentes (7b273b3), no de la ronda, mismo tema que N4**: `HEADING` es cúbica en una cabecera con una racha larga de blancos (800 espacios 2,0 s; 1600, 22 s) y `TRAILING_HEADINGS` exponencial con cabeceras seguidas (20 cabeceras, un párrafo y una tabla ancha: 6,8 s por `build_html`; 24 pasarían de 100 s).
