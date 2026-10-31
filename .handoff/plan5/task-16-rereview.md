# Re-review Task 16 fix round (eb6bf04..84d2ae4)

Verdict: APPROVE.

Run: test_identity_table + test_report_cli 22 passed; ruff clean; mutate p5-16 "KILLS by assertion 14, by error 0, unknown 0"; once-check 2050 rows, 0 bad; git status clean (only this file untracked).

- F1: FIXED. New CLI tests cover --primary sec (source, contrast, 11 equal/1 conflict), esef primary from the other side, years window (--years 2), SEC-only IFRS, US GAAP via report-tables. The five mutants I ran before now die (they are rows in mutations.toml).
- F3: FIXED. A linked pair shows CIK 0000888888 in both primary views; test pins it.
- F4: FIXED. Texts of other_currency, conflict:sources, conflict:twins pinned by equality and by mutation rows.
- F2: unchanged, per ruling.

## Point 1: widening to LEI/ISIN/CIK
Correct today, fragile in principle (LOW). The link ("sources") is stored only on the ESEF company, so the lei: view is the only one with a link; the sec: id carries no link and no pair data (checked in the test: --primary sec still reports through lei:). The twin is always a SEC company, and pipeline.py:123/304 build it with cik only (no lei, no isin), so in practice only the CIK crosses; own values win (`value or other`). So no wrong-entity identifier can appear unless the user links the wrong ticker with --sec, which already corrupts the figures and shows in the cross-check row. Suggested hardening: take only the CIK from the twin (an ADR/US line ISIN or LEI of a different security would otherwise be shown as the ESEF filer's). Not blocking.

## Point 2: NO_FILING_FOR_YEAR mutant "equivalent for every CLI input"
Plausible but not proven. I found no reachable CLI case: calc years only include years with a non-padding fact (or a label-collision displaced one), own years give NOT_TAGGED not NO_FILING, and merge keeps a primary padding fact only when the secondary does not cover that year or lacks the line (the chart is shared). I probed the label-collision (displaced year) fixture with the mutant: the "Años por fuente" row was identical (SEC 2019-2021), because the displaced year still has real facts from the other filing. A displaced year with no real fact at all was not constructible. The stub test of cli._facts is therefore a legitimate guard of the defensive filter, not a stand-in for a reachable case; acceptable.
