# Review of Task 17 (4f10a7b, diff 15aa989..4f10a7b)

Verdict: CHANGES (no blocker for the layout; test gaps and two small code defects that the code, identical to the plan text, inherits).

Gates as seen: tests/test_capture_esef.py 12 passed in 0.49s; ruff no output; mutate p5-17: KILLS by assertion 7, by error 1, unknown 0 (8 rows, all KILLED); mutations.toml 2044 rows, every `old` found exactly once; git status clean. The three files are byte-identical to the plan's code blocks.

## Answers to the focus points
1. Layout: writes tests/golden/esef/<NAME>/cache/<sha-key>.body|.meta.json (via seed_cache, fetched_on = as_of) and tests/golden/esef/<NAME>/CAPTURED.txt. Matches Task 18 (`GOLDEN/esef/NAME/cache`, names INDITEX/DIAGEO/UNILEVER matched by `_NAME`) and the offline test round-trips it through fetch_esef. The SEC 20-F caches are separate (capture_golden), merged by copytree: no key collision.
2. Trim: deterministic (sort_keys, sorted zip names, fixed ZipInfo date; deflate bytes could differ across zlib versions, minor). Keeps every fact whose dimensions has "unit" (exactly what read_report reads), namespaces, taxonomy; drops only text facts. Read-back compares kind, fiscal_end, fact count only.
3. Network: ESEF USER_AGENT used, no SEC contact, FetchError (incl. SourceRefused, a subclass) caught -> exit 1, nothing written, no retry. But see M1, M2.
4. Tests: see M1-M3; rows are meaningful but 6 plausible bugs survive.

## Findings

M1 (medium) tests/test_capture_esef.py:~86 `assert all("@" not in (ua or "") ...)`. Failure scenario: tools/capture_esef.py:`user_agent=USER_AGENT` changed to `None` (no UA sent to filings.xbrl.org/GLEIF): 12 passed (verified on a copy). The assertion also passes for any UA without "@", so it does not pin USER_AGENT. Fix: `assert {ua for _, ua in transport.asked} == {USER_AGENT}`, and add a p5-17 row replacing `user_agent=USER_AGENT`.

M2 (medium) SourceRefused path untested. capture_esef.py:92 `except (FetchError, ...)`. Removing FetchError from the tuple (a refusal then ends in a traceback) passes 12 tests (verified). No test that a 403/429 stops at the first refused request (transport.asked length), prints a message, writes nothing. Fix: test with transport returning 429 on the Nth URL; assert code 1, no further requests, no `.capture-*`/EJEMPLO dir; add a mutation row.

M3 (medium) Unpinned captures that survive (verified on a copy, tests still 12 passed): not capturing packages (`if row.package_url:` -> False), not capturing the GLEIF ISINs, dropping the `FINDING` check (`if False and ...`), dropping the `if not chosen` refusal, `rows` not filtered by as-of, `min_interval` ignored, seeding fetched_on = today instead of as-of. The offline test only checks years and documents==1, so a capture without packages still "works" and Task 18 then silently takes the `source_unavailable` branch of the anchors test (the plan allows that for registers without packages), hiding a tool bug. Fix: in the first test assert the cache holds the package and GLEIF keys (CachedFetcher(offline=True).get on each URL) and that `fetch_esef(...).extension_scan` has `:package` == "ok"; add tests for the FINDING path (a trim that changes facts -> exit 1, nothing written) and for no consolidated report; add rows.

L1 (low) src/valor/esef/fixtures.py:trim_report `html_to_text(body).splitlines()`. str.splitlines splits on U+2028, U+0085, \x0b, \x0c, \x1c-\x1e. Verified: original text `a b\x85c` -> frozen text `a\nb\nc`. A citation quote containing such a character would not match the frozen report. Fix: `.split("\n")` and test with ` ` in the report.

L2 (low) tools/capture_esef.py:92-93 one unreadable filing aborts everything. The engine tolerates a filing without package, with 404, or ReportError (records it in extension_scan/ignored); the capture exits 1 (FetchError on a package, ReportError("no_annual_period") on a non-annual filing). It is loud (no silent partial), but Josemi has no flag to skip such a filing in Task 21 and would have to stop. Also AttributeError (facts is a list), zipfile.BadZipFile and DocumentTooLarge-free paths other than ValueError raise a traceback rather than the message. Fix: either document it in the Task 21 step, or catch `zipfile.BadZipFile, AttributeError` and optionally skip packages with an explicit `--skip-unavailable` that is written to CAPTURED.txt.

L3 (low) capture_esef.py:109-123 if `(stage/"CAPTURED.txt").replace(...)` fails after the new cache was swapped in, the handler prints "the previous capture is kept" but out is the NEW cache with the OLD CAPTURED.txt (inconsistent record; the previous cache is only in the stage dir, removed by finally). Fix: write CAPTURED.txt into the new cache's parent first (replace) before swapping the cache, or restore previous on any failure after the swap.

L4 (low) capture_esef.py:`date.fromisoformat(args.as_of)` accepts `20261031` and `2026-W44-1` on Python 3.11, but the filter compares strings with `date_added[:10]`. Fix: `date.fromisoformat(a).isoformat() == a`.

L5 (info) The engine stores a document for every year of the window, but only the newest report text is frozen (by plan, and the offline test pins documents==1). Packages are frozen for rows outside the window too (only size). Not defects.

No lasting changes made; temp root removed.
