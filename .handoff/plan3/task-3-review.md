# Task 3 review: derived note in the annual metrics (7bade4a..6731ae3, feat/plan3-t3)

Verdicts
- Spec compliance (against the brief): CUMPLE.
- Quality: CHANGES (1 Important, 5 Minor, 0 Critical). The Important one is a stale-table fix of three lines of TOML.

## What I checked and how (all of it reproduced, nothing taken from the report)

- Diff against the brief: every "new" block of the brief is present verbatim in the worktree, every "old" block is gone, and the 7 appended rows of `tools/mutations.toml` are byte-identical to the brief's. Nothing extra and nothing missing in the 11 files.
- Suite: `VALOR_REQUIRE_GOLDEN=1 pytest` in the worktree gives 2410 passed. (With my `--basetemp` under /dev/shm, 2 tests of `test_pipeline_cli.py` failed because they assert that the temp path contains "pytest"; rerun with `--basetemp=.../pytest-bt` they pass. Environment artefact, not a defect.) `ruff check -q .` is silent.
- No number changes (golden outputs): I ran the offline CLI on the four frozen golden caches (AAPL, KO, WMT, MU, fetch + quotes + FX) at the base (`git archive 7bade4a`) and at HEAD, and dumped `metrics`, `latest`, `graham`, `accounts` and `report-tables` per company plus `compare` (25 outputs). After removing the `notes` keys and the footnote references/lines from the Markdown, the 25 outputs are identical: no value, mark, status, flag or reason moved. The only differences are notes: nothing removed or reordered, only `derived:sum` (about 257) and `derived:identity` (about 26) added.
- Derived input without the note: from the stored facts I listed every (line, year) that is derived (AAPL st_debt; KO st_debt and total_liabilities; WMT gross_profit, st_debt, total_liabilities), then walked every cell of the 25 outputs whose `inputs` mention one of them: 342 cells, 342 carry the matching kind (identity for gross_profit/total_liabilities, sum for st_debt), 0 without, 0 with the wrong kind. All annual and interim figures reach metrics only through `Grid.v` -> `from_fact` (`latest._piece` also calls `from_fact`; `Val(` is built from facts nowhere else), so per-share, compare, Graham and the report tables inherit it through `calc`. WMT "VE conservador" (built on the identity-derived total_liabilities) shows "calculada por identidad contable" and does not get the sum note.
- Classification: `derive._build` is the only writer of `detail.derived` and has exactly four strings, unchanged since c47bcb7 (so no stored database can hold an unknown one). Prefix "accounting identity" = total_liabilities, net_profit, gross_profit; prefix "sum of " = st_debt. Correct per the brief. Interim: the old `_piece` called every derived fact an identity; now a sum is a sum (no golden interim flow was a sum, hence no visible change).
- `blocks._judged`: in the base the only notes a `Val` could carry out of `g.v/g.opt` were assumed zeros, so `if part.notes` and `any(startswith(ASSUMED_ZERO))` are equivalent there; with the derived note the old form would have flagged derived debt as J. `graham._long_term_debt` reuses the same `_judged`, so it is fixed too.
- Mutations: `tools/mutate.py --task p3-3` (run on a `git archive HEAD` copy under /dev/shm with `--root`, so the worktree was never touched; `git status` clean before and after) gives 7 KILLED, no SURVIVED/BROKEN. I re-ran each of the 7 by hand: all killed by AssertionError (or `DID NOT RAISE` for the last one), none by import or collection error.
- Extra mutants of my own: feature removed (killed by test_calc, test_report_golden x2, test_golden_peers); identity-only/sum-only swaps (killed); report `detail` path always "sum" (killed); `_computed` keeps only the first text (SURVIVED, see M1).

## The `one_fact` edit: right

The brief's "old" text is the *value* branch (`value=Decimal(str(c.value)), unit="USD", ... flags=c.flags)`); the diff changes exactly that return and adds `detail=c.detail`. The *missing* branch already had `detail=c.detail` at the base (line 290), and the new refused-figure test relies on that one. The edit is also necessary: `C(60, detail={"derived": ...})` in `test_calc` and `test_blocks` builds valued facts, which dropped their detail before. So the implementer did what the brief said; the report's remark ("applied to the value branch") only restates it. No existing test depended on the detail being dropped (suite green).

