# Tarea 12: `valor snapshot` — informe

Estado: DONE. Commit: ver `git log` de la rama plan3-t12 (sobre ab01217).

- Pruebas del brief copiadas tal cual (`tests/test_snapshots.py`, `tests/test_snapshot_cli.py`); rojo confirmado (ModuleNotFoundError al recoger), luego verde (65 con test_config).
- Implementado `src/valor/snapshots.py`, `Config.snapshots_dir`, `cmd_snapshot` y parser (on_files), `pymupdf` pasa a dependencias, 11 filas de mutación p3-12.
- Mutación: 11 KILLED (8 por aserción, 3 por error). Suite completa: 2684 passed. ruff limpio. anchors: 884 filas, 0 malas. git limpio tras mutate.

Desviaciones / notas:
- El brief ordena `pip install -e ".[dev]"`: ejecutado en el worktree, repuntó el venv compartido a este worktree; lo restauré con `pip install --no-deps -e .` desde el repo principal (verificado: `valor.__file__` apunta a main/src). pymupdf ya estaba instalado. Quien reinstale tras fusionar debe hacerlo desde main.
- El árbol coincidía con lo que el brief esperaba del cli.py (on_files, load_run, write_json); sin otras desviaciones.

## Ronda 1 (arreglos tras la revisión)

Worktree `.worktrees/plan3-t12fix` (rama `feat/plan3-t12fix`, sobre `e1a1b37`). TDD: pruebas primero, vistas fallar (21 unitarias y 9 de CLI en rojo por el motivo esperado; las que cubren mutantes a mano pasaban contra el código actual, como corresponde a un hueco de pruebas, y se comprobaron con las filas de mutación).

### Qué se hizo
- **I-1 (actualización perdida).** `cmd_snapshot` sigue leyendo la corrida al principio (para fallar antes de descargar) y vuelve a leerla justo antes de registrar: `write_json(run_path, register(load_run(run_path), entry))`. Prueba con un fetcher falso que modifica el fichero de corrida dentro de `get`: sobreviven las dos entradas.
- **I-2 (binario aceptado).** Sin BOM, con un NUL en los primeros 8 KB y que no sea PDF: `snapshot_unreadable` ("binary content"). Pruebas con cabecera PNG, un zip incompresible y un PDF con basura (con NUL) delante de `%PDF-`; y dos de control: un html UTF-16 con BOM sigue pasando y un NUL pasado el KB 8 no lo convierte en binario.
- **Re-registro (M-1).** `register` conserva `published` cuando el nuevo no lo trae y recalcula `stale` con el día del nuevo fetch. Dos URL con los mismos bytes: una sola entrada, `url` es la primera registrada y la entrada gana `urls` (lista de todas, sin duplicados). `store` rellena `urls=[url]`.
- **URL (M-2).** `check_url` rechaza userinfo (`snapshot_url`, sin eco de la contraseña), oculta con `RedactingFilter`'s `_QUERY_SECRET` (el de `http.py`) el valor de los parámetros `*key`/`*token` (`api_key=<redacted>`) y devuelve esa URL, que es la que se descarga, se guarda y se imprime; `http://[bad` y `https://e.com:abc/x` (puerto no numérico o >65535) dan `usage`, no `internal`.
- **Corrida mal formada y fecha (M-4).** Nuevo `entries_of(run)`: sin lista `snapshots` o con una entrada sin `id` string, `RunFileError` (código `run_file`); se llama al principio (antes de descargar) y dentro de `register`. `--published` posterior al día del fetch: `usage`, y no se escribe nada (la comprobación está al principio de `store`). El mismo día vale.
- **M-6.** `store` hace `.resolve()` de la carpeta: `text_path` absoluto aunque `VALOR_DATA_DIR` sea relativo.
- **Mutantes a mano (M-5).** Pruebas nuevas: `max_age_days=0` (fetcher falso que lo registra), `text_sha256 == sha256(text.txt)`, 199/200 caracteres, 150 páginas de un carácter, PDF con blancos delante, PDF cifrado (mensaje exacto `the PDF is encrypted`), `DocumentTooLarge` (monkeypatch del límite, `snapshot_not_storable` + "too large"), normalización del texto del PDF (pymupdf no trae ninguna fuente que dibuje comillas curvas, así que se prueba con un doble de `pymupdf.open` que devuelve texto con comillas, tabuladores, nbsp, líneas en blanco y `\r`).

