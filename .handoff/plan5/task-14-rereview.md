# Re-review of the Task 14 fix round (b35d5f3..3ce8f21)

Verdict: CHANGES (one new low defect, F2's exit code; everything else FIXED).

Gate: test_esef_cli + test_pipeline_cli + test_skill_contract `223 passed in 28.99s`; ruff silent; `mutate --task p5-14` all KILLED, `KILLS by assertion 24, by error 2, unknown 0`; once-check 2036 rows, 0 bad; git status clean.

- F1 SourceRefused: FIXED (re-raised in find by LEI, find by name, fetch by LEI; one row and test each).
- F2 --primary without --sec: NOT FIXED as to the exit code. It is now a `usage` error (the silent ignore is gone, also on a re-fetch), but cli.py:351 passes `EXIT_AMBIGUOUS`, so it exits 2, and tests/test_esef_cli.py:328,331 pin `code == 2`. The CLI's convention is exit 1 for every `CliError("usage")`: `_Parser.error` says exit 2 is reserved for "ambiguous company", and the sibling ESEF usage error (test_esef_cli.py:89) and tests/test_compare_cli.py expect 1. Fix: drop the `EXIT_AMBIGUOUS` argument and change the two asserts to `code == 1`.
- F3 find without the SEC contact: FIXED (`sec=args.func not in (cmd_fetch, cmd_find)`, `_sec_ready` only on the name path; test and two rows).
- F4 two ESEF companies on one ticker: FIXED (`ambiguous`, exit 2, with LEIs; row). A single ESEF match still wins over a SEC ticker, as plan decision 7 asks.
- F5 own mapping of the cross-check: FIXED. `_analysable` now compares the linked company with `(ctx.chart.version, ctx.mapping_for(other).version)`. This is the only place that compares a linked company's versions (grep of chart_version/mapping_version: the only other uses are where the two pipelines write them). Row kills the old comparison.
- F6 contract: FIXED (find and fetch list the gleif_*/esef_* codes with `modules`; test_skill_contract passes).
- Test gaps: `_facts(interim=True)` own-only and `_documents` with the 20-F's documents now have rows (FIXED); SourceRefused, --primary alone and two-ESEF ticker are covered (FIXED).
- Re-anchored rows: "an ESEF fetch without a 20-F asks for the SEC contact" now mutates to `sec=args.func is not cmd_find`, which makes fetch ask for the contact again: intent kept. Final row I1 only tracks the new condition text and still turns the whole check into `if False:`: intent kept.
