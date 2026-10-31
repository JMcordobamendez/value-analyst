# Revisión de la ronda de arreglos C1 (Plan 5 Tasks 1, 3 y 4), worktree /home/user/wt-c1, 33d4773..285434f

## Veredicto: APROBADA (0 bloqueantes, 0 importantes, 3 menores/informativos)

Los tres bloques de requisitos del controlador están cumplidos y cada test protege su arreglo. No he visto regresiones. Los hallazgos son de endurecimiento y no impiden el cierre.

## Comprobación por tarea

### T1 (mapping_ifrs.toml:99-104, tests/test_mapping_ifrs.py:112-127)
- `dps` queda: `DividendsRecognisedAsDistributionsToOwnersPerShare` (sin J), `...OfParentPerShare` (J) y el propuesto (J). Correcto.
- `test_the_judgement_marks_of_the_wider_fallbacks_are_pinned_line_by_line` fija las marcas J de las 7 líneas que el informe original dejaba sin test (`amort_other`, `restricted_cash`, `capex_ppe`, `da_total`, `pension_deficit`, `sbc`, `dps`). El segundo test fija el orden y los dos nombres.
- Las mutaciones nuevas de p5-1 (J de amortización, de efectivo restringido, de remuneración y de dps del matriz) mueren todas por aserción. Quedan 10 filas.
- Sin hallazgo. Sigue sin poderse validar el nombre contra la taxonomía real (no hay red); el cambio es coherente con lo que el revisor anterior recordaba.

### T3 (src/valor/esef/report.py:140-168, 183-186; tests/test_esef_report.py:168-226)
- `dimensions` que no es objeto: se salta en el `Counter` (l.145-147) y en el bucle (l.158-160). Probado con `[1]`, `None`, `"text"`, `5`; si solo hay hechos así, el resultado es `no_lei`.
- Espacios de nombres no cadena: ahora dentro del `try` inicial (l.140-141), da `ReportError not_xbrl_json`. Probado con 5, None, lista.
- `OverflowError`: capturado en las dos rutas (l.167 y l.186). El hecho queda en `unreadable` y un informe sin otro periodo anual da `no_annual_period`.
- Unidad nula: `dims.get("unit") is None` se salta. Corrige además el caso de la unidad "None".
- Fronteras 299/300 y 400/401 días: test parametrizado correcto. Los 299/401 dan `no_annual_period`, los 300/400 se leen.
- Los tres mutantes nuevos (dimensiones, espacios de nombres, overflow) mueren, pero por error (`AttributeError`, `OverflowError`), no por aserción. Es lo esperable: el defecto original ES la excepción, y el test falla igual. Son 14 filas p5-3.

Elección saltar frente a lanzar: es razonable para un hecho suelto (un informe real con un hecho corrupto no debe tirarse entero) y los casos de informe entero corrupto sí lanzan `ReportError`. Pero el salto es silencioso, ver hallazgo 1.

### T4 (src/valor/esef/client.py:129-141, 204; tests/test_esef_client.py:197-221)
- Cualquier fallo en una página posterior a la primera da `ClientError esef_unreadable` con la URL de la página. Antes se perdía en silencio (404 -> `[]`). La primera página sigue propagando `FetchError` (el 404 se sigue leyendo como "no indexado"). Verificado con test de 404 y de 500 en la página 2.
- Un 200 no JSON ya no se queda en caché: `_pages` usa `get_json`, que evicta la entrada. El test pide dos descargas (`site.asked.count(url) == 2`) y falla si se vuelve a `fetcher.get(...).body` (lo he comprobado cambiándolo a mano: 1 failed, restaurado).
- Comentario de `date_added` en l.204. Correcto.
- Mutaciones p5-4: 13 filas (12 por aserción, 1 por error), incluidas las dos nuevas (página posterior y 404 posterior).

## Hallazgos

1. **Menor** — `src/valor/esef/report.py:158-160` (hecho saltado sin rastro). Un hecho con `dimensions` no objeto, o con `unit: null`, se descarta sin contarlo en ningún sitio: no entra en `unreadable`, ni en `null_facts`, ni en `dimensional`. Por contraste, `value: null` sí se cuenta. Si un hecho numérico real llega con `unit: null` (dato corrupto en el registro), es un hueco invisible: el informe sale "limpio".
   - Arreglo: contar los saltados por forma (por ejemplo un `malformed: int` en `EsefReport`, o una línea en `unreadable` como `"<concept>: skipped, dimensions/unit malformed"` cuando el hecho tiene `value` no nulo). Test: reutilizar los casos existentes y comprobar el contador. No bloquea: ningún consumidor actual lo lee, así que se puede dejar para la Task que muestre `unreadable`.

