# 0014 — The readable note

Date: 2026-12-05 to 2026-12-09 (Plan 8, first tranche, Tasks 1 to 20). The spec is
`docs/superpowers/specs/2026-12-05-value-analyst-plan8-readable-note-design.md`, the plan is
`docs/superpowers/plans/2026-12-05-value-analyst-plan8-readable-note.md`. The code was merged into local `main` on
2026-12-07 (Task 18, `1cfcf43` to `ec17b50`); the paid note of Task 19 was written on 2026-12-09 and found a fault in
the engine, fixed the same day (`5db88c6`, `6dd8cc0`). This file holds what was measured and what was ruled: «What was
built» is a short map; «The counting rule», «Before and after» and «The criteria» are the measure of Tasks 15 and 17
and the five criteria of the spec; «Deployment» is Task 18; «The paid note» and «The reading test» are Task 19;
«Rulings» lists every decision that changed the spec or the plan while it was written and run; «Doubts» and «What it
changes in later plans» close it. It carries figures, counts and the sentences of the questions, not the text of any
note. Neither Josemi's own analysis of Pluxee nor any comparison with it is part of it: he decided on 2026-12-05 not
to hand it over, and the only comparison made is between the new note and the frozen one.

## What was built

The goal was that the first page of a note gives a figure where the engine has one that the note itself would not
disqualify, says in plain Spanish why when it has none, and shows a company that holds client money in both bases.
No figure the engine gave before changes (value, status, marks, reason code). Four parts:

- **A, the key figures.** `valor.keyfigures`: each row of `summary_figures` is an ordered list of measures; the
  preferred one is shown when it has a value, a fallback only when the preferred one is `MISSING` (never when it is
  `NOT_MEANINGFUL`), never a fallback with the mark C, never the single-year ROIC of a company with client funds.
  New engine metrics: `fcf_simple_before_leases`, the two simple FCF yields, `interest_cover_paid` (EBIT over the
  interest paid in cash).
- **B, own cash.** `valor own-cash` (schema V7, table `own_cash`): the cash a company itself says is its own,
  outside client money, cited to a page of a stored PDF and checked literally, as `share-count` does it. Second basis
  (net debt, net debt / EBIT, both EVs, EV / EBIT, the FCF yields) beside the first, never instead of it; every label
  of a company with client funds says «(toda la caja)» or «(solo caja propia)»; the figure is a judgement of the run,
  a mandatory question of the interrogation and part of the audit copy.
- **C, tables that can be read.** `valor.reasons`: one registry of reason families with a family sentence and a cell
  sentence, closed by a scan of the source, so no raw engine code reaches a footnote, a Graham «Motivo» or a closing
  line; footnotes that differ only in the year become one; a row empty only because the stored history is short
  leaves its table (one closing line names it); one short price line in the summary; the legend lists only the
  marks the report uses.
- **D, the note's order.** `template_version` in the run file (absent means 1): version 2 has thirteen sections (the
  new one is «Anexo técnico», with the engine's `unknowns` tables, `sources` and a pointer to the price provenance)
  and the legend of C5; version 1 is checked as before, so the frozen deliveries still pass. The skill and the
  contract (`2026.7`) carry the new template, the «Dos lecturas» paragraph and the own-cash steps.

Suite: 8284 passed, 2 skipped at the start (main `1cfcf43`); 8974 passed, 2 skipped on `f217031`, the last commit of
the branch's code (ruff clean; the three golden gates on). After Plan 9 and the fix of Task 19: 9 737 passed, 8
skipped on `be14703` (the gate of Plan 9's deployment, which holds both plans) and 9 740 passed, 8 skipped on
`5db88c6`. 348 mutation rows `p8-1` to `p8-16` and `p8-final`; at the close of each task every live row of the task
was killed by assertion, and a few rows (of this plan and of earlier ones) went BROKEN by design when a later fix
rewrote their target (listed in `docs/PENDIENTES.md`).

## The counting rule

The rule of `tools/count_note.py` (Task 15), copied as it stands in its docstring. The input is a delivered note
(`.md`: the engine table blocks it holds) or a run file (`.json`: its `tables`), so that the tables of the Plan 7
engine, those of this branch and the frozen note are all counted the same way:

- a *footnote line* is a line of a table block that starts with `- ` (the numbered `- [n] text` of a table and its
  extra lines); the table of the interrogation is not counted, because the record writes it after the run and a run
  never has it;
- a footnote line is a *raw code* line when it holds a token of the C1 pattern (`valor.reasons.RAW_CODE`) that is not
  the id of a line of the chart of accounts, and a *raw line id* line when every such token is one: the two kinds
  never overlap;
- an *empty cell* is a data cell (not the header, not the first column) that is the dash alone or with its footnote
  numbers; an *empty row* is a row whose data cells are all empty.

The output has six totals (`rows`, `empty_rows`, `empty_cells`, `footnote_lines`, `raw_code_lines`, `raw_id_lines`)
and the same per table. The tool refuses a file it cannot count (no table block, a table that appears twice, a
suffix other than `.md` or `.json`, JSON that is not a run file) instead of answering zeros. The pattern of
`RAW_CODE` is `(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|fails:)`. The cells are scanned apart, by a pattern
that does not borrow `RAW_CODE`, in `tests/test_no_raw_codes.py` (the allowance is closed and named: the column
«Código» of `unknowns*`, and the taxonomy-form concept names of `identity` and `overrides`).

Command: `PYTHONPATH=<tree>/src python tools/count_note.py <note.md or run.json>`.

## Before and after

Measured by the controller on 2026-12-07 (Task 17) on copies of the data folder, with the counter above on every
file. «Before» is the Plan 7 engine (`1cfcf43`) re-run on a copy; «after» is the branch (`f217031`) on another copy,
migrated; «after, with own cash» has Pluxee's 548 M EUR recorded only in that copy (annual report, PDF page 102,
«Non Float-related cash stood at 548 million euros as of»; accepted by `valor own-cash` at the first try). «Frozen» is
the run file of the delivery as it was delivered, counted by the same tool. The measure file is the controller's and
is outside the repository.

