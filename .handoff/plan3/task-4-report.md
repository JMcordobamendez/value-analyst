# Task 4 report
Status: DONE. Commit db0f28b (branch feat/plan3-t4).
Done: derive._build stores detail.component_concepts; latest._basis_difference compares them (component:<line>:a!=b, components:not_recorded). 1 test in test_derive, 5 in test_latest, 4 mutations in mutations.toml.
RED seen: 4 failed, 2 passed, as the brief predicted. GREEN afterwards.
Gate: VALOR_REQUIRE_GOLDEN=1 pytest: 2416 passed; ruff clean; mutate --task p3-4: 4 KILLED; git status clean.
Concern: the first full-suite run (chained after mutate.py setup, with parallel tasks 5/6 running) showed 60 failed / 63 errors in unrelated tests (test_sec_client etc.); test_sec_client passed alone and a clean rerun passed fully. Probably transient load/shared-resource interference; not reproduced.

## Fix round 1
Commit 2d960c5. m1: tests for components:not_recorded with the year unrecorded and the YTD recorded (LTM), and both orientations in the derived quarter; mutation row `theirs is None` only. m2: LTM test varying cost_of_sales; twin mutation row. m3 left. Tests added pass at once (code was already correct); the new mutation rows were verified KILLED.
Gate: pytest (PYTEST_DEBUG_TEMPROOT set) 2420 passed; ruff clean; mutate p3-4 6/6 KILLED; git status clean.
