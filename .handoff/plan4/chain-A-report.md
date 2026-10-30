# Informe de la cadena A (Tareas 2, 3, 5, 6)

## Tarea 2: el informe en español

- Aplicada tal como está escrita. Adaptación mínima: en `cli.py`, `pdfreport.py`, `pdfcheck.py` y `test_golden_peers.py` el texto de `sustituye` no coincidía byte a byte por las líneas en blanco finales de los bloques; se hicieron las mismas sustituciones con `sed` sobre las líneas indicadas.
- Pruebas de la tarea: 112 passed. ruff sin salida. Mutaciones p4-2: 4 KILLED (assertion 4, error 0, unknown 0). Anclas de `mutations.toml`: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa: no se corrió en esta tarea (solo tras las Tareas 3 y 6, por tiempo).
- Corrección posterior: la sustitución de `cmd_report_tables` dejó la línea de `accounts` terminada en `))`, y la fila de mutación existente `task = 14` (`analysis["fiscal_years"])\n    in_force`) dejó de encontrarse. Se ajustó su `old`/`new` a `analysis["fiscal_years"]))` (único cambio en una fila ajena; esa fila sola sigue KILLED).