Pluxee:

| | frozen delivery | before | after | after, with own cash |
|---|---|---|---|---|
| tables | 22 | 22 | 24 | 25 |
| rows (all tables) | 194 | 187 | 189 | 203 |
| empty rows | 34 | 34 | 26 | 28 |
| empty cells | 156 | 156 | 141 | 150 |
| footnote lines | 137 | 137 | 119 | 124 |
| raw code lines | 89 | 89 | 0 | 0 |
| raw line id lines | 21 | 21 | 0 | 0 |
| `summary_figures` rows | 8 | 8 | 8 | 11 |
| `summary_figures` rows all «—» | 6 | 6 | 3 | 3 |
| `summary_figures` footnote lines | 7 | 7 | 13 | 14 |
| `summary_figures` raw code lines | 5 | 5 | 0 | 0 |

Golar LNG:

| | frozen delivery | before | after |
|---|---|---|---|
| tables | 27 | 26 | 25 |
| rows (all tables) | 315 | 289 | 296 |
| empty rows | 30 | 30 | 31 |
| empty cells | 369 | 357 | 377 |
| footnote lines | 180 | 180 | 112 |
| raw code lines | 117 | 117 | 0 |
| raw line id lines | 24 | 24 | 0 |
| `summary_figures` rows all «—» (of 8) | 4 | 4 | 3 |
| `summary_figures` footnote lines | 5 | 5 | 7 |
| `summary_figures` raw code lines | 3 | 3 | 0 |

The «frozen» and «before» columns differ in rows and tables (Pluxee 194 and 187 rows; Golar 315 and 289 rows, 27 and
26 tables) probably because the frozen run file was written by an earlier build of the Plan 7 engine than `1cfcf43`, which is
the one that produced «before» from the stored data; the other five totals that matter to the acceptance agree for Pluxee,
and for Golar the frozen run has 12 more empty cells (369 and 357).

The frozen Pluxee note, counted by the tool, against the hand count of the spec:

| | spec (counted by hand, 2026-12-05) | the counter (Task 17) |
|---|---|---|
| footnote lines | 109 | 137 |
| raw code lines | 83 | 89 |
| raw line id lines | 21 | 21 |
| empty cells | 156 | 156 |

**The difference, said.** The counter and the hand count agree on the raw line ids and on the empty cells and
disagree on the other two (28 more footnote lines and 6 more raw code lines by the counter). The record does not say
where the extra lines come from: the counter's rule is written down above and applied to every file the same way; the
hand count of the spec (a witness's count of the delivered note: 76 lines starting with a code and a colon plus 7
bare codes, 83 in all, in the first review of the spec) has no written rule in the record. The rule is the counter's,
applied to the Plan 7 engine and to this branch alike, so a before and an after of one rule are comparable; the
counter's numbers are the ones that stand, and the two baselines of the spec carry a note that says so.

Golar's total of empty cells goes up, 357 to 377, with no figure lost: they are rows the branch adds that Golar cannot
fill (`metrics_cash` gains one empty row, `metrics_growth` two), and its capex is still a gap. Each of them says why
in Spanish. The gain for Golar is the reasons and the grouped footnotes, as the spec said (criterion 3), plus one key
figure: its summary goes from 4 empty rows to 3 (the ROIC of fiscal year 2025 as a fallback).

## The criteria

The five of the spec's «Acceptance». Criteria 1 to 3 are measured on copies (above); 4 and 5 are Task 19.

