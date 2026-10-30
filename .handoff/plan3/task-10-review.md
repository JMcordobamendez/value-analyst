# Revisión de la tarea 10 (`valor render-note`), Plan 3 de value-analyst

Revisado: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t10`, HEAD `19a45ab` (rango `ec725f4..19a45ab`).
Revisor: rev10. Todos los experimentos con mutaciones y pruebas ad hoc se hicieron en una copia en `/home/josemi/.cache/va-pt/rev10/copy` (borrada al final); el worktree queda con `git status` limpio.

## Veredictos

- **Cumplimiento de la tarea: CUMPLE.**
- **Calidad: CHANGES** (0 críticos, 2 importantes, 6 menores).

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| `pytest -q` con `VALOR_REQUIRE_GOLDEN=1` | 2557 passed (7 min 30 s), igual que el informe |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-10` | 9 KILLED (8 assertion, 1 error `KeyError`, el esperado), 0 SURVIVED/BROKEN |
| `anchors.py HEAD` | `rows 840 bad 0` |
| `git status` tras `mutate` | limpio |

Informe del implementador comprobado: todo lo que afirma es cierto. Además comparé byte a byte con el brief: `src/valor/notes.py`, `tests/test_notes.py` y `tests/test_note_cli.py` son idénticos a los bloques del brief; el bloque TOML está íntegro al final de `tools/mutations.toml`; los cambios de `cli.py` y `runfile.py` son los del brief. No hay desviaciones, y por eso el cumplimiento es CUMPLE: los hallazgos de abajo son huecos del diseño del brief o de sus pruebas, no incumplimientos.

## Cumplimiento (brief y spec)

- Spec (pasos 6 y 7, comando `render-note <note.md> <run.json>`, ancla invisible con línea y año, valor del motor con su marca): cumplido.
- Decisiones 1 a 6 del brief: ancla de comentario HTML en una línea, escritura en su sitio solo si cambia, todo o nada con `issues`, `{{valor-table:...}}`, `on_files=True` sin contexto (comprobado que no crea ni la carpeta de la base de datos), lectura con LF: todas implementadas.
- Comprobación extra con el mundo Apple real (940 cifras citables y las 18 tablas del `order`): todas las referencias se renderizan, el texto de cada ancla se relee con `ANCHOR` con el mismo id, ninguna lleva salto de línea ni `<!--`, y re-renderizar es idempotente. Los 18 marcadores de tabla se insertan y re-renderizar no cambia nada. Es decir, la sintaxis cubre los ids reales.
- Las 17 pruebas nuevas existen (10 + 7) y las 9 mutaciones del brief matan.

## Hallazgos

### Importantes

**I1. La detección de referencias mal escritas tiene agujeros: `render-note` sale con código 0 y deja el marcador literal en la nota.** CONFIRMADO (ejecutado con `render_note` sobre los stubs de `test_references`).
`src/valor/notes.py:236` (`ANY_PLACEHOLDER`) exige una `}` en la misma línea y un `valor` en minúsculas. Entradas que dan `OK` (sin issues, sin tocar el marcador):
- `ventas {{valor:line.revenue:2023 fueron altas` y `{{valor:line.revenue:2023` al final de línea (falta el cierre): se queda tal cual.
- `ventas {valor:line.revenue:2023} fueron` (una sola llave al abrir): se queda tal cual.
- `{{Valor:line.revenue:2023}}` y `{{VALOR:line.revenue:2023}}`: se quedan tal cual (el mensaje de `malformed_reference` dice «all in lower case», pero la mayúscula en `valor` no se avisa; la mayúscula en el id, `{{valor:Revenue:2023}}`, sí).
Escenario: el redactor (un LLM) se come una llave o escribe `Valor`; `render-note` informa de éxito con una referencia menos, la cifra del motor no entra en la nota y el texto `{{Valor:...}}` llega a la nota final. El único número del marcador es el año (`2023`), que la regla 5 de check-note deja pasar por patrón, así que check-note no tiene por qué verlo; lo pillaría la revisión visual del PDF, tarde. Rompe la promesa del brief («todos los errores a la vez», «anything that looks like one»).
Corrección propuesta: tras las pasadas, un barrido más ancho y sin distinguir mayúsculas, p. ej. `re.compile(r"\{\{|\}\}|\{\s*valor", re.I)` sobre `out` (fuera de las tablas del motor, que no llevan llaves) y cada resto, `malformed_reference`; o ampliar `ANY_PLACEHOLDER` a `(?i)\{\{?\s*valor[^}\n]*(?:\}\}?|$)`. Con pruebas para los cuatro casos de arriba.

