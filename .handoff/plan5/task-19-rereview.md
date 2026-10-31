# Re-review of Task 19 fix (551c6a1; code change b79747f)

Verdict: APPROVE

Gate as seen: pytest (contract, template, esef_claims, esef_cli) 64 passed; ruff no output;
`mutate --task p5-19` KILLS by assertion 18, by error 0, unknown 0; 2090 mutation rows, 0 with `old` not exactly once;
git status clean (before this file).

1 FIXED: new "name the later commands take" paragraph (LEI after --sec); test runs `accounts EJM` -> exit 2, `accounts LEI` -> 0.
2 FIXED: SKILL says sec:<CIK> is no reference for fetch; test shows fetch sec:... is not_found, gaps sec:... works.
3 FIXED: `unsupported_query` in find/fetch errors, sec/client.py in modules, new exception-class contract test; skill sentence added.
4 FIXED: "Ficha says why" removed; `cross_check.chosen_by` in fetch reads (present in the --sec answer); test shows the table has no reason.
5 FIXED: `source_unavailable:not_indexed` pinned against the real value.
6 FIXED: research.md says ESEF filers follow below. Also tier A "from the mechanism (B on the company's own site)".
7 FIXED: the total-0 / PDF-import sentence moved into the total 0 bullet.
8 FIXED: `valor fx <CCY>...`.
9 FIXED: esef_search/gleif sentence is now in the step preamble, "whatever else it found".
10 FIXED: tests/test_skill_esef_claims.py runs each claim and pins its sentence; 18 p5-19 rows, all killed.
(a) message for a bad check digit: correct ("not a valid ISIN (bad check digit)"), same code; tested for find and fetch.
(b) `run_file` in snapshot errors: real code, found by the new test, harmless.
Notes (no change needed): `quote <LEI>` is fine because quote reads company.ticker; the run folder for a two-source
company is named by the LEI as `<TICKER>` is redefined, which is ugly but not wrong.