### Pruebas añadidas
33 en `tests/test_snapshots.py` (21 funciones nuevas, varias parametrizadas) y 10 funciones en `tests/test_snapshot_cli.py`. Total del fichero: 53 + 19.

### Mutación `p3-12`
37 filas (las 12 de la tarea con 2 re-ancladas porque el código cambió: `kept = list(entries)` y `run = {"snapshots": []}` seguido de `entries_of(run)`, más 25 nuevas: las 8 de los mutantes a mano del revisor, y las de I-1, I-2, re-registro, urls, userinfo, redacción, puerto, fecha futura, entrada sin id, sin lista y `resolve`). Todas KILLED (30 por aserción, 7 por error). Una primera pasada dejó SURVIVED `needs_pass`: la prueba comprobaba `match="encrypted"` y el mensaje genérico de pymupdf también lo contiene; ahora exige el mensaje exacto.

### Puerta
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 2804 passed (605 s). Tras ella solo se cambiaron dos líneas largas (E501) y se re-ejecutaron los dos ficheros de la tarea: 72 passed.
- `ruff check -q .`: limpio.
- `anchors.py HEAD`: 944 filas, 0 malas.
- `git status` limpio tras `mutate`; temp `t12fix` borrado.

### Decisiones y dudas
1. **La URL con clave se descarga redactada.** El brief del arreglo decía que `check_url` redacta antes de guardar o imprimir; la forma más simple y sin fugas (mensajes de error de httpx incluidos) es que esa misma URL sea la que se pide. Consecuencia: una página que exige la clave en la URL no se puede snapshotear (devuelve el 401/403 del sitio o una página sin texto). Me parece aceptable para una fuente que se cita en una nota.
2. **`:abc` suelto** es una URL sin esquema: sigue siendo `snapshot_url` (el caso de prueba que da `usage` es `https://e.com:abc/x`, que era el del revisor).
3. **check-note y `urls`.** `notecheck.py` solo mira `url` (`stored = {s.get("url") ...}`). Una página registrada con dos direcciones solo reconoce la primera como URL registrada. No lo he tocado (el fichero está en el arreglo de la tarea 11); conviene que ese arreglo use también `urls`.
4. Un `\x00` pasado el KB 8 de una página UTF-8 no la hace binaria (límite de la regla del revisor, "primeros 8 KB").
5. `import` de `_QUERY_SECRET` (nombre privado) desde `valor.http`: se reutiliza tal cual, como pedía el encargo; si se quiere público, renombrarlo es un cambio aparte.
6. No se ha tocado lo aparcado (hosts LAN/localhost, heurística de 200 caracteres, `ID_PATTERN`).

## Ronda 2 (N-1 a N-6 de la re-revisión)

Worktree `.worktrees/plan3-t12fix2` (rama `feat/plan3-t12fix2`, sobre `7b273b3` = afade01 + tarea 14). TDD: pruebas primero (34 en rojo por el motivo esperado; las de N-6 pasaban contra el código y se verifican con filas de mutación).

