# Revisión adversarial: Plan 4, Task 1 (`judgements` en la corrida)

Rama `feat/plan4-t1` frente a `b35dcf4`.

**Veredicto: COMPLIANT con reservas (se acepta la Task 1 tal cual en lo que pide el plan). APPROVED con cambios menores recomendados.**
Recuento: Critical 0 / Important 2 / minor 3.

## Qué se ha verificado (ejecutando)
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: 4493 passed. Ninguna tabla dorada cambia: `judgements` solo se escribe en el fichero de la corrida, no en la salida de `report-tables`, y la fila añadida `line_item` solo entra en el JSON de `judgements.overrides`.
- Mundos dorados AAPL, KO, WMT y MU con `--run`: `restatements` sale con 12, 55, 9 y 21 entradas, sin claves duplicadas `(line_item, fiscal_year)` y con JSON serializable. Los recuentos de AAPL, WMT y MU coinciden con las filas de la tabla `restatements`. KO va paginada en dos tablas y no se contó fila a fila.
- Mundo con override usado (AAPL, mismo concepto fijado): sale `applied` con 5 cifras y `line_item`. Con override retirado cuyas cifras siguen en el almacén: sale con `effect=removed`.
- Fila de mutación de Plan 2 (`task = 14`, `analysis["fiscal_years"])\n    in_force`): mantiene la intención (cortar las cuentas a los años de las métricas). Al aplicarla a mano `tests/test_report_cli.py` falla. Las 4 filas `p4-1` mueren por aserción (`mutate.py --task p4-1`: 4 KILLED).

## Hallazgos

### I-1 (Important). Los overrides de las empresas comparables no son un juicio de la corrida
- Ubicación: `src/valor/cli.py` `cmd_report_tables`, `in_force = _overrides_in_force(ctx, company, ...)`. Solo mira la empresa principal.
- Reproducción: se cargan AAPL y KO (dos fetch con su caché), se pone un override de `revenue` en KO que se usa en 7 cifras, y se corre `report-tables AAPL --peers KO --run n.json`. `judgements.overrides` solo trae el de AAPL. La tabla `compare_1` enseña cifras de KO con `✓J` (por ejemplo «Ventas CAGR 5 años») y el override de KO no figura ni en la tabla Ficha ni en `judgements`. En una corrida con `--peers` la spec dice que «every override is a mandatory question», así que el interrogatorio no preguntaría por él.
- Reservas: es una limitación ya existente de la Ficha (la tabla `overrides` tampoco los lista) y el plan, en la Decisión 1, fija «exactamente las filas de la tabla». Por eso no es una desviación del plan, sino un hueco del plan.
- Arreglo: listar en `judgements.overrides` también los overrides de los comparables que usa la tabla de competencia, con un campo `company`. Si se decide no hacerlo, que quede escrito en la Task 7 o en la decisión 0008, y que el interrogatorio exija que el analista corra `report-tables` de cada comparable.

### I-2 (Important). Las pruebas no muerden los casos `applied` y `removed`, ni el orden
Mutantes manuales sobre `tests/test_run_judgements.py`, que sobreviven (5 passed):
- `"overrides": [o for o in in_force if o["effect"] != "removed"]` (el retirado-aún-llevado desaparece de los juicios).
- `"overrides": [o for o in in_force if o["effect"] == "no_effect"]` (solo sobreviven los sin efecto).
- Quitar `sorted(..., key=int)` en `restated_figures` (el orden de las reexpresiones queda libre; el plan habla de ids estables).
La única prueba de overrides usa un override `no_effect`. El caso que la Decisión 1 destaca (retirado pero aún llevado) no está probado en `judgements`.
- Arreglo: en `test_an_override_in_force...`, añadir un override usado (`applied`, `figures > 0`) y otro retirado sin hacer `fetch` (`effect == "removed"`), comprobando que ambos salen con `id` y `line_item`. En la prueba de reexpresadas, dos cifras de años no ordenados y una comprobación de que el resultado sale ordenado por línea y año.

### m-1 (minor). Aserción tautológica
`assert list(judgements) == list(JUDGEMENT_KINDS)` compara la constante consigo misma. Si se reordena `JUDGEMENT_KINDS`, la prueba sigue pasando (mutante vivo). Arreglo: comparar con la lista literal `["overrides", "restatements", "basis_readings"]`.

### m-2 (minor). Entradas de `restatements` con campos nulos
KO 2018 `st_debt` sale con `original_document` y `restated_in` a `None`. La tabla ya lo enseña como `—` con nota, pero la regla de la Task 12 («la nota cita el informe que reexpresa») no podrá satisfacerse para esa cifra. Conviene decidir en la Task 12 qué se exige cuando no hay informe registrado (excepción explícita, no fallo imposible). Los dos campos están en la Interfaz del plan, así que el código es correcto.

### m-3 (minor). `load_run` no valida `judgements`
`judgements_of` es la que valida, pero `load_run` no la llama, así que una corrida con `judgements` dañado se carga sin error hasta que alguien la lee. Es lo que dice el plan; conviene que las órdenes de las Tasks 7 a 12 la llamen siempre al abrir la corrida.

## Conformidad con el plan
- `JUDGEMENT_KINDS`, `judgements_of`, `restated_figures` y `build_run(judgements=)` están tal como la Interfaz del plan. La corrida de antes de Plan 4 se lee como listas vacías y una entrada rota es `RunFileError`.
- `basis_readings` va siempre vacía hasta la Task 3, según el plan.
- Las cifras reexpresadas salen de las cuentas ya cortadas por años (`restrict_years`), igual que la tabla `restatements`.
- No hay cambios fuera del alcance: el diff toca solo `runfile.py`, `cli.py`, `tools/mutations.toml`, la prueba nueva y el informe.