1. **Pluxee's key-figures table. Met on the copy; not met in the paid note.**
   - On the copy: rows «—» 6 of 8 before, 3 of 8 after, 3 of 11 with own cash. Each of the three says why in
     Spanish. No cell computed with all the cash lacks «(toda la caja)» (the measure script lists no label without a
     base, and `tests/test_pluxee_note.py` pins a closed list of 12 labels without a basis suffix, among them
     «Precio»). No fallback carries the mark C: «ROCE medio (3 años)» reads `21,0 % ✓C` but it is the preferred
     measure, not a fallback, and rule 4 only bars fallbacks (ruling 46, and the same before the branch). Net debt
     and both yields show both bases with own cash recorded.
   - **In the paid note of Task 19 the figure is not met: 9 of its 11 rows are «—», against the «at most 3» of the
     spec.** The causes are of the data of that run, not of the template: no price (the session found a single quote
     source; two sites answered 403), which empties the four yields; the override of the short-term debt withdrawn by
     the interrogation, which empties the average ROIC and the two net-debt-over-EBIT rows; and a short history,
     which empties the two ten-year CAGRs. With a price and the override (the measure above) it was 3 of 11. Each of
     the nine says why in Spanish. The counting rule is not rewritten to make it pass.
2. **Pluxee's tables, no raw code. Met.** Raw code lines 89 to 0 and raw line ids 21 to 0 by the counter; the test of
   C1 (`tests/test_no_raw_codes.py`) passes over Apple, Coca-Cola, Walmart, Micron and Pluxee (also with own cash),
   cells included; the paid note has 0 and 0 over its 27 tables and 240 rows (the frozen note: 89 and 21). Footnote
   lines 137 to 119 (124 with own cash). Not covered: the three ESEF goldens Diageo, Inditex and Unilever (see
   «What it changes in later plans»). The counts against the frozen note are in «Before and after»; those against
   the spec's hand count are in the difference said there.
3. **Golar LNG. Met.** Raw codes 117 to 0 and raw ids 24 to 0; footnote lines 180 to 112; key figures 4 empty rows
   to 3 (the spec expected no gain); total empty cells 357 to 377 (above).
4. **The paid note, and the frozen delivery still passing. Met, at a cost.** The new note was delivered in a folder of
   its own and `check-delivery` answers `ok` with no notes; after it, `check-delivery` on the frozen Pluxee delivery
   answers `ok` (its hashes are those of «Frozen report» of decision 0013). Cost: 34,75 USD of the 40 of the cap
   (31,83 the first session, 2,92 the resumed one), plus 0,12 of a probe session; and the first session did not
   finish: it stopped on a fault of the engine that the paid run found (see «The paid note»). Details in the
   next sections. The frozen deliveries of Pluxee and of Golar answered `ok` with the new engine already at Task 17
   (version-1 path).
5. **The reading test. Held.** Both notes are read truly from their first two pages. The new note says what is missing
   and why in plain Spanish and gives the resolution of each contrary thesis; its answer on net cash or net debt is
   poorer than the frozen note's because the run has no price and no short-term debt, not because of the template
   (see «The reading test»). No fix is made in this task.

## Deployment

Task 18, 2026-12-07 (nothing of the branch opened a real store before it).

- The branch was merged into local `main` fast-forward only: `1cfcf43` to `ec17b50` (the head also holds the Plan 9
  plan commit, docs only). No push.
- A dated copy of the user's data folder was made before anything wrote to it: `~/.local/share/valor.copia-2026-12-07-1419`
  (compared with `cmp`).
- The real store was migrated by the first write command: **schema V4 to V7** (the plan assumed V6: the migrations
  of two earlier plans ran together with this one). The new tables are `own_cash`, `pdf_candidate`, `pdf_quarantine`,
  `pdf_report` and `share_count`; no earlier table changed its row count and `status` shows the same companies.
- The old engine refuses a V7 store, as designed: on the migrated copy the engine of `main` answered exit 1, «schema
  version 7 but this valor only knows 6».
- The store of the frozen Pluxee delivery (`valor-entregas/datos`, V6) is **not** migrated: the new engine does not
  open it, `check-delivery` opens no store, and the paid note works on a copy of it (`datos-2`, migrated to V7).
- No `valor` process and no MCP server was running, so nothing was stopped or restarted. The plugin is read from the
  repository folder (contract `2026.7`, the «Own cash» section present three times); a Claude Code session started
  before the merge needs a restart (or `/reload-plugins`). The copy under `~/.claude/plugins/cache` is a leftover of
  version `2026.5` that nothing reads.
- The full suite was not re-run on `ec17b50` (it adds one `.md` over `f217031`, where the suite is green); it ran on
  `be14703` and on `5db88c6` (above).

## The paid note

Task 19, 2026-12-09. It waited for Plan 9's code by Josemi's order (a note paid before it would carry the «FCF
normalizado» he has said does not serve him, and would be paid again), so it ran on `main` at `be14703`, which holds
both plans.

**Setup.** The engine was `be14703`. `datos-2` was a copy of the data folder of the frozen delivery, migrated to V7
(the original stays at V6). The session ran with a tool-permission file that denies Read, Edit and Write on the five
earlier folders (the frozen delivery, its run, its store, its copies and its review: 52 rules became 67), and a
watcher script lists every call that touches them. A probe session of 0,12 USD checked it first: the points that had
to be allowed were, the points that had to be denied were, and no file of the probe was left in `plugin/` or in the
plugin cache. The brief of the session was the one of the first session of the frozen delivery plus the version-2
template and the `valor own-cash` command with the page of the figure; so this run does not show whether the skill
alone would have found that page. The delivery went to a folder of its own, `Pluxee-2/`.

