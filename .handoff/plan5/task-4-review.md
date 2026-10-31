# Revisión independiente, Plan 5 Task 4 (cliente filings.xbrl.org), commit d5374aa

## Veredicto: APROBADA

Ningún hallazgo bloqueante ni de severidad media. Cuatro observaciones menores (3 bajas, 1 informativa), ninguna obliga a cambiar el commit.

## Qué se ha verificado

- Diff `HEAD~1..HEAD` leído entero (client.py, identifiers.py, esef_support.py, test_esef_client.py, mutations.toml) contra la Task 4 del plan, la spec y la decisión 0002.
- LEI: regex ASCII `[A-Z0-9]{18}[0-9]{2}` más MOD 97-10 (`int(...) % 97 == 1`). Correcto. Con los LEI reales de la decisión 0002 (Unilever, Pluxee, Sodexo, Inditex, Diageo) devuelve True.
- ISIN: regex y Luhn sobre las letras expandidas a números, con el dígito más a la derecha de la carga duplicado. Correcto. Con ISIN reales adicionales (DE000BAY0017, FR0000120073, NL0000235190, GB00B10RZP78, IE00B4BNMY34) devuelve True. Minúsculas, espacios o dígitos Unicode se rechazan.
- Orden por ejercicio: se agrupa por `report.fiscal_end` (el del informe), nunca por `api_period_end`. El test del gemelo GB/NL fija un `period_end` de API erróneo (2026-02-12).
- Elección: `(variant, date_added, filing_id)` y gana el último. Gana el mayor número de reenvío, luego la subida más reciente, luego el id. `error_count` se guarda y no interviene.
- Gemelos: comparación en `ifrs-full` con `Decimal` dentro de conjuntos (1.20 == 1.2, hay test). Las extensiones no se comparan. Las discrepancias se listan con las claves y los valores por id de filing. Solo entran hechos numéricos sin dimensión (lo garantiza `report.py`), así que las versiones de idioma no dan falsos positivos de texto.
- Fuera con motivo: `other_entity:<LEI>`, `parent_only`, `untagged`.
- Paginación: sigue `links.next`, lo pasa por `absolute` (rechaza hosts ajenos) y corta en `MAX_PAGES=20` con `esef_unreadable`. `absolute("//evil")` queda dentro del host, así que no hay escape.
- Errores: JSON roto o `data` que no es lista dan `ClientError("esef_unreadable")`. Fila ilegible, fecha inválida o `fxo_id` ausente también. LEI mal escrito da `usage` antes de pedir nada. 404 da lista vacía.
- Toda la HTTP pasa por `CachedFetcher.get` (lista a 7 días, por defecto). No hay `httpx` ni `requests` directos. Los tests usan un `Site` falso inyectado como `transport`, sin red.
- User-Agent: `EsefClient` no pone cabeceras; las pone el fetcher que se le pasa. No hay en el código ningún camino que use el contacto de la SEC. El `USER_AGENT` propio y su test son de la Task 14 (plan, líneas 76 y 105), fuera del alcance de la Task 4.
- Mutaciones p5-4: 11 filas. Todas mueren y significan algo.
  - Las dos del orden mueren con casos distintos: la de variante porque el gemelo `-1` se añadió antes, la del desempate porque GB, subido más tarde, precede a NL por id.
  - Las de LEI, ISIN, host ajeno, primera página, filtro de palabras y comodín mueren por separado.
  - La del comodín muere por `FetchError`, porque la URL distinta da 404 en el sitio falso. Es válido, aunque es "error" y no "assertion".

## Hallazgos

1. **Baja** — `src/valor/esef/client.py`, `filings()` (bloque `except FetchError`, ~l.139-143) junto con `_pages`. Un 404 en una página posterior a la primera descarta las páginas ya leídas y devuelve `[]`, que el llamador leerá como "no indexada".
   - Evidencia: `_pages` lanza `FetchError` al fallar `fetcher.get(url)` en la página 2, y `filings` convierte cualquier mensaje con "HTTP 404" en `[]`.
   - En la práctica es muy improbable (la página 2 la publica el propio registro), pero silenciaría un hueco.
   - Arreglo: solo tratar el 404 como vacío cuando falla la primera página (por ejemplo, un parámetro `first` en `_pages`, o capturar en la primera llamada). Test: página 1 con `next` y página 2 ausente, debe lanzar o propagar.

2. **Baja** — `client.py`, `choose_reports`, clave de orden. `date_added` se compara como cadena. Con el formato actual (`YYYY-MM-DD HH:MM:SS`) es cronológico, pero un cambio de formato en la API (`T`, zona horaria, microsegundos) lo rompería sin aviso.
   - Arreglo opcional: analizar con `datetime.fromisoformat`. Hoy es aceptable y está dentro del plan.

3. **Baja** — `client.py`, `_pages`. Usa `fetcher.get` y no `get_json`. Un 200 con cuerpo no JSON (página de mantenimiento, `{"errors": []}`) queda en caché hasta 7 días, y `get_json` lo habría evictado.
   - El error se informa bien en el momento, pero la siguiente llamada vuelve a fallar desde caché hasta que caduque.
   - Arreglo: borrar la entrada de caché al lanzar `esef_unreadable`, o usar `get_json`.

4. **Informativa** — `filings()` detecta el 404 por la cadena `"HTTP 404"` del mensaje de `FetchError`. Es frágil ante un cambio de redacción en `http.py`. Una subclase o un atributo `status` en `FetchError` sería más sólido. No es de esta tarea.

Observaciones de tests, no bloqueantes:
- `filing_item` usa `hash(fxo)` para el id (no determinista entre ejecuciones). Es inofensivo, porque el id no se lee.
- No hay test de 404 a mitad de paginación, de `next` absoluto ni del tope `MAX_PAGES`. Ninguna mutación lo exige.

## Cifras de la puerta (ejecutadas por mí, en /home/user/rv-t4, raíz temporal /home/user/tmp-rv4, PYTHONPATH=src)

- `pytest -q -p no:cacheprovider tests/test_esef_client.py` (con `VALOR_REQUIRE_GOLDEN=1`): 25 passed in 0.13s
- `ruff check -q --extend-exclude .handoff .`: sin salida, código 0
- `tools/mutate.py --task p5-4`: 11 KILLED (10 por assertion, 1 por error FetchError, 0 unknown)
- Comprobación de unicidad: 1905 filas de `tools/mutations.toml`, 0 con `old` distinto de una aparición
- `git status --short`: limpio. Raíz temporal borrada.
- Suite completa omitida, como se pidió.
