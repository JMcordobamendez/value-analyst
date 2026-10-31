# Review Task 11 (fetch_esef), 1a12dc1 vs 71e6097

Verdict: CHANGES (the code matches the plan literally; the defects below are in the plan's code and tests, not in the implementer's deviation).

Gate as seen: tests/test_esef_pipeline.py 13 passed; ruff no output; `mutate --task p5-11` 9 KILLED (assertion 7, error 2, unknown 0); the 1990 `old` strings: 0 bad (p5-11 rows each found exactly once); git status clean before and after.
Checked: pipeline.py is byte-identical to the plan's block; mutation rows identical to the plan's.

## Findings

### 1. MEDIUM - the atomicity test pins nothing (tests/test_esef_pipeline.py, test_a_fetch_that_fails_half_way...)
The test first runs a full successful fetch, then re-fetches with `check_integrity` broken. The failure happens before `replace_facts`/`replace_gaps`, and the company upsert and the documents are identical to what is already stored (cached files already exist, so `created` is empty). Mutations tried in a scratch copy, all with 13 passed: (a) `with store.atomic():` replaced by `nullcontext()`; (b) `_remove_created(created)` replaced by `pass`. The plan's headline guarantee (a failed fetch leaves store and documents as they were) is therefore untested, and there is no p5-11 mutation row for it.
Fix: break the pipeline AFTER the writes (e.g. monkeypatch `Store.replace_gaps` or `derive` post-`replace_facts`) on a FRESH store/docs dir so that documents are newly created; assert the facts, company and docs_dir are empty/unchanged. Add mutation rows for `store.atomic()` and `_remove_created`.

### 2. MEDIUM - SourceRefused (403/429) is swallowed in `_store_run` (pipeline.py ~lines 151-175)
`_read_all` re-raises `SourceRefused` ("no further request"), but the package and XHTML-report fetches catch `FetchError`, and `SourceRefused` subclasses `FetchError` (http.py:31). Scenario: filings.xbrl.org answers 429 on the first package; the loop records `source_unavailable:` and keeps requesting 2 packages + 3 reports + more, hammering a source that said stop, and finishes with a "successful" fetch with no evidence/citations. Fix: add `except SourceRefused: raise` before the `FetchError` clauses (both try blocks) and a test with a seeded refusal.

### 3. LOW/MEDIUM - untested error branches and parameters (survivors found in scratch copy, all 13 still pass)
- `window = sorted(chosen)[-years:]` -> `sorted(chosen)` (the `years` argument is never exercised).
- financial test on `chosen[window[-1]]` -> `chosen[window[0]]` (newest vs oldest report; a bank that was an industrial earlier, or the reverse, is not tested).
- the `unread` note ("N files could not be read") removed.
- `except SourceRefused` removed in `_read_all`.
- `filed=row.day` -> `None` for the stored documents.
- `fetched_on or date.today()` -> constant date (tests always pass fetched_on).
- `if f.value is None or found is None` -> `if found is None` (a null-valued figure with a twin disagreement is not exercised; `Fact` then raises or invents nothing, but the guard is unpinned).
Fix: add small tests (years=2 gives two fiscal years; refused/failed package and report recorded in `extension_scan` with the note; document `filed`), or mutation rows for the ones that matter.

### 4. LOW - twin conflict fact loses provenance (pipeline.py `_twin_conflicts`)
The CONFLICT Fact is rebuilt without `unit`, `currency`, `scale`, `flags`, so a restated figure that is also a twin conflict loses RESTATED and its `original_document` detail. No value is invented, but the conflict is less traceable. Fix: use `dataclasses.replace(f, value=None, status=CONFLICT, reason=..., detail={**f.detail, "alternatives": ...})` and keep unit/currency.

### 5. LOW - `except (DocumentTooLarge, ValueError)` around `store_document` (pipeline.py ~line 172)
A programming ValueError inside store_document is recorded as "unscannable" and the fetch succeeds with a missing citation document, hiding bugs. It is reported in `extension_scan`/notes so nothing is invented; acceptable, but narrow it if `html_to_text` raises a specific error.

### 6. LOW - mutation rows
The 9 rows are real (each one changed behaviour and was killed by an assertion or meaningful error; the two error-kills are NoAnnualReports and KeyError 'sources', both legitimate signals). Gaps: no row for `atomic`, `_remove_created`, `NoAnnualReports`, `name` preservation (name survives via test, confirmed killed in scratch), `SourceRefused`, `years`.

## Not defects (checked)
Decision rules honoured: note_only passed to normalise; other_currency counted and dropped (never converted); a year comes whole from one chosen report (comparatives restated by the next report per normalise); NotIndexed vs NoAnnualReports distinct; no figure is invented on failures (everything unreadable goes into `extension_scan` and notes).
