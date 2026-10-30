# Revisión de la tarea 12 (`valor snapshot`) — ab01217..d05a268

Revisor: ciego, solo sobre el diff, el brief y el código de alrededor. Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t12` (HEAD d05a268), sin tocar (git status limpio al terminar; solo hay ficheros ignorados que ya estaban).

## Veredictos

- **Cumplimiento del brief: CUMPLE.**
- **Calidad: CHANGES** (2 Important, 7 Minor). Los dos Important son del diseño del brief, no una desviación del implementador, y cada uno se arregla con pocas líneas.

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| Suite (`VALOR_REQUIRE_GOLDEN=1`, raíz temporal `rev12`) | 2684 passed en 573 s |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-12` (con `PYTHONPATH=<worktree>/src`) | 11 KILLED (8 por aserción, 3 por error), 0 SURVIVED/BROKEN |
| `anchors.py HEAD` | 895 filas, 0 malas (el informe dice 884: es un dato viejo, no importa) |
| `git status` tras `mutate` | limpio |
| Venv compartido | `valor.__file__` apunta a `main/src` (el implementador lo restauró tras su `pip install -e`) |

Identidad con el brief, comprobada por programa: `src/valor/snapshots.py`, `tests/test_snapshots.py` y `tests/test_snapshot_cli.py` son idénticos byte a byte a los bloques del brief; las 11 filas de `tools/mutations.toml` son las del brief; `cmd_snapshot`, el parser (`on_files=True`), `Config.snapshots_dir`, el import de `SourceRefused` y el cambio de `pyproject.toml` también. 32 pruebas nuevas, como esperaba el paso 4. No falta nada y no sobra nada.

## Hallazgos

### Important

**I-1. Se pierde una entrada si otro proceso toca el fichero de corrida durante la descarga** — `src/valor/cli.py:723` y `:738` — **CONFIRMADO**

`cmd_snapshot` lee la corrida al principio (`:723`, para fallar pronto) y escribe `register(run, entry)` al final (`:738`) con esa copia vieja. Entre las dos pasa la descarga (hasta 60 s de timeout). Si en ese tiempo termina otro `valor snapshot` sobre la misma corrida (la skill del Plan 4 puede lanzar varios en paralelo), o un `report-tables --run`, la escritura final pisa su resultado y el comando dice `rc 0`.

Reproducción (script en mi raíz temporal, con un `CachedFetcher` falso que, dentro de `get`, ejecuta un segundo `main(["snapshot", …/2 …])` completo): resultado `rc 0`, `entries in run: [('https://e.com/1', 'B')]`, y en disco las dos carpetas `web-2202657bcbb2` y `web-c7c901a5e472`. La segunda fuente está almacenada pero no registrada, y `check-note` dirá que el id no existe. Además `write_text` usa siempre el mismo `<nombre>.tmp`, así que dos escritores simultáneos se pisan también el temporal.

Corrección: dejar la lectura temprana (valida antes de descargar) y volver a leer justo antes de registrar:
```python
    write_json(run_path, register(load_run(run_path), entry))
```
Esto reduce la ventana de segundos a milisegundos. Si se quiere cerrarla del todo, un `flock` sobre `<run>.lock`. Prueba: un fetcher falso que modifica el fichero de corrida dentro de `get` y comprueba que ambas entradas sobreviven (falla hoy, pasa con la corrección).

**I-2. Un contenido binario se acepta como página "html" con texto basura** — `src/valor/snapshots.py:101` y `:104` — **CONFIRMADO**

La decisión 4 del brief dice que se rechaza lo que no da texto citable, y el vocabulario ya tiene `snapshot_unreadable`. Pero todo lo que no empieza por `%PDF-` pasa por `html_to_text`, que decodifica como cp1252 y devuelve basura de más de 200 caracteres:

- 2300 bytes de `range(256)*20` (cabecera PNG): `rc 0`, `kind html`, 4485 caracteres de texto.
- Un zip con contenido incompresible (sustituto de un `.docx`/`.xlsx` real, que es zip con deflate y por tanto casi aleatorio): ACCEPTED as html, 4811 caracteres.
- Un PDF con basura delante de `%PDF-` (el formato admite la cabecera dentro de los primeros 1024 bytes): se trata como html, 525 caracteres.

Consecuencia: el comando termina con éxito, guarda `raw.html` con bytes que no son html y registra una fuente "citable" cuyo texto no se puede releer. `check-note` frenará cualquier cita falsa contra ella, así que no corrompe la verdad, pero el redactor recibe un "ok" donde debería recibir "enlázala como contexto".

Corrección mínima: antes de `html_to_text`, si no hay BOM (`bom_codec(raw)` vacío) y hay un NUL en los primeros 8 KB, `SnapshotError("snapshot_unreadable", "binary content (not text or PDF)")`. Opcional: buscar `%PDF-` en `raw[:1024]` en vez de `raw.lstrip()[:5]`. Pruebas: PNG falso, zip, PDF con basura delante, y que un html con BOM UTF-16 siga pasando (lo he comprobado: hoy pasa).

### Minor

**M-1. Registrar otra vez la misma página borra datos buenos** — `src/valor/snapshots.py:134-136` — **CONFIRMADO**

`register` reemplaza la entrada entera. Probado con `valor snapshot URL --tier B --published 2019-01-01` y luego la misma orden sin `--published`: la segunda deja `published: null` y `stale: null` en el fichero (la primera daba `stale: true`). El reintento de una orden es un caso normal para un agente. Y dos URL con los mismos bytes (un espejo, `?utm=`) comparten id: la segunda sustituye la primera y se pierde la URL anterior (`['https://e.com/b']` tras registrar a y b). Corrección: al reemplazar, conservar `published` si el nuevo es `None` y, para el caso de la URL, guardar una lista `urls` o rechazar el cambio con un aviso. La prueba actual (`test_registering_twice_replaces_and_never_duplicates`) fija el reemplazo del tier, que está bien; falta fijar qué pasa con lo que no se repite.

**M-2. Higiene de la URL** — `src/valor/snapshots.py:54-58` — mezcla de **CONFIRMADO** y **PLAUSIBLE**

- CONFIRMADO: una URL con credenciales o secretos (`https://user:pa55w0rd@e.com/doc?api_key=SUPERSECRET`) se guarda tal cual en el fichero de corrida (comprobado: ambos textos aparecen) y se imprime por stdout. `http.py` ya tiene `RedactingFilter` para `key`/`token` en la query, así que el repo sí considera esto un secreto; aquí no se aplica. Corrección: rechazar `userinfo` en `check_url` y no persistir parámetros que casen con `_QUERY_SECRET`, o al menos avisar.
- CONFIRMADO: URL mal formadas acaban como error `internal` en vez de `snapshot_url`: `http://[bad` (`ValueError: Invalid IPv6 URL` desde `urlsplit`) y `https://e.com:abc/x` (`Invalid port`, `httpx.InvalidURL` no es `HTTPError`, no lo recoge `_httpx_transport`). Corrección: envolver `urlsplit` y exigir `parts.hostname`/`parts.port` dentro de `check_url`.
- PLAUSIBLE: `check_url` acepta `localhost`, `192.168.x.x` y `169.254.169.254`, y `httpx` sigue redirecciones. Si la URL la elige un modelo a partir de páginas no fiables, puede leer servicios de la LAN (la Pi, Home Assistant) y dejar su respuesta en `snapshots/`. Es una herramienta local y sin salida directa, por eso solo Minor; el refuerzo es rechazar hosts que resuelvan a loopback, enlace local o rangos privados.

**M-3. El filtro de "no almacenable" es mucho más débil de lo que dice el mensaje** — `src/valor/snapshots.py:104` — **CONFIRMADO**

La regla de 200 caracteres es el mínimo que el brief aceptó expresamente (decisión 4), pero conviene que se sepa: un muro de pago con menú y pie (`<nav>` de 20 secciones, aviso de cookies, "Suscríbete…") da 354 caracteres y se almacena como fuente normal; un escaneo de 150 páginas con solo el número de página en la capa de texto da 490 y también. No es dañino (una cita que no esté en esas líneas no pasará `check-note`), pero el aviso "enlázala como contexto" casi nunca saltará con un muro de pago real. Mejora posible: medir por página en los PDF y excluir de HTML cabecera/pie/nav. También: el HTML sin etiquetas (un `.txt`) se guarda como `kind: html`/`raw.html` (cosmético).

**M-4. Fichero de corrida mal formado da `internal` con un mensaje inútil** — `src/valor/cli.py:723`, `src/valor/snapshots.py:136` — **CONFIRMADO**

`load_run` solo comprueba `format`. Con `{"format": "valor-run/1"}` sin `snapshots`, con `snapshots: null` o con una entrada sin `id`, `register` lanza `KeyError`/`TypeError` y el usuario ve `{"error": "internal", "message": "'snapshots'"}`. Los ficheros que escribe `report-tables` siempre traen la clave, así que es raro (edición a mano). También `--published` acepta una fecha futura (`2099-01-01` da `stale: false`), formas ISO exóticas de Python 3.11+ (`20190101`, y `2019-W01-1` se guarda como `2018-12-31`) y un año 9999 rompería `is_stale`. Corrección: `run.get("snapshots")` con validación a `RunFileError`, y rechazar `published > fetched_on`.

**M-5. Mutantes a mano que sobreviven (huecos de prueba)** — **CONFIRMADO** (copia limpia de HEAD en mi raíz temporal, 32 pruebas en verde con cada mutante)

