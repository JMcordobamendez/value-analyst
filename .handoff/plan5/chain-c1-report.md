# Informe de la cadena C1 (Plan 5, Tasks 1 a 4)

Árbol: /home/user/wt-c1, rama feat/plan5-c1. Cada tarea se aplicó tal cual está escrita en el plan, con las pruebas en rojo primero (confirmado el error de importación esperado en cada una) y un commit por tarea.

## Task 1: mapeo IFRS
- Adaptaciones: ninguna; todos los "sustituye" anclaron a la primera.
- Pruebas: 18 passed (`test_chart_closure.py` + `test_mapping_ifrs.py`). ruff sin salida.
- Mutaciones p5-1: 6 KILLED; "KILLS by assertion 6, by error 0, unknown 0".
- Commit: 6984876.

## Task 2: normalizador ESEF
- Adaptaciones: ninguna.
- Pruebas: 8 passed (`test_normalise_ifrs.py`). ruff sin salida.
- Mutaciones p5-2: 7 KILLED; "by assertion 6, by error 1, unknown 0" (coincide con lo esperado).
- Suite completa tras la Task 2 (VALOR_REQUIRE_GOLDEN=1): 5080 passed in 435.71s.
- Commit: 77beded.

## Task 3: lector xBRL-JSON
- Adaptaciones: ninguna.
- Pruebas: 21 passed (`test_esef_report.py`). ruff sin salida.
- Mutaciones p5-3: 10 KILLED; "by assertion 10, by error 0, unknown 0".
- Commit: 24d17d7.

## Task 4: filings.xbrl.org
- Adaptaciones: ninguna.
- Pruebas: 25 passed en `test_esef_client.py` (46 junto con `test_esef_report.py`). ruff sin salida.
- Mutaciones p5-4: 11 KILLED; "by assertion 10, by error 1, unknown 0".
- Suite completa tras la Task 4: 5126 passed in 436.56s.

## Comprobaciones comunes
- Comprobación de `tools/mutations.toml` (cada `old` aparece exactamente una vez): 1905 filas, 0 incorrectas tras la Task 4.
- `git status` limpio tras cada mutate. Sin bytecode en los commits.

## Ronda de arreglos
Un commit por tarea; cada prueba nueva falla antes del arreglo y pasa después (verificado).

- Task 1 (960b5db): `dps` pasa a `DividendsRecognisedAsDistributionsToOwnersPerShare` primero; el `...OfParentPerShare` queda de respaldo con J (y el propuesto sigue con J). Pruebas nuevas que fijan las marcas J de amort_other, restricted_cash, capex_ppe, da_total, pension_deficit, sbc y dps, y el nombre de dps: `test_mapping_ifrs.py` 14 passed. Filas p5-1 nuevas: 4 (amort_other, restricted_cash, sbc, dps de la matriz); p5-1: "KILLS by assertion 10, by error 0, unknown 0".
- Task 3 (a1e3211): `dimensions` que no es objeto se salta; espacios de nombres que no son cadenas dan `ReportError not_xbrl_json`; el periodo 0001-01-01 es un hecho ilegible (no `OverflowError`); unidad nula no es numérica; pruebas de frontera 299/300/400/401. `test_esef_report.py` 34 passed. Filas p5-3 nuevas: 4; p5-3: "KILLS by assertion 11, by error 3, unknown 0".
- Task 4 (a72ff6a): `_pages` usa `get_json`; un fallo de una página posterior a la primera (404 u otro) es `ClientError esef_unreadable`; el 404 de la primera sigue siendo "no indexada" (`[]`); un 200 que no es JSON es `ClientError` y se expulsa de la caché (b). Comentario sobre la comparación de `date_added` (c). `test_esef_client.py` 27 passed. Filas p5-4 nuevas: 2; p5-4: "KILLS by assertion 12, by error 1, unknown 0". Limitación: el no-JSON se detecta por el texto "not valid JSON" del `FetchError` de `get_json`.
- Comprobación de unicidad de `old`: 1915 filas, 0 incorrectas. ruff sin salida. Suite completa al final: 5143 passed in 445.90s. `git status` limpio.

## Segunda ronda de arreglos
Commit 9053a45, encima de 285434f (sin reescribir historia). Las pruebas nuevas fallan sin el arreglo (6 fallos comprobados).
- T3 (1): un hecho con `dimensions` que no es objeto, o con `unit: null` de la entidad del informe, deja una línea en `unreadable` ("a fact: its dimensions are not an object, skipped" / "<concepto>: its unit is null, skipped"). Pruebas existentes ampliadas. 2 filas p5-3 nuevas; la fila antigua de unidad nula se reescribió para el nuevo código. p5-3: "KILLS by assertion 13, by error 3, unknown 0".
- T4 (2): `NotJson(FetchError)` en `http.py` (como `EmptyBody`), lanzada por `get_json` y capturada por tipo en `_pages` (en cualquier página es `ClientError esef_unreadable`); se acabó el texto "not valid JSON". La fila antigua de la primera página se reescribió (`if number == 0:` por `if True:`).
- T4 (3): `SourceRefused` en cualquier página se propaga sin envolver. Una prueba nueva cubre este caso y el del tipo `NotJson`. 3 filas p5-4 nuevas. p5-4: "KILLS by assertion 13, by error 3, unknown 0".
- Unicidad de `old`: 1920 filas, 0 incorrectas. ruff sin salida. Suite completa: 5144 passed in 631.47s. `git status` limpio.
