# Revisión Task 2 (plan 5): el normalizador lee ESEF

Commit revisado: 77beded (worktree /home/user/rv-t2). Solo revisión, sin commits.

## Veredicto: APROBADA

0 críticos, 0 importantes, 3 menores/observaciones (ninguna bloquea).

## Verificación propia

- El código de src/ (model.py, normalise.py, periods.py) es el que manda la Task 2 del plan, sin desviaciones. Comprobado con el diff.
- tests/test_normalise_ifrs.py es idéntico, carácter a carácter, al bloque del plan (8 funciones).
- Las 7 filas p5-2 de tools/mutations.toml son idénticas al bloque del plan.
- Nunca se convierte moneda: `_other_units` solo lista las unidades distintas y `other_currency:<unidades>` sale con valor None. El detalle lleva solo `reporting_currency`.
- Orden de decisiones en `_figure`: hueco (gap), luego `other_currency` (solo si `own`), luego `note_only` (solo si `own` y la línea está en la lista), luego `not_tagged`/`no_filing_for_year`. Un año sin informe propio es siempre `no_filing_for_year`.
- `note_only` es un parámetro con valor por defecto vacío. Sin él, la normalización US GAAP no cambia.
- El 20-F de la SEC no pasa la lista, y `test_without_the_note_only_list...` lo fija.

## Hallazgos

1. (Menor, observación) src/valor/normalise.py, bloque `others = _other_units(...)`: la rama `other_currency` también se activa para emisores de la SEC.
   - Es la decisión 4 del plan y es deseada.
   - No he corrido la suite completa, como pedía el encargo, así que la afirmación del plan sobre las pruebas doradas (Apple, Coca-Cola, Walmart y Micron siguen iguales) no está comprobada aquí.
   - Una cifra US GAAP con una unidad extraña que antes salía `not_tagged` ahora podría salir `other_currency:...`.
   - Los consumidores que miran `reason == NOT_TAGGED` (cli.py:284-287, derive.py:67, integrity.py:119, calc.py:253, graham.py:80, report.py:52 `PLAIN_ABSENCE`) tratan un `other_currency:...` como hueco con motivo, no como cero. Es el comportamiento buscado, pero lo cubren otras tareas.
   - Fix: ninguno. El controlador debe confirmar que la suite completa pasa en la integración.

2. (Menor) tools/mutations.toml, fila "an IFRS exchange-rate effect...": muere por `KeyError` y no por aserción (el resumen dice "by error 1").
   - La mutación se detecta de verdad, porque la clave `unmapped_fx_concepts` desaparece. Sin embargo la prueba no tiene `assert "unmapped_fx_concepts" in fx.detail` previo, así que el fallo es indirecto.
   - Fix opcional: usar `fx.detail.get("unmapped_fx_concepts")`. Es el texto literal del plan, así que no se pide cambiarlo.

3. (Menor) No hay prueba de que `note_only` respete un override ni de que una línea con `shadowed` conserve el detalle. El código del detalle `shadowed` en la rama `note_only` no tiene cobertura propia, y ninguna mutación toca esa línea.
   - Bajo riesgo: es una copia de la rama `not_tagged`.
   - Fix opcional: una prueba y una fila de mutación en una tarea posterior.

## Mutaciones: ¿significativas?

Las 7 filas son significativas y distintas entre sí:

- Desactivar `note_only`.
- Desactivar `other_currency`.
- Quitar el `/shares` de `other_currency`.
- Quitar ESEF de las formas anuales.
- Quitar `ifrs-full` del efecto FX.
- Quitar el guard `own` de `note_only`.
- Quitar el guard `own` de `other_currency`.

Las dos últimas cubren el guard `no_filing_for_year`.

## Cifras de la puerta

- Pruebas de la tarea: `8 passed`.
- Con las pruebas de normalise existentes (test_normalise*.py y test_periods.py): `131 passed`.
- `ruff check -q --extend-exclude .handoff .`: sin salida (código 0).
- `tools/mutate.py --task p5-2`: 7 filas, todas KILLED. `KILLS by assertion 6, by error 1, unknown 0`.
- Comprobación de `old` único: 1884 filas de mutations.toml, 0 incorrectas (cada `old` aparece exactamente una vez en su fichero).
- `git status` limpio tras todo. Temp root /home/user/tmp-rv2 borrado.