| Mutante | Qué no fija ninguna prueba |
|---|---|
| `cli.py`: `max_age_days=0` por `7` o `None` | La decisión 9 del brief. Con `VALOR_OFFLINE=1` la caché se sirve siempre, así que el valor no se ejerce. Prueba: fetcher falso (como `Refusing`) que registra el argumento, o `CachedFetcher` real con transporte y `today` falsos. |
| `snapshots.py:130`: `text_sha256` de `raw` en vez de `text` | Solo se comprueba `len == 64`. Lo recogerá la prueba de la tarea 13 (texto editado tras la corrida), pero aquí la entrada es el contrato y no se ata al texto guardado. Prueba: `entry["text_sha256"] == sha256(text.txt)`. |
| `:104`: `<` por `<=` | El límite de 200 exactos no está fijado; añadir casos de 199/200 caracteres. |
| `:104`: quitar `.replace("\f", "")` | 150 páginas de un carácter dan 150 con la regla y 299 sin ella; sin prueba. |
| `:101`: `raw.lstrip()` por `raw` | Un PDF con espacio o salto de línea delante no está probado. |
| `:84-85`: quitar la comprobación `needs_pass` | No hay prueba de PDF cifrado (con contraseña de usuario devuelve `snapshot_unreadable`; con solo contraseña de propietario se lee, comprobado). |
| `:103`: `DocumentTooLarge` sin traducir (o con otro código) | Sin prueba (necesita monkeypatch del límite). |
| `_pdf_text`: sin `fold_typography` o sin quitar líneas vacías | La normalización del texto del PDF no está fijada. |

El resto de mutantes a mano que probé (`pages` mal, `kind` mal, `published`, `stale` nulo, orden de `register`, `on_files` fuera, `load_run` después de descargar, User-Agent con contacto, ruta de `raw`) murieron.

**M-6. `text_path` relativo** — `src/valor/snapshots.py:130` — **CONFIRMADO**

Con `VALOR_DATA_DIR=data` (relativo), la entrada guarda `data/snapshots/web-…/text.txt`; `check-note` ejecutado desde otro directorio no lo encontrará. Es el mismo patrón que ya tienen los documentos de la SEC y el valor por defecto es absoluto, así que es raro. Corrección: `.resolve()` al construir `text_path`.

**M-7. Notas menores**
- `ID_PATTERN` no lo usa nada hasta la tarea 13 (código muerto pasajero, lo pide la interfaz del brief).
- El mensaje de `snapshot_not_storable` cuenta los `\f` en `len(found.text.strip())` pero la decisión excluye los `\f`; las dos cifras pueden no coincidir en un PDF.
- `pymupdf` es AGPL-3.0: sin problema mientras la herramienta sea local y privada; habría que revisarlo si el repo se publica o se ofrece como servicio.
- El informe del implementador dice 884 filas de anclas; son 895. Dato viejo, sin efecto.
- Registrar un snapshot después de `check-note` cambia el `run_sha256` del resultado guardado, y hay que repetir `check-note`. Es coherente con el diseño; la skill del Plan 4 debe ordenar bien los pasos.

## Resumen por gravedad

- Critical: 0
- Important: 2 (I-1 pérdida de entrada por lectura vieja; I-2 binario aceptado como texto)
- Minor: 7 (M-1 a M-7)

## Qué hice que no está en la tabla

- Pruebas de entrada real contra el código del worktree (sin red, caché sembrada): página latin-1, SPA con script grande, texto plano, JSON, RSS/XML, PNG, UTF-16 con BOM, oculto con `display:none`, sin `<body>`, PDF cifrado/en blanco/con números de página/de 300 páginas (0,29 s), HTML disfrazado de PDF.
- Cabeceras HTTP: el único User-Agent que sale es `WEB_USER_AGENT`; ningún secreto de la SEC entra en el mensaje de `snapshot_refused`.
- Escritura: `store` escribe de forma atómica y content-addressed (mismo id, mismos bytes); solo `register`/el fichero de corrida pueden perder datos (I-1, M-1).
- Raíz temporal `/home/josemi/.cache/va-pt/rev12` borrada al terminar.

---

# Re-revisión ronda 1 — e1a1b37..afade01

Revisor: ciego, solo sobre el diff, el dictamen de `progress.md` y el código de alrededor. Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t12fix` (HEAD afade01), sin tocar: `git status` limpio tras `mutate`. Las pruebas por programa las hice en copias de `git archive` (HEAD y e1a1b37) en mi raíz temporal, con `PYTHONPATH=<copia>/src`, sin red (caché sembrada) y sin leer la configuración real.

## Veredictos

- **Cumplimiento del dictamen: CUMPLE** (8 de 10 puntos FIXED; los 2 PARTIAL lo son por un hueco pequeño dentro del mismo punto, abajo).
- **Calidad: APPROVED con 6 Minor nuevos** (0 Critical, 0 Important). Ninguno rompe la verdad de `check-note`; el más serio es N-1 (la salida impresa miente en un reintento).

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`, raíz `rerev12`) | 2804 passed en 1017 s (la máquina iba con carga 50-100 por otros agentes) |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-12` (con `PYTHONPATH=<worktree>/src`) | 37 KILLED (30 por aserción, 7 por error), 0 SURVIVED/BROKEN |
| `anchors.py HEAD` | 970 filas, 0 malas (el informe dice 944: dato viejo, no importa) |
| `git status` tras `mutate` | limpio |

## Estado por punto del dictamen

| # | Punto | Estado | Cómo lo comprobé |
|---|---|---|---|
| 1 | I-1 releer antes de registrar | **FIXED** (con ventana residual, N-5) | Reproducción original: un `CachedFetcher` falso que, dentro de `get`, ejecuta un `main(["snapshot", …/2 …])` completo. e1a1b37: `entries in run: [('https://e.com/1','B')]` (se pierde la 2). afade01: las dos entradas y las dos carpetas. |
| 2 | I-2 binario aceptado como html | **FIXED** | Cabecera PNG, `range(256)*20`, zip almacenado y con deflate, PDF con basura con NUL delante: todos `snapshot_unreadable` "binary content". Controles: html UTF-16 con BOM pasa; NUL pasado el KB 8 pasa; PDF con espacios/saltos delante pasa como PDF; html latin-1 pasa. |
| 3 | Reregistrar sin `--published` conserva fecha y `stale` | **FIXED en el fichero** (la salida impresa no, N-1) | 1.º `--published 2019-01-01` (stale true); 2.º sin fecha: el fichero conserva `2019-01-01`/`true`; con fecha nueva gana la nueva; el `stale` se recalcula con el día del nuevo fetch. |
| 4 | Mismos bytes, URL distinta, no se pisan | **FIXED** | a, b (`?utm=1`), b otra vez, a otra vez: una sola entrada, `url` = la primera, `urls` = [a, b] sin duplicados. |
| 5 | `check_url`: userinfo rechazado, key/token ocultos antes de guardar o imprimir | **PARTIAL** | Guardado y salida correcta: limpio. Hueco en la salida de error: N-2. Alcance del filtro: N-4. |
| 6 | URL mal formadas → `usage`, no `internal` | **PARTIAL** | `http://[bad`, `https://e.com:abc/x`, `:99999`, `https://[::1/x`, `e.com:80:80` dan `usage`. Los caracteres de control (N-3) siguen dando `internal`. |
| 7 | Corrida sin lista `snapshots` / entrada sin `id` → `run_file` | **FIXED** | Sin clave, `null`, `{}`, `"x"`, entrada sin id, id entero, entrada que es texto: `run_file`, fichero intacto y sin carpeta `snapshots/`. También si la corrida se daña o se borra durante la descarga: `run_file`. |
| 8 | `--published` futuro rechazado | **FIXED** | Mismo día y el anterior: rc 0. Día siguiente y 2099-01-01: `usage`, sin carpeta `snapshots/` y sin entrada. |
| 9 | Pruebas que matan los mutantes a mano del revisor | **FIXED** (con 2 huecos, N-6) | Las filas de mutación de los 8 mutantes del informe de la revisión están, y las 37 mueren. Mutantes míos nuevos: ver N-6. |
| 10 | `VALOR_DATA_DIR` relativo → ruta absoluta | **FIXED** | Con `chdir` a la carpeta de trabajo y `VALOR_DATA_DIR=data`: `text_path` absoluto y el fichero existe. |

## Intento de sacar un secreto (guardado en la corrida o impreso)

Probé 41 URL con el secreto `SUPERSECRET` (y `pa55w0rd` como contraseña) y busqué el texto en stdout, stderr, el fichero de corrida y todos los ficheros bajo la carpeta de datos (caché, `snapshots/`).

- **Limpias** (ni guardado ni impreso, ni en `meta.json` de la caché): `api_key`, `API_KEY`, `access_token`, `Token`, `TOKEN`, `apikey`, `ApiKey`, `x-api-key`, `api%5Fkey`, `api_key%3D…` y `%3d`, `%61pi_key`, `#access_token=` en el fragmento, `;key=`, `&key=…&token=…` juntos, `next=…%3Fkey%3D…` y `next=https://x.com/?key=…`.
- **Userinfo** rechazado (`snapshot_url`, sin eco de la contraseña) en `user:pw@`, `user@`, `:pw@`, `HTTPS://`, con un espacio delante.
- **Fugas** (todas CONFIRMADAS por programa): N-2 (impreso, no guardado) y N-4 (guardado e impreso).

## Hallazgos nuevos (todos Minor)

**N-1. La salida impresa de un reintento no es la entrada registrada** — `src/valor/cli.py:751-752` — **CONFIRMADO**

