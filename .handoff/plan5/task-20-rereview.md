# Re-review Task 20, 79fbd66..406dbd2

Verdict: CHANGES (one small item, R1). Findings 1-6 are FIXED, with the caveat of R1 inside F1.

| # | Status | Evidence |
|---|---|---|
| F1 | FIXED, see R1 | six steps now: capture (with git pull + pip install), golden tests, hand check, full suite, p5-21 rows, record and commit. |
| F2 | FIXED | `-s ... -k measured` command given; the expected failure of `test_the_hand_checked_figures_are_the_engines` (MIN_CHECKED 8) stated. |
| F3 | FIXED | README "Known limits of plan 2" now in past tense; `FinanceCosts` (mark J) matches mapping_ifrs.toml:63-67. |
| F4 | FIXED | consolidated if undimensioned `ifrs-full:Assets`; else parent-only if the separate member; else untagged. Matches report.py:202-203. |
| F5 | FIXED | decision "What the note-only lines leave unknown" and "Changes in later plans" now say Josemi decides with Plan 6; no promise. |
| F6 | FIXED | README and decision state the shared ticker after `fetch <LEI> --sec <TICKER>`; `accounts`/`metrics` ambiguous, ask by LEI or `sec:<CIK>` (company id, resolved by `store.company`). |

## Walk of "How Task 21 is run" as Josemi
- Step 1: commands, flags and positional arguments match argparse and `--help` of both tools. LEIs valid; `--terms` placeholder refused (rc 1, before any request). Env var `VALOR_SEC_USER_AGENT` read (config.py:59). Files land in tests/golden/esef/<NAME>/{cache,CAPTURED.txt} and tests/golden/{DEO,UL}/. Stop conditions (FINDING, no consolidated report, no 20-F from 2019, terms) match the code and plan decision 1/3.
- Step 2: both pytest commands match plan step 2; `-s` present. Env var name correct.
- Step 3: `valor fetch`/`accounts` by LEI, `VALOR_DATA_DIR`, `VALOR_OFFLINE=1`, empty HOME are the plan's own; cache copies for DEO and UL right. fetch builds its context without the SEC contact (cli.py:1562), so offline is fine.
- Step 4: same as plan step 4.
- Step 5: see below.
- Step 6: `git add tests/golden/esef tests/golden/DEO tests/golden/UL docs/decisions/0010-esef-ifrs.md tools/mutations.toml` is exactly the plan's list; the `.capture-*` and bytecode warnings are right (R2 stage dir lives at tests/golden/esef/<NAME>/.capture-*).

## p5-21 rows described, not added
Consistent with the plan: Task 21's own "Files" list has `tools/mutations.toml` under Modify and its step 5 appends the rows after the data exists, so adding them now would be outside Task 20 (and they would fail with no fixtures, since under VALOR_REQUIRE_ESEF_GOLDEN=1 the tests fail, otherwise skip). Anchors checked against the current tree with tomllib/str.count:
- (a) `candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers", judgement = true }]` occurs exactly once in src/valor/data/mapping_ifrs.toml (line 28).
- (b) `    return end.year - 1 if end.month <= 3 else end.year` occurs exactly once in src/valor/esef/report.py (it also is the `old` of p5-3, with other tests: distinct row, as the doc says).
- No p5-21 rows exist now (0), so nothing stale.

## R1 (small, CHANGES): step 5 is prose, not the TOML, and drops a required key
0010-esef-ifrs.md step 5. (1) Row (a)'s `old` is given wrapped across a line inside the string (`candidates = [{ concept = "Revenue" }, {` / `concept = ...`); copied literally it would not match. (2) Neither row mentions `note`, and tools/mutate.py:210 reads `entry['note']` (every existing row has it); a row without it would raise KeyError. (3) `new` for (a) is described, not given. Fix: put the two `[[mutation]]` blocks verbatim (the plan's step 5 text has them, including the `note` strings and `old`/`new` on one line) in the document, or say "append the two rows of Task 21 step 5 of the plan, verbatim".