**I2. Las pruebas no pasan por ningún id real de varios niveles ni con dígitos, y la sintaxis (`ID`, `TABLE_PLACEHOLDER`, año) queda sin fijar.** CONFIRMADO con mutantes a mano (`mut.py` en la copia; los 17 tests nuevos pasan con todos ellos):
- `ID` con un solo nivel de punto (`(?:\.[a-z0-9_]+)?`): SURVIVED. Con él, `avg.roce.last5`, `stability.roic.stdev` o `latest.quarter.revenue.current` darían `malformed_reference`.
- `ID` sin dígitos en la clase del primer o del segundo tramo (`last5`, `ev_...`): SURVIVED ambos.
- `TABLE_PLACEHOLDER` sin dígitos en el nombre: SURVIVED.
- Año `\d{4}` cambiado a `\d+`: SURVIVED (`{{valor:line.revenue:20233}}` dejaría de ser `malformed_reference`).
Los tests solo usan `line.revenue`, `market.per`, `revenue` y `summary_figures`. El código actual es correcto (lo comprobé con las 940 cifras reales), pero es justo el análisis que el usuario hace cada vez el que no está fijado: cualquier «apretado» de la expresión pasa la suite.
Corrección propuesta: una prueba parametrizada sobre todos los ids de `aapl_world.run["references"]` (renderizar `{{valor:id[:año]}}` y comprobar que `ANCHOR` lo relee con el mismo id) y otra sobre todos los nombres de `run["order"]`; más un caso con 5 dígitos de año en `test_notes.py`.

### Menores

**M1. Una apertura de ancla sin cierre se traga la prosa y las anclas siguientes de la línea.** CONFIRMADO.
`notes.py:232` (`(.*?)<!--/valor-->` no excluye otra apertura dentro). Entrada: `<!--valor:line.revenue@2022-->abc y <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> fin` sale como `<!--valor:line.revenue@2022-->100,0 M USD ✓<!--/valor--> fin`, contada como `refreshed=1`: se pierden «abc y » y la ancla de 2023 sin aviso. Solo ocurre con una ancla ya dañada a mano, pero es pérdida silenciosa de texto del usuario. Corrección: cuerpo `((?:(?!<!--valor:).)*?)` y avisar (`malformed_reference`) de una apertura `<!--valor:` que quede sin cierre.

**M2. Los saltos CRLF solo se normalizan cuando algo cambia.** CONFIRMADO.
`cli.py` (`cmd_render_note`) compara `rendered.text != text` con el texto ya pasado por `.replace("\r\n", "\n")`. Una nota con anclas frescas guardada con CRLF no se reescribe y sigue con CRLF en disco (probado: `before == after` y `b"\r\n"` presente). La decisión 6 del brief promete «se escribe con `\n`» y «un solo formato evita que una comparación byte a byte falle»; la prueba solo cubre el caso en que además hay algo que cambiar. Arrastra una consecuencia para las tareas 11 y 12: el hash de la nota (`check-pdf`) tiene que calcularse siempre sobre el texto normalizado con `_read_text`, no sobre los bytes del fichero. Corrección: escribir si los bytes leídos difieren de `rendered.text.encode()`, o fijar la regla del hash en las tareas 11/12.

