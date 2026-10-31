# Revisión Task 9 (plan 5): NIIF 15 y NIIF 9 como lecturas, notas de base de un emisor IFRS

Worktree /home/user/rv-t9, commit 811565f (diff HEAD~1..HEAD). Revisión sin commits.

## Veredicto: CAMBIOS (1 hallazgo medio, 2 bajos; ningún bloqueante de corrección)

El código de src/ coincide línea a línea con el plan (incluido el IFRS_MODIFIED y el IFRS_READ amendados). Los gates pasan. El único defecto real es un hueco de cobertura: el cableado de `report-tables` no lo vigila ninguna prueba ni mutación.

## Hallazgos

1. MEDIA. src/valor/cli.py:723-727 (bloque `analysis["basis"] = accounts["basis"] = {...}`) sin prueba ni mutación.
   Evidencia: borré el bloque entero en una copia de trabajo y ejecuté tests/test_basis_reading_ifrs.py, test_report_cli.py, test_report_e2e.py y test_esef_report.py: 71 passed. Ninguna fila p5-9 toca ese archivo salvo `standard=` de basis-reading. Sin ese bloque, `basis_extra` cae siempre a `us-gaap` y un emisor IFRS vuelve a recibir la nota de ASC 606 en el informe real, que es el defecto que la tarea quiere eliminar. Los tests de report solo llaman `basis_extra` con un dict ya armado.
   Arreglo: una prueba de `report-tables` sobre una empresa `ifrs-full` con un `basis_events` ifrs16 y una lectura ifrs15 (o, al menos, comprobar la clave `basis` del JSON/analysis que emite), más una fila de mutación p5-9 que quite la clave `standard` o `readings` de ese diccionario. Tampoco se prueba que `readings` indexe por `event` (dos lecturas ifrs15/ifrs9).

2. BAJA. src/valor/readings.py:38-44 (`STANDARDS["ifrs9"]`): `\bfinancial\s+instruments\b` es muy laxo. Una cita sobre NIIF 16 o sobre la política general de «financial instruments» sin decir IFRS 9 satisface el patrón de norma; igual `ifrs15` con «revenue from contracts with customers» en una cita que trate otra norma. Es el mismo criterio de palabras que ASC 606 (el motor no lee significado) y lo fija el plan, así que no bloquea; conviene que la entrevista de la skill ataque la norma citada. Sin cambio de código exigido.

3. BAJA. src/valor/report.py:151-156 (`basis_extra`): cualquier `standard` distinto de `us-gaap` (incluido uno futuro o mal escrito) recibe las notas IFRS. Es el comportamiento del plan; solo se anota. Un `accounting_standard` desconocido no falla.

## Verificado y correcto

- Las 7 filas antiguas reescritas siguen mutando lo mismo:
  - task 14 (4 filas, report.py): `asc606_extra(years, analysis.get("asc606"))` pasa a `basis_extra(years, analysis)` en `old` y `new`, con la misma forma de mutación: quitar STDEV_NOTE (stability), quitar `_balance_lines` (summary, dos filas) y reordenar notas, y `years[:-1]` en accounts. Solo cambia la llamada renombrada, no el efecto. Pasan a vigilar la rama US GAAP/IFRS según la fixture de los tests de report, que siguen matándolas (sus tests en test_report.py pasan).
  - p4-3 (3 filas, readings.py): `names_method(quote, method, event)` y `STANDARDS[event].search(quote)` se anulan con `if False:` igual que antes; las pruebas ASC 606 de test_basis_reading.py las matan, y eso cubre también la ruta nueva. La fila de EVENTS cambia solo el prefijo asc606 (2017 -> 2018) con `old` terminado en `, `, y sigue mutando exactamente el early adoption de ASC 606. No hay debilitamiento.
- Citas: la lectura exige la norma (patrón propio por evento) y el método por palabras; las variantes «not restated» de IFRS_MODIFIED se aplican solo si `event != "asc606"` y el método es modificado (prueba `the_ifrs_words_do_not_widen...` y mutación). La negación/condicional en la cláusula anterior sigue rechazando («if…», «did not use…»). full_retrospective sigue pidiendo «fully/full retrospective»; not_material sin cambio.
- El texto de las notas (IFRS_READ) nombra el método (modificado/sin reexpresar, retrospectivo completo, no material) y cita documento y sección; la nota genérica IFRS_2018_NOTE nunca se silencia. No hay inferencia sin cita.
- US GAAP intacto: `basis_extra` devuelve `asc606_extra(years, data.get("asc606"))` para `us-gaap` o sin `basis`; STANDARD y ASC606_LINES iguales; los golden de report (test_report_golden) pasan sin cambios.
- contract.toml: añade `reading_wrong_standard`, el único código nuevo que puede dar `cmd_basis_reading` (lo alza `add_reading`); test_skill_contract pasa. La uso de BASIS_READING_USAGE y el help se actualizan.
- EVENT_LINES ifrs9 incluye trade_receivables; test_chart_closure lo pasa a «support», coherente.
- Todas las filas `old` de mutations.toml (1944) aparecen exactamente una vez.

## Cifras de los gates

- pytest (tests de la tarea + readings + report + chart_closure + skill_contract + report_cli/golden/overrides/paging): 258 passed; test_basis_reading_ifrs.py solo: 24 passed.
- ruff check: sin salida (exit 0).
- `tools/mutate.py --task p5-9`: KILLS by assertion 10, by error 0, unknown 0 (todas KILLED).
- `tools/mutate.py --task p4-3`: KILLS by assertion 22, by error 0, unknown 0.
- Comprobación de unicidad de `old`: 1944 filas, ninguna mala.
- `git status` limpio tras todo (la copia de trabajo con el bloque borrado la restauré con git checkout; directorio temporal /home/user/tmp-rv9 borrado). No se ejecutó la suite completa ni el conjunto grande de task 14.