## Findings

### Important

I1. `tools/mutations.toml` rows 67 (task 7), 642 (task 18) and 717 (task "final") are now BROKEN: CONFIRMED.
- The three rows target text this commit removed: `if part.notes else part` in `blocks.py`, `notes = (*val.notes, DERIVED_NOTE) if "derived" in fact.detail else val.notes` in `latest.py`, and `elif note.startswith(DERIVED):` in `report.py`. At the base all 756 rows matched exactly once; now 3 do not. Running those three rows through `mutate.py` prints `BROKEN old text found 0 times` for each and exits 1.
- Why it matters: the file header says "`old` must appear exactly once in `file`", and earlier commits retargeted rows when code moved (19bee20, c83bd9f, 7bade4a). The new p3-3 rows test the opposite direction (a derived note read as a judgement, a note added twice), not the original guards ("an assumed zero loses its judgement flag", "an interim derived figure looks filed", "the identity note is not read"). The tests do still kill those mutants (I checked the equivalents: `_judged` returning `part` -> 5 failed in test_blocks; `derived = ()` in `from_fact` -> 2 failed in test_latest/test_golden_latest; report not reading the note -> killed by test_report), so no protection was lost, only the table's accounting; but a whole-table run, which is what that file is for, now exits 1, and nothing in the suite checks the real table (`tests/test_mutate.py` only uses temporary copies), so it will not be noticed.
- Fix (in the same commit): retarget the three rows to the new text, keeping their `tests` and `note`:
  - row 67: file `src/valor/metrics/blocks.py`, old `    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if zero else part`, new `    return part`.
  - row 642: file `src/valor/calc.py`, old `    derived = (_derived_note(str(how)),) if how and fact.value is not None else ()`, new `    derived = ()`; tests unchanged (`tests/test_latest.py`, `tests/test_golden_latest.py`).
  - row 717: file `src/valor/report.py`, old `        elif note == DERIVED_IDENTITY:\n            texts.append(BY_IDENTITY)\n`, new `` (it is now the same mutant as the third p3-3 row; either retarget it or delete it as a duplicate).

### Minor

M1. The `mixed` assertion in `tests/test_report.py` does not pin what its comment says: PLAUSIBLE-to-CONFIRMED. `assert figure(mixed, ...) == "2,0 ✓ [1]"  # one footnote that says both` only checks the reference number, not the text. Mutating `_computed` to `return list(dict.fromkeys(texts))[:1]` survives (exit 0 on test_report, test_report_golden, test_golden_peers), and no test in `tests/` contains a two-kind footnote text ("calculada por identidad contable; calculada: 9M − 6M" is never asserted). Fix: also assert `notes.items == ["calculada por identidad contable; calculada como suma de filas del balance"]` for that fresh `Notes()`.

M2. Two of the new `test_calc` tests are weaker than their names. `test_a_derived_note_is_not_an_assumed_zero` second assert is a tautology over two constants (it survives removing the feature; the behavioural pin is the new `test_blocks` test, which is good). `test_every_derivation_the_engine_has_is_classified...` accepts either note for each of the four `_HOW` strings, so it does not pin which kind each one is (a rewording of `_NET_PROFIT_HOW` to "sum of ..." would pass silently). Fix: assert an explicit map {debt: SUM, liabilities/net profit/gross profit: IDENTITY}.

M3. The classifier lives in two places. `calc._derived_note` raises on an unknown derivation; `report._computed` (the `detail.derived` path, used by the accounts tables that read facts directly) says `BY_IDENTITY if startswith("accounting identity") else BY_SUM`, so an unknown derivation would print as a sum of rows there, the very thing the new ValueError was written to prevent. Unreachable today (only four strings exist), so cosmetic; a shared helper in `calc` would remove the drift risk.

M4. Wording on downstream figures. 305 of the 342 dependent cells are ratios or aggregates built on a derived debt (ROIC, Deuda neta/EBIT, VE ajustado, FCF yields); they get the footnote "calculada como suma de filas del balance", which reads as if the ratio itself were a sum of rows. That is the brief's design ("a metric built on it says so") and it is what Tasks 4 and 7 will read, so not a defect here; worth a wording such as "incluye una cifra calculada ..." when those tasks touch the text.

