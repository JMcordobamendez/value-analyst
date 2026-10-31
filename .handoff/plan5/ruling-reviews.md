# Ruling on plan reviews A and B (controller, 2026-10-31)

Both reviews: APROBADO CON CAMBIOS, 0 blocking. All "importante" findings accepted.

## Accepted, must be amended
- A1 Task 3: `fiscal_end` bounds the period to a 300-400 day duration (multi-year facts ignored); test + mutation row.
- A2 Task 2: test that kills the `own` guard of `note_only` and `_other_units` (year without a filing -> `no_filing_for_year`); both mutants must die.
- A3 Task 4: twin-filing tiebreak by `date_added` actually tested (dates inverted against filing_id order).
- A4 Task 3: parent-only detection resolves the axis by namespace (any prefix bound to the IFRS namespace), not by the literal `ifrs-full:`; state the heuristic limit in the plan and in decision 0010; Task 21 checks it on the three real filings.
- B1 Parallelism map: Task 11 also depends on Task 6; fix the map and the wording "5, 6, 7 y 10 independientes de la 3" (A-minor 7).
- B2 Re-fetch must not destroy data: a second `valor fetch <LEI>` without `--ticker` keeps the stored ticker, ISIN and `detail.sources` link; `fetch` accepts the ticker of a stored ESEF company; SKILL.md wording fixed. Tests for each, executed.
- B3 Task 21 step 3: `mkdir -p` and copy into `.../cache`.
- B4 `dep_ppe` / `lease_interest` note_only consequence: Task 18 and Task 21 measure and record which metrics are unknown for Inditex, Diageo, Unilever; a row in "Lo que este plan deja fuera" (the note-reading path is Plan 6 PDF import territory).

## Minors accepted
- March year-ends vs 20-F pairing in Task 13: pair by actual fiscal period end, test with a March FYE.
- `IFRS_MODIFIED` accepts "were not restated" / "elected not to restate"; tests.
- `IFRS_READ` texts for modified/full retrospective tested.
- Narrower fallbacks carry the J mark like other narrower fallbacks.
- Name search: words in any order; escape `%` and `_`.
- `--terms` rejects the step-1 placeholder literal and empty text.
- ESEF-only fetch does not require the SEC contact.
- Task 18: IFRS 16 test asserts presence, not the exact event list; SOURCES.md reader accepts thousands separators; Task 21 stops and reports if no 20-F for UL or DEO.
- `capture_esef.py`: write to a temp dir and swap, so a failure leaves the previous capture intact.
- Task 21 step 1: drop the hard-coded machine path from `git pull`.
- Remove Pluxee/Sodexo mentions from code comments (keep only the prohibition in the plan text).

## Minors not amended (recorded)
- `error_count` stored only: documented as informational, not used in selection.
- Financial-detector false positive override: recorded in "deja fuera" unless an existing override mechanism already covers it (planner checks and says which).
- Mixed us-gaap + ifrs-full SEC filers read as US GAAP: recorded as a limit in "deja fuera".
- Stale `summary` in `detail.sources`: fix only if trivial (recompute on write); otherwise document.
