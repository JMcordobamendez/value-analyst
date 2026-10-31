# SDD ledger — Plan 5 (ESEF/IFRS)

Owner (2026-10-31, live): after Plan 4 merged (e384b71), "Dale" → continue with Plan 5 the same way as Plan 4: plan (Opus planner), two independent Sonnet reviews, amendments, scoped re-review, then implementation with parallel Sonnet implementers and per-task fresh Sonnet reviews, final Opus review, full mutate, merge into main.
Constraints carried: no live SEC/Alpha Vantage calls, no real config, no vault, Josemi's Pluxee analysis stays unread (Plan 7). Tests are offline (tests/conftest.py blocks the network). Any ESEF test data must be frozen fixtures in the repo; fetching public ESEF filings to build fixtures is a decision for the planner to state explicitly (source, licence, size) — live calls never in tests.

## 2026-10-31: plan drafted (6f576ec), reviews launched
- Opus planner done: 21 tasks (20 offline + T21 [red] capture). Planner claims: 94 p5 rows KILLED, suite 5225 passed + 31 skipped at t20. Not yet independently verified.
- Pushed feat/plan5-plan.
- Review A (Sonnet): header + Tasks 1-10, applied on scratch clone. Review B (Sonnet): Tasks 11-21, closing, parallelism map.
- Ruling: T21 needs network (filings.xbrl.org, GLEIF, SEC UA) -> left for Josemi/controller as an explicit recorded step; Plan 5 merge proceeds with ESEF golden tests skipping, same as Plan 4 T18.