**M3. Huecos de prueba en lo nuevo del CLI y de `write_text` (mutantes a mano que sobreviven).** CONFIRMADO.
- Quitar la rama `except UnicodeDecodeError` de `_read_text`: SURVIVED. Una nota en UTF-16 (el «Unicode» del Bloc de notas) o cp1252 daría `internal` en vez de `io`; la salida real hoy es correcta (`io`, «is not UTF-8 text»), pero nada la fija.
- `ANY_PLACEHOLDER` con `\}\}` obligatorio (sin el `?`): SURVIVED, `{{valor:x}` con una sola llave de cierre no está fijado.
- `write_text` no atómica (escribir directo sobre `path`, sin `.tmp` ni `os.replace`): SURVIVED. Es la primera función que reescribe un fichero del usuario y su promesa («whole or not at all») no la prueba nadie (tampoco `write_json` antes).
- Escribir la nota con `rstrip("\n")`: SURVIVED. La prueba 1 del CLI solo busca subcadenas; no compara la nota entera.
- `newline=""` (sin él, en Windows el `\n` se convertiría en `\r\n`): equivalente en Linux, no se puede fijar sin simular la plataforma; solo se anota.
Además `test_rendering_twice_writes_nothing_the_second_time` se apoya en `st_mtime_ns`; es válida (mata el mutante), pero un `monkeypatch` de `write_text` que falle sería más sólido que depender de la resolución del reloj del sistema de ficheros.

**M4. Los marcadores de tabla no se validan: duplicados y marcador en mitad de párrafo.** CONFIRMADO.
`{{valor-table:summary_figures}}` dos veces, o un marcador junto a la misma tabla ya pegada, da la tabla duplicada con las mismas anclas (`tables_inserted` repite el nombre) y exit 0; `Texto {{valor-table:x}} más` mete el bloque multilínea dentro del párrafo. `check-pdf` busca las tablas por su ancla, así que dos bloques iguales son ambiguos. Corrección: exigir el marcador solo en su línea y rechazar un nombre repetido o ya presente (`duplicate_table`).

**M5. `write_text` sobre un fichero del usuario: detalles de sistema de ficheros.** CONFIRMADO (cada uno con una prueba en la copia).
`os.replace` sustituye un enlace simbólico por un fichero normal (el destino real queda desactualizado), pierde los permisos (0600 pasa a 0644), reescribe un fichero de solo lectura y consume un `<nota>.tmp` previo si lo hubiera. Poco probable en la bóveda, pero es el único comando que modifica en su sitio una nota. Corrección: `path.resolve()` antes de escribir y `shutil.copymode(path, tmp)`.

**M6. Límites del CLI: `load_config` sigue ejecutándose y la corrida mal formada da `internal`.** CONFIRMADO.
- Con `on_files` el comando no necesita configuración, pero `main` llama a `load_config(env)` antes: `VALOR_OFFLINE=maybe` o una clave de Alpha Vantage mal formada hacen fallar `render-note` con `config`, y lee `~/.config/valor/config.toml`. Cumple la letra del brief (ni almacén ni User-Agent) pero no su espíritu. Corrección: para `on_files` saltarse `load_config` y solo sembrar `secrets`/`tokens` desde el entorno.
- Un fichero de corrida con `format` correcto pero sin `references`/`tables`/`order` da `{"error": "internal", "message": "'references'"}` en vez de `run_file` (`load_run`, tarea 9, solo valida `format`). Corrección: en `load_run`, comprobar las claves que usan los comandos de notas.

## Descartado tras intentar refutarlo

- Fuga de secretos: los `issues` de `render_failed` salen por `**extra` sin `redact`, pero solo llevan texto de la propia nota (`{{valor...}}`) y mensajes del motor, no configuración. Sin fuga encontrada; no lo cuento como hallazgo.
- Líneas de los issues: se calculan sobre el texto original (las pasadas previas no cambian el número de líneas y la de tablas va la última); la prueba de la tabla insertada lo fija y el mutante `+1` muere.
- Destrucción de la nota ante un fallo: con una referencia mala el fichero queda intacto (prueba del CLI + comprobado que `load_run` va antes de leer y que ningún camino de error escribe). Pasar los argumentos en orden cambiado (corrida como nota) falla en `load_run` sin escribir.
- BOM UTF-8: se conserva byte a byte (probado).
- `TABLE_BLOCK` está definido pero no se usa ni se prueba en esta tarea (lo consume la tarea 11); conviene revisarlo allí.

