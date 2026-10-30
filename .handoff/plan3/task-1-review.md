# Revisión Tarea 1 (Plan 3): `tools/mutate.py` dice por qué mata

Rama `feat/plan3-t1`, `58d663d..2568a6f`, un commit. Revisado sobre el worktree
`/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t1`. `git status` limpio al terminar
(todas las siembras extra se hicieron en copias de `git archive` bajo el directorio de trabajo temporal).

## Veredictos

- Cumplimiento de la tarea: **CUMPLE**.
- Calidad: **CHANGES** (0 Critical, 2 Important, 3 Minor).

## Cumplimiento

Comprobado, no fiado del informe:

- Todos los bloques "por" de los pasos 3 y 5 del encargo están literalmente en `tools/mutate.py`,
  `tests/test_mutate.py` y `tools/mutations.toml` de `HEAD` (cotejo programático). Ni falta ni sobra
  nada; solo se tocan los tres ficheros permitidos.
- `pytest tests/test_mutate.py`: 52 pasan (31 + 21 nuevas; recuento coincide con el informe). `ruff check -q .`: sin salida.
- `mutate.py --task p3-1` (con `PYTHONPATH=<worktree>/src`): seis `KILLED  (assertion)` y
  `KILLS by assertion 6, by error 0, unknown 0`, salida 0, ninguna `SURVIVED`/`BROKEN`.
- Suite completa: 2351 pasan fuera de `test_mutate.py` + 52 dentro = 2403, como dice el informe.
- La preocupación del informe es cierta y inocua: `--task 1` selecciona las filas de la Tarea 1 del Plan 1
  (las nuevas son `p3-1`). Lo ejecuté en una copia: 2 filas, `KILLED  (error: KeyError)` y
  `KILLED  (assertion)`, `KILLS by assertion 1, by error 1, unknown 0`, salida 0.

### El veredicto de la puerta no cambia (comprobado)

- `bad += not verdict.startswith(("KILLED", "TIMEOUT"))` y `return 1 if bad else 0` están intactos; las
  tres variantes `KILLED  (assertion|error: X|unknown)` empiezan por `KILLED`.
- Una muerte por error sigue dando salida 0: lo fija `test_a_kill_by_an_exception_...`. Una muerte
  `unknown` también (probado a mano en un proyecto de juguete: un mutante `os._exit(1)` da
  `KILLED  (unknown)`, `KILLS ... unknown 1`, salida 0).
- `baseline()` llama a `run_tests` sin `report`, así que su camino no cambia. `TIMEOUT`, `BROKEN` y
  `INTERRUPTED` se devuelven antes de leer el informe. El restaurado del fichero sigue en el `finally`
  antes de leer nada.
- Fallos de colección: pytest sale con 2 (no 1), así que van a `BROKEN` y nunca llegan a
  `failure_kind`; el caso `collection failure -> unknown` de las pruebas es casi inalcanzable en la
  práctica, pero inofensivo. `xfail` normal va a `<skipped>` y no cuenta; un `xfail(strict)` que pasa
  sale como `unknown` (ver M2).

## Hallazgos

### Critical

Ninguno.

### Important