- **N-1.** `cmd_snapshot` imprime la entrada tal como queda registrada tras la mezcla (`next(s for s in registered["snapshots"] if s["id"] == entry["id"])`). Prueba: segundo `snapshot` con otra URL y sin `--published`; la salida (sin `run`) es igual a la entrada del fichero (con `published`, `stale` y `urls` fusionados).
- **N-2.** El error de `snapshot_url` ya no repite la URL ("the URL is not an http(s) URL with a host"). Pruebas unitarias y de CLI con `SUPERSECRET`/`pa55w0rd`.
- **N-3.** `check_url` da `usage` ante espacios, saltos, tabuladores y caracteres de control (y DEL), sin repetir la URL. `_httpx_transport` recoge además `httpx.InvalidURL` como `FetchError` (prueba directa).
- **N-4.** Una sola regla compartida, `valor.http.redact_url_secrets` (sustituye a `_QUERY_SECRET`, que desaparece): decodifica el porcentaje del nombre (`api_ke%79`, `%6Bey`, `next%3Fkey%3D`), exige el nombre entero (normalizado sin `_ . -`) y oculta `key, apikey, accesskey, secretkey, token, accesstoken, authtoken, idtoken, refreshtoken, securitytoken, sessiontoken, tokenid, password, passwd, pwd, secret, clientsecret, sig, signature, auth, authorization` y los que acaban en `apikey, accesstoken, securitytoken, authtoken, secret, password, signature` (`x-api-key`, `X-Amz-Signature`). No oculta `sortkey`, `pageToken`, `monkey`, `keyword`, `tokenizer`, `author`, `signal`. El filtro de logs (`RedactingFilter`) usa la misma función, así que ya no hay dos reglas; se probó con las pruebas viejas de `test_http.py` (`apikey=<redacted>`), que siguen verdes. Consecuencia consciente: el filtro de logs ya no oculta, p. ej., `monkey=`/`sortkey=` (antes sí, por casar "key" en cualquier sitio); y reconoce más nombres. Las 5 filas de mutación `p3-2` que anclaban en la expresión vieja se re-anclaron conservando su intención (12/12 `p3-2` KILLED).
- **N-5.** `snapshots.locked(run_path)`: `flock` exclusivo sobre `<run>.lock` (p. ej. `x.json` -> `x.lock`) alrededor de releer + registrar + escribir. `_write_bytes` usa un temporal único (`<nombre>.<pid>.<uuid8>.tmp`) y lo borra si falla. Prueba determinista: se retiene el cerrojo desde la prueba y se comprueba que el comando espera (hilo vivo, fichero intacto) y registra al soltarlo. **Prueba de estrés: 24 procesos `valor snapshot` reales en paralelo sobre la misma corrida, 4 rondas: 96 entradas pedidas, 0 perdidas, 96/96 con rc 0** (afade01 perdió 3 de 96 según la re-revisión).
- **N-6.** Tres direcciones para los mismos bytes (mata `before = [old.get("url")]`) y NUL en los bytes 5000, 8191 y 8192 (mata `raw[:4096]` y `raw[:8191]`).

### Mutación y puerta
- `p3-12`: 53 filas, todas KILLED (45 por aserción, 8 por error). 16 nuevas (las de N-1 a N-6, más las de la regla compartida: nombres exactos, sufijos, decodificación, parte tras `%3F`, valor vacío, solapado) y 2 re-ancladas (`return redact_url_secrets(url)`, `registered = register(load_run(run_path), entry)`); 4 filas de `p3-2` re-ancladas.
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 2911 passed (673 s). `ruff check -q .`: limpio. Anclas: 0 malas (comprobado contra el árbol de trabajo y de nuevo tras el commit).

### Dudas
1. El filtro de logs cambia de comportamiento (ver N-4): más estricto con el nombre entero. Es lo que pedía la ronda ("ver si debe compartir el comparador").
2. La URL con `<redacted>` sigue sin ser verificable por URL (aviso para la skill del Plan 4, ya anotado en la re-revisión).
3. `fcntl.flock` solo existe en Linux/macOS; el proyecto corre en WSL.
4. `notecheck.py` sigue leyendo solo `url` (lo trata el arreglo de la tarea 11/13).

# Ronda 3

Arreglos de I-1 y M-1 a M-6 (salvo lo anotado) en `http.py`, `snapshots.py`, tests y `tools/mutations.toml`. No he tocado `cli.py`.

- I-1: suelo restaurado. Un nombre (decodificado, en minúsculas, sin `_ . -`) es secreto si acaba en `key` o `token`, o está en la lista cerrada (`password`, `passwd`, `pwd`, `secret`, `clientsecret`, `sig`, `signature`, `auth`, `authorization`, `tokenid`) o acaba en `secret`, `password`, `signature`. `BENIGN_PARAMETERS` (sortkey, monkey, pagetoken, nextpagetoken, continuationtoken, cursortoken; comentada) solo se aplica en `check_url` (`allow=`); `RedactingFilter` no tiene excepciones. Prueba parametrizada con los 12 nombres del revisor más `apikey`, para ambos caminos. Docstring del filtro actualizada.
- M-1: `_PARAM_NAME` con lookbehind `(?<![A-Za-z0-9_.\-%])`; prueba de 20.000 caracteres sin `=` (< 2 s; antes ~45 s).
- M-3: `check_url` rechaza sustitutas sueltas con `usage` y mensaje fijo. M-2 (de paso): el mensaje de puerto mal formado ya no repite el texto de `urlsplit`.
- M-4: `lock_path()` usa `run_path.resolve()`; `fcntl` se importa dentro de `locked`; el `.lock` junto a la nota queda y está documentado.
- M-5: pruebas deterministas (LOCK_SH retenido, entrada añadida mientras espera, comprobación con `LOCK_NB` de que `write_json` corre con el cerrojo, `os.replace` que falla y `iterdir()` vacío, enlace simbólico). 11 filas nuevas `p3-12`, todas KILLED; 3 filas antiguas reancladas (p3-2 x2, `check_url`).
- M-6: sin tocar: `mkstemp` en `_write_bytes` (rompería la fila del nombre del temporal; riesgo práctico nulo) y la URL con salto de línea final (elección razonable).
- Pendiente para `cli.py`: nada necesario. Sigue pendiente (no arreglado) que `report-tables --run` escriba la corrida sin cerrojo (M-4, tercer punto), que está en `cli.py`.