M5. The `fact.value is not None` guard in `from_fact` and its test/mutant (row 6) pin a case that cannot occur: `derive._refused` never writes `detail.derived`, and a null `Val`'s notes are never propagated (`calc` returns `_null_from` before merging notes) nor printed (`figure` prints "—" and the reason). Harmless and consistent with the brief; just an equivalent mutant in practice.

### Cleared after trying to refute them
- "`_judged` or another note-truthiness check elsewhere still treats a derived note as a judgement": no other `if x.notes` in `src/` (grep), and the 25-output comparison shows no J/N/R mark moved.
- "Unknown derivation crashes an old database": strings unchanged since introduction; `(fact.detail or {})` covers `detail=None` (exercised by almost every metric test).
- "Order of notes changed": every note list that changed only gained an element; the interim footnote order (`derived:identity` before `derived:9m-6m`) is the same as before.
- "`report.py` importing `valor.calc` creates a cycle": none (suite imports it in every report test).

## Files
- Worktree: /home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t3 (git status clean; I only read it).
- Files of the diff: src/valor/calc.py, src/valor/latest.py, src/valor/metrics/blocks.py, src/valor/report.py, tests/metric_support.py, tests/test_blocks.py, tests/test_calc.py, tests/test_golden_peers.py, tests/test_report.py, tests/test_report_golden.py, tools/mutations.toml.

---

# Re-review round 1 (6731ae3..eb3f347)

