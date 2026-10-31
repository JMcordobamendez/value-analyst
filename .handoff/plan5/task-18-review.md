# Review Task 18 (1f9380a, diff 15aa989..1f9380a): ESEF golden tests

Verdict: CHANGES (one medium defect in a test body that real data can trip, one medium hole in the
require gate; nothing blocks the skip behaviour).

## What ran
- `tests/test_esef_golden.py`: `3 passed, 34 skipped`. With `VALOR_REQUIRE_ESEF_GOLDEN=1`: `3 passed, 1 skipped, 33 errors`.
  With `VALOR_REQUIRE_GOLDEN=1` alone: `3 passed, 34 skipped` (the file never reads that variable).
- ruff (`--extend-exclude .handoff .`): no output. `git status`: clean.
- Test bodies exercised on a synthetic fixture (wrapper in the temp root repointing GOLDEN/SOURCES/COMPANIES;
  worlds from `esef_support.seed_esef_world`, SEC 20-F caches from `factories.seed_sec`/`seed_tickers`):
  all 9 world tests, the 20-F cross-check (real `_cik`, `fetch_sec(... ifrs_mapping)`, `merge`), the IFRS 16 20-F test
  (with Assets 2018 and RightofuseAssets 2019 seeded), `checked`/`measured` and the hand-checked test with 9 valid rows
  (incl. thousands commas) ran and passed. A SOURCES row "39.864,0" of INDITEX fails with "does not read"; fewer than 8
  rows fails under the ESEF flag. Every API the tests use exists with the shape they assume.
- Paths match Task 21: `tests/golden/esef/<NAME>/cache`, `tests/golden/DEO|UL/cache` (as `capture_golden.py` writes).
  The tests use no CLI at all, so `fetch`/`--sec`/`--primary` are not relied on.
- `tools/capture_esef.py` does not exist at this commit (Task 17 not in this tree); only the message names it.

## Findings

### 1. MEDIUM: twin check can fail on correct data (tests/test_esef_golden.py:117-121)
`assert (conflicts == 0) == (disagreements == 0)`. `disagreements` counts every standard ifrs-full figure on which twins
differ (client.py:216-223), but a `conflict:twins` fact exists only if that figure maps to a stored line of the winning
report (pipeline.py:100-115). Reproduced: seeded twins disagreeing on an unmapped ifrs-full concept give
`(0 == 0) == (1 == 0)` -> AssertionError although the engine is right. Inditex (language twins) and Unilever
(GB/NL twins) are exactly where an unmapped or comparative-year disagreement is plausible; Task 21 would then blame the
engine for a test bug.
Fix: assert the implication only: `if conflicts: assert disagreements`, and that every conflict fact's
`detail["alternatives"]` has two documents; or compare against the mapped subset.

### 2. MEDIUM: require gate does not cover the SEC fixtures (lines 141-144, 157-159)
With `VALOR_REQUIRE_ESEF_GOLDEN=1` (and with `VALOR_REQUIRE_GOLDEN=1`) a missing `tests/golden/DEO|UL/cache` still
skips the cross-check and the Unilever IFRS 16 test (observed: `1 skipped` under the flag). Task 21 decision 1 says the
IFRS 16 test is never lowered; a forgotten `capture_golden.py UL` would pass the gate silently. The file never reads
`VALOR_REQUIRE_GOLDEN`.
Fix: in both places fail instead of skip when `os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1"` (for the 20-F of
a company whose spec `sec` is not None, and for UL).

### 3. LOW: hand-checked test KeyError instead of a message (line 216)
`world.facts[(line, year)]` raises a bare KeyError for a SOURCES row whose line is not a chart id or whose year is outside
the window. Fix: `f = world.facts.get(...)`; `assert f is not None, (name, line, year)`.

### 4. LOW: vacuous or brittle corners
- Line 112-114: if no year has a total_assets value, `with_balance` is empty and the test passes; the revenue/assets test
  (103-107) covers it only partly (an `other_currency` reason also passes). Add `assert with_balance`.
- Line 126: `gaps and ...` fails for a company with no unmapped extension; acceptable but a finding if Inditex has none.
- Line 217 compares `millions * M` exactly; a figure printed to 1 decimal in millions (e.g. 1,234.5) is fine, but a
  rounded printed figure vs. XBRL value difference will fail by design (a finding per decision 4).

### 5. INFO
The assertions that depend on real data (revenue concept `ifrs-full:Revenue` for Diageo, periods, currencies,
`extension_scan` package statuses) could not be exercised; they are only as right as decision 0002. Assertions otherwise
check real things (period ends, status/value/source/concept, identity, anchors, currency isolation) and would catch
engine regressions.

## Verdict
CHANGES: fix 1 and 2 before Task 21 relies on these tests.