## Notas de proceso

- La suite completa tarda 7 min 30 s; el límite de 600 s del comando queda justo. No es un fallo de la tarea.
- Temp root `/home/josemi/.cache/va-pt/rev10` borrado al terminar.

---

# Re-revisión ronda 1

Revisado: worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t10fix`, HEAD `f099ab8` (rango `d05a268..f099ab8`). Revisor: rerev10. Los experimentos (mutantes a mano, pruebas ad hoc, `mutate`) se hicieron en copias de `git archive` en `/home/josemi/.cache/va-pt/rerev10` (borrada al final); el worktree queda con `git status` limpio.

## Veredictos

- **Cumplimiento de las correcciones de la ronda 1: CUMPLE.** I1, I2, M1, M3, M4, M5 y M6 están corregidos; M2 sigue aparcado, sin tocar, como se acordó.
- **Calidad: APPROVED con 2 hallazgos menores nuevos y unas notas** (0 críticos, 0 importantes, 2 menores, 1 nota de huecos de prueba).

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| `pytest -q` con `VALOR_REQUIRE_GOLDEN=1` (en el worktree) | 2725 passed (12 min 44 s, con mi carga concurrente), igual que el informe |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-10` (en una copia idéntica de HEAD con `--root`; `src/` y `tools/mutations.toml` comparados con el worktree) | 36 KILLED (31 assertion, 5 error), 0 SURVIVED/BROKEN. Los 5 `error` son el `KeyError` esperado y las 4 filas de forma de ids/tabla, que matan con `RenderError` dentro de la prueba (el mutante rechaza un id válido): son kills legítimos |
| `anchors.py HEAD` | `rows 922 bad 0` |
| `git status` del worktree | limpio |
| Las pruebas nuevas contra el `src/` viejo (`d05a268`) | 29 fallan (todas las de cercanías, anclas, tablas, enlace simbólico, config, claves de la corrida); las que pasan sobre el código viejo son las que fijan formas ya correctas y matan mutantes (ids, año, UTF-16, escritura atómica, texto exacto) |

## Estado por hallazgo

| Hallazgo | Estado | Comprobación |
|---|---|---|
| I1 referencias mal escritas | **FIXED** | Reproducidos los cuatro grupos originales (sin cierre con prosa detrás, sin cierre a final de línea, una sola llave al abrir, `Valor`/`VALOR`): los cuatro dan `malformed_reference`, salida 1 y la nota byte a byte intacta (por la CLI). Además 40 variantes más, ver abajo: todas dan error salvo las dos de N2 y unas pocas imposibles de razonar (llaves de ancho completo, `[[valor:...]]`) |
| I2 sintaxis de ids/tablas/año sin fijar | **FIXED** | Las cuatro filas de mutación del revisor (id de un nivel, sin dígitos en primer/segundo tramo, tabla sin dígitos, año `\d+`) matan. Comprobado además con el mundo Apple real: 940 cifras citables y las 18 tablas del `order` en una sola nota, se renderizan, re-renderizar da el mismo texto, por la CLI también y sin crear la carpeta de datos; ninguna tabla del motor lleva llaves ni anclas, así que el barrido nunca da falsos positivos sobre una tabla ya pegada |
| M1 apertura de ancla sin cierre | **FIXED** | La entrada original (`<!--valor:...@2022-->abc y <!--valor:...@2023-->120,0 M USD ✓<!--/valor--> fin`) da un solo `malformed_reference` en la apertura rota y no se traga nada. También: cierre sin apertura, anclas anidadas, apertura sin `-->`, cierre truncado, cierre en otra línea |
| M3 huecos de prueba | **FIXED** | Los cuatro mutantes a mano del revisor ya mueren: sin `except UnicodeDecodeError` (fila + prueba UTF-16), `}` final obligatoria (prueba de la cita exacta), `write_text` no atómica (fila + prueba con `os.replace` que falla), `rstrip("\n")` (prueba de texto exacto). Se añadió también una prueba con `monkeypatch` de `write_text` que sustituye a la dependencia del reloj |
| M4 marcadores de tabla | **FIXED** | Marcador repetido, marcador con la tabla ya pegada, tabla pegada dos veces sin marcador: `duplicate_table` en la línea del segundo. Marcador con texto antes o después, en cita (`>`) o lista (`-`): `table_not_alone`. Marcador solo en la primera/última línea sin salto final: acepta. Re-renderizar una nota ya renderizada no da duplicado |
| M5 `write_text` | **FIXED** | Enlace simbólico: se escribe donde apunta y el enlace sigue siéndolo; el modo 0600 se conserva (pruebas + filas). Quedan sin tocar tres detalles que mi corrección propuesta tampoco cubría, ver N3 |
| M6 límites del CLI | **FIXED** | (a) Con `HOME` apuntando a un directorio con un `config.toml` de TOML inválido (mío, de pruebas) y `VALOR_OFFLINE=maybe`: `render-note` y `check-note` terminan en 0; `status` (control) da `config`. Con `HOME` en un directorio vacío no se crea nada de `valor` (ni `.config` ni `.local/share/valor`). (b) Corrida sin `references`, `tables` o `order`: `run_file` con la clave nombrada, nota intacta, en los dos comandos. Matiz en N3: la clave presente pero `null` sigue dando `internal` |
| M2 CRLF | sin tocar (aparcado) | Sin cambios |

