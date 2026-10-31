# Re-review Task 18 fix round (1f9380a..0006ca0)

Verdict: APPROVE.

- 1 (twin check fails on correct data): FIXED. `twins_are_consistent` now asserts conflict implies disagreement. The new test
  `test_a_twin_disagreement_on_an_unmapped_concept_is_not_a_failure` was run in a scratch copy with the old assertion
  `(conflicts == 0) == (disagreements == 0)` restored: it FAILS (`assert (0 == 0) == (1 == 0)`); with the fixed helper it passes.
  It also asserts `disagreements == 1` and no conflict:twins fact, so it checks its own precondition.
- 2 (require gate misses SEC fixtures): FIXED. `_sec_cache` fails under `VALOR_REQUIRE_ESEF_GOLDEN=1`, skips otherwise. Harness with
  `tests/golden/UL` removed and the flag on: the IFRS 16 test fails ("no frozen SEC fixture for UL"). Residual: the cross-check for a
  company with no 20-F (Inditex, `sec` None) still skips, which is correct. `VALOR_REQUIRE_GOLDEN` is still not read (by design).
- 3 (bare KeyError): FIXED (`facts.get` plus a message naming the row).
- 4 (vacuous balance test): FIXED (`assert with_balance`).

Re-run: synthetic harness (seeded ESEF world, 20-F caches EJM and UL, 9 SOURCES rows) against the fixed bodies, flag on: `16 passed`.
Real file: no flag `4 passed, 34 skipped`; `VALOR_REQUIRE_ESEF_GOLDEN=1` `1 failed, 4 passed, 33 errors`; `VALOR_REQUIRE_GOLDEN=1`
`4 passed, 34 skipped`. ruff: no output. git status: only this report untracked.
