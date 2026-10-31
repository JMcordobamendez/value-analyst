# Revisión Task 6 (gleif.py), rama feat/plan5-t6

## 1. Veredicto: APROBADA

Sin hallazgos bloqueantes ni importantes. 0 críticos, 0 importantes, 4 menores (informativos).

El código de `src/valor/gleif.py` es idéntico al del plan. Las 7 pruebas del plan están tal cual, más una añadida (429 en `record`). Las 5 filas `p5-6` son las del plan.

## 2. Hallazgos

1. MENOR, `src/valor/gleif.py:81` (`URL_SEARCH`, `page[size]=20`). `search` lee solo la primera página y no avisa si hay más candidatos. La spec dice que la ambigüedad se muestra a Josemi, y aquí la lista puede ir truncada sin señal. Es el comportamiento del plan. Arreglo, si se quiere: la CLI (Task 14) debe decir "se muestran los 20 primeros", o `search` debe devolver una marca de truncado cuando exista `links.next`.
2. MENOR, `gleif.py:70-77` y `gleif.py:100-108`. La robustez ante JSON:API malformado no es total. `legalAddress` como texto da `AttributeError` en `.get` (no se captura, solo `KeyError` y `TypeError`). En `isins`, `data["data"]` nulo, `links` que no sea un diccionario o un `next` que no sea texto escapan como `TypeError` o `AttributeError` en vez de `GleifError("gleif_unreadable")`. GLEIF no devuelve esas formas en la práctica. Arreglo: capturar `(KeyError, TypeError, AttributeError)` o validar los tipos.
3. MENOR, `gleif.py:90`. El 404 se detecta por el texto `"HTTP 404"` del mensaje de `FetchError`. Es frágil, pero es la convención del cliente ESEF y el propio informe la deja fuera de alcance. El mensaje de `http.py:128` es `f"{url}: HTTP {status}"`, así que hoy funciona. `OfflineMiss` y los demás `FetchError` se propagan, lo cual es correcto. Arreglo futuro: atributo `status` en `FetchError`.
4. MENOR, `User-Agent`. `gleif.py` no fija ninguno: usa el del `CachedFetcher` que le pasen. Correcto para un cliente que recibe el fetcher. El criterio "UA propio y nunca el contacto de la SEC" se comprobará en la Task 14, cuando la CLI construya el fetcher. Hoy no existe ninguna referencia a la dirección de la SEC en `gleif.py`.

## Verificaciones (todas por mí mismo)

- Forma JSON:API: `data[].attributes.lei`, `entity.legalName.name`, `entity.legalAddress.country`, `entity.status`, y `links.next` para paginar `/isins`. Todo se lee bien.
- Nombres: solo `legalName`. `otherNames` y las transliteraciones se ignoran, que es lo correcto. `search` normaliza los espacios y los codifica con `quote`.
- ISIN sin LEI: `by_isin` devuelve `[]` si GLEIF contesta 200 con `data` vacío. Si contestara 404, propagaría `FetchError`. Es el plan, y la API real devuelve 200 con lista vacía.
- LEI no encontrado: 404 da `None` (probado). 403/429 propagan `SourceRefused` sin ser leídos como "desconocido" (prueba añadida). `by_isin`, `search` e `isins` propagan todos los `FetchError`.
- Validación: `is_isin` e `is_lei` (con dígito de control) antes de pedir nada. Los ISIN de la respuesta se filtran por validez. El LEI de un registro que no pasa el control da `gleif_unreadable`, no un candidato. Una página siguiente fuera de `API` es error. Hay tope de 10 páginas.
- Toda la HTTP pasa por `CachedFetcher.get`, con 7 días de caché. `gleif.py` no importa `httpx`.
- Sin red en las pruebas: transporte falso. La prueba añadida usa `fetcher._transport`, un atributo privado, pero solo dentro de la prueba.
- Mutaciones propias fuera de las filas (cada una hizo fallar la prueba): el 404 pasa a ser `if True` (cualquier error da `None`), `search` sin normalizar espacios, `isins` sin ordenar, y `country` descartado. Las pruebas detectan implementaciones erróneas.
- Filas p5-6: significativas. Las tres que mueren por aserción comprueban el contenido. Las dos que mueren por error son aceptables. La fila 1 (ISIN mal escrito) muere con `FetchError` porque el transporte falso contesta 404 a la URL no preparada, mientras la prueba espera `GleifError`; eso demuestra que la comprobación previa se saltó y que se intentó pedir. La fila 4 (página en otro host) muere igual, por un `FetchError` de example.com en lugar del `GleifError` esperado. Ninguna muere por un fallo ajeno (sintaxis o importación). Lo que se pierde es solo la precisión del mensaje, así que las acepto, como prevé el plan (3 por aserción, 2 por error).
- Tampoco hay fila para "403/429 se lee como LEI desconocido", pero la prueba añadida lo cubre (verificado con mutación manual). No es obligatorio.

