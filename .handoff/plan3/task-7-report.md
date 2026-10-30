# Task 7 report

Status: DONE. Commit d4cbf7d (feat(report): interim balance sheet and LTM ratios as tables), branch feat/plan3-t7.

Done: tables latest_balance and latest_market, BALANCE_ROWS, LATEST_MARKET_ROWS, latest_market_tables wired into TABLE_ORDER and report_tables; tests and goldens as in the brief; 8 mutation rows p3-7 (7 KILLED by assertion, 1 by StopIteration as the brief predicted).

Gate: full suite 2487 passed (VALOR_REQUIRE_GOLDEN=1), ruff clean, mutate --task p3-7 all KILLED, anchors.py HEAD: 804 rows, 0 bad, git status clean.

Deviations:
- The brief's old string for the interim latest_stub began at "def latest_stub" (block already contained it); the tree matched the `return {"available"...` hunk as in the brief, no content change.
- The new BALANCE_ROWS line `("net_debt", "Deuda financiera neta", "net_millions")` made the existing task-14 row "the net debt row never shows net cash" match twice. Re-anchored it by extending old/new with `, ("leases"` (unique, same mutation); re-ran mutate --task 14: that row still KILLED (163 assertion, 2 error, 0 unknown).
- Derived-figure footnotes (Task 3) did not affect this task: the pinned expected strings passed as written.

## Ronda 1

Arreglos del veredicto del controlador (I1, M1, M2, M3; M4 y M5 sin tocar).

- **I1.** Prueba `test_a_price_older_than_the_interim_balance_is_said_under_the_ltm_ratios` (la del revisor, tal cual). Pasa con el código actual (es una guarda, no una función nueva); su valor se demuestra con la fila `p3-7` nueva «the warning that the price is older than the interim balance sheet is lost» (`[cell for _, cell in ev_based]` -> `[]`), que debe morir. El ancla incluye ahora la línea de M3 que viene detrás.
- **M1.** `test_report_golden.py`: la fixture carga también WMT (precio 100, mismo patrón que AAPL 250 y KO 70). AAPL: deuda 84.344, liquidez 62.399 y VE interim = capitalización + 84.344 - 62.399, calculado a mano y no leído de la tabla. Prueba nueva de WMT: deuda 50.411, liquidez 11.529 (con su nota «tratada como 0»), VE ajustado = cap + 50.411 + 6.268 + 293 - 11.529, VE con arrendamientos = + 880 + 5.952, rentabilidad FCF = 13.509 / ese VE. Fila de mutación nueva: `adjusted_ev` +1.000 M en `latest.py`, muere en las pruebas doradas.
- **M2.** Etiqueta: «Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)». Actualizada en `report.py`, pruebas y la fila de mutación existente.
- **M3.** Línea nueva bajo la tabla: «Acciones: recuento de la portada del <as_of>» (de `shares.detail.as_of`; no sale si falta). Fijada en el pin sintético, en AAPL (2026-07-17) y en KO (2026-04-28). Fila de mutación nueva que la quita.
- Decisión: la fecha del recuento va como línea de nota y no dentro de la etiqueta de la fila.
- Efecto colateral de la fixture: el bucle de orden de tablas recorre solo AAPL y KO (WMT va sin pares, no tiene `compare`).