## Re-review: APROBADO (0 blocking, 0 important, 4 minors)
- Re-reviewer saw: 121 p5 rows KILLED, ruff clean, suite 5251 passed + 34 skipped, B2 scenario executed OK.
- Ruling on minors: (1) Task 11 Consumes now names Task 6's esef_support tail — fixed. (2) shared ticker after `fetch --sec` -> `ambiguous`: recorded in "deja fuera", ask by LEI or sec:<CIK>. (3) `--terms` rejecting <> : accepted as is (placeholder guard). (4) Task 19 header count 1 vs 2 red: cosmetic, implementer reports actual count.
- Implementation waves (from the plan's map): W1 = chain 1->2->3->4 + Task 13 + Task 15 in parallel; W2 = 5, 6, 7, 10, (8->9); W3 = 11 and 12; W4 = 14; W5 = 16, 17, 18; W6 = 19, 20. Each task reviewed by a fresh Sonnet.
- Integrated so far on feat/plan5: T15, T13 (+fix), T1-T4 (+fix round 1), T5. Pending small fixes: c1 round 2 (NotJson, SourceRefused, skipped-fact trace), T10 (empty/duplicate/case LEI), T7 (latest date only, deterministic evidence, Assets duplicates).
- Ruling T7 M2: captive finance arm tagging bank elements stops as bank (spec says continue with J mark) -> recorded in "deja fuera" as a known false positive, pinned by a test; needs segment data (phase 3).
- Ruling T5 minors (schema basename, English label ranking, duplicate anchors, unrelated malformed XML rejects package): accepted as is, recorded here.
- T10 re-review APROBADA; note on pre-existing lower-case LEI rows: none can exist (migration 4 adds the columns), accepted.
- T6 fix: gleif.search returns Candidates (list subclass) with .more; Task 14 implementer must surface 'more candidates' in find output when .more is True.
- T6 re-review APROBADA. Residual: gleif.isins with non-dict attributes -> AttributeError (API never does it), accepted. Task 14 must read Candidates.more right after search, before slicing.
- T7 final fix (latest date from instant Assets) is exactly the re-reviewer's proposed code; controller checked diff + 17 tests pass; integrated without a third review.
- c89 (Tasks 8-9) fix round 4f5eae9; scoped re-reviews FIXED (task-8/9-rereview.md); integrated as 71e6097 (1981 rows, 0 bad). Ruling: T9 LOW remainder (no end-to-end test of `basis["readings"]` in report-tables) accepted, parked. Two stale p5-3/p5-4 rows in c89 came from base e84ce10, not c89. Re-reviewers ran mutate concurrently in wt-c89: controller re-runs p5-8, p5-9, p4-3, 14 on feat/plan5. W3 started: T11 (wt-t11), T12 (wt-t12) from 71e6097.
- Controller-run on feat/plan5 71e6097 (sequential): p5-8 5 KILLED, p5-9 14 KILLED, p4-3 22 KILLED, task 14 165 KILLED (162 assertion, 3 error); git status clean. T11 fix round 4067a35 (5 points), scoped re-review sent. T12 f87f0f2: 3 older rows (12, 14, final) lost anchors to the plan's own cli.py changes; ruling: T12 implementer rewrites them keeping intent and re-runs those sets.
- T11 re-review APPROVE (narrowing to DocumentTooLarge accepted: DocumentTooLarge/TooDeep are the only ValueError cases; LOW lxml residual unchanged, parked). Integrated 0be6c2c..83ffeb4, 2002 rows 0 bad.
- T12 review APPROVE + 2 LOW gaps closed by tests only (47fe0f1, controller-checked diff). Integrated 431a32b..b9c553b, 2010 rows 0 bad. Ruling: re-anchoring older rows 12/14/final accepted (intent kept, sets 12/14/final all KILLED per implementer).
- Controller gate on feat/plan5 b718f9a: full suite 5281 passed (7:34, VALOR_REQUIRE_GOLDEN=1); ruff clean; mutate p5-11 21 KILLED, p5-12 8 KILLED, final 49 KILLED; git status clean. W4: T14 started in wt-t14 from b718f9a.
- T14 b35d5f3 review CHANGES: F1 MED SourceRefused swallowed in 3 places; F2-F6 LOW. Rulings: fix all; --primary sec without --sec = usage error; find by ISIN/LEI needs no SEC contact; two ESEF on one ticker at fetch = ambiguous; F5 test-first, each company checked with its own mapping; contract comments corrected.
- T14 fix round 3ce8f21: re-review FIXED F1, F3-F6 and test gaps; F2 exit code was 2 (EXIT_AMBIGUOUS); corrected ruling: usage errors exit 1 like the rest of the CLI. Controller fixed it (96f8f2e): 223 focused tests passed, ruff clean, p5-14 26 KILLED, 2036 rows 0 bad. Integrated up to 5df36cc. W5: T16, T17, T18 in parallel from it.
- W5: T16 eb6bf04, T17 4f10a7b, T18 1f9380a done; reviews sent. T18 review CHANGES (2 MED: twin implication assert, DEO/UL cache must fail under VALOR_REQUIRE_ESEF_GOLDEN; 2 LOW); ruling: fix all, with a synthetic regression test.
- T17 review CHANGES (M1-M3 test gaps, 9 surviving scratch mutants; L1-L4). Rulings: fix all; L2 no escape flag (scope), clear message instead; L4 ISO date validation.
- T16 review CHANGES. Rulings: F1 fix (CLI tests + rows for 5 survivors, pin US identity content); F2 NOT changed: plan pins bare '—' for an identifier the company lacks, an explicit absence, not a blank; F3 fix (linked pair shows the 20-F's CIK); F4 rows for the 3 new GAP_TEXT reasons.
- T18 re-review APPROVE (regression test confirmed to fail on the old assertion; synthetic harness 16 passed). Integrated up to f96636f.
- T16 re-review APPROVE. LOW fragility (twin LEI/ISIN could cross) closed by controller: only the CIK crosses (f2d752b; 52 tests, ruff, p5-16 14 KILLED, 2050 rows 0 bad). NO_FILING_FOR_YEAR mutant judged unreachable via CLI, stub test accepted.
- T17 re-review APPROVE; 9 scratch mutants all killed. Residuals parked: R1 double failure in restore can lose previous capture (git keeps it); R2 a SIGKILL leaves a hidden .capture-* dir beside the fixture: delete by hand, never commit (goes in Josemi's Task 21 notes).
- T16 and T17 integrated up to 0d8d7b6, 2072 rows 0 bad. W6: T19, T20 from it.
- T20 79fbd66 review CHANGES (2 MED: Task 21 runbook incomplete, measured-table command missing; 4 LOW). Ruling: fix all.
- Controller gate on feat/plan5 5f2f8eb: full suite 5355 passed + 34 skipped (9:12); ruff clean; p5-16 14, p5-17 22, p5-14 26 all KILLED; tree clean.
- T20 re-review: F1-F6 FIXED; R1 (p5-21 rows as prose) fixed by controller: verbatim TOML block, both anchors once, note present. Integrated.
- T19 a4791ef review CHANGES: HIGH after fetch --sec every reading command must take the LEI (shared ticker is ambiguous); MED sec:<CIK> not valid for fetch; MED unsupported_query missing from contract + stale ISIN message; 7 LOW. Ruling: fix all, including the cli.py message and a contract test covering exception-mapped codes.
- Josemi (2026-10-31): Task 21 stays pending for him; merge to main proceeds without it (ESEF goldens skip until the capture). Runbook in docs/decisions/0010-esef-ifrs.md 'How Task 21 is run'.
- T19 fix round (10 findings) re-review APPROVE (551c6a1; p5-19 18 KILLED, 2090 rows 0 bad). Integrated as dc8b6be. Minor note accepted: after --sec the run folder is named by the LEI. All tasks done except Task 21 (Josemi, pending). Next: final Opus review.
- Final Opus review (52317e0): CHANGES, 2 MED + 6 LOW. Rulings: fix all.
  F1: use the primary's currency in `_analysable` (CLI test with a USD 20-F).
  F2: only the primary's own-report years count; a comparative-only year is taken whole from the cross-check, and its comparatives are still compared.
  F3: `gaps` gets a pointer to the primary's gaps (`primary_gaps: sec:<CIK>`); SKILL.md step 3 says to resolve gaps and overrides there when `cross_check.primary` is `sec_xbrl`.
  F4: a re-fetch keeps the stored primary unless `--primary` is given; `chosen_by` says it was kept.
  F5/F6: correct the texts.
  F7: relabel the non-primary basis events by `period_end`.
  F8: an ISIN-shaped code is checked before `_sec_ready`.
  Fix round in wt-fin (branch feat/plan5-final from 52317e0).
- Final re-review (8f09075): F1-F8 FIXED. New: N1 (MED-LOW) an override on sec:<CIK> never applies when the ESEF --ticker equals the SEC ticker (the `next` text points to the wrong fetch); N2 (LOW) `chosen_by` nests "kept from..." on every re-fetch. Rulings: fix N1 (SKILL and `next` say `fetch <LEI> --sec <ticker>`, plus a test) and N2 (keep the original reason only). Minor ruled a defect: `_from_comparative` returns the ESEF comparative figure where the 20-F has none, which breaks "a year whole from one source". A comparative-only year is the 20-F's whole year; ESEF comparatives are only compared, never used. Same implementer, second round.
- Second final re-review (fda92a3): APPROVE. Residuals accepted and parked: (1) a line with no 20-F row at all keeps the ESEF comparative; stored data always has all 89 lines, so this cannot happen. (2) The override message suggests `valor gaps EJM`, which is ambiguous when the tickers are shared; this was already there and is cosmetic. Integrated feat/plan5-final.
- Full mutate. Run 1: 52317e0, batches 0 and 2, 1045 rows. Run 2: 1fdd117, the rest plus every row touching the files or tests changed after 52317e0, 1176 rows. All KILLED except 2 TIMEOUT: p3-13 "a reading that failed once is not tried again" and "a failed reading is remembered". Both time out again at 1800 s. They are removed memo guards, so the search never ends; the same two timed out in earlier plans. mutate counts a timeout as detected. Accepted.
