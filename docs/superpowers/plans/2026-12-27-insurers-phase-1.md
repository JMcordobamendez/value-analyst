# Insurers, phase 1 (non-life, premium allocation approach) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `valor` analyses a European non-life insurer that measures its contracts under the premium allocation approach (PAA), from its ESEF filing and figures recorded from the page: underwriting margin, float and its cost, past claims, equity, solvency, a first page and tables of its own, and three rules for its note. Delivered in two unions: **1a** (Tasks 1–13, with Task 9 in two halves, 9a and 9b: the engine, with the kind closed outside the tests) and **1b** (Tasks 14–15: note rules, guide, template and auditors, which open it).

**Architecture:** the shared base of banks and insurers gives the registry of kinds, the candidate mechanism, the check hook, the qualifiers, the breaks and the equity formulas. This plan adds two modules that only an insurer reaches (`valor/insurer.py`, what is read from the filings; `valor/metrics/insurer.py`, its formulas and its check), one for the note (`valor/insurernote.py`), 26 printed measures, and small branches, each behind `KindSpec.insurance` or `analysis["insurer"]`, in the report, the first page, Graham and the CLI. A company that is not an insurer does not change by one byte.

**Tech Stack:** Python 3.11+, SQLite, pytest, ruff (110 columns), the Claude plugin skill under `plugin/`.

**Spec:** `docs/superpowers/specs/2026-12-26-insurers-design.md` (approved and closed). Where it rests on the banks design, the shared base plan `2026-12-27-financials-shared-base.md` is what was built.

## How the code of this plan was obtained

The diffs and files below are not sketches: they were written and run on a trial copy where the first version of the shared base plan had been applied, then split per task. The plan was then adjusted to the corrected base (`feat/banks`, commit `058ba40`); where a line below follows the corrected base and could not be run on the trial copy, the task says so. Each task was checked red (its tests over the code of the task before) and green. Two things follow:

- Context lines and line numbers come from that trial copy, so a hunk may not apply with `git apply`: **apply it by hand; the `+` and `-` lines are what matters**. If the base already does what a hunk does, keep the base's code, keep the test, and say so in the report.
- **Hunks go by their meaning.** Lists that grow (`contract.toml`, `reasons.FAMILIES`, the catalogue, `TABLE_ORDER`, `breaks.PLANNED`, `judgements.KEYS`) are added to, never replaced: the bank plan and the FFO and sum-of-the-parts work write on the same lines. For `contract.toml` the tasks say in words what to add.
- The integration branch of the FFO and the sum of the parts (`integ/ffo-sotp`, `f538229`) was compared with the hunks of `check-note`, `TABLE_ORDER` and the catalogue: it adds the codes `parts_heading_missing` and `judgement_lender_disagrees` to `check-note`, a second `judgement_wrong_kind` (for `partes.valoracion`) in `judgements.check`, and `sum_of_parts` to `TABLE_ORDER`; its only new measure, `total_leases`, is already in the count of 39. Nothing there changes a task.
- The golden fixtures (`tests/golden/esef/<NAME>/cache`) did not exist in the repository when this was written; Task 13 captures them. Its tests were run over temporary fixtures made from local copies of the same filings, deleted afterwards.

Every mutation row below (80) was run with `tools/mutate.py` on the trial copy and killed.

## Before the first task

Work in the branch `feat/insurers` after the shared base (and whatever was merged before it) is in `main` and merged into it. Then check:

```bash
grep -n "^NOT_READY\|^PLAIN_GROUPS\|INSURER_GROUPS" src/valor/kinds.py        # NOT_READY holds BANK and INSURER
grep -rn "IntangibleAssetsAndGoodwill" src/valor/                             # the base reads the total tag
grep -n "KIND_CHECKS" src/valor/cli.py                                        # {} until a kind registers
grep -n "LATER_INSURERS\|intangibles_total" src/valor/kinds.py                 # both there
grep -n "def grid_raw\|def intangibles" src/valor/metrics/equity.py            # both there
PYTHONPATH=$PWD/src .venv/bin/python -c "from valor.printed import catalogue; print(len(catalogue()))"   # 39
```

If the last one is not 39, something else added measures: the count in `tests/test_printed.py` (Task 3) is that number plus 26.

**Cloud sessions.** Each task says whether a cloud session can do it: it has the repository and its committed caches, but not `tests/golden/pdf` (git-ignored) nor anything under `~/.cache`. No task reads either; only Task 13 needs the network.

`$T` below is `PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/fin-test`. The machine is small: one test process at a time, and never the full suite inside a task (the controller runs it at the end of each union).

## The base of Tasks 2, 3, 5 and 6

Their text was corrected against the base as it is in code, not as its plan describes it. Until it is all in `main`, a session builds that base first, from `origin/claude/base-task-9` (it holds the base's `lane-a` and `lane-c`), by merging in this order:

```bash
git switch -c <your branch> origin/claude/base-task-9
for b in origin/claude/base origin/claude/base-lane-b origin/claude/base-task-10 origin/claude/base-task-12 \
         origin/main origin/claude/insurers-task-1 origin/claude/insurers-task-4; do
  git merge --no-edit "$b"   # resolve before the next one
done
```

Every conflict is in a list that several pieces add to: **keep both sides**. `tools/mutations.toml` is append-only (mind that each row keeps its own `[[mutation]]` header), and in `contract.toml` the list of errors of `commands.metrics` takes both. `main` here means the commit this branch was made from (`930e001`) or later.

The tasks go in the order 2, 3, 5, 6, each on top of the one before: 5 needs 2 and 3, and 6 needs 5. Sessions that start them at once work on the same base and are merged in that order.

## Global Constraints

From the spec and the house rules; every task carries them.

- **A company that is not an insurer changes by not one byte** (`tests/test_report_baseline.py` and the real estate tests say so).
- **Conflicts (the controller's rules, over the whole plan):** within one filing, two values that differ by more than their rounding leave the year without a figure; between filings the newest wins, with one basis per year (`filed.clean`); `combined_formulas` gives no ratio for a denominator of zero or less. They are applied to what the insurer code reads itself; the lines of the chart follow the engine, as for every company.
- **What is missing is a gap with its reason in Spanish, never a zero. A figure in conflict counts as absent.** `absent` recorded with a page and a passage is an answer (zero where a sum needs it); a year not answered is a gap.
- **Figures of the old standard (IFRS 4) and the balances of 1 January 2022 never enter a line of the new one.** No growth, mean or chart line crosses 2021/2022.
- Until the last task, `valor fetch --kind insurer` answers `kind_not_ready` outside the tests (`kinds.NOT_READY`). Tests open it with `monkeypatch.setattr(kinds, "NOT_READY", frozenset())`.
- No code outside `kinds.py`, `realestate.py` and `esef/scope.py` compares the name of a kind (a test of the base forbids it): ask `g.spec.insurance`, or look for `analysis["insurer"]`.
- TDD: the test first, seen failing, then the code. Each task runs its own test files and `.venv/bin/ruff check src tests`.
- `tools/mutations.toml` is append-only; each `old` is found exactly once; verify with `.venv/bin/python tools/mutate.py --task ins-N`.
- A new reason code goes into `reasons.FAMILIES` with its Spanish sentence; the engine prints no command to run (`tests/test_no_commands_printed.py`).
- No PDF in git. A 403 from a site is final.
- Code, comments and commit messages in English; what the engine prints for the reader, in Spanish.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`, one per task, with the trailers your session gives you.

## Review Focus

Inputs the spec implies that are easy to get wrong. Each has its test in the task named.

1. **A printed ratio that a formula reproduces with the wrong definition** (Tryg: with its own base only «costs only» fits, 80.31 %; without it «net on both sides» fits too, 80.28 %). Task 1, `test_tryg_the_reading_trap`; Task 7, the `proven` cases.
2. **A solvency figure of another perimeter, model or date beside the ratio of the first page** (Mapfre prints September beside December; a solo ratio beside a group requirement). Task 3 for the date; Task 10, the mixed-basis sentences; Task 11, the figure that stays in the table with its own words.
3. **Fewer columns than comparable years** (`--years 2`): the mean margin and the worst year still cover every comparable year. Task 9a, `test_fewer_columns_do_not_shorten_the_years_of_the_mean_margin`.
4. **A figure in conflict where a zero would pass** (two filings, two values: discontinued operations, liabilities and assets held for sale, a tag). Tasks 1, 6 and 9a, with their mutation rows.
5. **Intangibles hidden in assets held for sale** (Alm. Brand 2024: 563 M DKK outside the tagged total). Task 10, `test_what_is_for_sale_is_said_beside_the_tangible_book_value`.
6. **«No data» where the data is two tables away**: the sales rows of an insurer. Task 9b (rule table), Task 11 (income statement, growth, stability), Task 13 (the real tables of Línea Directa).
7. **A sentence of the note that crosses 2021/2022 with a word that is not «primas» or «ratio»** (profit, return on equity, book value). Task 14, the thirteen sentences.

## Rulings needed

Each is decided in this plan the prudent way; say otherwise before the task named.

1. **A bank asked as `--kind insurer` answers `kind_refused`, `insurer_with_bank`** (Task 2), as spec A says. The shared base, which speaks of any other answer, leaves it `out_of_scope` (its ruling 16) and its test says so: Task 2 changes those lines of `test_a_bank_the_tags_show_is_kept_as_a_candidate_when_a_person_names_it_one`. Either way the store is not touched. (`--kind reinsurer|composite` store nothing and answer `kind_not_ready`: the base does it, `kinds.LATER_INSURERS`.)
2. **A new compulsory qualifier, `--rates excluded|joined`, on `insurance_finance_result`** (Task 3). The spec wants no float cost when the account joins the interest with the change of rates, and nothing else can tell the engine which it is.
3. **A record that says `--absent` asks for no qualifier** (Task 3).
4. **`own_funds` and `solvency_requirement` carry perimeter, model and date too** (Task 3): a solo figure over a group one is a gap (`solvency_qualifiers_differ`) and the check is not made.
5. **`--reinsurers-part` is compulsory with `--reinsurance gross` and refused with `net`** (Task 3).
6. **What `absent` means** (Tasks 6, 7): for past claims and the risk adjustment, none (zero); for `solvency_ratio_unadjusted`, there is no second ratio, never one of zero; for `insurance_liabilities`, zero, and so `insurer_mixed`.
7. **The mean margin of the comparable years** (Task 5) is a gap when one of them has no margin, when there are fewer than three, or when a break falls inside.
8. **The columns of an insurer are 2022 onwards** (Task 9); older years go to their own table «Norma antigua»; PER and price to book of the market block are the insurer's.
9. **A year brought only as a comparative** has zero minorities when the filing that brings it tags none in either of its years (Task 7).
10. **The old standard table** shows total equity and consolidated profit; «ingresos por seguro / patrimonio» divides by total equity (Tasks 7, 9).
11. **Ruled out also: the generic `roe`, `payout`, `dps_over_eps` and the enterprise values** (Task 9): the insurer table has its own, on owners' equity less hybrids and with the coupon.
12. **Subordinated debt** in the accounts table is the recorded `total_debt`; an insurer reads no tagged debt (the base's `tagged_debt=False`).
13. **Sentences that the spec does not word** (Tasks 10, 11): the one on minorities, the two under the first table (solvency without deferred taxes, unrealised gains), the one on intangibles held for sale, the lines «Ratio combinado AAAA: la cifra sale con…», the solvency ratio that does not add up and «… cuenta la cifra anotada, X millones de EUR; la etiqueta del informe dice Y.».
14. **«Customers' deposits and loans, only when the filing has a bank tag»** (spec A) needs no code: a filing with a bank tag is refused first.
15. **Tangible book value of Alm. Brand is 2.36 DKK a share**, as the shared base rules (its ruling 6: the tagged total of intangibles, 9,457 M DKK, is subtracted). The spec's gap is superseded. **The owner should know** that 563 M DKK more of intangibles sit inside assets held for sale (note 35, p. 155): without them it would be 2,986 M DKK, a fifth less. The report says so under the first page. To make it a gap instead whenever there are assets held for sale: one line in `equity.tangible_equity`'s caller.
16. **Línea Directa takes 27 records for its first page, not 23** (Task 13): the shared base records one `--absent` per year, and its service result is before reinsurance, so `reinsurance_result` is copied from the page (ruling 27).
17. **A combined ratio recorded with `--denominator accounts` is believed**: for Tryg, net on both sides over the accounts' revenue reproduces 80.3 while the company divides by its own base. The arithmetic cannot catch a wrong `--denominator`; the auditors are told to ask.
18. **A tagged zero of insurance assets stays unanswered** (Task 6): `InsuranceContractsIssuedThatAreAssets` = 0 in the filing does not answer `insurance_assets`; the float waits for the record (`--absent` with its page). Reason: one rule for every line, a figure in the float is a tag or a record that a person looked at, and a zero in a tag is how some tools fill a line that is not there. Cost: one more record for a company that has none, and a float gap until it is made.
19. **A solo figure is the listed company's own**, never a subsidiary's: said in the scope of `solvency_ratio` (Task 3) and printed «perímetro individual, de <company>» (Task 10). Nothing in the engine can check it: the auditors do.
20. **Every measure of a bank or an insurer is named in Spanish wherever a gap names it** (Task 5, `labels.measure_labels_es`, one source: the catalogue's `label_es`). The measures of the other companies keep printing as they did, ids included: changing them would change the report of companies that are not insurers.
21. **`loss_ratio` and `expense_ratio` take the qualifiers of the combined ratio, none compulsory** (Task 3). Their sum is checked against the combined ratio only when the three are recorded and no part says a qualifier the combined ratio does not (Task 7); the tolerance is half a unit of the last digit of each of the three.
22. **A solvency sentence only on the basis of the ratio of the first page** (Task 10): another perimeter, model or date, no sentence; the figure stays in the table, with its own words under it (Task 11).
23. **2022 is kept and marked, not cut** (Task 11): a note under the table of the insurer, for every insurer with that column, says that IFRS 9 does not require it to be restated.
24. **`judgement_wrong_kind` keeps its sentence byte for byte for a property company** (Task 14); only the key of another kind (`seguros.reservas`) gets a sentence that names its kind.
25. **The sales of an insurer are dropped, not «sin dato»** (Tasks 9b, 11): the rows of sales, their growth, their counts and their lines in the income statement go by rule, with one note that points to the table of the insurer. The size in Graham says «Ingresos por seguro».
26. **Words under the first page** (Task 10): what the mean margin, the combined ratio, «neto en los dos lados», the sign of the past claims and the solvency ratio mean, each only when its figure is there, with no verdict.
27. **The sign of the reinsurance is read on the page** (controller, Task 5): where the service result is before reinsurance and no other tag proves the sign, `reinsurance_result` recorded with its sign and quotation is the proof and the figure is `S + C`; without it the gap asks for that figure (`reinsurance_sign_unproved`). Premiums ceded that a filing gives below zero are answered the same way: `reinsurance_expense` is only typed from the page, as a positive figure.

## What this plan assumes of the shared base

If one of these is not so, stop and report before writing the task.

- `kinds.SPECS["insurer"]` with `block="insurer"`, `groups=INSURER_GROUPS`, `pending_code="insurer_check_pending"`, `takes_perimeter=True`, `intangibles_total=True`; `kinds.pending`, `kinds.record_kind`, `kinds.NOT_READY`, `kinds.LATER_INSURERS`.
- `realestate.choose` answers `kind_not_ready` for `--kind reinsurer|composite`, and `esef/pipeline.py` lets a financial company in only by the answer of its own kind (`asked`); Task 2 adds its branch inside that `if`.
- `cli.KIND_CHECKS[kind] = check(ctx, company) -> list[str]` (missing things as Spanish phrases), asked before any figure of a candidate.
- The printed catalogue: per-kind `groups`, `absent`, `signed_parts`, compulsory `qualifiers` with their choices, `as_of_close`, `max`, and `printed._qualified(definition, kind, given, absent=)`; `Grid.recorded(measure, year)` gives the record with `qualifiers` and `printed`. A figure quoted both with and without its minus is refused (`printed_measure_negative`): the past claims of Alm. Brand are recorded as the printed total, +157; its two pieces (+203 gross of reinsurance, −46 the reinsurers') go in only with a passage for each that shows one sign.
- `Grid.crossed(start, end, lines)` gives `restated_basis:<y>` or `accounting_break_<id>:<y>`; `Grid.average(..., across_perimeter=)`; `breaks.PERIMETER`, `breaks.PLANNED`; perimeter readings reach `Grid.events`, and `basis["readings"]["perimeter"]` is a list. A perimeter reading takes any report filed from June of its first year.
- The base's window means do not look at breaks: what an insurer averages over several years (`margin_span`) calls `Grid.crossed` itself.
- `metrics/equity.py`: `owners_equity`, `owners_profit`, `owners_profit_after_coupon`, `intangibles`, `tbv_per_share`, `price_tbv`, `per`, `payout`, `dividends`, `HYBRID_CAPITAL_GAP`, `SHARES_GAP`, `ONLY_DIVIDENDS`, and `grid_raw(company.detail)`, the `raw=` of a `Grid`.
- Intangibles: the tagged total is subtracted when there is one; parts above it by more than rounding (`parts - whole > 3 * tolerance(parts, whole)`) are the gap `intangibles_conflict`; with one line and no total, the note `intangibles_without_goodwill` or `intangibles_without_other`. A hybrid coupon below zero is `hybrid_coupon_negative`. These gaps reach a reader nested (`missing_input:intangibles@AAAA(...)`): compare them with `in`.
- `FIRST_PAGES` in `keyfigures.py`, `judgement_keys` in `KindSpec`, the contract group `vocabulary.financials`, the section «Shared by banks and insurers» of `printed-measures.md`.

## The base of Tasks 10 to 15

Written on 2026-12-27 after Tasks 1 to 9a came back from the cloud. Tasks 10 to 15 sit on those branches **and** on the newer half of the shared base, which nobody had joined yet. **They are written and delivered in the order 12, 10, 11, 13, 14, 15** (12 depends only on 9b). Until one branch holds it all, build it so:

```bash
git switch -c <your branch> origin/claude/insurers-task-5   # Tasks 2 to 9a
for b in origin/claude/insurers-task-1 origin/claude/base-task-9 origin/claude/base-cuts origin/claude/base \
         origin/claude/base-lane-a origin/claude/base-lane-b origin/claude/base-task-12 origin/main; do
  git merge --no-edit "$b"   # resolve before the next one
done
# then Task 9b: merge origin/claude/insurers-task-9b if it exists, else write Task 9b first
```

The conflicts the trial found, and how to resolve them:

- `tools/mutations.toml`: append-only, keep both sides.
- `breaks.py`, the list `_IFRS17_INSURER` (merging `base-cuts`): the names of the side you had, then `*_MINORITIES` at the end.
- `reasons.py` imports (merging `base`): `from valor.kinds import BANK, INSURER, KIND_CHECKS, SPECS, pending` and `from valor.labels import labels_es, measure_labels_es`. `analysis.py` imports: the side that imports `insurer`.
- `calc.py` (merging `base-task-12`, which cuts a change of perimeter on both sides of its year): import `NAMED, PER_SHARE_LINES, PERIMETER, between, events_for, on_new_basis` from `valor.breaks`, and keep the cut by figure with `between` for the rest:

```python
    def _cuts(self, start: int, end: int, lines: Sequence[str]) -> list[tuple[dict[str, Any], int]]:
        """The events that leave the figures of ``start`` to ``end`` on two bases, each with the first year
        that is all on the new one. A change of standard is asked of every stored figure of ``lines``; a name
        no figure is stored under goes by the years."""
        touched = set(lines)
        out = []
        for e in self.events:
            if not e.get("cut"):
                continue
            if "standard" in e:
                sides: set[tuple[str, int, bool]] = set()
                for line in touched & set(e["lines"]):
                    found = [(y, f) for y in range(start, end + 1)
                             if (f := self._facts.get((line, y))) is not None and f.value is not None]
                    for y, f in found or [(start, None), (end, None)]:
                        sides |= {s for s in self.bases(line, y, f and f.document) if s[0] == e["id"]}
                if reason := mixed(sides):
                    out.append((e, int(reason.rpartition(":")[2])))
            elif between(e, start, end) and (
                    touched & set(e["lines"]) or (e.get("every_total") and touched - PER_SHARE_LINES)):
                out.append((e, e["first_fiscal_year"]))
        return out
```

and, in `Grid.average`:

```python
        crossed = [e for e in self.events
                   if "standard" not in e
                   and (e in cuts or (e["first_fiscal_year"] == year and set(lines) & set(e["lines"])))]
```

With the merge done, three tests of the two halves contradict each other. Change them so (commit: `test: the two halves of the base agree`):

```diff
diff --git a/tests/test_cuts.py b/tests/test_cuts.py
index 1d39e3ed..255b2728 100644
--- a/tests/test_cuts.py
+++ b/tests/test_cuts.py
@@ -17,6 +17,7 @@ from test_kind_cli import run
 from test_realestate import REGISTER
 
 from valor import breaks, kinds, metrics
+from valor import insurer as insurer_filed
 from valor.calc import Grid, Val, calc, div
 from valor.chart import load_chart
 from valor.esef.client import URL_FILINGS
@@ -261,6 +262,8 @@ def test_the_balances_that_a_later_report_opens_with_do_not_move_the_cut_of_the_
         seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(body), "2026-10-31")
     seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
     monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")
+    # an insurer's fetch drops the figures of the old standard; the cut is asked of a series that has them
+    monkeypatch.setattr(insurer_filed, "clean", lambda reports: [f for r in reports for f in r.facts])
     assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
     store = Store(tmp_path / "valor.sqlite")
     try:
diff --git a/tests/test_insurer_check.py b/tests/test_insurer_check.py
index 357b27f4..20e00d43 100644
--- a/tests/test_insurer_check.py
+++ b/tests/test_insurer_check.py
@@ -58,4 +58,4 @@ def test_the_command_names_what_is_missing(capsys, tmp_path, monkeypatch):
     assert fetch(capsys, root, "insurer")[0] == 0
     code, out = run(capsys, root, "metrics", LEI)
     assert (code, out["error"]) == (1, "insurer_check_pending"), out
-    assert out["message"].endswith(f"lo que falta: {PAA}."), out["message"]
+    assert f"lo que falta: {PAA}. Si no es una aseguradora" in out["message"], out["message"]
diff --git a/tests/test_insurer_underwriting.py b/tests/test_insurer_underwriting.py
index 0650a5ab..8ad7d464 100644
--- a/tests/test_insurer_underwriting.py
+++ b/tests/test_insurer_underwriting.py
@@ -146,7 +146,9 @@ def test_a_merger_cuts_the_growth_and_the_mean_of_the_years_around_it():
     merger = [{"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}]
     g = grid(events=merger)
     assert insurer.revenue_growth(g, 2024).reason == "accounting_break_perimeter:2024"
-    assert insurer.revenue_growth(g, 2025).value is not None
+    # a change of perimeter cuts both sides of its year
+    assert insurer.revenue_growth(g, 2025).reason == "accounting_break_perimeter:2024"
+    assert insurer.revenue_growth(grid(), 2025).value is not None
     found = insurer.margin_span(g, list(YEARS))
     assert found["margin"]["value"] is None and found["margin"]["reason"] == "accounting_break_perimeter:2024"
     assert found["worst_year"] is None
```

With this, `tests/test_breaks.py tests/test_cuts.py tests/test_insurer*.py tests/test_kinds.py tests/test_reasons.py tests/test_chart_closure.py tests/test_kind_*.py tests/test_skill_contract.py tests/test_calc*.py` gave 575 passed and 1 failed, the assert of `test_insurer_check.py` before its change. The full suite was not run.

## Files

| File | What |
|---|---|
| `src/valor/insurer.py` (new) | the concepts read, one basis per year, the total of liabilities, the identity, the three formulas of the combined ratio |
| `src/valor/metrics/insurer.py` (new) | every figure of an insurer, its block and its acceptance test |
| `src/valor/insurernote.py` (new) | the three rules of `check-note` |
| `src/valor/data/printed_measures.toml`, `printed.py` | 26 measures; the reinsurers' part |
| `labels.py`, `reasons.py` | the Spanish name of every measure; the gaps of an insurer |
| `esef/pipeline.py`, `realestate.py`, `calc.py`, `cli.py`, `kinds.py` | fetch, the grid, the check, the rule table |
| `pdf/importer.py` | the refusal by PDF |
| `analysis.py`, `latest.py`, `keyfigures.py`, `report.py`, `metrics/graham.py`, `metrics/real_estate.py`, `reasons.py`, `breaks.py`, `judgements.py`, `notecheck.py` | small branches |
| `plugin/` | guide, note pieces, `SKILL.md`, auditors, versions |

## Order and parallel work

```
T1 ── T2 ── T5 ── T6 ── T7 ── T8 ── T9a ── T9b ── T12 ── T10 ── T11 ── T13      (1a)
 │                        T3 ──┘                                         │
 │          T4 (after T1)                                                 └── T14 ── T15   (1b)
```

- **T1, T3 and T4 can be written at the same time** by three programmers: they share no file except `contract.toml` (T3 and T4 touch different lines) and `tools/mutations.toml` (append-only).
- T2 needs T1. T5–T7 need T1, T2 and T3. T8 needs T7. T9a needs T8, and T9b needs T9a. T12, T10, T11 go in that order (they share `report.py`). T13 needs T11 and T12. T14 can start after T9b (it touches `kinds.py`, `judgements.py`, `notecheck.py`, `contract.toml`: not the files of T10–T13). T15 is last and alone: it opens the kind.

## Where this plan and the bank plan will collide

Both are written at the same time and add to the same places. Whoever merges second resolves; none of the collisions is a change of logic, but the first three lists must keep both sides.

- **Appended lists, keep both:** `data/printed_measures.toml`, `reasons.FAMILIES` and `tests/test_reasons.py` (`FAMILY_SENTENCES`), `vocabulary.financials` and the errors of `contract.toml`, `tools/mutations.toml`, `references/printed-measures.md`, `references/research.md`, `breaks.PLANNED`, `report.TABLE_ORDER`, `METRIC_GROUPS` and `tests/test_report.py` (`PINNED_METRICS`), `tests/test_printed.py` (counts and `READ_LATER`), `tests/test_kinds.py` (`NOT_READY`, `FIRST_PAGES`), `judgements.KEYS`.
- **Same function, merge by hand:** `cli.KIND_CHECKS` and the help of `--kind`; `esef/pipeline.py` (the refusal of a financial company, the facts kept, `detail`); `realestate.py`; `kinds.SPECS`; `analysis.py`; `latest.py` (both plans pass `kind=` and `raw=` to its `Grid`: the same line, keep one); `report.py` (`metric_groups`, `named_by_kind`, `report_tables`); `keyfigures.py`; `metrics/graham.py`; `metrics/real_estate.py` (the ruled-out keys); `calc.py` (`Grid.__init__`, the break sets); `notecheck.py`; `printed.py`; `pdf/importer.py`.
- **Text of the skill, merge by hand:** `SKILL.md` (description, step 1, step 2), `plugin.json` and `marketplace.json` (description, version), `contract.toml` version, the three auditors, and the tests that pin those words.

## Acceptance figures and where they come from

Tolerance: 0.5 % of an amount, 0.1 points of a ratio. Page numbers are the PDF pages of the reports listed in Task 13.

**Línea Directa** (thousands of euros; LEI `95980079E2NBJT967T79`)

| | 2025 | 2024 | 2023 | 2022 | Pages |
|---|---:|---:|---:|---:|---|
| Insurance revenue | 1,076,705 | 991,329 | 960,266 | 925,444 | ESEF |
| Underwriting result | 77,422 | 51,226 | −38,225 | 37,130 | IAR 2025 p. 17; IAR 2023 p. 19 |
| Margin | 7.19 % | 5.17 % | −3.98 % | 4.01 % | derived |
| Combined ratio, printed | 92.6 | 94.7 | 104.1 | 95.9 | IAR 2025 p. 131; IAR 2023 p. 151 |
| Float | 824,371 | 733,369 | 683,372 | 588,326 | balances |
| Float cost | −9.30 % | −6.01 % | +6.74 % | gap | derived |
| Past claims, points | +1.74 | −0.21 | −3.19 | +0.42 | IAR 2025 p. 85; IAR 2023 p. 100 |
| Profit | 85,710 | 64,217 | −4,390 | 63,126 | ESEF |
| Equity | 404,455 | 358,317 | 313,035 | 300,331 | IAR 2023 pp. 18, 22 |
| Return on equity | 22.5 % | 19.1 % | −1.4 % | gap | derived |
| Solvency ratio | 183 % | 185 % | 180 % | 188 % | SFCR 2025 pp. 7, 67; IAR 2023 p. 59 |

Also: mean margin 2022–2025 3.23 %; revenue growth 2023 3.76 %; yield 2025 3.64 %; paid 52.5 % of profit; book value per share 0.372 and tangible 0.322; solvency without deferred taxes 137 % (not 183 %): own funds 440,389, requirement 241,191, deferred taxes 80,397 (SFCR 2025 pp. 65, 67); shares 1,087,234,079 (IAR 2025 p. 154).

**Alm. Brand 2024** (millions of Danish kroner; LEI `549300H4TGLJVZ6VTA48`; annual report 2024)

| Figure | Value | Page |
|---|---:|---|
| Insurance liabilities, recorded | 15,410 = 69.9 % of 22,032 (the tag `Liabilities`, 4,469, is rejected) | 7, 118 |
| Revenue, expenses, result after reinsurance | 12,869 − 10,980 − 472 = 1,417; margin 11.01 % | 115 |
| Combined ratio | 87.2 with the base of 11,083; 89.0 without it | 7, 157 |
| Past claims, net | +157 (+1.22 points), printed as one figure | 7 |
| Confidence level | 71 % → 69 % | 138, 137 |
| Float | 15,114 (reinsurance assets 296) | 117 |
| Float cost | none (`finance_result_not_split_and_portfolio_moved`) | 127 |
| Return on equity | (777 − 29) / mean(13,006; 13,547) = 5.63 %, hybrid 397 | 118, 119 |
| Solvency | 5,650 / 3,122 = 181 %, group, partial model | 24 |
| Intangibles, tagged total | 9,457 (2023: 10,339) | 117 |
| Tangible book per share | (13,006 − 9,457) / 1,504.163 M = 2.36 DKK; book 8.65 | 118, 136 |
| Paid of profit | 848 / (777 − 29) = 113 %, «solo dividendos»; it also paid 441 for own shares, not split by purpose | 119, 120, 157 |

**Revo 2025** (detection only, from tags): insurance liabilities 86.9 % of all liabilities; `insurer_check_pending` naming the PAA liabilities.

Tryg's return on equity (14.1 % without the 1,655 of hybrid capital) has no test: the spec gives the result and the hybrid capital but neither the profit nor the equity. Its float, float cost, ratios and past claims are tested by hand (Tasks 1 and 6), and the sentence «from 75 % to 65 %» in Task 9a.

**Refused:** Mapfre 2025 (48 % under the PAA: liabilities of the PAA 19,345.0 of 40,540.5 M€), Coface 2025 (25 % insurance, `insurer_mixed`), Gjensidige 2024 (37 %, `insurer_mixed`), Tryg by PDF. **Tryg 2025** has no ESEF report: typed by hand in Task 1.

---

## Task 1: What is read from the filings of an insurer

**Cloud session:** yes.

**As built:** `origin/claude/insurers-task-1` (`200b0b8`): one report for each year, the newest; a record with its page proves the sign of the reinsurance and wins over the tag. Where this text and the branch differ, the branch wins.

**Files**

- Create: `src/valor/insurer.py`
- Test: `tests/test_insurer_filed.py` (new)

**Interfaces**

- Consumes: `esef.report.EsefReport(fiscal_year, facts)`, `sec.facts.RawFact`, `periods.is_annual_duration`.
- Produces (`valor.insurer`, imported as `filed`): the concept constants; `FIRST_COMPARABLE_YEAR = 2022`; `clean(reports) -> list[RawFact]`; `fit_liabilities(facts) -> list[RawFact]`; `tagged(facts, currency) -> {year: {concept: str | None}}` (`None`: two values that differ); `rounding_unit(values)`; `underwriting(revenue, expenses, result, reinsurance) -> (after_reinsurance, before: bool) | None`; `NET, COSTS, GROSS`; `combined_formulas(t, base, expense, result) -> {definition: ratio}`; `reproduces(ratio, printed, formulas) -> list[definition]`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_filed.py`:

```python
"""What an insurer needs from its filings (spec of insurers, B and F), on hand-made facts and figures."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

import pytest

from valor import insurer as filed
from valor.esef.report import EsefReport
from valor.sec.facts import RawFact

M = D(10**6)


def fact(concept, value, end=date(2025, 12, 31), *, start=None, accession="a", filed_on=date(2026, 3, 1)):
    return RawFact(concept=concept, unit="EUR", value=D(value), start=start, end=end, filed=filed_on,
                   accession=accession, form="ESEF", fy=end.year, fp="FY")


def flow(concept, value, y, **kw):
    return fact(concept, value, date(y, 12, 31), start=date(y, 1, 1), **kw)


def report(fiscal_year, *facts):
    return EsefReport(filing_id="f", lei="L", fiscal_end=date(fiscal_year, 12, 31), fiscal_year=fiscal_year,
                      kind="consolidated", facts=list(facts))


def test_nothing_an_old_filing_says_of_2022_stays_but_dividends():
    old = report(2022, flow(filed.REVENUE, 1, 2022), flow("ifrs-full:DividendsPaid", 2, 2022),
                 flow("ifrs-full:NetEarnedPremium", 3, 2021))
    new = report(2023, flow(filed.REVENUE, 4, 2022), fact("ifrs-full:Equity", 5, date(2021, 12, 31)))
    assert sorted(f.value for f in filed.clean([old, new])) == [2, 3, 4]


def balance(liabilities):
    return [fact("ifrs-full:EquityAndLiabilities", 26_000 * M), fact("ifrs-full:Equity", 4_000 * M),
            fact("ifrs-full:Liabilities", liabilities)]


def test_liabilities_that_do_not_fit_the_balance_are_dropped():
    assert len(filed.fit_liabilities(balance(22_000 * M))) == 3
    assert len(filed.fit_liabilities(balance(22_000 * M + M))) == 3  # one unit of rounding
    assert [f.concept for f in filed.fit_liabilities(balance(4_469 * M))] == [
        "ifrs-full:EquityAndLiabilities", "ifrs-full:Equity"]


def test_two_different_values_are_a_conflict_and_the_newest_filing_wins():
    facts = [flow(filed.REVENUE, 10, 2025, accession="a"), flow(filed.REVENUE, 11, 2025, accession="a"),
             fact(filed.LIABILITIES, 7, accession="a"),
             fact(filed.LIABILITIES, 8, accession="b", filed_on=date(2026, 4, 1)),
             fact(filed.ASSETS, 1, start=date(2025, 1, 1)),  # a duration is not a balance
             fact(filed.REVENUE, 9)]  # a balance is not a flow
    assert filed.tagged(facts, "EUR") == {"2025": {filed.REVENUE: None, filed.LIABILITIES: "8"}}


@pytest.mark.parametrize("result, expected", [
    (D(100), (D(80), True)),      # revenue - expenses: before reinsurance, the loss of it is added
    (D(80), (D(80), False)),      # revenue - expenses + reinsurance: it is in already
    (D(103), (D(83), True)),      # within one unit of rounding per term
    (D(90), None)])
def test_the_identity_says_whether_the_result_is_before_reinsurance(result, expected):
    found = filed.underwriting(D(1000) * M, D(900) * M, result * M, D(-20) * M)
    assert found == (None if expected is None else (expected[0] * M, expected[1]))


def test_the_three_definitions_and_which_of_them_the_printed_figure_fits():
    formulas = filed.combined_formulas(D(7945), D(40356), D(1230), D(-775))
    assert filed.reproduces(D("0.803"), "80,3", formulas) == [filed.COSTS]
    assert filed.reproduces(D("0.797"), "79.7 %", formulas) == [filed.NET]
    assert filed.reproduces(D("0.95"), "95", formulas) == []
    assert set(filed.combined_formulas(D(1), D(10), None, None)) == {filed.COSTS}


def test_tryg_the_reading_trap():
    """Tryg has no ESEF report: a trap for the formulas, typed by hand from its 2025 report (spec of
    insurers, «Acceptance»). Its base is a figure of its own; without it, net on both sides fits too, with
    the wrong definition."""
    revenue, expenses, result, reinsurance = D(41515), D(32795), D(7945), D(455 - 1230)
    underwriting, before = filed.underwriting(revenue, expenses, result, reinsurance)
    assert (underwriting, before) == (7945, False)  # reinsurance is not subtracted twice
    assert f"{underwriting / revenue * 100:.2f}" == "19.14"
    assert f"{(underwriting - 578) / revenue * 100:.2f}" == "17.75"
    ceded, printed = D(1230), D("0.803")
    with_base = filed.combined_formulas(underwriting, D(40356), ceded, reinsurance)
    assert filed.reproduces(printed, "80.3", with_base) == [filed.COSTS]
    without = filed.combined_formulas(underwriting, revenue, ceded, reinsurance)
    assert filed.reproduces(printed, "80.3", without) == [filed.NET]
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_filed.py` — expected: an error at collection, `valor.insurer` does not exist

- [ ] **Step 3: implement**

Create `src/valor/insurer.py`:

```python
"""What an insurer needs from its filings that the chart does not hold (spec of insurers, B and F).

Nothing here is asked for any other company: an ordinary company reads as it did, byte for byte."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal

from valor.esef.report import EsefReport, fiscal_year_label
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

FIRST_IFRS17_FILING = 2023  # a filing of an earlier fiscal year is on IFRS 4
FIRST_COMPARABLE_YEAR = 2022  # the first year the new standard gives (spec F)

REVENUE = "ifrs-full:InsuranceRevenue"
EXPENSES = "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued"
RESULT = "ifrs-full:InsuranceServiceResult"
REINSURANCE = "ifrs-full:IncomeExpensesFromReinsuranceContractsHeldOtherThanFinanceIncomeExpenses"
LIABILITIES = "ifrs-full:InsuranceContractsThatAreLiabilities"
ISSUED_LIABILITIES = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"
ASSETS = "ifrs-full:InsuranceContractsThatAreAssets"
ISSUED_ASSETS = "ifrs-full:InsuranceContractsIssuedThatAreAssets"
REINSURANCE_ASSETS = "ifrs-full:ReinsuranceContractsHeldThatAreAssets"
HELD_FOR_SALE = "ifrs-full:LiabilitiesIncludedInDisposalGroupsClassifiedAsHeldForSale"
# what is in there is not on the balance lines: the intangibles of a business for sale are not subtracted
ASSETS_HELD_FOR_SALE = "ifrs-full:NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSale"
OLD_PREMIUMS = "ifrs-full:NetEarnedPremium"
OLD_PROVISIONS = "ifrs-full:LiabilitiesArisingFromInsuranceContracts"
FLOWS = (REVENUE, EXPENSES, RESULT, REINSURANCE, OLD_PREMIUMS)
INSTANTS = (LIABILITIES, ISSUED_LIABILITIES, ASSETS, ISSUED_ASSETS, REINSURANCE_ASSETS, HELD_FOR_SALE,
            ASSETS_HELD_FOR_SALE, OLD_PROVISIONS)
# The lines that do not break with IFRS 17: an old filing still gives them for 2022 (spec F).
UNBROKEN = ("ifrs-full:DividendsPaid", "ifrs-full:DividendsPaidClassifiedAsFinancingActivities",
            "ifrs-full:DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities")


def clean(reports: Sequence[EsefReport]) -> list[RawFact]:
    """The facts of the reports (oldest first) with the two rules of the spec, F: nothing an IFRS 4 filing
    says of 2022 or later stays but the lines that do not break, and nothing an IFRS 17 filing says of
    2021 or earlier (its balances of 1 January 2022) is read as a figure of 2021."""
    out: list[RawFact] = []
    for report in reports:
        old = report.fiscal_year < FIRST_IFRS17_FILING
        for f in report.facts:
            comparable = fiscal_year_label(f.end) >= FIRST_COMPARABLE_YEAR
            if comparable != old or (old and f.concept in UNBROKEN):
                out.append(f)
    return out


def rounding_unit(values: Iterable[Decimal]) -> Decimal:
    """The unit the filing rounds to, read from the figures: the finest power of ten any of them needs,
    a million at most. A raw fact keeps no ``decimals``."""
    places = [6]
    places += [v.normalize().as_tuple().exponent for v in values if v]
    return Decimal(10) ** max(0, min(places))


def fit_liabilities(facts: Sequence[RawFact]) -> list[RawFact]:
    """``Liabilities`` left out where it is not equity and liabilities less equity: Alm. Brand tags under it
    what it prints as "Payables" (4,469 of 22,032). ``derive`` then reads the total by the identity."""
    balance: dict[tuple, dict[str, Decimal]] = {}
    for f in facts:
        if f.start is None and f.concept in ("ifrs-full:EquityAndLiabilities", "ifrs-full:Equity",
                                             "ifrs-full:Liabilities"):
            balance.setdefault((f.accession, f.end, f.unit), {})[f.concept.split(":")[1]] = f.value
    wrong = set()
    for key, found in balance.items():
        if len(found) == 3:
            gap = found["EquityAndLiabilities"] - found["Equity"] - found["Liabilities"]
            if abs(gap) > 3 * rounding_unit(found.values()):
                wrong.add(key)
    return [f for f in facts if not (f.concept == "ifrs-full:Liabilities"
                                     and (f.accession, f.end, f.unit) in wrong)]


def tagged(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str | None]]:
    """Fiscal year -> {concept: value}: the latest close of the year and, at the same date, the newest
    filing. ``None`` where that filing gives two different values: a figure in conflict is absent."""
    found: dict[tuple[str, str], dict[tuple, set[Decimal]]] = {}
    for f in facts:
        flow = f.concept in FLOWS and is_annual_duration(f.start, f.end)
        if f.unit != currency or not (flow or (f.concept in INSTANTS and f.start is None)):
            continue
        key = (str(fiscal_year_label(f.end)), f.concept)
        found.setdefault(key, {}).setdefault((f.end, f.filed, f.accession), set()).add(f.value)
    out: dict[str, dict[str, str | None]] = {}
    for (year, concept), filings in sorted(found.items()):
        values = filings[max(filings)]
        out.setdefault(year, {})[concept] = str(next(iter(values))) if len(values) == 1 else None
    return out


def underwriting(revenue: Decimal, expenses: Decimal, result: Decimal,
                 reinsurance: Decimal) -> tuple[Decimal, bool] | None:
    """(the underwriting result after reinsurance, whether the printed service result is before it), or
    ``None`` when neither identity holds within one unit of rounding per term (spec B)."""
    tolerance = 4 * rounding_unit((revenue, expenses, result, reinsurance))
    before = abs(revenue - expenses - result)
    after = abs(revenue - expenses + reinsurance - result)
    if min(before, after) > tolerance:
        return None
    return (result + reinsurance, True) if before <= after else (result, False)


# The three definitions of a combined ratio the report tries (spec B, «Checks»).
NET, COSTS, GROSS = "neto en los dos lados", "reaseguro solo en los costes", "bruto"


def combined_formulas(t: Decimal, base: Decimal, expense: Decimal | None,
                      result: Decimal | None) -> dict[str, Decimal]:
    """The ratio each definition gives: ``t`` the underwriting result (less the non-attributable expenses
    when they are in), ``base`` the denominator, ``expense`` the premiums ceded, ``result`` the
    reinsurance result. A definition with a term missing is left out."""
    out = {COSTS: 1 - t / base}
    if expense is not None and base != expense:
        out[NET] = 1 - t / (base - expense)
    if result is not None:
        out[GROSS] = 1 - (t - result) / base
    return out


def reproduces(ratio: Decimal, printed: str, formulas: dict[str, Decimal]) -> list[str]:
    """The definitions that give ``ratio`` within half a unit of the last digit printed (``printed`` is the
    percentage as typed)."""
    text = printed.strip().rstrip("%").strip().replace(",", ".")
    decimals = len(text.split(".")[1]) if "." in text else 0
    half = Decimal(5) / Decimal(10) ** (decimals + 3)
    return [name for name, value in formulas.items() if abs(value - ratio) <= half]
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_filed.py && .venv/bin/ruff check src tests` — expected: `9 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows**, appended to `tools/mutations.toml`; then `.venv/bin/python tools/mutate.py --task ins-1`, every row killed.

```toml
[[mutation]]
task = "ins-1"
file = "src/valor/insurer.py"
old = "if comparable != old or (old and f.concept in UNBROKEN):"
new = "if True:"
tests = ["tests/test_insurer_filed.py"]
note = "each filing only for the years of its own standard (F)"

[[mutation]]
task = "ins-1"
file = "src/valor/insurer.py"
old = "if abs(gap) > 3 * rounding_unit(found.values()):"
new = "if False:"
tests = ["tests/test_insurer_filed.py"]
note = "a Liabilities tag that does not add up is not the total (B)"

[[mutation]]
task = "ins-1"
file = "src/valor/insurer.py"
old = "if len(values) == 1 else None"
new = "if values else None"
tests = ["tests/test_insurer_filed.py"]
note = "a figure in conflict is absent"

[[mutation]]
task = "ins-1"
file = "src/valor/insurer.py"
old = "if min(before, after) > tolerance:"
new = "if False:"
tests = ["tests/test_insurer_filed.py"]
note = "the service result is read only when the identity proves it (B)"

[[mutation]]
task = "ins-1"
file = "src/valor/insurer.py"
old = "half = Decimal(5) / Decimal(10) ** (decimals + 3)"
new = "half = Decimal(5) / Decimal(10) ** (decimals + 1)"
tests = ["tests/test_insurer_filed.py"]
note = "a formula reproduces within the printed rounding only (B)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/insurer.py tests/test_insurer_filed.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: what an insurer needs from its filings"
```

## Task 2: An insurer can be asked as one at fetch

**Cloud session:** yes.

**Base:** see «The base of Tasks 2, 3, 5 and 6» above. The diffs below were taken from a trial copy of that base.

**Files**

- Modify: `src/valor/calc.py`
- Modify: `src/valor/cli.py`
- Modify: `src/valor/esef/pipeline.py`
- Modify: `src/valor/kinds.py`
- Modify: `src/valor/realestate.py`
- Modify: `src/valor/reasons.py`
- Test: `tests/test_insurer_fetch.py` (new)
- Test: `tests/test_kind_cli.py`
- Test: `tests/test_kinds.py`

**Interfaces**

- Consumes: Task 1 as built (`valor.insurer`: `clean(reports)`, `fit_liabilities(facts)`, `tagged(facts, currency)`, one report per year; where this plan's text of Task 1 and its branch differ, the branch wins); `kinds.SPECS`, `kinds.pending`, `kinds.record_kind`, `realestate.kind_in`, `esef.scope.financial_kind`.
- Produces: `KindSpec.insurance: bool` (true for `insurer`); `KindError(code, message, **extra)`, `extra` reaching the JSON of the error; refusals `kind_refused` with `reason: insurer_with_bank`; `company.detail["insurance"]` (`filed.tagged`); `Grid(..., insurance=)` and `Grid.insurance: {int year: {concept: str | None}}`; reasons `insurer_with_bank`, `insurer_mixed`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_fetch.py`:

```python
"""``valor fetch --kind insurer`` and its neighbours (spec of insurers, A), on an invented filing."""

from __future__ import annotations

import pytest
from esef_support import LEI, fact, statements, year
from test_kind_cli import run
from test_realestate import register

from valor import insurer as filed
from valor import kinds
from valor.store import Store

M = 10**6


def insurance(fy=2025, *, liabilities=400):
    start, end = year(fy)
    return [fact(filed.REVENUE, 300 * M, end, start=start), fact(filed.EXPENSES, 270 * M, end, start=start),
            fact(filed.RESULT, 30 * M, end, start=start), fact(filed.REINSURANCE, -5 * M, end, start=start),
            fact(filed.LIABILITIES, liabilities * M, end)]


def filing(tmp_path, *extra):
    register(tmp_path, statements(2025, revenue=300, assets=1000, extra=[*insurance(), *extra]))
    return tmp_path


@pytest.fixture
def open_kinds(monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())


def detail(root):
    store = Store(root / "valor.sqlite")
    try:
        found = store.company(f"lei:{LEI}")
        return None if found is None else found.detail
    finally:
        store.close()


def fetch(capsys, root, kind=None):
    named = [] if kind is None else ["--kind", kind, "--kind-reason", "p. 12"]
    return run(capsys, root, "fetch", LEI, *named)


def test_an_insurer_nobody_named_is_still_out_of_scope(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path))
    assert (code, out["error"]) == (3, "out_of_scope"), out
    assert detail(tmp_path) is None


def test_a_named_insurer_is_kept_as_a_candidate_with_its_insurance_figures(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path), "insurer")
    assert code == 0, out
    found = detail(tmp_path)
    assert found["kind"]["candidate"] == {"kind": "insurer"}
    assert found["sector"]["financial"] is True
    assert found["insurance"]["2025"] == {
        filed.REVENUE: "300000000", filed.EXPENSES: "270000000", filed.RESULT: "30000000",
        filed.REINSURANCE: "-5000000", filed.LIABILITIES: "400000000"}
    code, out = fetch(capsys, tmp_path)  # fetched again without saying it: it is still the candidate
    assert code == 0, out


def test_a_bank_is_not_taken_as_an_insurer(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    root = filing(tmp_path, fact("ifrs-full:DepositsFromCustomers", 100 * M, end))
    code, out = fetch(capsys, root, "insurer")
    assert (code, out["error"], out["reason"]) == (1, "kind_refused", "insurer_with_bank"), out
    assert detail(root) is None


def test_an_ordinary_company_gets_no_insurance_key(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=100, assets=1000))
    code, out = fetch(capsys, tmp_path)
    assert code == 0, out
    assert "insurance" not in detail(tmp_path)
    assert "kind" not in detail(tmp_path)


def test_a_total_of_liabilities_that_does_not_add_up_is_read_by_the_identity(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    facts = [f for f in statements(2025, revenue=300, assets=1000, extra=insurance())
             if f["dimensions"]["concept"] != "ifrs-full:Liabilities"]
    payables = fact("ifrs-full:Liabilities", 44 * M, end)  # tagged under the name of the total
    register(tmp_path, [*facts, payables])
    code, out = fetch(capsys, tmp_path, "insurer")
    assert code == 0, out
    store = Store(tmp_path / "valor.sqlite")
    try:
        total = [f.value for f in store.facts(f"lei:{LEI}")
                 if (f.line_item, f.fiscal_year) == ("total_liabilities", 2025)]
    finally:
        store.close()
    assert total == [500 * M], total
```

Modify `tests/test_kind_cli.py`:

```diff
@@ -138,9 +138,10 @@ def test_a_bank_the_tags_show_is_kept_as_a_candidate_when_a_person_names_it_one(
     assert code == 0 and stored_kind(tmp_path)["candidate"] == {"kind": "bank"}, out
     code, out = run(capsys, tmp_path, "fetch", LEI)  # the answer kept lets it in again
     assert code == 0 and stored_kind(tmp_path)["candidate"] == {"kind": "bank"}, out
-    for options in (("--kind", "insurer", "--kind-reason", "r"), ("--kind", "auto")):
-        code, out = run(capsys, tmp_path, "fetch", LEI, *options)
-        assert code == 3 and out["error"] == "out_of_scope", out
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "insurer", "--kind-reason", "r")
+    assert code == 1 and (out["error"], out["reason"]) == ("kind_refused", "insurer_with_bank"), out
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "auto")
+    assert code == 3 and out["error"] == "out_of_scope", out
     assert stored_kind(tmp_path)["candidate"] == {"kind": "bank"}
 
 
```

Modify `tests/test_kinds.py`:

```diff
@@ -40,7 +40,7 @@ PROPERTY = {"plural_es": "empresas inmobiliarias", "plain": False, "tagged_debt"
             "by_pdf": False, "rule_out": kinds.PROPERTY_RULE_OUT,
             "groups": (("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
             "qualifiers": (), "pending_code": None, "takes_perimeter": False, "dividends_from_tag": True,
-            "intangibles_total": False}
+            "intangibles_total": False, "insurance": False}
 FINANCE = {"plain": False, "tagged_debt": False, "all_records": True, "diluted_shares": False,
            "restates": False, "property_signs": False, "interim_from_filings": False, "comparable": False,
            "has_parts": False, "by_pdf": False, "rule_out": None, "judgement_keys": (),
@@ -53,7 +53,7 @@ TABLE = {
         interim_from_filings=True, comparable=True, has_parts=True, by_pdf=True, rule_out=None,
         judgement_keys=(), groups=(("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
         qualifiers=(), pending_code=None, takes_perimeter=False, dividends_from_tag=True,
-        intangibles_total=False),
+        intangibles_total=False, insurance=False),
     "property_owner": kinds.KindSpec(
         id="property_owner", name_es="patrimonialista", **PROPERTY,
         judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
@@ -64,11 +64,12 @@ TABLE = {
         id="bank", name_es="banco", plural_es="bancos", block="bank", **FINANCE,
         groups=(("check_result", "resultado"), ("credit", "crédito"),
                 ("capital_funding", "capital y financiación")),
-        qualifiers=("perimeter",), pending_code="bank_check_pending", dividends_from_tag=False),
+        qualifiers=("perimeter",), pending_code="bank_check_pending", dividends_from_tag=False,
+        insurance=False),
     "insurer": kinds.KindSpec(
         id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer", **FINANCE,
         groups=(("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital")),
-        qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True),
+        qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, insurance=True),
 }
 
 
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_fetch.py tests/test_kind_cli.py` — expected: `4 failed, 44 passed`

- [ ] **Step 3: implement**

Modify `src/valor/calc.py`:

```diff
@@ -207,7 +207,8 @@ class Grid:
                  possible_adjustments: Mapping[str, Sequence[Mapping[str, str]]] | None = None,
                  kind: Kind | None = None, printed: Printed | None = None,
                  raw: Mapping[str, Mapping[str, str]] | None = None, conditions: Collection[str] = (),
-                 reports: Mapping[str, int] | None = None):
+                 reports: Mapping[str, int] | None = None,
+                 insurance: Mapping[str, Mapping[str, str | None]] | None = None):
         annual = [f for f in facts if Flag.INTERIM not in f.flags]
         self._facts: dict[tuple[str, int], Fact] = {}
         for f in annual:
@@ -221,6 +222,8 @@ class Grid:
         self._printed = {int(year): entries for year, entries in (printed or {}).items()}
         # ``company.detail["real_estate"]``: year -> concept -> figure, tags no chart line holds
         self.raw = {int(year): figures for year, figures in (raw or {}).items()}
+        # ``company.detail["insurance"]``: year -> concept -> figure; None: two figures that differ
+        self.insurance = {int(year): figures for year, figures in (insurance or {}).items()}
         # fiscal year -> the concepts of its filings no line reads whose name may be an adjustment (A1)
         self._possible = {int(year): [dict(e) for e in entries]
                           for year, entries in (possible_adjustments or {}).items()}
```

Modify `src/valor/cli.py`:

```diff
@@ -2612,8 +2612,8 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--isin", help="ESEF only, fetched by LEI: the ISIN of its share (checked in GLEIF)")
     s.add_argument("--ticker", help="ESEF only: the exchange ticker of its share, a name for the report")
     # no choices: the engine judges the three (``realestate.choose``), so that a wrong one has its own code
-    s.add_argument("--kind", help="ESEF only: general, property_owner, developer, holding (not ready) "
-                                  "or auto (back to the rule)")
+    s.add_argument("--kind", help="ESEF only: general, property_owner, developer, insurer, holding (not "
+                                  "ready) or auto (back to the rule)")
     s.add_argument("--also", help="ESEF only, with --kind: the second business (property_owner, developer "
                                   "or none)")
     s.add_argument("--kind-reason", help="ESEF only, with --kind: why (a judgement, kept by later fetches)")
@@ -3021,7 +3021,7 @@ def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None
     except NoAnnualReports as exc:
         return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets, tokens)
     except (ClientError, GleifError, KindError) as exc:  # filings.xbrl.org, GLEIF or --kind, by its code
-        return _fail(exc.code, str(exc), EXIT_ERROR, secrets, tokens)
+        return _fail(exc.code, str(exc), EXIT_ERROR, secrets, tokens, **getattr(exc, "extra", {}))
     except (*ERROR_CODES, pdf_text.TextError, pdf_fetch.PdfFetchError) as exc:
         return _fail(error_code(exc), str(exc), EXIT_ERROR, secrets, tokens)
     except Exception as exc:  # a fault of the program: one redacted line, a traceback on request
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -32,6 +32,7 @@ from functools import partial
 from pathlib import Path
 from typing import Any
 
+from valor import insurer as filed
 from valor import kinds, realestate, stakes
 from valor.adjustments import possible_adjustments
 from valor.basis import basis_coverage, detect_basis_events
@@ -211,6 +212,10 @@ def fetch_esef(store: Store, client: EsefClient, fetcher: CachedFetcher, docs_di
     asked = choice.kind if choice is not None else kinds.pending(stored.candidate if stored else None)
     financial = financial_kind(latest)
     if financial is not None and financial[0] != asked:
+        if asked in kinds.SPECS and kinds.SPECS[asked].insurance:  # the filing says bank: it does both
+            raise realestate.KindError(
+                "kind_refused", f"{name or lei} is a bank ({financial[1]}): a company that does both is not "
+                "analysed as an insurer", reason="insurer_with_bank")
         raise OutOfScope(f"{name or lei} is a financial company ({financial[0]}: {financial[1]}): banks "
                          "and insurers are out of scope in phase 1")
     found = realestate.resolve(realestate.kind_of(latest), choice, stored,
@@ -245,7 +250,11 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
     reports_read = [chosen[end].report for end in window]
     # decided from the plain facts: only a property company reads the restated balances
     restates = kinds.spec(kind.kind).restates
-    raw = restated.merged(reports_read) if restates else [f for r in reports_read for f in r.facts]
+    insurer = kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).insurance
+    if insurer:  # one basis per year, and a total of liabilities that adds up (spec of insurers, B and F)
+        raw = filed.fit_liabilities(filed.clean(reports_read))
+    else:
+        raw = restated.merged(reports_read) if restates else [f for r in reports_read for f in r.facts]
     evidence: dict[str, dict[str, Any]] = {}
     documents = 0
     combined: dict[str, tuple[set[tuple[str, int]], int]] = {}  # filing -> its combined years, phrases unread
@@ -361,7 +370,8 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
             "esef": {"register": "filings.xbrl.org", "reports": reports, "ignored": ignored,
                      "carve_out": carve_out_years},
             "sector": {"source": "the IFRS elements of the statements (data/financial_concepts.toml)",
-                       "financial": False},
+                       "financial": insurer},
+            **({"insurance": filed.tagged(raw, result.currency)} if insurer else {}),
             **({"sources": kept} if kept else {}),
             **({"kind": kind.as_dict()} if said else {}),
             **({"real_estate": restated.signs(reports_read, result.currency) if restates
```

Modify `src/valor/kinds.py`:

```diff
@@ -88,6 +88,9 @@ class KindSpec:
     takes_perimeter: bool = False  # the ``perimeter`` reading of ``valor basis-reading``
     dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing
     intangibles_total: bool = False  # the fetch keeps the tagged total of its intangibles
+    # its account is the insurance one: ``--kind`` passes the financial test of the fetch, which keeps the
+    # figures of that account; its analysis has the insurer block, and Graham asks it its own way
+    insurance: bool = False
 
 
 SPECS: dict[str, KindSpec] = {s.id: s for s in (
@@ -103,7 +106,8 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
              intangibles_total=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
-             pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True),
+             pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True,
+             insurance=True),
 )}
 
 
```

Modify `src/valor/realestate.py`:

```diff
@@ -70,11 +70,13 @@ class Choice:
 
 
 class KindError(Exception):
-    """An answer that cannot be taken: ``code`` is ``usage``, ``kind_refused`` or ``kind_not_ready``."""
+    """An answer that cannot be taken: ``code`` is ``usage``, ``kind_refused`` or ``kind_not_ready``.
+    ``extra`` goes to the error as it is: the ``reason`` of a refusal."""
 
-    def __init__(self, code: str, message: str):
+    def __init__(self, code: str, message: str, **extra: str):
         super().__init__(message)
         self.code = code
+        self.extra = extra
 
 
 def choose(kind: str | None, also: str | None, reason: str | None) -> Choice | None:
```

Modify `src/valor/reasons.py`:

```diff
@@ -375,6 +375,9 @@ FAMILIES: tuple[Family, ...] = (
     _gap("item_not_in_operating_result", "la partida no está en el resultado operativo: no se ha copiado su "
          "importe"),
     _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
+    # ---- an insurer (metrics/insurer.py)
+    _gap("insurer_with_bank", "un banco que además asegura no se analiza como aseguradora"),
+    _gap("insurer_mixed", "los pasivos por seguro no llegan a la mitad del pasivo: empresa mixta"),
     # ---- tangible book value and payout (metrics/equity.py)
     _gap("hybrid_capital_not_answered",
          "falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay",
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_fetch.py tests/test_kind_cli.py tests/test_kinds.py tests/test_realestate.py && .venv/bin/ruff check src tests` — expected: `198 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-2`)

```toml
[[mutation]]
task = "ins-2"
file = "src/valor/esef/pipeline.py"
old = "if asked in kinds.SPECS and kinds.SPECS[asked].insurance:"
new = "if False:"
tests = ["tests/test_insurer_fetch.py"]
note = "a bank asked as an insurer is insurer_with_bank (A)"

[[mutation]]
task = "ins-2"
file = "src/valor/esef/pipeline.py"
old = "raw = filed.fit_liabilities(filed.clean(reports_read))"
new = "raw = filed.clean(reports_read)"
tests = ["tests/test_insurer_fetch.py"]
note = "the total of liabilities of an insurer is checked (B)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/calc.py src/valor/cli.py src/valor/esef/pipeline.py src/valor/kinds.py src/valor/realestate.py src/valor/reasons.py tests/test_insurer_fetch.py tests/test_kind_cli.py tests/test_kinds.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: an insurer can be asked as one at fetch"
```

## Task 3: The printed measures of an insurer

**Cloud session:** yes.

**Base:** this task needs the base's Task 9 (the six figures that banks and insurers share: `MeasureDef.groups`, `printed.group_of`, `tests/test_printed_shared.py`), which is on `origin/claude/base-task-9`.

**Files**

- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `plugin/skills/value-analyst/references/printed-measures.md`
- Modify: `src/valor/breaks.py`
- Modify: `src/valor/data/printed_measures.toml`
- Modify: `src/valor/printed.py`
- Test: `tests/test_insurer_catalogue.py` (new)
- Test: `tests/test_printed.py`

**Interfaces**

- Consumes: the catalogue machinery of the base (`groups`, `absent`, `signed_parts`, `negative`, `qualifiers`, `as_of_close`, `_qualified`).
- Produces: the 26 ids of `INSURER_MEASURES` in `tests/test_insurer_catalogue.py`, by group `underwriting`, `reserves`, `capital`; `optional_qualifiers` of `loss_ratio` and `expense_ratio`; qualifiers `reinsurance`, `discounted`, `accounts`, `denominator`, `other_expenses`, `excludes`, `rates`, `reinsurers_part`, `perimeter`, `model`, `as_of`; in `breaks.PLANNED`, no name that the catalogue now holds; in the guide, when `reinsurance_result` is asked for.

The ids enter `tests/test_printed.py` before anything reads them, so they are listed in `READ_LATER`; Task 9a empties the set. `reinsurance_result` can be below zero and is typed with its sign (`--negative`); `reinsurance_expense` cannot, so premiums ceded never enter with a sign the page does not give.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_catalogue.py`:

```python
"""The printed measures of an insurer and their qualifiers (spec of insurers, B)."""

from __future__ import annotations

import pytest

from valor import breaks, printed
from valor.printed import catalogue

INSURER_MEASURES = {
    "underwriting": ["insurance_service_expenses", "insurance_service_result", "reinsurance_result",
                     "reinsurance_assets", "insurance_assets", "reinsurance_liabilities", "paa_liabilities",
                     "non_attributable_expenses", "insurance_finance_result", "combined_ratio",
                     "reinsurance_expense", "combined_ratio_base", "loss_ratio", "expense_ratio",
                     "gross_written_premiums"],
    "reserves": ["past_claims_estimate", "risk_adjustment_confidence", "risk_adjustment_service_change"],
    "capital": ["invested_assets", "investment_result", "solvency_ratio", "own_funds", "solvency_requirement",
                "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment", "valuation_adjustments"]}
ABSENT = {"reinsurance_result", "reinsurance_assets", "insurance_assets", "reinsurance_liabilities",
          "non_attributable_expenses", "reinsurance_expense", "past_claims_estimate",
          "risk_adjustment_service_change", "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment"}
SIGNED_PARTS = {"insurance_finance_result", "reinsurance_result", "past_claims_estimate",
                "risk_adjustment_service_change"}


@pytest.mark.parametrize("group", INSURER_MEASURES)
def test_each_group_of_an_insurer(group):
    assert [m for m, d in catalogue().items() if d.group == group] == INSURER_MEASURES[group]


def test_which_may_be_absent_and_which_take_parts_of_both_signs():
    mine = {m: catalogue()[m] for ids in INSURER_MEASURES.values() for m in ids}
    assert {m for m, d in mine.items() if d.absent} == ABSENT
    assert {m for m, d in mine.items() if d.signed_parts} == SIGNED_PARTS


def test_the_sign_of_the_reinsurance_is_read_on_the_page():
    assert catalogue()["reinsurance_result"].negative
    assert not catalogue()["reinsurance_expense"].negative  # premiums ceded: never typed below zero


def test_no_break_still_calls_a_measure_of_the_catalogue_planned():
    assert not set(breaks.PLANNED) & set(catalogue())


SOLVENCY = {"perimeter": "solo", "model": "standard", "as_of": "2025-12-31"}
COMBINED = {"reinsurance": "net", "discounted": "no", "accounts": "ifrs17", "denominator": "accounts",
            "other_expenses": "out"}


def qualified(measure, given, **options):
    return printed._qualified(catalogue()[measure], "insurer", given, **options)


@pytest.mark.parametrize("measure, given", [("combined_ratio", COMBINED), ("solvency_ratio", SOLVENCY),
                                            ("own_funds", SOLVENCY), ("solvency_requirement", SOLVENCY),
                                            ("insurance_finance_result", {"rates": "excluded"})])
def test_every_qualifier_of_a_figure_is_compulsory(measure, given):
    assert qualified(measure, given) == given
    for name in given:
        with pytest.raises(printed.PrintedMeasureError) as error:
            qualified(measure, {k: v for k, v in given.items() if k != name})
        assert error.value.code == "printed_measure_no_qualifier", name


def test_gross_past_claims_say_why_the_reinsurers_part_is_left_out():
    measure = "past_claims_estimate"
    gross = {"reinsurance": "gross", "reinsurers_part": "not_given"}
    assert qualified(measure, gross) == gross
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified(measure, {"reinsurance": "gross"})
    assert error.value.code == "printed_measure_no_qualifier"
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified(measure, {"reinsurance": "net", "reinsurers_part": "not_given"})
    assert error.value.code == "usage"


def test_an_absent_record_asks_for_no_qualifier():
    assert qualified("past_claims_estimate", {}, absent=True) == {}
    assert qualified("solvency_ratio_unadjusted", {}, absent=True) == {}


def test_a_solvency_figure_is_that_of_the_close_of_the_year_and_of_no_other_date():
    """Mapfre prints a ratio of September beside the one of December: only the close is taken."""
    assert {m for m, d in catalogue().items() if d.as_of_close} == {
        "solvency_ratio", "own_funds", "solvency_requirement", "solvency_ratio_unadjusted"}
```

Modify `tests/test_printed.py`:

```diff
@@ -140,23 +140,44 @@ GROUPS = {
                "share_repurchases"],
     "value": ["nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy",
               "development_inventory", "order_book", "insurance_liabilities", "hybrid_capital",
-              "shares_outstanding"]}
+              "shares_outstanding"],
+    "underwriting": ["insurance_service_expenses", "insurance_service_result", "reinsurance_result",
+                     "reinsurance_assets", "insurance_assets", "reinsurance_liabilities", "paa_liabilities",
+                     "non_attributable_expenses", "insurance_finance_result", "combined_ratio",
+                     "reinsurance_expense", "combined_ratio_base", "loss_ratio", "expense_ratio",
+                     "gross_written_premiums"],
+    "reserves": ["past_claims_estimate", "risk_adjustment_confidence", "risk_adjustment_service_change"],
+    "capital": ["invested_assets", "investment_result", "solvency_ratio", "own_funds", "solvency_requirement",
+                "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment", "valuation_adjustments"]}
 # read by the check that accepts a bank or an insurer, which the plan of each kind writes
-READ_LATER = {"insurance_liabilities"}
+READ_LATER = {
+    "accounts", "combined_ratio", "combined_ratio_base", "denominator", "discounted",
+    "expense_ratio", "gross_written_premiums", "insurance_assets", "insurance_finance_result",
+    "insurance_service_expenses", "insurance_service_result", "invested_assets",
+    "investment_result", "loss_ratio", "model", "non_attributable_expenses", "other_expenses",
+    "own_funds", "paa_liabilities", "past_claims_estimate", "rates", "reinsurance",
+    "reinsurance_assets", "reinsurance_expense", "reinsurance_liabilities", "reinsurance_result",
+    "reinsurers_part", "risk_adjustment_confidence", "risk_adjustment_service_change",
+    "scr_deferred_tax_adjustment", "solvency_ratio", "solvency_ratio_unadjusted",
+    "solvency_requirement", "valuation_adjustments", "insurance_liabilities"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
-           "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
+           "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo",
+           "combined_ratio"}
 # the terms that take the profit to the FFO (spec of 2026-12-27), besides the two of the operating result
 FFO_EFFECTS = ["impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments",
                "minority_adjustments", "hybrid_coupon", "trading_margin"]
 EFFECTS = {"fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains",
-           "development_one_off_sales", *FFO_EFFECTS}
-FRACTIONS = {"average_debt_cost", "ltv", "occupancy", "development_margin", "net_initial_yield"}
+           "development_one_off_sales", *FFO_EFFECTS,
+           "past_claims_estimate", "risk_adjustment_service_change"}
+FRACTIONS = {"average_debt_cost", "ltv", "occupancy", "development_margin", "net_initial_yield",
+             "combined_ratio", "loss_ratio", "expense_ratio", "risk_adjustment_confidence", "solvency_ratio",
+             "solvency_ratio_unadjusted"}
 
 
-def test_the_catalogue_is_the_39_measures_of_the_specs():
+def test_the_catalogue_is_the_65_measures_of_the_specs():
     found = catalogue()
-    assert len(found) == 39 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
+    assert len(found) == 65 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
     for group, ids in GROUPS.items():
         assert [m for m, d in found.items() if d.group == group] == ids
     assert {m for m, d in found.items() if d.needs_definition} == DEFINED
@@ -172,7 +193,8 @@ def test_the_catalogue_is_the_39_measures_of_the_specs():
 def test_every_measure_of_the_catalogue_is_read_by_the_code():
     src = Path(printed.__file__).parent
     readers = [src / "metrics" / "real_estate.py", src / "metrics" / "blocks.py", src / "metrics" / "ffo.py",
-               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py"]
+               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py",
+               src / "metrics" / "insurer.py"]
     code = "".join(p.read_text(encoding="utf-8") for p in readers if p.is_file())
     assert [m for m in catalogue() if m not in READ_LATER and f'"{m}"' not in code] == []
 
@@ -565,7 +587,8 @@ def margin(**changes):
 def test_the_measures_that_can_be_below_zero():
     assert {m.id for m in catalogue().values() if m.negative} == {
         "company_net_debt", "epra_earnings", "rent_result", "development_result", "development_margin",
-        "company_ffo"}
+        "company_ffo", "insurance_service_result", "reinsurance_result", "insurance_finance_result",
+        "investment_result", "valuation_adjustments"}
 
 
 @pytest.mark.parametrize("measure", FFO_EFFECTS)
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_catalogue.py tests/test_printed.py` — expected: `15 failed, 157 passed`

- [ ] **Step 3: implement**

`breaks.PLANNED`: take out every name that the catalogue now holds (the diff shows the result on the base as it is today; if the bank plan got there first, keep its removals too).

Modify `plugin/skills/value-analyst/contract.toml`. **Add the entries to each list as it is in your tree; never replace the line** with another copy of it (the bank plan and the FFO and sum-of-the-parts work add to the same lines):

- `[vocabulary]` `financials`: add to the list (create it if it is not there) `"insurance_liabilities"`, `"hybrid_capital"`, `"hybrid_coupon"`, `"shares_outstanding"`, `"dividends_paid"`, `"share_repurchases"`, `"dividends_paid_differ_from_tag"`, `"treasury"`, `"absent"`, `"gross"`, `"insurance_service_expenses"`, `"insurance_service_result"`, `"reinsurance_result"`, `"reinsurance_assets"`, `"insurance_assets"`, `"reinsurance_liabilities"`, `"paa_liabilities"`, `"non_attributable_expenses"`, `"insurance_finance_result"`, `"combined_ratio"`, `"reinsurance_expense"`, `"combined_ratio_base"`, `"loss_ratio"`, `"expense_ratio"`, `"gross_written_premiums"`, `"past_claims_estimate"`, `"risk_adjustment_confidence"`, `"risk_adjustment_service_change"`, `"invested_assets"`, `"investment_result"`, `"solvency_ratio"`, `"own_funds"`, `"solvency_requirement"`, `"solvency_ratio_unadjusted"`, `"scr_deferred_tax_adjustment"`, `"valuation_adjustments"`, `"insurer_with_bank"`, `"insurer_mixed"`

Modify `plugin/skills/value-analyst/references/printed-measures.md`:

```diff
@@ -14,7 +14,8 @@ and marks them as printed.
 - A figure is typed without marks of thousands, with at most a decimal point, whatever the page does: «64.250»
   and «31,400» are refused as ambiguous: type `64250@41` or `31400@42` in a part, 31400 after `--value`. No
   sign is typed.
-- A percentage (`average_debt_cost`, `ltv`, `occupancy`, `development_margin`, `net_initial_yield`) is the number before the sign,
+- A percentage (`average_debt_cost`, `ltv`, `occupancy`, `development_margin`, `net_initial_yield`, `combined_ratio`,
+  `loss_ratio`, `expense_ratio`, `risk_adjustment_confidence`, `solvency_ratio`, `solvency_ratio_unadjusted`) is the number before the sign,
   3.15 for «3.15 %», and takes no `--scale`; `nav_per_share` takes none either.
 - `--negative` when the figure is a loss or a net cash (`company_net_debt`, `epra_earnings`, `rent_result`,
   `development_result`, `development_margin`, `company_ffo`).
@@ -186,6 +187,55 @@ that it adds is `--effect lowers`.
    `--reason` and in the note.
 5. **Not printed** is not estimated from other figures: it goes in «Lo que no sé».
 
+## Shared by banks and insurers
+
+A bank is not analysed yet. Banks and insurers record these with the same words:
+
+- `insurance_liabilities`, `hybrid_capital`, `hybrid_coupon` and `share_repurchases` take `--absent`, with `--page` and the
+  passage that shows there is none, one fiscal year at a time. A year not answered is a gap, never a zero.
+- `hybrid_capital`: the principal, at the close, of the perpetual instruments booked inside equity, every issue added.
+  One booked as a liability is `--absent` here.
+- `hybrid_coupon`: what was paid in the year on perpetual instruments and charged to equity and not to profit, every issue
+  added, as the page charges it. It counts also when the principal is a liability. Record it with `--effect raises` and its
+  amount; with none, `--absent`. A coupon recorded with `--effect lowers` leaves the PER and the payout as a gap.
+- `share_repurchases`: what was paid in the year under a programme whose stated purpose is to reduce capital or to return
+  cash to shareholders. Out: shares to deliver to staff, a liquidity contract, trading. Of a programme that mixes both,
+  record only the first part, and only if the split of what was paid is printed; if it is not, record nothing and say so
+  in the note. The name of a programme decides nothing.
+- `shares_outstanding`: the shares at the close less the treasury ones. Either the figure the report prints, or two parts, the
+  treasury one ending in `/treasury`, which is subtracted: `--part "901549@210:thousands" --part "2310@233:thousands/treasury"`.
+- `dividends_paid`: what was paid in cash to the ordinary shares in the year. With none paid, the value 0 and its passage.
+  When `valor printed-measure` answers `dividends_paid_differ_from_tag` in `checks`, the page and the
+  tagged accounts differ.
+
+## Insurers
+
+Only a non-life insurer under the premium allocation approach. A line of the accounts is recorded when no standard
+tag gives it or the tag holds only a part; the record replaces the tag and the report says both. What the report
+does not give is not recorded: it stays a gap.
+
+- Underwriting: `insurance_service_expenses`, `insurance_service_result`, `reinsurance_result`, `reinsurance_assets`,
+  `insurance_assets`, `reinsurance_liabilities`, `paa_liabilities`, `non_attributable_expenses`,
+  `reinsurance_expense`, `gross_written_premiums`.
+- `reinsurance_result`, when the service result is printed before reinsurance: record it with the sign of the page
+  (`--negative` when it lowers the result), even if the filing tags it. No identity holds its sign then, so the record
+  is the proof; without it the underwriting result is a gap that asks for the figure. Premiums ceded that a filing
+  gives below zero are answered the same way: `reinsurance_expense` is typed from the page, as a positive figure.
+- `insurance_finance_result`: `--rates excluded` when the figure is the interest alone, `--rates joined` when the
+  account joins it with the effect of a change of rates.
+- `combined_ratio`: `--reinsurance net|costs|gross|unknown`, `--discounted yes|no|unknown`,
+  `--accounts ifrs17|ifrs4|local`, `--denominator accounts|own|unknown`, `--other-expenses in|out|unknown`, and
+  `--excludes` with what it leaves out. `combined_ratio_base` only when it divides by a figure that is not in the
+  accounts; `loss_ratio` and `expense_ratio` are its two printed parts.
+- Claims of earlier years: `past_claims_estimate` with `--effect raises|lowers` and `--reinsurance net|gross`;
+  `gross` asks for `--reinsurers-part not_given|sign_unproved`. `risk_adjustment_service_change` with its effect.
+  `risk_adjustment_confidence` at each close. `--absent` only when the page shows there was none.
+- Investments: `invested_assets` at each close and `investment_result`.
+- Solvency: `solvency_ratio`, `own_funds`, `solvency_requirement` and `solvency_ratio_unadjusted`, each with
+  `--perimeter group|solo`, `--model standard|standard_usp|partial|internal` and `--as-of`, the close of the year.
+  `solvency_ratio_unadjusted --absent` when the company uses no transitional nor adjustment.
+  `scr_deferred_tax_adjustment` and `valuation_adjustments`.
+
 ## Using one
 
 - The note names it as the company's: «valor neto de los activos según la empresa», with its definition at the first mention.
```

Modify `src/valor/breaks.py`:

```diff
@@ -65,11 +65,8 @@ PLANNED = frozenset({
     "loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio", "coverage_printed", "cost_of_risk",
     "gross_income", "operating_costs", "efficiency", "risk_weighted_assets", "cet1_ratio_printed",
     "cet1_ratio", "rwa_density", "cet1_headroom", "net_interest_income", "insurance_revenue",
-    "insurance_service_expenses", "insurance_service_result", "reinsurance_result", "insurance_assets",
-    "reinsurance_assets", "reinsurance_liabilities", "float", "combined_ratio", "loss_ratio",
-    "expense_ratio", "past_claims_estimate", "underwriting_margin", "roe", "float_cost", "investment_yield",
-    "investment_result", "insurance_finance_result", "solvency_ratio", "solvency_ratio_unadjusted",
-    "solvency_requirement", "own_funds",
+    "float",
+    "underwriting_margin", "roe", "float_cost", "investment_yield",
     *_ON_EQUITY, *(line for line in _ON_PROFIT if line != "eps_basic")})
 # every name a cut may be asked about besides the chart lines and the printed measures
 NAMED = PER_SHARE_LINES | {line for table in BREAKS.values() for b in table for line in b.lines}
```

Modify `src/valor/data/printed_measures.toml`:

```diff
@@ -25,6 +25,62 @@ help = "what the figure leaves out, in one line"
 kind = "text"
 label_es = "excluye: {value}"
 
+[[qualifier]]
+id = "reinsurance"
+help = "net, costs, gross or unknown: how the reinsurance is in the figure"
+kind = "choice"
+label_es = "{value}"
+choices = { net = "neto de reaseguro en los dos lados", costs = "reaseguro solo en los costes", gross = "bruto de reaseguro", unknown = "reaseguro: no se sabe" }
+
+[[qualifier]]
+id = "discounted"
+help = "yes, no or unknown: whether the claims are discounted"
+kind = "choice"
+label_es = "{value}"
+choices = { yes = "con descuento", no = "sin descuento", unknown = "descuento: no se sabe" }
+
+[[qualifier]]
+id = "accounts"
+help = "ifrs17, ifrs4 or local: the accounts the figure is built on"
+kind = "choice"
+label_es = "{value}"
+choices = { ifrs17 = "cuentas NIIF 17", ifrs4 = "norma antigua (NIIF 4)", local = "norma local" }
+
+[[qualifier]]
+id = "denominator"
+help = "accounts, own or unknown: what the ratio is divided by"
+kind = "choice"
+label_es = "{value}"
+choices = { accounts = "dividido por los ingresos de las cuentas", own = "denominador propio", unknown = "denominador: no se sabe" }
+
+[[qualifier]]
+id = "other_expenses"
+help = "in, out or unknown: the costs outside the service result"
+kind = "choice"
+label_es = "{value}"
+choices = { in = "con los otros gastos", out = "sin los otros gastos", unknown = "otros gastos: no se sabe" }
+
+[[qualifier]]
+id = "reinsurers_part"
+help = "not_given or sign_unproved: why a figure is before reinsurance"
+kind = "choice"
+label_es = "{value}"
+choices = { not_given = "la empresa no da la parte del reaseguro", sign_unproved = "los signos de la tabla de reaseguro no se pueden comprobar" }
+
+[[qualifier]]
+id = "model"
+help = "standard, standard_usp, partial or internal: the model of the requirement"
+kind = "choice"
+label_es = "{value}"
+choices = { standard = "fórmula estándar", standard_usp = "fórmula estándar con parámetros propios", partial = "modelo interno parcial", internal = "modelo interno" }
+
+[[qualifier]]
+id = "rates"
+help = "excluded or joined: whether the line holds the effect of a change of rates"
+kind = "choice"
+label_es = "{value}"
+choices = { excluded = "solo intereses", joined = "intereses y cambios de tipos juntos" }
+
 [[measure]]
 id = "total_debt"
 label_es = "Deuda financiera total"
@@ -414,4 +470,307 @@ needs_definition = false
 effect = false
 absent = true
 read_by = "metric payout"
-scope = "paid in the year under a programme to reduce capital or return cash; not for staff, a liquidity contract or trading; of a mixed programme, only what was paid for those two ends, if the split is printed"
+scope = "paid under a programme to reduce capital or return cash; not for staff, liquidity or trading"
+
+[[measure]]
+id = "insurance_service_expenses"
+label_es = "Gastos del servicio de seguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+read_by = "metric underwriting_result"
+scope = "insurance service expenses of the contracts issued; typed as a positive figure when the account shows it as a cost"
+
+[[measure]]
+id = "insurance_service_result"
+label_es = "Resultado del servicio de seguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+negative = true
+read_by = "metric underwriting_result"
+scope = "as printed, before or after reinsurance: the identity of the four figures says which"
+
+[[measure]]
+id = "reinsurance_result"
+label_es = "Resultado del reaseguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+negative = true
+absent = true
+signed_parts = true
+read_by = "metric underwriting_result"
+scope = "income less expense of the reinsurance held, without its finance result; + raises the result of the insurer"
+
+[[measure]]
+id = "reinsurance_assets"
+label_es = "Activos por reaseguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric float"
+scope = "the whole balance sheet total of the reinsurance held that is an asset"
+
+[[measure]]
+id = "insurance_assets"
+label_es = "Activos por contratos de seguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric float"
+scope = "the whole balance sheet total of the insurance contracts that are assets"
+
+[[measure]]
+id = "reinsurance_liabilities"
+label_es = "Pasivos por reaseguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric float"
+scope = "the whole balance sheet total of the reinsurance held that is a liability"
+
+[[measure]]
+id = "paa_liabilities"
+label_es = "Pasivos por seguro medidos con el método de asignación de la prima"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+read_by = "the check of an insurer"
+scope = "of the insurance contract liabilities, those measured under the premium allocation approach, every portfolio added"
+
+[[measure]]
+id = "non_attributable_expenses"
+label_es = "Gastos de asegurar fuera del resultado del servicio"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric underwriting_margin_after_other"
+scope = "costs of insuring outside the service expenses, less the amortisation of bought customer relations; not the costs of the holding company"
+
+[[measure]]
+id = "insurance_finance_result"
+label_es = "Intereses de los pasivos por seguro en resultados"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+negative = true
+signed_parts = true
+qualifiers = ["rates"]
+read_by = "metric float_cost"
+scope = "in profit and loss, net of reinsurance; not the effect of a change of rates. Where the account joins both, the whole line, with rates joined"
+
+[[measure]]
+id = "combined_ratio"
+label_es = "Ratio combinado según la empresa"
+unit = "fraction"
+group = "underwriting"
+needs_definition = true
+effect = false
+maximum = 300
+qualifiers = ["reinsurance", "discounted", "accounts", "denominator", "other_expenses"]
+optional_qualifiers = ["excludes"]
+read_by = "first page row 6; the check against the three definitions"
+scope = "as printed, with its own definition"
+
+[[measure]]
+id = "reinsurance_expense"
+label_es = "Primas cedidas al reaseguro"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+absent = true
+read_by = "the check of the combined ratio"
+scope = "the cost of the reinsurance held in the year, as a positive figure"
+
+[[measure]]
+id = "combined_ratio_base"
+label_es = "Denominador del ratio combinado de la empresa"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+read_by = "the check of the combined ratio"
+scope = "only when the company divides by a figure that is not in its accounts"
+
+[[measure]]
+id = "loss_ratio"
+label_es = "Ratio de siniestralidad según la empresa"
+unit = "fraction"
+group = "underwriting"
+needs_definition = false
+effect = false
+maximum = 300
+read_by = "the table by year"
+scope = "the part of the printed combined ratio; both add up to it"
+optional_qualifiers = ["reinsurance", "discounted", "accounts", "denominator", "other_expenses"]
+
+[[measure]]
+id = "expense_ratio"
+label_es = "Ratio de gastos según la empresa"
+unit = "fraction"
+group = "underwriting"
+needs_definition = false
+effect = false
+read_by = "the table by year"
+scope = "the part of the printed combined ratio; both add up to it"
+optional_qualifiers = ["reinsurance", "discounted", "accounts", "denominator", "other_expenses"]
+
+[[measure]]
+id = "gross_written_premiums"
+label_es = "Primas devengadas brutas"
+unit = "money"
+group = "underwriting"
+needs_definition = false
+effect = false
+read_by = "metric written_premiums_growth"
+scope = "gross written premiums, before reinsurance"
+
+[[measure]]
+id = "past_claims_estimate"
+label_es = "Cambio de la estimación de siniestros de años anteriores"
+unit = "money"
+group = "reserves"
+needs_definition = false
+effect = true
+absent = true
+signed_parts = true
+qualifiers = ["reinsurance"]
+optional_qualifiers = ["reinsurers_part"]
+choices = { reinsurance = { net = "neto de reaseguro", gross = "antes de reaseguro" } }
+read_by = "metric past_claims_points"
+scope = "change of the estimate without the risk adjustment; its effect raises or lowers the result of the year; absent only when the page shows there was none, which counts as zero: a change the report does not give is not recorded"
+
+[[measure]]
+id = "risk_adjustment_confidence"
+label_es = "Nivel de confianza del ajuste por riesgo"
+unit = "fraction"
+group = "reserves"
+needs_definition = false
+effect = false
+read_by = "the sentence on the confidence level"
+scope = "IFRS 17 §119, at the close of each year"
+
+[[measure]]
+id = "risk_adjustment_service_change"
+label_es = "Cambio del ajuste por riesgo en el resultado"
+unit = "money"
+group = "reserves"
+needs_definition = false
+effect = true
+absent = true
+signed_parts = true
+read_by = "the table by year"
+scope = "the whole risk adjustment column within the insurance service expenses; absent only when the page shows there is none"
+
+[[measure]]
+id = "invested_assets"
+label_es = "Inversiones"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+read_by = "metric investment_yield"
+scope = "investments of the company; not receivables nor unit-linked; deposits only if the investment result has their interest"
+
+[[measure]]
+id = "investment_result"
+label_es = "Resultado de las inversiones"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+negative = true
+read_by = "metric investment_yield"
+scope = "before the interest on the insurance liabilities"
+
+[[measure]]
+id = "solvency_ratio"
+label_es = "Ratio de solvencia"
+unit = "fraction"
+group = "capital"
+needs_definition = false
+effect = false
+maximum = 1000
+qualifiers = ["perimeter", "model", "as_of"]
+solo = true
+as_of_close = true
+read_by = "first page row 10"
+scope = "eligible own funds over the solvency capital requirement, at the close of the year; solo is the listed company's own figure, never a subsidiary's"
+
+[[measure]]
+id = "own_funds"
+label_es = "Fondos propios admisibles de Solvencia II"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+qualifiers = ["perimeter", "model", "as_of"]
+solo = true
+as_of_close = true
+read_by = "metric solvency_without_deferred_tax"
+scope = "eligible own funds to cover the solvency capital requirement"
+
+[[measure]]
+id = "solvency_requirement"
+label_es = "Capital de solvencia obligatorio"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+qualifiers = ["perimeter", "model", "as_of"]
+solo = true
+as_of_close = true
+read_by = "metric solvency_without_deferred_tax"
+scope = "the SCR, not the minimum capital"
+
+[[measure]]
+id = "solvency_ratio_unadjusted"
+label_es = "Ratio de solvencia sin medidas transitorias ni de ajuste"
+unit = "fraction"
+group = "capital"
+needs_definition = false
+effect = false
+maximum = 1000
+absent = true
+qualifiers = ["perimeter", "model", "as_of"]
+solo = true
+as_of_close = true
+read_by = "the sentence on the measures"
+scope = "without transitionals, volatility or matching adjustment; absent when the company uses none of them"
+
+[[measure]]
+id = "scr_deferred_tax_adjustment"
+label_es = "Impuestos diferidos que restan del capital obligatorio"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric solvency_without_deferred_tax"
+scope = "what the deferred taxes take off the SCR, as a positive figure"
+
+[[measure]]
+id = "valuation_adjustments"
+label_es = "Plusvalías y minusvalías no llevadas a resultados dentro del patrimonio"
+unit = "money"
+group = "capital"
+needs_definition = false
+effect = false
+negative = true
+read_by = "the line under the first page"
+scope = "accumulated other comprehensive income of investments and insurance liabilities"
```

Modify `src/valor/printed.py`:

```diff
@@ -161,9 +161,24 @@ def _is_date(text: str) -> bool:
         return False
 
 
-def _qualified(definition: MeasureDef, kind: str, given: Mapping[str, str]) -> dict[str, str]:
-    """The qualifiers of a record, checked, in the order of the catalogue."""
-    needed = {*definition.qualifiers, *kind_spec(kind).qualifiers}
+def _check_reinsurers_part(given: Mapping[str, str]) -> None:
+    """A figure before reinsurance says why it is not after it; a net one has nothing to explain."""
+    basis, why = given.get("reinsurance"), given.get("reinsurers_part")
+    if basis == "gross" and why is None:
+        raise PrintedMeasureError("printed_measure_no_qualifier",
+                                  "past_claims_estimate needs --reinsurers-part not_given|sign_unproved "
+                                  "with --reinsurance gross")
+    if basis == "net" and why is not None:
+        raise _usage("--reinsurers-part goes with --reinsurance gross")
+
+
+def _qualified(definition: MeasureDef, kind: str, given: Mapping[str, str], *,
+               absent: bool = False) -> dict[str, str]:
+    """The qualifiers of a record, checked, in the order of the catalogue. A record that says there is no
+    figure needs none: there is nothing to qualify."""
+    needed = set() if absent else {*definition.qualifiers, *kind_spec(kind).qualifiers}
+    if definition.id == "past_claims_estimate" and not absent:
+        _check_reinsurers_part(given)
     if stray := sorted(given.keys() - needed - set(definition.optional_qualifiers)):
         raise _usage(f"{qualifier_defs()[stray[0]].option} is not of {definition.id}")
     out = {}
@@ -600,7 +615,7 @@ def add_printed_measure(
             raise _usage("--at-most is of total_leases, with --page and --scale, in place of --value")
         value = at_most
 
-    said = _qualified(found, kind, qualifiers or {})
+    said = _qualified(found, kind, qualifiers or {}, absent=effect == "absent")
 
     # the figure and its pages
     scaled = found.unit in ("money", "shares")
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_catalogue.py tests/test_printed.py tests/test_printed_shared.py tests/test_printed_qualifiers.py tests/test_chart_closure.py tests/test_skill_real_estate.py && .venv/bin/ruff check src tests` — expected: `240 passed, 1 warning`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-3`)

```toml
[[mutation]]
task = "ins-3"
file = "src/valor/printed.py"
old = "if basis == \"gross\" and why is None:"
new = "if False:"
tests = ["tests/test_insurer_catalogue.py"]
note = "a gross figure of past claims says why it is not net (B)"

[[mutation]]
task = "ins-3"
file = "src/valor/printed.py"
old = "needed = set() if absent else {*definition.qualifiers, *kind_spec(kind).qualifiers}"
new = "needed = {*definition.qualifiers, *kind_spec(kind).qualifiers}"
tests = ["tests/test_insurer_catalogue.py"]
note = "a record that says there is no figure needs no qualifier"
```

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml plugin/skills/value-analyst/references/printed-measures.md src/valor/breaks.py src/valor/data/printed_measures.toml src/valor/printed.py tests/test_insurer_catalogue.py tests/test_printed.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the printed measures of an insurer"
```

## Task 4: An insurer is not imported from a PDF

**Cloud session:** yes.

**As built:** `origin/claude/insurers-task-4` (`b29e391`): the refusal also covers split statements, more labels, rechecks and fetches, and is lifted with `--kind general` and its reason. Where this text and the branch differ, the branch wins.

**Files**

- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `src/valor/pdf/importer.py`
- Test: `tests/test_insurer_by_pdf.py` (new)

**Interfaces**

- Consumes: `realestate.kind_in`, `kinds.spec`, `kinds.pending`, `pdf.importer`'s text layer and `ReportHeader.statements`.
- Produces: the error `financial_company_not_by_pdf` (in `commands.pdf-import.errors` of the contract). The labels in German, French and Spanish are not checked against a real report of each language: Coface's French one is in the list; add a label when a report shows another.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_by_pdf.py`:

```python
"""An insurer is never analysed from a PDF (spec of insurers, A): the labels of its statements stop it."""

from __future__ import annotations

from dataclasses import asdict

import pytest
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, Page, acme_statements
from test_pdf_cli import ISIN, imported, labels, report, run, store_of  # noqa: F401 - labels is a fixture

from valor.pdf import importer
from valor.realestate import Kind
from valor.store import Company

YEAR = 2024


def pages(*, on: int, label: str):
    """Acme's report with one more row, ``label``, on the PDF page ``on`` (1 is the cover)."""
    out = [Page("Acme Holdings annual report", (), years=None,
                note=label if on == 1 else "Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in acme_statements(YEAR)[statement])
        if pdf_page == on:
            rows = (*rows, (label, 100, 90))
        out.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(YEAR, YEAR - 1)))
    return out


@pytest.mark.parametrize("on, label", [(3, "Insurance contract liabilities"),
                                       (2, "Insurance service result"),
                                       (3, "Pasivos por contratos de seguro")])
def test_a_statement_with_the_label_of_an_insurer_is_refused(capsys, tmp_path, on, label):
    candidates = report(tmp_path, YEAR, pages=pages(on=on, label=label))
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(candidates))
    assert (code, out["error"]) == (1, "financial_company_not_by_pdf"), out
    store = store_of(tmp_path)
    try:
        assert store.company(ISIN) is None  # nothing was written
    finally:
        store.close()


def test_the_label_outside_the_statements_stops_nothing(capsys, tmp_path):
    imported(capsys, tmp_path, YEAR, pages=pages(on=1, label="Insurance contract liabilities"))


@pytest.mark.parametrize("kind", [Kind("insurer", None, None, {}, None),
                                  Kind("general", None, {"kind": "bank"}, {}, None)],
                         ids=["insurer", "candidate"])
def test_a_stored_company_of_a_financial_kind_is_refused(kind):
    company = Company("lei:x", "Banco", detail={"kind": asdict(kind)})
    with pytest.raises(importer.PdfImportError) as error:
        importer._refuse_financial_by_pdf(company, None, None)
    assert error.value.code == "financial_company_not_by_pdf"
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_by_pdf.py` — expected: `5 failed, 1 passed`

- [ ] **Step 3: implement**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -189,7 +189,7 @@ modules = ["pdf/text.py"]
 [commands.pdf-import]
 reads = ["company_id", "report.report_id", "read", "quarantined", "unverified", "years", "quarantine", "label_not_mapped", "upgraded", "downgraded", "notes"]
 optional_reads = ["quarantine.cid", "quarantine.line_item", "quarantine.check", "quarantine.why", "label_not_mapped.cid", "label_not_mapped.label", "upgraded.line_item", "upgraded.fiscal_year", "downgraded.line_item", "downgraded.fiscal_year"]  # lists: empty until a report has one
-errors = ["candidates_format", "candidates_shape", "candidates_duplicate_id", "candidates_derived", "candidates_months", "candidates_year", "candidates_invalid", "pdf_hash_differs", "esef_not_fetched", "report_of_another_company", "pdf_unreadable", "page_out_of_range", "not_fetched", "ambiguous", "io"]
+errors = ["financial_company_not_by_pdf", "candidates_format", "candidates_shape", "candidates_duplicate_id", "candidates_derived", "candidates_months", "candidates_year", "candidates_invalid", "pdf_hash_differs", "esef_not_fetched", "report_of_another_company", "pdf_unreadable", "page_out_of_range", "not_fetched", "ambiguous", "io"]
 modules = ["pdf/importer.py", "pdf/candidates.py", "pdf/text.py"]
 
 [commands.pdf-recheck]
```

Modify `src/valor/pdf/importer.py`:

```diff
@@ -26,7 +26,7 @@ from datetime import date, datetime
 from pathlib import Path
 from typing import Any
 
-from valor import realestate, stakes
+from valor import kinds, realestate, stakes
 from valor.identifiers import is_isin
 from valor.model import Fact, Flag, Source, Status
 from valor.overrides import overrides_for
@@ -262,6 +262,34 @@ def _header_of(row: PdfReport) -> ReportHeader | None:
         return None  # assemble quarantines every candidate of a header that does not parse
 
 
+# spec of insurers, A: an insurer is analysed from its ESEF filing only. A short closed list of labels, lower
+# case and with single spaces; it is looked for on the pages of the statements, never on the notes.
+INSURER_LABELS = (
+    "pasivos por contratos de seguro", "resultado del servicio de seguro",
+    "insurance service result", "insurance contract liabilities", "insurance contracts liabilities",
+    "liabilities under insurance contracts",
+    "résultat des activités d'assurance", "passifs liés à des contrats d'assurance",
+    "versicherungstechnisches ergebnis", "verbindlichkeiten aus versicherungsverträgen")
+
+
+def _refuse_financial_by_pdf(company: Company, header: ReportHeader, source: Path) -> None:
+    """A bank or an insurer is not imported as a PDF: a stored company of a financial kind, or a report
+    whose statement pages carry the label of an insurer's account or balance sheet."""
+    kind = realestate.kind_in(company)
+    if kinds.spec(kind.kind).pending_code or kinds.pending(kind.candidate):  # only a financial kind has one
+        raise PdfImportError("financial_company_not_by_pdf",
+                             f"{company.company_id} is a bank or an insurer: its figures come from its "
+                             "ESEF filing, not from a PDF")
+    pages = _text_layer(source)[0].split("\f")
+    for number in sorted({s.pdf_page for s in header.statements.values()}):
+        page = pages[number - 1] if number <= len(pages) else ""
+        text = " ".join(page.lower().replace("\u2019", "'").split())
+        if found := next((label for label in INSURER_LABELS if label in text), None):
+            raise PdfImportError("financial_company_not_by_pdf",
+                                 f'PDF page {number} of the statements says "{found}": an insurer is '
+                                 "analysed from its ESEF filing only, never from a PDF")
+
+
 def _pages_of_the_pdf(pdf: Path, header: ReportHeader) -> None:
     """The pages the header cites besides its statements' (a scale note, a change of currency) must be
     pages of the PDF (final review, A5): a citation of no page vouches for nothing."""
@@ -471,6 +499,7 @@ def import_report(ctx, company_ref: str, cand: CandidateFile, *, no_esef: bool,
     if choice is not None and not new and (company.detail or {}).get("source") != Source.PDF.value:
         raise PdfImportError("usage", f"{company.company_id} was fetched: its kind is answered with "
                                       "`valor fetch <company> --kind ...`")
+    _refuse_financial_by_pdf(company, header, source)
     notes = []
     if not new:
         notes.append(f"the report goes to {company.company_id} ({company.name}), the stored company of "
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_by_pdf.py tests/test_pdf_cli.py && .venv/bin/ruff check src tests` — expected: all pass

- [ ] **Step 5: mutation rows** (`--task ins-4`)

```toml
[[mutation]]
task = "ins-4"
file = "src/valor/pdf/importer.py"
old = "    _refuse_financial_by_pdf(company, header, source)\n"
new = ""
tests = ["tests/test_insurer_by_pdf.py"]
note = "an insurer is never imported from a PDF (A)"

[[mutation]]
task = "ins-4"
file = "src/valor/pdf/importer.py"
old = "if kinds.spec(kind.kind).pending_code or kinds.pending(kind.candidate):"
new = "if False:"
tests = ["tests/test_insurer_by_pdf.py"]
note = "a stored financial company is refused whatever its pages say (A)"
```

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/pdf/importer.py tests/test_insurer_by_pdf.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: an insurer is not imported from a PDF"
```

## Task 5: The underwriting result and margin

**Cloud session:** yes.

**Files**

- Create: `src/valor/metrics/insurer.py`
- Modify: `src/valor/labels.py`
- Modify: `src/valor/reasons.py`
- Test: `tests/insurer_support.py` (new)
- Test: `tests/test_insurer_underwriting.py` (new)
- Test: `tests/test_reasons.py`

**Interfaces**

- Consumes: Tasks 1–3 (`filed.underwriting(revenue, expenses, result, reinsurance, proof=)` returns `None` when neither identity holds, `(None, True)` when the result is before reinsurance and nothing proves its sign, else `(figure after reinsurance, was it before)`; on `claude/insurers-task-1` since `200b0b8` `proof` also wins over `reinsurance`, which changes nothing here: `figure` already gives the record in place of the tag); `Grid.recorded`, `Grid.crossed`, `metrics.blocks.recorded`, `calc.calc`, `calc.div`, `calc.missing`.
- Produces (`valor.metrics.insurer`): `figure(g, line, y) -> Val` (record, else tag, else gap), `tag_differences(g, years)`, `underwriting_result`, `underwriting_margin`, `underwriting_margin_after_other`, `margin_span(g, years) -> {first, last, worst_year, margin, worst}`, `revenue_growth`, `written_growth`, `UNPROVED`, `UNSIGNED`; all the reason codes of an insurer, with their sentences; `labels.measure_labels_es()`, which `reasons.name_es` asks last, so that no gap names a measure by its id. `tests/insurer_support.py`: `grid(...)`, `company(...)`, `analysis(...)`, `record(...)`, `records(...)`, `facts(...)`, used by every later test.

`reasons.py` gets the whole family at once, so that later tasks do not touch it.

**The sign of the reinsurance.** Where the service result is printed before reinsurance and no other tag proves the sign (`R − E = S`), the engine asks for `reinsurance_result` copied from the page, with its sign and its quotation. That record is the proof and then the underwriting result is `S + C`. Without it there is no figure: the gap is `reinsurance_sign_unproved`, or `measure_not_recorded:reinsurance_result` when the filing gives no reinsurance at all. A tag never proves its own sign. A page that shows there is no reinsurance (`--absent`) leaves nothing to add.

- [ ] **Step 1: write the failing tests**

Create `tests/insurer_support.py`:

```python
"""An invented insurer of four years, in plain units: every expected figure is computed by hand beside the
test that asks for it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Any

from metric_support import facts_of
from realestate_support import entry, printed

from valor import insurer as filed
from valor.analysis import analyse
from valor.calc import Grid
from valor.fx import FxBook
from valor.realestate import Kind
from valor.store import Company, QuoteRow

INSURER = Kind("insurer", None, None, {}, None)
YEARS = [2022, 2023, 2024, 2025]
LINES = {"total_equity": [400, 450, 500, 550], "minorities_bs": [0, 0, 0, 0],
         "total_liabilities": [600, 700, 800, 900], "net_profit": [60, -10, 80, 90],
         "net_profit_attrib": [60, -10, 80, 90], "minorities_pl": [0, 0, 0, 0],
         "discontinued_ops": [0, 0, 0, 0]}
# revenue - expenses = result, so the result is before reinsurance: T = result - 20 = 80, -70, 100, 120
TAGS = {filed.REVENUE: [1000, 1100, 1200, 1300], filed.EXPENSES: [900, 1150, 1080, 1160],
        filed.RESULT: [80, -70, 100, 120], filed.REINSURANCE: [-20, -20, -20, -20],
        filed.LIABILITIES: [500, 600, 700, 800]}
CEDED = [50, 60, 70, 80]  # reinsurance assets, so the float is 450, 540, 630, 720
INTEREST = [-5, -5, -5, -5]
PAST = [(10, "raises"), (20, "lowers"), (30, "raises"), (40, "raises")]
SOLO = {"perimeter": "solo", "model": "standard"}


def record(measure: str, year: int, value: Any = None, *, effect: str | None = None,
           figure: str | None = None, **qualifiers: str) -> dict[str, Any]:
    out = entry(measure, year, value=value, effect=effect)
    if figure is not None:
        out["printed"] = [{"figure": figure, "page": 1, "scale": None}]
    if qualifiers:
        out["qualifiers"] = qualifiers
    return out


def records(*, without: Sequence[tuple[str, int]] = (), extra: Sequence[dict[str, Any]] = ()) -> list[dict]:
    out = []
    for i, y in enumerate(YEARS):
        solvency = {**SOLO, "as_of": f"{y}-12-31"}
        out += [record("reinsurance_assets", y, CEDED[i]),
                record("insurance_assets", y, effect="absent"),
                record("reinsurance_liabilities", y, effect="absent"),
                record("insurance_finance_result", y, INTEREST[i], rates="excluded"),
                record("past_claims_estimate", y, PAST[i][0], effect=PAST[i][1], reinsurance="gross",
                       reinsurers_part="not_given"),
                record("non_attributable_expenses", y, effect="absent"),
                record("hybrid_capital", y, effect="absent"), record("hybrid_coupon", y, effect="absent"),
                record("shares_outstanding", y, 101 if y == 2025 else 100),
                record("dividends_paid", y, [30, 0, 40, 45][i]),
                record("share_repurchases", y, effect="absent"),
                record("invested_assets", y, [1000, 1100, 1200, 1300][i]),
                record("investment_result", y, [30, 33, 36, 39][i]),
                record("solvency_ratio", y, Decimal("2"), figure="200", **solvency)]
    dropped = set(without)
    kept = {(e["measure"], e["fiscal_year"]): e for e in out
            if (e["measure"], e["fiscal_year"]) not in dropped}
    kept.update({(e["measure"], e["fiscal_year"]): e for e in extra})
    return list(kept.values())


def tags(changed: Mapping[str, Mapping[int, Any]] | None = None) -> dict[str, dict[str, str | None]]:
    """``detail.insurance``; ``changed``: concept -> {year: figure, None for two that differ, or "drop"}."""
    out = {str(y): {concept: str(series[i]) for concept, series in TAGS.items()} for i, y in enumerate(YEARS)}
    for concept, by_year in (changed or {}).items():
        for y, value in by_year.items():
            if value == "drop":
                out[str(y)].pop(concept, None)
            else:
                out[str(y)][concept] = None if value is None else str(value)
    return out


def facts(lines: Mapping[str, Any] | None = None):
    return facts_of({**LINES, **(lines or {})}, years=YEARS)


def grid(*, lines=None, entries=None, changed=None, events=()) -> Grid:
    return Grid(facts(lines), events, printed=printed(*(records() if entries is None else entries)),
                kind=INSURER, insurance=tags(changed))


def company(*, entries=None, changed=None) -> Company:
    detail = {"kind": asdict(INSURER), "insurance": tags(changed),
              "printed_measures": printed(*(records() if entries is None else entries))}
    return Company("t", "Aseguradora Ejemplo", ticker="EJE", currency="EUR", fetched_on="2026-12-22",
                   detail=detail)


def analysis(*, lines=None, entries=None, changed=None, price: str | None = None) -> dict[str, Any]:
    quote = None if price is None else QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal(price), "EUR",
                                                "2026-12-21", None, {"reason": None})
    return analyse(company(entries=entries, changed=changed), facts(lines), quote, FxBook({}),
                   today=date(2026, 12, 27))
```

Create `tests/test_insurer_underwriting.py`:

```python
"""The underwriting figures of an insurer (spec of insurers, B and C), by hand."""

from __future__ import annotations

from decimal import Decimal as D

from insurer_support import YEARS, grid, record, records

from valor import insurer as filed
from valor.metrics import insurer
from valor.reasons import name_es


def value(found):
    assert found.value is not None, found.reason
    return round(float(found.value), 4)


def test_the_result_the_margin_and_the_span_of_four_years():
    g = grid()
    assert [insurer.underwriting_result(g, y).value for y in YEARS] == [80, -70, 100, 120]
    assert [value(insurer.underwriting_margin(g, y)) for y in YEARS] == [0.08, -0.0636, 0.0833, 0.0923]
    span = insurer.margin_span(g, YEARS)
    assert (span["first"], span["last"], span["worst_year"]) == ("2022", "2025", "2023")
    assert D(span["margin"]["value"]) == D("0.05")  # 230 over 4600


def test_two_years_are_no_span_and_a_missing_year_is_no_mean_of_the_others():
    assert insurer.margin_span(grid(), [2024, 2025])["margin"]["reason"] == insurer.SPAN_SHORT
    g = grid(changed={filed.REINSURANCE: {2023: "drop"}})
    span = insurer.margin_span(g, YEARS)
    assert (span["margin"]["value"], span["margin"]["reason"], span["worst_year"]) == (
        None, "span_year_missing:2023", None)


def test_a_year_with_no_revenue_leaves_the_span_without_a_mean():
    span = insurer.margin_span(grid(changed={filed.REVENUE: {2024: 0}, filed.EXPENSES: {2024: -100},
                                             filed.RESULT: {2024: 100}}), YEARS)
    assert (span["margin"]["value"], span["margin"]["reason"]) == (None, "span_year_missing:2024")


def test_a_missing_or_conflicting_figure_is_never_a_zero():
    for changed in ({filed.EXPENSES: {2025: None}}, {filed.RESULT: {2025: 50}}):
        found = insurer.underwriting_result(grid(changed=changed), 2025)
        assert (found.value, found.reason) == (None, insurer.UNPROVED), changed
    found = insurer.underwriting_result(grid(changed={filed.REINSURANCE: {2025: None}}), 2025)
    assert (found.value, found.reason) == (None, insurer.TAG_CONFLICT)
    assert insurer.figure(grid(changed={filed.LIABILITIES: {2025: None}}), "insurance_liabilities",
                          2025).reason == insurer.TAG_CONFLICT


def test_a_result_already_after_reinsurance_is_not_reduced_twice():
    g = grid(changed={filed.RESULT: {2025: 120}})
    assert insurer.underwriting_result(g, 2025).value == 120


def test_a_result_before_reinsurance_counts_only_with_a_reinsurance_sign_somebody_read():
    before = {filed.RESULT: {2025: 140}}  # revenue less expenses: the reinsurance is not in it
    found = insurer.underwriting_result(grid(changed=before), 2025)
    assert (found.value, found.reason) == (None, insurer.UNSIGNED)
    entries = records(extra=[record("reinsurance_result", 2025, -20)])
    assert insurer.underwriting_result(grid(entries=entries, changed=before), 2025).value == 120


def test_with_no_reinsurance_at_all_the_gap_names_the_figure_to_copy():
    found = insurer.underwriting_result(grid(changed={filed.REINSURANCE: {2025: "drop"}}), 2025)
    assert (found.value, found.reason) == (None, "measure_not_recorded:reinsurance_result")


def test_a_year_the_page_shows_without_reinsurance_has_nothing_to_add():
    entries = records(extra=[record("reinsurance_result", 2025, effect="absent")])
    found = insurer.underwriting_result(grid(entries=entries, changed={filed.RESULT: {2025: 140}}), 2025)
    assert (found.value, found.reason) == (140, None)


def test_revenue_comes_from_its_tag_or_from_nowhere():
    g = grid(changed={filed.REVENUE: {2025: "drop"}},
             entries=records(extra=[record("gross_written_premiums", 2025, 1400)]))
    assert insurer.figure(g, "insurance_revenue", 2025).reason == insurer.NO_REVENUE
    assert insurer.underwriting_margin(g, 2025).value is None


def test_a_record_replaces_the_tag_and_the_difference_is_said():
    entries = records(extra=[record("insurance_service_expenses", 2025, 1200)])
    g = grid(entries=entries, changed={filed.RESULT: {2025: 80}})
    assert insurer.underwriting_result(g, 2025).value == 80
    assert insurer.tag_differences(g, [2025]) == [
        {"line": "insurance_service_expenses", "year": "2025", "tagged": "1160", "recorded": "1200"}]


def test_a_few_payables_are_not_the_insurance_liability():
    """Línea Directa tags under this name 2,752 thousand of payables to policyholders, where the liability is
    853.5 million; the total liabilities of this test are invented."""
    total = {"total_liabilities": [1_000_000_000] * 4}
    changed = {filed.LIABILITIES: {2025: "drop"}, filed.ISSUED_LIABILITIES: {2025: 2_752_000}}
    g = grid(lines=total, changed=changed)
    assert insurer.figure(g, "insurance_liabilities", 2025).value is None
    assert insurer.tag_differences(g, [2025]) == []
    whole = grid(lines=total, changed={**changed, filed.ISSUED_LIABILITIES: {2025: 853_500_000}})
    assert insurer.figure(whole, "insurance_liabilities", 2025).value == 853_500_000


def test_a_service_result_that_holds_the_investments_proves_nothing():
    """The label of p. 18 of Línea Directa covers insurance and investments: typed as the result of the
    service, no identity closes. The 41,785 of investments is invented."""
    revenue, expenses, reinsurance = D(1_076_705_000), D(985_120_000), D(-14_163_000)
    assert filed.underwriting(revenue, expenses, D(77_422_000 + 41_785_000), reinsurance) is None
    assert filed.underwriting(revenue, expenses, D(77_422_000), reinsurance) == (D(77_422_000), False)


def test_the_first_year_of_the_standard_has_no_growth_and_the_next_one_has():
    g = grid()
    assert insurer.revenue_growth(g, 2022).reason == "first_year_of_standard:2022"
    assert value(insurer.revenue_growth(g, 2023)) == 0.1


def test_the_margin_after_the_costs_outside_the_service_result():
    g = grid()
    assert insurer.underwriting_margin_after_other(g, 2025).reason == insurer.NO_OTHER
    entries = records(extra=[record("non_attributable_expenses", 2025, 16)])
    assert value(insurer.underwriting_margin_after_other(grid(entries=entries), 2025)) == 0.08  # 104 / 1300
    silent = records(without=[("non_attributable_expenses", 2025)])
    found = insurer.underwriting_margin_after_other(grid(entries=silent), 2025)
    assert found.value is None and "non_attributable_expenses" in found.reason


def test_a_merger_cuts_the_growth_and_the_mean_of_the_years_around_it():
    merger = [{"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}]
    g = grid(events=merger)
    assert insurer.revenue_growth(g, 2024).reason == "accounting_break_perimeter:2024"
    assert insurer.revenue_growth(g, 2025).value is not None
    found = insurer.margin_span(g, list(YEARS))
    assert found["margin"]["value"] is None and found["margin"]["reason"] == "accounting_break_perimeter:2024"
    assert found["worst_year"] is None
    assert insurer.margin_span(grid(), list(YEARS))["margin"]["value"] is not None


def test_a_measure_of_the_catalogue_is_named_in_spanish_wherever_a_gap_names_it():
    for measure in ("investment_result", "own_funds", "non_attributable_expenses", "insurance_finance_result",
                    "past_claims_estimate", "gross_written_premiums", "hybrid_capital"):
        assert name_es(measure) != measure and "_" not in name_es(measure), measure
```

Modify `tests/test_reasons.py`:

```diff
@@ -470,6 +470,37 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'first_year_of_standard': (
         'primer año de una norma contable nueva: no hay saldo de apertura comparable'
     ),
+    'underwriting_result_unproved': (
+        'no se puede probar el resultado técnico con las cuatro cifras de la cuenta de seguros'
+    ),
+    'reinsurance_sign_unproved': (
+        'el resultado del servicio viene antes de reaseguro y nada prueba el signo del reaseguro: falta el '
+        'resultado del reaseguro copiado de la página, con su signo'
+    ),
+    'non_attributable_absent': (
+        'la cuenta no tiene gastos de asegurar fuera del resultado del servicio'
+    ),
+    'finance_result_not_split_and_portfolio_moved': (
+        'la cuenta junta los intereses con los cambios de tipos, y además en el año entró o salió una cartera'
+    ),
+    'finance_result_not_split': (
+        'la cuenta junta los intereses de los pasivos con el efecto de los cambios de tipos'
+    ),
+    'portfolio_moved': (
+        'en el año entró o salió una cartera: el saldo medio no corresponde al resultado'
+    ),
+    'span_year_missing:': (
+        'falta el margen de alguno de los años: no se hace la media con los demás'
+    ),
+    'fewer_than_three_ifrs17_years': (
+        'hay menos de tres años con la norma nueva de seguros'
+    ),
+    'solvency_measures_not_used': (
+        'la empresa no usa medidas transitorias ni de ajuste: no hay un segundo ratio'
+    ),
+    'solvency_qualifiers_differ': (
+        'los fondos propios y el capital obligatorio no son del mismo perímetro, modelo o fecha'
+    ),
 }
 
 def test_the_family_sentence_of_every_family_with_a_cell_of_its_own_is_pinned():
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_underwriting.py` — expected: an error at collection, `valor.metrics.insurer` does not exist

- [ ] **Step 3: implement**

Create `src/valor/metrics/insurer.py`:

```python
"""A non-life insurer under the premium allocation approach (spec of insurers, B, C and D): the figures of its
insurance account, the float and what it costs, and the ratios on its equity.

A figure comes from the page (``valor printed-measure``) or, where one standard tag holds the whole line, from
the filing. What neither gives is a gap with its reason, never a zero; a zero is only what is recorded as
absent. No result of a year before 2022 is computed: the old standard is another account.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor import insurer as filed
from valor.calc import Grid, Val, calc, div, missing
from valor.metrics import blocks
from valor.model import Status

FIRST = filed.FIRST_COMPARABLE_YEAR
UNPROVED = "underwriting_result_unproved"
UNSIGNED = "reinsurance_sign_unproved"
NO_REVENUE = "insurance_revenue_not_tagged"
TAG_CONFLICT = "insurance_tag_conflict"
NO_OTHER = "non_attributable_absent"
NOT_SPLIT = "finance_result_not_split"
NOT_SPLIT_MOVED = "finance_result_not_split_and_portfolio_moved"
MOVED = "portfolio_moved"
FLOAT_NOT_POSITIVE = "float_not_positive"
SPAN_MISSING = "span_year_missing"
SPAN_SHORT = "fewer_than_three_ifrs17_years"
QUALIFIERS_DIFFER = "solvency_qualifiers_differ"
NOT_USED = "solvency_measures_not_used"
MIN_SPAN = 3
CYCLE_YEARS = 5
MINORITY_SHARE = Decimal("0.1")
UNDERWRITING_TERMS = ("insurance_revenue", "insurance_service_expenses", "insurance_service_result",
                      "reinsurance_result")
FLOAT_TERMS = ("insurance_liabilities", "insurance_assets", "reinsurance_assets", "reinsurance_liabilities")
ISSUED_FLOOR = Decimal("0.1")  # the tag of the contracts issued is the whole line only when it is this large
TAG_TOLERANCE = Decimal("0.005")

# line -> (the measure that records it, the standard tags that hold the whole of it, in order)
LINES: dict[str, tuple[str | None, tuple[str, ...]]] = {
    "insurance_revenue": (None, (filed.REVENUE,)),
    "insurance_service_expenses": ("insurance_service_expenses", (filed.EXPENSES,)),
    "insurance_service_result": ("insurance_service_result", (filed.RESULT,)),
    "reinsurance_result": ("reinsurance_result", (filed.REINSURANCE,)),
    "insurance_liabilities": ("insurance_liabilities", (filed.LIABILITIES, filed.ISSUED_LIABILITIES)),
    "insurance_assets": ("insurance_assets", (filed.ASSETS, filed.ISSUED_ASSETS)),
    "reinsurance_assets": ("reinsurance_assets", ()),  # its tag may hold only a part: never used alone
    "reinsurance_liabilities": ("reinsurance_liabilities", ()),
}
# the tag a recorded figure is compared with, where it is not one the line is read from
COMPARED = {"reinsurance_assets": (filed.REINSURANCE_ASSETS,)}


def _recorded(g: Grid, measure: str, y: int) -> Val:
    return blocks.recorded(g, measure, y, f"measure_not_recorded:{measure}")


def _tag(g: Grid, line: str, y: int, concept: str) -> Val | None:
    """The figure the filing tags under ``concept``, or None where it does not count as tagged."""
    found = g.insurance.get(y, {})
    if concept not in found:
        return None
    name = f"{line}@{y}"
    if found[concept] is None:
        return missing(name, TAG_CONFLICT, Status.CONFLICT)
    value = Decimal(found[concept])
    if line == "insurance_assets" and value == 0:  # a tagged zero is not a presence
        return None
    if concept == filed.ISSUED_LIABILITIES:
        total = g.v("total_liabilities", y).value
        if total is None or value < total * ISSUED_FLOOR:  # a few payables, not the liability
            return None
    return Val(name, value, Status.OFFICIAL, inputs=(name,))


def figure(g: Grid, line: str, y: int) -> Val:
    """One line of the insurance account: the record, or the tag."""
    measure, concepts = LINES[line]
    if measure is not None and g.recorded(measure, y) is not None:
        return replace(_recorded(g, measure, y), name=f"{line}@{y}")
    for concept in concepts:
        if (found := _tag(g, line, y, concept)) is not None:
            return found
    return missing(f"{line}@{y}", f"measure_not_recorded:{measure}" if measure else NO_REVENUE)


def tag_differences(g: Grid, years: list[int]) -> list[dict[str, Any]]:
    """Where a recorded figure replaces a tag that says another thing (spec B): the report says both."""
    out = []
    for line, (measure, concepts) in LINES.items():
        for y in years:
            if measure is None or g.recorded(measure, y) is None:
                continue
            recorded = figure(g, line, y).value
            for concept in COMPARED.get(line, concepts):
                found = _tag(g, line, y, concept)  # only a tag the line would have been read from
                if found is None or found.value is None or recorded is None:
                    continue
                if abs(recorded - found.value) > abs(found.value) * TAG_TOLERANCE:
                    out.append({"line": line, "year": str(y), "tagged": str(found.value),
                                "recorded": str(recorded)})
                break
    return out


def underwriting_result(g: Grid, y: int) -> Val:
    """The insurance service result after reinsurance, only where the four figures prove it (spec B).
    Where the service result is before reinsurance no identity holds the sign of the reinsurance: the engine
    asks for ``reinsurance_result`` copied from the page, with its sign and quotation, and that record is the
    proof. A gap says which figure is missing."""
    name = f"underwriting_result@{y}"
    terms = [figure(g, line, y) for line in UNDERWRITING_TERMS]
    if any(term.value is None for term in terms[:3]):
        return missing(name, UNPROVED)
    if terms[3].value is None:
        return missing(name, terms[3].reason)  # says which figure to copy
    read = terms[3].value if g.recorded("reinsurance_result", y) is not None else None
    found = filed.underwriting(*(term.value for term in terms), proof=read)
    if found is None:
        return missing(name, UNPROVED)
    value, before = found
    if value is None:
        return missing(name, UNSIGNED)
    return calc(name, lambda r, e, s, c: s + c if before else s, *terms)


def underwriting_margin(g: Grid, y: int) -> Val:
    return calc(f"underwriting_margin@{y}", lambda revenue, result: div(result, revenue, "insurance_revenue"),
                figure(g, "insurance_revenue", y), underwriting_result(g, y))


def underwriting_margin_after_other(g: Grid, y: int) -> Val:
    """The margin after the costs of insuring the account leaves outside the service result."""
    name = f"underwriting_margin_after_other@{y}"
    entry = g.recorded("non_attributable_expenses", y)
    if entry is not None and entry["effect"] == "absent":
        return missing(name, NO_OTHER)
    return calc(name, lambda revenue, result, other: div(result - other, revenue, "insurance_revenue"),
                figure(g, "insurance_revenue", y), underwriting_result(g, y),
                _recorded(g, "non_attributable_expenses", y))


def margin_span(g: Grid, years: list[int]) -> dict[str, Any]:
    """The margin of all the comparable years together, and the worst one. A year with no margin leaves the
    whole without one: an average over the good years only would be another figure."""
    name = "underwriting_margin_span"
    pairs = {y: (figure(g, "insurance_revenue", y), underwriting_result(g, y)) for y in years}
    margins = {y: underwriting_margin(g, y) for y in years}
    gaps = [y for y, margin in margins.items() if margin.value is None]  # a revenue of zero too
    empty = {"first": None, "last": None, "worst_year": None}
    if len(years) < MIN_SPAN:
        reason = SPAN_SHORT
    elif gaps:
        reason = f"{SPAN_MISSING}:{gaps[0]}"
    else:  # a mean of a window does not look at the breaks: asked here
        reason = g.crossed(years[0], years[-1], ("underwriting_margin",))
    if reason:
        gap = missing(name, reason).as_dict()
        return {**empty, "margin": gap, "worst": gap}

    def together(*v: Decimal) -> Decimal:  # revenue, result, revenue, result...
        return div(sum(v[1::2], Decimal(0)), sum(v[0::2], Decimal(0)), "insurance_revenue")

    margin = calc(name, together, *(val for pair in pairs.values() for val in pair))
    worst_year = min(margins, key=lambda y: margins[y].value)
    return {"first": str(years[0]), "last": str(years[-1]), "worst_year": str(worst_year),
            "margin": margin.as_dict(), "worst": margins[worst_year].as_dict()}


def revenue_growth(g: Grid, y: int) -> Val:
    return _growth(g, "insurance_revenue", y, lambda year: figure(g, "insurance_revenue", year))


def written_growth(g: Grid, y: int) -> Val:
    return _growth(g, "gross_written_premiums", y, lambda year: _recorded(g, "gross_written_premiums", year))


def _growth(g: Grid, line: str, y: int, series: Callable[[int], Val]) -> Val:
    name = f"{'written_premiums' if line == 'gross_written_premiums' else line}_growth@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    if reason := g.crossed(y - 1, y, (line,)):
        return missing(name, reason)
    return calc(name, lambda new, old: div(new, old, "previous_year") - 1, series(y), series(y - 1))
```

Modify `src/valor/labels.py`:

```diff
@@ -6,6 +6,8 @@ import functools
 import tomllib
 from importlib import resources
 
+from valor.kinds import PLAIN_GROUPS
+
 
 @functools.cache
 def labels_es() -> dict[str, str]:
@@ -15,6 +17,16 @@ def labels_es() -> dict[str, str]:
     return dict(data["labels"])
 
 
+@functools.cache
+def measure_labels_es() -> dict[str, str]:
+    """The catalogue's Spanish name of every measure only a financial company records, so that no screen
+    prints its id. The measures of the other companies print as they did."""
+    path = resources.files("valor.data").joinpath("printed_measures.toml")
+    plain = {key for key, _ in PLAIN_GROUPS}
+    return {m["id"]: m["label_es"] for m in tomllib.loads(path.read_text(encoding="utf-8"))["measure"]
+            if m["group"] not in plain or m.get("groups")}
+
+
 def label_es(line_item: str, label: str) -> str:
     """The Spanish label of a line of the chart; a line the table does not know keeps ``label``."""
     return labels_es().get(line_item, label)
```

Modify `src/valor/reasons.py`:

```diff
@@ -16,7 +16,7 @@ from decimal import ROUND_DOWN, Decimal
 from typing import Any
 
 from valor.kinds import BANK, INSURER, KIND_CHECKS, SPECS, pending
-from valor.labels import labels_es
+from valor.labels import labels_es, measure_labels_es
 from valor.marks import NO_VALUE
 
 UNTRANSLATED = "motivo del motor: `{code}`"
@@ -376,8 +376,33 @@ FAMILIES: tuple[Family, ...] = (
          "importe"),
     _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
     # ---- an insurer (metrics/insurer.py)
+    _gap("insurer_kind_rule", "no se muestra, por regla, en una aseguradora: no es falta de datos"),
+    _gap("underwriting_result_unproved", "no se puede probar el resultado técnico con las cuatro cifras de "
+         "la cuenta de seguros", "resultado técnico sin probar"),
+    _gap("reinsurance_sign_unproved", "el resultado del servicio viene antes de reaseguro y nada prueba "
+         "el signo del reaseguro: falta el resultado del reaseguro copiado de la página, con su signo",
+         "falta el resultado del reaseguro"),
+    _gap("insurance_revenue_not_tagged", "los ingresos por contratos de seguro no vienen etiquetados"),
+    _gap("insurance_tag_conflict", "dos etiquetas del informe dan cifras distintas: se toma como no leída"),
+    _gap("non_attributable_absent", "la cuenta no tiene gastos de asegurar fuera del resultado del servicio",
+         "sin esos gastos"),
+    _gap("finance_result_not_split_and_portfolio_moved", "la cuenta junta los intereses con los cambios de "
+         "tipos, y además en el año entró o salió una cartera", "intereses sin separar y cartera movida"),
+    _gap("finance_result_not_split", "la cuenta junta los intereses de los pasivos con el efecto de los "
+         "cambios de tipos", "intereses sin separar"),
+    _gap("portfolio_moved", "en el año entró o salió una cartera: el saldo medio no corresponde al resultado",
+         "cartera movida"),
+    _gap("float_not_positive", "el dinero de los asegurados no es positivo de media"),
+    _gap("span_year_missing:", "falta el margen de alguno de los años: no se hace la media con los demás",
+         "falta un año"),
+    _gap("fewer_than_three_ifrs17_years", "hay menos de tres años con la norma nueva de seguros",
+         "menos de tres años"),
     _gap("insurer_with_bank", "un banco que además asegura no se analiza como aseguradora"),
     _gap("insurer_mixed", "los pasivos por seguro no llegan a la mitad del pasivo: empresa mixta"),
+    _gap("solvency_measures_not_used", "la empresa no usa medidas transitorias ni de ajuste: no hay un "
+         "segundo ratio", "no usa esas medidas"),
+    _gap("solvency_qualifiers_differ", "los fondos propios y el capital obligatorio no son del mismo "
+         "perímetro, modelo o fecha", "perímetros distintos"),
     # ---- tangible book value and payout (metrics/equity.py)
     _gap("hybrid_capital_not_answered",
          "falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay",
@@ -527,6 +552,22 @@ JUDGEMENT_TEXT: tuple[tuple[str, str], ...] = tuple(
 # The Spanish name of a figure the engine derives (the lines of the chart are in ``labels_es``).
 DERIVED_NAMES_ES = {
     "intangibles": "Fondo de comercio e intangible",
+    "book_equity": "Patrimonio sin el capital híbrido", "book_per_share": "Valor contable por acción",
+    "book_growth_with_dividends": "Crecimiento del valor contable por acción con dividendos",
+    "combined_ratio": "Ratio combinado", "equity": "Patrimonio", "float": "Dinero de los asegurados",
+    "float_cost": "Coste del dinero de los asegurados", "insurance_revenue": "Ingresos por seguro",
+    "insurer_price_book": "Precio / valor contable", "insurer_roe": "Rentabilidad sobre el patrimonio",
+    "invested_assets": "Inversiones", "investment_yield": "Rentabilidad de las inversiones",
+    "past_claims_points": "Siniestros de años anteriores, en puntos", "previous_year": "El año anterior",
+    "revenue_to_equity": "Ingresos por seguro / patrimonio",
+    "shares_outstanding_growth": "Variación de las acciones en circulación",
+    "solvency_ratio_unadjusted": "Ratio de solvencia sin medidas",
+    "solvency_requirement": "Capital de solvencia obligatorio",
+    "solvency_without_deferred_tax": "Ratio de solvencia sin impuestos diferidos",
+    "underwriting_margin": "Margen técnico",
+    "underwriting_margin_after_other": "Margen técnico tras los otros gastos",
+    "underwriting_margin_span": "Margen técnico de los años comparables",
+    "underwriting_result": "Resultado técnico",
     "owners_equity": "Patrimonio de los propietarios", "tangible_equity": "Patrimonio tangible",
     "tbv_per_share": "Valor contable tangible por acción", "price_tbv": "Precio / valor contable tangible",
     "owners_profit_after_coupon": "Beneficio de la dominante menos el cupón",
@@ -672,7 +713,7 @@ def name_es(name: str) -> str:
         return f"{name_es(base[:-4])} en euros"
     if base.endswith("_prior"):
         return f"{name_es(base[:-6])} del periodo anterior"
-    found = labels_es().get(base) or DERIVED_NAMES_ES.get(base)
+    found = labels_es().get(base) or DERIVED_NAMES_ES.get(base) or measure_labels_es().get(base)
     if found and bracket and period.startswith("ltm]"):
         return f"{found} (últimos doce meses)"
     return found or base
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_underwriting.py tests/test_reasons.py && .venv/bin/ruff check src tests` — expected: `114 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-5`)

```toml
[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "if measure is not None and g.recorded(measure, y) is not None:"
new = "if False:"
tests = ["tests/test_insurer_underwriting.py"]
note = "a recorded line replaces the tag (B)"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "if total is None or value < total * ISSUED_FLOOR:"
new = "if total is None:"
tests = ["tests/test_insurer_underwriting.py"]
note = "a few payables are not the insurance liability (B)"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "if len(years) < MIN_SPAN:"
new = "if len(years) < 1:"
tests = ["tests/test_insurer_underwriting.py"]
note = "no mean margin from fewer than three years (C)"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "reason = g.crossed(years[0], years[-1], (\"underwriting_margin\",))"
new = "reason = None"
tests = ["tests/test_insurer_underwriting.py"]
note = "a window mean does not cross a break"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "if reason := g.crossed(y - 1, y, (line,)):"
new = "if reason := None:"
tests = ["tests/test_insurer_underwriting.py"]
note = "no growth across a merger"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "    value, before = found\n    if value is None:"
new = "    value, before = found\n    if False:"
tests = ["tests/test_insurer_underwriting.py"]
note = "no figure after reinsurance while nothing proves its sign (B)"

[[mutation]]
task = "ins-5"
file = "src/valor/metrics/insurer.py"
old = "read = terms[3].value if g.recorded(\"reinsurance_result\", y) is not None else None"
new = "read = terms[3].value"
tests = ["tests/test_insurer_underwriting.py"]
note = "a tag does not prove its own sign: the figure read on the page does"

[[mutation]]
task = "ins-5"
file = "src/valor/labels.py"
old = "if m[\"group\"] not in plain or m.get(\"groups\")}"
new = "if False}"
tests = ["tests/test_insurer_underwriting.py"]
note = "a measure is named in Spanish, never by its id"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/labels.py src/valor/metrics/insurer.py src/valor/reasons.py tests/insurer_support.py tests/test_insurer_underwriting.py tests/test_reasons.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the underwriting result and margin of an insurer"
```

## Task 6: The float, its cost, past claims and the yield

**Cloud session:** yes.

**Files**

- Modify: `src/valor/metrics/insurer.py`
- Test: `tests/test_insurer_float.py` (new)

**Interfaces**

- Consumes: Task 5; `Grid.average`, `Grid.events`, `breaks.PERIMETER`, `calc.NotMeaningful`.
- Produces: `float_(g, y)`, `portfolio_moved(g, y) -> bool`, `float_cost(g, y)`, `past_claims_points(g, y)`, `investment_yield(g, y)`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_float.py`:

```python
"""The money of the policyholders, what it costs, past claims and investments (spec of insurers, C)."""

from __future__ import annotations

from insurer_support import YEARS, grid, record, records
from metric_support import C

from valor import insurer as filed
from valor.metrics import insurer
from valor.model import Status


def values(fn, g, years=YEARS):
    return [round(float(found.value), 4) if found.value is not None else found.reason
            for found in (fn(g, y) for y in years)]


def test_the_float_and_what_it_cost():
    g = grid()
    assert values(insurer.float_, g) == [450, 540, 630, 720]
    # 75 over 495, then a profit of underwriting larger than the interest: a negative cost
    assert values(insurer.float_cost, g) == ["first_year_of_standard:2022", 0.1515, -0.1624, -0.1704]


def test_a_part_nobody_answered_is_a_gap_and_a_tagged_zero_is_no_answer():
    g = grid(entries=records(without=[("insurance_assets", 2025)]), changed={filed.ASSETS: {2025: 0}})
    found = insurer.float_(g, 2025)
    assert found.value is None and "insurance_assets" in found.reason
    no_reinsurance = grid(entries=records(without=[("reinsurance_assets", 2025)]),
                          changed={filed.REINSURANCE_ASSETS: {2025: 80}})
    assert insurer.float_(no_reinsurance, 2025).value is None  # its tag may hold only a part


def test_no_cost_when_rates_are_joined_or_a_portfolio_moved():
    joined = records(extra=[record("insurance_finance_result", 2025, -5, rates="joined")])
    assert insurer.float_cost(grid(entries=joined), 2025).reason == insurer.NOT_SPLIT
    conflict = C(None, status=Status.CONFLICT, reason="two_values")  # two filings, two values: not a zero
    for moved in ({"discontinued_ops": [0, 0, 0, 7]}, {"discontinued_ops": [0, 0, 0, conflict]}):
        assert insurer.float_cost(grid(lines=moved), 2025).reason == insurer.MOVED
        assert insurer.float_cost(grid(lines=moved, entries=joined), 2025).reason == insurer.NOT_SPLIT_MOVED
        assert insurer.investment_yield(grid(lines=moved), 2025).reason == insurer.MOVED
    for_sale = grid(changed={filed.HELD_FOR_SALE: {2024: 9}})
    assert insurer.float_cost(for_sale, 2025).reason == insurer.MOVED
    perimeter = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": []}]
    assert insurer.float_cost(grid(events=perimeter), 2025).reason == insurer.MOVED


def test_a_float_that_is_not_positive_has_no_cost():
    entries = records(extra=[record("reinsurance_assets", y, 900) for y in (2024, 2025)])
    assert insurer.float_cost(grid(entries=entries), 2025).reason == insurer.FLOAT_NOT_POSITIVE


def test_past_claims_keep_their_sign_and_an_absent_year_is_its_own_zero():
    g = grid()
    assert values(insurer.past_claims_points, g) == [0.01, -0.0182, 0.025, 0.0308]
    absent = grid(entries=records(extra=[record("past_claims_estimate", 2025, effect="absent")]))
    assert insurer.past_claims_points(absent, 2025).value == 0  # not the figure of the year before
    silent = grid(entries=records(without=[("past_claims_estimate", 2025)]))
    assert insurer.past_claims_points(silent, 2025).value is None


def test_the_yield_over_the_mean_invested():
    assert values(insurer.investment_yield, grid()) == ["first_year_of_standard:2022", 0.0314, 0.0313, 0.0312]
    g = grid(entries=records(without=[("invested_assets", 2024)]))
    assert insurer.investment_yield(g, 2025).value is None


def test_tryg_the_float_cost_with_the_interest_only():
    """Tryg 2025, typed by hand (spec of insurers, «Acceptance»): a result of 7,945, a finance result of the
    insurance contracts of -1,016 and +42, and a float of 44,959 at the close and 44,477 on average."""
    extra = [record("insurance_finance_result", 2025, -1016 + 42, rates="excluded")]
    extra += [record("reinsurance_assets", y, effect="absent") for y in (2024, 2025)]
    changed = {filed.LIABILITIES: {2024: 43995, 2025: 44959}, filed.REVENUE: {2025: 41515},
               filed.EXPENSES: {2025: 32795}, filed.RESULT: {2025: 7945}, filed.REINSURANCE: {2025: -775}}
    g = grid(entries=records(extra=extra), changed=changed)
    assert insurer.float_(g, 2025).value == 44959
    assert f"{insurer.float_cost(g, 2025).value * 100:.1f}" == "-15.7"
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_float.py` — expected: `7 failed`

- [ ] **Step 3: implement**

Modify `src/valor/metrics/insurer.py`:

```diff
@@ -14,9 +14,10 @@ from decimal import Decimal
 from typing import Any
 
 from valor import insurer as filed
-from valor.calc import Grid, Val, calc, div, missing
+from valor.breaks import PERIMETER
+from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
 from valor.metrics import blocks
-from valor.model import Status
+from valor.model import NOT_TAGGED, Status
 
 FIRST = filed.FIRST_COMPARABLE_YEAR
 UNPROVED = "underwriting_result_unproved"
@@ -187,3 +188,78 @@ def _growth(g: Grid, line: str, y: int, series: Callable[[int], Val]) -> Val:
     if reason := g.crossed(y - 1, y, (line,)):
         return missing(name, reason)
     return calc(name, lambda new, old: div(new, old, "previous_year") - 1, series(y), series(y - 1))
+
+
+def float_(g: Grid, y: int) -> Val:
+    """The money of the policyholders: what is owed to them, less what they and the reinsurers owe."""
+    return calc(f"float@{y}", lambda owed, due, ceded, to_reinsurers: owed - due - ceded + to_reinsurers,
+                *(figure(g, line, y) for line in FLOAT_TERMS))
+
+
+def _mean(g: Grid, name: str, y: int, series: Callable[[int], Val], lines: tuple[str, ...], *,
+          across_perimeter: bool = False) -> Val:
+    """The mean of two closing balances. 2022 has no opening one: the balances of 1 January 2022 are not
+    read."""
+    if y <= FIRST:
+        return missing(name, f"first_year_of_standard:{y}")
+    return g.average(name, y, series, lines, across_perimeter=across_perimeter)
+
+
+def portfolio_moved(g: Grid, y: int) -> bool:
+    """Whether contracts were sold, bought or set aside for sale in the year, so that no result of the year is
+    divided by a mean balance (spec C)."""
+    discontinued = g.v("discontinued_ops", y)
+    if discontinued.value is None:
+        if discontinued.reason != NOT_TAGGED:  # a conflict is not a zero
+            return True
+    elif discontinued.value != 0:
+        return True
+    for year in (y - 1, y):
+        found = g.insurance.get(year, {})
+        if filed.HELD_FOR_SALE in found and (found[filed.HELD_FOR_SALE] is None
+                                             or Decimal(found[filed.HELD_FOR_SALE]) != 0):
+            return True
+    return any(e["id"] == PERIMETER and e["first_fiscal_year"] == y for e in g.events)
+
+
+def _joined_rates(g: Grid, y: int) -> bool:
+    entry = g.recorded("insurance_finance_result", y)
+    return entry is not None and entry.get("qualifiers", {}).get("rates") == "joined"
+
+
+def float_cost(g: Grid, y: int) -> Val:
+    """What the float cost: the loss of underwriting and the interest on the liabilities, over its mean."""
+    name = f"float_cost@{y}"
+    if y <= FIRST:
+        return missing(name, f"first_year_of_standard:{y}")
+    moved = portfolio_moved(g, y)
+    if _joined_rates(g, y):
+        return missing(name, NOT_SPLIT_MOVED if moved else NOT_SPLIT)
+    if moved:
+        return missing(name, MOVED)
+
+    def cost(result: Decimal, interest: Decimal, mean: Decimal) -> Decimal:
+        if mean <= 0:
+            raise NotMeaningful(FLOAT_NOT_POSITIVE)
+        return -(result + interest) / mean
+
+    return calc(name, cost, underwriting_result(g, y), _recorded(g, "insurance_finance_result", y),
+                _mean(g, f"float_mean@{y}", y, lambda year: float_(g, year), ("float",)))
+
+
+def past_claims_points(g: Grid, y: int) -> Val:
+    """The change of the estimate of the claims of earlier years, in points of the revenue of the year."""
+    return calc(f"past_claims_points@{y}", lambda change, revenue: div(change, revenue, "insurance_revenue"),
+                _recorded(g, "past_claims_estimate", y), figure(g, "insurance_revenue", y))
+
+
+def investment_yield(g: Grid, y: int) -> Val:
+    name = f"investment_yield@{y}"
+    if y <= FIRST:
+        return missing(name, f"first_year_of_standard:{y}")
+    if portfolio_moved(g, y):
+        return missing(name, MOVED)
+    return calc(name, lambda result, mean: div(result, mean, "invested_assets"),
+                _recorded(g, "investment_result", y),
+                _mean(g, f"invested_assets_mean@{y}", y, lambda year: _recorded(g, "invested_assets", year),
+                      ("investment_yield",)))
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_float.py tests/test_insurer_underwriting.py && .venv/bin/ruff check src tests` — expected: `23 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-6`)

```toml
[[mutation]]
task = "ins-6"
file = "src/valor/metrics/insurer.py"
old = "if line == \"insurance_assets\" and value == 0:"
new = "if False:"
tests = ["tests/test_insurer_float.py"]
note = "a tagged zero is not a presence"

[[mutation]]
task = "ins-6"
file = "src/valor/metrics/insurer.py"
old = "if discontinued.reason != NOT_TAGGED:"
new = "if False:"
tests = ["tests/test_insurer_float.py"]
note = "discontinued operations in conflict are not a zero"

[[mutation]]
task = "ins-6"
file = "src/valor/metrics/insurer.py"
old = "if _joined_rates(g, y):"
new = "if False:"
tests = ["tests/test_insurer_float.py"]
note = "no float cost when the finance result joins the change of rates (B)"

[[mutation]]
task = "ins-6"
file = "src/valor/metrics/insurer.py"
old = "if mean <= 0:"
new = "if mean == 0:"
tests = ["tests/test_insurer_float.py"]
note = "no cost of a float below zero (C)"

[[mutation]]
task = "ins-6"
file = "src/valor/metrics/insurer.py"
old = "if portfolio_moved(g, y):\n        return missing(name, MOVED)\n    return calc(name, lambda result,"
new = "if False:\n        return missing(name, MOVED)\n    return calc(name, lambda result,"
tests = ["tests/test_insurer_float.py"]
note = "no yield when the portfolio moved (C)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/metrics/insurer.py tests/test_insurer_float.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the float of an insurer, its cost and the yield"
```

## Task 7: Equity, solvency and the checks of the printed ratios

**Cloud session:** yes.

**Base:** Tasks 1–6 on the base of «The base of Tasks 2, 3, 5 and 6»; the diffs of Tasks 7 to 9b were taken from that tree.

**Files**

- Modify: `src/valor/metrics/insurer.py`
- Test: `tests/test_insurer_equity.py` (new)

**Interfaces**

- Consumes: Tasks 5, 6; `metrics.equity`.
- Produces: `owners_equity`, `book_equity`, `roe`, `book_per_share`, `price_book(g, y, market)`, `share_growth`, `book_growth_with_dividends`, `revenue_to_equity`, `solvency_without_deferred_tax`, `solvency_ratio_unadjusted`, `solvency_check(g, y) -> {printed, computed, agrees} | None`, `combined_check(g, y) -> {reproduce, untried, tried, proven, declared_differs} | None`, `parts_check(g, y) -> {sum, printed, agrees} | None`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_equity.py`:

```python
"""The figures on the equity of the owners, solvency and the combined ratio (spec of insurers, B and C)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from insurer_support import SOLO, YEARS, grid, record, records
from metric_support import C

from valor import insurer as filed
from valor.metrics import insurer
from valor.model import NO_FILING_FOR_YEAR


def values(fn, years=YEARS, g=None):
    return [round(float(found.value), 4) if found.value is not None else found.reason
            for found in (fn(g or grid(), y) for y in years)]


def test_the_return_the_book_and_what_grows():
    assert values(insurer.roe)[1:] == [-0.0235, 0.1684, 0.1714]
    assert values(insurer.roe)[0] == "first_year_of_standard:2022"
    assert values(insurer.book_per_share) == [4.0, 4.5, 5.0, 5.4455]
    assert values(insurer.book_growth_with_dividends)[1:] == [0.125, 0.2, 0.1782]
    assert values(insurer.revenue_to_equity) == [2.5, 2.4444, 2.4, 2.3636]
    assert values(insurer.share_growth, [2024, 2025]) == [0.0, 0.01]


def test_a_hybrid_nobody_answered_is_no_book_value():
    g = grid(entries=records(without=[("hybrid_capital", 2025)]))
    assert insurer.book_per_share(g, 2025).value is None
    assert insurer.roe(g, 2025).value is None
    held = records(extra=[record("hybrid_capital", 2025, 50)])
    assert insurer.book_equity(grid(entries=held), 2025).value == 500


def test_a_year_only_brought_as_a_comparative_has_no_minorities():
    lines = {"minorities_bs": [C(None, reason=NO_FILING_FOR_YEAR), C(None), 0, 0]}
    assert insurer.owners_equity(grid(lines=lines), 2022).value == 400
    conflict = {"minorities_bs": [C(None, reason=NO_FILING_FOR_YEAR), C(None, reason="conflict"), 0, 0]}
    assert insurer.owners_equity(grid(lines=conflict), 2022).value is None


def check(**given):
    ratio = given.pop("ratio")
    extra = [record("combined_ratio", 2025, D(ratio) / 100, figure=ratio,
                    **{"reinsurance": "costs", "discounted": "no", "accounts": "ifrs17",
                       "denominator": given.pop("denominator", "own"), "other_expenses": "out"})]
    extra += [record(name, 2025, value) for name, value in given.pop("also", {}).items()]
    return insurer.combined_check(grid(entries=records(extra=extra), **given), 2025)


def test_the_printed_ratio_against_the_three_definitions():
    # T = 120; base 1250: costs 90.4, net of 30 ceded 90.16, gross 88.8
    found = check(ratio="90.4", also={"combined_ratio_base": 1250, "reinsurance_expense": 30})
    assert (found["reproduce"], found["proven"], found["untried"]) == ([filed.COSTS], True, [])
    # without the base D is the revenue of 1300 and only net on both sides fits: not proven
    found = check(ratio="90.6", also={"reinsurance_expense": 30})
    assert (found["reproduce"], found["proven"]) == ([filed.NET], False)
    assert found["declared_differs"]
    both = check(ratio="90.8", denominator="accounts", also={"reinsurance_expense": 1})
    assert (sorted(both["reproduce"]), both["proven"]) == (sorted([filed.NET, filed.COSTS]), False)
    none = check(ratio="80.0", also={"reinsurance_expense": 30})
    assert none["reproduce"] == []


def test_a_definition_with_a_term_missing_is_named_as_not_tried():
    assert check(ratio="90.6")["untried"] == [filed.NET]
    nothing_ceded = check(ratio="90.8", also={"reinsurance_expense": 0},
                          changed={filed.REINSURANCE: {2025: 0}})
    assert (nothing_ceded["tried"], nothing_ceded["proven"]) == ([filed.COSTS], True)
    assert insurer.combined_check(grid(), 2025) is None


def test_solvency_without_the_tax_adjustment_over_one_perimeter_only():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    found = insurer.solvency_without_deferred_tax(grid(entries=records(extra=extra)), 2025)
    assert round(float(found.value), 4) == 1.6667
    extra[1] = record("solvency_requirement", 2025, 150, **{**own, "perimeter": "group"})
    found = insurer.solvency_without_deferred_tax(grid(entries=records(extra=extra)), 2025)
    assert (found.value, found.reason) == (None, insurer.QUALIFIERS_DIFFER)


def test_a_company_without_transitionals_has_no_second_ratio_of_zero():
    absent = records(extra=[record("solvency_ratio_unadjusted", 2025, effect="absent")])
    found = insurer.solvency_ratio_unadjusted(grid(entries=absent), 2025)
    assert (found.value, found.reason) == (None, insurer.NOT_USED)
    given = records(extra=[record("solvency_ratio_unadjusted", 2025, D("1.5"))])
    assert insurer.solvency_ratio_unadjusted(grid(entries=given), 2025).value == D("1.5")


@pytest.mark.parametrize(("own", "figure", "agrees"), [(300, "200", True), (301, "200", False)])
def test_the_printed_solvency_ratio_against_own_funds_over_the_requirement(own, figure, agrees):
    given = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, own, figure=str(own), **given),
             record("solvency_requirement", 2025, 150, figure="150", **given),
             record("solvency_ratio", 2025, D("2"), figure=figure, **given)]
    found = insurer.solvency_check(grid(entries=records(extra=extra)), 2025)
    assert found["agrees"] is agrees


def test_no_solvency_check_across_perimeters_or_without_one_of_the_three():
    given = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, figure="300", **given),
             record("solvency_requirement", 2025, 150, figure="150", **{**given, "perimeter": "group"}),
             record("solvency_ratio", 2025, D("2"), figure="200", **given)]
    assert insurer.solvency_check(grid(entries=records(extra=extra)), 2025) is None
    assert insurer.solvency_check(grid(), 2025) is None


def test_the_coupon_of_a_hybrid_comes_out_of_the_profit_of_the_owners():
    plain = grid()
    paid = grid(entries=records(extra=[record("hybrid_coupon", 2025, 10, effect="raises")]))
    mean = (insurer.book_equity(plain, 2024).value + insurer.book_equity(plain, 2025).value) / 2
    less = insurer.roe(plain, 2025).value - insurer.roe(paid, 2025).value
    assert round(float(less), 6) == round(float(10 / mean), 6) > 0

@pytest.mark.parametrize(("expense", "agrees"), [("21.0", True), ("21.1", True), ("21.2", False)])
def test_the_two_parts_against_the_combined_ratio_within_what_the_three_round(expense, agrees):
    def printed_pct(measure, figure, **qualifiers):
        return record(measure, 2025, D(figure) / 100, figure=figure, **qualifiers)

    parts = [printed_pct("combined_ratio", "92.6", reinsurance="net"), printed_pct("loss_ratio", "71.6"),
             printed_pct("expense_ratio", expense)]
    found = insurer.parts_check(grid(entries=records(extra=parts)), 2025)
    assert (found["agrees"], D(found["printed"])) == (agrees, D("0.926"))
    other = [parts[0], parts[1], printed_pct("expense_ratio", expense, reinsurance="gross")]
    assert insurer.parts_check(grid(entries=records(extra=other)), 2025) is None
    assert insurer.parts_check(grid(entries=records(extra=parts[:2])), 2025) is None
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_equity.py` — expected: `14 failed`

- [ ] **Step 3: implement**

Modify `src/valor/metrics/insurer.py`:

```diff
@@ -16,8 +16,9 @@ from typing import Any
 from valor import insurer as filed
 from valor.breaks import PERIMETER
 from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
-from valor.metrics import blocks
-from valor.model import NOT_TAGGED, Status
+from valor.metrics import blocks, equity
+from valor.metrics import market as mk
+from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Status
 
 FIRST = filed.FIRST_COMPARABLE_YEAR
 UNPROVED = "underwriting_result_unproved"
@@ -263,3 +264,181 @@ def investment_yield(g: Grid, y: int) -> Val:
                 _recorded(g, "investment_result", y),
                 _mean(g, f"invested_assets_mean@{y}", y, lambda year: _recorded(g, "invested_assets", year),
                       ("investment_yield",)))
+
+
+# ---- on the equity of the owners ------------------------------------------------------------------------
+
+
+def owners_equity(g: Grid, y: int) -> Val:
+    """``equity.owners_equity``, and for a year only brought as a comparative: the filing that brings it tags
+    no minorities in either of its two years, so there are none in this one."""
+    found = equity.owners_equity(g, y)
+    if (found.value is None and g.v("minorities_bs", y).reason == NO_FILING_FOR_YEAR
+            and g.v("minorities_bs", y + 1).reason == NOT_TAGGED):
+        name = f"owners_equity@{y}"
+        return calc(name, lambda total: total, g.v("total_equity", y))
+    return found
+
+
+def book_equity(g: Grid, y: int) -> Val:
+    """The owners' equity less the perpetual instruments booked inside it."""
+    return calc(f"book_equity@{y}", lambda owners, hybrid: owners - hybrid, owners_equity(g, y),
+                blocks.recorded(g, "hybrid_capital", y, equity.HYBRID_CAPITAL_GAP))
+
+
+def roe(g: Grid, y: int) -> Val:
+    """Kept over a change of perimeter, flagged: the profit and the equity move together."""
+    name = f"insurer_roe@{y}"
+    if y <= FIRST:
+        return missing(name, f"first_year_of_standard:{y}")
+    return calc(name, lambda profit, mean: div(profit, mean, "equity"),
+                equity.owners_profit_after_coupon(g, y),
+                _mean(g, f"equity_mean@{y}", y, lambda year: book_equity(g, year), ("roe", "total_equity"),
+                      across_perimeter=True))
+
+
+def book_per_share(g: Grid, y: int) -> Val:
+    return calc(f"book_per_share@{y}", lambda book, shares: div(book, shares, "shares_outstanding"),
+                book_equity(g, y), blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP))
+
+
+def price_book(g: Grid, y: int, m: mk.Market) -> Val:
+    name = f"insurer_price_book@{y}"
+    if m.guard:
+        return missing(name, f"per_share_refused:{m.guard}")
+    value = calc(name, lambda price, book: div(price, book, "equity"), m.price, book_per_share(g, y))
+    return mk.judged_by_official_count(value, m)
+
+
+def share_growth(g: Grid, y: int) -> Val:
+    return calc(f"shares_outstanding_growth@{y}", lambda new, old: div(new, old, "shares_outstanding") - 1,
+                blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP),
+                blocks.recorded(g, "shares_outstanding", y - 1, equity.SHARES_GAP))
+
+
+def book_growth_with_dividends(g: Grid, y: int) -> Val:
+    """The change of the book value per share with what was paid out put back."""
+    name = f"book_growth_with_dividends@{y}"
+    if y <= FIRST:
+        return missing(name, f"first_year_of_standard:{y}")
+    if reason := g.crossed(y - 1, y, ("total_equity",)):
+        return missing(name, reason)
+    return calc(name, lambda new, paid, shares, old: div(new + paid / shares, old, "book_per_share") - 1,
+                book_per_share(g, y), equity.dividends(g, y),
+                blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP), book_per_share(g, y - 1))
+
+
+def revenue_to_equity(g: Grid, y: int) -> Val:
+    """Revenue over total equity, both of the whole group: what the capital allows to write."""
+    return calc(f"revenue_to_equity@{y}", lambda revenue, total: div(revenue, total, "equity"),
+                figure(g, "insurance_revenue", y), g.v("total_equity", y))
+
+
+# ---- solvency ------------------------------------------------------------------------------------------
+
+
+def _qualifiers(g: Grid, measure: str, y: int) -> dict[str, str]:
+    return dict((g.recorded(measure, y) or {}).get("qualifiers", {}))
+
+
+def solvency_without_deferred_tax(g: Grid, y: int) -> Val:
+    name = f"solvency_without_deferred_tax@{y}"
+    own, required = _qualifiers(g, "own_funds", y), _qualifiers(g, "solvency_requirement", y)
+    if own and required and own != required:  # a solo figure over a group one is no ratio
+        return missing(name, QUALIFIERS_DIFFER)
+    return calc(name, lambda funds, scr, relief: div(funds, scr + relief, "solvency_requirement"),
+                _recorded(g, "own_funds", y), _recorded(g, "solvency_requirement", y),
+                _recorded(g, "scr_deferred_tax_adjustment", y))
+
+
+def solvency_ratio_unadjusted(g: Grid, y: int) -> Val:
+    """The ratio without transitionals and adjustments. ``absent`` says the company uses none: there is no
+    second ratio then, never one of zero."""
+    name = f"solvency_ratio_unadjusted@{y}"
+    entry = g.recorded("solvency_ratio_unadjusted", y)
+    if entry is not None and entry["effect"] == "absent":
+        return missing(name, NOT_USED, Status.NOT_MEANINGFUL)
+    return _recorded(g, "solvency_ratio_unadjusted", y)
+
+
+def solvency_check(g: Grid, y: int) -> dict[str, Any] | None:
+    """The printed ratio against the own funds over the requirement, within the last digit printed (spec B,
+    «Checks»). None where one of the three is not recorded, or they are not of one perimeter, model and
+    date."""
+    entries = [g.recorded(measure, y) for measure in ("solvency_ratio", "own_funds", "solvency_requirement")]
+    if any(entry is None or entry["value"] is None or not entry["printed"] for entry in entries):
+        return None
+    ratio, own, required = entries
+    if not ratio.get("qualifiers") == own.get("qualifiers") == required.get("qualifiers"):
+        return None
+    if Decimal(required["value"]) == 0:
+        return None
+    computed = Decimal(own["value"]) / Decimal(required["value"])
+    figure_printed = ratio["printed"][0]["figure"]
+    agrees = bool(filed.reproduces(Decimal(ratio["value"]), figure_printed, {"own_funds": computed}))
+    return {"printed": ratio["value"], "computed": str(computed), "agrees": agrees}
+
+
+# ---- the combined ratio against its definitions ---------------------------------------------------------
+
+DECLARED = {"net": filed.NET, "costs": filed.COSTS, "gross": filed.GROSS}  # --reinsurance -> the definition
+
+
+def combined_check(g: Grid, y: int) -> dict[str, Any] | None:
+    """Which of the three definitions gives the printed ratio (spec B, «Checks»). None without a printed
+    ratio."""
+    entry = g.recorded("combined_ratio", y)
+    if entry is None or not entry["printed"]:
+        return None
+    qualifiers = entry.get("qualifiers", {})
+    revenue = figure(g, "insurance_revenue", y)
+    base = (_recorded(g, "combined_ratio_base", y) if g.recorded("combined_ratio_base", y) else revenue).value
+    result = underwriting_result(g, y).value
+    if qualifiers.get("other_expenses") == "in" and result is not None:
+        other = _recorded(g, "non_attributable_expenses", y).value
+        result = None if other is None else result - other
+    ceded = _recorded(g, "reinsurance_expense", y).value
+    reinsurance = figure(g, "reinsurance_result", y).value
+    names = (filed.NET, filed.COSTS, filed.GROSS)
+    if ceded == 0 and reinsurance == 0:  # with no reinsurance the three definitions are one
+        names = (filed.COSTS,)
+    formulas = {}
+    if base is not None and result is not None and base > 0:
+        every = filed.combined_formulas(result, base, ceded, reinsurance)
+        formulas = {name: value for name, value in every.items() if name in names}
+    printed = entry["printed"][0]["figure"]
+    reproduce = filed.reproduces(Decimal(entry["value"]), printed, formulas)
+    declared = DECLARED.get(qualifiers.get("reinsurance"))
+    proven = len(names) == 1 or (len(reproduce) <= 1 and (
+        qualifiers.get("denominator") == "accounts" or g.recorded("combined_ratio_base", y) is not None))
+    return {"reproduce": reproduce, "untried": [n for n in names if n not in formulas],
+            "tried": list(formulas), "proven": proven,
+            "declared_differs": bool(reproduce) and declared is not None and len(names) > 1
+            and declared not in reproduce}
+
+
+PARTS = ("loss_ratio", "expense_ratio")
+
+
+def _half_unit(printed: str) -> Decimal:
+    """Half a unit of the last digit of a percentage as it was typed, as a fraction."""
+    text = printed.strip().rstrip("%").strip().replace(",", ".")
+    decimals = len(text.split(".")[1]) if "." in text else 0
+    return Decimal(5) / Decimal(10) ** (decimals + 3)
+
+
+def parts_check(g: Grid, y: int) -> dict[str, Any] | None:
+    """The two printed parts against the printed combined ratio, within the rounding of the three (spec of
+    insurers, B: «they must add up to it»). None where one of the three is not recorded, or a part says a
+    qualifier that is not the combined ratio's. A difference is said, and no figure is corrected."""
+    entries = [g.recorded(measure, y) for measure in ("combined_ratio", *PARTS)]
+    if any(entry is None or entry["value"] is None or not entry["printed"] for entry in entries):
+        return None
+    combined, *parts = entries
+    said = combined.get("qualifiers", {})
+    if any(said.get(key) != value for part in parts for key, value in part.get("qualifiers", {}).items()):
+        return None
+    total = sum(Decimal(part["value"]) for part in parts)
+    allowed = sum(_half_unit(entry["printed"][0]["figure"]) for entry in entries)
+    return {"sum": str(total), "printed": combined["value"],
+            "agrees": abs(total - Decimal(combined["value"])) <= allowed}
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_equity.py && .venv/bin/ruff check src tests` — expected: `14 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-7`)

```toml
[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "and g.v(\"minorities_bs\", y + 1).reason == NOT_TAGGED):"
new = "and True):"
tests = ["tests/test_insurer_equity.py"]
note = "minorities are zero only where the filing tags none in either year"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "equity.owners_profit_after_coupon(g, y),"
new = "equity.owners_profit(g, y),"
tests = ["tests/test_insurer_equity.py"]
note = "the coupon of the hybrid is not the owners' profit (C)"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "if own and required and own != required:"
new = "if False:"
tests = ["tests/test_insurer_equity.py"]
note = "no ratio of a solo figure over a group one"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "if not ratio.get(\"qualifiers\") == own.get(\"qualifiers\") == required.get(\"qualifiers\"):"
new = "if False:"
tests = ["tests/test_insurer_equity.py"]
note = "the solvency check compares one perimeter, model and date"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "if ceded == 0 and reinsurance == 0:"
new = "if False:"
tests = ["tests/test_insurer_equity.py"]
note = "with no reinsurance the three definitions are one (B)"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "proven = len(names) == 1 or (len(reproduce) <= 1 and ("
new = "proven = len(names) == 1 or (len(reproduce) <= 9 and ("
tests = ["tests/test_insurer_equity.py"]
note = "two formulas that fit prove nothing (B)"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "if any(said.get(key) != value for part in parts for key, value in part.get(\"qualifiers\", {}).items()):"
new = "if False:"
tests = ["tests/test_insurer_equity.py"]
note = "a part on another basis is not added up"

[[mutation]]
task = "ins-7"
file = "src/valor/metrics/insurer.py"
old = "\"agrees\": abs(total - Decimal(combined[\"value\"])) <= allowed}"
new = "\"agrees\": True}"
tests = ["tests/test_insurer_equity.py"]
note = "two parts that do not make the combined ratio are said (B)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/metrics/insurer.py tests/test_insurer_equity.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: equity, solvency and the checks of the printed ratios"
```

## Task 8: The acceptance test

**Cloud session:** yes.

**Files**

- Modify: `src/valor/cli.py`
- Modify: `src/valor/metrics/insurer.py`
- Test: `tests/test_insurer_check.py` (new)
- Test: `tests/test_kind_cli.py`
- Test: `tests/test_kind_pending.py`

**Interfaces**

- Consumes: Task 7; `cli.KIND_CHECKS` (on the base it is `kinds.KIND_CHECKS`, an empty table that each plan fills), `cli._facts`, `cli.CliError`.
- Produces: `acceptance(g) -> (missing: list[str], refusal: (code, message, extra) | None)`; `cli.KIND_CHECKS[kinds.INSURER] = _check_insurer`, added under the base's line, which stays. The tests of the base that ask a candidate with no check of its own (`tests/test_kind_pending.py`, `tests/test_kind_cli.py`) now take the check out first. Refusals: `kind_refused` `insurer_mixed` (under 50 % of all liabilities), `kind_not_ready` (under 90 % under the PAA). The lines of the check are the spec's: total liabilities, insurance liabilities, PAA liabilities. Every other figure left out is a gap, not a block.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_check.py`:

```python
"""The test a candidate insurer passes before any figure is computed (spec of insurers, A)."""

from __future__ import annotations

import pytest
from esef_support import LEI
from insurer_support import grid, record, records
from metric_support import C
from test_insurer_fetch import fetch, filing
from test_kind_cli import run

from valor import insurer as filed
from valor import kinds
from valor.metrics import insurer

PAA = "los pasivos de 2025 medidos por el método de asignación de la prima"


def answer(paa=None, **given):
    extra = [] if paa is None else [record("paa_liabilities", 2025, paa)]
    return insurer.acceptance(grid(entries=records(extra=extra), **given))


def test_what_is_missing_is_named_and_a_company_with_everything_passes():
    assert answer() == ([PAA], None)
    assert answer(800) == ([], None)
    missing, refusal = answer(800, lines={"total_liabilities": [600, 700, 800, C(None)]})
    assert (missing, refusal) == (["el total del pasivo de 2025"], None)
    missing, _ = answer(changed={filed.LIABILITIES: {2025: None}})  # in conflict: absent
    assert missing == ["los pasivos por contratos de seguro de 2025", PAA]


@pytest.mark.parametrize("given, phrase", [
    ({"paa": 800, "changed": {filed.LIABILITIES: {2025: 950}}},
     "unos pasivos por contratos de seguro de 2025 que no superen el total del pasivo"),
    ({"paa": 850}, "unos pasivos por asignación de la prima de 2025 que no superen los pasivos por "
                   "contratos de seguro")])
def test_a_part_larger_than_its_whole_is_not_read(given, phrase):
    missing, refusal = answer(**given)
    assert phrase in missing and refusal is None


def test_under_90_per_cent_of_the_premium_allocation_approach_is_not_analysed():
    missing, (code, message, extra) = answer(500)  # 500 of 800
    assert (missing, code) == ([], "kind_not_ready") and message.startswith("62%") and extra == {}
    assert answer(720) == ([], None)  # 90 per cent exactly


def test_insurance_under_half_of_the_liabilities_is_a_mixed_company_whatever_else_is_missing():
    _, (code, message, extra) = answer(changed={filed.LIABILITIES: {2025: 440}})  # of 900
    assert (code, extra) == ("kind_refused", {"reason": "insurer_mixed"})
    assert message.startswith("insurance liabilities are 49%")


def test_the_command_names_what_is_missing(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    root = filing(tmp_path)
    assert fetch(capsys, root, "insurer")[0] == 0
    code, out = run(capsys, root, "metrics", LEI)
    assert (code, out["error"]) == (1, "insurer_check_pending"), out
    assert f"{PAA}. Si no es una aseguradora" in out["message"], out["message"]
```

Modify `tests/test_kind_cli.py`:

```diff
@@ -99,6 +99,7 @@ def test_a_bank_stays_out_of_scope_with_and_without_the_kind(capsys, tmp_path, o
 @pytest.mark.parametrize("kind", ["bank", "insurer"])
 def test_an_open_financial_kind_is_stored_as_a_candidate_and_kept(capsys, tmp_path, monkeypatch, kind):
     monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    monkeypatch.delitem(cli.KIND_CHECKS, kind, raising=False)  # as a kind with no check of its own
     property_company(tmp_path, owned=5, inventories=0)
     code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", kind, "--kind-reason", "p. 12: it lends")
     assert code == 0, out
```

Modify `tests/test_kind_pending.py`:

```diff
@@ -31,8 +31,9 @@ def candidate(request, capsys, tmp_path, monkeypatch):
 
 
 @pytest.mark.parametrize("command", FIGURES, ids=lambda command: command[0])
-def test_no_figure_is_computed_for_a_candidate(capsys, candidate, command):
+def test_no_figure_is_computed_for_a_candidate(capsys, candidate, command, monkeypatch):
     root, kind = candidate
+    monkeypatch.delitem(cli.KIND_CHECKS, kind, raising=False)  # a kind with no check of its own yet
     code, out = run(capsys, root, *command)
     assert (code, out["error"]) == (1, f"{kind}_check_pending"), out
     found = kinds.spec(kind)
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_check.py` — expected: `6 failed`

- [ ] **Step 3: implement**

Modify `src/valor/cli.py`:

```diff
@@ -72,6 +72,7 @@ from valor.metrics.blocks import (
     unread_concepts,
 )
 from valor.metrics.graham import MIN_REVENUE_EUR, graham
+from valor.metrics.insurer import acceptance as insurer_acceptance
 from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, RESTATED_BASIS, Fact, Flag, Source
 from valor.normalise import NormaliseError
 from valor.notecheck import CHECK_FORMAT, check_note, note_hash
@@ -590,6 +591,22 @@ def _analysable(ctx: Context, ref: str) -> Company:
 KIND_CHECKS: dict[str, Callable[[Context, Company], list[str]]] = kinds.KIND_CHECKS
 
 
+def _check_insurer(ctx: Context, company: Company) -> list[str]:
+    """The acceptance test of an insurer: what is missing, or its refusal as the error it is."""
+    detail = company.detail or {}
+    g = Grid(_facts(ctx, company), printed=detail.get("printed_measures"), insurance=detail.get("insurance"))
+    if not g.years:
+        return ["las cifras anuales de la empresa"]
+    missing, refusal = insurer_acceptance(g)
+    if refusal is not None:
+        code, message, extra = refusal
+        raise CliError(code, message, **extra)
+    return missing
+
+
+KIND_CHECKS[kinds.INSURER] = _check_insurer
+
+
 def _answered(ctx: Context, company: Company) -> Company:
     """The company as figures may be computed for it: a candidate bank or insurer has none until its check
     misses nothing, and then it is of that kind."""
```

Modify `src/valor/metrics/insurer.py`:

```diff
@@ -442,3 +442,42 @@ def parts_check(g: Grid, y: int) -> dict[str, Any] | None:
     allowed = sum(_half_unit(entry["printed"][0]["figure"]) for entry in entries)
     return {"sum": str(total), "printed": combined["value"],
             "agrees": abs(total - Decimal(combined["value"])) <= allowed}
+
+
+# ---- the acceptance test ---------------------------------------------------------------------------------
+
+LIMIT_MIXED = Decimal("0.5")  # insurance liabilities over all liabilities
+LIMIT_PAA = Decimal("0.9")  # of them, under the premium allocation approach
+
+
+def acceptance(g: Grid) -> tuple[list[str], tuple[str, str, dict[str, str]] | None]:
+    """The test of an insurer over its latest balance (spec A): what is missing to answer it, as phrases, and
+    the refusal (code, message, extra) once a limit is failed. A figure in conflict is a missing one."""
+    y = g.years[-1]
+    total = g.v("total_liabilities", y).value
+    owed = figure(g, "insurance_liabilities", y).value
+    paa = _recorded(g, "paa_liabilities", y).value
+    missing = []
+    if total is None or total <= 0:
+        missing.append(f"el total del pasivo de {y}")
+        total = None
+    if owed is None:
+        missing.append(f"los pasivos por contratos de seguro de {y}")
+    elif total is not None and owed > total:
+        missing.append(f"unos pasivos por contratos de seguro de {y} que no superen el total del pasivo")
+        owed = None
+    if paa is None:
+        missing.append(f"los pasivos de {y} medidos por el método de asignación de la prima")
+    elif owed is not None and paa > owed * (1 + TAG_TOLERANCE):
+        missing.append(f"unos pasivos por asignación de la prima de {y} que no superen los pasivos por "
+                       "contratos de seguro")
+        paa = None
+    if owed is not None and total is not None and owed < total * LIMIT_MIXED:
+        return missing, ("kind_refused", f"insurance liabilities are {owed / total:.0%} of all liabilities, "
+                         "under half: a mixed company is not analysed as an insurer",
+                         {"reason": "insurer_mixed"})
+    if owed is not None and owed > 0 and paa is not None and paa < owed * LIMIT_PAA:
+        return missing, ("kind_not_ready", f"{paa / owed:.0%} of the insurance liabilities are under the "
+                         "premium allocation approach, under 90%: life and composite insurers are not "
+                         "analysed", {})
+    return missing, None
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_check.py tests/test_kind_pending.py tests/test_kind_cli.py && .venv/bin/ruff check src tests` — expected: `68 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-8`)

```toml
[[mutation]]
task = "ins-8"
file = "src/valor/metrics/insurer.py"
old = "LIMIT_MIXED = Decimal(\"0.5\")"
new = "LIMIT_MIXED = Decimal(\"0.2\")"
tests = ["tests/test_insurer_check.py"]
note = "under half of insurance liabilities is a mixed company (A)"

[[mutation]]
task = "ins-8"
file = "src/valor/metrics/insurer.py"
old = "LIMIT_PAA = Decimal(\"0.9\")"
new = "LIMIT_PAA = Decimal(\"0.4\")"
tests = ["tests/test_insurer_check.py"]
note = "under 90 % under the premium allocation approach is not analysed (A)"

[[mutation]]
task = "ins-8"
file = "src/valor/metrics/insurer.py"
old = "elif total is not None and owed > total:"
new = "elif False:"
tests = ["tests/test_insurer_check.py"]
note = "a liability larger than all the liabilities is not an answer"

[[mutation]]
task = "ins-8"
file = "src/valor/metrics/insurer.py"
old = "elif owed is not None and paa > owed * (1 + TAG_TOLERANCE):"
new = "elif False:"
tests = ["tests/test_insurer_check.py"]
note = "a part larger than the whole is not an answer"

[[mutation]]
task = "ins-8"
file = "src/valor/cli.py"
old = "KIND_CHECKS[kinds.INSURER] = _check_insurer"
new = "assert _check_insurer"
tests = ["tests/test_insurer_check.py"]
note = "a pending insurer is asked its check (A)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/cli.py src/valor/metrics/insurer.py tests/test_insurer_check.py tests/test_kind_cli.py tests/test_kind_pending.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the acceptance test of an insurer"
```

## Task 9a: The block of the analysis

**Cloud session:** yes.

**Files**

- Modify: `src/valor/analysis.py`
- Modify: `src/valor/latest.py`
- Modify: `src/valor/metrics/insurer.py`
- Test: `tests/test_insurer_block.py` (new)
- Test: `tests/test_printed.py`

**Interfaces**

- Consumes: Tasks 5–8; `analysis.analyse`; `latest.py`, whose `Grid` this task gives the kind (if the bank plan merged first, it is already so: leave it).
- Produces: `analysis["insurer"] = {years, series: {name: {year: cell}}, span, qualifiers, combined_checks, parts_checks, solvency_checks, tag_differences, price: {per, price_book, price_tbv}, confidence_fall, comparable_years, minorities, assets_held_for_sale, old_standard}`; `SERIES`, `comparable(years)`; `analysis["fiscal_years"]` of an insurer starts in 2022.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_block.py`:

```python
"""The block of an insurer's analysis (spec of insurers, D and F)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from insurer_support import INSURER, YEARS, analysis, company, facts, record, records
from metric_support import facts_of
from realestate_support import printed

from valor import insurer as filed
from valor import latest
from valor.analysis import analyse
from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics import insurer
from valor.store import QuoteRow


def test_the_years_of_an_insurer_are_the_comparable_ones_and_its_ratios_replace_the_generic():
    found = analysis(price="10")
    block = found["insurer"]
    assert found["fiscal_years"] == [2022, 2023, 2024, 2025] and block["comparable_years"] == 4
    assert found["market"]["ratios"]["price_book"] == block["price"]["price_book"]
    assert found["market"]["ratios"]["per"] == block["price"]["per"]


def test_a_fall_of_the_confidence_level_is_kept_and_a_rise_is_not():
    def confidence(before, now):
        extra = [record("risk_adjustment_confidence", y, v) for y, v in ((2024, before), (2025, now))]
        return analysis(entries=records(extra=extra))["insurer"]["confidence_fall"]

    assert confidence("0.75", "0.65") == {"from": "0.75", "to": "0.65"}
    assert confidence("0.65", "0.75") is None and confidence("0.75", "0.75") is None
    assert analysis()["insurer"]["confidence_fall"] is None


def test_fewer_columns_do_not_shorten_the_years_of_the_mean_margin():
    found = analyse(company(), facts(), None, FxBook({}), today=date(2026, 12, 27), years=2)["insurer"]
    assert found["years"] == ["2024", "2025"]
    assert (found["span"]["first"], found["span"]["last"], found["comparable_years"]) == ("2022", "2025", 4)


@pytest.mark.parametrize("owners,said", [(100, False), (90, False), (89, True)])
def test_the_minorities_are_said_only_above_a_tenth_of_the_profit(owners, said):
    lines = {"net_profit": [60, -10, 80, 100], "net_profit_attrib": [60, -10, 80, owners]}
    assert analysis(lines=lines)["insurer"]["minorities"] is said


def test_assets_for_sale_that_two_filings_give_differently_are_not_a_zero():
    held = filed.ASSETS_HELD_FOR_SALE
    assert analysis(changed={held: {2025: None}})["insurer"]["assets_held_for_sale"] is True
    assert analysis(changed={held: {2025: 0}})["insurer"]["assets_held_for_sale"] is False


@pytest.mark.parametrize("accounts,read", [("ifrs4", True), ("ifrs17", False)])
def test_only_a_ratio_recorded_from_the_old_accounts_enters_the_old_table(accounts, read):
    years = [2021, *YEARS]
    ratio = record("combined_ratio", 2021, Decimal("0.95"), figure="95.0", accounts=accounts)
    g = Grid(facts_of({"total_equity": [350, 400, 450, 500, 550]}, years=years), (), printed=printed(ratio),
             kind=INSURER, insurance={"2021": {filed.OLD_PREMIUMS: "950"}})
    found = insurer._old_standard(g)["2021"]["combined_ratio"]
    assert (found["value"] is not None) is read
    assert read or found["reason"] == "measure_not_recorded:combined_ratio"


def test_latest_builds_its_grid_with_the_kind_of_the_insurer(monkeypatch):
    """The breaks of a kind apply only where ``Grid`` is given it."""
    seen: list[dict] = []
    real = latest.Grid

    def spy(*args, **kwargs):
        seen.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(latest, "Grid", spy)
    latest.latest(company(), facts(), [], None, FxBook({}), None, None, today=date(2026, 12, 27))
    assert seen[0]["kind"] == INSURER


def test_an_old_year_with_equity_and_profit_is_printed_without_the_old_tags():
    years = [2021, *YEARS]
    lines = {"total_equity": [350, 400, 450, 500, 550], "net_profit": [40, 60, -10, 80, 90]}
    g = Grid(facts_of(lines, years=years), (), printed=printed(), kind=INSURER, insurance={})
    old = insurer._old_standard(g)["2021"]
    assert Decimal(old["equity"]["value"]) == 350 and Decimal(old["profit"]["value"]) == 40
    assert old["earned_premiums"]["value"] is None and old["earned_premiums"]["reason"]
    empty = Grid(facts_of({"revenue": [1, 1, 1, 1, 1]}, years=years), (), printed=printed(), kind=INSURER,
                 insurance={})
    assert insurer._old_standard(empty) == {}


def test_the_price_of_an_insurer_over_its_book_value():
    mine = company()
    mine = replace(mine, detail={**mine.detail, "share_count_check": "ok"})
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    found = analyse(mine, facts(), quote, FxBook({}), today=date(2026, 12, 27))
    price_book = found["market"]["ratios"]["price_book"]
    assert f"{Decimal(price_book['value']):.4f}" == "1.8364"  # 10 over a book value per share of 5.4455
```

Modify `tests/test_printed.py`:

```diff
@@ -150,16 +150,7 @@ GROUPS = {
     "capital": ["invested_assets", "investment_result", "solvency_ratio", "own_funds", "solvency_requirement",
                 "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment", "valuation_adjustments"]}
 # read by the check that accepts a bank or an insurer, which the plan of each kind writes
-READ_LATER = {
-    "accounts", "combined_ratio", "combined_ratio_base", "denominator", "discounted",
-    "expense_ratio", "gross_written_premiums", "insurance_assets", "insurance_finance_result",
-    "insurance_service_expenses", "insurance_service_result", "invested_assets",
-    "investment_result", "loss_ratio", "model", "non_attributable_expenses", "other_expenses",
-    "own_funds", "paa_liabilities", "past_claims_estimate", "rates", "reinsurance",
-    "reinsurance_assets", "reinsurance_expense", "reinsurance_liabilities", "reinsurance_result",
-    "reinsurers_part", "risk_adjustment_confidence", "risk_adjustment_service_change",
-    "scr_deferred_tax_adjustment", "solvency_ratio", "solvency_ratio_unadjusted",
-    "solvency_requirement", "valuation_adjustments", "insurance_liabilities"}
+READ_LATER: set[str] = set()
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo",
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_block.py tests/test_printed.py` — expected: `13 failed, 157 passed`

- [ ] **Step 3: implement**

Modify `src/valor/analysis.py`:

```diff
@@ -17,7 +17,18 @@ from valor import discontinued
 from valor.breaks import report_years
 from valor.calc import Grid, Val, missing
 from valor.fx import FxBook
-from valor.metrics import blocks, capex, contrast, equity, ffo, growth, ratios, real_estate, returns
+from valor.metrics import (
+    blocks,
+    capex,
+    contrast,
+    equity,
+    ffo,
+    growth,
+    insurer,
+    ratios,
+    real_estate,
+    returns,
+)
 from valor.metrics import market as mk
 from valor.metrics import normalised as figures
 from valor.metrics.windows import WINDOW_MIN, mean_meaningful, normalised
@@ -225,11 +236,16 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
              possible_adjustments=(company.detail or {}).get("possible_adjustments"),
              kind=kind_in(company), printed=(company.detail or {}).get("printed_measures"),
              reports=report_years(company.detail),
-             raw=equity.grid_raw(company.detail))
+             raw=equity.grid_raw(company.detail),
+             insurance=(company.detail or {}).get("insurance"))
     stored = g.years  # the windows, means, counts and stability look at all of them
     if not stored:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
-    shown = stored[-years:]  # --years only trims what is shown
+    insured = g.spec.insurance
+    # an insurer has no year before the new standard among its columns: those go to a table of their own
+    shown = (insurer.comparable(stored) if insured else stored)[-years:]  # --years only trims what is shown
+    if not shown:
+        raise AnalysisError("no_data", f"{company.name} has no year on the new insurance standard")
     last = shown[-1]
     lag = (company.detail or {}).get("xbrl_lag")
 
@@ -337,6 +353,9 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
     if g.spec.block == "real_estate":
         out["real_estate"] = real_estate.block(g, shown, m)
         out["warnings"] += ffo.epra_warnings(out["real_estate"])
+    if insured:
+        out["insurer"] = insurer.block(g, shown, m)
+        out["market"]["ratios"].update({k: out["insurer"]["price"][k] for k in ("per", "price_book")})
     printed = (company.detail or {}).get("printed_measures") or {}
     if recorded := real_estate.recorded_figures(g, printed, shown):
         out["recorded"] = recorded
```

Modify `src/valor/latest.py`:

```diff
@@ -516,7 +516,7 @@ def _warnings(company: Company, market: dict[str, Any] | None) -> list[str]:
 
 def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: QuoteRow | None,
            fx: FxBook, chart: Chart, mapping: Mapping, *, today: date) -> dict[str, Any]:
-    g = Grid(annual, (company.detail or {}).get("basis_events", ()), chart)
+    g = Grid(annual, (company.detail or {}).get("basis_events", ()), chart, kind=kind_in(company))
     if not g.years:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
     head: dict[str, Any] = {"company": company.name, "currency": company.currency}
```

Modify `src/valor/metrics/insurer.py`:

```diff
@@ -444,6 +444,113 @@ def parts_check(g: Grid, y: int) -> dict[str, Any] | None:
             "agrees": abs(total - Decimal(combined["value"])) <= allowed}
 
 
+# ---- the block of the analysis ---------------------------------------------------------------------------
+
+SERIES: dict[str, Callable[[Grid, int], Val]] = {
+    "insurance_revenue": lambda g, y: figure(g, "insurance_revenue", y),
+    "insurance_revenue_growth": revenue_growth,
+    "gross_written_premiums": lambda g, y: _recorded(g, "gross_written_premiums", y),
+    "written_premiums_growth": written_growth,
+    "underwriting_result": underwriting_result,
+    "underwriting_margin": underwriting_margin,
+    "underwriting_margin_after_other": underwriting_margin_after_other,
+    "combined_ratio": lambda g, y: _recorded(g, "combined_ratio", y),
+    "loss_ratio": lambda g, y: _recorded(g, "loss_ratio", y),
+    "expense_ratio": lambda g, y: _recorded(g, "expense_ratio", y),
+    "float": float_,
+    "float_cost": float_cost,
+    "past_claims_estimate": lambda g, y: _recorded(g, "past_claims_estimate", y),
+    "past_claims_points": past_claims_points,
+    "risk_adjustment_service_change": lambda g, y: _recorded(g, "risk_adjustment_service_change", y),
+    "investment_yield": investment_yield,
+    "owners_equity": owners_equity,
+    "insurer_roe": roe,
+    "book_per_share": book_per_share,
+    "tbv_per_share": equity.tbv_per_share,
+    "insurer_dividends": equity.dividends,
+    "insurer_payout": equity.payout,
+    "shares_outstanding_growth": share_growth,
+    "book_growth_with_dividends": book_growth_with_dividends,
+    "revenue_to_equity": revenue_to_equity,
+    "solvency_ratio": lambda g, y: _recorded(g, "solvency_ratio", y),
+    "solvency_ratio_unadjusted": solvency_ratio_unadjusted,
+    "solvency_without_deferred_tax": solvency_without_deferred_tax,
+    "valuation_adjustments": lambda g, y: _recorded(g, "valuation_adjustments", y),
+}
+# the rows that say their own basis: own_funds stands for the ratio without the adjustment by deferred taxes
+QUALIFIED = ("combined_ratio", "past_claims_estimate", "solvency_ratio", "solvency_ratio_unadjusted",
+             "own_funds")
+
+
+def comparable(years: list[int]) -> list[int]:
+    return [y for y in years if y >= FIRST]
+
+
+def _old_standard(g: Grid) -> dict[str, dict[str, Any]]:
+    """The years before the new standard, each figure as it was published then."""
+    out = {}
+    for y in (y for y in g.years if y < FIRST):
+        found = g.insurance.get(y, {})
+        premiums, provisions = found.get(filed.OLD_PREMIUMS), found.get(filed.OLD_PROVISIONS)
+        if (premiums is None and provisions is None
+                and g.v("total_equity", y).value is None and g.v("net_profit", y).value is None):
+            continue  # a year with none of the four: nothing to say of it
+        tag = {name: (Val(f"{name}@{y}", Decimal(raw), Status.OFFICIAL) if raw is not None
+                      else missing(f"{name}@{y}", NOT_TAGGED))
+               for name, raw in (("earned_premiums", premiums), ("technical_provisions", provisions))}
+        ratio = g.recorded("combined_ratio", y)
+        old = ratio is not None and ratio.get("qualifiers", {}).get("accounts") == "ifrs4"
+        out[str(y)] = {
+            "earned_premiums": tag["earned_premiums"].as_dict(),
+            "combined_ratio": (_recorded(g, "combined_ratio", y) if old else missing(
+                f"combined_ratio@{y}", "measure_not_recorded:combined_ratio")).as_dict(),
+            "technical_provisions": tag["technical_provisions"].as_dict(),
+            # total equity and consolidated profit: the split with the minorities is not read back there
+            "equity": g.v("total_equity", y).as_dict(),
+            "profit": g.v("net_profit", y).as_dict()}
+    return out
+
+
+def _minorities(g: Grid, y: int) -> bool:
+    total, owners = g.v("net_profit", y).value, equity.owners_profit(g, y).value
+    if total is None or owners is None or total <= 0:
+        return False
+    return total - owners > total * MINORITY_SHARE
+
+
+def _assets_for_sale(g: Grid, y: int) -> bool:
+    """Assets for sale at the closing; two filings that differ are not a zero."""
+    found = g.insurance.get(y, {})
+    name = filed.ASSETS_HELD_FOR_SALE
+    return name in found and (found[name] is None or Decimal(found[name]) != 0)
+
+
+def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
+    """``analysis["insurer"]``. ``shown``: the comparable years the report shows."""
+    every = comparable(g.years)
+    last = shown[-1]
+    checks = {str(y): found for y in shown if (found := combined_check(g, y)) is not None}
+    before, now = (g.recorded("risk_adjustment_confidence", y) for y in (last - 1, last))
+    fell = before is not None and now is not None and Decimal(now["value"]) < Decimal(before["value"])
+    return {
+        "years": [str(y) for y in shown],
+        "series": {name: {str(y): fn(g, y).as_dict() for y in shown} for name, fn in SERIES.items()},
+        "span": margin_span(g, every),
+        "qualifiers": {measure: {str(y): _qualifiers(g, measure, y) for y in shown} for measure in QUALIFIED},
+        "combined_checks": checks,
+        "solvency_checks": {str(y): found for y in shown if (found := solvency_check(g, y)) is not None},
+        "parts_checks": {str(y): found for y in shown if (found := parts_check(g, y)) is not None},
+        "tag_differences": tag_differences(g, shown),
+        "price": {"per": equity.per(g, last, m).as_dict(), "price_book": price_book(g, last, m).as_dict(),
+                  "price_tbv": equity.price_tbv(g, last, m).as_dict()},
+        "confidence_fall": {"from": before["value"], "to": now["value"]} if fell else None,
+        "comparable_years": len(every),
+        "minorities": _minorities(g, last),
+        "assets_held_for_sale": _assets_for_sale(g, last),
+        "old_standard": _old_standard(g),
+    }
+
+
 # ---- the acceptance test ---------------------------------------------------------------------------------
 
 LIMIT_MIXED = Decimal("0.5")  # insurance liabilities over all liabilities
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_block.py tests/test_printed.py tests/test_report_baseline.py tests/test_analysis.py tests/test_latest.py && .venv/bin/ruff check src tests` — expected: `341 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-9a`)

```toml
[[mutation]]
task = "ins-9a"
file = "src/valor/metrics/insurer.py"
old = "fell = before is not None and now is not None and Decimal(now[\"value\"]) < Decimal(before[\"value\"])"
new = "fell = before is not None and now is not None and Decimal(now[\"value\"]) <= Decimal(before[\"value\"])"
tests = ["tests/test_insurer_block.py"]
note = "the sentence of the confidence level only when it falls (D)"

[[mutation]]
task = "ins-9a"
file = "src/valor/metrics/insurer.py"
old = "return total - owners > total * MINORITY_SHARE"
new = "return total - owners > 0"
tests = ["tests/test_insurer_block.py"]
note = "the sentence of the minorities only above 10 % (D)"

[[mutation]]
task = "ins-9a"
file = "src/valor/metrics/insurer.py"
old = "old = ratio is not None and ratio.get(\"qualifiers\", {}).get(\"accounts\") == \"ifrs4\""
new = "old = ratio is not None"
tests = ["tests/test_insurer_block.py"]
note = "a ratio of the new standard is not a figure of the old one (F)"

[[mutation]]
task = "ins-9a"
file = "src/valor/metrics/insurer.py"
old = "return name in found and (found[name] is None or Decimal(found[name]) != 0)"
new = "return name in found and found[name] is not None and Decimal(found[name]) != 0"
tests = ["tests/test_insurer_block.py"]
note = "assets for sale in conflict are not a zero"

[[mutation]]
task = "ins-9a"
file = "src/valor/latest.py"
old = "chart, kind=kind_in(company)"
new = "chart"
tests = ["tests/test_insurer_block.py"]
note = "the Grid of latest is given the kind of an insurer"

[[mutation]]
task = "ins-9a"
file = "src/valor/metrics/insurer.py"
old = "and g.v(\"total_equity\", y).value is None and g.v(\"net_profit\", y).value is None):"
new = "):"
tests = ["tests/test_insurer_block.py"]
note = "a year with equity and profit is printed without the old tags (F)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/analysis.py src/valor/latest.py src/valor/metrics/insurer.py tests/test_insurer_block.py tests/test_printed.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the analysis of an insurer"
```

## Task 9b: What an insurer is not asked

**Cloud session:** yes.

**Files**

- Modify: `src/valor/kinds.py`
- Modify: `src/valor/latest.py`
- Modify: `src/valor/metrics/real_estate.py`
- Test: `tests/test_insurer_rule.py` (new)
- Test: `tests/test_chart_closure.py`
- Test: `tests/test_kinds.py`

**Interfaces**

- Consumes: Task 9a; `kinds.RuleOut`, `metrics.real_estate.rule_out`, `latest.market_ltm`.
- Produces: `kinds.INSURER_RULE_OUT` (free cash flow, capital employed, enterprise values, net debt, the generic equity ratios and the rows of sales), `RuleOut.evs` (the name the bank plan uses too: if it is already there, do not add it twice); the counts of a ruled out figure are ruled out too.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_rule.py`:

```python
"""What an insurer is not asked (spec of insurers, E)."""

from __future__ import annotations

from insurer_support import analysis

from valor import kinds
from valor.metrics.real_estate import rule_out_lines
from valor.reasons import explain

RULE = "insurer_kind_rule"


def test_the_free_cash_flow_the_enterprise_value_and_net_debt_are_refused_by_rule():
    found = analysis(price="10")
    series = found["series"]
    for group, name in (("cash", "fcf"), ("cash", "accruals"), ("returns", "roce"), ("returns", "roe"),
                        ("returns", "ebit_margin"), ("solidity", "net_debt"), ("solidity", "current_ratio"),
                        ("per_share", "payout")):
        cells = series[group][name].values()
        assert cells and all(c["reason"] == RULE and c["value"] is None for c in cells), name
    market = found["market"]
    assert all(c["reason"] == RULE for c in market["ev"].values()) and market["ev"]
    assert market["ratios"]["ev_ebit"]["reason"] == RULE
    assert all(c["reason"] == RULE for c in market["yields"].values())
    assert found["fcf_contrast"] is None
    assert "no es falta de datos" in explain(RULE) and "aseguradora" in explain(RULE)


def test_every_kind_with_a_rule_table_has_a_reason_the_report_reads():
    ruled = [s for s in kinds.SPECS.values() if s.rule_out is not None]
    assert kinds.SPECS["insurer"] in ruled
    assert all(explain(s.rule_out.reason) != s.rule_out.reason for s in ruled)


def test_an_insurer_has_no_sales_to_grow_or_to_keep_stable():
    found = analysis()
    series = found["series"]
    for group, name in (("returns", "net_margin"), ("growth", "revenue_yoy"), ("growth", "revenue_cagr3")):
        assert all(c["reason"] == RULE for c in series[group][name].values()), name
    assert all(part["reason"] == RULE for part in found["stability"]["revenue_growth"].values())
    assert found["counts"]["falling_revenue_years"]["reason"] == RULE


def test_the_latest_period_of_an_insurer_has_no_sales_either():
    lines = {name: {"current": None, "prior": None} for name in ("revenue", "gross_profit", "net_profit")}
    rule_out_lines(lines, kinds.SPECS["insurer"].rule_out)
    assert all(lines[name][side]["reason"] == RULE
               for name in ("revenue", "gross_profit") for side in ("current", "prior"))
    assert lines["net_profit"]["current"] is None
```

Modify `tests/test_chart_closure.py`:

```diff
@@ -175,7 +175,8 @@ READERS = ("analysis.py", "compare.py", "latest.py", "report.py", "discontinued.
 # breaks.py names the lines each accounting standard moves, only to cut a series there.
 SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py",
               "capexzero.py", "pdf/assemble.py", "pdf/labels.py", "sharecount.py", "keyfigures.py",
-              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "breaks.py", "printed.py")
+              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "breaks.py", "printed.py",
+              "kinds.py")  # it names lines only to rule their rows out for a kind
 
 # Reads that name no line id: each entry says where, and the lines it reads.
 DYNAMIC = {
```

Modify `tests/test_kinds.py`:

```diff
@@ -67,7 +67,8 @@ TABLE = {
         qualifiers=("perimeter",), pending_code="bank_check_pending", dividends_from_tag=False,
         insurance=False),
     "insurer": kinds.KindSpec(
-        id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer", **FINANCE,
+        id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer",
+        **{**FINANCE, "rule_out": kinds.INSURER_RULE_OUT},
         groups=(("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital")),
         qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, insurance=True),
 }
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_rule.py` — expected: `4 failed`

- [ ] **Step 3: implement**

Modify `src/valor/kinds.py`:

```diff
@@ -38,6 +38,7 @@ class RuleOut:
     ratios: tuple[str, ...] = ()  # the market ratios
     yields_kept: str | None = None  # a yield is still shown when its name starts so...
     yields_ruled: str | None = None  # ...and does not start so
+    evs: bool = False  # the enterprise values too, not only what is divided by them
 
 
 # spec of real estate, D5
@@ -61,6 +62,28 @@ PROPERTY_RULE_OUT = RuleOut(frozenset({
     yields_kept="fcf_simple_", yields_ruled="fcf_simple_yield_conservative_")
 
 
+# spec of insurers, E: what an insurer is not asked, and the two figures it gives on its own basis
+INSURER_RULE_OUT = RuleOut(frozenset({
+    # no free cash flow: the cash is premiums collected for claims not yet paid
+    "capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases", "fcf_simple",
+    "fcf_simple_before_leases", "wc_change", "fcf_simple_ex_wc", "fcf_minus_sbc", "fcf_yield_ltm",
+    "fcf_before_split", "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
+    "fcf_normalised_total_capex_before_leases", "cash_conversion", "accruals", "capex_revenue", "sbc_revenue",
+    # investments are part of the business, and there is no capital employed apart from customers' money
+    "gross_margin", "ebit_margin", "roce", "roic", "roic_with_leases", "ev_ebit",
+    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
+    # the investments are not spare cash, and the balance sheet is not split current and not current
+    "net_debt", "net_debt_with_noncurrent_securities", "net_debt_ebit", "net_debt_leases_ebit",
+    "ebit_without_leases", "net_debt_ebit_ex_leases", "net_debt_own_cash", "net_debt_own_cash_ebit",
+    "interest_cover", "interest_cover_paid", "current_ratio",
+    # one figure of each: these are in the table of the insurer, on its own equity and with its coupon
+    "roe", "payout", "dps_over_eps",
+    # no sales: the revenue of the insurance contracts has its own rows in the table of the insurer
+    "revenue", "gross_profit", "ebit", "net_margin", "net_profit_attrib_margin", "revenue_yoy",
+    "revenue_cagr3", "revenue_cagr5", "revenue_cagr10", "revenue_growth", "falling_revenue_years"}),
+    reason="insurer_kind_rule", ratios=("ev_ebit",), evs=True)
+
+
 @dataclass(frozen=True)
 class KindSpec:
     """One kind, question by question. A field left at its default is what a company with measures of its own
@@ -107,6 +130,7 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              intangibles_total=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
              pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True,
+             rule_out=INSURER_RULE_OUT,
              insurance=True),
 )}
 
```

Modify `src/valor/latest.py`:

```diff
@@ -494,6 +494,9 @@ def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date
         "ev_with_leases": ev_leases,
         "fcf_yield_ltm": (missing("fcf_yield_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                           mk.fcf_yield("fcf_yield_ltm", ltm["fcf_before_split"], ev_leases))}
+    if ruled and ruled.evs:
+        for name in ("adjusted_ev", "ev_with_leases"):
+            out[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL)
     price = {"price": m.price.as_dict()} if m.price.value is not None else {}  # with its age
     return _relabel({"per_share_guard": m.guard, "shares": m.shares.as_dict(), **price,
                      **{k: v.as_dict() for k, v in out.items()}})
```

Modify `src/valor/metrics/real_estate.py`:

```diff
@@ -482,10 +482,14 @@ def rule_out(out: dict[str, Any], table: RuleOut = PROPERTY_RULE_OUT) -> None:
     groups = [*out["averages"].values(),
               *(cells for name, cells in out["stability"].items() if name in table.measures),
               *(windows for name, windows in out["fcf_cash_means"].items() if name in table.measures)]
+    for name in table.measures & out["counts"].keys():
+        _ruled(out["counts"], name, table.reason)
     own = market.get("own_cash")
     for block_ in (market, own) if own else (market,):
         for ratio in table.ratios:
             _ruled(block_["ratios"], ratio, table.reason)
+        for key in block_["ev"] if table.evs else ():
+            _ruled(block_["ev"], key, table.reason)
         for key in block_["yields"]:
             kept = table.yields_kept is not None and key.startswith(table.yields_kept) and not (
                 table.yields_ruled is not None and key.startswith(table.yields_ruled))
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_rule.py tests/test_kinds.py tests/test_insurer_block.py tests/test_report_baseline.py tests/test_analysis.py tests/test_latest.py && .venv/bin/ruff check src tests` — expected: `238 passed`, `All checks passed!`

Run: `$T tests/test_chart_closure.py` — expected: `6 passed`. The rows of sales are chart lines, and `kinds.py` names them only to rule them out: it joins `SUPPORTERS` in that test.

- [ ] **Step 5: mutation rows** (`--task ins-9b`)

```toml
[[mutation]]
task = "ins-9b"
file = "src/valor/kinds.py"
old = "\"roe\", \"payout\", \"dps_over_eps\","
new = "\"payout\", \"dps_over_eps\","
tests = ["tests/test_insurer_rule.py"]
note = "there is one return on equity, that of the table of the insurer (E)"

[[mutation]]
task = "ins-9b"
file = "src/valor/kinds.py"
old = "ratios=(\"ev_ebit\",), evs=True)"
new = "ratios=(\"ev_ebit\",), evs=False)"
tests = ["tests/test_insurer_rule.py"]
note = "the enterprise values are ruled out too (E)"

[[mutation]]
task = "ins-9b"
file = "src/valor/kinds.py"
old = "\"revenue\", \"gross_profit\", \"ebit\", \"net_margin\","
new = "\"gross_profit\", \"ebit\", \"net_margin\","
tests = ["tests/test_insurer_rule.py"]
note = "an insurer has no row of sales (E)"

[[mutation]]
task = "ins-9b"
file = "src/valor/metrics/real_estate.py"
old = "_ruled(out[\"counts\"], name, table.reason)"
new = "pass"
tests = ["tests/test_insurer_rule.py"]
note = "a count of a ruled out figure is ruled out too (E)"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/kinds.py src/valor/latest.py src/valor/metrics/real_estate.py tests/test_chart_closure.py tests/test_insurer_rule.py tests/test_kinds.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: what an insurer is not asked"
```

## Task 10: The first page

**Cloud session:** yes.

**Files**

- Modify: `src/valor/keyfigures.py`
- Modify: `src/valor/report.py`
- Test: `tests/test_insurer_first_page.py` (new)
- Test: `tests/test_kinds.py`

**Interfaces**

- Consumes: Tasks 9b and 12; `keyfigures.Choice`, `keyfigures.FIRST_PAGES`, `printed.qualifiers_es`, `report.summary_figures`.
- Produces: `FIRST_PAGES["insurer"]`, the twelve rows of spec D, each there even when it is a gap; `report.INSURER_BLOCK = "insurer"`; `keyfigures.basis_es(analysis, measure, given)` (a solo figure names the listed company); the fixed sentences under the table, the two of solvency only on the basis of the ratio of the page, and the words of `_insurer_glosses`, each only beside its figure.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_first_page.py`:

```python
"""The first page of an insurer and its fixed sentences (spec of insurers, D)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from insurer_support import SOLO, YEARS, analysis, record, records

from valor import report

LABELS = ["Precio / valor contable", "Rentabilidad sobre el patrimonio",
          "PER, con el beneficio entre las acciones", "Margen técnico, neto de reaseguro",
          "Margen técnico medio de 2022–2025 (el peor año, 2023: -6,4 %)",
          "Ratio combinado, según la empresa",
          "Coste del dinero de los asegurados",
          "Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos",
          "Rentabilidad de las inversiones", "Ratio de solvencia", "Pagado en el año / beneficio",
          "Acciones en circulación, variación anual"]


def page(**given):
    return report.summary_figures(analysis(**given))


def rows(text):
    return [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| ")][1:]


def test_every_row_is_there_whatever_is_missing():
    found = rows(page(entries=[], changed={"ifrs-full:InsuranceRevenue": {y: "drop" for y in YEARS}}))
    # thirteen: nobody has said whether there are costs of insuring outside the service result
    assert len(found) == 13 and found[0] == LABELS[0]
    assert found[5] == "Margen técnico medio de los años comparables, y el peor"


def test_the_rows_of_the_spec_in_order_with_the_qualifiers_beside_the_figure():
    found = rows(page())
    assert len(found) == len(LABELS)
    for label, expected in zip(found, LABELS, strict=True):
        assert label.startswith(expected), (label, expected)
    assert found[7].endswith("(antes de reaseguro; la empresa no da la parte del reaseguro)")
    assert "perímetro individual" in found[9]


def test_the_sentences_are_there_only_when_true():
    text = page()
    assert report.CYCLE_SENTENCE in text and report.NEGATIVE_COST_SENTENCE in text  # cost -17 %, T = 120
    for absent in (report.OLD_STANDARD_SENTENCE, report.MINORITIES_SENTENCE, "nivel de confianza",
                   "medidas transitorias", "impuestos diferidos"):
        assert absent not in text, absent
    # the loss is proved by the recorded figure of the reinsurance: there is none that year
    extra = [record("insurance_finance_result", 2025, 200, rates="excluded"),
             record("reinsurance_result", 2025, 0)]
    loss = page(entries=records(extra=extra),
                changed={"ifrs-full:InsuranceServiceResult": {2025: -20},
                         "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued": {2025: 1320}})
    assert report.NEGATIVE_COST_SENTENCE not in loss  # negative cost, but no profit of underwriting


def test_the_solvency_and_confidence_sentences():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("solvency_ratio_unadjusted", 2025, D("1.5"), **own),
             record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30),
             record("valuation_adjustments", 2025, -2_000_000),
             record("risk_adjustment_confidence", 2024, "0.75"),
             record("risk_adjustment_confidence", 2025, "0.65")]
    text = page(entries=records(extra=extra))
    assert "sin ellas sería del 150 %" in text
    assert "Sin el ajuste por impuestos diferidos el ratio de solvencia sería del 167 %." in text
    assert "bajó del 75 % al 65 %" in text and "-2,0 millones de EUR" in text
    none = page(entries=records(extra=[record("solvency_ratio_unadjusted", 2025, effect="absent")]))
    assert "medidas transitorias" not in none


def test_payout_says_dividends_only_until_buybacks_are_answered():
    text = page(entries=records(without=[("share_repurchases", 2025)]))
    assert "Pagado en el año / beneficio (solo dividendos)" in text


@pytest.mark.parametrize(("held", "said"), [(0, False), (90, True), (None, True)])
def test_what_is_for_sale_is_said_beside_the_tangible_book_value(held, said):
    concept = "ifrs-full:NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSale"
    text = page(lines={"goodwill": [10, 10, 10, 10]}, changed={concept: {2025: held}})
    assert (report.FOR_SALE_SENTENCE in text) is said


def test_minorities_above_a_tenth_of_the_profit_are_said():
    lines = {"net_profit": [60, -10, 80, 120]}  # the owners keep 90 of 120
    assert report.MINORITIES_SENTENCE in page(lines=lines)


@pytest.mark.parametrize(("page_basis", "other"), [
    ({"perimeter": "solo"}, {"perimeter": "group"}), ({"perimeter": "group"}, {"perimeter": "solo"}),
    ({}, {"model": "internal"}), ({}, {"as_of": "2024-12-31"})])
def test_a_solvency_figure_of_another_basis_gets_no_sentence(page_basis, other):
    header = {**SOLO, "as_of": "2025-12-31", **page_basis}
    figures = {**header, **other}
    extra = [record("solvency_ratio", 2025, D(2), figure="200", **header),
             record("solvency_ratio_unadjusted", 2025, D("1.5"), **figures),
             record("own_funds", 2025, 300, **figures), record("solvency_requirement", 2025, 150, **figures),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    text = page(entries=records(extra=extra))
    assert "medidas transitorias" not in text and "impuestos diferidos" not in text


def test_the_words_of_the_page_are_explained_only_beside_their_figures():
    glosses = (report.MARGIN_GLOSS, f"Siniestros de años anteriores, {report.PAST_CLAIMS_SIGN}.",
               report.SOLVENCY_GLOSS)
    text = page()
    for line in glosses:
        assert line in text, line
    assert report.COMBINED_GLOSS not in text  # nobody recorded a combined ratio
    empty = page(entries=[], changed={"ifrs-full:InsuranceRevenue": {y: "drop" for y in YEARS}})
    for line in glosses:
        assert line not in empty, line


@pytest.mark.parametrize(("reinsurance", "said"), [("net", True), ("costs", False)])
def test_net_on_both_sides_is_explained_where_the_ratio_says_it(reinsurance, said):
    ratio = record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance=reinsurance,
                   discounted="yes", accounts="ifrs17", denominator="accounts", other_expenses="out")
    text = page(entries=records(extra=[ratio]))
    assert report.COMBINED_GLOSS in text and (report.NET_GLOSS in text) is said


def test_a_solo_ratio_names_its_company_and_a_group_one_does_not():
    assert "perímetro individual, de Aseguradora Ejemplo" in page()
    group = record("solvency_ratio", 2025, D(2), figure="200", perimeter="group", model="standard",
                   as_of="2025-12-31")
    text = page(entries=records(extra=[group]))
    assert "perímetro del grupo" in text and "de Aseguradora Ejemplo" not in text
```

Modify `tests/test_kinds.py`:

```diff
@@ -230,7 +230,7 @@ def test_the_ficha_names_a_bank():
 
 
 def test_the_first_page_is_chosen_by_the_block_of_the_analysis(monkeypatch):
-    assert set(FIRST_PAGES) == {"real_estate"}
+    assert set(FIRST_PAGES) == {"real_estate", "insurer"}
     monkeypatch.setitem(FIRST_PAGES, "bank", lambda analysis, money, ratio, shares: ["the bank's page"])
     assert key_rows({"bank": {"rows": 1}}) == ["the bank's page"]
 
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_first_page.py` — expected: `13 failed, 4 passed`

- [ ] **Step 3: implement**

Modify `src/valor/keyfigures.py`:

```diff
@@ -18,7 +18,9 @@ from typing import Any
 from valor import reasons
 from valor.calc import missing
 from valor.marks import split_mark
+from valor.metrics.equity import ONLY_DIVIDENDS
 from valor.model import Status
+from valor.printed import qualifier_defs, qualifiers_es
 from valor.reasons import year_ranges
 
 FALLBACK_NOTE = "{preferred} no está disponible ({why}): se muestra {shown}"
@@ -431,8 +433,74 @@ def real_estate_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]],
     return rows
 
 
+def _percent(value: str) -> str:
+    return f"{Decimal(value) * 100:.1f}".replace(".", ",") + " %"
+
+
+def basis_es(analysis: dict[str, Any], measure: str, given: dict[str, str]) -> str:
+    """The qualifiers of a record as they are printed. A solo figure names the company it is of: the listed
+    one, never a subsidiary."""
+    said = qualifiers_es({"measure": measure, "qualifiers": given})
+    solo = qualifier_defs()["perimeter"].choices["solo"]
+    return said.replace(solo, f"{solo}, de {analysis['company']}")
+
+
+def _said_so(analysis: dict[str, Any], measure: str, year: str) -> str:
+    """The qualifiers of a record as they are printed, in brackets; nothing without a record."""
+    given = analysis["insurer"]["qualifiers"].get(measure, {}).get(year) or {}
+    said = basis_es(analysis, measure, given) if given else ""
+    return f" ({said})" if said else ""
+
+
+def insurer_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str],
+                 ratio: Callable[[Any], str], shares: Callable[[Any], str]) -> list[Choice]:
+    """The first page of an insurer (spec of insurers, D): every row there, whatever is missing."""
+    block, last = analysis["insurer"], str(analysis["latest_balance"]["fiscal_year"])
+
+    def cell(name: str) -> dict[str, Any] | None:
+        return block["series"][name].get(last)
+
+    span, price = block["span"], block["price"]
+    if span["worst_year"] is not None:
+        span_label = (f"Margen técnico medio de {span['first']}–{span['last']} (el peor año, "
+                      f"{span['worst_year']}: {_percent(span['worst']['value'])})")
+    else:
+        span_label = "Margen técnico medio de los años comparables, y el peor"
+    payout = cell("insurer_payout")
+    only = payout is not None and ONLY_DIVIDENDS in payout.get("notes", ())
+    rows = [
+        Choice("Precio / valor contable", "times", price["price_book"], short="precio / valor contable"),
+        Choice("Rentabilidad sobre el patrimonio", "pct", cell("insurer_roe"), short="ROE"),
+        Choice("PER, con el beneficio entre las acciones", "times", price["per"], short="PER"),
+        Choice("Margen técnico, neto de reaseguro", "pct", cell("underwriting_margin"),
+               short="margen técnico"),
+    ]
+    after = cell("underwriting_margin_after_other")
+    if after is not None and after.get("reason") != "non_attributable_absent":
+        rows.append(Choice("Margen técnico, tras los gastos de asegurar de fuera del servicio", "pct", after,
+                           short="margen tras otros gastos"))
+    rows += [
+        Choice(span_label, "pct", span["margin"], short="margen de los años comparables"),
+        Choice("Ratio combinado, según la empresa" + _said_so(analysis, "combined_ratio", last), "pct",
+               cell("combined_ratio"), short="ratio combinado"),
+        Choice("Coste del dinero de los asegurados", "pct", cell("float_cost"), short="coste del dinero"),
+        Choice("Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos"
+               + _said_so(analysis, "past_claims_estimate", last), "pct", cell("past_claims_points"),
+               short="siniestros de años anteriores"),
+        Choice("Rentabilidad de las inversiones", "pct", cell("investment_yield"), short="inversiones"),
+        Choice("Ratio de solvencia" + _said_so(analysis, "solvency_ratio", last), "pct",
+               cell("solvency_ratio"), short="solvencia"),
+        Choice("Pagado en el año / beneficio" + (" (solo dividendos)" if only else ""), "pct", payout,
+               short="reparto"),
+        Choice("Acciones en circulación, variación anual", "pct", cell("shares_outstanding_growth"),
+               short="acciones"),
+    ]
+    return rows
+
+
 # a kind with a first page of its own: the key of its block in the analysis -> the rows of that page
-FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows}
+FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows,
+                                                       "insurer": insurer_rows}
 
 
 def key_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str] | None = None,
```

Modify `src/valor/report.py`:

```diff
@@ -37,6 +37,7 @@ from valor.keyfigures import (  # noqa: F401  (re-exported)
     WHOLE_CASH,
     WINDOW_NOMINAL,
     _float_cells,
+    basis_es,
     ev_dates_note,
     first_stored_year,
     has_client_funds,
@@ -702,6 +703,108 @@ def printed_tables(analysis: dict[str, Any]) -> dict[str, str]:
                  text_columns=(3, 4, 5), wrap=PRINTED_WRAP)
 
 
+CYCLE_SENTENCE = "Con menos de cinco años comparables no se puede hablar de un ciclo."
+NEGATIVE_COST_SENTENCE = ("Un coste negativo quiere decir que la empresa ganó dinero asegurando, además de "
+                          "tener el dinero de los asegurados.")
+CONFIDENCE_SENTENCE = ("El nivel de confianza de las provisiones bajó del {before} % al {after} %. El "
+                       "informe no dice cuánto del resultado viene de ahí.")
+OLD_STANDARD_SENTENCE = ("Las cifras de 2022 y anteriores publicadas con la norma antigua no se comparan con "
+                         "estas.")
+TRANSITIONALS_SENTENCE = ("El ratio de solvencia usa medidas transitorias o de ajuste; sin ellas sería del "
+                          "{ratio} %.")
+MINORITIES_SENTENCE = ("El margen y el dinero de los asegurados son de todo el grupo; el beneficio, el "
+                       "patrimonio y el precio, de los accionistas de la dominante. Los minoritarios se "
+                       "llevan más del 10 % del beneficio: no son de la misma gente.")
+FOR_SALE_SENTENCE = ("Hay activos mantenidos para la venta: el inmovilizado intangible que haya dentro de "
+                     "ellos no se resta del valor contable tangible.")
+DEFERRED_TAX_SENTENCE = "Sin el ajuste por impuestos diferidos el ratio de solvencia sería del {ratio} %."
+UNREALISED_SENTENCE = ("Ganancias o pérdidas todavía sin pasar por resultados, dentro del patrimonio: "
+                       "{amount} millones de {currency}.")
+
+
+def _insurer_sentences(analysis: dict[str, Any]) -> list[str]:
+    """The fixed sentences of the first page of an insurer (spec D), each only when it is true."""
+    block = analysis.get(INSURER_BLOCK)
+    if not block:
+        return []
+    last = str(analysis["latest_balance"]["fiscal_year"])
+
+    def number(name: str) -> Decimal | None:
+        value = (block["series"][name].get(last) or {}).get("value")
+        return None if value is None else Decimal(value)
+
+    out = []
+    if block["comparable_years"] < 5:
+        out.append(CYCLE_SENTENCE)
+    cost, result = number("float_cost"), number("underwriting_result")
+    if cost is not None and cost < 0 and result is not None and result > 0:
+        out.append(NEGATIVE_COST_SENTENCE)
+    if fall := block["confidence_fall"]:
+        out.append(CONFIDENCE_SENTENCE.format(before=spanish(Decimal(fall["from"]) * 100, 0),
+                                              after=spanish(Decimal(fall["to"]) * 100, 0)))
+    if block["old_standard"]:
+        out.append(OLD_STANDARD_SENTENCE)
+    ratio, without = number("solvency_ratio"), number("solvency_ratio_unadjusted")
+
+    def same_basis(measure: str) -> bool:
+        """The perimeter, the model and the date of ``measure`` are those of the ratio of the page."""
+        said = block["qualifiers"]
+        return ratio is not None and said[measure].get(last) == said["solvency_ratio"].get(last)
+
+    if without is not None and same_basis("solvency_ratio_unadjusted") and without != ratio:
+        out.append(TRANSITIONALS_SENTENCE.format(ratio=spanish(without * 100, 0)))
+    if block["minorities"]:
+        out.append(MINORITIES_SENTENCE)
+    if block["assets_held_for_sale"] and number("tbv_per_share") is not None:
+        out.append(FOR_SALE_SENTENCE)
+    if (taxed := number("solvency_without_deferred_tax")) is not None and same_basis("own_funds"):
+        out.append(DEFERRED_TAX_SENTENCE.format(ratio=spanish(taxed * 100, 0)))
+    if (unrealised := number("valuation_adjustments")) is not None:
+        out.append(UNREALISED_SENTENCE.format(amount=spanish(unrealised / 1_000_000, 1),
+                                              currency=analysis["currency"]))
+    return out
+
+
+PAST_CLAIMS_SIGN = ("positivo: se había reservado de más y suma al resultado; negativo: se reservó de menos "
+                    "y resta")
+RISK_ADJUSTMENT_SIGN = "Ajuste por riesgo, positivo: suma al resultado; negativo: resta."
+# what a reader who does not know insurance needs under each figure of the first page: no verdict in them
+MARGIN_GLOSS = ("Margen técnico: lo que queda de cada 100 de ingresos por seguro después de los siniestros, "
+                "los gastos del servicio y el reaseguro, sin contar las inversiones; el medio divide el "
+                "resultado de todos esos años entre sus ingresos.")
+COMBINED_GLOSS = ("Ratio combinado: siniestros y gastos por cada 100 de ingresos, con la definición de la "
+                  "empresa; por debajo del 100 %, asegurar deja margen antes de las inversiones.")
+NET_GLOSS = ("«Neto de reaseguro en los dos lados»: la parte del reaseguro se descuenta de los ingresos y de "
+             "los siniestros.")
+SOLVENCY_GLOSS = ("Ratio de solvencia: fondos propios entre el capital que exige la norma; el 100 % es el "
+                  "mínimo.")
+
+
+def _insurer_glosses(analysis: dict[str, Any]) -> list[str]:
+    """What the words of the first page of an insurer mean, each only when its figure is there."""
+    block = analysis.get(INSURER_BLOCK)
+    if not block:
+        return []
+    last = str(analysis["latest_balance"]["fiscal_year"])
+
+    def there(name: str) -> bool:
+        return (block["series"][name].get(last) or {}).get("value") is not None
+
+    out = []
+    if there("underwriting_margin") or block["span"]["margin"].get("value") is not None:
+        out.append(MARGIN_GLOSS)
+    if there("combined_ratio"):
+        out.append(COMBINED_GLOSS)
+        if block["qualifiers"]["combined_ratio"].get(last, {}).get("reinsurance") == "net":
+            out.append(NET_GLOSS)
+    if there("past_claims_points"):
+        out.append(f"Siniestros de años anteriores, {PAST_CLAIMS_SIGN}.")
+    if there("solvency_ratio"):
+        out.append(SOLVENCY_GLOSS)
+    return out
+
+
+# the rows whose basis is said under the table: (row of the table, measure it takes its qualifiers from)
 def summary_figures(analysis: dict[str, Any]) -> str:
     last = str(analysis["latest_balance"]["fiscal_year"])
     choices = key_rows(analysis, lambda cell: _amount(cell, analysis["currency"]),
@@ -725,7 +828,8 @@ def summary_figures(analysis: dict[str, Any]) -> str:
     extra = [*([QUALITY_LINE + quality] if quality else []),
              *_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),
              *basis_extra(years, analysis, (c.cell for c in choices)),
-             *_summary_funds_notes(analysis), *_real_estate_sentences(analysis)]
+             *_summary_funds_notes(analysis), *_real_estate_sentences(analysis),
+             *_insurer_sentences(analysis), *_insurer_glosses(analysis)]
     return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                  notes, extra)
 
@@ -1631,6 +1735,7 @@ UNUSED_OVERRIDE = "no se usa en una inmobiliaria"
 
 # (id in the answer of ``analyse``, label, how it is shown)
 REAL_ESTATE = "real_estate"
+INSURER_BLOCK = "insurer"
 OWNER_RETURNS = ("result_on_property",)
 MIXED_RETURNS = ("rent_yield", "development_return")
 # the two figures of the block at today's price
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_first_page.py tests/test_kinds.py tests/test_keyfigures.py tests/test_report_baseline.py && .venv/bin/ruff check src tests` — expected: `123 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-10`)

```toml
[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if block[\"comparable_years\"] < 5:"
new = "if block[\"comparable_years\"] < 3:"
tests = ["tests/test_insurer_first_page.py"]
note = "under five comparable years there is no cycle (D)"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if cost is not None and cost < 0 and result is not None and result > 0:"
new = "if cost is not None and cost < 0:"
tests = ["tests/test_insurer_first_page.py"]
note = "the sentence of a negative cost only with a profit of underwriting (D)"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if block[\"minorities\"]:"
new = "if False:"
tests = ["tests/test_insurer_first_page.py"]
note = "what is of the whole group is said"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if block[\"assets_held_for_sale\"] and number(\"tbv_per_share\") is not None:"
new = "if False:"
tests = ["tests/test_insurer_first_page.py"]
note = "intangibles held for sale are not subtracted, and it is said"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "return ratio is not None and said[measure].get(last) == said[\"solvency_ratio\"].get(last)"
new = "return True"
tests = ["tests/test_insurer_first_page.py"]
note = "a solvency sentence only on the basis of the ratio of the page"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if block[\"qualifiers\"][\"combined_ratio\"].get(last, {}).get(\"reinsurance\") == \"net\":"
new = "if True:"
tests = ["tests/test_insurer_first_page.py"]
note = "a gloss of net on both sides only when the ratio is so"

[[mutation]]
task = "ins-10"
file = "src/valor/report.py"
old = "if there(\"past_claims_points\"):"
new = "if True:"
tests = ["tests/test_insurer_first_page.py"]
note = "a gloss only beside its figure"

[[mutation]]
task = "ins-10"
file = "src/valor/keyfigures.py"
old = "return said.replace(solo, f\"{solo}, de {analysis['company']}\")"
new = "return said"
tests = ["tests/test_insurer_first_page.py"]
note = "a solo figure names the listed company"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/keyfigures.py src/valor/report.py tests/test_insurer_first_page.py tests/test_kinds.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the first page of an insurer"
```

## Task 11: The tables

**Cloud session:** yes.

**Files**

- Modify: `src/valor/cli.py`
- Modify: `src/valor/report.py`
- Test: `tests/test_insurer_tables.py` (new)
- Test: `tests/test_report.py`

**Interfaces**

- Consumes: Tasks 9b, 10, 12; `report.metric_groups`, `paged` (its `row_extra` keeps a row's basis with the part that holds it), `table`, `Notes`.
- Produces: tables `metrics_insurer` (with the lines of `insurer_check_lines(analysis)` under it: each recorded figure that replaced a different tag, with both amounts, and what the arithmetic says of the printed ratios) and `old_standard`, both in `TABLE_ORDER`; `old_standard_tables(analysis)`; `named_by_kind`, which names the rule of an insurer where the property one was named; `insurer_row_lines(analysis, years)` (the basis of each row, year by year; the sign of the risk adjustment), the note of what 2022 is, `without_sales_lines(accounts, kind)` with `NO_SALES_NOTE`, and an identity without the cash of an enterprise value.

**Changes of standard are cut by figure** (the base, `breaks.on_new_basis`: by the standard of the report each figure comes from). `old_standard` needs nothing more for it: what an insurer stores for 2021 and before comes only from reports on the old standard, and what it stores for 2022 on only from reports on the new one (Task 2, `insurer.clean`), so the year and the report give the same boundary. A perimeter change is said under each metrics table by the base (`perimeter_extra`), this one included: keep that branch when merging.

- [ ] **Step 1: write the failing tests** (the last hunk pins the new rows in `tests/test_report.py`)

Create `tests/test_insurer_tables.py`:

```python
"""The tables of an insurer's report (spec of insurers, D and F)."""

from __future__ import annotations

import re
from decimal import Decimal as D

import pytest
from insurer_support import INSURER, SOLO, YEARS, analysis, record, records

from valor import insurer as filed
from valor import report
from valor.realestate import Kind


def tables(**given):
    found = analysis(**given)
    out = {**report.metrics_tables(found), **report.old_standard_tables(found),
           **report.market_tables(found), **report.printed_tables(found)}
    out["metrics_insurer"] = whole(out)
    return out


def whole(found: dict[str, str]) -> str:
    """The table of the insurer, all its parts together."""
    return "\n".join(text for name, text in found.items() if name.startswith("metrics_insurer"))


def test_the_table_of_the_insurer_has_a_column_for_each_comparable_year():
    text = tables()["metrics_insurer"]
    assert "| Métrica | 2022 | 2023 | 2024 | 2025 |" in text
    for label in ("Margen técnico", "Coste de ese dinero", "Dinero de los asegurados", "Ratio de solvencia"):
        assert f"| {label} |" in text, label


def test_a_general_company_has_no_table_of_insurer_and_an_insurer_names_its_rule():
    found = report.named_by_kind(tables(), analysis())
    assert "old_standard" not in found
    assert "No se muestran, por regla, en una aseguradora:" in found["market"]
    assert not any("empresa inmobiliaria" in text or "inmobiliaria:" in text for text in found.values())
    assert any(name.startswith("printed_measures") for name in found)


def test_under_the_table_what_the_arithmetic_says_of_the_ratios():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance="net", discounted="yes",
                    accounts="ifrs17", denominator="accounts", other_expenses="out"),
             record("own_funds", 2025, 301, figure="301", **own),
             record("solvency_requirement", 2025, 150, figure="150", **own)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "Ratio combinado 2025: la cifra sale con: reaseguro solo en los costes (sin probar: " in text
    assert "La aritmética no demuestra qué definición usa la empresa (2025)." not in text
    said = "no sale de los fondos propios entre el capital obligatorio: impreso 200 %, calculado 201 %"
    assert said in text


def test_a_record_that_replaces_a_tag_is_said_with_both_figures():
    extra = [record("insurance_service_expenses", 2025, 1_200_000_000)]
    text = tables(entries=records(extra=extra), changed={filed.EXPENSES: {2025: 1_160_000_000}})
    assert ("Gastos del servicio de seguro 2025: cuenta la cifra anotada, 1.200,0 millones de EUR; la "
            "etiqueta del informe dice 1.160,0.") in text["metrics_insurer"]


def test_a_ratio_over_a_base_nobody_recorded_is_said_to_be_unproved():
    ratio = record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance="net", discounted="yes",
                   accounts="ifrs17", denominator="own", other_expenses="out")  # its own base, not recorded
    text = tables(entries=records(extra=[ratio]))["metrics_insurer"]
    assert "La aritmética no demuestra qué definición usa la empresa (2025)." in text


def combined(year: int, reinsurance: str = "net"):
    return record("combined_ratio", year, D("0.908"), figure="90.8", reinsurance=reinsurance, discounted="no",
                  accounts="ifrs17", denominator="accounts", other_expenses="out")


def test_a_row_says_its_basis_once_and_a_change_of_basis_year_by_year():
    constant = tables(entries=records(extra=[combined(y) for y in YEARS]))["metrics_insurer"]
    assert "Ratio combinado, 2022-2025: neto de reaseguro en los dos lados; sin descuento" in constant
    assert "Siniestros de años anteriores, 2022-2025: antes de reaseguro" in constant
    assert "Ratio de solvencia, 2022-2025: " in constant  # its date moves each year, its basis does not
    changed = tables(entries=records(extra=[combined(2022, "gross"), combined(2025)]))["metrics_insurer"]
    assert ("Ratio combinado cambia de base y las cifras de bases distintas no se comparan. 2022: bruto de "
            "reaseguro") in changed
    assert ". 2025: neto de reaseguro en los dos lados" in changed


def test_a_solvency_figure_of_another_perimeter_stays_in_the_table_with_its_own():
    header = {**SOLO, "as_of": "2025-12-31"}
    group = {**header, "perimeter": "group"}
    extra = [record("solvency_ratio", 2025, D(2), figure="200", **header),
             record("solvency_ratio_unadjusted", 2025, D("1.5"), **group),
             record("own_funds", 2025, 300, **group), record("solvency_requirement", 2025, 150, **group),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    table = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "150,0 %" in table and "166,7 %" in table
    assert "Solvencia sin medidas transitorias ni de ajuste, 2025: perímetro del grupo" in table
    assert "Solvencia sin el ajuste por impuestos diferidos, 2025: perímetro del grupo" in table


def test_under_the_table_the_signs_and_what_2022_is():
    text = tables()["metrics_insurer"]
    assert f"Siniestros de años anteriores, {report.PAST_CLAIMS_SIGN}." in text
    assert report.FIRST_YEAR_NOTE in text
    assert report.RISK_ADJUSTMENT_SIGN not in text  # nobody recorded it
    adjusted = records(extra=[record("risk_adjustment_service_change", 2025, 5, effect="raises")])
    assert report.RISK_ADJUSTMENT_SIGN in tables(entries=adjusted)["metrics_insurer"]


@pytest.mark.parametrize(("expense", "said"), [("21.0", False), ("21.2", True)])
def test_the_two_parts_that_do_not_add_to_the_combined_ratio_are_said(expense, said):
    parts = [record("combined_ratio", 2025, D("0.926"), figure="92.6", reinsurance="net", discounted="no",
                    accounts="ifrs17", denominator="accounts", other_expenses="out"),
             record("loss_ratio", 2025, D("0.716"), figure="71.6"),
             record("expense_ratio", 2025, D(expense) / 100, figure=expense)]
    text = tables(entries=records(extra=parts))["metrics_insurer"]
    assert ("La siniestralidad y los gastos de 2025 suman" in text) is said
    if said:
        assert "suman 92,8 % y el ratio combinado impreso es 92,6 %: no cuadran." in text


def test_a_part_on_another_basis_is_not_added_up():
    parts = [combined(2025), record("loss_ratio", 2025, D("0.5"), figure="50.0", reinsurance="gross"),
             record("expense_ratio", 2025, D("0.2"), figure="20.0")]
    assert "no cuadran" not in tables(entries=records(extra=parts))["metrics_insurer"]


def test_no_screen_of_an_insurer_prints_the_id_of_a_measure():
    gone = ("investment_result", "invested_assets", "insurance_finance_result", "past_claims_estimate",
            "insurance_assets", "hybrid_capital", "non_attributable_expenses", "shares_outstanding",
            "solvency_ratio", "dividends_paid", "reinsurance_assets")
    found = tables(entries=records(without=[(m, y) for m in gone for y in YEARS]))
    text = "\n".join(found.values())
    assert not re.findall(r"«[a-z0-9]+(?:_[a-z0-9]+)+»", text)
    assert "«Resultado de las inversiones»" in text


def test_an_insurer_has_no_sales_rows_and_each_table_says_where_its_revenue_is():
    lines = [{"line_item": item, "statement": "is", "label": label, "unit": "currency", "values": {}}
             for item, label in (("revenue", "Ingresos"), ("ebit", "EBIT"), ("pretax_income", "Antes"))]
    accounts = {"lines": lines, "fiscal_years": YEARS, "currency": "EUR"}
    shown = report.accounts_tables(report.without_sales_lines(accounts, INSURER))["accounts_is"]
    assert "Ingresos;" not in shown and "EBIT" not in shown and report.NO_SALES_NOTE in shown
    assert report.without_sales_lines(accounts, Kind("general", None, None, {}, None)) is accounts
    found = report.metrics_tables(analysis())
    for name in ("metrics_returns", "metrics_growth"):
        assert report.NO_SALES_NOTE in found[name], name
    assert report.NO_SALES_NOTE in report.stability_table(analysis())


def test_the_identity_of_an_insurer_takes_nothing_from_an_enterprise_value():
    identity = {"ev_cash": {"year": 2025, "lines": []}, "concept_changes": {}}
    assert "ev_cash" not in report.without_tagged_identity(identity, INSURER)
    assert "ev_cash" in report.without_tagged_identity(identity, Kind("general", None, None, {}, None))
```

Modify `tests/test_report.py`:

```diff
@@ -10,7 +10,7 @@ from golden_support import golden_cache
 
 from valor import reasons
 from valor.cli import main
-from valor.metrics import real_estate
+from valor.metrics import insurer, real_estate
 from valor.report import (
     ASC606_NOTE,
     METRIC_GROUPS,
@@ -1010,6 +1010,35 @@ PINNED_METRICS = {
         ("result_on_property", "Resultado operativo / inmuebles", "pct"),
         ("rent_yield", "Rentabilidad de los inmuebles alquilados", "pct"),
         ("development_return", "Rentabilidad de la promoción, sin ventas de suelo ni locales", "pct")]),
+    "metrics_insurer": ("Asegurar, reservas, inversiones y solvencia", "insurer", [
+        ("insurance_revenue", "Ingresos por contratos de seguro", "millions"),
+        ("insurance_revenue_growth", "Crecimiento de los ingresos por seguro", "pct"),
+        ("gross_written_premiums", "Primas devengadas brutas", "millions"),
+        ("written_premiums_growth", "Crecimiento de las primas", "pct"),
+        ("underwriting_result", "Resultado técnico, neto de reaseguro", "millions"),
+        ("underwriting_margin", "Margen técnico", "pct"),
+        ("underwriting_margin_after_other", "Margen técnico tras los gastos de fuera del servicio", "pct"),
+        ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
+        ("loss_ratio", "Siniestralidad, según la empresa", "pct"),
+        ("expense_ratio", "Gastos, según la empresa", "pct"),
+        ("float", "Dinero de los asegurados", "millions"),
+        ("float_cost", "Coste de ese dinero", "pct"),
+        ("past_claims_estimate", "Siniestros de años anteriores: cambio de la estimación", "millions"),
+        ("past_claims_points", "Cambio de siniestros anteriores, en puntos de los ingresos", "pct"),
+        ("risk_adjustment_service_change", "Ajuste por riesgo: cambio en el resultado", "millions"),
+        ("investment_yield", "Rentabilidad de las inversiones", "pct"),
+        ("owners_equity", "Patrimonio de los accionistas", "millions"),
+        ("insurer_roe", "Rentabilidad sobre el patrimonio", "pct"),
+        ("book_per_share", "Valor contable por acción", "plain"),
+        ("tbv_per_share", "Valor contable tangible por acción", "plain"),
+        ("insurer_dividends", "Dividendos pagados", "millions"),
+        ("insurer_payout", "Pagado en el año / beneficio", "pct"),
+        ("shares_outstanding_growth", "Acciones en circulación, variación anual", "pct"),
+        ("book_growth_with_dividends", "Valor contable por acción más dividendos, crecimiento", "pct"),
+        ("revenue_to_equity", "Ingresos por seguro / patrimonio", "times"),
+        ("solvency_ratio", "Ratio de solvencia", "pct"),
+        ("solvency_without_deferred_tax", "Solvencia sin el ajuste por impuestos diferidos", "pct"),
+        ("solvency_ratio_unadjusted", "Solvencia sin medidas transitorias ni de ajuste", "pct")]),
 }
 
 
@@ -1021,7 +1050,8 @@ def test_every_metric_id_of_the_tables_is_a_series_of_the_engine():
     from valor.analysis import YEARLY
 
     for _, group, rows in METRIC_GROUPS.values():
-        series = real_estate.SERIES if group == "real_estate" else YEARLY[group]
+        own = {"real_estate": real_estate.SERIES, "insurer": insurer.SERIES}
+        series = own[group] if group in own else YEARLY[group]
         assert {key for key, _, _ in rows} <= set(series), group
 
 
@@ -1589,6 +1619,8 @@ def full_analysis():
 
 # the tables of a property company only, or of one with parts recorded (the sum of the parts)
 PROPERTY_TABLES = ("metrics_real_estate", "ffo", "printed_measures", "price_discount", "sum_of_parts")
+# the tables only an insurer has
+INSURER_TABLES = ("metrics_insurer", "old_standard")
 
 
 def test_the_tables_come_in_report_order_and_are_the_same_every_time():
@@ -1596,7 +1628,7 @@ def test_the_tables_come_in_report_order_and_are_the_same_every_time():
     first, second = report_tables(*args), report_tables(*args)
     assert first == second
     # none is restated here and no override is in force; the stubs leave things unknown (Graham, market)
-    general = [n for n in TABLE_ORDER if n not in PROPERTY_TABLES]
+    general = [n for n in TABLE_ORDER if n not in (*PROPERTY_TABLES, *INSURER_TABLES)]
     assert list(first) == [n for n in general if n not in ("restatements", "overrides")]
     assert list(report_tables(*args[:4], None)) == [
         n for n in general if n not in ("compare", "restatements", "overrides")]
@@ -1607,7 +1639,7 @@ def test_the_tables_come_in_report_order_and_are_the_same_every_time():
 def test_the_restatements_come_right_after_the_accounts_when_there_are_any():
     args = (full_analysis(), restated_accounts_stub(), graham_stub(), latest_stub(), compare_stub())
     order = list(report_tables(*args))
-    assert order == [n for n in TABLE_ORDER if n not in ("overrides", *PROPERTY_TABLES)]
+    assert order == [n for n in TABLE_ORDER if n not in ("overrides", *PROPERTY_TABLES, *INSURER_TABLES)]
     assert order[order.index("accounts_cf") + 1] == "restatements"
 
 
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_tables.py` — expected: `14 failed`

- [ ] **Step 3: implement**

Modify `src/valor/cli.py`:

```diff
@@ -131,6 +131,7 @@ from valor.report import (
     report_tables,
     restrict_years,
     with_sources,
+    without_sales_lines,
     without_tagged_debt,
     without_tagged_identity,
 )
@@ -1874,6 +1875,7 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))
     # a property company's tagged debt is in no table, reference or restatement
     accounts = without_tagged_debt(accounts, kind, (company.detail or {}).get("printed_measures", {}))
+    accounts = without_sales_lines(accounts, kind)  # an insurer's revenue is in the table of the insurer
     readings = [r.as_entry() for r in that_count(company, readings_for(ctx.store, company.company_id))]
     asc606 = next((r for r in readings if r["event"] == "asc606"), None)
     if asc606 is not None:  # the ASC 606 line of the tables says what the skill read
```

Modify `src/valor/report.py`:

```diff
@@ -21,6 +21,7 @@ from valor.breaks import PERIMETER, between
 from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM, derived_note, signed
 from valor.chart import load_chart
 from valor.debtsigns import TAGGED_DEBT
+from valor.insurer import FIRST_COMPARABLE_YEAR
 from valor.keyfigures import (  # noqa: F401  (re-exported)
     AMOUNT_KIND,
     BASIS_NAMES,
@@ -48,12 +49,13 @@ from valor.keyfigures import (  # noqa: F401  (re-exported)
     window_label,
     years_text,
 )
+from valor.kinds import SPECS
 from valor.kinds import spec as kind_spec
 from valor.labels import label_es, labels_es  # noqa: F401  (re-exported)
 from valor.marks import BASIS_UNKNOWN, QUALITY_LINE, mark_of, split_mark
 from valor.metrics.blocks import TOTAL_DEBT, UNQUALIFIED
 from valor.metrics.normalised import ADJUSTMENT_LINES
-from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS, KIND_RULE
+from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS
 from valor.model import INSUFFICIENT_HISTORY, Flag, Status
 from valor.printed import MeasureDef, catalogue, qualifiers_es
 from valor.realestate import INVESTMENT_PROPERTY, Kind
@@ -75,7 +77,8 @@ NO_VALUE = "—"
 TABLE_ORDER = (
     "summary_figures", "overrides", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
     "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
-    "metrics_real_estate", "ffo", "printed_measures", "price_discount", "sum_of_parts",
+    "metrics_real_estate", "ffo", "metrics_insurer", "old_standard", "printed_measures", "price_discount",
+    "sum_of_parts",
     "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
     "latest_market", "graham", "compare", "fcf_bridge", "unknowns")
 # The tables of the run file that ``report_tables`` does not make: who the company is and where its
@@ -687,10 +690,32 @@ def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
     return row
 
 
+OLD_STANDARD_ROWS = (("earned_premiums", "Primas imputadas netas de reaseguro", "millions"),
+                     ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
+                     ("technical_provisions", "Provisiones técnicas", "millions"),
+                     ("equity", "Patrimonio total", "millions"),
+                     ("profit", "Beneficio consolidado", "millions"))
+OLD_STANDARD_NOTE = ("Norma antigua (NIIF 4): estas cifras no se comparan con las de las otras tablas y no "
+                     "entran en ninguna media ni en ningún crecimiento")
+
+
+def old_standard_tables(analysis: dict[str, Any]) -> dict[str, str]:
+    """The years of an insurer before the new standard, each figure as it was published (spec F)."""
+    found = (analysis.get(INSURER_BLOCK) or {}).get("old_standard") or {}
+    if not found:
+        return {}
+    years = sorted(found, key=int)
+    notes = Notes(first_stored_year(analysis))
+    rows = [[label, *(figure(found[y][key], kind, notes, marked=False) for y in years)]
+            for key, label, kind in OLD_STANDARD_ROWS]
+    return {"old_standard": table("old_standard", f"Norma antigua (millones de {analysis['currency']}, salvo "
+                                  "ratios)", ["Cifra", *years], rows, notes, [OLD_STANDARD_NOTE])}
+
+
 def printed_tables(analysis: dict[str, Any]) -> dict[str, str]:
-    """Every recorded figure of a property company with what the page prints, in the order of the
-    catalogue. A general company has no such table."""
-    if not analysis.get(REAL_ESTATE):
+    """Every recorded figure of a property company or an insurer with what the page prints, in the order of
+    the catalogue. A general company has no such table."""
+    if not (analysis.get(REAL_ESTATE) or analysis.get(INSURER_BLOCK)):
         return {}
     recorded = analysis.get("recorded") or {}
     rows = [_printed_row(analysis, definition, year, cell) for measure, definition in catalogue().items()
@@ -805,6 +830,87 @@ def _insurer_glosses(analysis: dict[str, Any]) -> list[str]:
 
 
 # the rows whose basis is said under the table: (row of the table, measure it takes its qualifiers from)
+BASIS_ROWS = (("combined_ratio", "combined_ratio", "Ratio combinado"),
+              ("past_claims_estimate", "past_claims_estimate", "Siniestros de años anteriores"),
+              ("solvency_ratio", "solvency_ratio", "Ratio de solvencia"),
+              ("solvency_without_deferred_tax", "own_funds",
+               "Solvencia sin el ajuste por impuestos diferidos"),
+              ("solvency_ratio_unadjusted", "solvency_ratio_unadjusted",
+               "Solvencia sin medidas transitorias ni de ajuste"))
+FIRST_YEAR_NOTE = ("2022 sale de las cifras comparativas del informe de 2023. La norma de instrumentos "
+                   "financieros (NIIF 9) no obliga a rehacerlas: las cifras de inversiones de 2022 pueden no "
+                   "llevar la provisión por pérdidas esperadas.")
+
+
+def insurer_row_lines(analysis: dict[str, Any], years: Sequence[str]) -> dict[str, list[str]]:
+    """What a row of the table says of itself, under the part that holds it: its basis year by year, and
+    what the sign of the risk adjustment means (spec of insurers, B and F)."""
+    block = analysis[INSURER_BLOCK]
+    series = block["series"]
+
+    def has(name: str, year: str) -> bool:
+        return (series[name].get(year) or {}).get("value") is not None
+
+    out: dict[str, list[str]] = {}
+    for row, measure, label in BASIS_ROWS:
+        by_basis: dict[str, list[int]] = {}
+        for year in years:
+            given = dict(block["qualifiers"][measure].get(year) or {})
+            given.pop("as_of", None)  # each year has its own date
+            if given and has(row, year):
+                by_basis.setdefault(basis_es(analysis, measure, given), []).append(int(year))
+        found = [f"{year_ranges(found_years)}: {clean(said)}" for said, found_years in by_basis.items()]
+        if len(found) == 1:
+            out[row] = [f"{label}, {found[0]}."]
+        elif found:
+            out[row] = [f"{label} cambia de base y las cifras de bases distintas no se comparan. "
+                        + ". ".join(found) + "."]
+    if any(has("risk_adjustment_service_change", y) for y in years):
+        out["risk_adjustment_service_change"] = [RISK_ADJUSTMENT_SIGN]
+    return out
+
+
+def insurer_check_lines(analysis: dict[str, Any]) -> list[str]:
+    """Where a record replaced a tag, and what the arithmetic says of the printed ratios (spec B)."""
+    block = analysis[INSURER_BLOCK]
+    out, unproven = [], []
+    for item in block["tag_differences"]:
+        recorded, tagged = (spanish(Decimal(item[k]) / MILLION, 1) for k in ("recorded", "tagged"))
+        label = catalogue()[item["line"]].label_es
+        out.append(f"{label} {item['year']}: cuenta la cifra anotada, {recorded} millones de "
+                   f"{analysis['currency']}; la etiqueta del informe dice {tagged}.")
+    said: dict[str, list[int]] = {}  # what was found -> the years it was found in
+    differs = []
+    for year, check in sorted(block["combined_checks"].items()):
+        if check["reproduce"]:
+            found = f"la cifra sale con: {'; '.join(check['reproduce'])}"
+        elif check["tried"]:
+            found = "ninguna de las fórmulas probadas da la cifra"
+        else:
+            found = "no se puede probar ninguna fórmula"
+        untried = f" (sin probar: {'; '.join(check['untried'])})" if check["untried"] else ""
+        said.setdefault(f"{found}{untried}", []).append(int(year))
+        if check["declared_differs"]:
+            differs.append(f"Ratio combinado {year}: la definición anotada no es la que da la cifra.")
+        if not check["proven"]:
+            unproven.append(int(year))
+    out += [f"Ratio combinado {year_ranges(years)}: {found}." for found, years in said.items()]
+    out += differs
+    if unproven:
+        out.append(f"La aritmética no demuestra qué definición usa la empresa ({year_ranges(unproven)}).")
+    for year, check in sorted(block["parts_checks"].items()):
+        if not check["agrees"]:
+            out.append(f"La siniestralidad y los gastos de {year} suman "
+                       f"{spanish(Decimal(check['sum']) * 100, 1)} % y el ratio combinado impreso es "
+                       f"{spanish(Decimal(check['printed']) * 100, 1)} %: no cuadran.")
+    for year, check in sorted(block["solvency_checks"].items()):
+        if not check["agrees"]:
+            out.append(f"El ratio de solvencia de {year} no sale de los fondos propios entre el capital "
+                       f"obligatorio: impreso {spanish(Decimal(check['printed']) * 100, 0)} %, calculado "
+                       f"{spanish(Decimal(check['computed']) * 100, 0)} %.")
+    return out
+
+
 def summary_figures(analysis: dict[str, Any]) -> str:
     last = str(analysis["latest_balance"]["fiscal_year"])
     choices = key_rows(analysis, lambda cell: _amount(cell, analysis["currency"]),
@@ -1498,8 +1604,8 @@ def in_spanish(accounts: dict[str, Any]) -> dict[str, Any]:
                                   for line in lines]}
 
 
-TAGGED_DEBT_NOTE = ("No se muestran las líneas de deuda de las cuentas: en una inmobiliaria pueden recoger "
-                    "solo una parte. La deuda financiera total {totals}")
+TAGGED_DEBT_NOTE = ("No se muestran las líneas de deuda de las cuentas: en una {kind} pueden recoger solo "
+                    "una parte. La deuda financiera total {totals}")
 
 
 def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
@@ -1524,7 +1630,22 @@ def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
     else:
         totals = f"se copia del informe y no está copiada: {year_ranges(sorted(lacking))}"
     return {**accounts, "lines": [line for line in accounts["lines"] if line["line_item"] not in TAGGED_DEBT],
-            "tagged_debt_note": TAGGED_DEBT_NOTE.format(totals=totals)}
+            "tagged_debt_note": TAGGED_DEBT_NOTE.format(
+                kind="aseguradora" if kind_spec(kind.kind).insurance else "inmobiliaria", totals=totals)}
+
+
+SALES_LINES = ("revenue", "cost_of_sales", "gross_profit", "ebit")
+NO_SALES_NOTE = ("Una aseguradora no tiene ventas: sus ingresos por seguro y su crecimiento están en "
+                 "la tabla «Asegurar, reservas, inversiones y solvencia».")
+
+
+def without_sales_lines(accounts: dict[str, Any], kind: Kind) -> dict[str, Any]:
+    """The income statement of an insurer without the lines that read the sales of a company that sells:
+    neither their figures nor «sin dato», and a note that says where its revenue is."""
+    if not kind_spec(kind.kind).insurance:
+        return accounts
+    return {**accounts, "lines": [line for line in accounts["lines"] if line["line_item"] not in SALES_LINES],
+            "no_sales_note": NO_SALES_NOTE}
 
 
 def without_tagged_identity(identity: dict[str, Any], kind: Kind) -> dict[str, Any]:
@@ -1532,6 +1653,8 @@ def without_tagged_identity(identity: dict[str, Any], kind: Kind) -> dict[str, A
     other measures of them, which carry figures."""
     if kind_spec(kind.kind).tagged_debt:
         return identity
+    if kind_spec(kind.kind).insurance:  # no enterprise value, so nothing is taken from it as cash
+        identity = {key: value for key, value in identity.items() if key != "ev_cash"}
     return {**identity, **{key: {line: v for line, v in identity[key].items() if line not in TAGGED_DEBT}
                            for key in ("concept_changes", "also_reported") if key in identity}}
 
@@ -1586,6 +1709,8 @@ def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
             extra += basis_extra((int(y) for y in years), accounts)
         else:
             extra += perimeter_extra((int(y) for y in years), accounts)
+        if statement == "is" and accounts.get("no_sales_note"):
+            extra.append(accounts["no_sales_note"])
         if statement == "bs" and accounts.get("tagged_debt_note"):
             extra.append(accounts["tagged_debt_note"])
         out |= paged(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows, extra,
@@ -1800,6 +1925,35 @@ METRIC_GROUPS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
         ("result_on_property", "Resultado operativo / inmuebles", "pct"),
         ("rent_yield", "Rentabilidad de los inmuebles alquilados", "pct"),
         ("development_return", DEVELOPMENT_LABEL, "pct")]),
+    "metrics_insurer": ("Asegurar, reservas, inversiones y solvencia", "insurer", [
+        ("insurance_revenue", "Ingresos por contratos de seguro", "millions"),
+        ("insurance_revenue_growth", "Crecimiento de los ingresos por seguro", "pct"),
+        ("gross_written_premiums", "Primas devengadas brutas", "millions"),
+        ("written_premiums_growth", "Crecimiento de las primas", "pct"),
+        ("underwriting_result", "Resultado técnico, neto de reaseguro", "millions"),
+        ("underwriting_margin", "Margen técnico", "pct"),
+        ("underwriting_margin_after_other", "Margen técnico tras los gastos de fuera del servicio", "pct"),
+        ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
+        ("loss_ratio", "Siniestralidad, según la empresa", "pct"),
+        ("expense_ratio", "Gastos, según la empresa", "pct"),
+        ("float", "Dinero de los asegurados", "millions"),
+        ("float_cost", "Coste de ese dinero", "pct"),
+        ("past_claims_estimate", "Siniestros de años anteriores: cambio de la estimación", "millions"),
+        ("past_claims_points", "Cambio de siniestros anteriores, en puntos de los ingresos", "pct"),
+        ("risk_adjustment_service_change", "Ajuste por riesgo: cambio en el resultado", "millions"),
+        ("investment_yield", "Rentabilidad de las inversiones", "pct"),
+        ("owners_equity", "Patrimonio de los accionistas", "millions"),
+        ("insurer_roe", "Rentabilidad sobre el patrimonio", "pct"),
+        ("book_per_share", "Valor contable por acción", "plain"),
+        ("tbv_per_share", "Valor contable tangible por acción", "plain"),
+        ("insurer_dividends", "Dividendos pagados", "millions"),
+        ("insurer_payout", "Pagado en el año / beneficio", "pct"),
+        ("shares_outstanding_growth", "Acciones en circulación, variación anual", "pct"),
+        ("book_growth_with_dividends", "Valor contable por acción más dividendos, crecimiento", "pct"),
+        ("revenue_to_equity", "Ingresos por seguro / patrimonio", "times"),
+        ("solvency_ratio", "Ratio de solvencia", "pct"),
+        ("solvency_without_deferred_tax", "Solvencia sin el ajuste por impuestos diferidos", "pct"),
+        ("solvency_ratio_unadjusted", "Solvencia sin medidas transitorias ni de ajuste", "pct")]),
 }
 # The rows of the working capital: they are part of the report only when some year has a figure (few filers
 # tag the lines they are read from).
@@ -2016,11 +2170,15 @@ def _without_empty_rows(entries: list[Entry], years: Sequence[str],
 BY_RULE_LINE = "No se muestran, por regla, en una empresa inmobiliaria: {rows}"
 
 
+RULE_REASONS = frozenset(s.rule_out.reason for s in SPECS.values() if s.rule_out)
+INSURER_RULE_LINE = "No se muestran, por regla, en una aseguradora: {rows}"
+
+
 def ruled_row(cells: Iterable[dict[str, Any] | None]) -> bool:
     """The kind of the company refuses the row in every year or figure it has (``real_estate.rule_out``): it
     is not printed as a row of dashes, and a line below the table names it."""
     found = list(cells)
-    return bool(found) and all(c is not None and c.get("reason") == KIND_RULE for c in found)
+    return bool(found) and all(c is not None and c.get("reason") in RULE_REASONS for c in found)
 
 
 def by_rule(labels: Sequence[str]) -> list[str]:
@@ -2053,7 +2211,10 @@ def metric_groups(analysis: Mapping[str, Any]
     """``(name, title, group, rows, series)`` of the metric tables this company has. The table of the
     ``real_estate`` block is a property company's only, with the returns of its kind."""
     for name, (title, group, rows) in METRIC_GROUPS.items():
-        if group != REAL_ESTATE:
+        if group == INSURER_BLOCK:
+            if block := analysis.get(INSURER_BLOCK):
+                yield name, title, group, rows, block["series"]
+        elif group != REAL_ESTATE:
             yield name, title, group, rows, (analysis.get("series") or {}).get(group, {})
         elif block := analysis.get(REAL_ESTATE):
             not_its = OWNER_RETURNS if block["mixed"] else MIXED_RETURNS
@@ -2084,11 +2245,23 @@ def metrics_tables(analysis: dict[str, Any]) -> dict[str, str]:
         backup_notes = [BACKUP_NOTES[row[0]] for _, row in BACKUP_ROWS.get(name, ()) if row[1] in shown]
         extra = [*backup_notes,
                  *(client_funds_notes(analysis) if name == "metrics_solidity" else [])]
+        row_extra: list[list[str]] = []  # the lines that go only with the part that holds their row
         if name == "metrics_solidity" and _obligations_missing(analysis):
             extra.append(NO_OBLIGATIONS_NOTE)
+        if name == "metrics_insurer":
+            keys = {label: key for key, label, _ in rows_def}
+            said = insurer_row_lines(analysis, years)
+            row_extra = [said.get(keys[label], []) for label, _, _ in entries]
+            if {"past_claims_estimate", "past_claims_points"} & {keys[label] for label, _, _ in entries}:
+                extra.append(f"Siniestros de años anteriores, {PAST_CLAIMS_SIGN}.")
+            if str(FIRST_COMPARABLE_YEAR) in years:
+                extra.append(FIRST_YEAR_NOTE)
+            extra += insurer_check_lines(analysis)
         if name == "metrics_per_share" and guard:
             extra.append(SHARES_WARNING.format(guard=clean(reasons.cell_sentence(guard))))
         extra += by_rule(refused) + closing + without
+        if name in REVENUE_TABLES and analysis.get(INSURER_BLOCK):
+            extra.append(NO_SALES_NOTE)
         if name == "metrics_cash":
             extra += contrast_line(analysis)
         if name in REVENUE_TABLES:
@@ -2096,7 +2269,7 @@ def metrics_tables(analysis: dict[str, Any]) -> dict[str, str]:
         elif name != "metrics_per_share":  # no figure per share is cut
             extra += perimeter_extra((int(y) for y in years), analysis)
         out |= paged(name, f"{title} ({unit})", ["Métrica", *years], rows, extra,
-                     first_year=first_stored_year(analysis))
+                     row_extra=row_extra, first_year=first_stored_year(analysis))
     return out
 
 
@@ -2119,7 +2292,8 @@ def stability_table(analysis: dict[str, Any]) -> str:
     return table("metrics_stability", "Estabilidad (sobre los años que se muestran)",
                  ["Métrica", "Desviación típica", "Mínimo", "Máximo"], rows, notes,
                  [*by_rule(refused), *closing, *without, *([STDEV_NOTE] if rows else []),
-                  *basis_extra(years, analysis, gaps)])
+                  *basis_extra(years, analysis, gaps),
+                  *([NO_SALES_NOTE] if analysis.get(INSURER_BLOCK) else [])])
 
 
 EV_ES = {"adjusted": "ajustado", "with_leases": "con arrendamientos",
@@ -2826,13 +3000,23 @@ def bridge_tables(analysis: dict[str, Any]) -> dict[str, str]:
                  [BRIDGE_TEXT], first_year=first_stored_year(analysis))
 
 
+def named_by_kind(tables: dict[str, str], analysis: Mapping[str, Any]) -> dict[str, str]:
+    """The line under a table that says what is not shown by rule names the kind of the company it is of. The
+    tables of the latest period do not take the analysis, so it is done once here, over all of them."""
+    if not analysis.get(INSURER_BLOCK):
+        return tables
+    property_line, insurer_line = (line.format(rows="") for line in (BY_RULE_LINE, INSURER_RULE_LINE))
+    return {name: text.replace(property_line, insurer_line) for name, text in tables.items()}
+
+
 def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                   latest: dict[str, Any], comparison: dict[str, Any] | None,
                   overrides: Sequence[dict[str, Any]] = ()) -> dict[str, str]:
     """Every table of the report by name, in report order."""
     built: dict[str, str] = {"summary_figures": summary_figures(analysis),
                              **accounts_tables(accounts), **metrics_tables(analysis),
-                             **ffo_tables(analysis), **printed_tables(analysis),
+                             **ffo_tables(analysis), **old_standard_tables(analysis),
+                             **printed_tables(analysis),
                              **price_discount_tables(analysis), **parts_tables(analysis),
                              **bridge_tables(analysis), "metrics_stability": stability_table(analysis),
                              **market_tables(analysis), **latest_tables(latest),
@@ -2843,6 +3027,7 @@ def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: di
     built.update(unknowns_tables(analysis, accounts, graham, latest))
     if comparison is not None:
         built.update(compare_tables(comparison))
+    built = named_by_kind(built, analysis)
     rank = {base: i for i, base in enumerate(TABLE_ORDER)}
     return dict(sorted(built.items(), key=lambda item: rank[table_base(item[0])]))
 
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_tables.py tests/test_report.py tests/test_report_baseline.py && .venv/bin/ruff check src tests` — expected: `209 passed`, `All checks passed!` (`tests/test_report.py` takes about five minutes on a loaded machine)

- [ ] **Step 5: mutation rows** (`--task ins-11`)

```toml
[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "if not check[\"proven\"]:"
new = "if False:"
tests = ["tests/test_insurer_tables.py"]
note = "an unproved definition is said (B)"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "if not check[\"agrees\"]:\n            out.append(f\"El ratio de solvencia"
new = "if False:\n            out.append(f\"El ratio de solvencia"
tests = ["tests/test_insurer_tables.py"]
note = "a solvency ratio that does not add up is said (B)"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "for item in block[\"tag_differences\"]:"
new = "for item in []:"
tests = ["tests/test_insurer_tables.py"]
note = "a record that replaces a tag is said with both figures"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "given.pop(\"as_of\", None)  # each year has its own date"
new = "pass"
tests = ["tests/test_insurer_tables.py"]
note = "a date of its own each year is not a change of basis"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "if str(FIRST_COMPARABLE_YEAR) in years:"
new = "if False:"
tests = ["tests/test_insurer_tables.py"]
note = "what the 2022 column is, is said"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "if line[\"line_item\"] not in SALES_LINES],"
new = "],"
tests = ["tests/test_insurer_tables.py"]
note = "an insurer's income statement has no line of sales"

[[mutation]]
task = "ins-11"
file = "src/valor/report.py"
old = "identity = {key: value for key, value in identity.items() if key != \"ev_cash\"}"
new = "pass"
tests = ["tests/test_insurer_tables.py"]
note = "an insurer has no cash subtracted from an enterprise value"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/cli.py src/valor/report.py tests/test_insurer_tables.py tests/test_report.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the tables of an insurer"
```

## Task 12: Graham

**Cloud session:** yes.

**Files**

- Modify: `src/valor/metrics/graham.py`
- Modify: `src/valor/report.py`
- Test: `tests/test_insurer_graham.py` (new)

**Interfaces**

- Consumes: Task 9b; `metrics.graham`; `metrics.insurer.figure` (Task 5) and `price_book` (Task 7). Build on the base of "The base of Tasks 10 to 15"; Tasks 10 and 11 are written after this one.
- Produces: the figure `insurance_revenue_eur` and its column in `report.GRAHAM_FIGURES`; the verdict `not_applicable` (financial strength), its count only when there is one; size by insurance revenue, under its own key (`insurance_revenue_eur`, «Ingresos por seguro»); price to book of the insurer. With years of the old standard, the ten-year growth of profit is unknown, never measured across the break (the base's `Grid.crossed`).

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_graham.py`:

```python
"""Graham's criteria for an insurer (spec of insurers, E)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

from insurer_support import company, facts
from metric_support import facts_of

from valor import report
from valor.fx import FxBook
from valor.metrics.graham import graham


def answer(**given):
    found = graham(company(**given), facts(), None, FxBook({}), today=date(2026, 12, 27),
                   min_revenue_eur=D("0.001"))
    return found, {c["id"]: c for c in found["criteria"]}


def test_financial_strength_is_not_applicable_and_is_not_a_fail():
    found, criteria = answer()
    assert criteria["liquidity"]["verdict"] == "not_applicable"
    assert found["not_applicable"] == 1
    assert found["passed"] + found["covered"] + found["failed"] + found["unknown"] + 1 == found["of"]
    text = report.graham_table(found)
    assert "No aplicable" in text and "no aplicables 1" in text


def test_the_size_is_the_revenue_of_the_insurance_contracts():
    _, criteria = answer()
    assert D(criteria["size"]["figures"]["insurance_revenue_eur"]["value"]) == 1300
    assert criteria["size"]["label"].startswith("Tamaño: ingresos por seguro")
    table = report.graham_table(answer()[0])
    assert "Ingresos por seguro (M EUR)" in table and "Ventas" not in table


def test_growth_over_ten_years_is_unknown():
    _, criteria = answer()
    assert criteria["eps_growth"]["verdict"] == "unknown"


def test_growth_over_ten_years_is_unknown_because_of_the_change_of_standard():
    years = list(range(2014, 2026))
    lines = {"eps_diluted": [D(n) / 10 for n in range(10, 22)], "net_profit": [50] * 12,
             "total_equity": [400] * 12}
    found = graham(company(), facts_of(lines, years=years), None, FxBook({}), today=date(2026, 12, 27))
    criterion = {c["id"]: c for c in found["criteria"]}["eps_growth"]
    assert criterion["verdict"] == "unknown" and len(criterion["years"]) == 12
    assert criterion["why"].startswith("accounting_break_") and criterion["why"].endswith(":2022")
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_graham.py` — expected: `2 failed, 2 passed`

- [ ] **Step 3: implement**

Modify `src/valor/metrics/graham.py`:

```diff
@@ -20,7 +20,7 @@ from valor.analysis import AnalysisError
 from valor.breaks import report_years
 from valor.calc import Grid, Val, calc, div, missing
 from valor.fx import FxBook
-from valor.metrics import equity, eur
+from valor.metrics import equity, eur, insurer
 from valor.metrics import market as mk
 from valor.metrics.blocks import (
     TOTAL_DEBT,
@@ -35,6 +35,7 @@ from valor.realestate import kind_in
 from valor.store import Company, QuoteRow
 
 PASS, FAIL, UNKNOWN, COVERED = "pass", "fail", "unknown", "covered"
+NOT_APPLICABLE = "not_applicable"  # a criterion the rule of the kind does not ask
 MIN_REVENUE_EUR = Decimal(2000)  # millions of euros
 EARNINGS_YEARS = 10
 DIVIDEND_YEARS = 20
@@ -70,13 +71,16 @@ def _holds(val: Val, test: Callable[[Decimal], bool]) -> bool | None:
 
 
 def size(g: Grid, last: int, company: Company, fx: FxBook, minimum: Decimal) -> dict[str, Any]:
-    label = f"Tamaño: ventas de al menos {format(minimum, 'f')} millones de euros"
-    revenue = eur.flow_eur(g, last, g.v("revenue", last), company.currency, fx)
+    insured = g.spec.insurance  # its sales are the revenue of its insurance contracts
+    label = (f"Tamaño: {'ingresos por seguro' if insured else 'ventas'} de al menos "
+             f"{format(minimum, 'f')} millones de euros")
+    found = insurer.figure(g, "insurance_revenue", last) if insured else g.v("revenue", last)
+    revenue = eur.flow_eur(g, last, found, company.currency, fx)
+    figures = {"insurance_revenue_eur" if insured else "revenue_eur": revenue}  # each with its own name
     if revenue.value is None:
-        return _criterion("size", label, UNKNOWN, revenue.reason, years=[last],
-                          figures={"revenue_eur": revenue})
+        return _criterion("size", label, UNKNOWN, revenue.reason, years=[last], figures=figures)
     verdict = PASS if revenue.value >= minimum * MILLION else FAIL
-    return _criterion("size", label, verdict, years=[last], figures={"revenue_eur": revenue})
+    return _criterion("size", label, verdict, years=[last], figures=figures)
 
 
 def _long_term_debt(g: Grid, y: int) -> Val:
@@ -97,7 +101,13 @@ def _long_term_debt(g: Grid, y: int) -> Val:
     return _judged(g.opt("lt_debt", y))
 
 
+LIQUIDITY_LABEL = ("Liquidez: ratio corriente de al menos 2 y deuda a largo plazo no superior al activo "
+                   "corriente neto")
+
+
 def liquidity(g: Grid, last: int) -> dict[str, Any]:
+    if g.spec.insurance:  # spec of insurers, E: an answer, not a fail
+        return _criterion("liquidity", LIQUIDITY_LABEL, NOT_APPLICABLE, "insurer_kind_rule", years=[last])
     ratio = current_ratio(g, last)
     debt = _long_term_debt(g, last)
     net_current = calc(f"net_current_assets@{last}", lambda assets, debts: assets - debts,
@@ -108,8 +118,7 @@ def liquidity(g: Grid, last: int) -> dict[str, Any]:
             None if debt.value is None or net_current.value is None
             else debt.value <= net_current.value)}
     verdict, why = _all_hold(checks)
-    return _criterion("liquidity", "Liquidez: ratio corriente de al menos 2 y deuda a largo plazo "
-                      "no superior al activo corriente neto", verdict, why, years=[last],
+    return _criterion("liquidity", LIQUIDITY_LABEL, verdict, why, years=[last],
                       figures={"current_ratio": ratio, "long_term_debt": debt,
                                "net_current_assets": net_current}, checks=checks)
 
@@ -209,7 +218,7 @@ def per(per3: Val, last: int) -> dict[str, Any]:
 
 def price_book(g: Grid, last: int, m: mk.Market, per3: Val) -> dict[str, Any]:
     label = "Precio / valor contable no superior a 1,5, o PER x P/VC no superior a 22,5"
-    pb = mk.price_book(g, last, m)
+    pb = insurer.price_book(g, last, m) if g.spec.insurance else mk.price_book(g, last, m)
     figures = {"price_book": pb, "per3": per3}
     if pb.value is not None and pb.value <= PB_MAX:
         return _criterion("price_book", label, PASS, years=[last], figures=figures)
@@ -228,7 +237,7 @@ def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBo
            today: date, min_revenue_eur: Decimal = MIN_REVENUE_EUR) -> dict[str, Any]:
     g = Grid(facts, (company.detail or {}).get("basis_events", ()), kind=kind_in(company),
              printed=(company.detail or {}).get("printed_measures"), raw=equity.grid_raw(company.detail),
-             reports=report_years(company.detail))
+             reports=report_years(company.detail), insurance=(company.detail or {}).get("insurance"))
     if not g.years:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
     last = g.years[-1]
@@ -249,6 +258,8 @@ def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBo
     # criteria without the years they ask for that hold in the years we do have
     count[COVERED] = sum(c["figures"].get("holds_in_available_years") is True for c in criteria)
     count[UNKNOWN] -= count[COVERED]
+    if ruled := sum(c["verdict"] == NOT_APPLICABLE for c in criteria):  # only a kind with a rule has it
+        count[NOT_APPLICABLE] = ruled
     lag = (company.detail or {}).get("xbrl_lag")
     return {"company": company.name, "ticker": company.ticker, "currency": company.currency,
             "last_fiscal_year": last, "period_end": g.period_end(last),
@@ -256,5 +267,6 @@ def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBo
             "price": m.price.as_dict(), "criteria": criteria,
             "passed": count[PASS], "covered": count[COVERED], "failed": count[FAIL],
             "unknown": count[UNKNOWN], "of": len(criteria), "xbrl_lag": lag,
+            **({NOT_APPLICABLE: count[NOT_APPLICABLE]} if NOT_APPLICABLE in count else {}),
             "warnings": ([f"data from the latest filing are missing: the {lag['form']} filed on "
                           f"{lag['filed']} is not in the XBRL facts yet"] if lag else [])}
```

Modify `src/valor/report.py`:

```diff
@@ -2495,12 +2495,14 @@ def latest_market_tables(latest: dict[str, Any], analysis: dict[str, Any]) -> di
 
 # ---- Graham and the competition --------------------------------------------------------------
 
-VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido"}
+VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido",
+            "not_applicable": "No aplicable"}
 COVERED_VERDICT = "Cumple (cubierto)"
 # the figures each criterion rests on: (key in ``figures``, label, how it is shown); ``{c}`` is the
 # reporting currency
 GRAHAM_FIGURES: dict[str, tuple[tuple[str, str, str], ...]] = {
-    "size": (("revenue_eur", "Ventas (M EUR)", "millions"),),
+    "size": (("revenue_eur", "Ventas (M EUR)", "millions"),
+             ("insurance_revenue_eur", "Ingresos por seguro (M EUR)", "millions")),
     "liquidity": (("current_ratio", "Ratio corriente", "times"),
                   ("long_term_debt", "Deuda a largo plazo (M {c})", "millions"),
                   ("net_current_assets", "Activo corriente neto (M {c})", "millions")),
@@ -2545,7 +2547,8 @@ def graham_table(result: dict[str, Any]) -> str:
                      "; ".join(shown) or NO_VALUE, clean(reasons.explain_graham(why)) or NO_VALUE,
                      _years_text(criterion["years"])])
     extra = [f"Superados {result['passed']} de {result['of']}; cubiertos {result['covered']}; "
-             f"no superados {result['failed']}; desconocidos {result['unknown']}"]
+             f"no superados {result['failed']}; desconocidos {result['unknown']}"
+             + (f"; no aplicables {result['not_applicable']}" if result.get("not_applicable") else "")]
     lag = result.get("xbrl_lag")
     if price_valued or lag:  # PER and P/B rest on the stored price: say how it was obtained
         price = result.get("price") or {}
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_graham.py tests/test_graham.py tests/test_graham_cli.py tests/test_report_baseline.py && .venv/bin/ruff check src tests` — expected: `82 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-12`)

```toml
[[mutation]]
task = "ins-12"
file = "src/valor/metrics/graham.py"
old = "found = insurer.figure(g, \"insurance_revenue\", last) if insured else g.v(\"revenue\", last)"
new = "found = g.v(\"revenue\", last)"
tests = ["tests/test_insurer_graham.py"]
note = "the size of an insurer is its insurance revenue (E)"

[[mutation]]
task = "ins-12"
file = "src/valor/metrics/graham.py"
old = "if g.spec.insurance:  # spec of insurers, E: an answer, not a fail"
new = "if False:"
tests = ["tests/test_insurer_graham.py"]
note = "financial strength is not applicable, not a fail (E)"

[[mutation]]
task = "ins-12"
file = "src/valor/report.py"
old = "(\"insurance_revenue_eur\", \"Ingresos por seguro (M EUR)\", \"millions\")),"
new = "),"
tests = ["tests/test_insurer_graham.py"]
note = "the table says the size of an insurer is its insurance revenue (E)"

[[mutation]]
task = "ins-12"
file = "src/valor/report.py"
old = "if result.get(\"not_applicable\") else \"\""
new = "if False else \"\""
tests = ["tests/test_insurer_graham.py"]
note = "the count of what does not apply is said (E)"

[[mutation]]
task = "ins-12"
file = "src/valor/metrics/graham.py"
old = "figures = {\"insurance_revenue_eur\" if insured else \"revenue_eur\": revenue}"
new = "figures = {\"revenue_eur\": revenue}"
tests = ["tests/test_insurer_graham.py"]
note = "the size says which revenue it is"
```

- [ ] **Step 6: commit**

```bash
git add src/valor/metrics/graham.py src/valor/report.py tests/test_insurer_graham.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: Graham asks an insurer its own way"
```

## Task 13: The acceptance figures on frozen filings

**Files**

- Modify: `src/valor/metrics/equity.py`
- Test: `tests/test_insurer_golden.py` (new)
- Test: `tests/test_equity.py`
- Create: `tests/golden/esef/{LINEADIRECTA,ALMBRAND,COFACE,GJENSIDIGE,MAPFRE,REVO}/cache`
- Modify: `tests/golden/esef/SOURCES.md`

**Cloud session:** only with network access to filings.xbrl.org for step 2; without it, do this task on the owner's machine.

This task writes no engine code but the one fix of Step 3, which the frozen filings showed. Any other figure that does not come out is a defect of an earlier task or a misread page: report it, never adjust the expected value to the engine.

**The sign of the reinsurance (ruling 27).** Línea Directa prints its service result before reinsurance, so its records hold `reinsurance_result` for each of the four years (27 records for the first page, not 26): without them the underwriting result, the margin, the float cost and the checks are gaps. The figures are the ones the filing tags; take each from the page with its passage in the acceptance by hand.

- [ ] **Step 1: write the tests**

Create `tests/test_insurer_golden.py`:

```python
"""The acceptance figures of the insurers phase 1 on frozen ESEF filings (spec of insurers, «Acceptance»).

The page values below were read in the reports and pages named in ``tests/golden/esef/SOURCES.md``; every
expected figure was worked out by hand from the same pages. Without the fixtures
(``tools/capture_esef.py``) the tests are skipped, and with ``VALOR_REQUIRE_ESEF_GOLDEN=1`` they fail.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from insurer_support import record
from realestate_support import printed

from valor import cli, kinds, realestate, report
from valor import insurer as filed
from valor.analysis import analyse
from valor.calc import Grid
from valor.chart import load_ifrs
from valor.esef.client import EsefClient
from valor.esef.pipeline import fetch_esef
from valor.fx import FxBook
from valor.http import CachedFetcher
from valor.metrics import equity
from valor.metrics.insurer import acceptance
from valor.store import QuoteRow, Store

GOLDEN = Path(__file__).parent / "golden" / "esef"
TODAY = date(2026, 12, 27)
LDA = "95980079E2NBJT967T79"
ALM = "549300H4TGLJVZ6VTA48"


def fetched(folder: str, lei: str, root: Path, monkeypatch):
    """The store and the company as ``fetch --kind insurer`` leaves them from the frozen filings."""
    cache = GOLDEN / folder / "cache"
    if not cache.is_dir():
        message = f"no frozen ESEF fixture for {folder} (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(root / "valor.sqlite")
    chart, mapping = load_ifrs()
    fetch_esef(store, EsefClient(fetcher), fetcher, root / "docs", chart, mapping, lei, fetched_on=TODAY,
               kind=kinds.INSURER, kind_reason="writes non-life business only")
    return store, store.company(f"lei:{lei}")


def recorded(company, entries):
    return replace(company, detail={**company.detail, "printed_measures": printed(*entries)})


def missing_of(store, company):
    g = Grid(store.facts(company.company_id), printed=company.detail.get("printed_measures"),
             insurance=company.detail.get("insurance"))
    return acceptance(g)


def analysed(store, company, price: str | None = None):
    kind = replace(realestate.kind_in(company), kind=kinds.INSURER, candidate=None).as_dict()
    company = replace(company, detail={**company.detail, "kind": kind})
    quote = None if price is None else QuoteRow(company.company_id, "2026-12-21T10:00:00", "agreed",
                                                Decimal(price), "EUR", "2026-12-21", None, {"reason": None})
    return analyse(company, store.facts(company.company_id), quote, FxBook({}), today=TODAY)


def near(cell, expected: str, *, points: bool = False) -> None:
    """The tolerance of the spec: 0.5 % of an amount, 0.1 points of a ratio."""
    assert cell["value"] is not None, cell["reason"]
    value, want = Decimal(cell["value"]), Decimal(expected)
    allowed = Decimal("0.001") if points else abs(want) * Decimal("0.005")
    assert abs(value - want) <= allowed, (value, want)


# ---- Línea Directa: thousands of euros, from the pages of SOURCES.md ---------------------------------------

SOLO = {"perimeter": "solo", "model": "standard_usp"}
YEARS = (2022, 2023, 2024, 2025)


def thousands(measure, year, figure, **given):
    return record(measure, year, figure * 1000, **given)


def percent(measure, year, figure, **qualifiers):
    return record(measure, year, Decimal(figure) / 100, figure=figure, **qualifiers)


def lda_records():
    rows = {  # reinsurance assets, finance, ceded, past claims, risk adjustment, written, combined, solvency
        2022: (21956, 425, 25865, 3866, -166, 946679, "95.9", "188"),
        2023: (31939, -4646, 23489, -30634, -6977, 973281, "104.1", "180"),
        2024: (34097, -8683, 24230, -2124, -88, 1019606, "94.7", "185"),
        2025: (29151, -4998, 27799, 18750, -1756, 1134670, "92.6", "183")}
    # the service result is before reinsurance: its sign is read on the page (ruling 27)
    reinsurance = {2022: -9404, 2023: -2914, 2024: -5399, 2025: -14163}
    out = []
    for y, (assets, finance, ceded, past, adjustment, written, combined, solvency) in rows.items():
        out += [
            thousands("reinsurance_assets", y, assets),
            record("insurance_assets", y, effect="absent"),
            record("reinsurance_liabilities", y, effect="absent"),
            thousands("insurance_finance_result", y, finance, rates="excluded"),
            thousands("reinsurance_expense", y, ceded),
            thousands("reinsurance_result", y, reinsurance[y]),
            thousands("past_claims_estimate", y, abs(past), effect="raises" if past > 0 else "lowers",
                      reinsurance="gross", reinsurers_part="not_given"),
            thousands("risk_adjustment_service_change", y, abs(adjustment), effect="lowers"),
            thousands("gross_written_premiums", y, written),
            percent("combined_ratio", y, combined, reinsurance="net", discounted="no", accounts="ifrs17",
                    denominator="accounts", other_expenses="out"),
            percent("risk_adjustment_confidence", y, "85"),
            percent("solvency_ratio", y, solvency, as_of=f"{y}-12-31", **SOLO),
            record("hybrid_capital", y, effect="absent"), record("hybrid_coupon", y, effect="absent"),
            record("non_attributable_expenses", y, effect="absent")]
    year_end = {"as_of": "2025-12-31", **SOLO}
    return [*out,
            thousands("insurance_liabilities", 2022, 610282),
            thousands("paa_liabilities", 2025, 853522),
            percent("loss_ratio", 2024, "72.6"), percent("expense_ratio", 2024, "22.1"),
            percent("loss_ratio", 2025, "71.6"), percent("expense_ratio", 2025, "21.0"),
            thousands("invested_assets", 2024, 1081421), thousands("invested_assets", 2025, 1217320),
            thousands("investment_result", 2025, 41785),
            record("shares_outstanding", 2024, 1088222647), record("shares_outstanding", 2025, 1087234079),
            record("share_repurchases", 2025, effect="absent"),
            thousands("own_funds", 2025, 440389, **year_end),
            thousands("solvency_requirement", 2025, 241191, **year_end),
            thousands("scr_deferred_tax_adjustment", 2025, 80397),
            thousands("valuation_adjustments", 2025, -3846)]


@pytest.fixture
def lda(tmp_path, monkeypatch):
    store, company = fetched("LINEADIRECTA", LDA, tmp_path, monkeypatch)
    return store, company


def test_linea_directa_fetched_alone_is_pending_and_recorded_is_accepted(lda):
    store, company = lda
    assert realestate.kind_in(company).candidate == {"kind": "insurer"}
    assert company.detail["sector"]["financial"] is True
    missing, refusal = missing_of(store, company)
    assert refusal is None and "los pasivos de 2025 medidos por el método" in missing[0]
    assert missing_of(store, recorded(company, lda_records())) == ([], None)


def test_linea_directa_figures(lda):
    store, company = lda
    found = analysed(store, recorded(company, lda_records()))
    block = found["insurer"]
    assert found["fiscal_years"] == list(YEARS)
    series = block["series"]
    ratios = {"2022": ("0.0401", "0.0042", None), "2023": ("-0.0398", "-0.0319", "-0.014"),
              "2024": ("0.0517", "-0.0021", "0.191"), "2025": ("0.0719", "0.0174", "0.225")}
    for y, (margin, points, roe) in ratios.items():
        near(series["underwriting_margin"][y], margin, points=True)
        near(series["past_claims_points"][y], points, points=True)
        if roe is None:
            assert series["insurer_roe"][y]["reason"].startswith("first_year_of_standard")
        else:
            near(series["insurer_roe"][y], roe, points=True)
    amounts = {"2022": (37130, 588326, 300331), "2023": (-38225, 683372, 313035),
               "2024": (51226, 733369, 358317), "2025": (77422, 824371, 404455)}
    for y, (result, held, capital) in amounts.items():
        near(series["underwriting_result"][y], str(result * 1000))
        near(series["float"][y], str(held * 1000))
        near(series["owners_equity"][y], str(capital * 1000))
    for y, cost in (("2023", "0.0674"), ("2024", "-0.0601"), ("2025", "-0.0930")):
        near(series["float_cost"][y], cost, points=True)
    assert series["float_cost"]["2022"]["reason"].startswith("first_year_of_standard")
    assert series["insurance_revenue_growth"]["2022"]["value"] is None
    near(series["insurance_revenue_growth"]["2023"], "0.0376", points=True)
    near(block["span"]["margin"], "0.0323", points=True)
    assert block["span"]["worst_year"] == "2023"
    near(series["investment_yield"]["2025"], "0.0364", points=True)
    near(series["insurer_payout"]["2025"], "0.525", points=True)
    near(series["book_per_share"]["2025"], "0.372")
    near(series["tbv_per_share"]["2025"], "0.322")
    near(series["solvency_without_deferred_tax"]["2025"], "1.369", points=True)
    assert block["confidence_fall"] is None and block["comparable_years"] == 4
    assert block["old_standard"], "the years before 2022 stay in their own table"


def percents(series: dict, years=YEARS) -> list[str | None]:
    """A ratio of each year as a percentage with one decimal; None where it has no figure."""
    found = (series.get(str(y), {}).get("value") for y in years)
    return [None if value is None else f"{Decimal(value) * 100:.1f}" for value in found]


def test_linea_directa_printed_figures(lda):
    store, company = lda
    block = analysed(store, recorded(company, lda_records()))["insurer"]
    series = block["series"]
    # the printed ratio comes out net of reinsurance on both sides, in the four years and in that way only
    ceded = {e["fiscal_year"]: Decimal(e["value"]) for e in lda_records()
             if e["measure"] == "reinsurance_expense"}
    formulas = []
    for y in YEARS:
        assert block["combined_checks"][str(y)]["reproduce"] == [filed.NET], y
        result = Decimal(series["underwriting_result"][str(y)]["value"])
        revenue = Decimal(series["insurance_revenue"][str(y)]["value"])
        formulas.append(f"{(1 - result / (revenue - ceded[y])) * 100:.2f}")
    assert formulas == ["95.87", "104.08", "94.70", "92.62"]
    assert percents(series["combined_ratio"]) == ["95.9", "104.1", "94.7", "92.6"]
    assert percents(series["loss_ratio"]) == [None, None, "72.6", "71.6"]
    assert percents(series["expense_ratio"]) == [None, None, "22.1", "21.0"]
    assert {y: check["agrees"] for y, check in block["parts_checks"].items()} == {"2024": True, "2025": True}
    assert percents(series["written_premiums_growth"]) == [None, "2.8", "4.8", "11.3"]
    assert percents(series["insurance_revenue_growth"]) == [None, "3.8", "3.2", "8.6"]
    assert percents(series["solvency_ratio"]) == ["188.0", "180.0", "185.0", "183.0"]
    g = Grid(store.facts(company.company_id))
    for y, profit in zip(YEARS, (63126, -4390, 64217, 85710), strict=True):
        near(equity.owners_profit(g, y).as_dict(), str(profit * 1000))


def test_the_tables_of_linea_directa_never_miss_its_sales(lda, monkeypatch, capsys):
    store, company = lda
    monkeypatch.setattr(cli, "with_printed", lambda company, rows: recorded(company, lda_records()))
    monkeypatch.setattr(cli, "printed_measures_for", lambda *args, **kwargs: [])
    env = {"VALOR_DATA_DIR": str(Path(store.path).parent), "VALOR_OFFLINE": "1"}
    assert cli.main(["report-tables", company.company_id], env=env) == 0
    out = json.loads(capsys.readouterr().out)
    tables = out.get("tables", out)
    assert report.NO_SALES_NOTE in tables["accounts_is"] and "Ingresos;" not in tables["accounts_is"]
    assert "en una aseguradora pueden recoger" in tables["accounts_bs"]
    everything = "".join(text for text in tables.values() if isinstance(text, str))
    for absent in ("Ventas (M", "en una inmobiliaria", "Restado del VE"):
        assert absent not in everything, absent


# ---- Alm. Brand: millions of Danish kroner, annual report 2024 ---------------------------------------------

GROUP = {"perimeter": "group", "model": "partial", "as_of": "2024-12-31"}


def millions(measure, year, figure, **given):
    return record(measure, year, figure * 10**6, **given)


def alm_records(*, base: bool = True):
    out = [millions("insurance_liabilities", 2024, 15410), millions("paa_liabilities", 2024, 15410),
           millions("insurance_service_expenses", 2024, 10980),
           millions("insurance_service_result", 2024, 1417), millions("reinsurance_result", 2024, -472),
           millions("reinsurance_assets", 2024, 296), record("insurance_assets", 2024, effect="absent"),
           record("reinsurance_liabilities", 2024, effect="absent"),
           millions("insurance_finance_result", 2024, -418, rates="joined"),
           percent("combined_ratio", 2024, "87.2", reinsurance="costs", discounted="yes", accounts="ifrs17",
                   denominator="own", other_expenses="out"),
           millions("reinsurance_expense", 2024, 1202),
           millions("past_claims_estimate", 2024, 157, effect="raises", reinsurance="net"),
           millions("risk_adjustment_service_change", 2024, 30, effect="raises"),
           percent("risk_adjustment_confidence", 2023, "71"),
           percent("risk_adjustment_confidence", 2024, "69"),
           millions("hybrid_capital", 2023, 397), millions("hybrid_capital", 2024, 397),
           millions("hybrid_coupon", 2024, 29, effect="raises"),
           record("share_repurchases", 2024, effect="absent"),
           record("shares_outstanding", 2024, 1_504_163_000),  # p. 136, at the year end
           millions("own_funds", 2024, 5650, **GROUP), millions("solvency_requirement", 2024, 3122, **GROUP)]
    return [*out, millions("combined_ratio_base", 2024, 11083)] if base else out


def test_alm_brand_figures(tmp_path, monkeypatch):
    store, company = fetched("ALMBRAND", ALM, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 2  # its insurance liabilities and the part under the PAA
    company = recorded(company, alm_records())
    assert missing_of(store, company) == ([], None)
    block = analysed(store, company)["insurer"]
    series = block["series"]
    near(series["underwriting_margin"]["2024"], "0.1101", points=True)
    near(series["float"]["2024"], str(15114 * 10**6))
    assert series["float_cost"]["2024"]["reason"] == "finance_result_not_split_and_portfolio_moved"
    near(series["past_claims_points"]["2024"], "0.0122", points=True)
    near(series["insurer_roe"]["2024"], "0.0563", points=True)
    near(series["insurer_payout"]["2024"], "1.134", points=True)
    # (13,403 - 397 hybrid - 9,457 intangibles, tagged as one total) / 1,504.163 million shares
    near(series["book_per_share"]["2024"], "8.647")
    near(series["tbv_per_share"]["2024"], "2.3595")
    assert block["confidence_fall"] == {"from": "0.71", "to": "0.69"}
    assert block["combined_checks"]["2024"]["reproduce"] == [filed.COSTS]
    # without its own base no definition gives 87.2 %: costs only over the revenue gives 89.0 %
    without = analysed(store, recorded(company, alm_records(base=False)))["insurer"]
    check = without["combined_checks"]["2024"]
    assert (check["reproduce"], check["declared_differs"], check["proven"]) == ([], False, False)
    result = Decimal(without["series"]["underwriting_result"]["2024"]["value"])
    revenue = Decimal(without["series"]["insurance_revenue"]["2024"]["value"])
    assert f"{(1 - result / revenue) * 100:.1f}" == "89.0"


# The four that give no analysis. Liabilities under the premium allocation approach: none is recorded but
# Mapfre's, which its filing tags only as two extensions of its own (5,796.2 + 13,548.8 million euros).
MIXED = [("COFACE", "96950025N07LTJYFSN57"), ("GJENSIDIGE", "5967007LIEEXZX6FAO47")]
MAPFRE, MAPFRE_PAA = "95980020140005693107", 19_345_000_000
REVO = "815600BF2EA41687F764"


@pytest.mark.parametrize(("folder", "lei"), MIXED)
def test_a_company_that_is_mostly_not_insurance_is_refused(tmp_path, monkeypatch, folder, lei):
    store, company = fetched(folder, lei, tmp_path, monkeypatch)
    refusal = missing_of(store, company)[1]
    assert refusal is not None and refusal[0] == "kind_refused" and refusal[2] == {"reason": "insurer_mixed"}


def test_mapfre_is_refused_for_the_part_under_the_premium_allocation_approach(tmp_path, monkeypatch):
    store, company = fetched("MAPFRE", MAPFRE, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 1  # only the part under the approach is not tagged
    company = recorded(company, [record("paa_liabilities", 2025, MAPFRE_PAA)])
    missing, refusal = missing_of(store, company)
    assert refusal is not None and refusal[0] == "kind_not_ready" and "48%" in refusal[1]


def test_revo_is_taken_for_an_insurer_and_waits_for_its_figures(tmp_path, monkeypatch):
    store, company = fetched("REVO", REVO, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 1  # the liabilities under the premium allocation approach
    g = Grid(store.facts(company.company_id), printed=None, insurance=company.detail.get("insurance"))
    total = g.v("total_liabilities", 2025).value
    issued = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"
    owed = Decimal(company.detail["insurance"]["2025"][issued])
    near({"value": str(owed / total), "reason": None}, "0.869", points=True)
```

Modify `tests/test_equity.py`:

```diff
@@ -17,7 +17,7 @@ from valor.esef.client import URL_FILINGS
 from valor.http import seed_cache
 from valor.metrics import equity
 from valor.metrics import market as mk
-from valor.model import Flag, Status
+from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Status
 from valor.realestate import Kind
 from valor.reasons import FAMILIES
 from valor.stakes import INTANGIBLES_TOTAL
@@ -243,6 +243,18 @@ def test_minorities_untagged_are_no_zero_when_the_owners_equity_is_not_the_total
         assert found.reason == "minorities_not_tagged"
 
 
+@pytest.mark.parametrize("why", [NOT_TAGGED, NO_FILING_FOR_YEAR])
+@pytest.mark.parametrize(("hybrid", "expected"), [(1000, D(6000)), (900, None)])
+def test_the_recorded_hybrid_capital_explains_an_owners_equity_below_the_total(why, hybrid, expected):
+    """Alm. Brand: its equity of the owners is below the total by its hybrid capital, and it tags no
+    minorities. There are none: the difference is the recorded figure."""
+    g = grid(lines={"minorities_bs": [C(None, reason=why)], "equity_attrib": [5000]},
+             records={"hybrid_capital": hybrid})
+    assert equity.owners_equity(g, YEAR).value == expected
+    if expected is not None:
+        assert equity.tangible_equity(g, YEAR).value == D(4500)  # 6000 - 1000 - 500
+
+
 @pytest.mark.parametrize(("total", "said_too"), [
     (500, ("intangibles_total_over_parts",)), (50, ())])
 def test_a_total_far_over_the_sum_of_its_two_parts_is_taken_and_said(total, said_too):
```

- [ ] **Step 2: capture the fixtures**

Read the terms of use of filings.xbrl.org on the day (they said on 2026-12-26, at `filings.xbrl.org/docs/about`: «At present, there are no restrictions on the ways that the data can be used.») and pass them in `--terms`, with the date of the capture in `--as-of`:

```bash
TERMS="filings.xbrl.org/docs/about, read <date>: At present, there are no restrictions on the ways that the data can be used."
for pair in LINEADIRECTA:95980079E2NBJT967T79 ALMBRAND:549300H4TGLJVZ6VTA48 COFACE:96950025N07LTJYFSN57 \
            GJENSIDIGE:5967007LIEEXZX6FAO47 MAPFRE:95980020140005693107 REVO:815600BF2EA41687F764; do
  PYTHONPATH=$PWD/src .venv/bin/python tools/capture_esef.py ${pair%:*} ${pair#*:} --as-of <date> --terms "$TERMS"
done
```

A download that fails with a timeout is retried; a 403 is final: stop and report. Check `du -sh tests/golden/esef/*` against the other fixtures before committing.

- [ ] **Step 3: the hybrid capital is no minority** (a fix of the shared base, found on Alm. Brand)

The base takes a difference between total equity and `EquityAttributableToOwnersOfParent`, with no minorities tagged, for minorities nobody tagged, and leaves a gap. At Alm. Brand that difference is its hybrid capital (397 million in 2023 and in 2024; spec, A: the tag is already without it). Until this step, `test_alm_brand_figures` fails on `insurer_roe` with `insufficient_history:minorities_bs@2023`, and the book value per share is a gap too. When the difference is the recorded `hybrid_capital` there are no minorities; any other difference stays the gap it was. It goes in `metrics/equity.py`, so banks get it too.

Run: `$T tests/test_equity.py -k hybrid_capital_explains` — expected: `2 failed, 2 passed` before the change.

Modify `src/valor/metrics/equity.py`:

```diff
@@ -15,7 +15,7 @@ from typing import Any
 from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
 from valor.metrics import blocks
 from valor.metrics import market as mk
-from valor.model import NOT_TAGGED, Status
+from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Status
 from valor.numbers import same_value, tolerance
 from valor.stakes import DISPUTED, INTANGIBLES_TOTAL
 
@@ -40,7 +40,14 @@ def owners_equity(g: Grid, y: int) -> Val:
     the whole of the owners' part; it only says that minorities no tag gives are not zero."""
     name = f"owners_equity@{y}"
     total = g.v("total_equity", y)
-    if g.v("minorities_bs", y).reason == NOT_TAGGED:
+    untagged = g.v("minorities_bs", y).reason
+    if untagged in (NOT_TAGGED, NO_FILING_FOR_YEAR):
+        attrib = g.v("equity_attrib", y)
+        if total.value is not None and attrib.value is not None and not same_value(total.value, attrib.value):
+            hybrid = blocks.recorded(g, "hybrid_capital", y, HYBRID_CAPITAL_GAP)
+            if hybrid.value is not None and same_value(total.value - attrib.value, hybrid.value):
+                return calc(name, lambda whole, _: whole, total, hybrid)  # it is the hybrid, not minorities
+    if untagged == NOT_TAGGED:
         attrib = g.v("equity_attrib", y)
         if total.value is not None and attrib.value is None and attrib.reason != NOT_TAGGED:
             return calc(name, lambda whole, _: whole, total, attrib)  # nothing to set the total against
```

- [ ] **Step 4: write the sources** — append to `tests/golden/esef/SOURCES.md`, under a heading `## Insurers (tests/test_insurer_golden.py)`, the reports read (title, address on the company's site, date of download) and the two page tables of «Acceptance figures and where they come from» of this plan. The reports: Línea Directa, integrated annual report 2025 and its SFCR 2025, integrated annual report 2023 and 2022 (Spanish); Alm. Brand, annual reports 2024 and 2025. None of the PDFs goes into git.

- [ ] **Step 5: run**

Run: `VALOR_REQUIRE_ESEF_GOLDEN=1 $T tests/test_insurer_golden.py tests/test_equity.py tests/test_insurer_equity.py && .venv/bin/ruff check src tests` — expected: `62 passed`, `All checks passed!`. Without the fixtures the golden tests are skipped, or fail with that variable.

- [ ] **Step 6: mutation rows** (`--task ins-13`; with the fixtures in place, a skipped test kills nothing)

```toml
[[mutation]]
task = "ins-13"
file = "src/valor/metrics/equity.py"
old = "if hybrid.value is not None and same_value(total.value - attrib.value, hybrid.value):"
new = "if False:"
tests = ["tests/test_equity.py"]
note = "the hybrid capital outside the owners' equity is no minority"

[[mutation]]
task = "ins-13"
file = "src/valor/cli.py"
old = "accounts = without_sales_lines(accounts, kind)"
new = "pass"
tests = ["tests/test_insurer_golden.py"]
note = "report-tables of an insurer drops the lines of sales"
```

- [ ] **Step 7: commit**

```bash
git add src/valor/metrics/equity.py tests/test_equity.py tests/test_insurer_golden.py tools/mutations.toml tests/golden/esef
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "test: acceptance figures of the insurers on frozen filings"
```

**End of union 1a.** The controller runs the whole suite with `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1`, and `tools/mutate.py --task ins-N` for N from 1 to 13 (9a and 9b), before the merge.

## Task 14: The judgement and the three rules of the note

**Cloud session:** yes.

**Files**

- Create: `src/valor/insurernote.py`
- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `plugin/skills/value-analyst/references/research.md`
- Modify: `src/valor/judgements.py`
- Modify: `src/valor/kinds.py`
- Modify: `src/valor/notecheck.py`
- Test: `tests/test_insurer_judgement.py` (new)
- Test: `tests/test_insurer_note.py` (new)
- Test: `tests/test_kinds.py`
- Test: `tests/test_skill_real_estate.py`

**Interfaces**

- Consumes: `notecheck` (`_Text`, `Finding`, `CheckResult`), `judgements.KEYS`, `KindSpec.judgement_keys`.
- Produces: the key `seguros.reservas` (`prudentes`, `justas`, `insuficientes`, `no_lo_se`); `insurernote.problems(text, visible, run, passages=()) -> list[Problem]`, the signature of `banknote.problems` (the insurers' rule needs neither the run nor the passages); `notecheck.RULE_OF_KIND` (kind -> module); findings of rule 8 `insurer_ratio_unqualified`, `insurer_growth_across_break`, `insurer_measure_ruled_out`.

The rules read words, so they are narrow on purpose: they ask for «reaseguro» and the discounting («descont…», or the engine's own «con descuento» and «sin descuento») beside the combined ratio, and for «grupo» or «individual» and «estándar» or «interno» beside the solvency ratio. Growth across 2021/2022 is looked for in premiums, revenue, results, ratios, claims, provisions, float, profit, earnings per share, return on equity, equity and book value; not in dividends, shares or premiums written. They do not judge whether the words are true: the auditors do.

In `judgements.check`, only the branch of a key of another kind changes; a branch added by the sum of the parts for `partes.valoracion` stays as it is.

**One rule 8, a module for each kind.** `check-note` picks the module by the kind of the run from `RULE_OF_KIND`. If the banks' branch has already wired `banknote` there in another shape, keep theirs and add `insurernote` to it: there is one call, not two.

**The sentences that test it.** Twenty that are good and twenty that are not, in the words a writer of a note uses, plus every row label of `metrics_insurer` and the engine's own sentences. Three choices of this plan, beyond the letter of the spec: «FCF» and «caja libre» are ruled out as «flujo de caja libre» is; «carece» denies and «para una aseguradora» gives the reason, as «en una aseguradora» does; a growth said with «pasaron de … a …», «mejoró», «se duplicó» or in millions is a growth. Unlike the bank's rule, a sentence that says the two years are not comparable is not excused: the spec of insurers says the figure fails.

**What it does not excuse.** The engine's `COMBINED_GLOSS` and `SOLVENCY_GLOSS` define the two ratios and say nothing of whose they are: a note that copies either one as its first mention fails.

The names with digits that `check-note` lets through (NIIF 17, IFRS 17…; «Solvencia II» has none) are `tokens.FINANCIAL_NAMES`, already written on `claude/banks-register`: this task does not touch `tokens.py`. A note checked before that branch is merged would have «17» reported.

- [ ] **Step 1: write the failing tests**

Create `tests/test_insurer_judgement.py`:

```python
"""The one judgement of an insurer's note (spec of insurers, H)."""

from __future__ import annotations

from valor.judgements import KEYS, check, keys_of

INSURER = {"kind": {"kind": "insurer"}, "documents": [{"id": "A1", "url": "https://filings.xbrl.org/x"}]}
MARKER = "Las reservas. [juicio: seguros.reservas={}; fuentes: A1]"


def problems(value: str, run: dict) -> list[str]:
    return [p.code for p in check(MARKER.format(value), run, lambda at: True)[1]]


def test_an_insurer_answers_the_judgement_of_its_reserves_on_its_own_scale():
    assert keys_of(INSURER) == ("seguros.reservas",)
    assert KEYS["seguros.reservas"] == ("prudentes", "justas", "insuficientes", "no_lo_se")
    for value in ("prudentes", "justas", "insuficientes", "no_lo_se"):
        assert problems(value, INSURER) == [], value
    assert problems("favorable", INSURER) != []


def test_the_refusal_says_which_kind_the_judgement_is_of():
    mine = check(MARKER.format("justas"), {**INSURER, "kind": None}, lambda at: True)[1]
    assert [p.message for p in mine] == [
        "seguros.reservas is a judgement of the kind insurer: the run does not say this company is one"]
    other = check("[juicio: inmuebles.valoracion=favorable; fuentes: A1] x", INSURER, lambda at: True)[1]
    said = [p.message for p in other if p.code == "judgement_wrong_kind"]
    assert said == ["inmuebles.valoracion is a judgement of a property company: the run does not say "
                    "this company has that business"]


def test_it_is_refused_in_the_note_of_another_company():
    for run in ({}, {"kind": {"kind": "property_owner"}}):
        assert "judgement_wrong_kind" in problems("justas", {**INSURER, "kind": run.get("kind")})
```

Create `tests/test_insurer_note.py`:

```python
"""What the note of an insurer may not say (spec of insurers, H)."""

from __future__ import annotations

import pytest
from insurer_support import analysis

from valor import insurernote, report
from valor.notecheck import check_note
from valor.printed import qualifier_defs


def codes(text: str) -> list[str]:
    return [p.code for p in insurernote.problems(text, lambda at: True, {})]


FULL = "El ratio combinado, neto de reaseguro y sin descontar, fue del 92,6 %."
SOLVENCY = "El ratio de solvencia del grupo, con la fórmula estándar, es del 181 %."


# twenty sentences a writer of a note may well say, and twenty that the rules must stop
GOOD = [
    FULL,
    "El ratio combinado fue del 92,6 %: la empresa lo da neto de reaseguro y con descuento.",
    "El ratio de solvencia individual, con la fórmula estándar, es del 183 %.",
    "El ratio de solvencia del grupo, calculado con un modelo interno parcial, es del 181 %.",
    f"## 1. Negocio\n\n{FULL}\n\nDespués el ratio combinado bajó.",
    "## 4. Cifras\n\n<!-- valor-table:metrics_insurer -->\n| Ratio combinado | 92,6 % |\n"
    "<!-- /valor-table:metrics_insurer -->\n",
    "De 2022 a 2025 los ingresos por seguro crecieron un 20 %.",
    "Las primas brutas emitidas crecieron un 40 % desde 2018.",
    "Entre 2019 y 2023 los dividendos crecieron un 5 % al año.",
    "Las acciones en circulación bajaron un 3 % desde 2019.",
    "Entre 2018 y 2021 las primas crecieron un 5 %, todavía con la norma antigua.",
    "Las cifras anteriores a 2022 siguen la norma antigua y no se comparan con las de ahora.",
    "El flujo de caja libre no se calcula en una aseguradora porque mezcla el dinero de los asegurados.",
    "No usamos el ROCE ni el EV: en una aseguradora la deuda es parte del negocio.",
    "El EV carece de sentido para una aseguradora.",
    "La rentabilidad sobre el patrimonio de 2025 fue del 22,5 %.",
    "El margen técnico medio de 2022–2025 fue del 5,0 %, con su peor año en 2023.",
    "La reserva ve un valor de eventos y no los detalla.",
    "La empresa dice: [dato: A1, p. 3; «el ratio combinado mejora»]",
    "El dinero de los asegurados creció un 8 % en 2025.",
]
RATIO, GROWTH, RULED = "insurer_ratio_unqualified", "insurer_growth_across_break", "insurer_measure_ruled_out"
BAD = [
    (RATIO, "El ratio combinado de 2025 fue del 92,6 %."),
    (RATIO, "La empresa cerró el año con un ratio combinado del 92,6 %, neto de reaseguro."),
    (RATIO, "Su ratio combinado, sin descontar, se quedó en el 92,6 %."),
    (RATIO, "El ratio de solvencia se quedó en el 183 %."),
    (RATIO, "El ratio de solvencia del grupo es del 181 %."),
    (RATIO, "Con la fórmula estándar, el ratio de solvencia es del 183 %."),
    (RATIO, "Los ratios combinados de estos años se movieron entre el 92,6 % y el 104,1 %."),
    (GROWTH, "Entre 2019 y 2025 las primas crecieron un 30 %."),
    (GROWTH, "El beneficio se ha duplicado desde 2019 y ya es 2 veces el de entonces."),
    (GROWTH, "Los ingresos por seguro pasaron de 900 millones en 2020 a 1.300 millones en 2025."),
    (GROWTH, "La siniestralidad mejoró 5 puntos entre 2021 y 2025."),
    (GROWTH, "La rentabilidad sobre el patrimonio subió del 8 % en 2020 al 22 % en 2025."),
    (GROWTH, "El resultado técnico cayó un 40 % de 2021 a 2022."),
    (GROWTH, "El patrimonio ha aumentado un 25 % desde 2018."),
    (GROWTH, "Las provisiones subieron un 12 % entre 2021 y 2023."),
    (RULED, "El flujo de caja libre fue de 120 millones."),
    (RULED, "Cotiza a 8 veces EV/EBIT."),
    (RULED, "Su ROCE del 15 % es bueno."),
    (RULED, "El FCF no acompaña al beneficio."),
    (RULED, "La caja libre cubre de sobra el dividendo."),
]


def test_there_are_twenty_of_each():
    assert (len(GOOD), len(BAD)) == (20, 20)


@pytest.mark.parametrize("text", GOOD)
def test_a_good_sentence_passes(text):
    assert codes(text) == []


@pytest.mark.parametrize(("code", "text"), BAD)
def test_a_bad_sentence_is_caught(code, text):
    assert codes(text) == [code]


def test_the_tables_of_the_engine_say_nothing():
    found = analysis()
    tables = [report.summary_figures(found), *report.metrics_tables(found).values()]
    assert any("Ratio combinado" in table for table in tables)
    assert codes("\n\n".join(tables)) == []


def test_the_sentences_of_the_engine_pass():
    # not COMBINED_GLOSS nor SOLVENCY_GLOSS: they define the term, and a note that names it says whose it is
    said = [report.CYCLE_SENTENCE, report.NEGATIVE_COST_SENTENCE, report.OLD_STANDARD_SENTENCE,
            report.OLD_STANDARD_NOTE, report.MINORITIES_SENTENCE, report.FOR_SALE_SENTENCE,
            report.MARGIN_GLOSS, report.NET_GLOSS, report.NO_SALES_NOTE,
            report.CONFIDENCE_SENTENCE.format(before=75, after=70)]
    for sentence in said:
        assert codes(sentence) == [], sentence


@pytest.mark.parametrize(("name", "label"), [row[:2] for row in report.METRIC_GROUPS["metrics_insurer"][2]])
def test_a_row_of_the_table_typed_with_its_label_passes(name, label):
    said = codes(f"{label}: 5 % en 2025.")
    # the two ratios say what they are when a note types them, as any mention of them
    assert said == ([RATIO] if name in ("combined_ratio", "solvency_ratio") else [])


@pytest.mark.parametrize("text", [
    f"## 1. Negocio\n\n{FULL}\n\n## 4. Cifras\n\nEl ratio combinado fue del 92,6 %.",
    "Las primas han crecido un 40 % desde 2018.",
])
def test_each_section_and_a_growth_since_a_year(text):
    assert len(codes(text)) == 1


@pytest.mark.parametrize("sentence", [
    "El beneficio creció un 80 % desde 2018.",
    "Las ganancias se multiplicaron por 2 puntos desde 2019.",
    "El ROE subió del 10 % en 2021 al 22 % en 2025.",
    "La rentabilidad sobre el patrimonio subió 4 puntos desde 2021.",
    "La siniestralidad bajó 5 puntos de 2021 a 2025.",
    "El ratio de gastos bajó 3 puntos desde 2020.",
    "El BPA creció un 40 % desde 2019.",
    "El dinero de los asegurados creció un 30 % desde 2021.",
    "El float creció un 30 % desde 2021.",
    "El valor contable por acción aumentó un 25 % entre 2020 y 2024.",
    "El reaseguro cedido creció un 30 % desde 2020.",
    "Los siniestros bajaron un 3 % desde 2020.",
    "El resultado neto creció un 12 % desde 2019.",
])
def test_every_line_that_changed_with_the_standard_is_read(sentence):
    assert codes(sentence) == ["insurer_growth_across_break"]


def test_the_words_the_engine_prints_for_the_discount_qualify_the_combined_ratio():
    words = qualifier_defs()["discounted"].choices
    assert set(words) == {"yes", "no", "unknown"}
    for said in words.values():
        assert codes(f"El ratio combinado, neto de reaseguro y {said}, fue del 92,6 %.") == [], said


def test_check_note_asks_it_of_an_insurer_only():
    text = "El ROCE es del doce por ciento."
    mine = check_note(text, {"kind": {"kind": "insurer"}})
    assert "insurer_measure_ruled_out" in [f.code for f in mine.findings]
    for run in ({}, {"kind": {"kind": "property_owner"}}, {"kind": {"kind": "nonsense"}}):
        assert "insurer_measure_ruled_out" not in [f.code for f in check_note(text, run).findings]


def test_a_commented_sentence_is_not_read():
    found = check_note("<!-- El ROCE es alto. -->\n", {"kind": {"kind": "insurer"}})
    assert "insurer_measure_ruled_out" not in [f.code for f in found.findings]
```

Modify `tests/test_kinds.py`:

```diff
@@ -68,7 +68,7 @@ TABLE = {
         insurance=False),
     "insurer": kinds.KindSpec(
         id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer",
-        **{**FINANCE, "rule_out": kinds.INSURER_RULE_OUT},
+        **{**FINANCE, "rule_out": kinds.INSURER_RULE_OUT, "judgement_keys": ("seguros.reservas",)},
         groups=(("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital")),
         qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, insurance=True),
 }
```

Modify `tests/test_skill_real_estate.py`:

```diff
@@ -329,7 +329,7 @@ def test_a_note_made_of_the_template_and_its_pieces_passes_the_checks_of_a_mixed
     for piece in PIECES.values():
         note = with_pieces(note, piece.read_text(encoding="utf-8"))
     written = fill(note, run)
-    for key in [k for keys in BUSINESS_KEYS.values() for k in keys]:
+    for key in [k for kind in ("property_owner", "developer") for k in BUSINESS_KEYS[kind]]:
         assert f"[juicio: {key}=no_lo_se]" in written, key
     for table in ("metrics_real_estate", "printed_measures"):
         assert written.count(f"{{{{valor-table:{table}}}}}") == 1, table
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_insurer_note.py tests/test_insurer_judgement.py tests/test_kinds.py tests/test_skill_real_estate.py --continue-on-collection-errors` — expected: `4 failed, 87 passed, 1 error` (`valor.insurernote` does not exist)

- [ ] **Step 3: implement**

Create `src/valor/insurernote.py`:

```python
"""Rule 8 of ``check-note`` for an insurer: what its note may not say (spec of insurers, H).

Rule 8 is one rule, with one module for each kind (``banknote``, and this one). Each answers
``problems(text, visible, run, passages)``; this one needs neither the run nor the passages. It reads the
prose only: a table is the engine's and says these things its own way, and a quoted passage is the company's.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

from valor.judgements import PARAGRAPH_BREAK, Problem
from valor.tablesyntax import table_blocks

# what a ratio must say beside it, the first time a section names it: each group needs one of its words.
# The second group of the combined ratio takes the words the engine itself prints for its qualifier
QUALIFIED = {"ratio combinado": (r"ratios? combinados?",
                                 (("reaseguro",),
                                  ("descont", "con descuento", "sin descuento", "descuento: no se sabe"))),
             "ratio de solvencia": (r"ratios? de solvencia",
                                    (("grupo", "individual"), ("estándar", "interno")))}
# lines that are another figure under IFRS 17 than before it, and what is computed from them (spec F).
# Dividends, shares and buybacks are not, nor are written premiums, which are not a line of the accounts.
BROKEN_LINES = re.compile(
    r"\b(primas?(?! (?:brutas )?(?:devengadas|escritas|emitidas|suscritas))|ingresos (?:por|de) seguros?|"
    r"gastos del servicio|resultado (?:técnico|de suscripción|del servicio|neto|del ejercicio)|"
    r"margen técnico|"
    r"ratio combinado|siniestralidad|ratio de gastos|reaseguro|siniestros|provisiones|pasivos por seguro|"
    r"dinero de los asegurados|float|beneficios?|ganancias?|BPA|ROE|rentabilidad sobre (?:el )?patrimonio|"
    r"patrimonio|valor contable)\b", re.IGNORECASE)
# the verbs a change is said with; «bajo» is left out, it is nearly always «under»
GROWTH = re.compile(r"\b(crec\w+|aument\w+|sub(?:e|en|i[óod]|ier)\w*|c(?:ae|ayó|aen|aída|aye)\w*|descen\w+|"
                    r"baj(?!o\b)\w+|reduc\w+|redu[jc]\w+|multiplic\w+|duplic\w+|triplic\w+|empeor\w+|"
                    r"mejor(?:a|ó|an|aron|ad[oa]s?)\b|pas(?:a|ó|an|aron|ado)\s+de\s+(?=\d))", re.IGNORECASE)
AMOUNT = re.compile(r"\d\s*%|\bveces\b|\bpuntos\b|\bmillones\b")
YEAR = re.compile(r"(?<![\d.,])(19\d\d|20\d\d)(?![\d]|[.,]\d)")
FIRST_COMPARABLE_YEAR = 2022
RULED_OUT = re.compile(r"(?i:(?:flujos? de )?caja libre)|\b(?:FCF|EV|VE|ROCE)\b")
# a sentence that says why the figure does not apply: it denies it and gives the reason
DENIAL = re.compile(r"\b(no|tampoco|ni|carece)\b", re.IGNORECASE)
CAUSE = re.compile(r"\b(porque|ya que|pues|puesto que|por regla|al ser|(?:en|para) una aseguradora)\b",
                   re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[«¿¡A-ZÁÉÍÓÚÑ])")


def _blank(chars: list[str], start: int, end: int) -> None:
    for i in range(start, end):
        if chars[i] != "\n":
            chars[i] = " "


def _prose(text: str, visible) -> str:
    """The note without what is not the writer's prose, offsets kept: comments, tables, markers."""
    chars = list(text)
    for start, end, _ in table_blocks(text):
        _blank(chars, start, end)
    for found in re.finditer(r"\[(?:juicio|cita|dato|externa)[^\]]*\]", text):
        _blank(chars, found.start(), found.end())
    for i in range(len(chars)):
        if chars[i] != "\n" and not visible(i):
            chars[i] = " "
    return "".join(chars)


def _paragraphs(prose: str) -> Iterator[tuple[int, int, str]]:
    """``(section, start, paragraph)``: a section opens at each ``## `` heading; headings are not prose."""
    section, start = 0, 0
    breaks = [*PARAGRAPH_BREAK.finditer(prose)]
    for end, after in [*((b.start(), b.end()) for b in breaks), (len(prose), len(prose))]:
        paragraph = prose[start:end]
        section += len(re.findall(r"(?m)^## ", paragraph))
        body = re.sub(r"(?m)^#.*$", lambda m: " " * len(m[0]), paragraph)
        if body.strip():
            yield section, start, body
        start = after


def _sentences(start: int, paragraph: str) -> Iterator[tuple[int, str]]:
    at = 0
    for end in [*(m.start() for m in SENTENCE_END.finditer(paragraph)), len(paragraph)]:
        yield start + at, paragraph[at:end]
        at = end


def _grows_across(sentence: str) -> bool:
    """A growth, with its amount, of a line that breaks, from before 2022 to 2022 or later."""
    years = [int(y) for y in YEAR.findall(sentence)]
    if not years or min(years) >= FIRST_COMPARABLE_YEAR:
        return False
    if max(years) < FIRST_COMPARABLE_YEAR and not re.search(r"(?i)\bdesde\b", sentence):
        return False
    return all(pattern.search(sentence) for pattern in (BROKEN_LINES, GROWTH, AMOUNT))


def problems(text: str, visible: Callable[[int], bool], run: dict[str, Any],
             passages: Sequence[int] = ()) -> list[Problem]:
    """``visible(offset)``: whether the reader sees that character of the note."""
    found: list[Problem] = []
    named: set[tuple[int, str]] = set()
    for section, start, paragraph in _paragraphs(_prose(text, visible)):
        lower = " ".join(paragraph.lower().split())
        for ratio, (spelled, groups) in QUALIFIED.items():
            if re.search(spelled, lower) and (section, ratio) not in named:
                named.add((section, ratio))
                if not all(any(word in lower for word in group) for group in groups):
                    found.append(Problem(
                        "insurer_ratio_unqualified", start, ratio,
                        f"the first «{ratio}» of a section says what it is in the same paragraph: "
                        + "; ".join(" o ".join(f"«{w}»" for w in group) for group in groups)))
        for at, sentence in _sentences(start, paragraph):
            if _grows_across(sentence):
                found.append(Problem("insurer_growth_across_break", at, " ".join(sentence.split())[:80],
                                     "the accounts of an insurer change standard between 2021 and 2022: no "
                                     "growth of this line is measured across it"))
            explained = DENIAL.search(sentence) and CAUSE.search(sentence)
            if not explained and (term := RULED_OUT.search(sentence)):
                found.append(Problem("insurer_measure_ruled_out", at + term.start(), term[0],
                                     "this measure does not apply to an insurer: name it only in a sentence "
                                     "that says why"))
    return found
```

Modify `plugin/skills/value-analyst/contract.toml`. **Add the entries to each list as it is in your tree; never replace the line** with another copy of it (the bank plan and the FFO and sum-of-the-parts work add to the same lines):

- `[findings.check-note]` `modules`: add `"insurernote.py"`
- `[findings.check-note]` `codes`: add `"insurer_ratio_unqualified"`, `"insurer_growth_across_break"`, `"insurer_measure_ruled_out"`

Modify `plugin/skills/value-analyst/references/research.md`:

```diff
@@ -104,6 +104,7 @@ The keys and their values (`valor.judgements.KEYS`):
   `desfavorable`, `mixta`, `no_lo_se`.
 - `partes.valoracion` (a run with parts only): `favorable`, `desfavorable`, `mixta`, `no_lo_se`. With parts,
   `limite.financiera_cautiva` is compulsory too and agrees with the answer given to `valor group-part`.
+- `seguros.reservas` (an insurer): `prudentes`, `justas`, `insuficientes`, `no_lo_se`.
 - `limite.financiera_cautiva`: `material`, `no_material`, `no_lo_se` (a captive finance arm that distorts
   leverage and EV; read in the segment note of the annual report, an A source).
 
```

Modify `src/valor/judgements.py`:

```diff
@@ -64,6 +64,7 @@ KEYS: dict[str, tuple[str, ...]] = {
     **{f"direccion.{m}": ASSESSMENT for m in MANAGEMENT},
     **{key: ASSESSMENT for keys in BUSINESS_KEYS.values() for key in keys},
     "partes.valoracion": ASSESSMENT,
+    "seguros.reservas": ("prudentes", "justas", "insuficientes", UNKNOWN),  # its own scale
     "propiedad": ("fundador", "familiar", "estado", "financiero", "dispersa", UNKNOWN),
     **{f"virtud.{v}": ASSESSMENT for v in VIRTUES},
     "promesa": ("cumplida", "incumplida", "parcial", "pendiente"),
@@ -185,6 +186,15 @@ def _strong(tiers: list[tuple[str, str]]) -> bool:
     return len(hosts) >= 2 and any(t == "C" for t, _ in tiers)
 
 
+def _wrong_kind(key: str) -> str:
+    """Why a judgement of another kind is refused; the sentence of a property company is the one it had."""
+    owner = next(spec for spec in SPECS.values() if key in spec.judgement_keys)
+    if owner.block == "real_estate":
+        return (f"{key} is a judgement of a property company: the run does not say this company has that "
+                "business")
+    return f"{key} is a judgement of the kind {owner.id}: the run does not say this company is one"
+
+
 def check(text: str, run: dict[str, Any], visible,
           passages: Sequence[int] = ()) -> tuple[list[Marker], list[Problem]]:
     """Every marker of the note that the reader sees (``visible(offset)``), and the problems of each;
@@ -207,9 +217,7 @@ def check(text: str, run: dict[str, Any], visible,
             continue
         markers.append(found)
         if found.key in of_a_business and found.key not in theirs:
-            problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80],
-                                    f"{found.key} is a judgement of a property company: the run does not "
-                                    "say this company has that business"))
+            problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80], _wrong_kind(found.key)))
         if found.key == "partes.valoracion" and found.key not in theirs:
             problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80],
                                     f"{found.key} has nothing to judge: the run has no parts"))
```

Modify `src/valor/kinds.py`:

```diff
@@ -130,8 +130,7 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              intangibles_total=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
              pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True,
-             rule_out=INSURER_RULE_OUT,
-             insurance=True),
+             rule_out=INSURER_RULE_OUT, insurance=True, judgement_keys=("seguros.reservas",)),
 )}
 
 
```

Modify `src/valor/notecheck.py`:

```diff
@@ -43,6 +43,7 @@ from dataclasses import dataclass, field
 from decimal import Decimal
 from typing import Any
 
+from valor import insurernote, kinds
 from valor.citations import (
     CITA,
     QUOTE,
@@ -75,6 +76,8 @@ from valor.tokens import (
 )
 
 CHECK_FORMAT = "valor-check/1"
+# rule 8: one module for each kind of financial company (the bank's goes in here too)
+RULE_OF_KIND = {kinds.INSURER: insurernote}
 PARTS_HEADING = re.compile(r"(?m)^### +Las partes y lo que paga el precio[ \t]*$")
 FOREIGN_QUOTATIONS = 12  # a note may quote no more than these in another language (spec 2026-12-26)
 STRAY_ANCHOR = re.compile(r"<!--/?valor:?[^>]*-->")
@@ -343,6 +346,7 @@ def check_note(text: str, run: dict[str, Any]) -> CheckResult:
     _citations(live, run, result, counts)
     _judgements(live, run, result, counts, passages)
     _parts_heading(live, run, result)
+    _of_its_kind(live, run, result, passages)
     markers = _externals(live, run, result, counts)
     if live.unclosed is not None:
         result.findings.append(Finding(6, "comment_unterminated", live.line_of(live.unclosed), "<!--",
@@ -466,6 +470,17 @@ YEAR_HINT = ("; if it is a year, follow it with a comma, a full stop or a word l
              "(see tokens.FOLLOWERS)")
 
 
+def _of_its_kind(live: _Text, run: dict[str, Any], result: CheckResult, passages: list[int]) -> None:
+    """Rule 8: what the note of a financial company may not say, by the module of its kind; it blanks
+    nothing."""
+    module = RULE_OF_KIND.get((run.get("kind") or {}).get("kind"))
+    if module is None:
+        return
+    for problem in module.problems(live.original, lambda at: not live.in_comment(at), run, passages):
+        result.findings.append(Finding(8, problem.code, live.line_of(problem.at), problem.token,
+                                       problem.message))
+
+
 def _scan(view: View, live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int],
           clauses: list[tuple[int, int]]) -> None:
     """Every numeric token of the printed view: whose it is, or what frees it, or a finding."""
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_insurer_judgement.py tests/test_insurer_note.py tests/test_kinds.py tests/test_judgements.py tests/test_notecheck.py tests/test_skill_contract.py tests/test_skill_template.py tests/test_skill_real_estate.py && .venv/bin/ruff check src tests` — expected: `404 passed`, `All checks passed!`

- [ ] **Step 5: mutation rows** (`--task ins-14`)

```toml
[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "if not all(any(word in lower for word in group) for group in groups):"
new = "if False:"
tests = ["tests/test_insurer_note.py"]
note = "a ratio without its qualifiers fails (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "if re.search(spelled, lower) and (section, ratio) not in named:"
new = "if re.search(spelled, lower) and (0, ratio) not in named:"
tests = ["tests/test_insurer_note.py"]
note = "the first mention of each section, not of the note (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "if not years or min(years) >= FIRST_COMPARABLE_YEAR:"
new = "if not years:"
tests = ["tests/test_insurer_note.py"]
note = "growth within the new standard passes (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "explained = DENIAL.search(sentence) and CAUSE.search(sentence)"
new = "explained = DENIAL.search(sentence)"
tests = ["tests/test_insurer_note.py"]
note = "a ruled out measure needs the reason, not only a denial (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/notecheck.py"
old = "    _of_its_kind(live, run, result, passages)\n"
new = ""
tests = ["tests/test_insurer_note.py"]
note = "the three rules run on the note of an insurer"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "float|beneficios?|ganancias?|BPA|ROE|"
new = "float|"
tests = ["tests/test_insurer_note.py"]
note = "profit and return on equity do not grow across the two standards either (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "(\"descont\", \"con descuento\", \"sin descuento\", \"descuento: no se sabe\")"
new = "(\"descont\",)"
tests = ["tests/test_insurer_note.py"]
note = "the words the engine prints are accepted (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "r\"ratios? combinados?\""
new = "r\"ratio combinado\""
tests = ["tests/test_insurer_note.py"]
note = "the plural names the ratio too (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "sub(?:e|en|i[óod]|ier)"
new = "sub(?:e|en|i[óod])"
tests = ["tests/test_insurer_note.py"]
note = "«subieron» is a growth (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "|pas(?:a|ó|an|aron|ado)\\s+de\\s+(?=\\d)"
new = ""
tests = ["tests/test_insurer_note.py"]
note = "«pasaron de ... a ...» is a growth (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "|\\bmillones\\b"
new = ""
tests = ["tests/test_insurer_note.py"]
note = "a growth said in millions is a growth figure (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/insurernote.py"
old = "(?:FCF|EV|VE|ROCE)"
new = "(?:EV|VE|ROCE)"
tests = ["tests/test_insurer_note.py"]
note = "FCF is the free cash flow by another name (H)"

[[mutation]]
task = "ins-14"
file = "src/valor/judgements.py"
old = "if owner.block == \"real_estate\":"
new = "if False:"
tests = ["tests/test_insurer_judgement.py"]
note = "the sentence of a property judgement is the one it had"
```

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml plugin/skills/value-analyst/references/research.md src/valor/insurernote.py src/valor/judgements.py src/valor/kinds.py src/valor/notecheck.py tests/test_insurer_judgement.py tests/test_insurer_note.py tests/test_kinds.py tests/test_skill_real_estate.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the judgement and the note rules of an insurer"
```

## Task 15: The skill, and the kind is open

**Cloud session:** yes.

**Files**

- Create: `plugin/skills/value-analyst/references/insurer.md`
- Create: `plugin/skills/value-analyst/templates/note-insurer.md`
- Modify: `.claude-plugin/marketplace.json`
- Modify: `plugin/.claude-plugin/plugin.json`
- Modify: `plugin/agents/value-auditor-fable.md`
- Modify: `plugin/agents/value-auditor-opus.md`
- Modify: `plugin/agents/value-auditor-sonnet.md`
- Modify: `plugin/skills/value-analyst/SKILL.md`
- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `plugin/skills/value-analyst/references/interrogation.md`
- Modify: `plugin/skills/value-analyst/references/pdf.md`
- Modify: `src/valor/kinds.py`
- Test: `tests/test_skill_insurer.py` (new)
- Test: `tests/test_kind_cli.py`
- Test: `tests/test_kinds.py`
- Test: `tests/test_realestate.py`
- Test: `tests/test_skill_pdf.py`
- Test: `tests/test_skill_real_estate.py`

**Interfaces**

- Consumes: everything before.
- Produces: `references/insurer.md`, `templates/note-insurer.md`, the steps of `SKILL.md`, three theses for each auditor, a guide by school in `references/insurer.md`, the six compulsory questions of an insurer in `references/interrogation.md`, plugin 0.6.0, contract 2026.10, and `kinds.NOT_READY == {"bank"}` (if the bank plan opened its kind first, the empty set). The base's list of answers that cannot be taken loses its `insurer` line (`tests/test_realestate.py`).

If the bank plan moved the versions first, take the next ones. No example of the skill holds a figure of a company of the acceptance.

- [ ] **Step 1: write the failing tests**

Create `tests/test_skill_insurer.py`:

```python
"""The skill of an insurer (spec of insurers, H): the guide, the pieces of the note, the auditors and the kind
open to the command line."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from test_skill_plan10 import SKILL, flat
from test_skill_real_estate import sentences, with_pieces

from valor import insurernote, kinds, report
from valor.printed import catalogue

ROOT = Path(__file__).resolve().parent.parent
GUIDE = SKILL / "references" / "insurer.md"
PIECE = SKILL / "templates" / "note-insurer.md"


def test_the_kind_is_open():
    assert "insurer" not in kinds.NOT_READY


@pytest.mark.parametrize("path", [SKILL / "SKILL.md", ROOT / "plugin" / ".claude-plugin" / "plugin.json",
                                  ROOT / ".claude-plugin" / "marketplace.json"])
def test_the_description_covers_non_life_insurers(path):
    assert "European non-life insurers with an ESEF report included" in flat(path), path
    assert "not a bank, an insurer" not in flat(path), path


def test_an_insurer_with_no_esef_report_is_out_of_scope_and_the_skill_stops():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", "2. **Fetch twelve years.**")
    assert "An insurer with no ESEF report is out of scope: stop and tell Josemi" in step
    assert "banks, insurers, funds" not in step
    assert "financial_company_not_by_pdf" in flat(SKILL / "references" / "pdf.md")


def test_step_two_confirms_the_kind_and_step_three_records_first():
    text = flat(SKILL / "SKILL.md")
    for words in ("--kind insurer --kind-reason", "insurer_with_bank", "insurer_mixed",
                  "references/insurer.md", "insurer_check_pending", "templates/note-insurer.md"):
        assert words in text, words


def test_the_guide_names_every_measure_of_an_insurer():
    text = GUIDE.read_text(encoding="utf-8")
    wanted = {m.id for m in catalogue().values() if "insurer" in (m.groups or {}) or m.group in
              ("underwriting", "reserves", "capital")}
    assert {name for name in wanted if f"`{name}`" not in text} == set()


def test_the_guide_keeps_its_two_traps():
    text = flat(GUIDE)
    assert "Variazioni della passività per sinistri accaduti" in text and "do not record it" in text
    assert "record the one that a formula reproduces" in text


def test_the_guide_reads_an_insurer_by_school():
    text = flat(GUIDE, "## By school", "## Comparisons that are not valid")
    for school in ("Graham.", "Lynch.", "Dorsey.", "Buffett, Munger and Fisher."):
        assert school in text, school
    assert "«no aplicable»" in text and "the change of standard in 2022 cuts it" in text


def test_the_interrogation_checks_that_the_six_of_an_insurer_are_asked():
    text = flat(SKILL / "references" / "interrogation.md")
    for words in ("does the definition match the ratio", "is the good year the cycle",
                  "did the confidence level change", "before or after reinsurance",
                  "without transitional measures and adjustments", "without deferred taxes",
                  "one more point of combined ratio", "`valor audit-return --append`",
                  "Never write one of these questions yourself"):
        assert words in text, words


def test_the_pieces_of_the_note_go_where_their_headings_say():
    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       PIECE.read_text(encoding="utf-8"))
    for heading in ("Asegurar: qué gana y qué cobra", "Los siniestros de otros años",
                    "El dinero de los asegurados y dónde está invertido",
                    "Solvencia y lo que puede llegar al accionista"):
        assert f"### {heading}" in note, heading
    assert "[juicio: seguros.reservas=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: <<ids>>]" in note
    marks = re.findall(r"\{\{valor-table:([a-z_0-9]+)\}\}", PIECE.read_text(encoding="utf-8"))
    assert marks == ["metrics_insurer", "printed_measures", "old_standard"]
    assert set(marks) <= set(report.TABLE_ORDER)


def test_the_text_of_the_template_trips_none_of_the_three_rules():
    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       PIECE.read_text(encoding="utf-8"))
    filled = re.sub(r"<<[^>]*>>", "Texto", note)
    assert insurernote.problems(filled, lambda at: True, {}) == []


@pytest.mark.parametrize("new", [GUIDE, PIECE])
def test_no_long_sentence_of_these_files_is_in_another_file_of_the_skill(new):
    for other in SKILL.rglob("*.md"):
        if other != new:
            assert not sentences(new) & sentences(other), other.name


def test_no_example_holds_a_figure_of_an_acceptance_case():
    for path in (GUIDE, PIECE, SKILL / "SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for figure in ("1076705", "1,076,705", "92.62", "92,6", "12869", "12,869", "15410", "15,410"):
            assert figure not in text, (path.name, figure)


@pytest.mark.parametrize("model", ["sonnet", "opus", "fable"])
def test_each_auditor_has_the_theses_of_an_insurer(model):
    text = flat(ROOT / "plugin" / "agents" / f"value-auditor-{model}.md")
    assert "For `insurer`" in text and "`developer` or `insurer`" in text
    assert "lower confidence level" in text and "cannot reach the shareholder" in text


def test_the_versions_of_the_plugin_are_those_of_this_change():
    assert json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(
        encoding="utf-8"))["version"] == "0.6.0"
```

Modify `tests/test_kind_cli.py`:

```diff
@@ -60,7 +60,6 @@ def test_an_answer_that_changes_the_kind_is_not_announced_as_a_change(capsys, tm
 @pytest.mark.parametrize(("options", "error"), [
     (("--kind", "developer", "--kind-reason", "r"), "kind_not_ready"),
     (("--kind", "bank", "--kind-reason", "r"), "kind_not_ready"),
-    (("--kind", "insurer", "--kind-reason", "r"), "kind_not_ready"),
     (("--kind", "bank"), "usage"),
     (("--kind", "bank", "--also", "developer", "--kind-reason", "r"), "kind_refused"),
     (("--kind", "property_owner", "--also", "insurer", "--kind-reason", "r"), "kind_refused"),
```

Modify `tests/test_kinds.py`:

```diff
@@ -41,7 +41,7 @@ def test_a_kind_with_measures_of_its_own_says_its_names_and_three_groups(kind, n
 
 
 def test_the_two_financial_kinds_are_candidates_with_their_own_refusal_and_are_not_open():
-    assert kinds.NOT_READY == {"bank", "insurer"} and kinds.FINANCIAL == ("bank", "insurer")
+    assert kinds.NOT_READY == {"bank"} and kinds.FINANCIAL == ("bank", "insurer")
     assert [kinds.spec(k).pending_code for k in kinds.FINANCIAL] == ["bank_check_pending",
                                                                      "insurer_check_pending"]
     assert kinds.spec("bank").qualifiers == ("perimeter",) and not kinds.spec("insurer").qualifiers
```

Modify `tests/test_realestate.py`:

```diff
@@ -228,7 +228,6 @@ def test_the_answer_of_the_options_of_fetch(args, expected):
     (("property_owner", "property_owner", "r"), "kind_refused"),
     (("developer", "developer", "r"), "kind_refused"),
     (("bank", None, "r"), "kind_not_ready"),
-    (("insurer", None, "r"), "kind_not_ready"),
     (("bank", "developer", "r"), "kind_refused"),
     (("bank", None, ""), "usage"),
     (("property_owner", "insurer", "r"), "kind_refused")])
```

Modify `tests/test_skill_pdf.py`:

```diff
@@ -331,8 +331,8 @@ def test_the_guide_says_what_an_upgrade_of_the_label_table_does_to_the_stored_fi
 # ---- the contract ---------------------------------------------------------------------------------------
 
 
-def test_the_contract_is_version_2026_9_and_gives_the_pdf_findings_their_modules():
-    assert CONTRACT["version"] == "2026.9"
+def test_the_contract_is_version_2026_10_and_gives_the_pdf_findings_their_modules():
+    assert CONTRACT["version"] == "2026.10"
     group = CONTRACT["findings"]["pdf-import"]
     assert set(group["modules"]) == {f"pdf/{m}.py" for m in (
         "assemble", "candidates", "checks", "identities", "importer", "labels")}
```

Modify `tests/test_skill_real_estate.py`:

```diff
@@ -257,8 +257,8 @@ def test_the_description_covers_european_property_companies(path):
 def test_the_versions_moved():
     contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
     plugin = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
-    assert contract["version"] == "2026.9"
-    assert plugin["version"] == "0.5.0"
+    assert contract["version"] == "2026.10"
+    assert plugin["version"] == "0.6.0"
 
 
 def test_step_one_no_longer_refuses_a_property_company():
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_skill_insurer.py tests/test_skill_real_estate.py tests/test_skill_pdf.py tests/test_kinds.py tests/test_realestate.py` — expected: failures in the new file, the versions, `NOT_READY` and the words of the contract (24 on the trial copy)

- [ ] **Step 3: implement**

Create `plugin/skills/value-analyst/references/insurer.md`:

```markdown
# A company that sells non-life insurance

For a company with `insurer` in `kind.kind`. It is paid before it knows what the sale costs: the premium comes in today
and the claims are paid later, some of them years later. You are judging four things: whether insuring itself makes
money, whether the provisions for past claims hold, where the policyholders' money is, and how much of the capital can
reach the shareholder.

## What not to use here

- **Free cash flow, EV, EV/EBIT, ROCE, ROIC, net debt, interest cover and the current ratio**: the engine refuses them.
  The cash is premiums not yet paid out as claims, and the investments are not spare money.
- **The EBIT margin and the gross margin**: the measure of the business is the underwriting margin.
- **Figures published under IFRS 4**, for 2021 and before and in the reports of those years: the table «Norma antigua»
  holds them and no line joins them to the later ones. A balance at 1 January 2022 is not the close of 2021.

## Measures to record

`printed-measures.md` says the options of each. The company stays pending, with no figure at all, until the engine has
its total liabilities, `insurance_liabilities` and `paa_liabilities`. Every other needed one that is left out is a gap
on the first page.

| | |
|---|---|
| Needed if no standard tag gives the whole line | `insurance_service_expenses`, `insurance_service_result`, `reinsurance_result`, `insurance_liabilities` |
| Needed | `reinsurance_assets`, `insurance_assets`, `reinsurance_liabilities`, `paa_liabilities` (latest year), `non_attributable_expenses`, `insurance_finance_result`, `combined_ratio`, `reinsurance_expense`, `past_claims_estimate`, `risk_adjustment_confidence`, `invested_assets`, `investment_result`, `hybrid_capital`, `hybrid_coupon`, `shares_outstanding`, `solvency_ratio`, `own_funds`, `solvency_requirement`, `solvency_ratio_unadjusted` |
| Needed only if the ratio divides by a figure outside the accounts | `combined_ratio_base` |
| If printed | `loss_ratio`, `expense_ratio`, `gross_written_premiums`, `risk_adjustment_service_change`, `dividends_paid`, `share_repurchases`, `scr_deferred_tax_adjustment`, `valuation_adjustments` |

`invested_assets`, `shares_outstanding` and `risk_adjustment_confidence` are wanted at the close and at the opening of
the latest year. When a line does not exist, record it with `--absent` and the passage that shows it, one year at a
time: a year left out is a gap, never a zero.

## Where each figure is

- **Income statement**: insurance revenue, the expenses of the insurance service, the reinsurance lines and the
  result of the insurance service. Some companies print that result before reinsurance and others after it; record it
  as printed, and the engine proves which from the other three lines. If it answers `underwriting_result_unproved`,
  one of them was read wrong or a line is missing.
- **Balance sheet**: the assets and liabilities of insurance and of reinsurance contracts, and the investments, line by
  line. Receivables are not investments, nor are those that back unit-linked contracts.
- **Notes**: the split of the liabilities by measurement model (`paa_liabilities`), the movement of the liability for
  incurred claims (the change of past claims), the movement of the risk adjustment, its confidence level, the finance
  result of the insurance contracts, the treasury shares.
- **Management report**: the combined ratio with its two parts, the written premiums, the definition of each.
- **Solvency and financial condition report (SFCR)**, a separate PDF of the company's website, fetched with
  `valor pdf-fetch` and recorded from it: eligible own funds, the capital requirement, the ratio, what transitional
  and adjustment measures add, what deferred taxes take off the requirement, and the dividends already deducted.

## Traps

- The standard tag of the liabilities of insurance contracts is at some companies the whole liability and at others a
  small line of amounts to pay. The same happens with the reinsurance assets, which may be tagged in part. Compare
  every tagged total with the balance sheet and record the printed one when they differ.
- The row «Variazioni della passività per sinistri accaduti» of the Italian layout is not proved to be the service of
  past years: do not record it as `past_claims_estimate`. Without another table that says it, the figure is a gap.
- When the report prints several combined ratios, record the one that a formula reproduces. The line under the table
  says which formulas give the printed figure and which could not be tried.
- A table of claims development is often before reinsurance. Record `--reinsurance net` only when the sign of the
  reinsurers' column can be tied to the balance or to the result.
- The 2022 report is on the old standard and the 2023 one restates 2022: take 2022 from the second.
- A solvency ratio at an interim date is not the one of the close of the year.
- Shares bought for staff plans are not a repurchase that pays the shareholder.

## How to read the combined ratio

It is what claims and expenses take of each unit of premium: under one hundred the insurance made money before what
the investments earn. It only compares with another when both take reinsurance out in the same way, both discount or
neither does, both use the same accounting standard, divide by the same base and leave the same expenses out. Set it
beside the engine's «Margen técnico», which is made the same way for every company, and beside the margin after the
expenses left out of the service. One year says little: look at the worst comparable one, and ask what weather and
large claims each year had and what reinsurance took of them.

## How to read the reserves

The claims not yet paid are an estimate. A result that comes from lowering the estimate of old claims does not repeat
by itself; a company that lowers it every year may be prudent when it sets it, or may be releasing what it needs
later. A lower confidence level of the risk adjustment releases profit with no claim having changed. Say what the
report gives of both and what it does not. A discounted liability makes the ratio better while rates are high.

## How to read solvency

The ratio is eligible own funds over the capital the rule asks for. Say its perimeter (group or one company), its model
(standard, with own parameters, partial or internal) and its date. Read it again without transitional measures and
adjustments, and without what deferred taxes take off the requirement. Own funds are not the accounting equity: never
compare one with the other, and never a solo ratio with the equity of the group. What can be paid is limited also by
what the subsidiaries may send to the parent. The sensitivities two companies publish are not made the same way: they
say what moves each one, not which is safer.

## By school

What each of the four ways of looking asks of an insurer, when the note reaches its part.

- **Graham.** Size is the insurance revenue; profit and dividends without a gap, PER and price to book are asked as
  of any company. The criterion of financial strength answers «no aplicable» with its reason, which is not a fail.
  Growth over ten years is unknown: the change of standard in 2022 cuts it.
- **Lynch.** Say what type of company it is and set its growth against its price. Ask whether the growth was bought
  by cutting prices: written premiums beside the loss ratio. A PEG only where every year it uses is on the new
  standard.
- **Dorsey.** A cost advantage shows in the expense ratio; then habit and distribution. Claim no switching cost in
  motor cover without a proof.
- **Buffett, Munger and Fisher.** What the float costs, whether the company keeps its discipline when prices fall,
  and whether its reserves are honest. An underwriting loss is the price paid for the float.

## Comparisons that are not valid

- Two combined ratios with different reinsurance, discount, standard, base or excluded expenses.
- A company under the premium allocation approach with one that measures most contracts by the general model.
- Solvency ratios of different perimeters, models or dates.
- Growth that crosses 2021 and 2022 in any line that the new standard changes.
- The price of an insurer with the price of a company outside insurance by PER alone: look at price to book beside
  the return on equity.
```

Create `plugin/skills/value-analyst/templates/note-insurer.md`:

```markdown
Pieces of `note.md` that only the note of an insurer has: put each one last in the section named above it, below its
own heading, save the one of the summary, which says where it goes. None of the English here is copied into the note.

The first mention in each section of the combined ratio carries, in its paragraph, how it treats reinsurance and whether
it is discounted; that of the solvency ratio, whether it is of the group or of one company and whether the model is the
standard or an internal one. The `fcf_bridge` and `compare` markers are deleted, and the rows that the general tables
say are left out by rule are not looked for. If the run has no `old_standard` table, delete its marker. In «Último
periodo» of the summary give the change of the insurance revenue and of the underwriting result, quoted from the
interim report, in place of sales and EBIT.

**Resumen**, in place of the line «De qué depende»:

De qué depende: <<en una o dos frases: qué tiene que pasar con los siniestros y con las primas para que el margen técnico se mantenga, y el dato que avisaría primero>>.

**Section 4**, after the general tables

### Asegurar: qué gana y qué cobra

{{valor-table:metrics_insurer}}

{{valor-table:printed_measures}}

{{valor-table:old_standard}}

<<Qué asegura, a quién y por qué canal; cómo ha ido el precio frente al coste de los siniestros; el margen técnico de cada año comparable y el peor de ellos; qué parte de los gastos queda fuera del ratio de la empresa; las pérdidas por contratos onerosos, si las hay, con su pasaje. Si el ratio de la empresa y el margen del motor cuentan cosas distintas, cuál y por qué.>>

### Los siniestros de otros años

<<Cuánto cambió este año la estimación de lo que cuestan los siniestros de años anteriores, antes o después de reaseguro, y en los años que haya; el ajuste por riesgo y su nivel de confianza, si ha cambiado y qué dice la empresa de por qué; las catástrofes del año y qué cubrió el reaseguro.>> [juicio: seguros.reservas=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: <<ids>>]

### El dinero de los asegurados y dónde está invertido

<<Cuánto dinero de los asegurados hay y cuánto cuesta; la cartera por clases, con lo que pesa lo más arriesgado; las plusvalías o minusvalías que aún no están en resultados; quiénes son los reaseguradores, su calificación y cuánto deben.>>

### Solvencia y lo que puede llegar al accionista

<<El ratio de solvencia con su perímetro, modelo y fecha; sin medidas transitorias ni de ajuste y sin el efecto de los impuestos diferidos; los fondos propios por niveles; los dividendos ya descontados; qué limita lo que la matriz recibe de sus filiales; lo pagado en el año frente al beneficio y las acciones emitidas o recompradas.>>
```

Modify `.claude-plugin/marketplace.json`:

```diff
@@ -5,7 +5,7 @@
     {
       "name": "value-analyst",
       "source": "./plugin",
-      "description": "Value-investing analysis of a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict."
+      "description": "Value-investing analysis of a listed company that is not a bank or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report and European non-life insurers with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict."
     }
   ]
 }
```

Modify `plugin/.claude-plugin/plugin.json`:

```diff
@@ -1,6 +1,6 @@
 {
   "name": "value-analyst",
-  "version": "0.5.0",
-  "description": "Value-investing analysis of a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict.",
+  "version": "0.6.0",
+  "description": "Value-investing analysis of a listed company that is not a bank or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report and European non-life insurers with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict.",
   "author": {"name": "JMcordobamendez"}
 }
```

Modify `plugin/agents/value-auditor-fable.md`:

```diff
@@ -54,8 +54,8 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
-`developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner`,
+`developer` or `insurer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
@@ -74,6 +74,17 @@ For `developer`:
 3. The profit is appraisal and work for its own joint ventures, not homes sold to third parties.
 4. The debt fell because it is not buying land.
 
+For `insurer` (three theses: the fourth of the other lists does not exist here):
+
+1. The profit comes from new estimates of old claims or from a lower confidence level.
+2. The growth was bought with low prices that will show in later claims.
+3. The capital is weaker than its solvency ratio says, or cannot reach the shareholder.
+
+And ask of an insurer, where the note is silent: does the company's definition of the combined ratio match the
+figure; is the good year the cycle or the weather; did the confidence level change and what does the company say
+of why; are past claims before or after reinsurance; what is the solvency ratio without adjustments and without
+deferred taxes; what would one more point of combined ratio cost.
+
 And ask of an owner, where the note is silent: do the cited pages allot to the items taken off the profit
 the tax and the share of the minorities tied to what was removed, or more than that? Is the company's own recurring
 figure read as the same measure as the engine's, when it leaves out what the company chooses?
```

Modify `plugin/agents/value-auditor-opus.md`:

```diff
@@ -54,8 +54,8 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
-`developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner`,
+`developer` or `insurer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
@@ -74,6 +74,17 @@ For `developer`:
 3. The profit is appraisal and work for its own joint ventures, not homes sold to third parties.
 4. The debt fell because it is not buying land.
 
+For `insurer` (three theses: the fourth of the other lists does not exist here):
+
+1. The profit comes from new estimates of old claims or from a lower confidence level.
+2. The growth was bought with low prices that will show in later claims.
+3. The capital is weaker than its solvency ratio says, or cannot reach the shareholder.
+
+And ask of an insurer, where the note is silent: does the company's definition of the combined ratio match the
+figure; is the good year the cycle or the weather; did the confidence level change and what does the company say
+of why; are past claims before or after reinsurance; what is the solvency ratio without adjustments and without
+deferred taxes; what would one more point of combined ratio cost.
+
 And ask of an owner, where the note is silent: do the cited pages allot to the items taken off the profit
 the tax and the share of the minorities tied to what was removed, or more than that? Is the company's own recurring
 figure read as the same measure as the engine's, when it leaves out what the company chooses?
```

Modify `plugin/agents/value-auditor-sonnet.md`:

```diff
@@ -54,8 +54,8 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
-`developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner`,
+`developer` or `insurer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
@@ -74,6 +74,17 @@ For `developer`:
 3. The profit is appraisal and work for its own joint ventures, not homes sold to third parties.
 4. The debt fell because it is not buying land.
 
+For `insurer` (three theses: the fourth of the other lists does not exist here):
+
+1. The profit comes from new estimates of old claims or from a lower confidence level.
+2. The growth was bought with low prices that will show in later claims.
+3. The capital is weaker than its solvency ratio says, or cannot reach the shareholder.
+
+And ask of an insurer, where the note is silent: does the company's definition of the combined ratio match the
+figure; is the good year the cycle or the weather; did the confidence level change and what does the company say
+of why; are past claims before or after reinsurance; what is the solvency ratio without adjustments and without
+deferred taxes; what would one more point of combined ratio cost.
+
 And ask of an owner, where the note is silent: do the cited pages allot to the items taken off the profit
 the tax and the share of the minorities tied to what was removed, or more than that? Is the company's own recurring
 figure read as the same measure as the engine's, when it leaves out what the company chooses?
```

Modify `plugin/skills/value-analyst/SKILL.md`:

```diff
@@ -1,6 +1,6 @@
 ---
 name: value-analyst
-description: Analyse a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
+description: Analyse a listed company that is not a bank or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report and European non-life insurers with an ESEF report included, with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
 ---
 
 # value-analyst
@@ -86,11 +86,14 @@ Each step names the command it runs; the fields and codes written after a comman
      LEI and ask. Never choose. If `more` is true GLEIF has more candidates than the list shows: say the
      list is not whole. A European company with a 20-F is often both: an SEC candidate and an ESEF one
      with the same name. (`fetch` of an ambiguous name answers the error `ambiguous` (exit code 2).)
+   - **An insurer with no ESEF report is out of scope: stop and tell Josemi.** Its figures are read from the tagged
+     statements and completed from the page: do not import it as PDF (`valor pdf-import` answers
+     `financial_company_not_by_pdf`).
    - Once Josemi has chosen an SEC registrant, run `valor find <TICKER>` of the chosen one: with three
      candidates or fewer, `candidates[].in_scope` comes. If it is false, or `fetch` answers
-     `out_of_scope` (exit code 3), stop and say why: banks, insurers, funds and US property companies are
-     out of scope, and `--kind` does not bring them in (for an ESEF filer `fetch` says it from the bank or
-     insurer elements of its own statements).
+     `out_of_scope` (exit code 3), stop and say why: banks, funds, US insurers and US property companies are
+     out of scope, and `--kind` does not bring them in. An ESEF filer whose own statements have insurance
+     elements is not refused: `fetch` keeps it as a candidate (step 2). One with bank elements is out of scope.
 2. **Fetch twelve years.** `valor fetch <TICKER> --years 12` for an SEC registrant. For an ESEF filer
    `valor fetch <LEI> --years 12 --ticker <exchange ticker>` the first time (by its LEI or by one of its
    ISINs; `--ticker` names the company in the report, `--isin` records the ISIN of the share and GLEIF
@@ -158,6 +161,14 @@ Each step names the command it runs; the fields and codes written after a comman
    `references/homebuilder.md` too; for either, `references/printed-measures.md`. Step 2 is done when the kind
    is answered and those files are read.
 
+   **An insurer.** A `kind.candidate` with `insurer` means the statements have insurance elements. Read in the
+   latest annual report what the company insures and by which model it measures its contracts. A non-life insurer
+   under the premium allocation approach is answered `valor fetch <LEI> --kind insurer --kind-reason "<pasaje y
+   página>"`. A reinsurer or one that also writes life is `--kind reinsurer` or `--kind composite`, which answer
+   `kind_not_ready`: tell Josemi and stop. `kind_refused` with `insurer_with_bank` or `insurer_mixed` is a company
+   the engine does not analyse: say why and stop. Then read `references/insurer.md` and
+   `references/printed-measures.md`.
+
    A second question of the same kind, asked by `valor fetch`: when half the assets or more are stakes, or may
    be, the candidate is `holding`. It is a fund if the report calls it an alternative investment fund, a UCITS
    or an investment trust, if a manager outside the group runs it for a fee, or if holders can redeem at net
@@ -170,7 +181,10 @@ Each step names the command it runs; the fields and codes written after a comman
    gives a `latest_note` that, whatever its words, only means that none is stored. Look on the investors' page
    of the company for an interim report later than the last annual report, and import it as
    `references/pdf.md` says.
-3. **Resolve the gaps.** `valor gaps <TICKER>`. If the primary source in `cross_check.primary` is the
+3. **Resolve the gaps.** For an insurer, first record with `valor printed-measure` the figures that
+   `references/insurer.md` marks as needed. Until the lines of its check are answered `valor report-tables`
+   answers `insurer_check_pending` with what is missing; the other needed figures are gaps until they are
+   recorded. Then `valor gaps <TICKER>`. If the primary source in `cross_check.primary` is the
    SEC one, the analysis reads the 20-F: `primary_gaps` of that answer names its company (`sec:<CIK>`), and
    the gaps and the overrides are resolved there (run this step and the next with `sec:<CIK>` as the name; an
    override on it takes effect when the LEI is fetched again together with its 20-F by the SEC ticker, as the
@@ -388,7 +402,7 @@ Each step names the command it runs; the fields and codes written after a comman
      segment note shows none, `no_material`; if you cannot tell, `no_lo_se`.
 7. **Assemble and render.** Copy `templates/note.md` to the note. For a property company add the pieces of
    `templates/note-property-owner.md`, and with a developer those of `templates/note-homebuilder.md` too, each
-   where its heading says and each table once. Fill every `<<...>>` except the ones
+   where its heading says and each table once; for an insurer add those of `templates/note-insurer.md` instead. Fill every `<<...>>` except the ones
    that start «tras el interrogatorio»: those wait for step 9. The favourable reading of «Dos lecturas» is
    not one of them: it is written now, so that the audit copies carry it and the auditors question it like
    the rest. Then `valor render-note "<note>" "<run
```

Modify `plugin/skills/value-analyst/contract.toml`. **Add the entries to each list as it is in your tree; never replace the line** with another copy of it (the bank plan and the FFO and sum-of-the-parts work add to the same lines):

- `version`: the next one after the one you find (the trial copy went from `"2026.9"` to `"2026.10"`)

Modify `plugin/skills/value-analyst/references/interrogation.md`:

```diff
@@ -90,6 +90,14 @@ it out, dispatch another judge, and never put `[]` in its place. A question none
 force any more stays in the record. When the figures of a question are gone and its last answer quotes their
 page (`evidence_not_backed`), change that evidence and give the answer to a new judge.
 
+**An insurer asks six things**, whoever asks them: does the definition match the ratio; is the good year the
+cycle; did the confidence level change, and what does the company say of why; are past claims before or after
+reinsurance; what is the solvency ratio without transitional measures and adjustments, and without deferred taxes;
+what would one more point of combined ratio cost. When the three returns are in, check each: it is in a question of
+some auditor, or the note already answers it with its source. For one that is neither, dispatch auditor C again with
+its folder and the points that are missing; it adds them with `valor audit-return --append`, and you collect it
+again. Never write one of these questions yourself.
+
 **Sources of an auditor.** An auditor may store a contrary source in its own copy and name its id in the
 question (`sources`). If you rely on it in an answer, store the same URL in the real run (`valor
 snapshot`) and cite that id. A new snapshot changes the run: run `valor check-note` again, and before
```

Modify `plugin/skills/value-analyst/references/pdf.md`:

```diff
@@ -39,7 +39,9 @@ you never make one pass.
   is stored, so that its PDF years hang from that company. If the fetch answers `not_indexed` the company
   has no ESEF report at all: only then import it with
   `valor pdf-import <company> "<candidates file>" --no-esef`. **Not so a property company** (a SOCIMI, an
-  owner or a developer): with no ESEF report it is out of scope in this phase: stop and tell Josemi.
+  owner or a developer): with no ESEF report it is out of scope in this phase: stop and tell Josemi. **Nor an
+  insurer**: with no ESEF report it is out of scope, stop and tell Josemi; `valor pdf-import` answers
+  `financial_company_not_by_pdf` when what is stored or the labels of the pages say it is one.
 - The report comes from the investor-relations website of the company or from its country's officially
   appointed mechanism (CNMV, AMF, the FCA's National Storage Mechanism, AFM, Consob, the
   Unternehmensregister), never from a third party. If you find it in neither, ask Josemi: there is no other
```

Modify `src/valor/kinds.py`:

```diff
@@ -17,7 +17,7 @@ HOLDING = "holding"  # a candidate of the sum of the parts: never the kind of a
 BANK, INSURER = "bank", "insurer"
 FINANCIAL = (BANK, INSURER)
 # No command is answered one of these yet. The plan that opens a kind takes it out; a test empties the set.
-NOT_READY: frozenset[str] = frozenset({BANK, INSURER})
+NOT_READY: frozenset[str] = frozenset({BANK})
 # ``--kind`` also takes these, and answers ``kind_not_ready``: no plan opens them (spec of insurers, A).
 LATER_INSURERS = ("reinsurer", "composite")
 
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_skill_insurer.py tests/test_skill_real_estate.py tests/test_skill_pdf.py tests/test_skill_contract.py tests/test_skill_template.py tests/test_kinds.py tests/test_kind_cli.py tests/test_kind_pending.py tests/test_realestate.py && .venv/bin/ruff check src tests` — expected: all pass (on the trial copy four tests of the skill failed, the same four as on the copy before any change: its merge of the branches was approximate; on the real base they must pass)

- [ ] **Step 5: mutation rows** (`--task ins-15`)

```toml
[[mutation]]
task = "ins-15"
file = "src/valor/kinds.py"
old = "NOT_READY: frozenset[str] = frozenset({BANK})"
new = "NOT_READY: frozenset[str] = frozenset({BANK, INSURER})"
tests = ["tests/test_skill_insurer.py"]
note = "the kind is open"
```

- [ ] **Step 6: commit**

```bash
git add .claude-plugin/marketplace.json plugin/.claude-plugin/plugin.json plugin/agents/value-auditor-fable.md plugin/agents/value-auditor-opus.md plugin/agents/value-auditor-sonnet.md plugin/skills/value-analyst/SKILL.md plugin/skills/value-analyst/contract.toml plugin/skills/value-analyst/references/insurer.md plugin/skills/value-analyst/references/interrogation.md plugin/skills/value-analyst/references/pdf.md plugin/skills/value-analyst/templates/note-insurer.md src/valor/kinds.py tests/test_kind_cli.py tests/test_kinds.py tests/test_realestate.py tests/test_skill_insurer.py tests/test_skill_pdf.py tests/test_skill_real_estate.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: open the insurer kind with its guide and note pieces"
```

## Checks at the end of union 1b

Run by the controller, not by a task:

1. The whole suite with the three golden variables, and `tools/mutate.py` for `ins-1` to `ins-15` (with `ins-9a` and `ins-9b`).
2. `tests/test_report_baseline.py` passes with no baseline rewritten: the other companies did not change.
3. By hand, with the installed skill: fetch Línea Directa as an insurer in a scratch store, record the figures from its reports, render the tables and a note, `check-note` it and look at the PDF. No automated test renders a whole note of an insurer.
4. `claude plugin validate` if the repository's release steps ask for it.