## 3. Cifras de la puerta (vistas por mí)

- `tests/test_gleif.py`: 8 passed in 0.06s.
- `ruff check -q --extend-exclude .handoff .`: sin salida (código 0).
- `mutate.py --task p5-6`: 5 KILLED, `KILLS by assertion 3, by error 2, unknown 0`.
- Unicidad de `old` en `tools/mutations.toml`: 1935 filas, 0 incorrectas.
- `git status` limpio al terminar. Raíz temporal `/home/user/tmp-rv6` borrada. Suite completa omitida, por indicación.

# Re-revisión (head 85e894f, diff 40b57ad..85e894f)

Veredicto: APROBADA. 0 críticos, 0 importantes, 2 menores informativos.

## (a) Formas JSON malformadas: arreglado
- `_record` valida que el registro, `attributes`, `entity`, `legalName` y `legalAddress` sean objetos (gleif.py:48-63). Un elemento sin `attributes` da `KeyError`, que ya se capturaba. `_read` exige `data` como lista o dict, `links` como dict o ausente y `links.next` como texto o nulo. `_records` e `isins` exigen que `data` sea una lista. Todo termina en `GleifError("gleif_unreadable")`.
- Las pruebas parametrizadas (4 registros y 4 respuestas) comprueban el código `gleif_unreadable` tanto por `by_isin` como por `record` o `isins`.
- Mutación nueva "dirección como texto": muere por `AttributeError`. Es significativa, porque sin la comprobación escapa exactamente el error que se quería evitar. Aceptable.
- Menor 1, residual: en `isins` (gleif.py:~129) un elemento con `attributes` que sea texto o una lista aún da `AttributeError` en `.get`. La API real no lo hace. Arreglo: `isinstance(attrs, dict)`.

## (b) `Candidates` (subclase de list con `.more`)
- `more` sale de `links.next` y la fila "found.more = False" muere por aserción. Significativa. `search(" ")` devuelve `Candidates()` con `more` False (probado).
- Comprobado con un script: la igualdad con una lista funciona (`== [LeiRecord]`), pero `.more` no entra en la igualdad, así que `Candidates(...) == []` no distingue truncado de completo. El pickle conserva `.more` y la clase. `copy.copy` también. `json.dumps` serializa como una lista, y solo falla por `LeiRecord`, como con una lista normal. Un corte (`c[:1]`) y `c + []` devuelven `list` y pierden `.more`.
- Menor 2: pérdida de `.more` al trocear o concatenar. Es seguro mientras Task 14 solo lo consuma tal cual, leyendo `.more` justo después de `search`. Si ese consumidor corta la lista (por ejemplo, los 5 primeros) antes de leer `.more`, lo pierde sin error.
- ¿Mejor una tupla (lista, bool)? Con un solo consumidor, una tupla sería algo más explícita y no tiene esos peligros de corte e igualdad. Pero la subclase mantiene la firma compatible con `list[LeiRecord]` y está probada. No lo exijo; lo dejo anotado para la Task 14: leer `.more` antes de manipular la lista.
- `by_isin` también devuelve `Candidates` (por `_records`) con `.more` posiblemente True. Es inofensivo, pero no se documenta.

## Cifras de la puerta (vistas por mí)
- `tests/test_gleif.py`: 17 passed in 0.09s.
- `ruff`: sin salida (código 0).
- `mutate.py --task p5-6`: 7 KILLED, `KILLS by assertion 4, by error 3, unknown 0`.
- Unicidad de `old`: 1937 filas, 0 incorrectas.
- `git status` limpio. Raíz temporal borrada.