`cmd_snapshot` imprime `entry` (la de `store`, antes de la mezcla) y no la que `register` deja en el fichero. Con `--published 2019-01-01` y luego la misma orden sin fecha: la segunda imprime `published: null, stale: null` (y `urls: [la nueva]`), pero el fichero tiene `published: "2019-01-01", stale: true` y `urls: [a, b]`. Antes del arreglo ambas coincidían; la mezcla nueva las separa. La skill del Plan 4 lee la salida para decidir si avisar de «sin fecha» o «antigua»: tras un reintento diría «sin fecha» de una página de 2019. `check-note` lee el fichero, así que la verdad no se corrompe. Ninguna prueba lo fija (las de reregistro leen el fichero, nunca la salida).
Corrección: imprimir la entrada registrada, p. ej. `run2 = register(load_run(run_path), entry); write_json(run_path, run2); _emit({**next(s for s in run2["snapshots"] if s["id"] == entry["id"]), "run": str(run_path)})`, y una prueba que compare la salida del segundo `snapshot` con la entrada del fichero.

**N-2. El mensaje de `snapshot_url` repite la URL sin ocultar** — `src/valor/snapshots.py:62` — **CONFIRMADO**

`f"{url!r} is not an http(s) URL"` imprime la URL cruda: `e.com/doc?api_key=SUPERSECRET` (olvido del esquema) y `htps://e.com/doc?access_token=SUPERSECRET` imprimen la clave por stdout; `ftp://u:pw@host/doc` imprime la contraseña si el host no lleva punto (con punto, el filtro de correos de `_fail` la tapa por casualidad). No se guarda. Es lo que escribió el propio usuario, pero el arreglo pedía «antes de imprimir» y el error es el camino más probable de un secreto mal escrito.
Corrección: no repetir la URL (`"the URL is not an http(s) URL with a host"`) o repetir solo `parts.scheme`.

**N-3. Caracteres de control en la URL siguen dando `internal`** — `src/valor/snapshots.py:57-66` y `src/valor/http.py:84` — **CONFIRMADO**

`check_url` acepta `https://e.com/a\nb` (una URL cortada en dos líneas de un correo) y `\x01`; `httpx` lanza `InvalidURL`, que no es `HTTPError`, y `_httpx_transport` no lo recoge. Con `main(["snapshot","http://127.0.0.1:9/a\nb", …])` sin `VALOR_OFFLINE`: `{"error": "internal", "message": "Invalid non-printable ASCII character in URL, '\\n' at position 20."}` (el mensaje no repite la URL). Mismo defecto que el dictamen mandó arreglar, en otra forma.
Corrección: en `check_url`, `if any(c.isspace() or ord(c) < 32 for c in url): raise SnapshotError("usage", …)`; o recoger `httpx.InvalidURL` en `_httpx_transport`.

**N-4. Alcance del filtro de secretos** — `src/valor/snapshots.py:67` (usa `_QUERY_SECRET` de `http.py`) — **CONFIRMADO**

- Se cuela si el nombre va con letras codificadas: `api_ke%79=SUPERSECRET` y `%6Bey=SUPERSECRET` se guardan e imprimen en claro (y quedan en `meta.json` de la caché). Es el límite de la expresión compartida; el servidor sí los lee como `key`.
- Nombres que no acaban en `key`/`token` (`password=`, `secret=`, `sig=`, `auth=`, `token_id=`) también quedan en claro. Ya es la regla del repo («otros nombres no se reconocen») y el dictamen decía key/token, así que solo lo dejo anotado; una URL prefirmada tipo S3 lleva `Signature=` aparte de `Security-Token=`.
- Sobre-ocultación con efecto: como se descarga la URL ya oculta, `?sortkey=date&pageToken=abc` se pide como `sortkey=<redacted>&pageToken=<redacted>`. Si el sitio ignora el valor y contesta 200, se guarda otra página (la primera, la orden por defecto) con rc 0 y una URL «citada» que no reproduce lo guardado. Lo aceptado (una página que exige clave no se puede guardar) cubre el 401/403; este caso es el silencioso. No es grave (el texto citado sí está en lo guardado), pero conviene que la skill lo sepa: si la URL sale con `<redacted>`, tratarla como «no verificable por URL».

**N-5. Ventana residual de la actualización perdida** — `src/valor/cli.py:751` — **CONFIRMADO**

Releer antes de registrar reduce la ventana de segundos a milisegundos, no la cierra: sigue siendo leer-modificar-escribir sin cerrojo. Con 24 procesos `valor snapshot` reales en paralelo sobre la misma corrida (caché sembrada, 4 rondas): afade01 perdió 3 de 96 entradas (rc 0 en todos); e1a1b37 perdió 15 de 96. Con 8 en paralelo: 0 de 48. El dictamen eligió solo la relectura, así que lo dejo como residual, no como fallo del arreglo. Si la skill lanza varios a la vez, un `flock` sobre `<run>.lock` alrededor de «releer + registrar + escribir» lo cierra del todo. (Aparte: `store._write_bytes` usa siempre `<nombre>.tmp`; dos procesos sobre la misma página a la vez pueden pisarse el temporal. No está en el dictamen y no lo he reproducido: PLAUSIBLE.)

**N-6. Huecos de prueba que quedan** — **CONFIRMADO** (copia de HEAD, las 72 pruebas de los dos ficheros con cada mutante)

- `snapshots.py` `_merged`: `before = old.get("urls") or [old.get("url")]` → `before = [old.get("url")]` sobrevive (72 passed). Con tres direcciones para los mismos bytes se pierde la segunda. La prueba actual solo usa dos. (El mutante `*now` en vez de `*(u for u in now if u not in before)` sí muere.)
- `extract`: `raw[:8192]` → `raw[:4096]` sobrevive. La prueba del NUL tardío lo pone a ~9,3 KB; falta un caso a 8191/8192.
- Notas (no son hallazgos): un binario que empieza por `FF FE` (marca UTF-16) sigue aceptándose como html por la excepción del BOM; un PDF real con basura imprimible delante se rechaza como «binary content», que es correcto pero el mensaje no dice que podría ser un PDF desplazado.

## Resumen por gravedad

- Critical: 0
- Important: 0
- Minor: 6 (N-1 salida ≠ entrada registrada; N-2 eco de la URL en el error; N-3 control en URL → `internal`; N-4 alcance del filtro; N-5 ventana residual sin cerrojo; N-6 huecos de prueba)

## Qué hice que no está en la tabla

- Comparé con e1a1b37 la misma reproducción de I-1 (confirma que antes fallaba) y el mismo estrés de 24 procesos (15/96 perdidas).
- Probé con httpx (solo construir la petición, sin enviarla) qué URL malformadas rechaza `httpx` pero acepta `check_url`: solo los caracteres de control y las sustitutas lone (`\ud800`, `UnicodeEncodeError`, no probado en el CLI: PLAUSIBLE).
- No leí la configuración real ni nada fuera del repo; ninguna petición de red (modo sin conexión con caché sembrada; el único intento sin `VALOR_OFFLINE` fue a `127.0.0.1:9` con una URL que `httpx` rechaza al construirla).
- Raíz temporal `/home/josemi/.cache/va-pt/rerev12` borrada al terminar.

---

# Re-revisión ronda 2 — 7b273b3..d962b83

Revisor: ciego, solo sobre el diff, el informe de la ronda y el código de alrededor. Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t12fix2` (HEAD d962b83), sin tocar: `git status` limpio tras `mutate`. Las pruebas por programa las hice con `PYTHONPATH=<worktree>/src` y con copias de `git archive` (7b273b3 = «base» y d962b83) en mi raíz temporal `rr12b`, sin red (caché sembrada), con `HOME` aislado (no se leyó la configuración real).

## Veredictos

- **Cumplimiento de la ronda: CUMPLE.** N-1 a N-6 quedan arreglados (abajo); lo que sobra es una regresión de seguridad que trae el arreglo de N-4 (I-1).
- **Calidad: CHANGES** (0 Critical, 1 Important, 6 Minor). El Important es la regla compartida de secretos: oculta menos que la expresión anterior y deja pasar a los logs y al fichero de corrida secretos que antes se ocultaban.

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| Suite (`VALOR_REQUIRE_GOLDEN=1`, raíz `rr12b`) | 2911 passed en 611 s (como el informe) |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-12` (con `PYTHONPATH=<worktree>/src`) | 53 KILLED (45 por aserción, 8 por error), 0 SURVIVED/BROKEN (como el informe) |
| `tools/mutate.py --task p3-2` | 12 KILLED (12 por aserción), 0 SURVIVED/BROKEN |
| `anchors.py HEAD` | 1015 filas, 0 malas |
| `git status` tras `mutate` | limpio |

## Estado por punto de la re-revisión anterior

| # | Punto | Estado | Evidencia |
|---|---|---|---|
| N-1 | Salida impresa de un reintento = entrada registrada | **FIXED** | `--published 2019-01-01` en una URL y luego otra URL con los mismos bytes sin fecha. base: la salida dice `published null, stale null, urls [mirror]` y el fichero `2019-01-01, true, [a, mirror]`. d962b83: salida y fichero idénticos (`out == entrada del fichero`: True). Fila de mutación y prueba nueva. |
| N-2 | `snapshot_url` repite la URL | **FIXED** (con un resto en `usage`, M-2) | `e.com/doc?api_key=SUPERSECRET`, `htps://…access_token=SUPERSECRET`, `ftp://u:pa55w0rd@host/doc`, `https://`: mensaje fijo «the URL is not an http(s) URL with a host», sin secreto. En base los tres primeros lo imprimían. |
| N-3 | Control/espacios en la URL → `internal` | **FIXED** (con un resto, M-3) | `\n`, espacio, `\t`, `\x01`, `\x7f`, ` `, ` `: `usage` sin repetir la URL. `​` pasa el filtro y llega al descargador (`fetch`, no `internal`). `_httpx_transport` recoge ahora `httpx.InvalidURL` como `FetchError`. |
| N-4 | Alcance del filtro de secretos | **FIXED en sus tres puntos, con regresión nueva (I-1)** | Nombres con letras codificadas (`api_ke%79`, `%6Bey`, `%74oken`, `%61pi_key`, `API%5FKEY`, `x%2Dapi%2Dkey`) ocultos; `password`, `secret`, `sig`, `signature`, `auth`, `token_id`, `client_secret`, `X-Amz-Signature` ocultos; `sortkey`, `pageToken`, `monkey`, `keyword`, `tokenizer`, `author`, `signal` ya no se tocan. Pero ver I-1. |
| N-5 | Ventana residual sin cerrojo | **FIXED** (con restos, M-4 y M-5) | 24 procesos `valor snapshot` reales en paralelo sobre la misma corrida, 4 rondas: 96 pedidas, 96 entradas, 96 rc 0, ningún `.tmp` suelto. Control con base (sin cerrojo): 2 rondas de 24 perdieron 3 de 24 cada una (6 de 48), rc 0 en todas. Otro estrés: 24 URL distintas con los mismos bytes: 1 sola entrada con 24 `urls`, ningún error, solo `raw.html` y `text.txt` en la carpeta. |
| N-6 | Huecos de prueba | **FIXED** | Las filas nuevas (`before = [old.get("url")]`, `raw[:4096]`, `raw[:8191]`) mueren. Mutantes míos: `raw[:8193]` y `raw[:16384]` también mueren (el caso 8192 fija el límite por los dos lados). |