Puerta: suite 2971 passed; ruff limpio; `mutate --task p3-12`: 63 KILLED (55 aserción, 8 error) y una fila que sobrevivió (`re.split(...)[-1]` → `decoded`) hasta añadir un caso `sig` codificado, que ahora la mata (verificada con un fichero de una fila); `--task p3-2`: 12 KILLED; anchors 0 malas; `git status` limpio.

# Ronda 4

Worktree `.worktrees/plan3-t12fix3`, commit `051b205` sobre `692a134`. Arreglo de I-1, I-2 y M-1 de la re-revisión de la ronda 3. Solo `src/valor/http.py`, tests y `tools/mutations.toml`; `cli.py` y `snapshots.py` sin tocar.

## Qué he hecho

- `redact_url_secrets` reescrita. Ya no hay `_PARAM_NAME` ni lookbehind:
  - **Nombres**: rachas de caracteres de nombre (`[A-Za-z0-9_.-]` o `%XX` válido) con `finditer`; un `%` suelto o mal formado corta la racha (I-2). Cada racha se parte por cada `%3D` que contiene, y la parte final cuenta si la racha va seguida de `=` (I-1, el prototipo del revisor). `_is_secret_name` no cambia: suelo `key`/`token`, lista cerrada y terminaciones; excepciones benignas solo con `allow` (`check_url`).
  - **Varias lecturas**: la regla se aplica al texto tal cual y a hasta `_DECODINGS = 4` decodificaciones sucesivas (cada `%XX` pasa a un carácter, con un mapa de cada carácter a su tramo en el texto original). Lo que oculta cualquier lectura se oculta en el texto original (los tramos se unen). Se para antes si no quedan escapes.
  - **Si queda algo por decodificar** tras la cuarta pasada, se oculta todo desde el primer escape que queda hasta el final («en la duda, se oculta»). Hace falta un `=` codificado cinco veces para llegar ahí.
  - **Fin del valor**: el mismo que la regla original (`& espacio " '`) en todas las lecturas. Lo que acaba en `%26` en una lectura acaba en `&` en la siguiente.
  - **Lineal**: el fin del valor se busca una vez por valor, no una por nombre (`end_found`). A 800.000 caracteres y 9 formas, multiplicar el tamaño por 8 multiplica el tiempo de CPU entre 7,6 y 9,5.
- Docstring de `RedactingFilter` actualizada («however many times»).

## Pruebas añadidas (todas vistas en rojo antes del arreglo)

- `tests/secret_urls.py` (nuevo módulo de apoyo): los 7 ejemplos de I-1, los 10 de I-2 (más el del fragmento `#a=%zzaccess_token=`) y 3 de doble y triple codificación. Se usan en tres sitios:
  - el filtro de logs (`test_http.py`);
  - `check_url` (`test_snapshots.py`);
  - `valor snapshot` de punta a punta en `test_snapshot_cli.py`, con un `CachedFetcher` real, transporte falso y en línea. Comprueba que la URL pedida, stdout, el fichero de corrida y los `meta.json` de la caché no llevan `SUPERSECRET`.
