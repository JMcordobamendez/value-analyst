# Re-revisión Task 8 — commit 4f5eae9 (sobre 0385ff1), worktree /home/user/wt-c89

## Veredicto: APROBADA

- (a) **ARREGLADO.** `test_the_ifrs_16_lines_are_exactly_these` fija `BASIS_LINES["ifrs16"]` como la tupla completa. La fila nueva p5-8 quita ppe_net, other_noncurrent_assets, total_current_liabilities y total_liabilities, y queda KILLED.
- (b) **ARREGLADO.**
  - `test_an_early_adopter_of_2018_has_its_event_in_2018` comprueba el año y el `period_end`.
  - `test_a_company_with_no_lease_concept_at_all_has_no_event_and_still_a_coverage` comprueba que no hay evento y que la cobertura sigue ahí.

Hallazgos nuevos: ninguno. El cambio en `report.basis_extra` (estándar desconocido, sin notas) es correcto y está cubierto por una prueba parametrizada (`jgaap`, `IFRS-FULL`, vacío) y por su fila de mutación. La prueba de cableado de `report-tables` está cubierta por 2 filas de mutación p5-9.

## Cifras
- Pruebas (test_basis_ifrs, test_basis_reading_ifrs, test_chart_closure): 45 passed.
- ruff: sin salida.
- `mutate.py --task p5-8`: 5 KILLED (`KILLS by assertion 5, by error 0, unknown 0`).
- `mutate.py --task p5-9`: 14 KILLED (`KILLS by assertion 14, by error 0, unknown 0`). Lo ejecuté también porque el commit añade filas p5-9.
- Comprobación de una sola aparición de `old` en todas las filas: 0 malas.
- `git status` limpio.