## Preocupación 1 del implementador: ¿se filtra algún secreto que antes se ocultaba?

**Sí.** Es el hallazgo I-1. Lo que la pregunta nombraba (`api_key`, `apikey`, `token`, `access_token`, `key`, `X-Api-Key`, variantes de mayúsculas, nombres codificados) **no regresa**: comparé la expresión anterior (`(?i)(key|token)(=|%3d)[^&\s"']+`) con `redact_url_secrets` sobre 42 URL de ese tipo (mi script `enc.py`: 40 iguales, 0 regresiones y 2 en que la nueva oculta más, `%74oken` y `X-Goog-Signature`). El secreto propio del repo (`apikey` de Alpha Vantage) sigue oculto, y `quote.py` además lo quita por valor exacto. Lo que regresa son los nombres que **acaban en `key`/`token` pero no están en la lista cerrada** de `_SECRET_NAMES` / `_SECRET_ENDINGS`.

## Hallazgos

### Critical

Ninguno.

### Important

**I-1. La regla compartida oculta menos que `_QUERY_SECRET`: secretos que antes se ocultaban ahora pasan a los logs y al fichero de corrida** — `src/valor/http.py:57-70` (lista `_SECRET_NAMES` / `_SECRET_ENDINGS` y `_is_secret_name`), usada por `RedactingFilter` (`:98`) y por `check_url` (`snapshots.py` `return redact_url_secrets(url)`) — **CONFIRMADO**

La expresión anterior ocultaba **cualquier** nombre que acabase en `key` o `token`. La nueva exige que el nombre normalizado (sin `_ . -`) esté en una lista de 21 nombres o acabe en uno de 7 sufijos. Todo nombre fuera de la lista se filtra.

Reproducción 1, el filtro de logs real (`silence_http_logging()`, nivel INFO, línea `HTTP Request: GET https://x.test/q?a=1&<nombre>=SUPERSECRET&b=2`), base frente a d962b83. Ocultos en base y **visibles en d962b83**: `api_token`, `bearer_token`, `private_key`, `subscription_key` (Azure: `Ocp-Apim-Subscription-Key`/`subscription-key`), `app_key`, `consumer_key`, `csrf_token`, `x-session-token`, `private_token` (GitLab), `sas_token`, `authkey`, `x-functions-key`. En mi comparación de 153 nombres (`cmp.py`), 77 pasaron de ocultos a visibles: los 12 de arriba, `device_token`, `reset_token`, `slack_token`, `github_token`, `npm_token`, `mapbox_token`, `public_key`, `signing_key`, `hmac_key`, `encryption_key`, etc., y 8 benignos o de paginación (`sortkey`, `pageToken`, `nextPageToken`, `monkey`, `next_page_token`, `page_token`, `continuation_token`, `cursor_token`) cuyo cambio sí era deseado. Sin esos 8 quedan 69. En sentido contrario, 16 nombres que antes se filtraban ahora se ocultan (`password`, `secret`, `client_secret`, `sig`, `signature`, `auth`, `authorization`, `token_id`...).

Reproducción 2, `valor snapshot` con la caché sembrada y `https://e.com/doc?<nombre>=SUPERSECRET&page=2`:

| nombre | base (afade01..7b273b3) | d962b83 |
|---|---|---|
| `subscription_key`, `api_token`, `private_key`, `bearer_token` | secreto ni en el fichero de corrida ni impreso | **secreto en el fichero de corrida y en la salida** (y, por tanto, en `meta.json` de la caché y en la entrada que cita `check-note`) |
| `apikey` | oculto | oculto |

El informe lo presenta como «el filtro de logs ya no oculta `monkey=`/`sortkey=`... y reconoce más nombres» (dudas 1) y no menciona que deja de ocultar lo anterior. Ninguna prueba lo fija: `test_httpx_log_lines_hide_the_value_of_any_key_or_token_parameter` (`tests/test_http.py:396`) conserva ese nombre pero solo parametriza nueve nombres que la lista sí cubre. Además la docstring de `RedactingFilter` (`http.py:91-95`: «name ends in `key` or `token`... Other parameter names are not recognised») y la de `check_url` ya no describen la regla.

Compensa en parte que el único secreto que `valor` mismo manda por URL es `apikey`; no compensa el caso de `valor snapshot`, donde la URL la elige quien llama (la skill del Plan 4 puede copiar una URL de una página de pago con `?subscription_key=` o `?api_token=`) y el secreto acabaría persistido y repetido en pantalla, que es justo lo que M-2 de la primera revisión mandó evitar.

Corrección propuesta (no probada contra la suite): conservar la regla vieja como suelo, `name.endswith(("key", "token"))`, más la lista actual, y quitar el exceso con una lista corta de excepciones benignas (`sortkey`, `pagetoken`, `nextpagetoken`, `monkey`...) en vez de al revés. Para el filtro de logs ni siquiera hace falta la excepción (ocultar de más en un log no cambia nada). Si se quiere evitar el exceso en `check_url`, una alternativa intermedia es exigir sufijo con separador (`_key`, `-key`, `.key`, `_token`, `-token`) o con mayúscula de camello (`apiKey`, `bearerToken`), que cubre todos los de arriba y no toca `sortkey`/`monkey`. Prueba: parametrizar `api_token`, `bearer_token`, `private_key`, `subscription_key`, `x-session-token`, `csrf_token`, `x-functions-key` en `test_http.py` (filtro) y en `test_snapshots.py` (`check_url`), y corregir las dos docstrings.

### Minor

**M-1. La expresión nueva es cuadrática en una cadena larga de caracteres de nombre** — `src/valor/http.py:57` (`_PARAM_NAME`) — **CONFIRMADO**

`((?:[A-Za-z0-9_.\-]|%XX)+)(=|%3[dD])` se prueba desde cada posición de una racha y retrocede por toda la racha. Medido con la máquina cargada (load ~10): una ruta de `a` repetida sin `=` tarda 0,9 s con 2.000 caracteres, 11 s con 10.000 y 45 s con 20.000 (la expresión vieja: 0,0001 a 0,0016 s). Una URL así es rara y el filtro solo corre si alguien baja el nivel de log, así que es Minor. Corrección probada: prohibir que la coincidencia empiece dentro de una racha, `(?<![A-Za-z0-9_.\-%])((?:...)+)(=|%3[dD])`. Con ella las 12 entradas de mis pruebas dan la misma salida y 200.000 caracteres tardan 0,05 s.

**M-2. El error `usage` de URL mal formada aún repite trozos de la URL** — `src/valor/snapshots.py:71` — **CONFIRMADO**

`f"the URL is not well formed ({exc})"` incluye el texto del `ValueError` de `urlsplit`, que para un puerto no numérico repite el puerto: `https://user:pa55w0rd/doc` (un `usuario:clave@host` al que le falta el `@host`) da `usage` con «Port could not be cast to integer value as 'pa55w0rd'»; `https://e.com:SUPERSECRET/x` igual. El docstring de `check_url` promete «No error repeats the URL». Corrección: mensaje fijo («the URL has a port that is not a number or is out of range»).

**M-3. Sustitutas sueltas en la URL siguen dando `internal`** — `src/valor/snapshots.py:63` (el filtro de control no las ve) y `http.py:cache_key` — **CONFIRMADO**

Un argumento con bytes no UTF-8 (Python los convierte en `\udcXX`) o `\ud800`: `{"error": "internal", "message": "'utf-8' codec can't encode character '\\udcff' in position 15: surrogates not allowed"}` (el mensaje no repite la URL). Es la misma familia que N-3 y ya estaba anotado como PLAUSIBLE en la ronda anterior; no lo introduce esta ronda. Corrección: `try: url.encode("utf-8") except UnicodeEncodeError: raise SnapshotError("usage", ...)` en `check_url`.

**M-4. El cerrojo se calcula con la ruta sin resolver y vive junto a la nota** — `src/valor/snapshots.py:200` — **CONFIRMADO** (symlink) / **PLAUSIBLE** (el resto)

