# Cadena B: Tasks 7 y 8

## Task 7: el registro del interrogatorio (I)

Aplicada tal como está en el plan (ficheros copiados literalmente de sus bloques). `src/valor/interrogation.py`, `tests/interrogation_support.py`, `tests/test_interrogation_record.py` y 12 filas `p4-7`. Pruebas: 27 passed; ruff limpio; mutate p4-7: 12 KILLED (assertion 12, error 0, unknown 0); anclas de todas las filas de `mutations.toml` correctas (una sola aparición); `git status` limpio tras el commit. No se enseñó el rojo previo por separado (los ficheros se escribieron a la vez).

## Task 8: el registro del interrogatorio (II)

Aplicada tal como está en el plan (código y pruebas copiados de sus bloques; sin adaptaciones). `check_answers`, `final_outcome`, `check_finals` en `interrogation.py`, `tests/test_interrogation_answers.py`, 8 filas `p4-8`. Pruebas de Tasks 7+8: 51 passed; ruff limpio; mutate p4-8: 8 KILLED (assertion 8, error 0, unknown 0); anclas correctas (1564 filas); `git status` limpio tras el commit. La suite completa se ejecuta después del commit (ver el final de este informe).

## Suite completa tras la Task 8

VALOR_REQUIRE_GOLDEN=1: 4592 passed in 286.30s (0:04:46); ruff sin salida; git status limpio.

## Ronda de arreglos (revisión /home/user/review-4-78.md)

Rojo primero: se escribieron las pruebas nuevas y fallaron 33 antes de tocar el código. Cambios en `interrogation.py`:
- I1: `check_answers` marca `too_many_rounds` (tercera ronda); pruebas en ambos ficheros y filas que matan `MAX_ROUNDS = 3` y `> 9` en las dos funciones.
- I2: prueba `cita` con una instantánea real sembrada en la corrida de la prueba (cita presente, ausente, mezcla); fila que anula `verify`.
- I3: topes y mínimos fijados por literal y en sus bordes (10, 2, exactamente 2 dato, ancla de 11/12 caracteres, retirada de 3/4 palabras); pruebas de ruta absoluta, `..` con fichero existente, enlace simbólico, `argv[0]`, `len(argv)` y salida que no es JSON; la prueba tautológica de `../x.json` sustituida. Nota: la comprobación con `resolve()` (nueva) cubre también la ruta absoluta y `..`, así que quitar solo `is_absolute()` o solo `".."` es un mutante equivalente (defensa en profundidad) y no tiene fila; sí la tiene el `resolve()`.
- I4: `check_shape` devuelve `Problem("record_shape", <dónde>)`; lo llaman `check_structure`, `check_answers` y `check_finals`; 23 formas malas parametrizadas sin excepción; `final_outcome` y `check_finals` toleran rondas vacías o sin `outcome` y `mandatory` sin `kind`.
- Menores: una obligatoria cuyo juicio ya no está en la corrida cuenta para el tope; `--run=ruta` y abreviaturas (`--r*`) se rechazan como en `--run ruta`; `count_sentences` no parte por «EE. UU.», «p. ej.», «S. A.»… y cuenta la última frase sin punto; pruebas de posiciones (una sola postura, disputada con veredicto respaldada), autores de más en una obligatoria y cifras en el motivo del juez. Dejado para la Task 9: comprobar que *no lo sé* y *corregida* cambian la nota. No tocados: m3, m5, m7, m8, m10 (no pedidos).
- Filas: p4-7 pasa a 24 y p4-8 a 18 (las filas antiguas cuyo texto cambió se actualizaron).

Gate: pruebas de ambas tasks 94 passed; ruff sin salida; mutate p4-7 "KILLS by assertion 24, by error 0, unknown 0"; p4-8 "KILLS by assertion 13, by error 5, unknown 0" (todas KILLED); anclas únicas (1586 filas); suite completa VALOR_REQUIRE_GOLDEN=1: 4635 passed in 276.56s (0:04:36).
