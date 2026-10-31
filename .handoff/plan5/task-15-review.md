# Revisión Task 15 (Plan 5): métricas de un arrendatario NIIF 16

Rama feat/plan5-t15, HEAD 08bcb3c (código en 178e5a2). Revisión independiente, sin modificar el worktree.

## Veredicto: APROBADA

Hallazgos: 0 bloqueantes, 0 mayores, 0 menores, 2 observaciones (informativas, sin acción obligatoria).

## Verificación contra la Task 15
- `src/valor/metrics/capex.py`: el código, las pruebas y las 4 filas de mutación coinciden literalmente con el plan (sin adaptaciones).
- Arrendatario NIIF 16 con principal sin etiquetar: `lease_principal` devuelve `missing(...)` con el motivo exacto `missing_input:lease_principal_paid@2025(not_tagged_but_ifrs16_lease_liabilities_reported)`, y `fcf` queda en None. No se inventa cifra.
- US GAAP: la rama nueva exige un concepto `ifrs-full:` con valor > 0, así que el cero juzgado de la decisión 0006 queda intacto (prueba y mutación 2 lo fijan). Sin regresión: los 60 tests de métricas/capex existentes pasan.
- Emisor IFRS sin arrendamientos (valor 0): principal 0, no desconocido (mutación 3 `>=` lo mata).
- `BROAD_CAPEX` incluye el elemento IFRS ancho; la prueba de doble conteo falla sin él (mutación 4).
- Las pruebas fallarían con una implementación errónea: cada una ataca una rama distinta y las 4 mutaciones mueren por aserción.

## Observaciones (sin severidad de bloqueo)
1. (info) `src/valor/metrics/capex.py`, `_ifrs16_leases`: solo mira `lease_current`/`lease_noncurrent`; un emisor IFRS que informe solo otro concepto de arrendamiento no se detectaría y caería en el cero juzgado US GAAP o en 0. Es el alcance que fija el plan; no se pide cambio.
2. (info) La línea de `BROAD_CAPEX` supera el ancho típico, pero ruff pasa limpio (la configuración la admite).

## Cifras de la puerta (vistas por mí, sin suite completa)
- `tests/test_metrics_ifrs.py`: 7 passed.
- `tests/test_metrics*.py` + `tests/test_capex*.py`: 60 passed.
- ruff (`--extend-exclude .handoff .`): sin salida, código 0.
- `tools/mutate.py --task p5-15`: 4 KILLED; `KILLS by assertion 4, by error 0, unknown 0`.
- Comprobación de `old` en mutations.toml: 1875 filas, 0 con recuento distinto de 1.
- `git status` del worktree limpio tras mutar; temp root /home/user/tmp-rv15 borrado.