- `write_text` hace `path.resolve()` (el repo admite que la corrida sea un enlace simbólico), pero `locked` usa `run_path.with_suffix(".lock")` sin resolver. Con `link.json -> run.json`, un `valor snapshot --run link.json` no espera mientras otro proceso sostiene `run.lock`: comprobado con un hilo (terminó sin esperar). Dos procesos que lleguen por rutas distintas a la misma corrida no se excluyen. Corrección: `run_path.resolve().with_suffix(".lock")`.
- `<nota>.lock` se queda para siempre junto a `<nota>.json`, `<nota>.check.json` y el PDF; la spec solo nombra `.json` y `.check.json`. Si las notas viven en el vault (OneDrive), cada nota acaba con un fichero más. Una alternativa es el cerrojo en la carpeta de datos, con el hash de la ruta resuelta. No he podido comprobar `flock` sobre `/mnt/c` (regla de no tocar `/mnt/c`); en la carpeta de datos de Linux funciona.
- `report-tables --run` (`cli.py` `build_run(... snapshots=snapshots_of(path))` seguido de `write_json`) escribe la corrida sin el cerrojo, así que un `report-tables` simultáneo a un `snapshot` aún puede pisar una entrada. La ventana es de milisegundos (la lectura de `snapshots_of` va justo antes de la escritura) y la skill ordena `report-tables` primero, por eso solo Minor.
- `fcntl` se importa a nivel de módulo: en Windows nativo `valor.cli` dejaría de importarse. El proyecto corre en WSL (reconocido en el informe); solo anotado.

**M-5. Las pruebas del cerrojo y del temporal dejan vivos mutantes que reintroducen el fallo** — **CONFIRMADO** (copia de d962b83 en mi raíz temporal, los 120 tests de `test_snapshots.py` y `test_snapshot_cli.py` en verde con cada mutante)

| Mutante | Qué no fija ninguna prueba |
|---|---|
| `snapshots.py`: `fcntl.LOCK_EX` por `fcntl.LOCK_SH` | La prueba sostiene un cerrojo exclusivo, y contra uno exclusivo también espera un `LOCK_SH`. Dos escritores compartirían el cerrojo y volvería la pérdida de entradas. Prueba: sostener un `LOCK_SH` desde la prueba y comprobar que el comando espera. |
| `cli.py`: leer `load_run` **antes** de `with locked(...)` y registrar sobre esa copia | El mismo defecto que I-1 de la primera revisión, con la suite en verde. La prueba de I-1 modifica la corrida dentro de `get` (antes de la lectura), y la del cerrojo no cambia el fichero mientras espera. Prueba: mientras la prueba retiene el cerrojo, añadir una entrada al fichero de corrida, soltar y comprobar que sobreviven las dos. |
| `cli.py`: `write_json` fuera del `with locked` | La ventana es mínima y no hay prueba determinista; lo cubre solo mi estrés de 24 procesos (no está en la suite). |
| `snapshots.py` `_write_bytes`: quitar el `except BaseException: tmp.unlink(...)` | Ninguna prueba hace fallar la escritura; la limpieza del temporal que el informe afirma está sin probar (a mano funciona: con `os.replace` que lanza `OSError` y con `KeyboardInterrupt`, no queda ningún `.tmp`). Prueba: `monkeypatch` de `os.replace` que lance y `iterdir()` vacío. |

La prueba del cerrojo además depende de un `time.sleep(1.0)` y de que el comando termine en menos de ese tiempo si el cerrojo falta; con la máquina cargada, la fila `with locked → if True` podría sobrevivir por azar. No ha pasado en mi ejecución.

**M-6. Notas menores**
- El temporal de `_write_bytes` se abre con `write_bytes` (sin `O_EXCL`); como el nombre lleva pid y 32 bits aleatorios, no hay riesgo práctico de seguir un enlace puesto de antemano, y el destino, si es un enlace, se sustituye sin escribir a través de él (comprobado: el fichero apuntado no cambia). `tempfile.mkstemp`, que ya usa `runfile.write_text`, sería el patrón del repo.
- Una URL con un espacio o un salto de línea al final (`"https://e.com/a\n"`) pasa a ser `usage` en vez de limpiarse; es una elección razonable, solo anotado.
- Las filas de mutación del filtro de secretos están etiquetadas `p3-12` y las del filtro de logs `p3-2`; `mutate --task p3-12` ejecuta las dos familias. Sin efecto.

## Resumen por gravedad

- Critical: 0
- Important: 1 (I-1 la regla compartida oculta menos que `_QUERY_SECRET`)
- Minor: 6 (M-1 expresión cuadrática; M-2 `usage` repite el puerto; M-3 sustitutas sueltas; M-4 cerrojo por ruta sin resolver, fichero `.lock`, `report-tables` sin cerrojo; M-5 mutantes vivos en cerrojo y temporal; M-6 notas)

## Qué hice que no está en la tabla

- Comparé base y d962b83 con los mismos 153 nombres (`cmp.py`), con 42 URL de nombres codificados/mayúsculas (`enc.py`) y con el filtro de logs real (`filt.py`): el resultado de I-1.
- Probé 21 URL con secreto (`SUPERSECRET`, `pa55w0rd`) contra stdout: solo quedan las fugas de M-2.
- Estrés propio de 24 procesos x 4 rondas con base como control (pierde 6 de 48), y un segundo estrés con 24 URL de los mismos bytes (1 entrada, 24 `urls`, sin temporales).
- Temporal en caso de fallo y de `KeyboardInterrupt`: limpio; destino enlace simbólico: se sustituye el enlace, no se escribe a través.
- No leí la configuración real ni nada de `/mnt/c`; ninguna petición de red; raíz temporal `/home/josemi/.cache/va-pt/rr12b` borrada al terminar.

---

# Re-revisión ronda 3 — d962b83..692a134

Revisor: ciego, solo sobre el diff, el dictamen de `progress.md`, el informe de la ronda y el código de alrededor. Worktree `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t12fix3` (HEAD 692a134), sin tocar: `git status` limpio al terminar (la mutación la corrí sobre una copia de `git archive HEAD`, con `PYTHONPATH=<copia>/src`, así que el worktree ni se escribió). Pruebas por programa con `PYTHONPATH=<worktree>/src`, copias de `git archive` de d962b83 y de HEAD en mi raíz temporal `rr12c`, sin red (caché sembrada; para el log real de httpx, un servidor en `127.0.0.1`), sin leer la configuración real. El secreto de las pruebas es el texto sintético `SUPERSECRET`. `cli.py` quedó fuera de la ronda (el cerrojo de `report-tables --run` está aplazado y no lo cuento).

## Veredictos

- **Cumplimiento de la ronda: PARCIAL.** M-1 (lineal), M-3 (sustitutas), M-4 (cerrojo en la ruta resuelta, `fcntl` perezoso) y M-5 (los cuatro mutantes) están arreglados. I-1 (la regla compartida oculta menos que la original) queda arreglado **en los nombres** pero no en la **estructura**: la regla sigue sin ocultar secretos que `_QUERY_SECRET` sí ocultaba (I-1 y I-2 de abajo, uno de ellos introducido por esta ronda).
- **Calidad: CHANGES** (0 Critical, 2 Important, 1 Minor). Los dos Important son fugas de un secreto a log, fichero de corrida y salida, comparado con la regla original. Los dos se arreglan juntos con un cambio de unas 15 líneas en `redact_url_secrets` (propuesta probada abajo).

## Puerta reproducida

| Comprobación | Resultado |
|---|---|
| Suite (`VALOR_REQUIRE_GOLDEN=1`, raíz `rr12c`) | 2971 passed en 705 s (como el informe) |
| `ruff check -q .` | sin salida |
| `tools/mutate.py --task p3-12` (sobre copia de HEAD) | 64 KILLED (56 por aserción, 8 por error), 0 SURVIVED/BROKEN (el informe dice 63 + 1 re-anclada: cuadra) |
| `tools/mutate.py --task p3-2` | 12 KILLED (12 por aserción) |
| `anchors.py HEAD` | 1026 filas, 0 malas |
| `git status` del worktree | limpio |

## Estado por punto de la ronda anterior

| # | Punto | Estado | Evidencia |
|---|---|---|---|
| I-1 | Suelo `key`/`token` restaurado | **FIXED en nombres; la estructura sigue perdiendo** (ver I-1 e I-2 nuevos) | Comparación contra la regla ORIGINAL (`git show 7b273b3:src/valor/http.py`: `(?i)(key|token)(=|%3d)[^&\s"']+`): 161 nombres (los de mi lista de 153 más `x-functions-key`, `idempotency-key`, `rowkey`, `tokenKey`...) × 4 plantillas (`?a=1&N=S&b=2`, `?N=S`, `N%3DS` en una línea de log, `#N=S`): la regla original ocultó 532 de 644. **Filtro de logs: 0 nombres que antes se ocultaban y ahora no.** Rastro de `check_url`: solo difieren los 11 nombres benignos de `BENIGN_PARAMETERS` (`sortkey`, `sort_key`, `monkey`, `pageToken`, `page_token`, `nextPageToken`, `next_page_token`, `continuationToken`, `continuation_token`, `cursorToken`, `cursor_token`), que es lo previsto. Los 12 nombres de mi ronda 2 (`api_token`, `bearer_token`, `private_key`, `subscription_key`...) ya se ocultan en ambos caminos. |
| M-1 | Expresión cuadrática | **FIXED** | Tiempo de CPU (`process_time`, mejor de 3) con 13 formas de entrada (`a`, `%41`, `a%`, `%`, `a=`, `%41=`, `key=`, `a%3D`, `%2F%3Fkey%3D`, `key=&`, ` a=`, `a.`, `%41%4`) de 100.000 a 800.000 caracteres: el cociente al multiplicar por 8 el tamaño sale entre 6 y 20 (cuadrático sería 64). 800.000 caracteres de `a=` repetido (el peor, 100.000 coincidencias): 1,4 s. Antes: 45 s con 20.000. |
| M-3 | Sustitutas sueltas → `usage` | **FIXED** | `main(["snapshot", …])` con `https://e.com/a\udcffb`, `https://e.com/\ud800`, `https://e.com/a%\udc80` y `\udcff`: `usage`, mensaje fijo, sin repetir la URL. Antes daba `internal`. También el mensaje de puerto ya no repite el texto (`https://user:pa55w0rd/doc` y `https://e.com:SUPERSECRET/x`: mensaje fijo). |
| M-4 | Cerrojo en la ruta resuelta, `fcntl` perezoso | **FIXED** | `lock_path` resuelve el enlace; `fcntl` solo se importa dentro de `locked` (`grep` en `src/`: una sola aparición). Mutante «sin `.resolve()`»: muere por `test_the_lock_of_a_run_is_the_one_of_its_resolved_path` y, solo con el fichero de CLI, por `test_a_symlink_to_the_run_waits_on_the_same_lock`. |
| M-5 | Los cuatro mutantes | **FIXED** | Los cuatro mutantes a mano, sobre una copia limpia de HEAD, con las dos suites del fichero (`-x`): `LOCK_EX→LOCK_SH` muere (`…waits_while_somebody_else_holds_the_lock…[1]`, el parámetro `LOCK_SH`); sin `flock` muere (`[2]`); leer `load_run` antes del `with locked` muere (`test_the_run_is_read_after_the_lock…`); `write_json` fuera del `with` muere (`test_the_run_file_is_written_while_the_lock_is_still_held`); quitar `tmp.unlink` muere (`test_a_failed_write_leaves_no_temporary_file`), y también `except BaseException` → `except ValueError`. |

