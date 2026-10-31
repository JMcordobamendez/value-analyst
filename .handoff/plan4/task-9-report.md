# Informe de la Task 9 (`valor interrogation`: la sección 11 como tabla del motor)

Rama feat/plan4-t9, base 9d6784e.

## Qué se hizo
- `src/valor/template.py` (nuevo), `interrogation.py` (tabla, `check_record`, `with_interrogation`), `notes.py` (una tabla partida se pega por su nombre base), `cli.py` (`valor interrogation`, sin `no_config`/almacén), `tests/test_interrogation_cli.py`, filas `p4-9` en `tools/mutations.toml`.
- Pruebas escritas del plan tal cual y luego adaptadas (no se corrió el rojo previo del fichero entero: se añadió código y pruebas juntos; cada prueba nueva sí se vio fallar antes de implementar su regla).

## Adaptaciones al código actual (minimas)
1. Forma: `check_structure` ya llama a `check_shape`; un registro mal formado da `interrogation_invalid` con problemas `record_shape` (la prueba del plan esperaba `interrogation_record`). El `except (TypeError, KeyError, ...)` del plan se ha quitado: un fallo del programa sale como `internal` (prueba con monkeypatch).
2. Fallo A-I3 (ruling T7-8): `no lo sé` exige que el ancla salga del cuerpo (fuera de las secciones 10 y 11) o que su párrafo lleve un marcador `[juicio: clave=no_lo_se; ...]`; `corregida` exige que la frase del ancla de `.audited.md` (o su fila, si el ancla es una celda de tabla) ya no esté en la nota. Se comparan frases, no el párrafo: un cambio en la vecina no cuenta. Si no se puede colocar el ancla, no se da por salida.
3. Las preguntas obligatorias ya NO están exentas (ni `corregida` ni `no lo sé`); `test_an_override_...` ajustado: la nota se reescribe antes de quitar el override.
4. `Section.body` y `section()` tal cual del plan.

## Filas re-ancladas de tareas anteriores (cada una re-ejecutada sola, todas KILLED)
- p3-10 (`notes.py`: `if match[1] not in tables:` -> `        if not parts:`), p3-12 (`cli.py`: `with locked(run_path):` ahora aparece dos veces; anclada a la línea con su comentario).

## Puerta
- Suite completa: 4696 passed in 321.35s (0:05:21).
- ruff: sin salida.
- p4-9: 14 filas, KILLS by assertion 11, by error 3, unknown 0 (los 3 "error" son KeyError de la prueba al esperar `problems` y recibir éxito: la mutación hizo pasar el registro).
- p3-10: by assertion 37, by error 4; p3-12: by assertion 78, by error 8; unknown 0.
- 1625 filas, 0 con `old` distinto de una aparición.
- Los `.pyc` están versionados en el repositorio: mutate/pytest los modifican; restaurados con `git checkout` antes de la confirmación.

## Ronda de arreglos (rama feat/plan4-t9fix)
- I-1: cualquier entrada del id de un override no respaldado en la corrida (en vigor, o `removed` con cifras que aún lo llevan) bloquea con `override_not_removed` (el mensaje nombra `valor fetch`); la prueba que fijaba el estado antiguo ahora exige el bloqueo y que pase cuando la entrada ya no está. La fila antigua de p4-9 se re-ancló.
- I-2: pruebas que ven rechazar `basis_reading_not_removed`, la exclusión de las secciones 10 y 11, `section_10_missing`, repetir la orden (también con un registro más corto: no quedan partes viejas) y `audited_note_missing`.
- Menores: sin `.lock` si la corrida no existe (se comprueba antes de bloquear); pruebas del contenido de la tabla (juez, razones, corregida, segunda ronda, obligatoria, pruebas sin repetir); `tests/test_template.py`; separador de partes y `tables_inserted` de `render-note`; frases terminadas en `!` y `?`.
- Aceptado tal como está: marcador `no_lo_se` como rebaja a juicio; «corregida» con la frase vieja movida a la sección 10.
- Puerta: suite 4710 passed in 303.33s (0:05:03); ruff sin salida; p4-9 (33 filas) KILLS by assertion 28, by error 5, unknown 0; 1644 filas, todas con `old` único; git status limpio.