Verdicts
- Spec compliance (the controller's rulings I1, M4, M1, M2, M3): NO CUMPLE, on one point only: the M4 ruling says "the derived line itself keeps `calculada ...`", and in the interim tables it no longer does (N1).
- Quality: CHANGES (1 Important, 0 Minor, 0 Critical).

## What I ran (all on copies under /dev/shm or read-only on the worktree; `git status` clean before and after)

- Full suite, `VALOR_REQUIRE_GOLDEN=1`, `PYTEST_DEBUG_TEMPROOT=/tmp/claude-1000/pt-rev3`: 2412 passed (the implementer had not rerun it after the last assertion; it is green). `ruff check -q .` silent.
- `python3 /tmp/claude-1000/anchors.py eb3f347`: `rows 760 bad 0`.
- Mutation tables, each task in its own `git archive eb3f347` copy (`--root` copy, `PYTHONPATH=<copy>/src`): `--task p3-3` 11/11 KILLED, `--task 7` 30/30, `--task 18` 20/20, `--task final` 49/49. All 110 are KILLED, none SURVIVED/BROKEN/TIMEOUT. For the 3 re-anchored rows plus the I5 rows touched and the 4 new p3-3 rows I also ran the mutant by hand and looked at the failure kind: all die by AssertionError, except the task 18 row ("a derived interim figure looks filed"), which dies by `KeyError: 'notes'` in the latest tests (they index `["notes"]`); that is a legitimate kill of the same intent and is the same kind of kill it had before the round.
- No figure changed: the 25 outputs (`metrics`, `latest`, `graham`, `accounts`, `report-tables` of AAPL, KO, WMT, MU from the golden caches, plus `compare`) are identical to the base 7bade4a and to 6731ae3 once the `notes` keys and the footnote numbers/lines are removed (0 differing sections in both comparisons). Stronger: against 6731ae3 even the `notes` lists in the JSON are identical; only the Markdown footnote text changed this round.

## Each fix, checked

- I1 (re-anchor): real. Task 7 row now mutates `... if zero else part` to `return part`; task 18 now targets `derived = (derived_note(...),) ...` in `calc.from_fact` (`derived = ()`); the "final" rows were re-anchored on the new `elif note == DERIVED_IDENTITY and note != own:` and on `own == DERIVED_IDENTITY`. Each keeps its note/intent and is killed (above). The implementer also caught two more "final" rows that the M4 refactor would have broken: good.
- M1: real. `both.items == ["usa una cifra calculada por identidad contable; usa una cifra calculada como suma de filas del balance"]` is asserted, and the `[:1]` mutant is now a p3-3 row and KILLED (it survived last time).
- M2: real. The four `_HOW` strings are mapped by name (`sorted(kinds.values()) == [IDENTITY]*3 + [SUM]`, the one containing "DEBT" is the sum, and `from_fact` notes equal that kind); the assumed-zero test now checks behaviour (a derived fact has no `assumed_zero:` note and `assumed_zero()` has no derived note) instead of a tautology on constants.
- M3: real. `calc.derived_note` is public and `report._computed` uses it (`own = derived_note(str(how))`), so the classifier exists once and an unknown `detail.derived` raises `ValueError` in the report too (test + mutant row). Note the behaviour change: a report over stored data with an unknown derivation now stops instead of printing "suma"; consistent with the ruling and with `from_fact`.
- M4 (wording): real for metrics, wrong for one case (N1 below). Metrics that merely depend on a derived line say "usa una cifra calculada ...": checked on every table of the four companies (compare 10, market 8, metrics_solidity 8, metrics_returns 3, summary 4, stability 1, latest margin rows 4). The derived line itself in the account tables (Short-term financial debt, Total liabilities, Gross profit, and the restatements table) keeps "calculada ...", with no extra "usa" of the same kind. Real-data coverage rerun: 226 cells whose `inputs` include a derived line, 226 carry the matching kind, 0 without, none with the wrong kind. No cell of the golden data has both kinds at once, so that case rests on the unit test (`mixed`), which pins the joined text and the order.

## Findings

### Important

N1. The derived gross profit of the interim tables now says "usa una cifra calculada por identidad contable", which is false for the line itself: CONFIRMED.
- Where: WMT `latest_quarter` and `latest_ytd`, row "Beneficio bruto", cells "Actual" and "Año anterior" (4 cells), e.g. `Beneficio bruto | 47.296,0 ✓ [1] | 42.979,0 ✓ [1] | 10,0 % ✓ [1]` with `[1] usa una cifra calculada por identidad contable`. Walmart prints no gross profit; these two cells ARE the figure the engine computed (revenue minus cost of sales), exactly the case the brief describes ("la tabla la imprime como `calculada por identidad contable`") and the one the ruling says must keep "calculada". At 6731ae3 and at the base they read "calculada por identidad contable"; this round regressed them. (The "Variación" cell, the "Margen bruto" row and the LTM cell correctly say "usa".)
- Why: `_computed` recognises "the line itself" only by `cell.detail.derived`, which the account tables carry, but `latest._piece` replaces the cell detail with `{"sources": [...]}`, so the fact's `derived` never reaches the interim cell and its note `derived:identity` is read as a dependent metric. The unit test cannot see it because it feeds `detail.derived` by hand.
- No test guards it: the 2412 pass with the wrong wording (the golden WMT assertion only covers the compare-table "Margen bruto", which should say "usa"). The comment of the unit case `by_identity = ... {"notes": ["derived:identity"]}  # a quarter of a derived total` in `tests/test_report.py` describes precisely this interim derived line, yet its expected footnote is now "usa una cifra calculada ..."; the test encodes the regression.
- Fix (I tried it on a copy; the 255 tests of latest/report/golden still pass and the dump reads right): in `latest._piece` keep the derivation on the cell,
  `own = {"derived": fact.detail["derived"]} if fact.detail and "derived" in fact.detail else {}` and `detail={"sources": [_source(fact)], **own}`. Result: WMT quarter/ytd "Beneficio bruto" Actual/Año anterior = "calculada por identidad contable"; Variación, Margen bruto and LTM = "usa una cifra calculada por identidad contable" (the metrics and the engine-computed LTM total rest on derived figures). Add a golden assertion on the WMT `latest_quarter` rows (Beneficio bruto "calculada ...", Margen bruto "usa ...") and a mutation row for dropping the `derived` from `_piece`; fix the comment/expectation of the `by_identity` unit case (it should be a cell with `detail.derived` for the line itself, and a plain note for a dependent one).

### Cleared
- "`note != own` suppresses a note that should be said": only when the same kind is already said by `own` (test `twice` and the new `line` test); a different kind on the same cell is still said as "usa".
- "Two `usa` texts for the same kind": `dict.fromkeys` dedups (`repeated` test).
- No new import cycle; `report` imports `derived_note` from `calc` as it already imported the constants.