**First session** (06:54 to 07:42): 31,83 USD of the 40 of the cap, 604 calls. The watcher flagged 3 calls, all
denied and benign (a compound `ls`; `python3` and Read on the session's own tool-results folder): the run is not
contaminated. `check-note` and `check-pdf` (21 pages) passed; the interrogation did not, with two problems:

- `override_not_removed`: **a fault of the engine.** After `valor override remove 3` and `valor fetch`, the facts of
  the short-term debt line (`st_debt`) are stored as `MISSING` with the detail `{override_id: 3, removed: true}`,
  the gaps the removal leaves. `override_effects` counted them as figures that still carry the override, so it said
  «retirado: 4 cifras lo llevan aún» and the interrogation asked for the override to be removed again, without end.
  Fix (`5db88c6`, `src/valor/overrides.py`): `override_effects` skips a fact whose detail says `removed`. It is the
  only counter of the `override_id`: the other modules that touch the field only write it or keep it. Tests, each
  seen red first and red again with the guard removed: `tests/test_overrides.py`, `tests/test_interrogation_cli.py`
  (before the fetch, `override_not_removed`; after it, the check passes) and, in the fix round (`6dd8cc0`),
  `tests/test_pipeline_cli.py` with a real fetch, override, remove and fetch. Two mutation rows (`fix-removed`),
  both KILLED by assertion. Reviewed by `revisor-codigo` (complies; one minor taken: the test with a real fetch).
  Suite 9 740 passed, 8 skipped on `5db88c6`, ruff clean; main `be14703` to `6dd8cc0`, fast-forward, local.
  Checked on copies of `datos-2` and of the run: with `be14703` the override 3 comes out «removed, 4»; with the
  fix it does not, and `valor interrogation` leaves only the second problem.
- `withdrawn_still_in_note`: **not a fault of the engine.** The anchor «Deuda financiera a corto plazo» stayed in
  three sentences of the session's prose, outside the tables.

**Resumed session** (2-2): 2,92 USD, 47 calls, none flagged by the watcher. The session reworded «deuda financiera a
corto plazo» to «deuda financiera corriente» in three sentences (the summary, the verdicts on the overrides and the
competition paragraph). Each of the three reports that the override was withdrawn and what is missing as a result;
none asserts what was withdrawn. Ruling (the controller): accepted. Finding: the anchor rule trips on a sentence that
only reports the withdrawal, because the anchor is the name of the line; it goes to `docs/PENDIENTES.md`.

**Delivery** `Pluxee-2/`: note, run file, `check`, `interrogation`, `audited`, PDF, `pdfcheck`, `review` and
`evidence/`.

- `check-delivery`: `ok`, no notes. After it, `check-delivery` on the frozen `Pluxee/` (with `datos-2` and the engine
  at `6dd8cc0`): `ok`; its hashes equal those of «Frozen report» of decision 0013 (`9e0d1a77…`, `183b2d58…`).
- sha256 of the note `4178eb051dd3c5f4cf22af7ed9c55efcfd9a5809e17283d3ad7ce16d64fd06a2`; of the PDF
  `9a4b46f29eeefc4d0a606c0da2e8669cf3b1526338fde7d1a900cee4c07666b1`. `check-pdf`: ok, 27 pages, the legend of
  version 2.
- `count_note`: 27 tables, 240 rows, **0 raw code lines, 0 raw line id lines** (the frozen note: 89 and 21).
  `summary_figures`: **9 of 11 rows empty**; the «at most 3» is not met in this run (criterion 1) and the causes are
  data, not template.
- **No price in the whole note.** The session found one quote source and the independent ones it tried answered 403;
  the 11,86 EUR of the frozen delivery had been read by hand from two stored pages by the first session of that
  delivery; this run recorded no price. The yields over the EV, which need the price, are therefore «—» on the first page, among
  them the yields of the normalised FCF of Plan 9.
- Own cash 548 M EUR recorded (annual report, PDF page 102) and disputed in the interrogation. The prospectus years
  2021 and 2022 are still out.
- The session's cost: 34,75 USD of the 40 of the cap (31,83 and 2,92), plus 0,12 of the probe. The cap was not
  reached and the note is finished.

## The reading test

Questions (fixed, from the plan): (1) what the company does; (2) whether it has net cash or net debt, and on which
cash basis (all the cash or only its own); (3) which key figures are not available and why; (4) the strongest
contrary thesis and what would settle it.

**Method, and how the blindness was guaranteed.** Two fresh models, each given only the first two pages of one note
(the new one, the frozen one) as text inside the request: two calls of `claude -p --model sonnet --tools ""
--strict-mcp-config --setting-sources ""`, run from an empty temporary folder, with stdin closed and the text of the
two pages (`pdftotext -f 1 -l 2 -layout`) inside the request. The option of `claude --help` that removes the tools is
`--tools ""`; a test call made before the two confirmed that the model had none. `--bare` is not used (it would not
use the login of the session). The global `CLAUDE.md` of the user is still loaded, as the plan accepts: it holds
language and model preferences and no project name. The controller then checked each answer against the body of its
note and against the two pages alone.

| Note | Question | What it answered | True by the body of the note | From the two pages alone |
|---|---|---|---|---|
| new | 1 activity | vouchers and cards, fees to clients and merchants, interest on the float, the demerger from Sodexo | yes | yes |
| new | 2 cash or debt | «not certain»: no net-debt figure (the 2026 `st_debt` is missing) in either basis; own cash 548; the basis «all the cash» subtracts 1.306 and may include float cash | yes (the body gives no net debt once the override is withdrawn) | yes |
| new | 3 not available | ROIC 5 years (`st_debt`), the yields (depreciation only in the notes, plus no price), net debt / EBIT, the cover (expense only in the notes), the 10-year CAGRs (short history, 3-year one from a combined year), the price, the prospectus | yes, it matches footnotes [1] to [7] | yes |
| new | 4 contrary thesis | the net cash only exists by counting float cash; a float-free cash figure on a stable criterion would settle it (plus the other two of «Dos lecturas») | yes (Resumen, «Dos lecturas») | yes |
| frozen | 1 activity | vouchers and cards, fees, float | yes | yes |
| frozen | 2 cash or debt | net cash 0,3x EBIT (J), all the cash, with the float reservation; without the float there would be net debt | yes (header and net-debt table: net cash 308, 250, 80) | yes, although it says the split «is not given» on those pages |
| frozen | 3 not available | ROIC 5 years, the yields (2024 depreciation in the notes), the cover, the 10-year CAGRs, the normalised FCF, the prospectus, the split of the float, the price typed by hand and not cross-checked | yes | yes |
| frozen | 4 contrary thesis | auditor A: net cash and a low multiple only by counting the float cash; resolution «not given» on those pages | yes (interrogation section) | half: the resolution is not on the two pages |

**Finding.** Both notes are read truly from two pages. The new note says what is missing and why in plain Spanish and
gives the resolution of each thesis on the first two pages; the frozen one does not give the resolution of its
auditor's thesis there. The new note's answer to question 2 is poorer than the frozen note's («not certain» against a
figure) because this run has no price and no short-term debt, not because of the template. A failure of reading is
recorded as a finding and not fixed in this task; this is not one. The measure is weak by design (ruling 13): two
visibly different notes cannot be read blind.