### Variantes de cercanías que probé más allá de los ejemplos de la revisión

Todas con `render_note` sobre los stubs, entre dos líneas normales. Dan `malformed_reference` en su línea: `{{valor: line.revenue:2023}}`, `{{valor:line.revenue: 2023}}`, `{{valor:line.revenue:2023 }}`, `{{valor line.revenue 2023}}`, `{{valor;...}}`, `{{valor:LINE.revenue:2023}}`, `{{valor:line.revenue:2023} b}`, `{ {valor:...}}`, salto de línea tras `{{`, `{{` con espacio duro o espacio de ancho cero, `\{\{valor:...\}\}`, `{{valores:...}}`, `{{valor.line.revenue.2023}}`, `}}` suelto, `{{ valor-table:x }}`, `{{valor-table:x }}`; cercanías de ancla (`<!--Valor:...-->`, `<!--valor:...@2023 120` sin `-->`, cierre `<!-/valor-->`, cierre en otra línea, anclas anidadas). Año de ancho completo (`２０２３`) da `year_not_available` (error, no silencio). Pasan en silencio sin ser un fallo del objetivo de I1: `[[valor:...]]`, llaves de ancho completo y `<!-- valor:...@2023 -->...<!-- /valor -->` (con espacios; `check-note` ve el número sin dueño). Las dos que sí son un hallazgo están en N2.

## Hallazgos nuevos

### Menores