- Salidas exactas: anidadas, doble y triple codificación, la vuelta atrás en `%zz`/`%%` y un caso benigno de cuatro niveles que no cambia. Un `=` codificado demasiadas veces oculta el resto del texto.
- **Fuzz diferencial** contra `(?i)(key|token)(=|%3d)[^&\s"']+`: 4.000 casos con la semilla fija `20261024`, sobre `redact_url_secrets` y sobre el filtro. A mano, fuera de la suite: 300.000 casos y 0 regresiones.
- **Fuzz estructurado**: nombre secreto, a veces con letras codificadas una o dos veces; delimitador `=`, `%3D`, `%253D` o `%25253D`; valor a veces codificado; sufijos; envoltura `quote` entera 0 a 2 veces; prefijos con `%` suelto o mal formado. Son 3.000 casos con la semilla `4242`, con y sin `allow`. Afirma que el secreto no aparece ni en la salida ni en ninguna de sus 8 decodificaciones. A mano: 120.000 casos con hasta 3 envolturas y 0 fugas.
- M-1: `authorization`, `pwd`, `passwd`, `app_secret`, `db_password`, `AppSecret`, `x-db-password`; y el valor oculto acaba en espacio, comilla doble, comilla simple y tabulador.
- Linealidad: 12 formas de 20.000 caracteres con un límite de 2 s, y una prueba determinista de que el fin del valor se busca una sola vez con 5.000 `key=` seguidos.

## Mutación

- Re-anclé 4 filas, conservando su intención:
  - p3-2 «%3D»: `_ENCODED_EQUALS` pasa a `(?!)`;
  - «garbles»: el `if` de fusión de tramos;
  - «empty value»: `if end_found > after:` pasa a `if True:`;
  - «quadratic»: la del lookbehind pasa a `if end_found < after:` → `if True:`.
- 15 filas nuevas `p3-12`: las de M-1 (sin `authorization`, `pwd` o `passwd`, sin las terminaciones `secret` o `password`, `_VALUE_END` sin comillas o sin `\s`) y las del código nuevo (`_DECODINGS = 3`, sin el respaldo, sin las lecturas decodificadas, los mapas de inicio y fin, `_NAME_RUN` sin `%XX`, la fusión sin `max`, la segunda `%3D`).
- En la primera pasada sobrevivieron 4 (`unquote`, `re.split(...)[-1]`, `ends[m.end()-1]`, `max`). Las mato con 4 salidas exactas nuevas, comprobadas una a una antes de la pasada final.

## Puerta

- Suite (`VALOR_REQUIRE_GOLDEN=1`): **3073 passed** (468 s).
- `ruff check -q .`: limpio.
- `mutate --task p3-12`: 79 KILLED (71 por aserción, 8 por error), 0 sobreviven.
- `mutate --task p3-2`: 12 KILLED.
- `anchors.py HEAD` sobre `051b205`: 1041 filas, 0 malas.
- `git status`: limpio.

## Decisiones

1. **El valor no se corta en `#` ni en `%26`/`%23` en el texto tal cual**, contra la sugerencia del encargo. Cortar en `#` haría que `key=#SUPERSECRET` dejara pasar lo que la regla original ocultaba. El `%26` ya acaba el valor en la lectura decodificada, y la unión con la lectura sin decodificar oculta de más, nunca de menos.
2. **Límite de 4 decodificaciones más el respaldo**, en vez de un límite seco de 3. Así ninguna profundidad deja pasar nada y el coste sigue siendo lineal.
3. **La decodificación es byte a carácter (latin-1), no UTF-8.** Solo sirve para detectar; la salida es siempre el texto original con tramos sustituidos.
4. **Nombres pegados a un escape mal formado.** `%2pwd`, `%zzpwd` y `%G1pwd` no se ocultan, porque el nombre que se lee es `2pwd`, etc. y ningún servidor lo leería como `pwd`. Los que acaban en `key`/`token` sí se ocultan (suelo). El fuzz estructurado solo usa nombres del suelo detrás de esos prefijos, y lo dejo escrito en la prueba.

## Dudas

1. **`valor.redact._EMAIL` es cuadrática** con textos largos sin `@` (20.000 caracteres de `a`, `%41` o `%3D`: unos 3 s). Afecta al filtro de logs, que llama a `redact(...)` después de mi regla. No es de esta tarea y no lo he tocado; por eso las pruebas de tiempo miden solo `redact_url_secrets`.
2. Una URL con más de cuatro niveles de codificación pierde en `check_url` todo lo que va desde el primer escape (se oculta de más).