## Rulings that changed the spec or the plan

Each is a ruling of the controller. «Cost» is what it costs if the ruling is wrong.

### While the spec was revised (three blind witnesses, 2026-12-05)

1. A fallback is used only when the preferred measure is missing, never when it is not meaningful (a shorter window
   would hide a figure without meaning). Cost: some rows stay «—» that could show a number; cheap to relax.
2. No fallback with the mark C, and no single-year ROIC for a company with client funds (the frozen note itself
   disqualifies them: ROIC 58,1 %, a EPS CAGR that starts in the combined year). Cost: Pluxee's summary keeps rows
   empty with a reason.
3. `interest_cover_paid` = EBIT / (−`interest_paid`), because the engine stores interest paid as an outflow
   (`mapping_ifrs.toml:265-268`); read literally the spec's formula would never give a figure. Cost: none.
4. In a `leases_inside_debt` year the simple FCF yield over the adjusted EV uses the flow before leases, as the
   engine's own FCF does (the EV already charges the leases). No real filer was found that hits it. Cost: one branch
   and one test.
5. Own cash is taken as printed, with decimals and billions, matched as a token with either decimal separator
   (companies print «1.2 billion»); looser than the share count's whole digits, guarded by a token-boundary test.
6. The conservative EV also gets an own-cash twin (it subtracts the same cash, `market.py:211-219`), every all-cash
   row of a company with client funds is labelled, and the summary gets twins for net debt / EBIT and both yields:
   8 rows become up to 11. Changes the parent spec's «8 key figures».