**N1. `load_run` más estricto cambia el comportamiento de `_guard_run_path` y `snapshots_of`.** CONFIRMADO (ejecutado en `d05a268` y en `f099ab8`).
`src/valor/runfile.py:93-96` (`load_run` exige `NOTE_KEYS`) lo comparten `cli.py:_guard_run_path` (línea 679) y `runfile.snapshots_of` (línea 104), que tratan cualquier `RunFileError` como «no es una corrida, escríbela de cero» y «no hay snapshots». Escenario: un fichero de corrida reconocible (`format` bueno, `company_id` de otra empresa, con `snapshots`) al que le falta `order`, `tables` o `references` (editado a mano o dañado) y `report-tables AAPL --run <ese fichero>`. Antes: `run_of_another_company`, el fichero queda como estaba. Ahora: lo sobrescribe y los snapshots registrados pasan a `[]` (con el docstring de `snapshots_of`: «what was stored is not the engine's to forget»). Es la contrapartida de la corrección de M6, y solo ocurre con un fichero dañado (los que escribe `build_run` llevan siempre las tres claves), por eso menor.
Corrección propuesta: `load_run(path, keys=NOTE_KEYS)` con `keys=()` en `_guard_run_path` y `snapshots_of` (o validar las claves en una función aparte que llamen solo `render-note`, `check-note` y `snapshot`), con una prueba de «corrida de otra empresa sin `order` sigue protegida».

**N2. Una llave de más pegada a una referencia válida se acepta y deja la llave en la nota.** CONFIRMADO (`render_note` sobre los stubs).
`src/valor/notes.py:137-138`, `REFERENCE` sin comprobar el contorno. `{{valor:line.revenue:2023}}}` sale `OK` con `...<!--/valor-->}`, y `{{{valor:line.revenue:2023}}` sale `OK` con `{<!--valor:...`. La cifra del motor sí entra (no es el fallo de I1), pero queda una llave suelta en la nota, visible en el PDF; el barrido `STRAY` no la ve porque la pasada de `REFERENCE` ya consumió el par `{{...}}` y una llave sola no está en `STRAY`. Es inconsistente con `{{valor-table:x}}}`, que sí se avisa (la pasada de tablas va después del barrido). Corrección: `(?<!\{)` delante y `(?!\})` detrás en `REFERENCE` (así la cercanía llega a `STRAY` y se avisa con el texto completo), con dos casos más en la prueba parametrizada de cercanías.

### Notas (no son fallos)

**N3. Huecos que quedan en las pruebas y detalles menores de `write_text`.** CONFIRMADO con mutantes a mano (17 mutantes míos sobre el código nuevo; 11 muertos y 6 sobreviven, uno de ellos, escanear `text` en vez de `out`, prácticamente equivalente).
- Sobreviven: quitar `re.M` de `STRAY` y quitar la rama `|$` de las anclas (una apertura `<!--valor:...@2023 120` truncada, sin `-->`: hoy se avisa, nada lo fija); quitar `\s*` de la alternativa de llave simple (`{ valor:...}`); exigir `}` en esa misma alternativa (`{valor:x` sin cierre ni segunda llave); el texto de `_MALFORMED_ANCHOR` (ninguna prueba lo lee). Ninguno cambia el resultado para los casos de la revisión; solo cierran cercanías menos probables.
- `write_text` (`runfile.py:68-75`): el `.tmp` se crea con el modo por defecto y `copymode` va después de escribir, así que durante unos milisegundos una nota 0600 tiene su contenido nuevo legible en `<nota>.tmp`; conviene `copymode` antes de escribir (o `os.open` con el modo). Siguen igual un `.tmp` previo (se consume) y un fichero de solo lectura (se reescribe): eran parte de M5 pero no de la corrección propuesta.
- `load_run` solo comprueba la presencia: `"references": null` o `"tables": null` en un fichero de corrida dan `internal` (`argument of type 'NoneType' is not a container...`), nota intacta y salida 1. Corrida a mano, improbable.
- `table_not_alone` rechaza un espacio o tabulador tras el marcador (`{{valor-table:x}}  `), invisible al usuario, y su mensaje solo habla de «alone on its line, between blank lines»; mencionar el espacio final ahorraría una vuelta. Y `{{`/`}}` en cualquier sitio de la nota (LaTeX, JSON, una cita con plantillas) bloquean el render sin forma de escapar: es consecuencia de la propuesta de la revisión y no hay LaTeX en la spec, solo se anota.

## Integración con las tareas siguientes

Comprobado que la corrección no rompe a quien la consuma: el parche `git diff d05a268 f099ab8 -- src tests` se aplica limpio sobre la punta de la tarea 13 (`69c90f4`) y 198 pruebas de notas pasan (`test_check_cli`, `test_cite_check`, `test_make_trap_pdfs`, `test_note_cli`, `test_notecheck`, `test_notes`, `test_references`, `test_run_cli`, `test_snapshot_cli`, `test_snapshots`). El `cmd_check_note` de la tarea 13 tampoco usa `config`, así que `no_config=True` es válido allí. La fila de mutación antigua de `on_files` pasó a `no_config`; la rama `on_files` (hoy solo `snapshot`) la sigue matando `test_snapshot_cli` (mutante `if False:` KILLED, comprobado).
