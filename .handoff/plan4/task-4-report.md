# Informe de la Task 4 (regla 7 de `check-note`)

- Aplicada tal como está escrita en el plan, sin adaptaciones: `src/valor/judgements.py`, `tests/test_judgements.py`, cambios en `src/valor/notecheck.py` (docstring, import, contador `judgements`, llamada a `_judgements`, función `_judgements`) y 8 filas `p4-4` al final de `tools/mutations.toml`. No hizo falta nada de la Task 1.
- Rojo: las pruebas nuevas fallaron antes del código (`ModuleNotFoundError: valor.judgements`, 35 errores en la recogida).
- Verde: `tests/test_judgements.py tests/test_note_cli.py tests/test_notecheck.py tests/test_chart_closure.py`: 146 passed (la tarea añade 35 casos de prueba, 10 funciones).
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 4523 passed en 275 s (base 4488 + 35).
- `ruff check -q --extend-exclude .handoff .`: sin salida.
- `tools/mutate.py --task p4-4`: 8 KILLED; `KILLS by assertion 8, by error 0, unknown 0`.
- Todas las filas de `mutations.toml` (1534) tienen su `old` exactamente una vez en su fichero.
- Nota: el plan deja una línea en blanco de más antes de `_addresses` (tres saltos); se dejó en dos para que `ruff`/estilo coincidan.

## Ronda de arreglos

- I1: `_host` devuelve el dominio registrable (dos últimas etiquetas; tres si la penúltima es co/com/org/net/gov/ac/edu y la última tiene dos letras). `www.reuters.com`/`uk.reuters.com`, `ir.acme.com`/`blog.acme.com` y `news.bbc.co.uk`/`www.bbc.co.uk` son una fuente; `bbc.co.uk` y `acme.co.uk` son dos. Efecto en las fixtures: `undated.example.org` compartía dominio con `press.example.org`, y el mutante «fuente sin fecha» sobrevivía; se pasó a `undated.example.io`.
- m1: `STRAY_MARKER` ahora es `\[\s*juicio\b` con `re.I`: `[Juicio:`, `[JUICIO:` y `[ juicio:` dan `judgement_malformed`.
- m3: una `promesa` con solo fuentes D da `judgement_d_alone`.
- m4: casos para `[juicio foo]`, marcador en varias líneas, `muestra=` con cifras anchas (isascii). La normalización de `www.` ya no existe (el dominio registrable la cubre; su mutante era equivalente). Filas nuevas p4-4: 6 (14 en total).
- Puerta: suite 4536 passed (5 min), ruff limpio, `mutate --task p4-4`: 14 KILLED (`by assertion 14`), anclas únicas (1540 filas).
