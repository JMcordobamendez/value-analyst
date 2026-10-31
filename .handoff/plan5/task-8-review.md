# Revisión Task 8 (NIIF 16 desde las etiquetas) — worktree /home/user/rv-t8

## Veredicto: APROBADA

El diff en `src/valor/basis.py`, `tests/test_basis_ifrs.py`, `tests/test_chart_closure.py` y `tools/mutations.toml` coincide con el plan, línea a línea. No hay desviaciones respecto al plan. Rastreo propio:

- El año de ruptura es el del primer balance anual con un concepto IFRS 16 distinto de cero (`min` por `(end, filed, concept)`). Los adoptantes tempranos (2018) quedan bien colocados.
- Sin balance anterior no hay evento (`earlier` vacío).
- Una empresa sin arrendamientos devuelve `[]`.
- US GAAP queda igual: `standard="us-gaap"` por defecto busca solo `asc842`. El orden de `lines` no cambia.
- `basis_coverage` de US GAAP sigue devolviendo `["asc842"]`, igual que el antiguo `list(BASIS_LINES)` mientras solo había una clave.
- `pipeline.py:313-314` sigue llamando sin `standard`, que es lo previsto: lo conecta la Task 10.

## Hallazgos

1. **Menor (cobertura de pruebas)**, `tests/test_basis_ifrs.py:42-46`. `BASIS_LINES["ifrs16"]` solo se comprueba con un `<=` sobre 6 líneas. Quitar `ppe_net`, `other_noncurrent_assets`, `total_current_liabilities` o `total_liabilities` de la tupla no haría fallar ninguna prueba. La fila p5-8 de mutación solo cubre `equity_attrib`/`total_equity`. Arreglo opcional: una fila más que quite, por ejemplo, `"ppe_net", `, o comparar la tupla completa.
2. **Menor**, `tests/test_basis_ifrs.py`. No hay un caso explícito de adopción temprana (2018), ni de empresa sin arrendamientos con balances previos y sin ningún concepto (el caso `leases=()` solo existe con ceros). Un caso de adopción en 2018 con `years=(2017,2018,2019,2020)` y un ejemplo sin conceptos fijarían el comportamiento. No hace fallar nada hoy.
3. **Info**, `src/valor/basis.py`. Con `standard="ifrs-full"` no se miran los conceptos `us-gaap:` ni a la inversa. Es el diseño del plan y está probado por `test_us_gaap_and_ifrs_each_look_for_their_own_event_only`.

Ningún hallazgo bloqueante.

## Pruebas y filas de mutación

Las pruebas fallarían con una implementación errónea. Esto lo comprueban las 4 filas p5-8, con una nota sobre qué fallo protege cada una:

- STANDARD_EVENTS vacío para IFRS.
- Sin `CurrentLeaseLiabilities`.
- Sin la guarda `earlier`.
- Sin el patrimonio en las líneas.

Las 4 filas son significativas. La prueba parametrizada cubre los tres pasivos por arrendamiento y la exclusión de ceros. La prueba de media demuestra la nota `basis_break:ifrs16@2019` y la marca M. La prueba de ESEF cubre `ESEF_FORM`.

## Cifras de la puerta

- Pruebas de la tarea más las de basis existentes (`test_basis_ifrs`, `test_chart_closure` y los demás ficheros con basis en el nombre): `61 passed`.
- `ruff check -q --extend-exclude .handoff .`: sin salida (código 0).
- `tools/mutate.py --task p5-8`: 4 KILLED; `KILLS by assertion 4, by error 0, unknown 0`.
- Comprobación de una sola aparición: 1934 filas de `tools/mutations.toml`, cada `old` aparece exactamente una vez en su fichero. Filas malas: 0.
- `git status --short` limpio tras todo (solo había `__pycache__` ignorados).
- No se ejecutó la suite completa, como se pidió.
