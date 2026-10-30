# Task 1 report: tools/mutate.py says why it kills

Status: DONE_WITH_CONCERNS (see concerns).

Done: followed the brief verbatim. 21 new tests were written first and seen failing (20 failed, 1 passed, as predicted). Then `failure_kind`, the `report` parameter of `run_tests`, the `KILLED  (kind)` verdicts and the final `KILLS by ...` line were added. Six `p3-1` rows were added to tools/mutations.toml.

Tests: tests/test_mutate.py 52 passed. Full suite `VALOR_REQUIRE_GOLDEN=1 pytest`: 2403 passed. ruff clean.
Mutations: `--task p3-1`: six `KILLED  (assertion)`, summary `KILLS by assertion 6, by error 0, unknown 0`. `git status` was clean of source changes after the run.

Concerns:
- The encargo gate says `--task 1`, but the new rows are labelled `p3-1` (as in the brief), so `--task 1` selects Plan 1's task-1 rows. I ran both. `--task 1`: 2 rows, both KILLED, one `(error: KeyError)` and one `(assertion)`. Plan 1's row "a derived figure carries the N flag without the evidence..." dies only by KeyError, which is exactly what this feature surfaces. No verdict changed.

## Fix round 1

I1: an AssertionError counts as `assertion` only if its message shows pytest's rewritten form (`assert ...`, `AssertionError: assert ...`, or a later `assert` line); a bare or hand-raised AssertionError is `error: AssertionError`. Real pytest 9 emits the `AssertionError: assert ...` prefix for multi-line explanations, so that form was added beyond the review's suggestion. Docstring updated; e2e toy-project test covers both.
I2: new table cases (RuntimeError/StopIteration without colon, multi-line setup error, teardown), e2e `os._exit(1)` -> `KILLED  (unknown)` (also exercises the missing-report guard). M1: an unreadable failure no longer hides a later assertion. Eight new p3-1 rows (14 total), all KILLED; one of them (multi-line DOTALL) dies as `(unknown)`, which is fine.
Gate: 2414 passed (VALOR_REQUIRE_GOLDEN=1), ruff clean, `mutate.py --task p3-1` 14/14 KILLED, git status clean, no background jobs left.