7. The engine's basis stays first and own cash second. Which one is the headline is Josemi's decision, left open.
8. The legend printed by `render-pdf` for a version-2 run is the marks used, at the end of the summary, and
   `check-pdf` requires it there; version 1 untouched (the witness F's remedy over S's and O's). Cost: `check-pdf`
   gained a version branch.
9. The template version lives in the run file (absent means 1) and is honoured by `check-note`, `check-delivery`,
   `render-pdf` and `check-pdf`: the frozen deliveries must pass unchanged. Cost: every later template change must
   respect the field.
10. The summary keeps the line of Lynch, Graham and moat and one line per auditor, and adds an opening on the
    business and a favourable reading written before the audit copies (the parent's list is Josemi's of 2026-10-21;
    only he drops items). Cost: the summary may be tight on two pages with 11 rows; `summary_too_long` will say so.
11. Acceptance is measured on copies of the data folder; the real stores are migrated once, at the merge, after a
    dated backup (a read-only store refuses another schema version, `store.py:355-369`).
12. The new Pluxee note goes in a folder of its own and `check-delivery` is run again on the frozen one
    (`evidence/` carries no stem: `auditcollect.py:48`, `judgebrief.py:104`).
13. No «blind preference» review; fixed comprehension questions on the first two pages of each note instead (two
    visibly different notes cannot be compared blind). A weaker, honest measure.
14. The cap of the paid note stays at 40 USD, as announced to Josemi, and one own-cash figure (the latest year) is
    recorded; the first two sessions of the frozen delivery cost 34,33 USD. The note may stop unfinished at the cap;
    that would be reported, not exceeded. (It did not stop: 34,75 USD, see «The paid note».)

### While the plan was written and reviewed (three reviewers, 2026-12-06)

15. The worktree's `.venv` is a link to the main checkout's, and its editable install points at main's `src`. Nobody
    runs `pip`; in-process tests see the branch through `pytest`'s `pythonpath`, and every child process a test or
    the controller starts carries `PYTHONPATH=<worktree>/src`. Cost: a child without it would silently test main.
16. The Pluxee pins of 678 and 2,3x stand, with the tests applying the `st_debt` override of 137 that the real
    analysis used (the chart does not map `plx:CurrentBorrowingsAndFinancialDebts`). Cost: a pin that depends on one
    override row of the test.
17. The run lists the own cash of the analysed company only; the comparables keep the all-cash basis.
18. On the SEC goldens the 10-year growth rows may show the 5-year CAGR (the stored history is shorter): the spec's
    «no fallback appears there» was corrected to «a fallback appears only in a row that is «—» today».
19. The counter of Task 15 is the measuring rod of the acceptance, «before» and «after» alike; where its «before»
    differs from the spec's hand count, the counter's numbers go here, with the difference named.
20. `metrics_returns` («ROIC», «ROIC con arrendamientos») and «ROCE» carry no basis suffix, since the spec names
    only `summary_figures`, `metrics_solidity`, `market` and `latest`. Cost: a reader may wonder which cash the
    yearly ROIC used (`docs/PENDIENTES.md`).
21. Own-cash error codes carry the module prefix (`own_cash_no_client_funds`), `template_version` sits at the root
    of the run file and an unknown version is the command's error `template_version_unknown`.
22. One rule for the simple yields: `_yield_label` is total from Task 1, a simple yield is part of the note only
    when its twin has no value and it has one, decided by one helper that `market_table`, `unknowns_tables` and
    `references` share. Cost avoided: `report-tables` dying with `internal` for every priced company.
23. When the outer code carries a year the inner reason's year is dropped; `_head` resolves f-strings over
    constants; `explain_graham` reads the head first; `name_es` gets the derived names the engine writes; every price
    line loses its raw codes in Task 3, and a test that pinned a raw code is updated to the exact new sentence,
    never loosened.
24. The sorted counts block of `1cfcf43` stays and own cash is added beside it; the helper of the audit copy test is
    `_own_listed`; `_count_name` keeps its one-argument calls; `add_own_cash` refuses an own cash already in force
    **before** writing any document (the same flaw in `sharecount.add` is parked).
25. A quotation must not start or end inside a number printed on the page (a page printing «548 123» must not let a
    cut figure into the store).
26. The frozen delivery's store is never opened by the new engine nor copied inside `valor-entregas`; the paid note
    works on a migrated copy (`datos-2`); `marks_in_table` reads value cells only (column 0 is skipped: «PER» put
    P, E and R in every legend).
27. Task 18 never kills a process: if a `valor-mcp` was running the controller would stop and tell Josemi.
28. `cell_text` reads `filing_missing:<line>@<year>` («falta el informe de {years} en mitad de la serie»).
29. Task 17 sets `MAIN` before `git archive` and stops if the archive has no `src/valor/__init__.py` (an empty
    «antes» would silently import main's source).

### While the tasks ran

30. **Task 2.** Families for `component_unusable:`, `contradiction:`, `fx_stale:`, `fx_coverage:`; the closure scanner
    reads `_refused(...)`, `Rate(...)`, `Val(notes=...)`, `replace(notes=...)` and comprehensions; one sentence per
    quote state; «de dos fuentes distintas» for `ltm:mixed_sources`. A false sentence in the note outweighs a
    shorter one.
31. **Task 3.** `missing_input:<line>@interim(...)` keeps its line name; the names «tratada como 0» are de-duplicated
    after `name_es` and joined with «; » (labels carry commas); overrides, compare and identity texts read Spanish;
    stale and unmapped peers get Spanish families. Cost: a wider diff.
32. **Task 4.** The short-history rule counts only reasons that mean the stored history is shorter than the figure
    asks (`needs_N_meaningful_*` keeps its row with its footnote); the closing line joins row labels with «; » and
    says «({n} ejercicios guardados)». The report's claim «no golden text changed» was false and was corrected.
33. **Task 5.** The refusal of a fallback names the year of combined accounts it starts from; the single-year ROIC is
    refused only when the company has client funds in that year; a row in «—» names every fallback it did not use,
    and a fallback that fails for the preferred's own reason is said once («por el mismo motivo en {años}» when the
    years differ). That last point first made the notes repeat themselves (WMT yields 59 to 207 characters) and
    amended spec rule 5 (`8c54a61`). Spec lines on SEC goldens and Pluxee corrected in `b2fb4cb`.
34. **Task 6.** The short price line prints the price in the currency the market table prints it in;
    `SIMPLE_FCF_*` notes say «se muestra porque…»; the detail rows read «BPA diluido, CAGR N años». The sentence for a
    year missing from a short history went through three rounds to be true everywhere: before the first stored year
    «no hay cuentas de {años}: la historia guardada es más corta»; from it, «no están guardadas todas las líneas de
    {años}: …»; and one sentence true whatever the year for the lines of the four ESEF companies' accounts. 236
    sentences were then checked against the stored years on 7 companies: none false (80 of 184 were at the first
    commit). Cost: more footnotes on a few short histories. The single label source for the simple yields was
    parked, and the full price provenance was left in the `market` table instead of the annex (see PENDIENTES).
35. **Task 7.** The page text marks a gap shorter than a join threshold between a group of 1 to 3 digits and a group
    of exactly 3 as one figure, so a quotation that cuts a figure is refused and one with two grouped figures is not;
    the quote is read in a folded form (white space, apostrophes, dashes); a first group starting with 0 is not a
    thousands figure; every non-ASCII space is a group space; the cleanup after a failed record catches
    `BaseException`, never deletes a file a stored document points at, and leaves no orphan PDF or text file.
    `(548)` stays accepted as 548 (prose prints «(€548 million)»; the interrogation question is the net). Cost: a
    false refusal on tightly set digit columns, which the user cures by extending the quote.
36. **Task 8.** `own-cash <company> remove` with any add option is a usage error (a command that looks like an add
    must not remove); `share-count` is not touched.
37. **Tasks 9 and 10.** The wiring of the four normalised own-cash yields and the conservative EV's balance date get
    tests that make mutants die. In a company without client funds the footnote order of the market table is kept
    byte for byte (the simple rows are built first and appended after the yields): the spec's «byte a byte» beats
    the brief's listing. With client funds every simple-yield note is numbered before the notes of the other rows.
38. **Plan 9 inserted (2026-12-06).** Josemi asked for a «FCF normalizado» per year, built from the profit, and
    named it; it became Plan 9 (its own spec, plan and review), implemented after Plan 8's code tasks (both touch
    `analysis.py`, `report.py`, `keyfigures.py` and the labels). By his order Plan 8's paid note waited for Plan 9's
    code. Cost: the acceptance of Plan 8 closed later (2026-12-09).