# Ronda 5 (la última; worktree `plan3-t12fix3`, base `051b205`)

Retomo el trabajo del agente parado. Su commit `9d06e28` («wip») pasaba las 437 pruebas de `test_http.py`, `test_snapshots.py` y `test_snapshot_cli.py`, pero nunca había pasado la puerta. Lo deshago con `git reset --soft 051b205`, vuelvo el código de producción al de `051b205` y lo rehago con TDD en commits pequeños: primero las pruebas, que fallan, y después el código.

## Commit `a33852c`: I-1, el valor acaba en el primer delimitador tal como está escrito

- Pruebas: `VALUE_DELIMITER_ENCODED_FEWER_TIMES` en `tests/secret_urls.py`, con las 4 URL del revisor y 3 más que empiezan por un escape. Entran en `LEAKY_URLS`, así que recorren los 4 destinos: el filtro del log, la línea de log real de httpx (prueba nueva), `check_url` y la CLI (stdout, fichero de corrida, URL pedida y `meta.json`). También he añadido salidas exactas (`test_a_value_ends_at_a_delimiter_as_written`) y un fuzz de profundidad mezclada (`test_no_mix_of_encoding_depths_lets_a_secret_through`): semilla 51, 4000 casos por cada `allow`, nombre de 0 a 4 niveles por carácter, `=` de 0 a 3, delimitador de 1 a 4 y hex en mayúscula o minúscula.
- En rojo sobre el código de `051b205`: 34 pruebas fallan, todas porque el secreto queda a la vista.
- Código: `_secret_values` da solo dónde empieza cada valor. `redact_url_secrets` saca los delimitadores literales una vez (`finditer`) y cierra cada valor con `bisect`. Un valor que queda vacío una vez decodificado se sigue emitiendo, y es el delimitador literal el que decide. Desaparece el mapa `ends`.
- La prueba de linealidad ahora exige una sola pasada de `finditer` y ninguna `search`.
- Mutación: he re-anclado 5 filas. La de «hidden only in part» se apoyaba en el mapa `ends`, que ya no existe, así que la sustituyo por «a value as written is only found once decoded» (`values = []`).

## Commit `79d429f`: M-1, matar H11 y H15

- H11, con `_ESCAPE` solo en mayúsculas: añado una salida exacta, `?a=%252525256bS3` → `?a=<redacted>`, con un escape en minúscula que queda tras la 4.ª decodificación.
- H15, si se pierde `allow` en las lecturas decodificadas: añado `test_a_benign_name_inside_a_nested_url_is_left_alone` en `test_snapshots.py`, que comprueba que `check_url` deja intacto `next=…%3Fsortkey%3Dasc%26p%3D2`.
- Son huecos de prueba, así que pasan con el código bueno. He comprobado a mano que cada uno falla con su mutante aplicado, y he añadido las dos filas `p3-12`.

## Commit `6fdd835`: M-2, nombres entre corchetes

- Pruebas: `BRACKETED_NAMES` (8 formas, también `%5B…%5D` y anidadas) entra en `LEAKY_URLS`, así que recorre los 4 destinos. He añadido salidas exactas (`test_a_bracketed_name_is_a_secret_if_its_base_or_a_part_is`, que incluye `filter[name]` intacto y `token[a]bc` sin `=`), sufijos `[]`, `[0]`, `%5B%5D` y `%255B0%255D` en el fuzz, y 3 rellenos de corchetes en la prueba de tiempo.
- En rojo: 38 pruebas fallan.
- Código: `_assignments` admite grupos `[…]` detrás de la racha, seguidos de `=`. Da el nombre base y cada parte, y es secreto si lo es cualquiera de ellos. `[…]%3D` se lee una vez decodificado.
- Lineal: con 8 veces más texto, el tiempo de CPU sube entre 7,5 y 8 veces en las 5 formas con corchetes.
- Fuera de alcance, y así lo dicen el comentario de la regla y la docstring de `redact_url_secrets`: las entidades HTML, `%u003d`, el `=` de ancho completo y `api_key:S`.
- Mutación: 4 filas nuevas (sin corchetes, sin las partes, sin la base y sin exigir `=`) y re-anclo la de la segunda `%3D`. En un primer momento esa fila se quedó sin anclar dentro del commit, porque mi comprobación de anclas no fallaba. La arreglé con un `--amend` antes de seguir.