**I1. Un `assert` de producción se etiqueta `(assertion)`: la etiqueta tranquiliza justo donde debía avisar. CONFIRMADO.**
`tools/mutate.py:83` (`message.startswith(("assert ", "AssertionError", "Failed:"))`).
Pytest solo reescribe los `assert` de los módulos de test; un `assert` de `src/` llega al informe como
`AssertionError` o `AssertionError: texto`, y el prefijo `"AssertionError"` lo manda a `assertion`.
`src/` tiene cinco: `src/valor/pipeline.py:165` y `:273`, `src/valor/overrides.py:107`,
`src/valor/metrics/capex.py:100`, `src/valor/periods.py:65` (todos `is not None` de estrechamiento de tipo).
Escenario: un mutante que hace que `report_date` sea `None` no lo comprueba ningún test; el `assert` de
`pipeline.py` salta dentro del código y la fila sale `KILLED  (assertion)`, es decir, la categoría "la
prueba comprueba lo que debía", cuando es exactamente la muerte por excepción que la tarea quería
hacer visible. Reproducido de punta a punta en un proyecto de juguete con `tools/mutate.py` de la rama:
`m.py` con `assert x is not None`, mutante `None`, salida `KILLED  (assertion)`; el mismo test con un
mutante `{}['k']` sale `KILLED  (error: KeyError)`.
Matiz: la docstring de `failure_kind` lo asume a propósito ("an ``assert`` of the code under test that
the mutant trips counts the same"), así que no incumple el encargo; pero rompe su propósito, y la
alternativa es barata.
Arreglo propuesto (dos opciones, a elegir):
(a) Contar como `assertion` solo la forma que produce la reescritura de pytest: el mensaje empieza por
`assert ` o la primera línea es `AssertionError...` y alguna línea posterior empieza por `assert `
(el caso `assert x, "msg"`); un `AssertionError` suelto o de una línea (producción, `raise` a mano,
`unittest`) pasa a `error: AssertionError`. Más conservador: puede sacar a revisión alguna fila legítima.
(b) Leer el texto del `<failure>`: su última línea es `ruta:línea: Excepción` (`prod.py:2: AssertionError`
frente a `test_a.py:11: AssertionError`); exigir que `ruta` no sea de `src/`.
En ambos casos, añadir prueba con un `AssertionError` de una línea -> `error: AssertionError`.

**I2. Ramas del código nuevo sin prueba que las mate, y la tabla `p3-1` no las cubre. CONFIRMADO (con el fichero `tests/test_mutate.py` entero, no solo las pruebas nuevas).**
Cinco mutantes de `tools/mutate.py` sobreviven a `tests/test_mutate.py` completo (siembra en copia, `SURVIVED`):

1. `tools/mutate.py:46` `EXCEPTION_NAME`: quitar `|$` (`(?::)`). Ninguna fila de `cases` tiene un nombre de
   excepción sin dos puntos. Efecto real: `StopIteration`, `RuntimeError` sueltos (pytest los informa sin
   dos puntos; comprobado con un `raise RuntimeError` real) pasarían a `unknown`. El propio plan 3 cita
   después `KILLED (error: StopIteration)` (`docs/superpowers/plans/2026-10-23-value-analyst-plan3-report.md:2470`),
   así que una tarea posterior depende de una rama que ninguna prueba protege.
2. `tools/mutate.py:47` `SET_UP_ERROR`: quitar `re.DOTALL`. Ninguna prueba usa un error de fixture con
   motivo de varias líneas (un `assert` o un `ValueError` multilínea en un fixture); sin DOTALL no se
   desenvuelve y sale `unknown`.
3. `tools/mutate.py:47`: quitar `|teardown`. Solo se prueba `setup`.
4. `tools/mutate.py:48` `KILLED_AS`: quitar `|unknown`. Ninguna prueba de extremo a extremo produce
   `KILLED  (unknown)`, así que el contador `unknown` nunca vale más que 0 en las pruebas y una puerta con
   todas las muertes `unknown` no imprimiría el resumen.
5. `tools/mutate.py:153`: `if report.is_file() else ""` -> `if True else ""`. Nada ejercita "salida 1 sin
   informe" (el camino documentado `KILLED  (unknown)`); con el mutante, ese caso lanzaría
   `FileNotFoundError` y tumbaría la ejecución.

Arreglo: cuatro casos en la tabla parametrizada de `failure_kind` (`RuntimeError` sin dos puntos;
`failed on setup with "ValueError: a\nb"` multilínea; `failed on teardown with "KeyError: 'x'"`), una prueba
de extremo a extremo con un mutante `__import__('os')._exit(1)` que espere
`KILLED  (unknown) task 1:` y `KILLS by assertion 0, by error 0, unknown 1` con salida 0 (funciona,
probado a mano), y una fila `p3-1` por cada mutante 1, 2, 4 y 5. Por la regla "una puerta de calidad no
vale hasta verla matar algo": esto es una herramienta cuyo único trabajo es no mentir sobre qué mata.

### Minor

**M1. La clasificación depende del orden de los fallos. CONFIRMADO.** `tools/mutate.py:85-87`:
`return "unknown"` dentro del bucle sale en el primer fallo sin forma reconocible aunque haya un
`assert` después. `[ [XPASS(strict)] , assert 1 == 2 ]` -> `unknown`; el orden inverso -> `assertion`.
La docstring dice "some test failed on an assert". Efecto: va en la dirección conservadora (más revisión),
pero es inconsistente. Arreglo: recordar que hubo un fallo sin forma y decidir tras el bucle (si hubo
alguna aserción, `assertion`).

**M2. Formas reales que caen en `unknown`. CONFIRMADO.** `EXCEPTION_NAME` (`[\w.]*`) no admite `<` ni `>`:
una excepción definida dentro de una función se informa como `test_a.test_local.<locals>.MyErr: boom` y sale
`unknown`; un `xfail(strict=True)` que pasa informa `[XPASS(strict)] ` y sale `unknown`. Raro en este repo
(sus excepciones son de módulo). Arreglo: admitir `<>` en la clase de caracteres y quedarse con el último
tramo tras el último punto.

**M3. Notas de estilo. Sin impacto.** `failure()` en `tests/test_mutate.py` importa `quoteattr` dentro de la función
(viene así en el encargo). `test_a_run_with_no_kill_prints_no_kill_summary` pasa sin la funcionalidad
(es el "1 passed" del paso 2) pero no es vacía: sembrado `if sum(kinds.values()):` -> `if True:` muere
(`KILLED (assertion)` en copia).

## Lo que intenté refutar y se sostuvo

- Que el informe XML se lea mal con nombres largos o ids parametrizados con espacios: no, el mensaje viene
  completo en `message=`; la prueba `test_the_kind_survives_...` lo cubre.
- Que `--junitxml` altere el código de salida o la salida de la herramienta: no; el texto extra de pytest
  ("generated xml file") va a un `stdout` que la herramienta no imprime.
- Que el informe sea parcial al leerlo: `communicate()` espera a que pytest termine, y el informe se
  escribe en `sessionfinish`.
- Que el directorio temporal estorbe al restaurado o a las señales: la siembra y el `finally` siguen en
  el mismo orden; el `with` solo limpia el directorio.
- Mensajes reales de pytest 9.1.1 para `assert`, `assert x, "m"`, `pytest.fail`, `pytest.raises` sin
  excepción, `match` que falla, `KeyError`, excepción sin mensaje, error de fixture en `setup` y en
  `teardown`, `unittest.assertEqual`, multilínea y Unicode: todos clasificados como dice la docstring
  salvo lo anotado en I1, I2, M1 y M2.

## Recuento

Critical 0, Important 2, Minor 3.

---

# Re-review round 1

Alcance: `2568a6f..0d18513` (un commit, `fix(mutate): a production assert is an error, and cover the
failure_kind branches`), mismo worktree. Pytest con `PYTEST_DEBUG_TEMPROOT=/tmp/claude-1000/pt-rev1`.
`git status` limpio al terminar; las siembras extra y los proyectos de juguete se hicieron en copias de
`git archive` o en el directorio temporal de trabajo.

## Veredictos

- Cumplimiento (I1, I2, M1 de la ronda 0 arreglados, sin regresiones en la puerta): **CUMPLE**.
- Calidad: **APPROVED**. 0 Critical, 0 Important, 4 Minor (3 nuevos, 1 arrastrado).

## Comprobado

**Resultados de la puerta (reproducidos):**
- `ruff check -q .`: sin salida. Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 2414 pasan (63 en
  `test_mutate.py`; el informe dice 2414, coincide).
- `mutate.py --task p3-1` (con `PYTHONPATH=<worktree>/src`): las 14 filas `KILLED  (assertion)`,
  `KILLS by assertion 14, by error 0, unknown 0`, salida 0. El informe del implementador dice que la fila
  de `re.DOTALL` muere como `(unknown)`: **no lo reproduzco**. Sembrada a mano en una copia, la suite entera
  falla en una sola prueba (`[cases12-error: ValueError]`), con mensaje
  `AssertionError: assert 'unknown' == 'error: ValueError'...`, y `failure_kind` sobre ese informe da
  `assertion`. Lo más probable es una interferencia de `basetemp` compartido entre agentes paralelos, no un
  fallo de clasificación; no hay nada que arreglar, pero esa frase del informe es inexacta.

**I1 (assert de producción): ARREGLADO.** Proyecto de juguete con la herramienta de la rama:

| Mutante / forma del fallo | Etiqueta |
|---|---|
| `assert x is not None` en `m.py` que salta (código de producción) | `KILLED  (error: AssertionError)` |
| `raise AssertionError("handmade")` en el test | `error: AssertionError` (regla elegida) |
| `pytest.fail(...)` | `(assertion)` |
| `pytest.raises` que no ve nada (`DID NOT RAISE`) | `(assertion)` |
| `assert` reescrito de un test | `(assertion)` |

Pasa también la prueba nueva `test_an_assert_in_the_code_under_test_is_an_error_not_an_assertion`, que con
el código de la ronda 0 fallaría (`AssertionError` suelto -> `assertion`).

**Los `assert` reescritos no regresan (el riesgo de la regla nueva).** Batería de 27 casos reales con
pytest 9.1.1 (igualdad, mensaje simple y multilínea, `assert x, "msg"`, cadenas multilínea, listas largas,
diccionarios, `Decimal`, conjuntos, `in`, `all`, `isinstance`, `where`, `approx`, `assert` en un helper del
mismo fichero de test, en `conftest.py` y en un fixture): todos los `assert` reescritos, más `pytest.fail` y `DID NOT RAISE`, salen `assertion`; la única excepción es el `match=` que no coincide (N1). La forma
`AssertionError: assert ...` que añadió el implementador existe de verdad (cadenas, diccionarios, `in`,
`Decimal`, Unicode) y sin ella habría habido falsas alarmas masivas.

**I2: ARREGLADO.** Cuatro casos de tabla nuevos (`RuntimeError`/`StopIteration` sin dos puntos, `setup`
multilínea, `teardown`) más la prueba de extremo a extremo `os._exit(1)` -> `KILLED  (unknown)`, que
ejercita a la vez `KILLED_AS|unknown` y el guardia `report.is_file()`. Las filas `p3-1` 7 a 11 mataron los
cinco supervivientes de la ronda 0 (los mismos mutantes: ahora `KILLED`).

**M1: ARREGLADO.** `unreadable` ya no oculta una aserción posterior; pruebas en los dos órdenes. Mutantes
nuevos sobre el código cambiado, con las pruebas de `failure_kind` y la prueba de código de producción:
`if not names:` (sin `unreadable`), rama `AssertionError` multilínea desactivada, `unreadable` nunca puesto,
nombre fijo `AssertionError`: los cuatro `KILLED`.

**Puerta sin cambios:** `bad`/`KILLED`/`TIMEOUT` y las salidas no se tocan en este commit; las pruebas de
salida 0 con muerte por error y por `unknown` siguen ahí.

## Hallazgos (todos Minor)

**N1. La regla da falsas alarmas `error: AssertionError` donde la prueba sí comprobaba. CONFIRMADO (en
juguete), sin ocurrencias en filas reales muestreadas.** Dos formas no reescritas por pytest:
- `pytest.raises(X, match=...)` cuyo mensaje no coincide: pytest informa
  `AssertionError: Regex pattern did not match.\n  Expected regex: ...`, sin línea `assert`. Antes de esta
  ronda salía `assertion`; ahora `error: AssertionError`. El repo tiene 106 usos de `match=` en 20 ficheros
  de tests.
- `assert` en módulos auxiliares de `tests/` que pytest no reescribe: `tests/golden_support.py` (11),
  `tests/golden_tables.py` (1), `tests/metric_support.py` (1), usados por 30 ficheros de test. Reproducido:
  `assert got == want, (label, got)` en un helper -> `error: AssertionError`.
Dirección conservadora (más revisión, nunca falsa tranquilidad) y no cambia ningún veredicto de la puerta.
Para ver el coste real corrí las 35 filas de la tabla cuyos tests son golden más 45 filas al azar (semilla
7), 80 en total: `KILLS by assertion 76, by error 4, unknown 0`; cero `error: AssertionError` (los cuatro
`error:` son `KeyError`, `ValueError` x2, `AnalysisError`). Es decir, hoy no molesta; puede molestar en
tareas del Plan 3 que prueben mensajes con `match=`, y las cuentas esperadas del plan
("KILLS by assertion N, by error M") se escribieron con la regla anterior.
Arreglo barato, a elegir: (a) añadir `"AssertionError: Regex pattern did not match"` al `startswith` y una
fila de tabla; (b) `pytest.register_assert_rewrite("golden_support", "golden_tables", "metric_support")`
al principio de `tests/conftest.py`, que además da mensajes con valores en esos helpers; (c) dejarlo y
decirlo en la docstring. La docstring actual afirma que un fallo de aserción sin línea `assert` "is an
AssertionError raised in the code under test", y no es exacto por lo anterior.

**N2. Un mutante sobrevive a la prueba nueva. CONFIRMADO.** Cambiar `"\nassert " in message` por
`"assert " in message` (`tools/mutate.py`, rama `AssertionError` multilínea) sobrevive a las pruebas de
`failure_kind` y a la de código de producción: ningún caso tiene un `AssertionError: ...` de una línea que
contenga la palabra `assert ` en medio. Efecto real: un `assert cond, "no assert here"` de producción
saldría `assertion`. Arreglo: un caso `([failure("AssertionError: an assert in the middle")], "error: AssertionError")`
y, si se quiere, su fila en la tabla.

**N3. Notas de forma.** La docstring de `failure_kind` quedó con un salto de línea raro ("Any assertion
wins / over an unreadable failure."). El informe de la ronda dice que una fila `p3-1` muere `(unknown)`
(ver arriba: no reproduce).

**M2 (ronda 0), sigue abierto, sin cambios.** `EXCEPTION_NAME` no admite `<`/`>`: una excepción definida
dentro de una función (`...<locals>.MyErr: boom`) y un `xfail(strict)` que pasa siguen saliendo `unknown`
(ahora ya no ocultan una aserción posterior). No se pedía en esta ronda.

## Recuento de la ronda

Critical 0, Important 0, Minor 4 (N1, N2, N3 nuevos; M2 arrastrado).
