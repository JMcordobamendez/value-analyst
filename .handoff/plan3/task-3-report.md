# Task 3 report
Status: DONE. Implemented exactly per brief. Red seen first (ImportError on DERIVED_IDENTITY).
Note: brief's metric_support change had to be applied to the value branch of one_fact (only the missing branch already had detail=c.detail); without it 3 tests failed.
Suite: VALOR_REQUIRE_GOLDEN=1 pytest: 2410 passed; ruff clean; mutate p3-3: 7/7 KILLED; git status clean after.

## Fix round 1
I1: three earlier rows re-anchored (task 7 blocks, task 18 now on calc.from_fact, final report). Two more "final" rows were broken/surviving by the M4 refactor (re-anchored; added a repeated-note assertion). anchors.py HEAD: 0 bad.
M4: report._computed says "usa una cifra calculada por identidad contable / como suma de filas del balance" for notes-driven cells; own text "calculada ..." only for the line with detail.derived (which suppresses the "usa" of the same kind). Tests + 4 new p3-3 rows.
M1: "ambas" footnote text pinned. M2: test_calc tests pin kind per _HOW and no-assumed-zero. M3: calc.derived_note made public; report uses it (ValueError on unknown), tested.
Gate: full suite 2412 passed (before the last test-only assertion; test_report re-run green), ruff ok, mutate p3-3/7/18/final all KILLED.

## Fix round 2
N1: latest._piece now keeps fact.detail["derived"] in the cell detail, so Walmart's derived gross profit (quarter/ytd, Actual and Año anterior) says "calculada por identidad contable"; Variación and Margen bruto say "usa ...". Golden test added (new tables_WMT report-tables run in test_golden_peers fixture) - seen failing first. Comment of the by_identity unit case corrected (it is a dependent ratio). New p3-3 row (drop **own) killed by the golden test.
Gate: full suite 2413 passed, ruff ok, p3-3 / final / 18 no SURVIVED/BROKEN, anchors.py HEAD 0 bad, git status clean.