2. **Menor** — `src/valor/esef/client.py:134-139` (señal frágil y pérdida de `SourceRefused`).
   - (a) La condición `"not valid JSON" not in str(exc)` es un texto de `http.py:307`. Existe una señal más sólida: `get_json` hace `raise FetchError(...) from exc` con `exc` un `ValueError` (`JSONDecodeError`), así que `isinstance(exc.__cause__, ValueError)` distingue "no es JSON" sin depender de la redacción. Aún mejor, una subclase `NotJson(FetchError)` en `http.py`, igual que ya existen `EmptyBody`, `OfflineMiss` y `SourceRefused`; `_pages` haría `except NotJson`. El test actual lo protegería sin cambios (usa un cuerpo no JSON real) y el riesgo si cambia el texto es que una primera página no JSON salga como `FetchError` en vez de `ClientError`, y que ningún test lo avise salvo el de 200 no JSON.
   - (b) En una página posterior a la primera se envuelve TODO `FetchError`, también `SourceRefused` (403/429), que `cli.py:889`, `pipeline.py:180`, `fx.py:103` y `sec/client.py:161` capturan para parar sin reintentar. Convertida en `ClientError` esa señal se pierde. Es un caso estrecho (rechazo en la página 2), pero el arreglo es de una línea: `except SourceRefused: raise` antes del `except FetchError`.
   - Con la subclase de (a), la lógica queda: primera página, propagar salvo `NotJson`; posteriores, envolver salvo `SourceRefused`.

3. **Informativo** — `src/valor/esef/client.py:204` y `filings()` l.~165: `date_added` sigue comparándose como texto (ahora con comentario, como se pidió) y el 404 sigue detectándose por `"HTTP 404"` en el mensaje. Misma recomendación que en el punto 2 (atributo `status` o subclase), fuera de alcance.

## Cifras vistas (en /home/user/wt-c1, PYTHONPATH=src, raíz temporal /home/user/tmp-rrc1, `VALOR_REQUIRE_GOLDEN=1`)
- Tests de las tareas 1-4 (`test_mapping_ifrs`, `test_chart_closure`, `test_esef_report`, `test_esef_client`, más `test_esef_probe`): 90 passed en 1.26 s. Suite completa omitida.
- `ruff check -q --extend-exclude .handoff .`: sin salida, exit 0.
- `mutate.py --task p5-1`: 10 KILLED (10 aserción, 0 error, 0 unknown).
- `mutate.py --task p5-3`: 14 KILLED (11 aserción, 3 error, 0 unknown).
- `mutate.py --task p5-4`: 13 KILLED (12 aserción, 1 error FetchError, 0 unknown).
- Comprobación de unicidad de `old` (tomllib): 1915 filas, 0 incorrectas.
- `git status --short`: 0 líneas, antes y después. Raíz temporal borrada. No he hecho commit.

---

## Re-revisión 2 (285434f..dfafdf9)

### Veredicto: APROBADA (0 hallazgos)

1. **Hechos saltados con rastro** (`report.py:159-167`): dimensiones que no son objeto dejan `"a fact: its dimensions are not an object, skipped"` y unidad nula deja `"<concepto>: its unit is null, skipped"` en `unreadable`. Los tests lo fijan con igualdad exacta de la lista. Un hecho sin clave `unit` sigue siendo texto y se ignora, como antes. Dos mutantes nuevos (quitar cada traza) mueren.
2. **`NotJson(FetchError)` por tipo** (`http.py:40-43`, `:312`; `client.py:132-141`): `_pages` ya no mira el texto. Orden de los `except`: `SourceRefused`, `NotJson` (ClientError en cualquier página), `FetchError` (primera página propaga, posteriores envuelven). Al ser subclase de `FetchError`, el 404 de la primera página sigue yendo por la rama correcta.
3. **`SourceRefused` sin tocar** en páginas posteriores: el test con 429 en la página 2 exige `SourceRefused`; otro test comprueba que el no-JSON da `ClientError` con `__cause__` `NotJson`. Mutante que quita el `except SourceRefused` muere.
4. **Filas reescritas**: la de unidad nula de p5-3 (`if False:` sobre `dims["unit"] is None`) y la de primera página de p5-4 (`if True:` en lugar de `number == 0`) siguen matando lo que protegían (un 404 de la primera página leído como `ClientError` rompe el test del `[]`). Mutación nueva de `http.py` (NotJson -> FetchError) también muere.
5. **Otros usuarios de `get_json`**: en `src/` solo lo llama `esef/client.py`. Los demás son `tests/test_http.py` (7 llamadas), que pasan; los que esperan `FetchError` siguen valiendo por ser `NotJson` subclase.
6. Observación sin acción: `http.py:312` (`raise NotJson(...`) dejó la línea de continuación del f-string con una sangría distinta a la del paréntesis; ruff no se queja. Es solo estética.

### Cifras vistas (raíz temporal /home/user/tmp-rrc1, PYTHONPATH=src, VALOR_REQUIRE_GOLDEN=1)
- `test_esef_report` + `test_esef_client` + `test_http` + `test_esef_probe`: 296 passed.
- `ruff check -q --extend-exclude .handoff .`: limpio, exit 0.
- `mutate.py --task p5-3`: 16 KILLED (13 aserción, 3 error, 0 unknown).
- `mutate.py --task p5-4`: 16 KILLED (13 aserción, 3 error, 0 unknown). Sale la misma línea de resumen que p5-3; revisado a mano, en ambos casos hay 16 `KILLED` y ningún superviviente.
- Unicidad de `old`: 1920 filas, 0 incorrectas.
- `git status --short`: 0 líneas. Raíz temporal borrada. Sin commit.
