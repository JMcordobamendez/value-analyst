# Review Task 12 (4e410fc vs 71e6097)

Verdict: APPROVE (with two non-blocking test-gap findings).

## Gate seen
- test_sec_ifrs + test_pipeline_cli + test_basis_reading_ifrs: 212 passed in 12.21s
- ruff: clean
- mutate --task p5-12: 5 KILLED (assertion 5, error 0, unknown 0)
- once-check: 1986 rows, 0 bad
- git status clean (also after my probes)

## Coverage of ctx.mapping
Every use is routed: stale check (cli.py:183), latest (639), report-tables latest (724), engine string (763), override sign (362). Only fetch (223) passes both tables on purpose. No remaining reader of the US GAAP table for an IFRS company; no recompute/derive path uses ctx.mapping. US GAAP company: mapping_for returns ctx.mapping, standard defaults to "us-gaap", detect_basis_events/basis_coverage get "us-gaap" (previously default); behaviour unchanged.

## Judgement of the two changes
- Task 9 test: forged IFRS company now carries mapping_version of the IFRS table. Correct and minimal; the test would otherwise be reading a fake-IFRS company stored by the US table, which is exactly what Task 12 refuses. Intent kept.
- Re-anchored rows (12, 14, final): only the ctx.mapping token changed; mutation still alters the same thing (UTC day, today=2000-01-01, `if False`). Intent kept. The "final" row's old now matches the new local `mapping`.

## Findings
1. LOW/MEDIUM (test gap) cli.py:639, 724, 763. Replacing `ctx.mapping_for(company)` with `ctx.mapping` in `cmd_latest`, in `cmd_report_tables` latest, or in the engine string passes tests/test_sec_ifrs.py, test_latest_cli.py, test_report_cli.py, test_pipeline_cli.py, test_basis_reading_ifrs.py (230 passed each; I did not run the full suite). Scenario: an IFRS filer's `valor latest` / report uses US GAAP signs for interim lines, or the report's engine line names the wrong mapping version, unnoticed. Fix: add to test_sec_ifrs.py a `latest` call on the fetched 20-F (assert it succeeds and an interim sign/line is IFRS-flavoured) and a report-tables `--run`/engine assert `mapping <ifrs version>`, plus p5-12 rows for these three lines.
2. LOW src/valor/pipeline.py:~101. The OutOfScope message for ifrs_mapping None vs no-IFRS facts is a nested conditional expression; readable but untested for the "no mapping given" branch (the compat path, `ifrs_mapping=None`). Fix: one direct test calling fetch_sec without ifrs_mapping asserting OutOfScope.
3. INFO Mixed standards: a filer with a few us-gaap facts and mostly ifrs-full is classified US GAAP (us-gaap count > 0), as in the plan. Not a defect against the plan.

The five p5-12 rows are meaningful (each flips one distinct behaviour: standard stored, CLI wiring, stale check, basis events, override sign) and are killed by assertions.