## Hallazgos

### Critical

Ninguno.

### Important

**I-1. Un nombre cuyo delimitador va codificado (`%3D`) deja pasar el secreto si hay otro `=` o `%3D` después en la misma racha** — `src/valor/http.py:58` (`_PARAM_NAME`) y `:83-99` (`redact_url_secrets`) — **CONFIRMADO**

La expresión toma la racha de caracteres de nombre más larga y luego retrocede solo hasta el **último** delimitador. `%3D` es a la vez carácter de nombre (`%XX`) y delimitador, así que, si la racha contiene más de un `%3D`, el nombre que sale incluye todo lo anterior y `_is_secret_name` lo corta por el último carácter no-nombre, que ahora cae después del secreto. La regla original (`key%3d` y todo hasta `&`) lo ocultaba. Es el patrón normal de una URL anidada y codificada (`redirect_uri=https%3A%2F%2F…%3Ftoken%3DX%26state%3D1`) y también el de un valor en base64 con relleno codificado (`%3D%3D`).

Entradas (todas con la regla original: secreto oculto; con HEAD: **secreto visible**). Prueba en tres sitios:

| Entrada (query) | Filtro de logs (`RedactingFilter`) | `check_url` / fichero de corrida / stdout |
|---|---|---|
| `api_key%3DSUPERSECRET%26page%3D2` | visible | visible |
| `next=https%3A%2F%2Fx.com%2Fcb%3Ftoken%3DSUPERSECRET%26state%3D1` | visible | visible |
| `next=%3Fapi_key%3DSUPERSECRET%26page%3D2` | visible | visible |
| `next=%3Fapi_key%3DSUPERSECRET%3D%3D` (relleno base64) | visible | visible |
| `api_key%3D%3DSUPERSECRET` | visible | visible |
| `token%3DSUPERSECRET%26a%3D1` | visible | visible |
| `api%5Fkey%3DSUPERSECRET%26x%3D1` | visible | visible |

De punta a punta con `valor snapshot --run … --tier B` (caché sembrada, `VALOR_OFFLINE=1`): `rc 0` y `SUPERSECRET` aparece **en stdout, en el fichero de corrida y en el `meta.json` de la caché**. El control `api_key=SUPERSECRET&page=2` sale limpio en los tres. Con el log real de httpx (nivel bajado a INFO, servidor en `127.0.0.1`), la línea `HTTP Request: GET …api_key%3DSUPERSECRET%26page%3D2 "HTTP/1.0 200 OK"` sale con el secreto. Nota sobre el alcance del filtro de logs: `_httpx_transport` vuelve a poner httpx en WARNING en cada petición, así que ese filtro es defensa en profundidad; el camino que de verdad expone es `check_url` (fichero de corrida y salida).

Origen: ya estaba en d962b83 (comprobado con una copia de ese commit: mismas entradas visibles). **Se me escapó en la ronda 2**, donde solo probé `next%3Fkey%3D…` con un parámetro. La ronda 3 no lo toca y ninguna prueba lo fija.

**I-2. Un `%` suelto o mal formado pegado al nombre hace que el secreto no se oculte** — `src/valor/http.py:58` (el lookbehind `(?<![A-Za-z0-9_.\-%])` añadido en esta ronda) — **CONFIRMADO**, regresión **introducida por la ronda 3**

El lookbehind prohíbe empezar una coincidencia justo después de `%`. Un `%` que no abre dos dígitos hexadecimales no pertenece a ningún carácter de nombre, así que el nombre real empieza detrás de él, pero ahí el lookbehind lo impide y nadie lo recoge. En d962b83 (sin lookbehind) estos casos se ocultaban; con HEAD no. La regla original los ocultaba.

| Entrada (query o fragmento) | d962b83 | HEAD (692a134) |
|---|---|---|
| `a=%zzapi_key=SUPERSECRET` | oculto | **visible** |
| `%api_key=SUPERSECRET` | oculto | **visible** |
| `a=100%api_key=SUPERSECRET` | oculto | **visible** |
| `a%%key=SUPERSECRET` | oculto | **visible** |
| `#a=%zzaccess_token=SUPERSECRET` | oculto | **visible** |
| `a%=b&%key=SUPERSECRET` | oculto | **visible** |
| `a%41%key=SUPERSECRET` | oculto | **visible** |
| `x=1%api_token=S`, `a%2key=S`, `a%4key=S`, `a%G1key=S` | ya visibles en d962b83 (el nombre completo no estaba en la lista de la ronda 2) | **visible** |

(`%ac…`/`%41…` no cuentan: son `%XX` válidos y se leen bien.) Mismo recorrido de punta a punta que I-1: `rc 0`, secreto en stdout, fichero de corrida y `meta.json`, y en la línea de log real de httpx (httpx no normaliza el `%` suelto: lo manda tal cual).

Es la laguna que el implementador admite. Que `%` suelto sea raro en una URL no la hace aceptable: la regla original no tenía ese agujero y la comprobación pedida es «todo lo que ocultaba sigue oculto».

#### Cómo se encontró y cómo se arregla (I-1 e I-2 juntos)

Fuzz diferencial contra la regla original: 300.000 URL aleatorias (alfabeto de 40 trozos: `key`, `api_key`, `token`, `=`, `%3D`, `%26`, `%`, `%z`, `%4`, `%41`, `?`, `#`, `;`…) y otras 400.000 con un alfabeto de 60 (comillas, espacios, `&amp;`, `%0A`, `é`, mayúsculas…), buscando entradas donde la original oculta `SUPERSECRET` y la nueva no: **HEAD 3.352 y 1.703 regresiones**, todas dentro de las dos clases de arriba (nombre pegado a un `%` suelto; segundo delimitador `%3D` o `=` tras un `%3D`).

Corrección (prototipo en mi copia, no en el worktree). La causa común es que el nombre se busca «hacia delante, lo más largo posible». Mejor: sacar las rachas de caracteres de nombre con `finditer` (lineal, y un `%` suelto corta la racha de forma natural), partir cada racha por cada `%3D` y mirar si la racha acaba en `=`:

```python
_NAME_RUN = re.compile(r"(?:[A-Za-z0-9_.\-]|%[0-9A-Fa-f]{2})+")
_ENCODED_EQUALS = re.compile(r"%3[dD]")

def _assignments(text):
    for run in _NAME_RUN.finditer(text):
        start, end = run.span()
        for eq in _ENCODED_EQUALS.finditer(text, start, end):
            yield text[start:eq.start()], eq.end()
            start = eq.end()
        if text.startswith("=", end):
            yield text[start:end], end + 1

def redact_url_secrets(text, *, allow=frozenset()):
    out, pos = [], 0
    for name, after in _assignments(text):
        if after <= pos or not _is_secret_name(name, allow):
            continue
        end = _VALUE_END.search(text, after)
        stop = end.start() if end else len(text)
        if stop == after:
            continue
        out += [text[pos:after], "<redacted>"]
        pos = stop
    out.append(text[pos:])
    return "".join(out)
```

`_SECRET_NAMES`, `_SECRET_ENDINGS`, `BENIGN_PARAMETERS` y `_is_secret_name` quedan igual; `_PARAM_NAME` y su lookbehind desaparecen (la fila de mutación del lookbehind hay que re-anclarla a lo que garantice la linealidad). El valor sigue acabando en `& espacio " '`, como la regla original (oculta de más `%26page%3D2`, que es inocuo). Resultados del prototipo: `tests/test_http.py` + `tests/test_snapshots.py` 215 passed (incluida la prueba de 20.000 caracteres) y `tests/test_snapshot_cli.py` 27 passed; mis 70 + 20 URL de sonda: 0 regresiones; el mismo fuzz de 300.000 y de 400.000: **0 regresiones**; linealidad: cociente de 6 a 28 al multiplicar por 8 (como HEAD). Pruebas que faltan y que fallan hoy: parametrizar en `test_http.py` (filtro y `redact_url_secrets`) y en `test_snapshots.py` (`check_url`) las entradas de las dos tablas de arriba, con una línea que compare con la salida esperada.

### Minor

**M-1. La regla de secretos tiene mutantes a mano vivos (huecos de prueba)** — `src/valor/http.py:60-62`, `:55` — **CONFIRMADO** (copia limpia de HEAD, `test_http.py` + `test_snapshots.py`, 215 passed con cada mutante)

