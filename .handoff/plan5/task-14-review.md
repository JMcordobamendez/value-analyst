# Review of Task 14 (Plan 5), b718f9a..b35d5f3

Verdict: CHANGES (one medium defect, three low; no blocker for figures, none invented).

## Gate as seen
- tests/test_esef_cli.py + tests/test_pipeline_cli.py: `201 passed in 15.22s`
- ruff: no output
- `tools/mutate.py --task p5-14`: 16 rows KILLED, `KILLS by assertion 14, by error 2, unknown 0`
- once-check: 2026 rows, 0 with `old` not found exactly once
- git status: clean (my probes lived in the scratchpad)
- full suite not rerun (not asked)

## Focus points
- `.more` read before slicing: yes (cli.py `_find_identifier`, `_fetch_esef`), says `more`, `note`, ambiguous; pinned by test + 2 mutation rows. OK.
- ESEF client own UA: `esef.client.USER_AGENT`, `_open_fetcher` uses it; test + mutation row. OK.
- ESEF-only fetch makes no SEC request: `build_context(sec=False)` + `_sec_ready`; spy test. OK.
- `--primary` wiring: `_facts` picks merge order by `sources.primary`; set in `_fetch_esef`, kept on re-fetch. Read paths use `_facts`/`_own_facts`/`_documents`; no stray SEC_XBRL reads left (status reads all sources by design). Ambiguity of a shared ticker after `--sec` gives rc 2 on accounts/gaps/metrics (probed). OK, except F2.
- Re-anchored old rows (10, 11, 20, final x2): intent kept. Task 20 anchor `"not_fetched", f"{ref!r}` still mutates the same line's code; final stale row now disables the cross-check clause too (broader, still kills via test_pipeline_cli). Acceptable.

## Findings

### F1 (medium) SourceRefused (HTTP 403/429) is swallowed as "source unavailable" and the command goes on asking
cli.py:`_find_identifier` (`except FetchError` around `gleif.record`), `_fetch_esef` (`except FetchError: record = None`), `cmd_find` (`except (FetchError, ClientError)` around `search`). `SourceRefused` subclasses `FetchError` (http.py:31), and the rest of the code (client.py:136, pipeline.py:93) re-raises it deliberately ("stop, never retry").
Scenario (probed): GLEIF answers 429 on `record`; `valor fetch <LEI>` exits 0, stores the company under its bare LEI as name and goes on to hit filings.xbrl.org; `valor find <LEI>` exits 0 with `"gleif": "source_unavailable:HTTP 429..."`. The register 429 on `find <name>` also becomes a note, exit 0. The user is never told the source asked to be left alone, and the program keeps hammering.
Fix: `except SourceRefused: raise` before the `except FetchError` in the three places (main then exits 1 with code `fetch`), and a test per place.

### F2 (low) `--primary` without `--sec` is silently ignored
cli.py `_fetch_esef`: `args.primary` is only read under `if args.sec:`. Probed: `fetch <LEI> --primary sec` exits 0 with the primary unchanged (also on a re-fetch that keeps an existing link, which keeps the old primary). The user believes the SEC is primary.
Fix: usage error when `--primary` is given without `--sec` and without a kept link, or apply it to the kept link; add a test.

### F3 (low) `find <ISIN|LEI>` demands the SEC contact it never uses
cli.py main: `build_context(config, sec=args.func is not cmd_fetch)`, so `find` always requires `VALOR_SEC_USER_AGENT`. Probed: `find <ISIN>` online without the contact exits 1 `config`, though only GLEIF and the register are asked (the plan's decision 8 only speaks of fetch, so this is a gap, not a violation).
Fix: build `find` with `sec=False` and call `_sec_ready` only on the name path.

### F4 (low) Ticker rules at `fetch`
cli.py `cmd_fetch`: with exactly one stored ESEF company holding the ticker, ESEF wins even if the SEC knows the same ticker (plan decision 7 asks for this, but the plan head says a shared ticker is `ambiguous`; reads do say ambiguous, `fetch EJM` does not). With two ESEF companies on one ticker, `len(esef) == 1` is false and the code falls through to the SEC silently (not_found or a SEC fetch) instead of `ambiguous`. No test covers it.
Fix: if `len(esef) > 1` raise `ambiguous` with the LEIs (exit 2); consider the same when the SEC also has the ticker.

### F5 (low, by reading, not probed) a 10-K cross-check can never be fresh
`_analysable` compares the 20-F company's `mapping_version` with the ESEF company's (IFRS). `--sec` accepts any registrant; a US GAAP one stores the US GAAP mapping version, so every read says `stale_data` and `fetch` cannot cure it. Fix: compare the linked company with its own `ctx.mapping_for(other)`, or refuse a non-IFRS cross-check at `--sec` with a clear code.

### F6 (info) contract.toml and failure modes
`[commands.find] errors = []  # find never fails` is no longer true: `find` now exits 1 with `gleif_*`, `esef_*`, `usage`, `config` (F3) or `fetch`. `[commands.fetch].errors` lacks the `gleif_*`/`esef_*` codes. The contract test passes because it only checks listed codes exist; update the comment and the lists.

## Tests: do they pin behaviour?
Mostly yes (every p5-14 row killed, mutants for the primary order, UA, `.more`, option guard, stale cross-check, basis events). Gaps a plausible bug passes: SourceRefused paths (F1), `--primary` alone (F2), two ESEF companies on one ticker (F4), `accounts` `source` field only checked for 2025 revenue, `_documents` (basis-reading / report-tables over the 20-F's documents) has no mutation row, `_facts(interim=True)` returning own only has no test.
