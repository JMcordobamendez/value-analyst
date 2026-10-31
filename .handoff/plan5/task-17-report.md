# Task 17 — informe

Estado: DONE.

- Creados `src/valor/esef/fixtures.py`, `tests/test_capture_esef.py`, `tools/capture_esef.py`; añadidas 8 filas `p5-17` al final de `tools/mutations.toml`.
- Aplicado tal cual el plan: las 12 pruebas pasan, las 8 filas mueren (7 por aserción, 1 por error, 0 desconocidas).
- Adaptaciones: ninguna. Las anclas del plan (`USER_AGENT` de esef.client, `ClientError`, `ReportError`, `seed_cache`, `load_tool`, `esef_support`) existen y encajan con los cambios de las rondas de revisión sin tocar nada.
- Filas de otras tareas: no modificadas; todas las `old` aparecen exactamente una vez (2044 filas comprobadas).
- Sin red: la herramienta solo se ha probado con transporte falso; la captura real es la Task 21.
- Rojo: comprobado retirando `fixtures.py` (error de colección) antes de dejarlo.
- Puerta: pytest completo 5323 passed in 477.74s; ruff sin salida.
