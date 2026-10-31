# Task 17 — informe

Estado: DONE.

- Creados `src/valor/esef/fixtures.py`, `tests/test_capture_esef.py`, `tools/capture_esef.py`; añadidas 8 filas `p5-17` al final de `tools/mutations.toml`.
- Aplicado tal cual el plan: las 12 pruebas pasan, las 8 filas mueren (7 por aserción, 1 por error, 0 desconocidas).
- Adaptaciones: ninguna. Las anclas del plan (`USER_AGENT` de esef.client, `ClientError`, `ReportError`, `seed_cache`, `load_tool`, `esef_support`) existen y encajan con los cambios de las rondas de revisión sin tocar nada.
- Filas de otras tareas: no modificadas; todas las `old` aparecen exactamente una vez (2044 filas comprobadas).
- Sin red: la herramienta solo se ha probado con transporte falso; la captura real es la Task 21.
- Rojo: comprobado retirando `fixtures.py` (error de colección) antes de dejarlo.
- Puerta: pytest completo 5323 passed in 477.74s; ruff sin salida.

## Ronda de correcciones (revisión task-17-review.md)

- M1: el User-Agent se fija con `== USER_AGENT`. M2: 403 y 429 paran la captura (exit 1, no se pide nada más, no se escribe nada y se conserva la anterior). M3: la captura offline comprueba paquetes, ISINs/registro de GLEIF y `:package == ok`; pruebas nuevas del camino FINDING y de «no consolidated report».
- L1: `trim_report` parte por `"\n"` como `html_to_text` (prueba con U+2028, U+0085 y \x0b). L2: `BadZipFile` y `AttributeError` dan mensaje con el filing (`while reading ...`), exit 1, sin traceback; sin flag de omisión (un filing malo sigue abortando). L3: se aparta la captura anterior y su CAPTURED.txt, se instala el registro nuevo y el último paso es el intercambio de `cache`; ante un fallo se restauran ambos (pruebas con y sin registro previo, y fallo al colocar el registro). L4: `--as-of` debe ser exactamente `YYYY-MM-DD`.
- Filas `p5-17`: 14 nuevas (los 9 supervivientes más cuatro de L1/L2/L3/L4 y la restauración del registro). Re-anclada la fila propia «the frozen report loses part of the text» a `.split("\n")` (mismo nombre e intención). Una primera pasada dejó vivo el mutante `installed`; se añadió el caso sin registro previo.
- Puerta: pytest 5338 passed in 500.23s (0:08:20); ruff sin salida; mutate p5-17: todas KILLED, `KILLS by assertion 17, by error 5, unknown 0`; 2058 filas con `old` una sola vez; git status limpio.