| Mutante | Qué no fija ninguna prueba |
|---|---|
| quitar `"authorization"` de `_SECRET_NAMES` | `authorization=` no se prueba |
| quitar `"pwd"` o `"passwd"` | ni `pwd=` ni `passwd=` |
| quitar `"secret"` o `"password"` de `_SECRET_ENDINGS` | nombres como `app_secret` o `db_password` (`password=` y `secret=` exactos sí, por la lista cerrada) |
| `_VALUE_END` sin comillas, o sin `\s` | que el valor oculto acaba en espacio o comilla (la línea de log `… "HTTP/1.1 200 OK"`) |

Mueren los demás que probé: sin `tokenid`, sin `sig`, sin `auth`, sin el sufijo `signature`, y quitar cada uno de los seis nombres de `BENIGN_PARAMETERS` (cada uno tiene su caso). Equivalente (no es hueco): quitar `"clientsecret"`, porque ya acaba en `secret`; es una entrada redundante de la lista. Corrección: añadir `authorization`, `pwd`, `passwd`, `app_secret`, `db_password` a la prueba parametrizada y una línea de log con comillas y espacio detrás del valor.

## Notas (sin contar)

- El filtro de `check_url` oculta de más los nombres que acaban en `key`/`token` y no son secretos (`hockey`, `turkey`, `whiskey`, `lackey`, `donkey`, `jockey`; `monkey` ya está en la lista benigna) y, como la URL descargada es la ya oculta, la página que se pide es otra. Es el compromiso que fijó el dictamen («suelo + lista corta de excepciones»); lo anoto para que la skill del Plan 4 trate cualquier URL con `<redacted>` como «no verificable por URL».
- El informe dice «3 filas antiguas reancladas»: son 4 (`p3-2` ×2, `return redact_url_secrets(url, allow=…)` y `if m.start() < pos or not _is_secret_name(m.group(1), allow)`). Sin efecto.
- Doble codificación del delimitador (`api_key%253DSECRET`): la regla original tampoco lo ocultaba y ningún servidor lo lee como `key=`; no cuenta como regresión.
- Un nombre con la «K» del signo Kelvin (U+212A) lo casaba la regla original por `(?i)` unicode; no es un nombre real para ningún servidor. Sin efecto.

## Resumen por gravedad

- Critical: 0
- Important: 2 (I-1 delimitador `%3D` repetido, ya en d962b83; I-2 `%` suelto pegado al nombre, regresión de la ronda 3)
- Minor: 1 (M-1 huecos de prueba en la regla de secretos)

## Qué hice que no está en la tabla

- Comparación diferencial con la regla original sobre 161 nombres × 4 plantillas, 90 URL de sonda con estructura (nombres tras `%` suelto, `%3D` doble, anidadas, doblemente codificadas, con corchetes, `;`, `,`, `+`, `&amp;`) y los dos fuzz de 300.000 y 400.000 entradas; el mismo conjunto contra el prototipo del arreglo.
- Prueba de punta a punta con `main(["snapshot", …])` y la fixture `aapl_world` (fuera del worktree, con `-p conftest` y `PYTHONPATH`): stdout, fichero de corrida y `meta.json` de la caché; y con el log real de httpx contra un servidor local en `127.0.0.1`.
- Mutantes a mano propios: los cuatro de M-5 más variantes (sin `flock`, `except ValueError`, sin `.resolve()` solo con el fichero de CLI, mensaje de puerto antiguo) y los 17 de la regla de secretos de M-1.
- No leí la configuración real ni nada de `/mnt/c`; ninguna petición a internet. Raíz temporal `/home/josemi/.cache/va-pt/rr12c` borrada al terminar.

---

# Re-revisión ronda 4 (692a134..051b205, worktree `plan3-t12fix3`, HEAD 051b205)

Alcance: mis hallazgos de la ronda 3 (I-1 `%3D` encadenado, I-2 `%` suelto, M-1 huecos de prueba), el invariante dictado («un secreto no llega nunca al log, al fichero de corrida, a stdout ni a la caché, con ninguna codificación; ocultar de más vale») y las tres desviaciones del implementador. Worktree sin tocar (`git status` vacío antes y después). Raíz temporal `rr12d`.

## Veredictos

- **Cumplimiento: PARCIAL.** Los tres puntos de la ronda 3 están arreglados y probados (abajo). Pero el invariante dictado no se cumple del todo: hay URL cuyo secreto llega a los cuatro destinos (log, fichero de corrida, stdout y `meta.json`), ver I-1. Es un agujero que la regla original también tenía, no una regresión, pero la docstring de `redact_url_secrets` y el informe prometen «cuantas veces esté codificado».
- **Calidad: CAMBIOS.** La reescritura es buena (lineal, sin lookbehind, sin regresiones frente a la regla original, URL normales intactas). Queda un Important con arreglo pequeño y dos Minor.

## Estado de los puntos de la ronda 3

| Punto | Estado | Cómo lo comprobé |
|---|---|---|
| I-1 `%3D` encadenado | **ARREGLADO** | `_assignments` parte cada racha en cada `%3D`; en la 692a134 fugan 16902 de 20000 casos estructurados y en la 051b205, 0 |
| I-2 `%` suelto o mal formado antes del nombre | **ARREGLADO** | `_NAME_RUN` corta en el `%` suelto; ni `?a=%zzapi_key=S`, ni `?x=1%api_token=S`, ni `?%api_key=S`, ni nombres doblemente codificados tras `%` suelto fugan |
| M-1 huecos de prueba | **ARREGLADO** | `authorization`, `pwd`, `passwd`, terminaciones `secret` y `password`, `_VALUE_END` con comilla y con espacio: los 7 mutantes que dejé vivos ahora mueren (3, 3, 3, 4, 2, 2 y 2 pruebas fallan) |

## Puerta

| Comprobación | Resultado |
|---|---|
| Suite completa (`VALOR_REQUIRE_GOLDEN=1`) | 3073 passed (1056 s) |
| `ruff check -q .` | limpio |
| `mutate.py --task p3-12` (copia de HEAD) | 79/79 KILLED (71 por aserción, 8 por error) |
| `mutate.py --task p3-2` | 12/12 KILLED |
| `anchors.py HEAD` | 1041 filas, 0 malas |
| `git status --short` en el worktree | vacío |

## Hallazgos

### Important

**I-1. El final del valor se busca en la lectura decodificada: un escape que solo es delimitador una vez decodificado corta el valor y la cola del secreto llega a los cuatro destinos** — `src/valor/http.py:145` (`spans += [(starts[a], ends[b - 1]) for a, b in _secret_values(reading, allow)]`) y `:106` (`_VALUE_END.search(text, after)` sobre la lectura) — **CONFIRMADO**.

`_decode` decodifica todos los escapes de golpe. Si el nombre o el `=` están codificados más veces que un delimitador del valor (`%20`, `%26`, `%22`, `%27`, `%0A`, `%A0`…), en la lectura en que el nombre se ve ya hay un espacio o un `&` de verdad, el valor acaba ahí, y los `starts/ends` devuelven ese corte al texto escrito, donde esos tres caracteres seguían siendo `%20`. El resto del valor queda a la vista. La lectura como está escrita no lo cubre porque ahí el nombre no se ve.

Entradas (`SUPERSECRET` es la cola del secreto; salidas de `redact_url_secrets`, que es lo que usan `check_url` y `RedactingFilter`):

| Entrada | Salida |
|---|---|
| `https://e.com/d?api_key%253Dab%20SUPERSECRET&z=1` | `…api_key%253D<redacted>%20SUPERSECRET&z=1` |
| `https://e.com/d?api_ke%2579=ab%20SUPERSECRET&z=1` | `…api_ke%2579=<redacted>%20SUPERSECRET&z=1` |
| `https://e.com/d?password%253Dab%26SUPERSECRET&z=1` | cola tras `%26` a la vista |
| `https://e.com/d?api_ke%2579=ab%22SUPERSECRET` | cola tras `%22` a la vista |
| `sig%253D%0ASUPERSECRET`, `s%2569g=%27SUPERSECRET`, `p%2577d=%20SUPERSECRET` | **todo** el valor a la vista (en la lectura decodificada el valor sale vacío y `end_found > after` no lo emite) |

Punta a punta: `main(["snapshot", url, "--run", …])` con transporte falso y las cuatro primeras URL: la cola aparece en **stdout, fichero de corrida, URL pedida y `meta.json` de la caché** (4 de 4); el filtro del log, igual:
`HTTP Request: GET https://e.com/d?api_key%253D<redacted>%20SUPERSECRET&z=1 "HTTP/1.1 200 OK"`.

Cuándo ocurre: el escape del delimitador tiene que estar codificado menos veces que el nombre o que el `=` (profundidad del delimitador < profundidad máxima del nombre/`=`). Las URL anidadas «bien hechas» (todo codificado las mismas veces, p. ej. `next=…%3Fapi_key%3Dab%2520cd`) quedan cubiertas, y por eso las 5 baterías de la ronda anterior no lo vieron: en el fuzz T-nivel clasifiqué estos casos como «artefactos del generador de profundidad mezclada» (8505 de 262530, p. ej. `==ke%2579=ab%20SUPERSECRET"=`), y con el invariante dictado esa clasificación era demasiado generosa: son esta clase. Mis oráculos diferenciales también la ignoraban porque la regla original tampoco la ocultaba en ninguna lectura. No es una regresión, y es poco realista (nadie codifica el nombre dos veces y el valor una), pero rompe el invariante tal como está dictado.

Medida: generador `fuzz6` (nombre secreto codificado a profundidad 0..4 por carácter, `=` a 0..3, escape de delimitador a 1..4, envoltorios `next=`/`x=`): **24693 de 100000 fugan en 051b205**; `fuzz5` (rejilla nombre × `=` × delimitador × profundidades): fuga en las celdas con el delimitador del valor menos codificado que el nombre o que el `=` (en la rejilla probada, nunca con delimitador codificado 4 o más veces).