## Primera pasada de la puerta (sobre `6fdd835`)

- Suite: **3171 passed** (520 s).
- `mutate p3-12`: 83 KILLED y 2 SURVIVED.
- `mutate p3-2`: 11 KILLED y 1 SURVIVED.

## Commit `74d7759`: los 3 supervivientes

- **Fusión de tramos con `end` en vez de `max`.** No es equivalente y era una fuga real. Cuando el tramo «demasiado profundo» (hasta el final) va primero, un valor poco profundo que viene después lo acortaba, y un secreto codificado 5 veces más adelante quedaba a la vista. Nueva prueba: `test_a_shallow_value_after_a_too_deep_escape_does_not_cut_its_hiding_short`.
- **`_NAME_RUN` sin `%XX`.** Hice un fuzz diferencial de 250k casos: sin lista de permitidos, 0 diferencias, así que nunca hay fuga. Con `BENIGN_PARAMETERS` sí cambia algo: oculta un nombre permitido detrás de un escape tal como está escrito, como `ref=%3Fsortkey=asc`. Nueva prueba: `test_a_benign_name_behind_an_escape_as_written_is_left_alone`.
- **p3-2 `_ENCODED_EQUALS = (?!)`.** Es equivalente en seguridad, porque la lectura 1 siempre decodifica `%3D`. En 250k casos sin lista de permitidos hay 0 diferencias. Con la lista, solo difiere en nombres artificiales como `%41%253D%5Fsortkey%3D`, y siempre ocultando menos de lo que ya se ocultaba de más. Re-anclo la fila a las lecturas decodificadas (`values += []`), con la misma intención: «a percent-encoded key is not redacted». El código de `_ENCODED_EQUALS` no lo toco, porque quitarlo sería una refactorización fuera de la tarea.
- He comprobado a mano que las dos pruebas nuevas fallan con su mutante.

## Puerta final (HEAD `74d7759`)

| Comprobación | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`) | **3173 passed** (629 s) |
| `ruff check -q .` | limpio |
| `mutate --task p3-12` | **85/85 KILLED** (77 por aserción, 8 por error) |
| `mutate --task p3-2` | **12/12 KILLED** |
| `anchors.py HEAD` | 1047 filas, 0 malas |
| `git status --short` | limpio |

El cambio solo toca `src/valor/http.py`, las pruebas (`tests/secret_urls.py`, `tests/test_http.py` y `tests/test_snapshots.py`) y `tools/mutations.toml`. `cli.py` no se toca.

## Decisiones de la ronda 5

1. **Rehice el wip en vez de quedármelo tal cual.** Sus ideas eran buenas y las he mantenido: el delimitador literal con `bisect`, los corchetes y las filas de H11 y H15. Pero el código se escribió antes que las pruebas, así que volví al código de `051b205` y repetí cada paso en rojo y en verde.
2. **La fila p3-2 `_ENCODED_EQUALS` pasa a las lecturas decodificadas** porque ahora es un mutante equivalente (ver arriba). `_ENCODED_EQUALS` sigue en el código: sirve para leer tal cual los nombres con `%3D` y tiene sus propias filas p3-12.
3. **He quitado la fila de `ends`** porque el mapa ya no existe. La sustituye «a value as written is only found once decoded».
4. **Los corchetes exigen `=` literal justo después**, y `[...]%3D` se lee en la lectura decodificada. Un grupo `[...]` sin `=` no es una asignación (`token[a]bc` sale intacto).
5. **Las entidades HTML, `%u003d`, el `=` de ancho completo y `api_key:S` quedan fuera de alcance**, como se dictaminó. Lo dicen el comentario de la regla y la docstring.

## Dudas

1. Se oculta de más cuando un valor anidado lleva un delimitador codificado de la URL interior: `next=…api_key%3Dab%26page%3D2&otro=1` también oculta `%26page%3D2`. Es el precio del delimitador literal, y está aceptado en el dictamen.
2. Sigue pendiente `valor.redact._EMAIL`, que es cuadrática. Es código del Plan 1 y no es de esta tarea.
3. La raíz temporal `fix12e` contenía restos del agente anterior (del 24 de octubre). Al terminar la he borrado entera.
