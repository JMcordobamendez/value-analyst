# Cadena B: Tasks 7 y 8

## Task 7: el registro del interrogatorio (I)

Aplicada tal como está en el plan (ficheros copiados literalmente de sus bloques). `src/valor/interrogation.py`, `tests/interrogation_support.py`, `tests/test_interrogation_record.py` y 12 filas `p4-7`. Pruebas: 27 passed; ruff limpio; mutate p4-7: 12 KILLED (assertion 12, error 0, unknown 0); anclas de todas las filas de `mutations.toml` correctas (una sola aparición); `git status` limpio tras el commit. No se enseñó el rojo previo por separado (los ficheros se escribieron a la vez).

## Task 8: el registro del interrogatorio (II)

Aplicada tal como está en el plan (código y pruebas copiados de sus bloques; sin adaptaciones). `check_answers`, `final_outcome`, `check_finals` en `interrogation.py`, `tests/test_interrogation_answers.py`, 8 filas `p4-8`. Pruebas de Tasks 7+8: 51 passed; ruff limpio; mutate p4-8: 8 KILLED (assertion 8, error 0, unknown 0); anclas correctas (1564 filas); `git status` limpio tras el commit. La suite completa se ejecuta después del commit (ver el final de este informe).

## Suite completa tras la Task 8

VALOR_REQUIRE_GOLDEN=1: 4592 passed in 286.30s (0:04:46); ruff sin salida; git status limpio.