Arreglo propuesto (probado en una copia fuera del worktree): para las lecturas decodificadas, el valor empieza en `starts[a]` y acaba en el primer delimitador **literal** del texto tal como está escrito (nunca en uno que solo lo sea decodificado), y se emite también cuando en la lectura decodificada queda vacío:

```python
spans = list(_secret_values(text, allow))
delimiters = [m.start() for m in _VALUE_END.finditer(text)]   # una vez; bisect después: sigue lineal
...
for a, b in _secret_values(reading, allow, keep_empty=True):   # keep_empty: emitir (after, end_found) aunque after == end_found, si after < len(reading)
    i = bisect.bisect_left(delimiters, starts[a])
    end = max(ends[b - 1] if b > a else 0, delimiters[i] if i < len(delimiters) else len(text))
    if end > starts[a]:
        spans.append((starts[a], end))
```

Resultado de la copia: `fuzz6` 100000 casos, **0 fugas** (frente a 24693); `fuzz5`, 0; las 4 URL de punta a punta, 4/4 limpias (stdout, corrida, URL pedida, caché) y el filtro del log oculta la cola; 150000 casos diferenciales contra la regla original (G1, G2, G3), 0 regresiones; 58 URL de SEC/IR escritas a mano y 60000 aleatorias siguen **idénticas**; las 344 pruebas de `test_http.py`+`test_snapshots.py`+`test_snapshot_cli.py` pasan salvo `test_the_end_of_a_value_is_looked_for_once_per_value_not_once_per_name_in_it`, que sustituye `_VALUE_END` por un envoltorio con solo `.search` y habría que adaptar a `finditer` (o contar las búsquedas de otra forma). Cuesta sobreocultar de más cuando el valor anidado lleva un delimitador de la URL interior (`next=…api_key%3Dab%26page%3D2&otro=1` oculta también `%26page%3D2`): aceptable según el dictamen.

Pruebas que faltan y que mueren sin el arreglo: las cuatro URL de arriba (en `tests/secret_urls.py`, `LEAKY_URLS`, que ya recorren el filtro, `check_url` y la CLI) más una de valor que empieza por escape (`sig%253D%0ASUPERSECRET`).

### Minor

**M-1. Huecos de prueba: cuatro mutantes a mano propios sobreviven (12 probados, 8 mueren)** — **CONFIRMADO** (copia limpia de HEAD, `test_http.py` + `test_snapshots.py` + `test_snapshot_cli.py`, 344 pruebas).

| Mutante | Qué no fija ninguna prueba | Peso |
|---|---|---|
| H11 `_ESCAPE` solo con hex en mayúscula | un escape en minúscula que queda tras la 4.ª decodificación: `%252525256bSUPERSECRET` → HEAD `<redacted>`, mutante sin tocar; en 60000 URL anidadas con hex en minúscula, el mutante deja a la vista el secreto en 4 | real pero sin caso de URL normal: añadir esa entrada |
| H15 `allow` descartado en las lecturas decodificadas | un parámetro benigno anidado se ocultaría (`next=https%3A%2F%2Fa.b%2F%3Fsortkey%3Dasc%26p%3D2` hoy sale intacto en `check_url`): sobreocultar, no fuga | añadir ese caso a las pruebas de `check_url` |
| H16 `<` en vez de `<=` al fundir tramos | dos ocultaciones pegadas salen como `<redacted><redacted>` | cosmético |
| H17 `_DECODINGS = 5` | el 4 exacto | equivalente en seguridad: más decodificaciones solo mueven el corte a la lectura de reserva |

Mueren: H1 (cortar también en `#`), H2 (cortar en `%26`), H10 (`%3D` sensible a mayúsculas), H12 (`_NAME_RUN` solo mayúsculas), H18 (`_DECODINGS = 1`), H19 y H20 (reserva que no cubre hasta el final), H21 (sin `unquote` del nombre).

**M-2. Sintaxis fuera de la codificación porcentual que ninguna de las dos reglas oculta** — **CONFIRMADO**, no es regresión (la original tampoco). Fugan: nombres con corchetes (`token[]=S`, `api_key[0]=S`, `filter[api_key]=S`, también `%5B%5D`), `=` como entidad HTML (`&#61;`, `&#x3D;`), `=`, `%u003d`, `=` de ancho completo y `api_key:S`. No son codificaciones de una URL real (los destinos guardan la URL que se pide), por eso las dejo en Minor; si el coordinador las incluye en «cualquier codificación», lo más barato es admitir grupos `[…]` tras la racha del nombre en `_assignments` (y mirar cada nombre del grupo). Las comillas y el `\xA0` literales dentro de un valor (`password=ab'S`) cortan el valor igual que antes; es una decisión de diseño (la línea de log `"…key=abc"`), la mantengo fuera.

## Las tres desviaciones del implementador

1. **No cortar en `#`: correcta.** `key=#SECRET` es un valor que empieza por `#`; si se cortara, no se ocultaría nada. El mutante H1 muere con una prueba. Un fragmento real tras el valor (`key=abc#frag`) queda ocultado de más, que es lo aceptado.
2. **Hasta 4 decodificaciones y luego ocultar hasta el final: correcta.** Todo lo que no se detecta en 4 lecturas lleva un escape sin decodificar delante de su valor, y la lectura de reserva lo cubre; probé 5832 combinaciones de profundidad 0..8 (nombre × `=`): 0 fugas. H18, H19 y H20 mueren; H17 es equivalente. Cuesta sobreocultar más de 4 niveles, que es lo dictado. El caso tipo `%252525256bSUPERSECRET` (escape en minúscula tras la 4.ª lectura) lo cubre la reserva, pero ninguna prueba lo fija (M-1, H11).
3. **`%2pwd=` leído como el nombre `2pwd`: coherente.** Python `unquote`, PHP `urldecode`, `querystring.unescape` dejan `%2p` tal cual, y Java o `decodeURIComponent` lanzan error: ningún decodificador común lo lee como `pwd`. Con `%` suelto, los nombres de la lista cerrada exacta (`pwd`, `passwd`, `sig`, `auth`, `authorization`, `tokenid`) pegados al resto (`%2sig=`) no se ocultan; los del suelo (`…key`, `…token`, `…secret`, `…password`, `…signature`) sí. La regla original nunca ocultó `pwd`/`sig`/`auth`, así que no es regresión. Nota, sin contar.

## Lo que sí aguanta (para que no se repita)

- **Regla original, 300k + 400k + 400k casos** (G1, G2 y G3 anidados/mal formados): 0 regresiones en profundidad 0, y con oráculo multi-decodificación (la regla original oculta SECRET en alguna de k ≤ 6 lecturas ⇒ ninguna lectura j ≤ 8 de la salida lo muestra): 0 fugas en 250k de cada gramática, 300k estructurados y 150k con `allow`. Fuerza de la batería: en la 692a134 fugan 16902 de 20000 estructurados y 328 de 559 del oráculo G3; en la 051b205, 0 y 0. **Esa batería no ve la clase de I-1** porque la regla original tampoco la cubre en ninguna lectura (lección: el oráculo «lo que ocultaba la regla original» es un suelo, no el invariante).
- Punta a punta, 150 URL difíciles por `main(["snapshot", …])` (stdout, stderr, URL pedida, corrida, `*.json` y `*.txt` de la caché): 0 fugas; solo caen las del I-1.
- URL normales: 58 de SEC/IR a mano y 60000 aleatorias (valores codificados, `next=` anidado, fragmentos) salen **idénticas** por `redact_url_secrets`, `check_url` y el filtro del log.
- Linealidad: relación del tiempo de CPU al multiplicar el tamaño por 8: 5,5 a 16,6 en 20 formas (cuadrático sería 64); las peores, 1,4 a 4 s con 800 mil caracteres en una máquina cargada.

## Notas (sin contar)

- `valor.redact._EMAIL` es cuadrática (código del Plan 1; el implementador midió ~3 s con 20 mil caracteres) y se aplica después de la regla de URL en el filtro del log. Es denegación de servicio, no fuga.
- Los nombres que acaban en `key`/`token` y no son secretos (`hockey`, `turkey`…) siguen ocultándose de más en `check_url` (aceptado).

## Resumen por gravedad

- Critical: 0
- Important: 1 (I-1 el final del valor se busca en la lectura decodificada)
- Minor: 2 (M-1 cuatro mutantes vivos; M-2 sintaxis fuera de la codificación porcentual)

## Qué hice que no está en la tabla

- Todo el fuzz diferencial contra la regla original (`git show` del `_QUERY_SECRET` anterior a la ronda 2) con mis casos de 300k/400k más una gramática nueva de anidados y mal formados (G3), el oráculo multi-decodificación, generadores estructurados por carácter, rejillas de profundidad (`deep`, `fuzz5`) y el generador de valor con escape de delimitador (`fuzz6`, el que encontró I-1).
- 12 + 7 mutantes a mano sobre `http.py` en una copia de `git archive HEAD` (los 12 en M-1; los 7 de la ronda 3 mueren) y una prueba de equivalencia de H11 con 60000 URL anidadas.
- Prueba de punta a punta con la fixture `aapl_world` en una copia fuera del worktree, comprobando stdout, stderr, URL pedida, fichero de corrida y caché.
- Medida de linealidad por forma y comprobación de las URL normales.
- Prototipo del arreglo de I-1 en una copia fuera del worktree, con las mismas baterías.
- No leí la configuración real ni nada de `/mnt/c`; ninguna petición a internet; el worktree sin tocar. Raíz temporal `/home/josemi/.cache/va-pt/rr12d` borrada al terminar.
