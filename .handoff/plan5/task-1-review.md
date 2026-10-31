# Revisión Plan 5 Task 1 (mapeo IFRS), commit en /home/user/rv-t1

## Veredicto: APROBADA (0 bloqueantes, 1 importante, 2 menores)

Cumple la tarea tal como la pide el plan. `mapping_ifrs.toml` es idéntico, salvo el salto de línea final, al bloque del plan. `chart.py` (`MAPPING_FILES`, `load_ifrs`, `load_for`, `note_only_lines`) coincide con el plan. La prueba de cierre se adaptó como pide el plan. Las filas p5-1 son todas reales y las 6 mueren.

## Hallazgos

1. **Importante.** `src/valor/data/mapping_ifrs.toml:102`: el concepto `ifrs-full:DividendsRecognisedAsDistributionsToOwnersOfParentPerShare` es dudoso en la taxonomía ifrs-full.
   - Evidencia: recuerdo el elemento por acción como `DividendsRecognisedAsDistributionsToOwnersPerShare`. El `...OfParent` que conozco es el importe, no el "por acción". No hay taxonomía en el repo ni red para comprobarlo (solo aparece en el propio toml y en el plan).
   - Efecto: si el nombre no existe, `dps` nunca se mapea. Es `note_only`, así que se vería como "en notas" aunque el informe lo etiquete.
   - Arreglo: comprobar en la taxonomía ifrs-full 2025/2026 (Task 21 o antes), corregir el nombre y fijarlo con un test del nombre exacto. Los demás nombres revisados (unos 100) me parecen plausibles y reales (por ejemplo `CurrentRestrictedCashAndCashEquivalents`, `NoncurrentPortionOfNoncurrentBorrowings`, `AdjustedWeightedAverageShares`, `PaymentsToAcquireOrRedeemEntitysShares`). No pude validarlos contra la taxonomía real.

2. **Menor.** `tests/test_mapping_ifrs.py:48-57`: las marcas J de varias líneas no tienen prueba. Probé a quitarlas una a una y los 12 tests de `test_mapping_ifrs.py` siguen verdes.
   - `amort_other` (`toml:50`): sin la J pasa.
   - `restricted_cash`, concepto `CurrentRestrictedCashAndCashEquivalents` (`toml:107`): sin la J pasa.
   - La J del segundo candidato de `capex_ppe`, y las de `da_total`, `pension_deficit`, `sbc` y `dps`: tampoco las fija ningún test. No las probé una a una; solo quité la primera coincidencia de `sign = -1, judgement = true`, y el test pasó.
   - Arreglo: ampliar la lista de `test_the_wider_concepts_are_judgements...`. Por ejemplo, `amort_other` con J en su único candidato, y `restricted_cash`, `capex_ppe`, `sbc`, `dps` y `pension_deficit` con `[False, True]`. Añadir una fila de mutación para `amort_other`.

3. **Menor.** Cobertura de otras líneas.
   - `interest_paid` (`toml:264`) no contempla el concepto de inversión; no es un error.
   - `disposals` solo cubre ventas de PP&E, igual que US GAAP. Es coherente con la tabla US, y los cobros por ventas de filiales quedan como hueco, no como una cifra equivocada.
   - Sin acción; solo constancia.

## Verificado sin hallazgo

- Las líneas sin candidato (12) llevan comentario con el motivo, y el test lo exige.
- La lista `note_only` coincide con la decisión 3 del plan. `interest_expense_debt` figura en ella, pero solo se aplica si el año no etiqueta ninguno de sus candidatos.
- Los signos de pagos son -1 en todos sus candidatos, incluido el IAS 17 de `lease_principal_paid`. `other_investing` es +1, correcto porque es un neto firmado.
- `DepreciationExpense` es ambiguo y no es candidato de ninguna línea.
- Los más anchos o los que toman la parte por el todo llevan J (`InterestExpense`, `FinanceCosts`, `TradeAnd*`, `...IncludingRightofuseAssets`, `LongtermBorrowings`, `NoncurrentProvisions`, `CurrentInvestments`, el dividendo a la matriz, `PurchaseOfTreasuryShares`, `ProceedsFromNoncurrentBorrowings`, `RepaymentsOfNoncurrentBorrowings`, `RevenueFromContractsWithCustomers`).
- No hay líneas mal mapeadas por duplicado, y `other_finance_costs` queda vacía a propósito.
- `load_for` rechaza una norma desconocida en vez de usar US GAAP, y `note_only_lines` valida tipo, líneas desconocidas y repetidas.
- Mutaciones: cada una mata por aserción. Es significativa la del signo del principal del arrendamiento, que es la de FCF del Review Focus 7. El resto: J de `FinanceCosts`, `ambiguous`, repetidos en `note_only`, el repliegue silencioso a US GAAP y la J de `Revenue`.

## Cifras de la puerta (lo que vi)

- Tests de la tarea (`tests/test_mapping_ifrs.py` + `tests/test_chart_closure.py`): 18 passed en 0.78 s. La suite completa se omitió, como se pidió.
- `ruff check -q --extend-exclude .handoff .`: sin salida (limpio).
- `tools/mutate.py --task p5-1`: "KILLS by assertion 6, by error 0, unknown 0" (6/6 KILLED).
- Comprobación de unicidad de `old` en `tools/mutations.toml` (tomllib): 1877 filas, 0 malas (`old` encontrado exactamente una vez en cada fichero).
- `git status --short` limpio tras todo (también tras mis pruebas de mutación manuales, que restauré). Borrado `/home/user/tmp-rv1`.
