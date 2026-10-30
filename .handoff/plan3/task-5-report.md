# Task 5 report
Status: DONE. Implemented exactly per brief (FILING_MISSING in model.py; Grid.v and _null_from in calc.py; 4 tests; 4 mutations p3-5, all KILLED).
Red verified: 3 failed, 1 passed as expected. Full suite with VALOR_REQUIRE_GOLDEN=1: all green on rerun, ruff clean.
Note: the first full run (while parallel tasks loaded the machine) gave 69 failed/55 errors, all in tests/test_sec_client.py; that file passes alone (116 passed) and the full rerun was green, so it is load-related flakiness, not my change.

## Fix round 1
I1: boundary test (first/last covered year of a line without filing stay no_filing_for_year) + 2 rows. I2: test with a gap right after the short-history year + row on `_is_history`. O1: `growth.falling_years` now walks every calendar year (range), so a year without a report voids the count (`filing_missing:<line>@<year>`) instead of comparing across it; test + row. M1: test for a grid with no covered year + row. M2: `analyse`/footnote test (roic last5, fcf last5, count, metrics_returns table). Full suite 2419 passed, ruff clean, 9/9 p3-5 rows KILLED.
