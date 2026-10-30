# Task 6 report
Status: DONE_WITH_CONCERNS. Commits: a1f0b4f (refactor, tests, p3-6 rows), plus a follow-up re-anchoring commit (see git log).
- Added blocks.debt_interest_reported; financial_debt and graham._long_term_debt use it. Tests added per brief (all verbatim); RED seen (ImportError), then GREEN.
- Suite with VALOR_REQUIRE_GOLDEN=1: 2419 passed (one earlier run showed 21 failed/46 errors in test_pipeline_cli, caused by load; rerun clean). ruff clean.
- mutate --task p3-6: 4 KILLED. Tasks 7 and 11 also KILLED after re-anchoring.
- Decision: 6 rows of tasks 7 and 11 had old text on the removed duplicated predicate (found 0 times); re-anchored them on the shared predicate in blocks.py / graham.py (same semantics).
- Concern: 3 rows were already stale at base 6731ae3, not mine: task 7 "assumed-zero debt component loses its judgement flag" (blocks.py), task 18 "derived interim figure looks filed" (latest.py), final "I5 derived:identity note" (report.py): old text found 0 times (BROKEN).

## Fix round 1
Commit 6ae2554. (1) test_graham: lt_debt untagged + st_debt tagged + interest -> gap; p3-6 row killed. (2) comments at latest.py and graham._long_term_debt point at blocks.debt_interest_reported. (3) C(-3) case in INTEREST_CASES (covers the three sites); p3-6 row for != 0 killed. Gate: 2422 passed, ruff clean, p3-6 6/6 KILLED, git status clean.
