# Revisión Task 13 (feat/plan5-t13, commit bf38c29)

## Veredicto: APROBADA

`src/valor/precedence.py` coincide con el código del plan (Step 3); las 8 pruebas coinciden con las del Step 1. Comprobado a mano: fuente primaria (se lee tal cual), año entero de una sola fuente, contraste cifra a cifra con `same_value`, conflicto con ambos valores y documentos, otra moneda y otro cierre no se comparan ni se mezclan, nunca se rellena un hueco de la primaria, reetiquetado por cierre. No se inventa ninguna cifra: todo valor sale de un `Fact` de entrada.

## Hallazgos (0 bloqueantes, 0 importantes, 4 menores)

1. **menor** - `precedence.py:67-69` (rama "padding"): un año que solo tiene el contraste se incorpora únicamente si la primaria trae fila de relleno (`NO_FILING_FOR_YEAR`) para esa línea y año. Prueba: `merge([ESEF sin filas 2019], SEC)` devuelve 4 hechos, `cross_check_years == []`, y no dice nada de que el 2019 del 20-F se descartó. Depende de que Task 11/14 rellenen siempre. Con `merge([], SEC)` el resultado también es vacío y mudo. Arreglo (opcional): anotar en `not_compared` los años del contraste descartados, o dejarlo documentado para Task 14.
2. **menor** - `precedence.py:92-94`: el hecho en conflicto se reconstruye sin `unit` ni `currency` (conserva `period_start`). Prueba: `c.currency is None and c.unit is None`. Los dos valores sí están en `detail.alternatives`, pero sin moneda. Arreglo: pasar `unit=f.unit, currency=f.currency`. Ninguna prueba lo exige.
3. **menor** - `precedence.py:41-43` y `:47`: `_relabel` puede mapear dos años del contraste a la misma etiqueta (cierres múltiples o un año sin cierre compartido que cae sobre otro ya emparejado); el diccionario `theirs = {label[year]: ends ...}` y `other` sobrescriben en silencio. Caso raro (20-F con cambio de cierre) y sin prueba. Arreglo: detectar colisión y tratarla como "no comparable".
4. **menor** - huecos de prueba: ninguna prueba cubre `twin.value is None` con primaria con valor (`precedence.py:81`; quitar `or twin.value is None` rompería con `same_value(Decimal, None)` sin que las 8 pruebas lo noten, no ejecutado). Tampoco el filtro `twin.reason == NO_FILING_FOR_YEAR` (:74) ni la deduplicación de `not_compared`. Arreglo: una prueba con hueco en el contraste.

Observación sin acción: si el contraste solo trae hueco (valor None) de un año que la primaria no reporta, se toma ese hueco con su propio motivo (caso 7 probado); es coherente con "año entero de una fuente".

## Mutaciones p5-13
6 filas, todas pertinentes (cubren conflicto silencioso, moneda, años solo del 20-F, cierre distinto, reetiquetado por etiqueta, desplazamiento de etiqueta). Cada una dispara una prueba concreta.

## Cifras de la puerta (vistas por mí)
- `pytest tests/test_precedence.py`: 8 passed
- `ruff check -q --extend-exclude .handoff .`: sin salida, código 0
- `tools/mutate.py --task p5-13`: KILLED 6 de 6 (assertion 6, error 0, unknown 0)
- `old` único en su fichero: 1877 filas, 0 incorrectas
- `git status` del worktree: limpio; temp root /home/user/tmp-rv13 borrado
- Suite completa: omitida por encargo

## Re-revisión (head 102f231)

Veredicto: APROBADA. Los 4 menores quedan resueltos, sin regresiones.

1. Año del contraste sin fila en la primaria: ahora va a `not_compared` ("the primary has no row for this year"), también con primaria vacía. Prueba nueva y fila de mutación que la mata.
2. El conflicto conserva `unit` y `currency` (`precedence.py` ~110). Prueba y mutación.
3. Colisión de etiquetas: `clash` excluye esos años de `theirs` y `other`, los declara no comparados y deja la primaria intacta (`merged == esef`). Prueba y mutación.
4. Huecos de prueba: hueco del contraste frente a valor de la primaria (mutación mata con TypeError), fila de relleno del contraste y ausencia de duplicados en `not_compared`. Las 5 filas nuevas son pertinentes.

Observación menor, sin acción: la mutación de `twin.value is None` muere por TypeError y no por aserción; sirve igual.

Cifras vistas: pytest tests/test_precedence.py 13 passed; ruff sin salida (0); mutate p5-13 11 KILLED (10 aserción, 1 error, 0 desconocidas); once-check 1882 filas, 0 incorrectas; git status limpio; temp root borrado.
