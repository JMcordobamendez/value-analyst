# Informe Task 6 (gleif.py: ISIN a LEI, nombre de un LEI y sus ISIN)

Estado: DONE. Rama feat/plan5-t6, worktree /home/user/wt-t6.

## Hecho
- `tests/esef_support.py`: `lei_record` e `isin_items` (anclas sin cambios respecto al plan).
- `tests/test_gleif.py`: las 7 pruebas del plan, vistas primero en rojo (`ModuleNotFoundError: No module named 'valor.gleif'`), más 1 prueba añadida (ver abajo).
- `src/valor/gleif.py`: tal como en el plan.
- `tools/mutations.toml`: 5 filas `p5-6`.

## Desviaciones
- Prueba extra `test_a_refused_request_is_not_read_as_an_unknown_lei`: un 429 en `record()` debe propagar `SourceRefused` sin cambios. El código del plan ya lo cumple: `record()` solo captura `FetchError` para comprobar `"HTTP 404"` en el mensaje y, si no coincide, hace `raise` (el mensaje de `SourceRefused` es 403/429, nunca 404). `_read` no captura `FetchError`, así que `by_isin`, `search` e `isins` también lo propagan. No se tocó el código; solo se fijó con la prueba. No se añadió fila de mutación (el plan fija 5 filas y su resumen 3/2).
- Nota para el futuro `NotJson(FetchError)`: GLEIF no depende del texto "not valid JSON"; parsea el cuerpo él mismo. Solo depende del texto "HTTP 404" (igual que el cliente ESEF; el hallazgo 3 del informe C1 lo deja fuera de alcance).
- Ninguna ancla se movió; no hizo falta adaptar nada.

## Puerta
- tests/test_gleif.py: 8 passed.
- ruff: sin salida.
- mutate p5-6: 5 KILLED, `KILLS by assertion 3, by error 2, unknown 0`.
- Unicidad de `old` en mutations.toml: 1935 filas, 0 incorrectas.
- Suite completa: 5171 passed in 453.63s (0:07:33).
- git status limpio; raíz temporal borrada.

## Ronda de arreglos (revisión APROBADA, hallazgos 1 y 2)
- (a) Formas JSON:API malformadas: `_record` valida que registro, `attributes`, `entity`, `legalName` y `legalAddress` sean objetos; `_read` exige `data` lista u objeto, `links` objeto y `links.next` texto; `_records` e `isins` exigen `data` lista. Todo da `GleifError("gleif_unreadable")`, nunca `AttributeError` ni `TypeError`. Pruebas: 2 parametrizadas (4 + 4 casos).
- (b) Tope de `search`: elegí que `search` devuelva `Candidates`, subclase de `list` con el atributo `more` (true si GLEIF da `links.next`). Es el cambio mínimo: sigue comparándose con una lista y los usos actuales no cambian. La CLI (Task 14) debe avisar "hay más candidatos" cuando `more` sea true.
- Filas nuevas p5-6 (dirección de texto; `more` forzado a falso): KILLED. Se dejan intactos el texto "HTTP 404" y el User-Agent.
- Cifras: tests/test_gleif.py 17 passed; ruff sin salida; mutate p5-6: 7 KILLED, "KILLS by assertion 4, by error 3, unknown 0"; unicidad de `old`: 1937 filas, 0 incorrectas; suite completa 5180 passed in 452.27s (0:07:32); git status limpio.
