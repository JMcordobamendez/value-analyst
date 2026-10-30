# Informe de la Task 4 (regla 7 de `check-note`)

- Aplicada tal como está escrita en el plan, sin adaptaciones: `src/valor/judgements.py`, `tests/test_judgements.py`, cambios en `src/valor/notecheck.py` (docstring, import, contador `judgements`, llamada a `_judgements`, función `_judgements`) y 8 filas `p4-4` al final de `tools/mutations.toml`. No hizo falta nada de la Task 1.
- Rojo: las pruebas nuevas fallaron antes del código (`ModuleNotFoundError: valor.judgements`, 35 errores en la recogida).
- Verde: `tests/test_judgements.py tests/test_note_cli.py tests/test_notecheck.py tests/test_chart_closure.py`: 146 passed (la tarea añade 35 casos de prueba, 10 funciones).
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 4523 passed en 275 s (base 4488 + 35).
- `ruff check -q --extend-exclude .handoff .`: sin salida.
- `tools/mutate.py --task p4-4`: 8 KILLED; `KILLS by assertion 8, by error 0, unknown 0`.
- Todas las filas de `mutations.toml` (1534) tienen su `old` exactamente una vez en su fichero.
- Nota: el plan deja una línea en blanco de más antes de `_addresses` (tres saltos); se dejó en dos para que `ruff`/estilo coincidan.