39. **Task 11.** Two older mutation rows are replaced by appended p8-11 rows; a cache-slot test; three text pins;
    the guide names `unknown_reference` for a removed own cash (the code the engine gives).
40. **Task 12.** The footer of the `unknowns` table names the sections instead of «debajo» (false in version 2,
    where the table sits in the annex).
41. **Task 13.** A mark in a cell is read only beside a figure: after dropping `[n]` references and a trailing `;`,
    the nearest preceding word contains a digit or is exactly `%` (or the word is `—`). The first rule («every whole
    word») put P, E and R in every legend through «PER»; the second dropped about 931 real marks of percentage cells,
    and the scan after the third showed only 24 prose «PER» dropped. A v2 run without `legend` is refused as
    `run_file`; `report-tables` repeats `legend`. Cost: a future unit printed as its own word before a mark would hide
    that mark from the legend.
42. **Task 14.** The skill's example of `valor own-cash` carries a neutral amount: the plugin must not carry the figure
    of the company that Task 19 measures the skill finding; whole-sentence pins. The README follows the same rule
    (its example is the neutral one of `references/esef.md`).
43. **Task 15.** The counter refuses what it cannot count (see «The counting rule»): the acceptance must never read a
    zero from a file it did not count.
44. **Task 16.** The pin «the three own-cash cells without a record are a bare —» was wrong and the engine right:
    a year with no record is a gap that says so (`own_cash_not_recorded`), so the cells are `— [n]` with one shared
    note. The raw-code test also scans table cells with a pattern of its own and every cash row of Pluxee's market and
    solidity tables is pinned to its basis suffix.
45. **Final review** (opus, whole branch; 17 seeded mutants, all killed; one important finding). Taken: the compare line
    names the ROIC and says a single-year ROIC jumps with that money; own-cash entries count only for years in
    which the company has client funds, through `blocks.has_client_funds_in`, used also by `_identity`; two dead
    helpers deleted; the line of the compare note has no final full stop. Not taken: refusing the ROIC cell in
    `compare` (a rule change in a table of several companies), the ignored record still listed in the run's
    judgements and the hint for an older-year-only record: all in `docs/PENDIENTES.md`.
46. **Task 17.** «ROCE medio (3 años) ✓C» is the preferred measure and not a fallback, so rule 4 (no fallback with
    C) does not apply to it. Cost: one row to refuse later.
47. **Task 18.** The full suite was not re-run on `ec17b50`. Cost: none plausible.
48. **Process rulings** (for the record, they changed how the plan ran, not what it built): from Task 12 on the next
    implementer starts while the previous task is under review; a fix round that touches only tests, mutation rows or
    plugin texts runs the touched files and their neighbours, and the full suite runs once per task and at the close;
    one implementer at a time in the worktree.
49. **Task 19, the fault of the engine.** The paid run found that a removed override's gaps were counted as figures
    that still carry it (`override_not_removed` without end). The controller fixed the engine in a branch of its own,
    had it reviewed, merged it fast-forward (`be14703` to `6dd8cc0`) and resumed the paid session with the 8,17 USD
    that were left of the cap, instead of starting a new note. Cost if wrong: a fix written under the pressure of a
    paid session; mitigated by a real fetch-and-remove test and two mutation rows.
50. **Task 19, the rewording.** The session's «deuda financiera corriente» in three sentences that report the
    withdrawal of the override is accepted: each reports the withdrawal and its consequence, none asserts the
    withdrawn claim. Cost: a reader sees a renamed line name in prose; the finding about the anchor rule goes to
    `docs/PENDIENTES.md`.

## Doubts

- **The counter against the hand count.** 137 / 89 / 21 / 156 against 109 / 83 / 21 / 156 (see «Before and
  after»). The rule is the counter's. The spec
  carries a short note «(amended 2026-12-09, decision 0014)» under its two baselines (Purpose and Acceptance 2) and
  its figures are not rewritten; the same mark sits on three more lines that this record corrects: Acceptance 1
  (3 of 11 measured, 9 of 11 in the paid note), the code `own_cash_no_client_funds` (ruling 21) and the error
  `template_version_unknown`.
- **A criterion not met.** The «at most 3» empty rows of criterion 1 is not met in the paid note: 9 of 11, for the
  data reasons above (no price, the override withdrawn, a short history), against 3 of 11 in the measure of Task 17
  with a price and the override. The counting rule is not rewritten and no row is relabelled to make it pass.
- **No price in the paid note.** The session found a single quote source and two others answered 403; no price was
  recorded, so the note says «—» to every yield over the EV. Whether to buy a second price source or to repeat the
  note with a price is Josemi's.
- **ROCE.** «ROCE medio (3 años) ✓C» is on the first page with the mark C (ruling 46). If Josemi wants no number from
  a combined year there, one row is refused.
- **Which basis is the headline** for a company with client funds (the engine's first, own cash second) and
  **whether the line of Lynch, Graham and moat** stays in the summary: both are Josemi's and open.
- **Multiples on the company's guidance** (second tranche, item 5) touch the «no price target» rule: Josemi's.
- **The own-cash figure is only as good as a quotation.** The page and the amount are checked literally; that the
  quotation is the company's own split and not another number is the interrogation's mandatory question, and in
  the paid note the 548 was disputed there.
- **No real filer hits the `leases_inside_debt` branch** of the simple FCF (the mechanism is in the code and tested
  on a fixture; the witnesses found no real case).
- **The real store was V4**, not V6 as the plan assumed (see «Deployment»).
- **The reading test is a weak measure by design** (ruling 13): two notes that differ visibly cannot be read blind,
  the models read from text pasted in the request, and neither note is Josemi's analysis.
- **Seen by the paid run, not before:** the engine fault of the removed override, which no frozen fixture could show
  (it needs a fetch, an override, a removal and a second fetch in a real store).
- **Not checked.** The marks sweep on KO, WMT and MU by the final reviewer; a mark that appears only in prose; the
  skill finding the own-cash page unaided (the brief of the paid session named the command and the page).

## What it changes in later plans

The second tranche, items 4 to 9 of `docs/PENDIENTES.md` section 5: «explicado fácil», the company's own measures
beside the engine's, the auditors in Spanish and the interrogation table to the annex, the business profile, peers
with prices, and a mean that does not rest on a carve-out year. The two deferrals of this spec (no carve-out year
excluded from an average; no own-cash basis for the ROIC), the open doubts of Josemi and every limit the tasks left
are in `docs/PENDIENTES.md`. Plan 9 (decision 0015: the yearly «FCF normalizado», spec of 2026-12-06) builds on this
code and was merged before the paid note, so that note is the first to carry its figure; it touches `analysis.py`,
`report.py`, `keyfigures.py` and the labels, as Plan 8 did, and it appended replacement rows for the mutation rows
it broke. A later plan that raises the schema version must read the real store's version first. A later note of a
company with client funds will need a recorded price before its first page can show a yield; if a first page with a price and the short-term debt still does not answer question 2 of the reading test, the
fix is a plan of its own.
