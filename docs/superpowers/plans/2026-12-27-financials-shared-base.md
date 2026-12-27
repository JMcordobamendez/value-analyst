# value-analyst: financials, the base that banks and insurers share (banks, phase 1)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer and one
> reviewer per task). Steps use checkbox (`- [ ]`) syntax.

**Goal:** build once everything the bank and the insurer plans share (a registry of kinds, the candidate and its
refusals, the machinery of recorded figures, the six shared figures and their formulas, the groups of the
auditors, the accounting breaks and the reading of a change of perimeter) without changing any company.

**Spec:** `docs/superpowers/specs/2026-12-26-banks-design.md` (sections «Phases», «Shared with insurers», B, F, G;
it rules on the shared base) and `docs/superpowers/specs/2026-12-26-insurers-design.md` of `feat/insurers` (what
it asks of the base: B, F, G). On the intangibles this plan follows the ruling of its review (ruling 6), not the
letter of either. Not in this plan: the check that accepts a bank or an insurer, their measures of
their own, their blocks, first pages, tables, rule-out tables, skill text, templates and auditors.

**Architecture:** `valor/kinds.py` is one table with a row per kind of company; every place that asked
`kind != general` asks it. A company a person names `bank` or `insurer` is stored as a candidate: it can be read
and recorded on, and no figure is computed until the check its kind plan registers (`cli.KIND_CHECKS`) misses
nothing. `valor printed-measure` learns places, signed parts, `--absent` and qualifiers. `metrics/equity.py` holds
tangible book, price to it, PER and payout. `valor/breaks.py` is the table of accounting breaks, which `Grid` cuts
by; `valor basis-reading ... perimeter` adds the break of one company.

**Tech stack:** Python 3.11+, SQLite, PyMuPDF, pytest, ruff (110 columns).

## Rulings needed

Each is decided in this plan the prudent way; say otherwise before the task named.

1. **«From phase 1 only the bank test names a bank»** (banks, «Close the hole») against «1. Shared base: No company
   changes» (banks, «Phases»). The sentence changes what `fetch` refuses, so it is left to the bank plan (2a).
2. **`--kind bank|insurer` answers `kind_not_ready`** and stores nothing (it answered `kind_refused`), for a kind in
   `kinds.NOT_READY`. The plan of each kind takes its kind out of that set when it opens it. Tests open it by
   patching the set (Task 3).
3. **`hybrid_coupon` takes both words.** The FFO records it as `--effect absent`; the spec of banks asks `--absent`
   for `hybrid_*`. Both store the same record (Tasks 6 and 9).
4. **`dividends_paid` takes no `--absent`** (the spec's list leaves it out): a year with none is the value `0` with
   its passage (`zero = true`) (Task 9).
5. **`shares_outstanding` accepts one printed figure too** (`--value`), when the report prints the number
   outstanding, besides the two parts. «With both pages» is read as: when it is worked out from two figures
   (Task 9).
6. **Intangibles** (ruled by the controller at the review, for both kinds). The base reads
   `ifrs-full:IntangibleAssetsAndGoodwill` as a raw sign of the balance sheet, not as a line of the chart, so
   `accounts` changes for nobody. Total tagged: it is what is taken off, and tagged parts that add up to more are a
   gap. No total: the two lines, or the one tagged, with a note. Nothing tagged: `intangibles_not_read`. A line in
   conflict or not read is never a zero (Task 8). **This supersedes section B of the insurers' spec**, which made
   the tangible book of Revo and Alm. Brand a gap only because the engine did not read that total. The comparison
   of the parts with the total has no tolerance: a difference of rounding is a gap too.
7. **A break applies once a stored year is reported on the new basis** (`adopted_year`), not only by its first
   comparable year: otherwise a series wholly on the old standard would be cut at 2026 for IFRS 18 before any 2027
   report exists (Task 11).
8. **The insurers' IFRS 18 lines** are not listed by either spec: `investment_result`, `insurance_finance_result`
   and `investment_yield`. **Their «2027 breaks two series»** is read as IFRS 18 with first comparable year 2026
   (adopted 2027), like the banks', and Solvency II with 2027 (Task 11).
9. **IFRS 17 moves a bank only with an insurer inside.** Nothing records that fact yet: `events_for` and `Grid`
   take `conditions`, and phase 3 passes `"insurer_inside"` (Task 11).
10. **The page of a perimeter reading.** The spec asks for «its page»; the stored text of an ESEF report has no
    pages (`documents.py` drops the form feeds). `--section` takes the locator the other readings take: a page where
    the document has pages, a note where it has none (Task 12).
11. **A perimeter reading is refused to a general and to a property company** (`reading_wrong_kind`): only the kinds
    whose averages it cuts record it (Task 12).
12. **Signed parts with an effect** store the size of the sum, and `--effect` says which way (Task 5).
13. **«The regulatory report as a cited PDF» needs no code here**: `printed-measure --pdf --url --published` already
    stores any PDF with its address and date. `pdf-fetch --accounts parent` and the mark of a replaced Pillar 3 are
    the bank plan's.
14. **One `--absent` record is one fiscal year.** Both specs allow one answer that names several years («the years
    that the session names one by one»), and the insurers count 23 records for Línea Directa with three of them
    naming 2025 and 2024. The store, the removal and the «one record per year» rule are all by year, so here the
    same passage is recorded once per year: 26 records, the same figures and the same passages (Task 6).
15. **A company whose two lines are tagged and not the total** is tested with made-up figures and no name of a real
    company: nothing invented carries one. The same test derives the intangibles of Línea Directa (54,366 thousand) from its printed tangible book per share
    (0.322 €) and its shares (Task 8).
16. **A bank the tags show** is let in only by `--kind` of the same kind, now or kept from an earlier fetch. Any
    other answer, `auto` included, stays `out_of_scope` and leaves the store as it was (Task 3).
17. **The window of a perimeter reading** is any filing filed from June of its first year on, with no upper bound,
    under the code `reading_filing_year` with its own words (Task 12).
18. **Shares in parts** ask for one figure without a place and at least one `/treasury` only in a measure of shares
    that has that place (today `shares_outstanding`) (Task 5).
19. **A signed part quoted with both signs** is refused with the code the sign already has,
    `printed_measure_negative` (Task 5).
20. **The total of the intangibles is kept for banks and insurers alone**, candidates included, zeros too, at every
    close that has figures: the detail of every company of today does not change. A company stored as a candidate
    before Task 8 holds none until it is fetched again (Task 8).

## Before the first task

This plan was written and tried on a trial merge of `main` `6a67169`, `feat/sotp` `c497277` and `feat/ffo`
`1a2762a` into `feat/banks` (`f147357`). Line numbers are those of that tree, and every edit is given as a diff
against it. **Both branches kept moving afterwards** (against `109ddd6` and `5c94a41` there are eight files in
conflict), so no list of conflicts here would be complete.

- [ ] `feat/sotp` and `feat/ffo` are merged into `main`.
- [ ] Whoever starts merges `main` into `feat/banks` and resolves. Then each diff of this plan is applied **by its
  meaning**, not by its line numbers: a hunk that no longer applies is written by hand.
- [ ] **What git does not see.** Check each of these after the merge:
  - `feat/sotp` renamed `reasons._percent` to `percent_of_share` and `feat/ffo` adds a new call of `_percent`.
    Merged, it is a `NameError` that only `ruff` or the path of that reason shows: `.venv/bin/ruff check src tests`
    names the line (`F821`).
  - `tests/test_recorded_debt.py` lists the modules that may name `lt_debt` and `st_debt`, and `metrics/parts.py`
    of `feat/sotp` names both. If it is still not listed, add
    `"metrics/parts.py": "the debt of a subsidiary of the sum of the parts"` to `NAMES_TAGGED_DEBT`.
  - The counts: the catalogue had **34** measures and the store ended at **SCHEMA_V11** (`group_part`). If either
    moved, redo the count of Task 9 and renumber V12 and V13.
  - `cmd_report_tables` in `cli.py`: the parts add `group_parts` to the documents and to the run. Keep them, with
    `every` and `record_kind` of Task 2 and Task 7 instead of `kind.kind != GENERAL` in `printed`.
  - `tools/mutations.toml` is append-only: both blocks stay, and each keeps its own `[[mutation]]` line.
  - A new question of a kind added by either branch: the scanner of Task 2 names it.
- [ ] What the tasks assume of the two branches: `metrics/parts.py` asks nothing about the kind (since
  `b6012df`); `printed.py` has `at_most`; `hybrid_coupon` is a measure with an effect, read by `metrics/ffo.py`;
  `report.py` has `HOLDING_AS_GENERAL`.
- [ ] `.venv/bin/python -m pytest -q` is green on the merged branch before Task 0.

## Global constraints

- TDD: the failing test first, seen failing for the stated reason.
- Every task closes with its own test files (the `Run:` line) and `.venv/bin/ruff check src tests`, not with the
  whole suite. The controller runs the whole suite in the background (30 to 60 minutes) when the lanes of «Order»
  are joined: after Task 4 and Task 7 are both in, after Task 9 and after Task 12:
  `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/fin-test-all`.
  No golden file is edited by hand.
- **Phase 1 changes no company.** The report of every company of today is the same **byte for byte**
  (`tests/test_report_baseline.py`). If a frozen company moves, stop and report it.
- Keys that the store, the run file and `contract.toml` have today keep their meaning.
- `tools/mutations.toml` is append-only: each task adds its rows under `task = "fin-N"` and sees each of them
  killed with `.venv/bin/python tools/mutate.py --task fin-N`. Each `old` text must appear exactly once in its
  file; if the code written differs from the plan's, change the row, not the code.
- Every new reason or note goes into `FAMILIES` (`reasons.py`).
- Some tests pin the whole engine and a task that trips one updates it in the same commit, as its diff shows: the
  modules that name a chart line (`tests/test_chart_closure.py`), the family sentences (`tests/test_reasons.py`)
  and the dumps of a database before and after a migration (`tests/test_store.py`, `tests/test_parts_record.py`).
- No printed sentence names a command (`tests/test_no_commands_printed.py`).
- Code, comments, commit messages in English; printed text in Spanish.
- No PDF and no large file in git: every PDF of a test is made by `tests/pdf_support.make_pdf`.
- No network and no pip in a task. Test data is synthetic.
- A figure of the spec that the frozen files contradict: stop and report it.
- Migrations take the next free number when merged. This plan writes `SCHEMA_V12` (Task 7) and `SCHEMA_V13`
  (Task 12).
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`,
  with the attribution lines the controller gives.

Commands below run from the root of the worktree. `$T` is
`PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/fin-test`.

## Where the engine asks for the kind of a company

Found with `grep` over `src/valor` on the merged tree. «G», «P», «D», «B», «I» are general, property_owner,
developer, bank and insurer. After Task 2 (Task 10 for the groups) each answer is a field of `kinds.SPECS`, and
`tests/test_kinds.py` fails when a new comparison of a kind appears outside its list.

| Site | What it asks | G | P | D | B | I | Field |
|---|---|---|---|---|---|---|---|
| `calc.py:303` `Grid.real_estate` | is the kind not general | no | yes | yes | yes | yes | replaced by `Grid.spec` |
| `metrics/blocks.py:238` | is the tagged total debt read | yes | no | no | no | no | `tagged_debt` |
| `metrics/graham.py:85` | the same | yes | no | no | no | no | `tagged_debt` |
| `report.py:1104`, `:1127` | do the table of debt and its identity stay | yes | no | no | no | no | `tagged_debt` |
| `analysis.py:333` | what is ruled out; is there a property block | nothing | property rules, block | the same | nothing yet, `bank` | nothing yet, `insurer` | `rule_out`, `block` |
| `latest.py:490`, `:494`, `:600`, `:610` | are the figures of a twelve months ruled out | no | yes | yes | no, until its plan | no, until its plan | `rule_out` |
| `latest.py:527` | does a half-year come from the filings | yes | no | no | no | no | `interim_from_filings` |
| `metrics/real_estate.py:461` | is every recorded measure read | debt and leases | all | all | all | all | `all_records` |
| `cli.py:1755` | which records the run lists | debt and leases | all | all | all | all | `all_records` |
| `cli.py:1785`, `esef/pipeline.py:312`, `report.py:2706`, `:2769` | is anything said of the kind | only if set by hand | yes | yes | yes | yes | `plain` |
| `esef/pipeline.py:313` | are the figures of the property kept | only for a property candidate | yes | yes | no | no | `property_signs`, `keeps_property_signs` |
| `esef/pipeline.py:238` | are the restated figures read | no | yes | yes | no | no | `restates` |
| `cli.py:917`, `parts.py:750` | can it have parts | yes | no | no | no | no | `has_parts` |
| `cli.py:2202` | can `pdf-import --kind` say it | yes | no | no | no | no | `by_pdf` |
| `esef/pipeline._store_run` (new, Task 8) | is the tagged total of the intangibles kept | no | no | no | yes | yes | `intangibles_total` |
| `compare.py:113` | is it compared | yes | no | no | no | no | `comparable` |
| `sharecount.py:592` | are its recorded diluted shares a base | no | yes | yes | no | no | `diluted_shares` |
| `judgements.py:51` `BUSINESS_KEYS` | which judgements the note owes | none | three | three | none yet | none yet | `judgement_keys` |
| `reasons.py:629` `KIND_NAMES_ES` | its name | general | patrimonialista | promotora | banco | aseguradora | `name_es` |
| `keyfigures.key_rows` | has it a first page of its own | no | `real_estate` | `real_estate` | its plan | its plan | `block`, `FIRST_PAGES` |
| `interrogation.py:84` `GROUPS` | the groups its figures are asked by | debt, result, value | the same | the same | check_result, credit, capital_funding | underwriting, reserves, capital | `groups` |

Not moved, because they ask about the property kinds themselves or about the answer a person types:
`realestate.py:88`, `:95`, `:96`, `:101`, `:148`, `:152`, `:175`, `:179` (the rule of the property kinds and of
`--kind`); `metrics/ffo.py:122` and `metrics/real_estate.py:377` (a pure property owner with no second business:
the two comparisons the scanner allows); `esef/pipeline.py:212` and, from Task 3, the refusal by tags of
`fetch_esef` (two kinds against each other);
`esef/scope.py:74` (which kind of financial the tags show).

## Order

Task 0 first, then Task 1 and Task 2, one at a time. From there four lanes, each in series, that may run at the
same time (one implementer each, its own worktree branched from Task 2):

| Lane | Tasks | Starts after |
|---|---|---|
| A, recorded figures | 5, then 6, then 7 | Task 2 |
| B, the candidate | 3, then 4 | Task 2 |
| C, formulas and breaks (same implementer: both add to `reasons.py` and `tests/test_reasons.py`) | 8, then 11 | Task 2 |
| D, the auditors | 10 | Task 2 |
| Join 1 | 9 | Task 8, and Task 7 (it uses `absent`, the places and the qualifiers) |
| Join 2 | 12 | Task 7 (`SCHEMA_V13` after `SCHEMA_V12`), Task 11, and Task 10 merged |

The bank and the insurer plans start after Task 12 and are then independent of each other except in
`printed_measures.toml`, `kinds.py`, `reasons.py`, `contract.toml` and `mutations.toml`, where both only add.

**Where lanes meet in one file.** Resolve every one of these by keeping both sides.

| Task | `src/valor/cli.py` | `src/valor/reasons.py` |
|---|---|---|
| 0, 1 | none | none |
| 2 | imports; `cmd_gaps`; `cmd_report_tables` (two places); `cmd_pdf_import` | imports; `KIND_NAMES_ES` |
| 3 | `cmd_report_tables` (the `kind_candidate_sentence` line) | imports; `kind_candidate_sentence` |
| 4 | imports; `KIND_CHECKS` and `_figures` after `_analysable`; `cmd_metrics`; `cmd_latest`; `_peers`; `cmd_compare`; `cmd_graham`; `cmd_report_tables` (`_entry`) | `kind_pending_sentence` |
| 5 | none | none |
| 6 | `PRINTED_OPTIONS`; `build_parser` (`printed-measure`) | none |
| 7 | the import list of `printed`; `cmd_printed_measure`; `build_parser` (`printed-measure`) | none |
| 8 | none | `FAMILIES` (under «tangible book value and payout»); `DERIVED_NAMES_ES` |
| 9 | the import of `printed`; `_kind_judgement` and `_measure_judgement`; `cmd_report_tables` | `FAMILIES` (the note of the dividends) |
| 10 | none | none |
| 11 | none | `FAMILIES` (the breaks) |
| 12 | imports; `BASIS_READING_USAGE`; `cmd_basis_reading`; `build_parser` (`basis-reading`); the `readings` of `cmd_report_tables` | none |

Tried on top of Task 2: the lanes apply, and pass their own tests, without the other lanes. One hunk conflicts,
`SUPPORTERS` in `tests/test_chart_closure.py`, which Task 9 (`printed.py`) and Task 11 (`breaks.py`) both extend,
and lane C written before Task 9 meets it alone: **keep both names and both comments**. For the same reason the
test of Task 11 counts `insurance_liabilities` as known before Task 9 brings it into the catalogue.

Other files two lanes touch: `kinds.py` (Task 3 adds `LATER_INSURERS`, Task 8 a field), `esef/pipeline.py` (Task 3
the top of `fetch_esef`, Task 8 `_store_run`), `interrogation.py` (Task 10 `SHOWN_GROUP`, Task 12 the next line,
`SHOWN_EVENT`), `contract.toml` (4, 7, 12), `store.py` and `tests/test_store.py` (7, 12) and `mutations.toml` (all).

## Task 0: Freeze the report of a property owner and of a developer

`tools/report_baseline.py` pins the report of the companies of the ESEF fixtures the engine
accepts, and none of them is a property company: Task 2 moves the rules of the two property kinds and nothing
would tell. MERLIN (a property owner) and INSUR (a developer with a second business, which asks `fetch --kind`)
enter the frozen companies, with the answers the real estate tests give. **This task runs before any other**: what
it writes is the report as `main` prints it.

**Assumes:** of `feat/sotp` and `feat/ffo`, whatever they print for these two companies is what is frozen, so it
runs after they are merged. The digests in `tests/golden/report_baseline.json` are written by the tool, never by
hand.

**Files:**

- Modify: `tools/report_baseline.py`
- Test: `tests/test_report_baseline.py` (no new test)
- Written by the tool: `tests/golden/report_baseline.json`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: the fixtures `tests/fixtures/esef/MERLIN` and `INSUR`.
- Produces: `report_baseline.INSUR_KIND`; `COMPANIES["MERLIN"]` and `["INSUR"]`.

- [ ] **Step 1: the failing test is there**

`tests/test_report_baseline.py` pins every company of `COMPANIES`: entering the two there is what makes it fail. Make the edit of step 3 first.

- [ ] **Step 2: see them fail**

Run: `$T tests/test_report_baseline.py`

Expected: FAIL: `KeyError` for `MERLIN` and `INSUR`, and the test of every frozen company.

- [ ] **Step 3: implement**

Modify `tools/report_baseline.py`:

```diff
@@ -59,6 +59,9 @@ class Frozen(NamedTuple):
     own_cash: tuple[int, int] | None = None  # fiscal year, amount
 
 
+# the answer the developer needs before any table is written
+INSUR_KIND = ("--kind", "developer", "--also", "property_owner", "--kind-reason", "baseline")
+
 COMPANIES: dict[str, Frozen] = {
     "AAPL": Frozen("AAPL", "AAPL", "USD", "250"),
     "KO": Frozen("KO", "KO", "USD", "70"),
@@ -77,6 +80,10 @@ COMPANIES: dict[str, Frozen] = {
                      overrides=(("plx:ValueInCirculationAndRelatedPayables", "client_funds_obligations"),
                                 ("plx:RestrictedCashRelatedToTheFloat", "client_funds_assets")),
                      own_cash=(2026, 548_000_000)),
+    "MERLIN": Frozen("esef/MERLIN", "959800L8KD863DP30X04", "EUR", "12",
+                     shares=(563_724_899, "2025-12-31")),
+    "INSUR": Frozen("esef/INSUR", "959800WGUAJ7RBWZRY77", "EUR", "10", INSUR_KIND,
+                    shares=(18_669_031, "2025-12-31")),
 }
 
 
```

Then write the digests of the two, from the code as it is:

```bash
.venv/bin/python tools/report_baseline.py --write MERLIN INSUR
git diff --stat  # the tool and tests/golden/report_baseline.json, and nothing under src/
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-0"
file = "src/valor/report.py"
old = 'Inmuebles y su deuda'
new = 'Inmuebles y deuda'
tests = ["tests/test_report_baseline.py"]
note = "the report of a property company moves and nothing says so"
```

Run: `.venv/bin/python tools/mutate.py --task fin-0`

Expected: every row `KILLED` (the report of both moves).

- [ ] **Step 6: commit**

```bash
git add tests/golden/report_baseline.json tools/report_baseline.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "test: the report of a property owner and of a developer is frozen"
```

## Task 1: A registry of the kinds of company

One table answers every question the engine asks about the kind of a company. A new module, and
nothing uses it yet.

**Assumes:** of `feat/sotp`, that `holding` is only ever a candidate (`stakes.HOLDING`), never a kind. Of
`feat/ffo`, nothing.

**Files:**

- Create: `src/valor/kinds.py`
- Test: `tests/test_kinds.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: nothing.
- Produces: `valor.kinds`, as written in «Interfaces».

- [ ] **Step 1: write the failing tests**

Create `tests/test_kinds.py`:

```python
"""The registry of the kinds of company (``valor.kinds``): every kind answers every question."""

import pytest

from valor import kinds


def test_every_kind_the_engine_knows_has_its_entry():
    assert list(kinds.SPECS) == ["general", "property_owner", "developer", "bank", "insurer"]
    assert all(entry.id == key for key, entry in kinds.SPECS.items())
    assert [key for key, entry in kinds.SPECS.items() if entry.plain] == ["general"]
    assert kinds.spec(None) is kinds.spec("general")
    with pytest.raises(KeyError):
        kinds.spec("holding")


@pytest.mark.parametrize(("kind", "name", "plural", "block"), [
    ("property_owner", "patrimonialista", "empresas inmobiliarias", "real_estate"),
    ("developer", "promotora", "empresas inmobiliarias", "real_estate"),
    ("bank", "banco", "bancos", "bank"), ("insurer", "aseguradora", "aseguradoras", "insurer")])
def test_a_kind_with_measures_of_its_own_says_its_names_and_three_groups(kind, name, plural, block):
    entry = kinds.spec(kind)
    assert (entry.name_es, entry.plural_es, entry.block) == (name, plural, block)
    assert len(entry.groups) == 3 and len({group for group, _ in entry.groups}) == 3
    assert not (entry.plain or entry.tagged_debt or entry.comparable or entry.has_parts or entry.by_pdf)


def test_the_two_financial_kinds_are_candidates_with_their_own_refusal_and_are_not_open():
    assert kinds.NOT_READY == {"bank", "insurer"} and kinds.FINANCIAL == ("bank", "insurer")
    assert [kinds.spec(k).pending_code for k in kinds.FINANCIAL] == ["bank_check_pending",
                                                                     "insurer_check_pending"]
    assert kinds.spec("bank").qualifiers == ("perimeter",) and not kinds.spec("insurer").qualifiers
    assert all(kinds.spec(k).takes_perimeter for k in kinds.FINANCIAL)
    assert not kinds.spec("bank").dividends_from_tag and kinds.spec("insurer").dividends_from_tag


def test_a_candidate_records_as_the_kind_it_waits_for():
    assert kinds.record_kind("general", {"kind": "bank"}) == "bank"
    assert kinds.record_kind("general", {"kind": "holding"}) == "general"
    assert kinds.record_kind("property_owner", {"also": "developer"}) == "property_owner"
    assert kinds.pending(None) is None and kinds.pending({"also": "developer"}) is None


@pytest.mark.parametrize(("kind", "candidate", "kept"), [
    ("property_owner", None, True), ("developer", None, True), ("general", None, False),
    ("general", {"kind": "property_owner", "also": "developer"}, True),
    ("general", {"also": "developer"}, True), ("general", {"kind": "holding"}, False),
    ("general", {"kind": "bank"}, False), ("general", {"kind": "insurer"}, False)])
def test_the_property_figures_are_kept_for_a_property_business_only(kind, candidate, kept):
    assert kinds.keeps_property_signs(kind, candidate) is kept
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_kinds.py`

Expected: FAIL at collection, `ImportError: cannot import name 'kinds' from 'valor'`.

- [ ] **Step 3: implement**

Create `src/valor/kinds.py`:

```python
"""The registry of the kinds of company: what each one is asked, what it is not shown and what it may record
(spec of banks, «Shared with insurers»).

A leaf: it imports nothing of the engine, so any module may ask it. No module decides what to do by comparing
a kind with ``general``: it reads a field of ``spec(kind)``. ``tests/test_kinds.py`` lists the few places
that compare kinds, and fails when a new one appears.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

GENERAL, PROPERTY_OWNER, DEVELOPER = "general", "property_owner", "developer"
HOLDING = "holding"  # a candidate of the sum of the parts: never the kind of a company
BANK, INSURER = "bank", "insurer"
FINANCIAL = (BANK, INSURER)
# No command is answered one of these yet. The plan that opens a kind takes it out; a test empties the set.
NOT_READY: frozenset[str] = frozenset({BANK, INSURER})

# The groups the printed measures are recorded and asked by, as (id, what section 11 calls it). The id of the
# question of a group is its place here, so a list only ever grows at its end.
PLAIN_GROUPS = (("debt", "deuda"), ("result", "resultado"), ("value", "valor"))
BANK_GROUPS = (("check_result", "resultado"), ("credit", "crédito"),
               ("capital_funding", "capital y financiación"))
INSURER_GROUPS = (("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital"))


@dataclass(frozen=True)
class RuleOut:
    """What is not shown for a kind, by rule and not for lack of data."""

    measures: frozenset[str]
    reason: str  # the reason code of those cells (``reasons.FAMILIES``)
    ratios: tuple[str, ...] = ()  # the market ratios
    yields_kept: str | None = None  # a yield is still shown when its name starts so...
    yields_ruled: str | None = None  # ...and does not start so


# spec of real estate, D5
PROPERTY_RULE_OUT = RuleOut(frozenset({
    "fcf_before_split", "fcf_yield_ltm",  # the cash flow before leases, under the names of the interim one
    "maintenance_capex", "growth_capex", "fcf", "fcf_before_leases", "fcf_minus_sbc", "cash_conversion",
    "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
    "fcf_normalised_total_capex_before_leases", "roce", "roic", "roic_with_leases", "ev_ebit",
    # over an EBIT that holds the appraisals, and the block says them without it
    "net_debt_ebit", "net_debt_leases_ebit", "net_debt_ebit_ex_leases", "net_debt_own_cash_ebit",
    "interest_cover", "interest_cover_paid", "ebit_margin", "net_margin", "net_profit_attrib_margin",
    # over a profit that holds them, or blind to distributions that are not dividends
    "payout", "dps_over_eps",
    # flows that take a development's or a building's spending for that of an ordinary business
    "fcf_simple_before_leases", "accruals", "capex_revenue",
    # changes of an EBIT and an earnings per share that hold the appraisals: they measure the revaluation
    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
    "eps_diluted_yoy", "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10"}),
    reason="kind_rule", ratios=("ev_ebit",),
    # the simple yields are shown, but those built on the flow before leases
    yields_kept="fcf_simple_", yields_ruled="fcf_simple_yield_conservative_")


@dataclass(frozen=True)
class KindSpec:
    """One kind, question by question. A field left at its default is what a company with measures of its own
    answers; ``general`` says the opposite of most."""

    id: str
    name_es: str  # what the ficha and the notices call it
    plural_es: str = ""  # as a refusal names them: «empresas inmobiliarias»
    plain: bool = False  # the ordinary company: nothing is written about its kind
    tagged_debt: bool = False  # its tagged debt, and the identity built on it, are read
    block: str | None = None  # the key of its block in the analysis, and of its first page
    all_records: bool = True  # every printed measure of it is read (general: its debt and leases only)
    diluted_shares: bool = False  # its recorded diluted shares are a base of the share count check
    restates: bool = False  # the fetch reads the restated figures of later filings
    property_signs: bool = False  # the fetch keeps the figures of its property
    interim_from_filings: bool = False  # its half-years come from its filings: none there is none
    comparable: bool = False  # ``valor compare``
    has_parts: bool = False  # ``valor group-part``
    by_pdf: bool = False  # ``valor pdf-import --kind``
    rule_out: RuleOut | None = None
    judgement_keys: tuple[str, ...] = ()  # the judgements its note must mark
    groups: tuple[tuple[str, str], ...] = PLAIN_GROUPS
    qualifiers: tuple[str, ...] = ()  # compulsory on every printed measure of it
    pending_code: str | None = None  # the error of a candidate that has not answered everything
    takes_perimeter: bool = False  # the ``perimeter`` reading of ``valor basis-reading``
    dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing


SPECS: dict[str, KindSpec] = {s.id: s for s in (
    KindSpec(GENERAL, "general", plain=True, tagged_debt=True, all_records=False, interim_from_filings=True,
             comparable=True, has_parts=True, by_pdf=True),
    KindSpec(PROPERTY_OWNER, "patrimonialista", "empresas inmobiliarias", block="real_estate",
             diluted_shares=True, restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
             judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
    KindSpec(DEVELOPER, "promotora", "empresas inmobiliarias", block="real_estate", diluted_shares=True,
             restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
             judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
    KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
             pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False),
    KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
             pending_code="insurer_check_pending", takes_perimeter=True),
)}


def spec(kind: str | None) -> KindSpec:
    """The entry of a kind; ``None`` reads as general. ``holding`` is no kind and raises ``KeyError``."""
    return SPECS[kind or GENERAL]


def pending(candidate: Mapping[str, Any] | None) -> str | None:
    """The financial kind a candidate waits for, or ``None``."""
    found = (candidate or {}).get("kind")
    return found if found in FINANCIAL else None


def record_kind(kind: str, candidate: Mapping[str, Any] | None) -> str:
    """The kind a record is made for: a candidate bank or insurer records as one before it is accepted."""
    return pending(candidate) or kind


def keeps_property_signs(kind: str, candidate: Mapping[str, Any] | None) -> bool:
    """A property company, or a candidate of a property business: the fetch keeps its property figures."""
    return spec(kind).property_signs or (
        candidate is not None and candidate.get("kind") not in (HOLDING, *FINANCIAL))
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_kinds.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-1"
file = "src/valor/kinds.py"
old = 'return found if found in FINANCIAL else None'
new = 'return found'
tests = ["tests/test_kinds.py"]
note = "a holding candidate waits like a bank"

[[mutation]]
task = "fin-1"
file = "src/valor/kinds.py"
old = 'return pending(candidate) or kind'
new = 'return kind'
tests = ["tests/test_kinds.py"]
note = "a candidate bank records its figures as a general company"

[[mutation]]
task = "fin-1"
file = "src/valor/kinds.py"
old = 'not in (HOLDING, *FINANCIAL))'
new = 'not in (HOLDING,))'
tests = ["tests/test_kinds.py"]
note = "a candidate bank keeps the property signs"
```

Run: `.venv/bin/python tools/mutate.py --task fin-1`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/kinds.py tests/test_kinds.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: a registry of the kinds of company"
```

## Task 2: Every question about the kind asks the registry

The table of «Where the engine asks for the kind of a company», applied. No behaviour changes for
a general or a property company: the report baselines and the real estate tests say so. `tests/test_kinds.py`
reads the source and fails on a new comparison of a kind.

`Grid.real_estate` disappears: `Grid.spec` replaces it. The rule-out of property companies moves to
`kinds.PROPERTY_RULE_OUT`, and `metrics/real_estate.py` keeps its public names (`KIND_RULE`, `RULED_OUT`,
`rule_out`, `rule_out_lines`) over it. `keyfigures.FIRST_PAGES` is the list of first pages by block.

**Assumes:** of `feat/sotp`, that `metrics/parts.py` no longer asks `g.real_estate` (`b6012df`) and that
`parts.py` refuses a company that is not general. Of `feat/ffo`, that `metrics/ffo.py` compares
`g.kind.kind == "property_owner"`; the scanner allows that line. If either branch added a comparison, the scanner
names it: decide its field and add it to the table.

**Files:**

- Modify: `src/valor/analysis.py`, `src/valor/calc.py`, `src/valor/cli.py`, `src/valor/compare.py`, `src/valor/esef/pipeline.py`, `src/valor/judgements.py`, `src/valor/keyfigures.py`, `src/valor/latest.py`, `src/valor/metrics/blocks.py`, `src/valor/metrics/graham.py`, `src/valor/metrics/real_estate.py`, `src/valor/parts.py`, `src/valor/realestate.py`, `src/valor/reasons.py`, `src/valor/report.py`, `src/valor/sharecount.py`
- Test: `tests/test_kinds.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `valor.kinds`.
- Produces: `Grid.spec`; `keyfigures.FIRST_PAGES`; `real_estate.rule_out(out, table)`, `rule_out_lines(lines, table)`.

- [ ] **Step 1: write the failing tests**

Modify `tests/test_kinds.py`:

```diff
@@ -1,8 +1,23 @@
 """The registry of the kinds of company (``valor.kinds``): every kind answers every question."""
 
+import ast
+from datetime import date
+from pathlib import Path
+
 import pytest
+import realestate_support as support
+from metric_support import facts_of
 
 from valor import kinds
+from valor.analysis import AnalysisError
+from valor.calc import Grid
+from valor.compare import Entry, compare
+from valor.keyfigures import FIRST_PAGES, key_rows
+from valor.metrics.real_estate import recorded_figures, rule_out_lines
+from valor.realestate import Kind
+from valor.reasons import explain
+from valor.report import _kind_rows
+from valor.store import Company
 
 
 def test_every_kind_the_engine_knows_has_its_entry():
@@ -48,3 +63,106 @@ def test_a_candidate_records_as_the_kind_it_waits_for():
     ("general", {"kind": "bank"}, False), ("general", {"kind": "insurer"}, False)])
 def test_the_property_figures_are_kept_for_a_property_business_only(kind, candidate, kept):
     assert kinds.keeps_property_signs(kind, candidate) is kept
+
+
+SRC = Path(__file__).resolve().parents[1] / "src" / "valor"
+NAMES = {"GENERAL", "PROPERTY_OWNER", "DEVELOPER", "HOLDING", "BANK", "INSURER", "BUSINESSES", "FINANCIAL"}
+WORDS = {"general", "property_owner", "developer", "bank", "insurer"}
+# the modules that are the rules of the kinds themselves
+OWN = ("kinds.py", "realestate.py", "esef/scope.py")
+# a rule of one business alone, which no field of the registry stands for
+ALLOWED = {("metrics/ffo.py", 'g.kind.kind == "property_owner"'),
+           ("metrics/real_estate.py", 'g.kind.kind != "property_owner"')}
+
+
+def compared(source: str) -> list[str]:
+    """The comparisons of ``source`` that name a kind."""
+    def names_a_kind(node):
+        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
+            return any(map(names_a_kind, node.elts))
+        if isinstance(node, ast.Name):
+            return node.id in NAMES
+        if isinstance(node, ast.Attribute):
+            return node.attr in NAMES
+        return isinstance(node, ast.Constant) and node.value in WORDS
+
+    return [ast.get_source_segment(source, node) for node in ast.walk(ast.parse(source))
+            if isinstance(node, ast.Compare) and any(map(names_a_kind, [node.left, *node.comparators]))]
+
+
+def test_no_module_compares_a_kind_on_its_own():
+    found = {(path.relative_to(SRC).as_posix(), segment)
+             for path in SRC.rglob("*.py") if path.relative_to(SRC).as_posix() not in OWN
+             for segment in compared(path.read_text(encoding="utf-8"))}
+    assert found == ALLOWED, f"ask a field of valor.kinds.spec(kind) instead: {sorted(found ^ ALLOWED)}"
+
+
+@pytest.mark.parametrize("source", ["x = kind.kind != GENERAL", 'x = kind == "general"',
+                                    "x = kind in realestate.BUSINESSES", 'x = kind not in ("bank", other)',
+                                    "x = found.kind == kinds.INSURER"])
+def test_the_scan_sees_each_way_a_kind_is_compared(source):
+    assert compared(source) == [source.removeprefix("x = ")]
+
+
+def of(kind):
+    return Kind(kind, None, None, {}, None)
+
+
+def company(name, kind):
+    return Company(f"lei:{name}", name, detail={"kind": of(kind).as_dict()})
+
+
+def test_the_grid_answers_with_the_entry_of_its_kind():
+    assert Grid([]).spec is kinds.spec("general")
+    assert Grid([], kind=of("bank")).spec is kinds.spec("bank")
+
+
+@pytest.mark.parametrize(("kind", "plural"), [("bank", "bancos"), ("insurer", "aseguradoras"),
+                                              ("developer", "empresas inmobiliarias")])
+def test_compare_refuses_a_company_of_another_kind_by_its_name(kind, plural):
+    entries = [Entry(company("Uno", "general"), [], None, None), Entry(company("Dos", kind), [], None, None)]
+    with pytest.raises(AnalysisError) as refused:
+        compare(entries, [], today=date(2026, 12, 27))
+    assert refused.value.code == "kind_not_comparable"
+    assert str(refused.value) == f"`valor compare` no compara todavía {plural}: Dos"
+
+
+def test_compare_names_each_kind_once():
+    entries = [Entry(company(name, kind), [], None, None)
+               for name, kind in (("A", "bank"), ("B", "property_owner"), ("C", "developer"), ("D", "bank"))]
+    with pytest.raises(AnalysisError) as refused:
+        compare(entries, [], today=date(2026, 12, 27))
+    assert str(refused.value) == ("`valor compare` no compara todavía bancos ni empresas inmobiliarias: "
+                                  "A, B, C, D")
+
+
+def test_the_ficha_names_a_bank():
+    assert _kind_rows(of("bank")) == [["Tipo de empresa", "banco"]]
+    assert _kind_rows(of("general")) == []
+
+
+def test_the_first_page_is_chosen_by_the_block_of_the_analysis(monkeypatch):
+    assert set(FIRST_PAGES) == {"real_estate"}
+    monkeypatch.setitem(FIRST_PAGES, "bank", lambda analysis, money, ratio, shares: ["the bank's page"])
+    assert key_rows({"bank": {"rows": 1}}) == ["the bank's page"]
+
+
+def test_a_rule_table_rules_its_own_measures_with_its_own_reason():
+    lines = {name: {"current": {"value": "1"}, "change": {"value": "2"}} for name in ("ebit", "capex", "fcf")}
+    table = kinds.RuleOut(frozenset({"capex"}), "kind_rule")
+    rule_out_lines(lines, table)
+    assert lines["capex"]["current"]["reason"] == "kind_rule" and lines["fcf"]["current"] == {"value": "1"}
+
+
+def test_an_open_kind_with_a_block_of_its_own_says_what_it_rules_out_and_has_its_first_page():
+    for key, entry in kinds.SPECS.items():
+        if entry.block and key not in kinds.NOT_READY:
+            assert entry.rule_out and entry.rule_out.measures and explain(entry.rule_out.reason), key
+            assert entry.block in FIRST_PAGES, key
+
+
+def test_a_property_company_reads_every_recorded_measure_and_a_general_one_its_debt():
+    held = support.printed(support.entry("ltv", 2025, value="0.315"), support.entry("total_debt", 2025, 9))
+    for kind, listed in ((support.OWNER, ["ltv", "total_debt"]), (support.GENERAL, ["total_debt"])):
+        g = Grid(facts_of({}, years=(2025,)), kind=kind, printed=held)
+        assert sorted(recorded_figures(g, held, [2025])) == listed, kind.kind
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_kinds.py`

Expected: FAIL at collection, `ImportError: cannot import name 'FIRST_PAGES' from 'valor.keyfigures'`; once it exists, the scanner lists every comparison of the table.

- [ ] **Step 3: implement**

Modify `src/valor/analysis.py`:

```diff
@@ -330,8 +330,9 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
         "cost_of_capital": format(cost_of_capital, "f"),
         "window_minimum_years": WINDOW_MIN,
     }
-    if g.real_estate:
-        real_estate.rule_out(out)
+    if g.spec.rule_out is not None:
+        real_estate.rule_out(out, g.spec.rule_out)
+    if g.spec.block == "real_estate":
         out["real_estate"] = real_estate.block(g, shown, m)
     printed = (company.detail or {}).get("printed_measures") or {}
     if recorded := real_estate.recorded_figures(g, printed, shown):
```

Modify `src/valor/calc.py`:

```diff
@@ -16,6 +16,8 @@ from decimal import Decimal
 from typing import TYPE_CHECKING, Any
 
 from valor.chart import Chart, load_chart
+from valor.kinds import KindSpec
+from valor.kinds import spec as kind_spec
 from valor.marks import MARKET, caveats, mark_of
 from valor.model import (
     FILING_MISSING,
@@ -298,9 +300,9 @@ class Grid:
         return {} if fact is None else fact.detail or {}
 
     @property
-    def real_estate(self) -> bool:
-        """A property owner or a mixed company: its tagged debt is not read (spec of real estate, C6)."""
-        return self.kind is not None and self.kind.kind != "general"
+    def spec(self) -> KindSpec:
+        """What the kind of the company answers (``valor.kinds``); without one, a general company's."""
+        return kind_spec(self.kind.kind if self.kind is not None else None)
 
     def recorded(self, measure: str, year: int) -> Mapping[str, Any] | None:
         """The entry in force of a printed measure for a year, or None."""
```

Modify `src/valor/cli.py`:

```diff
@@ -23,7 +23,7 @@ from urllib.parse import unquote, urlsplit
 
 import valor.fx as fx
 import valor.quote as market
-from valor import __version__, discontinued, parts, realestate
+from valor import __version__, discontinued, kinds, parts, realestate
 from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
 from valor.auditcollect import audit_collect
 from valor.auditcopy import AuditCopyError, audit_copy
@@ -105,7 +105,7 @@ from valor.printed import (
 )
 from valor.printrefs import name_problem, same_name
 from valor.readings import ReadingError, add_reading, readings_for, remove_reading, with_readings
-from valor.realestate import GENERAL, Kind, KindError, kind_in
+from valor.realestate import Kind, KindError, kind_in
 from valor.reasons import kind_candidate_sentence
 from valor.redact import redact
 from valor.references import build_references
@@ -914,7 +914,7 @@ def cmd_gaps(ctx: Context, args: argparse.Namespace) -> None:
         year = latest[0]  # ``(fiscal year, period end)``
         held = grid.v("associates_investments", year).value
         lines = {**({"associates_investments": str(held)} if held else {}), **signs.get(str(year), {})}
-    if lines and not parts.sec_filer(company) and realestate.kind_in(company).kind == realestate.GENERAL:
+    if lines and not parts.sec_filer(company) and kinds.spec(realestate.kind_in(company).kind).has_parts:
         of_parts["may_hold_a_part"] = lines
     if recorded := parts.group_parts_for(ctx.store, company.company_id):
         of_parts["group_parts"] = [p.as_entry() for p in recorded]
@@ -1752,7 +1752,8 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     owns = own_cash_for(ctx.store, company.company_id)  # the main company's, not a peer's
     records = printed_measures_for(ctx.store, company.company_id, include_removed=True)
     # any company but a property one can quote its debt and its leases alone
-    printed = [r for r in records if r.active and (kind.kind != GENERAL or r.measure in GENERAL_MEASURES)]
+    every = kinds.spec(kind.kind).all_records
+    printed = [r for r in records if r.active and (every or r.measure in GENERAL_MEASURES)]
     documents = _with_count_pdfs(document_entries(_documents(ctx, company)), [*counts, *owns, *printed])
     made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
     identity = _identity(ctx, company, analysis["fiscal_years"])
@@ -1782,7 +1783,7 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
                             "own_cash": [o.as_entry() for o in owns],
                             "company_kind": _kind_judgement(kind),
                             "printed_measures": [_measure_judgement(r) for r in printed]},
-                kind=kind.as_dict() if kind.kind != GENERAL or kind.set_by_hand else None,
+                kind=kind.as_dict() if not kinds.spec(kind.kind).plain or kind.set_by_hand else None,
                 removed_measures=[_measure_judgement(r)
                                   for r in records if r not in printed],
                 removed_share_counts=[
@@ -2199,7 +2200,7 @@ def cmd_pdf_text(config: Config, args: argparse.Namespace) -> None:
 def cmd_pdf_import(ctx: Context, args: argparse.Namespace) -> None:
     """A report's candidates (the JSON the skill wrote) into the store, and every PDF figure of its company
     assembled again: check 2 and check 3 cross reports, so the state of report N changes with report N+1."""
-    if args.kind in realestate.BUSINESSES:  # the property kinds need tagged figures a PDF has not
+    if args.kind in kinds.SPECS and not kinds.SPECS[args.kind].by_pdf:  # they need tagged figures
         raise CliError("kind_refused", "a PDF-only company is answered general, holding or auto")
     choice = realestate.choose(args.kind, None, args.kind_reason)  # a bad answer reads nothing
     if (args.listed_quote is None) != (args.listed_page is None):
```

Modify `src/valor/compare.py`:

```diff
@@ -17,10 +17,11 @@ from valor.analysis import AnalysisError, analyse
 from valor.calc import Grid, Val
 from valor.fx import FxBook
 from valor.keyfigures import has_client_funds
+from valor.kinds import spec as kind_spec
 from valor.metrics import blocks, eur, normalised
 from valor.metrics import market as mk
 from valor.model import Fact
-from valor.realestate import GENERAL, kind_in
+from valor.realestate import kind_in
 from valor.store import Company, QuoteRow
 
 # (id, label, path in the answer of ``analyse``, is the last step a fiscal year?)
@@ -110,9 +111,10 @@ def compare(entries: list[Entry], not_covered: list[dict[str, str]], *, today: d
             years: int = 10) -> dict[str, Any]:
     """``entries[0]`` is the company under study; ``not_covered`` are the peers that could not
     even be loaded, with their reason."""
-    if property_ := [e.company.name for e in entries if kind_in(e.company).kind != GENERAL]:
-        raise AnalysisError("kind_not_comparable", "`valor compare` no compara todavía empresas "
-                                                   f"inmobiliarias: {', '.join(property_)}")
+    if apart := [e for e in entries if not kind_spec(kind_in(e.company).kind).comparable]:
+        kinds = dict.fromkeys(kind_spec(kind_in(e.company).kind).plural_es for e in apart)
+        raise AnalysisError("kind_not_comparable", "`valor compare` no compara todavía "
+                            f"{' ni '.join(kinds)}: {', '.join(e.company.name for e in apart)}")
     covered: list[tuple[Entry, dict[str, Any], dict[str, Val]]] = []
     skipped = list(not_covered)
     for entry in entries:
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -32,7 +32,7 @@ from functools import partial
 from pathlib import Path
 from typing import Any
 
-from valor import realestate, stakes
+from valor import kinds, realestate, stakes
 from valor.adjustments import possible_adjustments
 from valor.basis import basis_coverage, detect_basis_events
 from valor.chart import Chart, Mapping, note_only_lines
@@ -235,7 +235,7 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
                ) -> EsefFetchReport:
     reports_read = [chosen[end].report for end in window]
     # decided from the plain facts: only a property company reads the restated balances
-    restates = kind.kind != realestate.GENERAL
+    restates = kinds.spec(kind.kind).restates
     raw = restated.merged(reports_read) if restates else [f for r in reports_read for f in r.facts]
     evidence: dict[str, dict[str, Any]] = {}
     documents = 0
@@ -309,9 +309,8 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
     if unread:
         notes.append(f"{len(unread)} files could not be read: {'; '.join(f'{k}: {scan[k]}' for k in unread)}")
     # A general company with nothing to say keeps the detail it had before there were kinds.
-    said = kind.kind != realestate.GENERAL or kind.candidate is not None or kind.set_by_hand is not None
-    signs = kind.kind != realestate.GENERAL or (
-        kind.candidate is not None and kind.candidate.get("kind") != stakes.HOLDING)
+    said = not kinds.spec(kind.kind).plain or kind.candidate is not None or kind.set_by_hand is not None
+    signs = kinds.keeps_property_signs(kind.kind, kind.candidate)
     if moved is not None:
         # a candidate of ``also`` alone leaves the kind taken: only the second business is open
         open_now = "kind" in (kind.candidate or {})
```

Modify `src/valor/judgements.py`:

```diff
@@ -33,6 +33,7 @@ from urllib.parse import urlsplit
 
 from valor.analysis import LYNCH_CATEGORIES
 from valor.citations import QUOTED
+from valor.kinds import SPECS
 
 MARKER = re.compile(r"\[juicio:([^\]\n]*)\]")
 STRAY_MARKER = re.compile(r"\[\s*juicio\b[^\]\n]*(?:\]|$)", re.M | re.I)
@@ -48,8 +49,7 @@ FISHER_POINTS = ("p01", "p02", "p03", "p04", "p05", "p06", "p07", "p08", "p09",
                  "p14", "p15")  # Fisher's fifteen points, in his order
 # A property company's note marks its own judgements (spec of real estate, F1): those of each business its
 # kind names, compulsory there and refused in any other note.
-BUSINESS_KEYS = {"property_owner": ("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto"),
-                 "developer": ("promotora.ciclo", "promotora.suelo", "promotora.caja")}
+BUSINESS_KEYS = {kind: spec.judgement_keys for kind, spec in SPECS.items() if spec.judgement_keys}
 VIRTUES = ("sabiduria", "justicia", "valor", "templanza")
 MANAGEMENT = ("historial", "dichos_y_hechos", "vision", "alineamiento", "capital")
 
```

Modify `src/valor/keyfigures.py`:

```diff
@@ -427,14 +427,20 @@ def real_estate_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]],
     return rows
 
 
+# a kind with a first page of its own: the key of its block in the analysis -> the rows of that page
+FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows}
+
+
 def key_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str] | None = None,
              ratio: Callable[[Any], str] | None = None,
              shares: Callable[[Any], str] | None = None) -> list[Choice]:
-    """The rows of the key-figures table, in order, each one chosen from its measures. A property company
-    has a first page of its own, whose footnotes need ``money``, ``ratio`` and ``shares``."""
-    if analysis.get("real_estate"):
-        return real_estate_rows(analysis, money or (lambda cell: str(cell["value"])),
-                                ratio or (lambda value: f"{value}x"), shares or str)
+    """The rows of the key-figures table, in order, each one chosen from its measures. A company of some
+    kinds has a first page of its own (``FIRST_PAGES``), whose footnotes need ``money``, ``ratio`` and
+    ``shares``."""
+    for block, rows in FIRST_PAGES.items():
+        if analysis.get(block):
+            return rows(analysis, money or (lambda cell: str(cell["value"])),
+                        ratio or (lambda value: f"{value}x"), shares or str)
     last = str(analysis["latest_balance"]["fiscal_year"])
     series, avg = analysis.get("series") or {}, analysis.get("averages") or {}
     yields = (analysis.get("market") or {}).get("yields") or {}
```

Modify `src/valor/latest.py`:

```diff
@@ -29,11 +29,12 @@ from valor.debtsigns import (
 )
 from valor.fx import FxBook
 from valor.integrity import check_integrity
+from valor.kinds import spec as kind_spec
 from valor.metrics import blocks, ratios
 from valor.metrics import market as mk
 from valor.metrics.blocks import DEBT_LINES
 from valor.metrics.capex import CAPEX_DOUBLE_COUNT, double_counts
-from valor.metrics.real_estate import KIND_RULE, RULED_OUT, rule_out_lines
+from valor.metrics.real_estate import rule_out_lines
 from valor.model import NOT_TAGGED, Fact, Flag, Source, Status
 from valor.realestate import Kind, kind_in
 from valor.store import Company, QuoteRow
@@ -476,6 +477,8 @@ def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date
     ev_leases = (_interim(mk.ev_with_leases(grid, SYNTHETIC_YEAR, m)) if grid is not None
                  else missing("ev_with_leases", "no_interim_balance_sheet"))
 
+    ruled = kind_spec(kind_in(company).kind).rule_out
+
     def multiple(value: Any, ebit: Any) -> Any:
         if value <= 0:  # a negative multiple would read as a bargain
             raise NotMeaningful("denominator<=0:adjusted_ev")
@@ -486,12 +489,10 @@ def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date
         "per_cap_ltm": calc("per_cap_ltm", lambda cap, profit: div(cap, profit, "net_profit_ltm"),
                             m.cap, ltm["net_profit_attrib"]),
         "adjusted_ev": ev,
-        "ev_ebit_ltm": (missing("ev_ebit_ltm", KIND_RULE, Status.NOT_MEANINGFUL)
-                        if kind_in(company).kind != "general" else
+        "ev_ebit_ltm": (missing("ev_ebit_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                         _with_detail(calc("ev_ebit_ltm", multiple, ev, ltm["ebit"]), ev)),
         "ev_with_leases": ev_leases,
-        "fcf_yield_ltm": (missing("fcf_yield_ltm", KIND_RULE, Status.NOT_MEANINGFUL)
-                          if kind_in(company).kind != "general" else
+        "fcf_yield_ltm": (missing("fcf_yield_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                           mk.fcf_yield("fcf_yield_ltm", ltm["fcf_before_split"], ev_leases))}
     price = {"price": m.price.as_dict()} if m.price.value is not None else {}  # with its age
     return _relabel({"per_share_guard": m.guard, "shares": m.shares.as_dict(), **price,
@@ -524,7 +525,7 @@ def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: Quo
     valued = [f for f in interim if f.period_start is not None and f.value is not None
               and "months" in f.detail]  # a figure that does not say its length cannot be placed
     if not valued:
-        note = NO_INTERIM if kind_in(company).kind == "general" else NO_INTERIM_STORED
+        note = NO_INTERIM if kind_spec(kind_in(company).kind).interim_from_filings else NO_INTERIM_STORED
         return {**head, "available": False, "note": note,
                 **({"xbrl_lag": lag, "warnings": _warnings(company, None)} if lag else {})}
     end = max(_day(f.period_end) for f in valued)
@@ -597,9 +598,10 @@ def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: Quo
     ltm["fcf_before_split"] = calc("fcf_before_split[ltm]", lambda cfo, spent: cfo - spent,
                                    ltm["cfo"], ltm["capex"],
                                    detail=_sources_of(ltm["cfo"], ltm["capex"]))
-    if kind_in(company).kind != "general":
-        for name in RULED_OUT & ltm.keys():
-            ltm[name] = missing(name, KIND_RULE, Status.NOT_MEANINGFUL)
+    ruled = kind_spec(kind_in(company).kind).rule_out
+    if ruled is not None:
+        for name in ruled.measures & ltm.keys():
+            ltm[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL)
     last_year = {line: f for (line, year), f in annual_by.items() if year == last}
     records = (company.detail or {}).get("printed_measures") or {}
     grid = _balance(interim, end, chart, ytd, last_year, kind_in(company),
@@ -607,10 +609,10 @@ def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: Quo
     market = market_ltm(company, quote, fx, today, grid, ltm)
     quarter = comparison(now_q, before_q)
     year_to_date = comparison(now_y, before_y) if ytd > QUARTER else None
-    if kind_in(company).kind != "general":
+    if ruled is not None:
         for block in (quarter, year_to_date):
             if block is not None:
-                rule_out_lines(block["lines"])
+                rule_out_lines(block["lines"], ruled)
     return {
         **head, "available": True,
         "report": {"period_end": end.isoformat(), "fiscal_year": report.fiscal_year,
```

Modify `src/valor/metrics/blocks.py`:

```diff
@@ -235,7 +235,7 @@ def financial_debt(g: Grid, y: int) -> Val:
     zero; so it is, whatever else is read, when the long-term debt shows in a concept no line reads
     (``unread_debt``), or when short-term borrowings are not read (``unread_short_debt``)."""
     name = f"financial_debt@{y}"
-    if g.real_estate or g.recorded(TOTAL_DEBT, y) is not None:
+    if not g.spec.tagged_debt or g.recorded(TOTAL_DEBT, y) is not None:
         return replace(recorded(g, TOTAL_DEBT, y, TOTAL_DEBT_NOT_RECORDED), name=name)
     if (unread := unread_debt(g, y) or unread_short_debt(g, y)) is not None:
         return missing(name, unread.reason)
```

Modify `src/valor/metrics/graham.py`:

```diff
@@ -82,7 +82,7 @@ def _long_term_debt(g: Grid, y: int) -> Val:
     """The debt of the filer, with the guard ``blocks.debt_interest_reported``: a line that is not tagged is
     taken as 0 (judged) unless the filer reports interest on its debt, which makes it a gap. For a company of
     real estate it is a gap always: its tagged lines are not used and a recorded total is not split."""
-    if g.real_estate:
+    if not g.spec.tagged_debt:
         why = TOTAL_DEBT_NOT_RECORDED if g.recorded(TOTAL_DEBT, y) is None else "only_total_debt_recorded"
         return missing(f"lt_debt@{y}", why)
     if (unread := unread_debt(g, y)) is not None:
```

Modify `src/valor/metrics/real_estate.py`:

```diff
@@ -14,6 +14,7 @@ from decimal import Decimal
 from typing import Any
 
 from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
+from valor.kinds import PROPERTY_RULE_OUT, RuleOut
 from valor.metrics import blocks
 from valor.metrics import market as mk
 from valor.model import (
@@ -34,26 +35,10 @@ MINORITY_FLOOR = Decimal("0.1")  # of their equity: under it the recorded proper
 # the figures of the company that the discount takes
 DISCOUNT_MEASURES = ("nav", "nav_per_share", "net_initial_yield")
 ITEMS = ("fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains")
-KIND_RULE = "kind_rule"
+KIND_RULE = PROPERTY_RULE_OUT.reason
 OTHER_DISTRIBUTIONS = "ifrs-full:PaymentsOfOtherEquityInstruments"
-# what is not shown for these kinds, by rule and not for lack of data (spec of real estate, D5)
-RULED_OUT = frozenset({
-    "fcf_before_split", "fcf_yield_ltm",  # the cash flow before leases, under the names of the interim one
-    "maintenance_capex", "growth_capex", "fcf", "fcf_before_leases", "fcf_minus_sbc", "cash_conversion",
-    "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
-    "fcf_normalised_total_capex_before_leases", "roce", "roic", "roic_with_leases", "ev_ebit",
-    # over an EBIT that holds the appraisals, and the block says them without it
-    "net_debt_ebit", "net_debt_leases_ebit", "net_debt_ebit_ex_leases", "net_debt_own_cash_ebit",
-    "interest_cover", "interest_cover_paid", "ebit_margin", "net_margin", "net_profit_attrib_margin",
-    # over a profit that holds them, or blind to distributions that are not dividends
-    "payout", "dps_over_eps",
-    # flows that take a development's or a building's spending for that of an ordinary business
-    "fcf_simple_before_leases", "accruals", "capex_revenue",
-    # changes of an EBIT and an earnings per share that hold the appraisals: they measure the revaluation
-    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
-    "eps_diluted_yoy", "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10"})
-# the simple yields are shown, but those built on the flow before leases
-RULED_YIELDS = "fcf_simple_yield_conservative_"
+# what is not shown for these kinds, by rule and not for lack of data (``valor.kinds``)
+RULED_OUT = PROPERTY_RULE_OUT.measures
 # the three fixed steps of the required yield in «Qué descuenta el precio»: printed as such, none chosen
 YIELD_STEPS = (("nav_yield_up_025", Decimal("0.0025")), ("nav_yield_up_050", Decimal("0.005")),
                ("nav_yield_up_100", Decimal("0.01")))
@@ -458,7 +443,7 @@ def recorded_figures(g: Grid, printed: Mapping[str, Mapping[str, Any]],
     found: dict[str, dict[str, Any]] = {}
     for y in shown:
         for measure, entry in printed.get(str(y), {}).items():
-            if g.real_estate or measure in blocks.GENERAL_MEASURES:
+            if g.spec.all_records or measure in blocks.GENERAL_MEASURES:
                 cell = blocks.recorded(g, measure, y, "")
                 if "at_most" in entry:  # the line only bounds it: no reader may print or quote a zero
                     cell = missing(cell.name, blocks.TOTAL_LEASES_NO_AMOUNT)
@@ -467,41 +452,46 @@ def recorded_figures(g: Grid, printed: Mapping[str, Mapping[str, Any]],
     return found
 
 
-def _ruled(cells: dict[str, Any], key: str) -> None:
-    cells[key] = _not_meaningful(key, KIND_RULE).as_dict()
+def _ruled(cells: dict[str, Any], key: str, reason: str) -> None:
+    cells[key] = _not_meaningful(key, reason).as_dict()
 
 
-def rule_out(out: dict[str, Any]) -> None:
-    """Replaces, in the answer of ``analyse``, every figure of ``RULED_OUT`` and whatever is built on one:
+def rule_out(out: dict[str, Any], table: RuleOut = PROPERTY_RULE_OUT) -> None:
+    """Replaces, in the answer of ``analyse``, every figure ``table`` rules out and whatever is built on one:
     the bridge and growth of the normalised FCF, their means, the windows of ROCE and ROIC, the stability of
-    what is refused and every yield but the simple one over the flow after leases."""
+    what is refused and every yield but the ones the table keeps (a property company: the simple one over the
+    flow after leases)."""
     series = out["series"]
     for group in series:
         for name, by_year in series[group].items():
-            if group == "fcf_bridge" or name in RULED_OUT or name.startswith("fcf_normalised"):
+            if group == "fcf_bridge" or name in table.measures or name.startswith("fcf_normalised"):
                 for year in by_year:
-                    _ruled(by_year, year)
+                    _ruled(by_year, year, table.reason)
     market = out["market"]
     groups = [*out["averages"].values(),
-              *(cells for name, cells in out["stability"].items() if name in RULED_OUT),
-              *(windows for name, windows in out["fcf_cash_means"].items() if name in RULED_OUT)]
+              *(cells for name, cells in out["stability"].items() if name in table.measures),
+              *(windows for name, windows in out["fcf_cash_means"].items() if name in table.measures)]
     own = market.get("own_cash")
     for block_ in (market, own) if own else (market,):
-        _ruled(block_["ratios"], "ev_ebit")
+        for ratio in table.ratios:
+            _ruled(block_["ratios"], ratio, table.reason)
         for key in block_["yields"]:
-            if not key.startswith("fcf_simple_") or key.startswith(RULED_YIELDS):
-                _ruled(block_["yields"], key)
+            kept = table.yields_kept is not None and key.startswith(table.yields_kept) and not (
+                table.yields_ruled is not None and key.startswith(table.yields_ruled))
+            if not kept:
+                _ruled(block_["yields"], key, table.reason)
     for cells in groups:
         for key in cells:
-            _ruled(cells, key)
+            _ruled(cells, key, table.reason)
     out["fcf_contrast"] = None
 
 
-def rule_out_lines(lines: dict[str, dict[str, Any]]) -> None:
+def rule_out_lines(lines: dict[str, dict[str, Any]], table: RuleOut = PROPERTY_RULE_OUT) -> None:
     """The same rule over the lines of a latest period (``latest.comparison``): its margins, and the change of
     its EBIT, whose two amounts stay."""
-    _ruled(lines["ebit"], "change")
+    if "ebit" in lines:
+        _ruled(lines["ebit"], "change", table.reason)
     for name, cells in lines.items():
-        if name in RULED_OUT:
+        if name in table.measures:
             for side in cells:
-                _ruled(cells, side)
+                _ruled(cells, side, table.reason)
```

Modify `src/valor/parts.py`:

```diff
@@ -23,6 +23,7 @@ from pathlib import Path
 from typing import Any
 
 from valor.calc import Grid
+from valor.kinds import spec as kind_spec
 from valor.model import Source
 from valor.pagequote import (
     MAX_QUOTES,
@@ -50,7 +51,7 @@ from valor.printed import (
     _quoted_on,
 )
 from valor.quote import PENCE
-from valor.realestate import GENERAL, Kind
+from valor.realestate import Kind
 from valor.runfile import sha256_file
 from valor.sharecount import quoted_marks
 from valor.stakes import INVESTMENT_PROPERTY, financial_ceiling
@@ -747,9 +748,9 @@ def ceiling(grid: Grid, signs: Mapping[str, str], year: int, held: str) -> Decim
 def _check_kind(kind: Kind) -> None:
     if kind.candidate is not None:
         raise PartError("kind_undecided", "the kind of this company is undecided: answer it first")
-    if kind.kind != GENERAL:
-        raise PartError("parts_not_for_kind", "the parts are of a general company: a property company or a "
-                                              "developer has its own measures")
+    if not kind_spec(kind.kind).has_parts:
+        raise PartError("parts_not_for_kind", "the parts are of a general company: this one has measures "
+                                              "of its own")
 
 
 def lender_for(store: Store, company_id: str) -> dict[str, Any] | None:
```

Modify `src/valor/realestate.py`:

```diff
@@ -20,11 +20,12 @@ from typing import Any
 
 from valor import stakes
 from valor.esef.report import fiscal_year_label
+from valor.kinds import DEVELOPER, GENERAL, PROPERTY_OWNER
 from valor.periods import is_annual_duration
 from valor.sec.facts import RawFact
 from valor.store import Company
 
-GENERAL, PROPERTY_OWNER, DEVELOPER, AUTO = "general", "property_owner", "developer", "auto"
+AUTO = "auto"
 BUSINESSES = (PROPERTY_OWNER, DEVELOPER)
 
 OWNER_SHARE = Decimal("0.50")  # owned from here: a property owner
```

Modify `src/valor/reasons.py`:

```diff
@@ -15,6 +15,7 @@ from dataclasses import dataclass
 from decimal import ROUND_DOWN, Decimal
 from typing import Any
 
+from valor.kinds import SPECS
 from valor.labels import labels_es
 from valor.marks import NO_VALUE
 
@@ -626,7 +627,7 @@ POSSIBLE_SENTENCE = ("La empresa etiqueta {concept} con un concepto que el motor
 
 
 # The notes of `valor fetch` about the kind of a company (``realestate``).
-KIND_NAMES_ES = {"general": "general", "property_owner": "patrimonialista", "developer": "promotora"}
+KIND_NAMES_ES = {kind: spec.name_es for kind, spec in SPECS.items()}
 KIND_CHANGED = ("El tipo de empresa que dan las cifras ha cambiado: antes {before} ({before_shares}), ahora "
                 "{now} ({now_shares}).")
 KIND_TAKEN = " Se toma el del informe nuevo."
```

Modify `src/valor/report.py`:

```diff
@@ -45,6 +45,7 @@ from valor.keyfigures import (  # noqa: F401  (re-exported)
     window_label,
     years_text,
 )
+from valor.kinds import spec as kind_spec
 from valor.labels import label_es, labels_es  # noqa: F401  (re-exported)
 from valor.marks import BASIS_UNKNOWN, QUALITY_LINE, mark_of, split_mark
 from valor.metrics.blocks import TOTAL_DEBT
@@ -52,7 +53,7 @@ from valor.metrics.normalised import ADJUSTMENT_LINES
 from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS, KIND_RULE
 from valor.model import INSUFFICIENT_HISTORY, Flag, Status
 from valor.printed import MeasureDef, catalogue
-from valor.realestate import GENERAL, INVESTMENT_PROPERTY, Kind
+from valor.realestate import INVESTMENT_PROPERTY, Kind
 from valor.reasons import (  # noqa: F401  (re-exported)
     GAP_TEXT,
     JUDGEMENT_TEXT,
@@ -1101,7 +1102,7 @@ def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
     """The accounts of a property owner or a mixed company without the tagged lines of its debt, and with
     the note that the balance sheet carries in their place: the recorded total of each year
     (``detail.printed_measures``). A general company's come back as they are."""
-    if kind.kind == GENERAL:
+    if kind_spec(kind.kind).tagged_debt:
         return accounts
     copied, lacking = [], []
     for year in sorted(accounts["fiscal_years"], key=int, reverse=True):
@@ -1124,7 +1125,7 @@ def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
 def without_tagged_identity(identity: dict[str, Any], kind: Kind) -> dict[str, Any]:
     """The Ficha of those companies without what it says of the debt lines: their concepts by year and the
     other measures of them, which carry figures."""
-    if kind.kind == GENERAL:
+    if kind_spec(kind.kind).tagged_debt:
         return identity
     return {**identity, **{key: {line: v for line, v in identity[key].items() if line not in TAGGED_DEBT}
                            for key in ("concept_changes", "also_reported") if key in identity}}
@@ -2703,7 +2704,7 @@ HOLDING_AS_GENERAL = ("Las participaciones son, o pueden ser, el {share} del act
 def _kind_rows(kind: Kind | None) -> list[list[str]]:
     """The kind of the company, when it is not an ordinary one or a person answered it; a judgement (J) in
     the second case (spec of real estate, B3)."""
-    if kind is None or (kind.kind == GENERAL and not kind.set_by_hand):
+    if kind is None or (kind_spec(kind.kind).plain and not kind.set_by_hand):
         return []
     names = [reasons.KIND_NAMES_ES[found] for found in (kind.kind, kind.also) if found]
     said = " y ".join(names)
@@ -2766,7 +2767,7 @@ def identity_tables(identity: dict[str, Any], kind: Kind | None = None) -> dict[
                                for year, amount in sorted(identity["discontinued"].items()))])
     extra = (["Una cifra en conflicto entre las dos fuentes sale «—» con sus dos valores en su nota"]
              if check else [])
-    if kind is not None and kind.kind == GENERAL and kind.set_by_hand and "stakes" in kind.evidence:
+    if kind is not None and kind_spec(kind.kind).plain and kind.set_by_hand and "stakes" in kind.evidence:
         extra.append(HOLDING_AS_GENERAL.format(share=reasons.percent_of_share(kind.evidence["stakes"]),
                                                reason=cell_text(kind.set_by_hand["reason"])))
     # always: the absence of the row is when the reader needs it, the engine says nothing of a year
```

Modify `src/valor/sharecount.py`:

```diff
@@ -28,10 +28,11 @@ from typing import Any
 from valor.citations import ELLIPSIS, _whole_words, occurs
 from valor.documents import normalise_for_match
 from valor.http import BENIGN_PARAMETERS, redact_url_secrets
+from valor.kinds import spec as kind_spec
 from valor.model import Fact
 from valor.pagequote import figure_runs, fold, printed_values
 from valor.pdf import text as pdf_text
-from valor.realestate import GENERAL, kind_in
+from valor.realestate import kind_in
 from valor.runfile import sha256_file
 from valor.store import Company, Document, Store
 
@@ -589,7 +590,7 @@ def add_share_count(store: Store, *, company_id: str, pdf: Path, page: int, ordi
     company = store.company(company_id)
     assert company is not None
     # no auditor is asked about the diluted shares of an ordinary company: not a base of its cross-check
-    lets = kind_in(company).kind != GENERAL
+    lets = kind_spec(kind_in(company).kind).diluted_shares
     reference = cross_check(facts, latest[0], ordinary - treasury,
                             _recorded_diluted(store, company_id, latest[0]) if lets else None, way_out=lets)
     stamp = (now or datetime.now()).isoformat(timespec="seconds")
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_kinds.py tests/test_real_estate_metrics.py tests/test_latest.py tests/test_compare.py tests/test_compare_cli.py tests/test_sharecount.py tests/test_parts_record.py tests/test_keyfigures.py tests/test_keyfigures_real_estate.py tests/test_reasons.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-2"
file = "src/valor/calc.py"
old = 'return kind_spec(self.kind.kind if self.kind is not None else None)'
new = 'return kind_spec(None)'
tests = ["tests/test_kinds.py"]
note = "every grid is that of a general company"

[[mutation]]
task = "fin-2"
file = "src/valor/metrics/real_estate.py"
old = 'if g.spec.all_records or measure in blocks.GENERAL_MEASURES:'
new = 'if measure in blocks.GENERAL_MEASURES:'
tests = ["tests/test_kinds.py"]
note = "a property company reads only its debt and leases"
```

Run: `.venv/bin/python tools/mutate.py --task fin-2`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/analysis.py src/valor/calc.py src/valor/cli.py src/valor/compare.py src/valor/esef/pipeline.py src/valor/judgements.py src/valor/keyfigures.py src/valor/latest.py src/valor/metrics/blocks.py src/valor/metrics/graham.py src/valor/metrics/real_estate.py src/valor/parts.py src/valor/realestate.py src/valor/reasons.py src/valor/report.py src/valor/sharecount.py tests/test_kinds.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "refactor: every question about the kind of a company asks the registry"
```

## Task 3: A bank or an insurer a person names is kept as a candidate

`valor fetch --kind bank|insurer --kind-reason` answers `kind_not_ready` while the kind is in
`kinds.NOT_READY`, and stores nothing (ruling 2). Open (a test patches the set), the company is stored as `kind
general`, `candidate {"kind": "bank"}`, `set_by_hand`: the next `fetch` keeps the answer, `--kind auto` drops it,
and no balance full of property undoes it. `--also` with a financial kind stays `kind_refused`, and no reason
stays `usage`.

Two more things. A real bank is refused by its tags (`esef/pipeline.fetch_esef`, `OutOfScope`) before anyone
looks at `--kind`, so the refusal is lifted when the kind asked for, now or kept from an earlier fetch, is the one
the tags show, and only then; `--kind auto` or the other kind stays `out_of_scope` and the store is not touched.
The SEC path, which refuses by the SIC code, is left as it is. And `--kind reinsurer|composite` answers
`kind_not_ready`, as the spec of insurers asks: no plan opens them (`kinds.LATER_INSURERS`).

**Assumes:** of `feat/sotp`, `choose()` refuses `holding` before the checks of the kind, and `resolve()` drops a
holding candidate by itself. Of `feat/ffo`, nothing.

**Files:**

- Modify: `src/valor/cli.py`, `src/valor/esef/pipeline.py`, `src/valor/kinds.py`, `src/valor/pdf/importer.py`, `src/valor/realestate.py`, `src/valor/reasons.py`
- Test: `tests/test_kind_cli.py`, `tests/test_realestate.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `kinds.FINANCIAL`, `NOT_READY`, `pending`.
- Produces: a stored candidate `{"kind": "bank" | "insurer"}`; `reasons.kind_candidate_sentence(evidence, candidate=None)`; `kinds.LATER_INSURERS`.

- [ ] **Step 1: write the failing tests**

Modify `tests/test_kind_cli.py`:

```diff
@@ -9,6 +9,7 @@ import pytest
 from esef_support import LEI, fact
 from test_realestate import DEVELOPER_TOO, END, property_company
 
+from valor import kinds, realestate
 from valor.cli import main
 from valor.store import Store
 
@@ -58,7 +59,10 @@ def test_an_answer_that_changes_the_kind_is_not_announced_as_a_change(capsys, tm
 
 @pytest.mark.parametrize(("options", "error"), [
     (("--kind", "developer", "--kind-reason", "r"), "kind_not_ready"),
-    (("--kind", "bank", "--kind-reason", "r"), "kind_refused"),
+    (("--kind", "bank", "--kind-reason", "r"), "kind_not_ready"),
+    (("--kind", "insurer", "--kind-reason", "r"), "kind_not_ready"),
+    (("--kind", "bank"), "usage"),
+    (("--kind", "bank", "--also", "developer", "--kind-reason", "r"), "kind_refused"),
     (("--kind", "property_owner", "--also", "insurer", "--kind-reason", "r"), "kind_refused"),
     (("--kind", "property_owner"), "usage"),
     (("--also", "developer"), "usage"),
@@ -90,3 +94,52 @@ def test_a_bank_stays_out_of_scope_with_and_without_the_kind(capsys, tmp_path, o
     property_company(tmp_path, extra=[fact("ifrs-full:DepositsFromCustomers", 5 * 10**6, END)])
     code, out = run(capsys, tmp_path, "fetch", LEI, *options)
     assert code == 3 and out["error"] == "out_of_scope", out
+
+
+@pytest.mark.parametrize("kind", ["bank", "insurer"])
+def test_an_open_financial_kind_is_stored_as_a_candidate_and_kept(capsys, tmp_path, monkeypatch, kind):
+    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    property_company(tmp_path, owned=5, inventories=0)
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", kind, "--kind-reason", "p. 12: it lends")
+    assert code == 0, out
+    said = [n for n in out["notes"] if n.startswith("Queda como candidata a ")]
+    assert said == [f"Queda como candidata a {kinds.spec(kind).name_es}: hasta responder lo que falta no hay "
+                    "ninguna cifra, tabla ni informe."]
+    stored = stored_kind(tmp_path)
+    assert (stored["kind"], stored["candidate"]) == ("general", {"kind": kind})
+    assert stored["set_by_hand"]["reason"] == "p. 12: it lends"
+    code, out = run(capsys, tmp_path, "fetch", LEI)  # the next fetch keeps the answer
+    assert code == 0 and stored_kind(tmp_path)["candidate"] == {"kind": kind}, out
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "auto")
+    assert code == 0 and stored_kind(tmp_path) is None, out  # the rule again: a plain company
+
+
+def test_a_candidate_bank_is_not_undone_by_a_balance_full_of_property():
+    stored = realestate.Kind("general", None, {"kind": "bank"}, {}, {"reason": "r", "at": "2026-12-27"})
+    found = realestate.Kind("property_owner", None, None, {"owned": "0.9", "development": "0"}, None)
+    kept = realestate.resolve(found, None, stored, "2027-01-01")
+    assert (kept.kind, kept.candidate, kept.set_by_hand) == ("general", {"kind": "bank"}, stored.set_by_hand)
+    assert kept.evidence == found.evidence
+
+
+def test_a_bank_the_tags_show_is_kept_as_a_candidate_when_a_person_names_it_one(capsys, tmp_path,
+                                                                             monkeypatch):
+    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    property_company(tmp_path, owned=5, inventories=0,
+                     extra=[fact("ifrs-full:DepositsFromCustomers", 5 * 10**6, END)])
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 1: it is a bank")
+    assert code == 0 and stored_kind(tmp_path)["candidate"] == {"kind": "bank"}, out
+    code, out = run(capsys, tmp_path, "fetch", LEI)  # the answer kept lets it in again
+    assert code == 0 and stored_kind(tmp_path)["candidate"] == {"kind": "bank"}, out
+    for options in (("--kind", "insurer", "--kind-reason", "r"), ("--kind", "auto")):
+        code, out = run(capsys, tmp_path, "fetch", LEI, *options)
+        assert code == 3 and out["error"] == "out_of_scope", out
+    assert stored_kind(tmp_path)["candidate"] == {"kind": "bank"}
+
+
+@pytest.mark.parametrize("kind", ["reinsurer", "composite"])
+def test_a_reinsurer_and_a_composite_are_not_analysed_yet(capsys, tmp_path, monkeypatch, kind):
+    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    property_company(tmp_path, owned=5, inventories=0)
+    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", kind, "--kind-reason", "p. 3")
+    assert code != 0 and out["error"] == "kind_not_ready", out
```

Modify `tests/test_realestate.py`:

```diff
@@ -227,7 +227,10 @@ def test_the_answer_of_the_options_of_fetch(args, expected):
     (("auto", "developer", None), "kind_refused"),
     (("property_owner", "property_owner", "r"), "kind_refused"),
     (("developer", "developer", "r"), "kind_refused"),
-    (("bank", None, "r"), "kind_refused"),
+    (("bank", None, "r"), "kind_not_ready"),
+    (("insurer", None, "r"), "kind_not_ready"),
+    (("bank", "developer", "r"), "kind_refused"),
+    (("bank", None, ""), "usage"),
     (("property_owner", "insurer", "r"), "kind_refused")])
 def test_an_answer_that_cannot_be_taken(args, code):
     with pytest.raises(KindError) as caught:
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_kind_cli.py tests/test_realestate.py`

Expected: FAIL: the new cases get `kind_refused` where the test says `kind_not_ready` or a candidate.

- [ ] **Step 3: implement**

Modify `src/valor/cli.py`:

```diff
@@ -1712,7 +1712,7 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     main_entry = _entry(ctx, company)
     kind = kind_in(company)
     if kind.candidate:  # nothing is written until a person has said what the company is
-        raise CliError("kind_undecided", kind_candidate_sentence(kind.evidence))
+        raise CliError("kind_undecided", kind_candidate_sentence(kind.evidence, kind.candidate))
     kept_params = _kept_params(args, company)
     interim = _facts(ctx, company, interim=True)
     peers, not_covered = _peers(ctx, company, args.peers)
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -196,14 +196,17 @@ def fetch_esef(store: Store, client: EsefClient, fetcher: CachedFetcher, docs_di
                               f"read ({', '.join(sorted(set(scan.values()))) or 'none'})")
     window = sorted(chosen)[-years:]
     latest = chosen[window[-1]].report.facts
-    financial = financial_kind(latest)
-    if financial is not None:
-        raise OutOfScope(f"{name or lei} is a financial company ({financial[0]}: {financial[1]}): banks "
-                         "and insurers are out of scope in phase 1")
     company_id = f"lei:{lei}"
     before = store.company(company_id)
     kept = before.detail.get("sources") if before is not None and before.detail else None
     stored = realestate.kind_in(before) if before is not None else None
+    # What a person answers, now or in an earlier fetch, lets in the financial company the tags show: it waits
+    # as a candidate of that kind, and of no other.
+    asked = choice.kind if choice is not None else kinds.pending(stored.candidate if stored else None)
+    financial = financial_kind(latest)
+    if financial is not None and financial[0] != asked:
+        raise OutOfScope(f"{name or lei} is a financial company ({financial[0]}: {financial[1]}): banks "
+                         "and insurers are out of scope in phase 1")
     found = realestate.resolve(realestate.kind_of(latest), choice, stored,
                                (fetched_on or date.today()).isoformat())
     # The kind the rule gave before and gives no more, or a candidate that went without an answer: asked by
@@ -319,7 +322,7 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
         notes.append(kind_changed_sentence(None if open_before else moved.kind, moved.evidence,
                                            None if open_now else kind.kind, kind.evidence))
     if kind.candidate is not None:
-        notes.append(kind_candidate_sentence(kind.evidence))
+        notes.append(kind_candidate_sentence(kind.evidence, kind.candidate))
     reports = {str(chosen[end].report.fiscal_year): {
         "filing": chosen[end].row.filing_id, "period_end": end.isoformat(), "day": chosen[end].row.day,
         "country": chosen[end].row.country, "twins": chosen[end].twins,
```

Modify `src/valor/kinds.py`:

```diff
@@ -18,6 +18,8 @@ BANK, INSURER = "bank", "insurer"
 FINANCIAL = (BANK, INSURER)
 # No command is answered one of these yet. The plan that opens a kind takes it out; a test empties the set.
 NOT_READY: frozenset[str] = frozenset({BANK, INSURER})
+# ``--kind`` also takes these, and answers ``kind_not_ready``: no plan opens them (spec of insurers, A).
+LATER_INSURERS = ("reinsurer", "composite")
 
 # The groups the printed measures are recorded and asked by, as (id, what section 11 calls it). The id of the
 # question of a group is its place here, so a list only ever grows at its end.
```

Modify `src/valor/pdf/importer.py`:

```diff
@@ -550,7 +550,7 @@ def _with_kind(answer: dict[str, Any], kind: dict | None) -> dict[str, Any]:
     """``answer`` with the kind of the company and, while it is a question, the note that puts it."""
     if not kind:
         return answer
-    asked = [kind_candidate_sentence(kind["evidence"])] if kind["candidate"] else []
+    asked = [kind_candidate_sentence(kind["evidence"], kind["candidate"])] if kind["candidate"] else []
     return {**answer, "notes": [*answer["notes"], *asked], "kind": kind}
 
 
```

Modify `src/valor/realestate.py`:

```diff
@@ -18,7 +18,7 @@ from dataclasses import asdict, dataclass, replace
 from decimal import ROUND_DOWN, Decimal
 from typing import Any
 
-from valor import stakes
+from valor import kinds, stakes
 from valor.esef.report import fiscal_year_label
 from valor.kinds import DEVELOPER, GENERAL, PROPERTY_OWNER
 from valor.periods import is_annual_duration
@@ -93,6 +93,14 @@ def choose(kind: str | None, also: str | None, reason: str | None) -> Choice | N
             raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
         raise KindError("kind_not_ready", "a holding company is analysed from phase 2: nothing is stored. If "
                                           "its stakes serve its own business, answer --kind general")
+    if kind in (*kinds.FINANCIAL, *kinds.LATER_INSURERS):
+        if also is not None:
+            raise KindError("kind_refused", "--also is the other business of a property company")
+        if not reason:
+            raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
+        if kind in kinds.NOT_READY or kind in kinds.LATER_INSURERS:
+            raise KindError("kind_not_ready", f"--kind {kind} is not answered yet: nothing is stored")
+        return Choice(kind, None, reason)
     if kind not in (GENERAL, AUTO, *BUSINESSES) or (also is not None and (
             kind not in BUSINESSES or also not in BUSINESSES or also == kind)):
         raise KindError("kind_refused", f"--kind {kind} with --also {also or 'none'} is no kind of company: "
@@ -173,12 +181,18 @@ def resolve(found: Kind, choice: Choice | None, stored: Kind | None, at: str) ->
     if choice is None:
         if stored is None or stored.set_by_hand is None:
             return found
+        if kinds.pending(stored.candidate):  # a person named it a bank or an insurer: the rule keeps out
+            return replace(found, kind=GENERAL, also=None, candidate=stored.candidate,
+                           set_by_hand=stored.set_by_hand)
         if stored.kind == GENERAL and "stakes" in found.evidence and "stakes" not in stored.evidence:
             return found
         return replace(found, kind=stored.kind, also=stored.also, candidate=None,
                        set_by_hand=stored.set_by_hand)
     if choice.kind == AUTO:
         return found
+    if choice.kind in kinds.FINANCIAL:  # a candidate: no figure is computed until everything is answered
+        return replace(found, kind=GENERAL, also=None, candidate={"kind": choice.kind},
+                       set_by_hand={"reason": choice.reason, "at": at})
     return replace(found, kind=choice.kind, also=choice.also, candidate=None,
                    set_by_hand={"reason": choice.reason, "at": at})
 
```

Modify `src/valor/reasons.py`:

```diff
@@ -15,7 +15,7 @@ from dataclasses import dataclass
 from decimal import ROUND_DOWN, Decimal
 from typing import Any
 
-from valor.kinds import SPECS
+from valor.kinds import SPECS, pending
 from valor.labels import labels_es
 from valor.marks import NO_VALUE
 
@@ -678,7 +678,14 @@ KIND_UNCHECKED = ("No se ha podido comprobar si la empresa es sobre todo partici
                   "anual no tiene un total de activo reconocido.")
 
 
-def kind_candidate_sentence(evidence: Mapping[str, Any]) -> str:
+# a candidate bank or insurer, named by a person: no figure until everything is answered
+KIND_CANDIDATE_FINANCIAL = ("Queda como candidata a {name}: hasta responder lo que falta no hay ninguna "
+                            "cifra, tabla ni informe.")
+
+
+def kind_candidate_sentence(evidence: Mapping[str, Any], candidate: Mapping[str, Any] | None = None) -> str:
+    if found := pending(candidate):
+        return KIND_CANDIDATE_FINANCIAL.format(name=KIND_NAMES_ES[found])
     if "stakes" in evidence:
         out = KIND_CANDIDATE_HOLDING.format(stakes=percent_of_share(evidence["stakes"]))
     else:
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_realestate.py tests/test_kind_cli.py tests/test_esef_pipeline.py tests/test_store_pdf.py tests/test_kinds.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-3"
file = "src/valor/realestate.py"
old = 'if kind in kinds.NOT_READY or kind in kinds.LATER_INSURERS:'
new = 'if False:'
tests = ["tests/test_realestate.py"]
note = "a financial kind is stored before the program answers it"

[[mutation]]
task = "fin-3"
file = "src/valor/realestate.py"
old = 'if kinds.pending(stored.candidate):'
new = 'if False:'
tests = ["tests/test_kind_cli.py"]
note = "the next fetch drops the candidate a person named"

[[mutation]]
task = "fin-3"
file = "src/valor/esef/pipeline.py"
old = 'if financial is not None and financial[0] != asked:'
new = 'if financial is not None:'
tests = ["tests/test_kind_cli.py"]
note = "a bank the tags show can never be kept"

[[mutation]]
task = "fin-3"
file = "src/valor/esef/pipeline.py"
old = 'asked = choice.kind if choice is not None else kinds.pending(stored.candidate if stored else None)'
new = 'asked = choice.kind if choice is not None else None'
tests = ["tests/test_kind_cli.py"]
note = "the next fetch refuses the bank a person named"

[[mutation]]
task = "fin-3"
file = "src/valor/realestate.py"
old = 'if kind in (*kinds.FINANCIAL, *kinds.LATER_INSURERS):'
new = 'if kind in kinds.FINANCIAL:'
tests = ["tests/test_kind_cli.py"]
note = "a reinsurer is refused as if the kind did not exist"
```

Run: `.venv/bin/python tools/mutate.py --task fin-3`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/cli.py src/valor/esef/pipeline.py src/valor/kinds.py src/valor/pdf/importer.py src/valor/realestate.py src/valor/reasons.py tests/test_kind_cli.py tests/test_realestate.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: a bank or an insurer a person names is kept as a candidate"
```

## Task 4: No figure is computed for a candidate

Every command that computes a figure (`metrics`, `latest`, `graham`, `report-tables`,
`compare` and its peers) takes its company from `_figures`. For a candidate bank or insurer it runs the check
registered in `cli.KIND_CHECKS`: with something missing it refuses with `bank_check_pending` or
`insurer_check_pending` and says what; with nothing missing the company goes on as its kind. Until a kind plan
registers a check, what is missing is the check itself, so the refusal is final. `accounts`, `gaps`,
`printed-measure` and `basis-reading` work on a candidate. Nothing is stored by the check.

**Assumes:** of `feat/sotp`, `report-tables` and `metrics` of a holding candidate keep their own path
(`pending()` returns `None` for it). Of `feat/ffo`, nothing.

**Files:**

- Modify: `plugin/skills/value-analyst/contract.toml`, `src/valor/cli.py`, `src/valor/reasons.py`
- Test: `tests/test_kind_pending.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `kinds.pending`, `spec(kind).pending_code`, the candidate of Task 3.
- Produces: `cli.KIND_CHECKS`, `cli._figures`, `reasons.kind_pending_sentence(kind, missing)`, `CHECK_NOT_BUILT`; the two codes in `contract.toml`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_kind_pending.py`:

```python
"""A candidate bank or insurer: it is read and recorded on, and no figure is computed until its check
(``cli.KIND_CHECKS``) misses nothing."""

from __future__ import annotations

from dataclasses import replace

import pytest
from esef_support import LEI
from test_kind_cli import run
from test_realestate import property_company

from valor import cli, kinds
from valor.store import Store

FIGURES = [("metrics", LEI), ("latest", LEI), ("graham", LEI), ("compare", LEI, "AAPL"),
           ("report-tables", LEI)]


@pytest.fixture(params=["bank", "insurer"])
def candidate(request, capsys, tmp_path, monkeypatch):
    """(data directory, kind) of a company a person has just named."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    property_company(tmp_path, owned=5, inventories=0)
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", request.param, "--kind-reason", "p. 12")
    assert code == 0, out
    return tmp_path, request.param


@pytest.mark.parametrize("command", FIGURES, ids=lambda command: command[0])
def test_no_figure_is_computed_for_a_candidate(capsys, candidate, command):
    root, kind = candidate
    code, out = run(capsys, root, *command)
    assert (code, out["error"]) == (1, f"{kind}_check_pending"), out
    assert out["message"] == (
        f"Candidata a {kinds.spec(kind).name_es}: no se calcula ninguna cifra hasta responder lo que falta: "
        "la comprobación de esta clase de empresa, que todavía no está en el programa.")


@pytest.mark.parametrize("command", ["accounts", "gaps"])
def test_a_candidate_is_still_read(capsys, candidate, command):
    code, out = run(capsys, candidate[0], command, LEI)
    assert code == 0, out


def test_what_is_missing_is_named_and_nothing_missing_accepts_the_company(capsys, candidate, monkeypatch):
    root, kind = candidate
    seen = []

    def check(missing):
        def asked(ctx, company):
            seen.append(company.company_id)
            return missing

        return asked

    monkeypatch.setitem(cli.KIND_CHECKS, kind, check(["el margen de 2025", "los préstamos de 2024"]))
    code, out = run(capsys, root, "metrics", LEI)
    assert out["error"] == f"{kind}_check_pending", out
    assert out["message"].endswith("lo que falta: el margen de 2025; los préstamos de 2024.")
    monkeypatch.setitem(cli.KIND_CHECKS, kind, check([]))
    code, out = run(capsys, root, "metrics", LEI)
    assert code == 0, out
    assert seen == [f"lei:{LEI}"] * 2


def test_a_candidate_peer_is_not_covered(capsys, tmp_path):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    store = Store(tmp_path / "valor.sqlite")
    own = store.company(f"lei:{LEI}")
    waiting = {"kind": "general", "also": None, "candidate": {"kind": "bank"}, "evidence": {},
               "set_by_hand": {"reason": "r", "at": "2026-12-27"}}
    store.upsert_company(replace(own, company_id="lei:PEER", lei="PEER", name="Otra", ticker="PEER",
                                 isin=None, detail={**own.detail, "kind": waiting}))
    store.close()
    code, out = run(capsys, tmp_path, "compare", LEI, "PEER")
    assert code == 0, out
    [left_out] = out["not_covered"]
    assert left_out["company"] == "PEER" and left_out["reason"].startswith("bank_check_pending: "), left_out
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_kind_pending.py`

Expected: FAIL: the figures of a candidate are computed (exit 0 where the test says 1).

- [ ] **Step 3: implement**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -96,27 +96,31 @@ errors = ["fx_failed", "usage"]
 reads = ["series", "averages", "stability", "counts", "market", "market.shares", "fcf_cash_means",
          "fcf_contrast", "fcf_contrast.apart", "fcf_contrast.shown", "fcf_contrast.pair",
          "fcf_contrast.last5.years", "fcf_contrast.last3.years"]
-errors = ["not_fetched", "stale_data", "ambiguous", "usage"]
+errors = ["not_fetched", "stale_data", "ambiguous", "usage", "bank_check_pending", "insurer_check_pending"]
+modules = ["kinds.py"]
 
 [commands.latest]
 reads = ["available"]
-errors = ["not_fetched", "ambiguous", "stale_data"]
+errors = ["not_fetched", "ambiguous", "stale_data", "bank_check_pending", "insurer_check_pending"]
+modules = ["kinds.py"]
 
 [commands.graham]
 reads = ["criteria", "passed", "of"]
-errors = ["not_fetched", "ambiguous", "stale_data", "usage"]
+errors = ["not_fetched", "ambiguous", "stale_data", "usage", "bank_check_pending", "insurer_check_pending"]
+modules = ["kinds.py"]
 
 [commands.compare]
 reads = ["companies", "rows", "not_covered"]
-errors = ["not_fetched", "ambiguous", "stale_data", "kind_not_comparable"]
-modules = ["compare.py"]
+errors = ["not_fetched", "ambiguous", "stale_data", "kind_not_comparable", "bank_check_pending",
+          "insurer_check_pending"]
+modules = ["compare.py", "kinds.py"]
 
 [commands.report-tables]
 reads = ["order", "tables", "legend", "run"]
 optional_reads = ["latest_note", "kept_from_run"]  # without an interim report; over an existing run
 errors = ["run_of_another_company", "run_file", "no_data", "not_fetched", "stale_data", "usage", "ambiguous",
-          "kind_undecided", "kind_not_comparable"]
-modules = ["analysis.py", "compare.py"]
+          "kind_undecided", "kind_not_comparable", "bank_check_pending", "insurer_check_pending"]
+modules = ["analysis.py", "compare.py", "kinds.py"]
 
 [commands.snapshot]
 reads = ["id", "tier", "stale", "published"]
```

Modify `src/valor/cli.py`:

```diff
@@ -12,7 +12,7 @@ import re
 import sqlite3
 import sys
 import traceback
-from collections.abc import Mapping, Sequence
+from collections.abc import Callable, Mapping, Sequence
 from contextvars import ContextVar
 from dataclasses import asdict, dataclass, replace
 from datetime import date, datetime
@@ -106,7 +106,7 @@ from valor.printed import (
 from valor.printrefs import name_problem, same_name
 from valor.readings import ReadingError, add_reading, readings_for, remove_reading, with_readings
 from valor.realestate import Kind, KindError, kind_in
-from valor.reasons import kind_candidate_sentence
+from valor.reasons import CHECK_NOT_BUILT, kind_candidate_sentence, kind_pending_sentence
 from valor.redact import redact
 from valor.references import build_references
 from valor.report import (
@@ -576,6 +576,32 @@ def _analysable(ctx: Context, ref: str) -> Company:
     return company
 
 
+# What a candidate bank or insurer still has to answer: the plan of each kind puts its check here. It takes
+# the company as ``_analysable`` gives it and says what is missing, in Spanish; nothing missing accepts it.
+KIND_CHECKS: dict[str, Callable[[Context, Company], list[str]]] = {}
+
+
+def _answered(ctx: Context, company: Company) -> Company:
+    """The company as figures may be computed for it: a candidate bank or insurer has none until its check
+    misses nothing, and then it is of that kind."""
+    kind = kind_in(company)
+    waiting = kinds.pending(kind.candidate)
+    if waiting is None:
+        return company
+    check = KIND_CHECKS.get(waiting)
+    missing = [CHECK_NOT_BUILT] if check is None else check(ctx, company)
+    if missing:
+        raise CliError(kinds.spec(waiting).pending_code, kind_pending_sentence(waiting, missing))
+    accepted = replace(kind, kind=waiting, candidate=None).as_dict()
+    return replace(company, detail={**(company.detail or {}), "kind": accepted})
+
+
+def _figures(ctx: Context, ref: str) -> Company:
+    """A company whose figures may be computed: what ``metrics``, ``latest``, ``graham``, ``compare``,
+    ``report-tables`` and each of their peers take. Recording and document commands take ``_analysable``."""
+    return _answered(ctx, _analysable(ctx, ref))
+
+
 def _resolve_remote(ctx: Context, ref: str) -> CompanyMatch:
     matches = ctx.client.candidates(ref)
     if not matches:
@@ -1601,7 +1627,7 @@ def _fx_book(ctx: Context, company: Company, quote: QuoteRow | None) -> fx.FxBoo
 
 def cmd_metrics(ctx: Context, args: argparse.Namespace) -> None:
     """Read command: every metric of the spec from the stored facts and the latest stored quote."""
-    company = _analysable(ctx, args.company)
+    company = _figures(ctx, args.company)
     facts = _facts(ctx, company)
     quote = ctx.store.latest_quote(company.company_id)
     today = market.now().astimezone(market.EXCHANGE_TZ).date()
@@ -1615,7 +1641,7 @@ def cmd_metrics(ctx: Context, args: argparse.Namespace) -> None:
 
 def cmd_latest(ctx: Context, args: argparse.Namespace) -> None:
     """Read command: the latest interim period of a fetched company, from stored data only."""
-    company = _analysable(ctx, args.company)
+    company = _figures(ctx, args.company)
     annual = _facts(ctx, company)
     interim = _facts(ctx, company, interim=True)
     quote = ctx.store.latest_quote(company.company_id)
@@ -1640,7 +1666,7 @@ def _peers(ctx: Context, own: Company, refs: Sequence[str]) -> tuple[list[Entry]
     seen = {own.company_id}
     for ref in refs:
         try:
-            peer = _analysable(ctx, ref)
+            peer = _figures(ctx, ref)
         except CliError as exc:
             if exc.code == "ambiguous":  # a question for the user (exit code 2), not a gap
                 raise
@@ -1658,7 +1684,7 @@ def _peers(ctx: Context, own: Company, refs: Sequence[str]) -> tuple[list[Entry]
 def cmd_compare(ctx: Context, args: argparse.Namespace) -> None:
     """Read command: the company and its peers side by side, from stored data only. A peer that
     was never fetched (or that no stored data covers) appears as not covered, with the reason."""
-    own = _analysable(ctx, args.company)
+    own = _figures(ctx, args.company)
     peers, not_covered = _peers(ctx, own, args.peers)
     today = market.now().astimezone(market.EXCHANGE_TZ).date()
     try:
@@ -1677,7 +1703,7 @@ def _min_revenue(args: argparse.Namespace) -> Decimal:
 def cmd_graham(ctx: Context, args: argparse.Namespace) -> None:
     """Read command: the seven defensive criteria of Graham from the stored figures, quote and
     exchange rates. It never touches the network."""
-    company = _analysable(ctx, args.company)
+    company = _figures(ctx, args.company)
     minimum = _min_revenue(args)
     facts = _facts(ctx, company)
     quote = ctx.store.latest_quote(company.company_id)
@@ -1707,7 +1733,7 @@ def _measure_judgement(record: PrintedMeasure) -> dict[str, Any]:
 def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     """Read command: every table of the report as Markdown, from the same calls as ``metrics``,
     ``graham``, ``latest`` and ``compare``, so that the note can be checked against it."""
-    company = _analysable(ctx, args.company)
+    company = _figures(ctx, args.company)
     minimum = _min_revenue(args)
     main_entry = _entry(ctx, company)
     kind = kind_in(company)
```

Modify `src/valor/reasons.py`:

```diff
@@ -683,6 +683,15 @@ KIND_CANDIDATE_FINANCIAL = ("Queda como candidata a {name}: hasta responder lo q
                             "cifra, tabla ni informe.")
 
 
+CHECK_NOT_BUILT = "la comprobación de esta clase de empresa, que todavía no está en el programa"
+KIND_PENDING = ("Candidata a {name}: no se calcula ninguna cifra hasta responder lo que falta: "
+                "{missing}.")
+
+
+def kind_pending_sentence(kind: str, missing: Sequence[str]) -> str:
+    return KIND_PENDING.format(name=KIND_NAMES_ES[kind], missing="; ".join(missing))
+
+
 def kind_candidate_sentence(evidence: Mapping[str, Any], candidate: Mapping[str, Any] | None = None) -> str:
     if found := pending(candidate):
         return KIND_CANDIDATE_FINANCIAL.format(name=KIND_NAMES_ES[found])
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_kind_pending.py tests/test_skill_contract.py tests/test_compare_cli.py tests/test_graham_cli.py tests/test_latest_cli.py tests/test_no_commands_printed.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-4"
file = "src/valor/cli.py"
old = "    if missing:\n        raise CliError(kinds.spec(waiting).pending_code"
new = "    if not missing:\n        raise CliError(kinds.spec(waiting).pending_code"
tests = ["tests/test_kind_pending.py"]
note = "a candidate with everything missing gets its figures"

[[mutation]]
task = "fin-4"
file = "src/valor/cli.py"
old = 'return _answered(ctx, _analysable(ctx, ref))'
new = 'return _analysable(ctx, ref)'
tests = ["tests/test_kind_pending.py"]
note = "the figures of a candidate are computed as a general company's"
```

Run: `.venv/bin/python tools/mutate.py --task fin-4`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/cli.py src/valor/reasons.py tests/test_kind_pending.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: no figure is computed for a candidate bank or insurer"
```

## Task 5: Places, signed parts and the maximum of each percentage

What `printed.py` needs for the figures of section B. A part may say where it was booked
(`<figure>@<page>[:<scale>]/<place>`), with the closed list of its measure; one part alone is enough for a measure
with places. Parts of opposite sign are allowed only in a measure marked `signed_parts`, and a part in `treasury`
is subtracted whatever sign it was typed with. A percentage has its own `maximum`. No measure of the catalogue
uses any of it yet: the tests make their own.

Two refusals keep a wrong sum out. Parts of a count of shares with a `treasury` place are exactly one figure with
no place (the shares issued) and one or more `/treasury` ones: two plain figures would be added in silence. And a
signed part whose figure the quotations print both with and without a minus is refused
(`printed_measure_negative`): the engine does not choose its sign, a narrower passage does.

**Assumes:** of `feat/sotp`, that `printed.py` has `at_most` and that `parts.py` builds its parts with
`printed.Part`. Of `feat/ffo`, the measures with an effect.

**Files:**

- Modify: `src/valor/parts.py`, `src/valor/printed.py`
- Test: `tests/printed_support.py`, `tests/test_printed_places.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `printed.Part`, `MeasureDef`.
- Produces: `printed.PLACED`, `TREASURY`; `MeasureDef.maximum`, `.places`, `.place_required`, `.signed_parts`; `Part.place`; `tests/printed_support.py` (`recording`, `measure`, `PAGE`, `INCOME`, `COSTS`), which the kind plans use.

- [ ] **Step 1: write the failing tests**

Create `tests/printed_support.py`:

```python
"""A made-up measure of the catalogue recorded on a one-page PDF, for the tests of the machinery."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pdf_support import NOTE, Page, make_pdf

from valor import printed
from valor.model import Fact, Source, Status
from valor.store import Company, Store

LINES = ("Cargos regulatorios en ingresos 29,5 millones",
         "Cargos regulatorios en gastos 4,0 millones",
         "Acciones emitidas 1.000 y en autocartera (20)",
         "Resultado de cobertura 30 y (12) millones",
         "Ratio de cobertura 243,5 %",
         "Importe bruto 203, reaseguro (46), y 46 del año anterior")
PAGE = Page(title="Cifras", years=None, note=NOTE, rows=tuple((line, None, None) for line in LINES))
INCOME, COSTS = "Cargos regulatorios en ingresos 29,5", "Cargos regulatorios en gastos 4,0"


def recording(tmp_path, monkeypatch):
    """Yields ``run(definition, quotes, **given)``, which records that measure; wrap it in a fixture."""
    pdf = make_pdf(tmp_path / "informe.pdf", [PAGE])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))
    facts = [Fact("lei:X", "revenue", 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                  value=Decimal(1), unit="EUR", currency="EUR")]

    def run(definition, quotes, **given):
        monkeypatch.setitem(printed.catalogue(), definition.id, definition)
        return printed.add_printed_measure(
            store, company_id="lei:X", measure=definition.id, fiscal_year=2025, pdf=pdf, quotes=quotes,
            reason="read on the page", facts=facts, today=date(2026, 12, 27), reporting_currency="EUR",
            **given)

    yield run
    store.close()


def measure(ident="made_up", unit="money", **given):
    return printed.MeasureDef(ident, "Inventada", unit, "value", False, False, "test", **given)
```

Create `tests/test_printed_places.py`:

```python
"""Parts that say their place, parts of opposite sign and a percentage with a maximum of its own: the
machinery the catalogue of the banks and of the insurers marks its measures with."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from printed_support import COSTS, INCOME, measure, recording

from valor import printed


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


PLACES = ("in_income", "in_costs", "treasury")
SHARES = "Acciones emitidas 1.000 y en autocartera (20)"
HEDGE = "Resultado de cobertura 30 y (12) millones"


def test_a_part_says_its_place_and_one_part_alone_is_enough(record):
    made = record(measure(places=PLACES), [INCOME], parts=["29.5@1:millions/in_income"])
    assert made.value == Decimal(29_500_000)
    assert made.as_entry()["printed"] == [
        {"figure": "29.5", "page": 1, "scale": "millions", "place": "in_income"}]


def test_a_part_without_a_place_is_stored_as_before(record):
    made = record(measure(), [INCOME, COSTS], parts=["29.5@1:millions", "4.0@1:millions"])
    assert made.as_entry()["printed"][0] == {"figure": "29.5", "page": 1, "scale": "millions"}
    assert made.value == Decimal(33_500_000)


def test_the_treasury_part_is_subtracted_whatever_its_sign(record):
    made = record(measure(unit="shares", places=("treasury",)), [SHARES],
                  parts=["1000@1:units", "20@1:units/treasury"])
    assert made.value == Decimal(980)


def test_treasury_shares_cannot_take_all_of_them(record):
    with pytest.raises(printed.PrintedMeasureError, match="not fewer than the shares issued"):
        record(measure(unit="shares", places=("treasury",)), [SHARES],
               parts=["20@1:units", "1000@1:units/treasury"])


def test_parts_of_opposite_sign_add_only_where_the_catalogue_says(record):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(measure(), [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert refused.value.code == "printed_measure_negative"
    made = record(measure(signed_parts=True), [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert made.value == Decimal(18_000_000)


def test_signed_parts_with_an_effect_keep_the_size_and_the_effect_says_the_way(record):
    definition = replace(measure(signed_parts=True), effect=True)
    made = record(definition, [HEDGE], parts=["12@1:millions", "30@1:millions"], effect="lowers")
    assert (made.value, made.effect) == (Decimal(18_000_000), "lowers")


def test_a_signed_part_takes_no_negative_option(record):
    with pytest.raises(printed.PrintedMeasureError, match="no --negative with --part"):
        record(measure(signed_parts=True, negative=True), [HEDGE], parts=["30@1:millions", "12@1:millions"],
               negative=True)


@pytest.mark.parametrize(("definition", "given", "message"), [
    (measure(), {"parts": ["29.5@1:millions/in_income", "4.0@1:millions"]}, "it takes no place"),
    (measure(places=PLACES), {"parts": ["29.5@1:millions/elsewhere"]}, "the place is one of in_income"),
    (measure(places=PLACES, place_required=True), {"parts": ["29.5@1:millions"]}, "says its place"),
    (measure(places=PLACES, place_required=True), {"value": "29.5", "scale": "millions", "page": 1},
     "--part, not --value"),
    (measure(), {"parts": ["29.5@1:millions"]}, "give from 2 to 8 parts"),
    (measure(), {"later": "4@1:millions/in_costs", "later_quote": COSTS, "later_page": 1,
                 "later_until": 2030, "value": "29.5", "scale": "millions", "page": 1}, "usage")])
def test_a_place_that_cannot_be_is_refused(record, definition, given, message):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME, COSTS], **given)
    assert refused.value.code == "usage"
    assert message == "usage" or message in str(refused.value)


@pytest.mark.parametrize(("maximum", "accepted"), [(300, True), (100, False)])
def test_each_percentage_has_its_own_maximum(record, maximum, accepted):
    definition = measure(unit="fraction", maximum=maximum)
    if accepted:
        made = record(definition, ["Ratio de cobertura 243,5 %"], value="243.5", page=1)
        assert made.value == Decimal("2.435")
        return
    with pytest.raises(printed.PrintedMeasureError, match="243.5 is over 100"):
        record(definition, ["Ratio de cobertura 243,5 %"], value="243.5", page=1)


def test_the_places_of_the_catalogue_are_read_as_a_tuple(tmp_path, monkeypatch):
    path = tmp_path / "m.toml"
    path.write_text('[[measure]]\nid = "x"\nlabel_es = "X"\nunit = "money"\ngroup = "value"\n'
                    'needs_definition = false\neffect = false\nread_by = "t"\nplaces = ["in_tax"]\n',
                    encoding="utf-8")
    monkeypatch.setattr(printed, "CATALOGUE", path)
    printed.catalogue.cache_clear()
    try:
        assert printed.catalogue()["x"].places == ("in_tax",)
    finally:
        printed.catalogue.cache_clear()


@pytest.mark.parametrize("parts", [["1000@1:units", "20@1:units"], ["1000@1:units"],
                                   ["1000@1:units/treasury", "20@1:units/treasury"],
                                   ["1000@1:units", "20@1:units", "20@1:units/treasury"]])
def test_shares_in_parts_are_one_issued_figure_less_the_treasury_ones(record, parts):
    with pytest.raises(printed.PrintedMeasureError, match="one figure of the shares issued") as refused:
        record(measure(unit="shares", places=("treasury",)), [SHARES], parts=parts)
    assert refused.value.code == "usage"


def test_a_signed_part_quoted_with_both_signs_is_refused_until_the_passage_is_narrower(record):
    parts = ["203@1:millions", "46@1:millions"]
    with pytest.raises(printed.PrintedMeasureError, match="both with and without a minus") as refused:
        record(measure(signed_parts=True), ["Importe bruto 203, reaseguro (46), y 46 del año anterior"],
               parts=parts)
    assert refused.value.code == "printed_measure_negative"
    made = record(measure(signed_parts=True), ["Importe bruto 203, reaseguro (46)"], parts=parts)
    assert made.value == Decimal(157_000_000)
```

- [ ] **Step 2: see them fail**

Run: `$T tests/printed_support.py tests/test_printed_places.py`

Expected: FAIL, `TypeError: MeasureDef.__init__() got an unexpected keyword argument 'places'`.

- [ ] **Step 3: implement**

Modify `src/valor/parts.py`:

```diff
@@ -172,7 +172,7 @@ class GroupPart:
         out = asdict(self)
         del out["created_at"], out["removed_at"]
         out["value"] = None if self.value is None else format(self.value, "f")
-        out["figures"] = {role: asdict(part) for role, part in self.figures.items()}
+        out["figures"] = {role: part.as_dict() for role, part in self.figures.items()}
         out["amounts"] = {role: format(amount(role, part), "f") for role, part in self.figures.items()}
         out["quotes"] = list(self.quotes)
         return out
@@ -1073,7 +1073,7 @@ def add_group_part(
     row = dict(
         company_id=company_id, fiscal_year=fiscal_year, name=name, own=int(own), method=method, held=held,
         value=None if total is None else format(total, "f"), currency=currency,
-        figures=json.dumps({r: asdict(p) for r, p in figures.items()}),
+        figures=json.dumps({r: p.as_dict() for r, p in figures.items()}),
         quotes=json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
         definition=None if definition is None else " ".join(definition.split()),
         definition_page=definition_page,
```

Modify `src/valor/printed.py`:

```diff
@@ -64,7 +64,9 @@ BACKS = "a printed figure"
 # digits, or groups of three marked by commas as ``--part 42,462@70`` writes them; a decimal point
 NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
 FIGURE = re.compile(NUMBER)
-PLACED = re.compile(rf"({NUMBER})@(\d{{1,6}})(?::([a-z]+))?")
+# <figure>@<page>[:<scale>][/<place>]
+PLACED = re.compile(rf"({NUMBER})@(\d{{1,6}})(?::([a-z]+))?(?:/([a-z_]+))?")
+TREASURY = "treasury"  # the place of a part that is subtracted, with whatever sign it is printed
 # the minus of a figure: a dash glued before a digit that follows nothing, a space or an opening bracket
 MINUS = re.compile(r"(?<![^\s(\[])[-\u2010-\u2015\u2212](?=\d)")
 # what a folded quotation prints around a negative figure: a minus glued before it, or its parentheses
@@ -85,13 +87,18 @@ class MeasureDef:
     scope: str = ""  # what the figure holds and leaves out, where it could be read two ways
     zero: bool = False  # "there is none" can be recorded: value 0, with its passage and no figure
     at_most: bool = False  # --at-most: the line that holds it, when the report prints no amount of its own
+    maximum: int = 100  # of a percentage, as typed
+    places: tuple[str, ...] = ()  # where a part was booked, or what it is; one part alone is then enough
+    place_required: bool = False  # every figure says its place, so --value is refused
+    signed_parts: bool = False  # parts of opposite sign add up, each with the sign it is printed with
 
 
 @lru_cache(maxsize=1)
 def catalogue() -> dict[str, MeasureDef]:
     """The measures that can be recorded, in the order of the file."""
     data = tomllib.loads(CATALOGUE.read_text(encoding="utf-8"))
-    return {row["id"]: MeasureDef(**row) for row in data["measure"]}
+    return {row["id"]: MeasureDef(**{k: tuple(v) if isinstance(v, list) else v for k, v in row.items()})
+            for row in data["measure"]}
 
 
 class PrintedMeasureError(ValueError):
@@ -107,6 +114,11 @@ class Part:
     figure: str | None  # as the command was given, in the scale; None when the effect is "absent"
     page: int
     scale: str | None  # None for a percentage, a figure per share and "absent"
+    place: str | None = None  # one of the measure's ``places``
+
+    def as_dict(self) -> dict[str, Any]:
+        """As stored and listed: a part without a place says nothing about it."""
+        return {k: v for k, v in asdict(self).items() if k != "place" or v is not None}
 
 
 @dataclass(frozen=True)
@@ -156,7 +168,7 @@ class PrintedMeasure:
             later = {**asdict(self.later), "amount": format(self.later.amount, "f")}
         return {"id": self.id, "measure": self.measure, "fiscal_year": self.fiscal_year,
                 "value": None if self.value is None else format(self.value, "f"), "effect": self.effect,
-                "currency": self.currency, "printed": [asdict(p) for p in self.printed],
+                "currency": self.currency, "printed": [p.as_dict() for p in self.printed],
                 "quotes": list(self.quotes), "definition": self.definition,
                 "definition_page": self.definition_page, "basis": self.basis, "appraiser": self.appraiser,
                 "holders": self.holders, "later": later, "pdf_sha256": self.pdf_sha256,
@@ -262,18 +274,23 @@ def _number(figure: str, definition: MeasureDef) -> Decimal:
     return Decimal(figure.replace(",", ""))
 
 
-def _placed(text: str, scale: str | None, option: str) -> tuple[Part, str]:
-    """``<N>@<page>[:<scale>]`` as a part; the scale is the command's when the part has none."""
+def _placed(text: str, scale: str | None, option: str,
+            places: Sequence[str] = ()) -> tuple[Part, str]:
+    """``<N>@<page>[:<scale>][/<place>]`` as a part; the scale is the command's when the part has none, and
+    the place one of ``places``."""
     found = PLACED.fullmatch(text) if text.isascii() else None
     if found is None:
         raise _usage(f"{option} is <figure>@<page> or <figure>@<page>:<scale>, not {text!r}")
-    figure, page, own = found.groups()
+    figure, page, own, place = found.groups()
+    if place is not None and place not in places:
+        raise _usage(f"{option} {text!r}: " + (f"the place is one of {', '.join(places)}" if places
+                                               else "it takes no place"))
     chosen = own or scale
     if chosen not in SCALES:
         raise _usage(f"{option} {text!r} needs a scale, its own or --scale: one of {', '.join(SCALES)}")
     if int(page) < 1:
         raise _usage("the page is 1 or more")
-    return Part(figure, int(page), chosen), chosen
+    return Part(figure, int(page), chosen, place), chosen
 
 
 def _units(figure: str, scale: str, definition: MeasureDef) -> Decimal:
@@ -287,20 +304,23 @@ def _units(figure: str, scale: str, definition: MeasureDef) -> Decimal:
     return units.to_integral_value()
 
 
-def _value(definition: MeasureDef, parts: Sequence[Part]) -> Decimal:
+def _value(definition: MeasureDef, parts: Sequence[Part], below: Sequence[bool] = ()) -> Decimal:
+    """``below`` says, part by part, which are printed as negative: it is given for ``signed_parts`` only."""
     if definition.unit in ("money", "shares"):
         amounts = [_units(p.figure, p.scale, definition) for p in parts]
+        less = [p.place == TREASURY or negative
+                for p, negative in zip(parts, below or [False] * len(parts), strict=True)]
         with localcontext(Context(prec=max(len(format(a, "f")) for a in amounts) + 5)):
-            return sum(amounts, Decimal(0))
+            return sum((-a if n else a for a, n in zip(amounts, less, strict=True)), Decimal(0))
     typed = _number(parts[0].figure, definition)
     if typed <= 0:
         raise _usage("a figure is more than 0")
     if definition.unit == "per_share":
         return typed
-    if typed > 100:
+    if typed > definition.maximum:
         raise PrintedMeasureError("printed_measure_out_of_range",
                                   f"{definition.id} is a percentage typed as printed (2.69 for 2.69 %): "
-                                  f"{parts[0].figure} is over 100")
+                                  f"{parts[0].figure} is over {definition.maximum}")
     with localcontext(Context(prec=len(parts[0].figure) + 10)):
         return typed / 100
 
@@ -356,6 +376,12 @@ def _check_figure(pdf: Path, part: Part, held: Mapping[int, Sequence[str]], mark
 
 def _only_negative(figure: str, quotes: Sequence[str], marks: Collection[str]) -> bool:
     """Every printing of the figure in the quotations has a minus before it or is in parentheses."""
+    return _printed_signs(figure, quotes, marks) == {True}
+
+
+def _printed_signs(figure: str, quotes: Sequence[str], marks: Collection[str]) -> set[bool]:
+    """How the figure is printed in the quotations: ``True`` for a printing with a minus before it or in
+    parentheses, ``False`` for one without."""
     wanted = Decimal(figure.replace(",", ""))
     printings = []
     for quote in quotes:
@@ -368,7 +394,7 @@ def _only_negative(figure: str, quotes: Sequence[str], marks: Collection[str]) -
                 starts, ends = not before.strip(" €$£"), not folded[end:].strip(" %")
                 printings.append(bool(SIGNED.search(before) or (opened and (closed or ends))
                                       or (closed and starts)))
-    return bool(printings) and all(printings)
+    return set(printings)
 
 
 def add_printed_measure(
@@ -433,10 +459,22 @@ def add_printed_measure(
     elif parts:
         if not scaled or value is not None or page is not None:
             raise _usage("--part is for money and shares, in place of --value and --page")
-        if not MIN_PARTS <= len(parts) <= MAX_PARTS:
-            raise _usage(f"give from {MIN_PARTS} to {MAX_PARTS} parts, not {len(parts)}")
-        figures = [_placed(p, scale, "--part")[0] for p in parts]
+        least = 1 if found.places else MIN_PARTS
+        if not least <= len(parts) <= MAX_PARTS:
+            raise _usage(f"give from {least} to {MAX_PARTS} parts, not {len(parts)}")
+        figures = [_placed(p, scale, "--part", found.places)[0] for p in parts]
+        if found.place_required and any(f.place is None for f in figures):
+            raise _usage(f"every part of {measure} says its place: /{'|'.join(found.places)}")
+        if found.signed_parts and negative:
+            raise _usage("a part takes the sign it is printed with: no --negative with --part")
+        if found.unit == "shares" and TREASURY in found.places:
+            held = sum(f.place == TREASURY for f in figures)
+            if not held or len(figures) - held != 1:  # two issued ones would be added up in silence
+                raise _usage(f"the parts of {measure} are one figure of the shares issued (no place) and "
+                             f"the /{TREASURY} ones; the number outstanding alone is --value")
     else:
+        if found.place_required:
+            raise _usage(f"{measure} says where each figure was booked: --part, not --value")
         if value is None or page is None:
             raise _usage("give --value and --page, or --part")
         if scaled and scale not in SCALES:
@@ -500,13 +538,24 @@ def add_printed_measure(
             for part in placed:
                 _check_figure(pdf, part, held, marks[part.page])
             signs = [_only_negative(f.figure, held[f.page], marks[f.page]) for f in figures]
-            if parts and any(signs) and not all(signs):
+            added = [below for f, below in zip(figures, signs, strict=True) if f.place != TREASURY]
+            if parts and found.signed_parts:
+                for part in figures:
+                    if part.place != TREASURY and len(_printed_signs(part.figure, held[part.page],
+                                                                     marks[part.page])) > 1:
+                        raise PrintedMeasureError(
+                            "printed_measure_negative",
+                            f"{part.figure} is quoted both with and without a minus, so its sign cannot be "
+                            "told: quote a narrower passage, one that prints it once")
+                total = _value(found, figures, signs)
+            elif parts and any(added) and not all(added):
                 raise PrintedMeasureError("printed_measure_negative",
                                           "some parts are printed with a minus or in parentheses and others "
                                           "are not: they cannot be added; record the total the document "
                                           "prints (--value), or leave it out")
-            if found.negative and not negative:
-                lone = [f for f, below in zip(figures, signs, strict=True) if below]
+            if found.negative and not negative and not (parts and found.signed_parts):
+                lone = [f for f, below in zip(figures, signs, strict=True)
+                        if below and f.place != TREASURY]
                 if lone:
                     raise PrintedMeasureError("printed_measure_negative",
                                               f"{lone[0].figure} is printed only with a minus or in "
@@ -531,6 +580,12 @@ def add_printed_measure(
                                   f"fiscal year {fiscal_year} is not stored for this company (stored: "
                                   f"{', '.join(map(str, years))})")
 
+    if parts and found.signed_parts and found.effect and total is not None:
+        total = total.copy_abs()  # --effect says which way it goes
+        if total == 0:
+            raise _usage("the parts add up to nothing: that is --effect absent")
+    if found.unit == "shares" and total is not None and total <= 0:
+        raise _usage("the treasury shares are not fewer than the shares issued")
     if negative and total is not None:
         total = total.copy_negate()
 
@@ -539,7 +594,7 @@ def add_printed_measure(
         bound, total = total, Decimal(0)
 
     row = (company_id, measure, fiscal_year, None if total is None else format(total, "f"), effect,
-           stored_currency, json.dumps([asdict(f) for f in figures]),
+           stored_currency, json.dumps([f.as_dict() for f in figures]),
            json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
            None if definition is None else " ".join(definition.split()), definition_page, basis,
            None if appraiser is None else appraiser.strip(), holders,
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_printed_places.py tests/test_printed.py tests/test_printed_cli.py tests/test_printed_checks.py tests/test_parts_record.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-5"
file = "src/valor/printed.py"
old = 'TREASURY = "treasury"'
new = 'TREASURY = "own_shares"'
tests = ["tests/test_printed_places.py"]
note = "the treasury shares are added instead of subtracted"

[[mutation]]
task = "fin-5"
file = "src/valor/printed.py"
old = 'if not held or len(figures) - held != 1:'
new = 'if False:'
tests = ["tests/test_printed_places.py"]
note = "two figures of the shares issued are added up"

[[mutation]]
task = "fin-5"
file = "src/valor/printed.py"
old = 'if part.place != TREASURY and len(_printed_signs('
new = 'if False and len(_printed_signs('
tests = ["tests/test_printed_places.py"]
note = "a figure quoted with both signs takes one in silence"
```

Run: `.venv/bin/python tools/mutate.py --task fin-5`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/parts.py src/valor/printed.py tests/printed_support.py tests/test_printed_places.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: printed measures with places, signed parts and their own maximum"
```

## Task 6: `--absent`: the report shows that there is none

An answer and not a zero: `valor printed-measure <company> <measure> --fiscal-year Y --absent
--page --quote --reason`, open to the measures marked `absent`. It is stored with no value and `effect "absent"`,
so `calc.signed` gives 0, and a year with a record takes no other until it is removed. One record per fiscal year:
a passage that shows several years is recorded once per year.

**Assumes:** of `feat/ffo`, the effect `absent` of `hybrid_coupon` stored with `value None`: this is the same
record, reached by its own flag (ruling 3).

**Files:**

- Modify: `src/valor/cli.py`, `src/valor/printed.py`
- Test: `tests/test_printed_absent.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: Task 5's `MeasureDef`.
- Produces: `MeasureDef.absent`; `add_printed_measure(..., absent=)`; `--absent`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_printed_absent.py`:

```python
"""``--absent``: "there is none" as an answer, apart from the effect of an item on the result."""

from __future__ import annotations

from dataclasses import replace

import pytest
from printed_support import INCOME, measure, recording

from valor import printed
from valor.calc import signed

NONE = "Cargos regulatorios en ingresos 29,5"


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


def test_an_absent_figure_is_stored_with_its_page_and_counts_as_zero(record):
    made = record(measure(absent=True), [NONE], absent=True, page=1)
    entry = made.as_entry()
    assert (entry["value"], entry["effect"], entry["currency"]) == (None, "absent", None)
    assert entry["printed"] == [{"figure": None, "page": 1, "scale": None}]
    assert signed(entry) == 0


def test_a_measure_with_an_effect_takes_either_word(record):
    definition = replace(measure(absent=True), effect=True)
    assert record(definition, [NONE], absent=True, effect="absent", page=1).effect == "absent"


@pytest.mark.parametrize(("definition", "given", "message"), [
    (measure(), {"absent": True, "page": 1}, "--absent is of"),
    (replace(measure(absent=True), effect=True), {"absent": True, "effect": "raises", "page": 1},
     "no --effect raises"),
    (measure(absent=True), {"absent": True}, "takes --page and a passage"),
    (measure(absent=True), {"absent": True, "page": 1, "value": "29.5", "scale": "millions"}, "no figure"),
    (measure(absent=True), {"effect": "absent", "page": 1}, "has not")])
def test_an_absent_answer_that_cannot_be_is_refused(record, definition, given, message):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME], **given)
    assert refused.value.code == "usage" and message in str(refused.value), str(refused.value)


def test_an_absent_year_takes_no_figure_until_it_is_removed(record):
    record(measure(absent=True), [NONE], absent=True, page=1)
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(measure(absent=True), [INCOME], value="29.5", scale="millions", page=1)
    assert refused.value.code == "printed_measure_exists"
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_printed_absent.py`

Expected: FAIL, `TypeError: MeasureDef.__init__() got an unexpected keyword argument 'absent'`.

- [ ] **Step 3: implement**

Modify `src/valor/cli.py`:

```diff
@@ -1206,7 +1206,7 @@ PRINTED_USAGE = ('usage: valor printed-measure <company> --measure <id> --fiscal
 # the options of the command that are arguments of ``add_printed_measure`` under the same name
 PRINTED_OPTIONS = ("measure", "fiscal_year", "value", "at_most", "scale", "page", "effect", "currency",
                    "reason", "definition", "definition_page", "basis", "appraiser", "holders", "later",
-                   "later_quote", "later_page", "later_until", "negative")
+                   "later_quote", "later_page", "later_until", "negative", "absent")
 
 
 def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
@@ -2583,6 +2583,9 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--effect", help="raises, lowers or absent: what the item did to the result")
     s.add_argument("--negative", action="store_const", const=True,
                    help="the figure is a loss or a net cash (only the measures that can be below zero)")
+    s.add_argument("--absent", action="store_const", const=True,
+                   help="there is none in that year: --page and the --quote that shows it, and no figure "
+                        "(only the measures the catalogue marks)")
     s.add_argument("--currency", help="the currency the figure is printed in (default: the reporting one)")
     s.add_argument("--pdf", help="the filed document, a PDF with a text layer")
     s.add_argument("--page", type=int, help="the page of the PDF that prints the figure")
```

Modify `src/valor/printed.py`:

```diff
@@ -91,6 +91,7 @@ class MeasureDef:
     places: tuple[str, ...] = ()  # where a part was booked, or what it is; one part alone is then enough
     place_required: bool = False  # every figure says its place, so --value is refused
     signed_parts: bool = False  # parts of opposite sign add up, each with the sign it is printed with
+    absent: bool = False  # --absent: there is none in that year, with the page and the passage that show it
 
 
 @lru_cache(maxsize=1)
@@ -408,7 +409,7 @@ def add_printed_measure(
         basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
         published: str | None = None, folder: Path | None = None, own_companies: Sequence[str] = (),
         negative: bool | None = None, report: dict[str, str] | None = None,
-        at_most: str | None = None) -> PrintedMeasure:
+        at_most: str | None = None, absent: bool | None = None) -> PrintedMeasure:
     """Record a measure after every check; nothing is written if one fails (a refused command leaves no
     row, no document and no file)."""
     found = catalogue().get(measure)
@@ -423,7 +424,13 @@ def add_printed_measure(
         _check_typed_text(option, text)
 
     # what the measure is, and what it asks for
-    if found.effect != (effect is not None) or effect not in (None, *EFFECTS):
+    if absent:  # an answer, not an effect: it is stored as the effect "absent", which counts as 0
+        if not found.absent:
+            raise _usage(f"--absent is of {', '.join(m.id for m in catalogue().values() if m.absent)} only")
+        if effect not in (None, "absent"):
+            raise _usage(f"--absent says there is none: it goes with no --effect {effect}")
+        effect = "absent"
+    elif found.effect != (effect is not None) or effect not in (None, *EFFECTS):
         raise _usage(f"--effect {'|'.join(EFFECTS)} is compulsory for the measures that have one and for "
                      f"no other; {measure} {'has' if found.effect else 'has not'} one")
     if measure in NAV:
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_printed_absent.py tests/test_printed.py tests/test_printed_cli.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-6"
file = "src/valor/printed.py"
old = 'effect = "absent"'
new = 'effect = None'
tests = ["tests/test_printed_absent.py"]
note = "an absent answer is stored without saying it"
```

Run: `.venv/bin/python tools/mutate.py --task fin-6`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/cli.py src/valor/printed.py tests/test_printed_absent.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: printed-measure --absent records that a report shows none"
```

## Task 7: Qualifiers, and the perimeter a bank must say

What says of which figure a number is. The catalogue gains `[[qualifier]]` rows and each
measure may list compulsory and optional ones; a kind adds its own (`KindSpec.qualifiers`): every figure of a
bank carries `--perimeter`, and `solo` is refused unless the measure allows it. They are kept in one JSON column
(`SCHEMA_V12`), printed in the footnote of the figure and listed to the auditors. A record without qualifiers is
written as today, byte for byte. The dump test of schema 10 now allows the new column.

**Assumes:** of `feat/sotp`, the store ends at `SCHEMA_V11`. Of `feat/ffo`, `report._printed_row` as it leaves
it.

**Files:**

- Modify: `plugin/skills/value-analyst/contract.toml`, `src/valor/cli.py`, `src/valor/data/printed_measures.toml`, `src/valor/interrogation.py`, `src/valor/printed.py`, `src/valor/report.py`, `src/valor/store.py`
- Test: `tests/test_parts_record.py`, `tests/test_printed_qualifiers.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `kinds.spec(kind).qualifiers`, `record_kind`.
- Produces: `Qualifier`, `qualifier_defs`, `qualifiers_es`, `add_printed_measure(..., kind=, qualifiers=)`, `PrintedMeasure.qualifiers`; `--perimeter`, `--as-of`, `--excludes`; three error codes.

- [ ] **Step 1: write the failing tests**

Create `tests/test_printed_qualifiers.py`:

```python
"""The qualifiers of a printed figure: compulsory where the catalogue or the kind says so, and printed."""

from __future__ import annotations

import pytest
from printed_support import INCOME, measure, recording

from valor import printed
from valor.report import Notes, _printed_row

GIVEN = {"value": "29.5", "scale": "millions", "page": 1}
SOLVENCY = {"qualifiers": ("perimeter", "as_of"), "optional_qualifiers": ("excludes",), "solo": True,
            "as_of_close": True}


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


def refused(record, definition, **given):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        record(definition, [INCOME], **GIVEN, **given)
    return caught.value.code, str(caught.value)


def test_a_bank_says_the_perimeter_of_every_figure(record):
    code, message = refused(record, measure(), kind="bank")
    assert (code, message) == ("printed_measure_no_qualifier", "made_up needs --perimeter group|solo")
    made = record(measure(), [INCOME], kind="bank", qualifiers={"perimeter": "group"}, **GIVEN)
    assert made.as_entry()["qualifiers"] == {"perimeter": "group"}
    assert printed.qualifiers_es({**made.as_entry(), "measure": "total_debt"}) == "perímetro del grupo"


def test_a_figure_of_the_parent_company_is_not_a_banks(record):
    code, _ = refused(record, measure(), kind="bank", qualifiers={"perimeter": "solo"})
    assert code == "perimeter_not_group"


def test_a_general_company_takes_no_perimeter(record):
    code, message = refused(record, measure(), qualifiers={"perimeter": "group"})
    assert (code, message) == ("usage", "--perimeter is not of made_up")


def test_a_record_without_qualifiers_says_nothing_of_them(record):
    assert "qualifiers" not in record(measure(), [INCOME], **GIVEN).as_entry()


def test_the_qualifiers_of_a_measure_are_kept_in_the_order_they_are_printed(record):
    made = record(measure(**SOLVENCY), [INCOME], **GIVEN,
                  qualifiers={"excludes": "  las  filiales ", "as_of": "2025-12-31", "perimeter": "solo"})
    assert list(made.as_entry()["qualifiers"].items()) == [
        ("perimeter", "solo"), ("as_of", "2025-12-31"), ("excludes", "las filiales")]
    assert printed.qualifiers_es({**made.as_entry(), "measure": "total_debt"}) == (
        "perímetro individual; a 2025-12-31; excluye: las filiales")


@pytest.mark.parametrize(("given", "code", "part"), [
    ({"perimeter": "solo"}, "printed_measure_no_qualifier", "--as-of <date>"),
    ({"perimeter": "both", "as_of": "2025-12-31"}, "usage", "one of group, solo"),
    ({"perimeter": "solo", "as_of": "31-12-2025"}, "usage", "YYYY-MM-DD"),
    ({"perimeter": "solo", "as_of": "2025-09-30"}, "printed_measure_as_of_not_close", "2025-12-31"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "x" * 201}, "usage", "200 at most"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "a\nb"}, "usage", "one line"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "  "}, "usage", "is empty")])
def test_a_qualifier_that_cannot_be_is_refused(record, given, code, part):
    found, message = refused(record, measure(**SOLVENCY), qualifiers=given)
    assert found == code and part in message, message


def test_the_table_of_a_figure_footnotes_its_qualifiers():
    entry = {"measure": "total_debt", "effect": None, "definition": None, "basis": None, "appraiser": None,
             "holders": None, "printed": [{"figure": "1", "page": 1, "scale": "millions"}],
             "qualifiers": {"perimeter": "group"}}
    cell = {"entry": entry, "value": "1000000", "mark": "P", "checks": []}
    notes = Notes()
    row = _printed_row({"currency": "EUR"}, printed.catalogue()["total_debt"], "2025", cell)(notes)
    assert row[2].endswith("[1]") and notes.items == ["perímetro del grupo"], (row, notes.items)


def test_the_command_has_an_option_for_each_qualifier():
    from valor.cli import build_parser

    args = build_parser().parse_args(["printed-measure", "X", "--perimeter", "group", "--as-of",
                                      "2025-12-31", "--excludes", "y"])
    assert (args.perimeter, args.as_of, args.excludes) == ("group", "2025-12-31", "y")
```

Modify `tests/test_parts_record.py`:

```diff
@@ -330,11 +330,15 @@ def test_a_database_at_schema_10_gets_the_two_tables_and_loses_nothing(tmp_path,
     old.close()
     monkeypatch.undo()
     new = Store(path)
-    assert new.schema_version == len(store_module.MIGRATIONS) == 11
+    assert new.schema_version == len(store_module.MIGRATIONS)
     after_rows, after_sql = _dump(new.conn)
     assert rows["company"] and rows["fact"] and rows["printed_measure"]
-    assert {n: r for n, r in after_rows.items() if n in rows} == rows
-    assert {n: s for n, s in after_sql.items() if n in sql} == sql
+    redefined = {"printed_measure"}  # V12 adds qualifiers, NULL on what was there
+    assert after_rows["printed_measure"] == [(*r, None) for r in rows["printed_measure"]]
+    assert {n: r for n, r in after_rows.items() if n in rows and n not in redefined} == {
+        n: r for n, r in rows.items() if n not in redefined}
+    assert {n: s for n, s in after_sql.items() if n in sql and n not in redefined} == {
+        n: s for n, s in sql.items() if n not in redefined}
     assert set(after_rows) - set(rows) == {"group_lender", "group_part"}
     assert after_rows["group_part"] == [] and after_rows["group_lender"] == []
     new.close()
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_parts_record.py tests/test_printed_qualifiers.py`

Expected: FAIL: unrecognised arguments `--perimeter`, `TypeError` on `kind=` and `qualifiers=`.

- [ ] **Step 3: implement**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -66,7 +66,8 @@ modules = ["owncash.py"]
 [commands.printed-measure]
 reads = ["id", "next"]
 optional_reads = ["checks"]  # only when the page and the tagged accounts disagree
-errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
+errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_no_qualifier",
+          "perimeter_not_group", "printed_measure_as_of_not_close", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
 modules = ["printed.py"]
 
 [commands.group-part]
```

Modify `src/valor/cli.py`:

```diff
@@ -100,6 +100,7 @@ from valor.printed import (
     catalogue,
     cross_checks,
     printed_measures_for,
+    qualifier_defs,
     remove_printed_measure,
     with_printed,
 )
@@ -1214,10 +1215,12 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
     (every figure and quotation is checked against the PDF), or remove one."""
     rest = args.rest
     given = {name: getattr(args, name) for name in PRINTED_OPTIONS}
+    answers = {name: value for name in qualifier_defs() if (value := getattr(args, name)) is not None}
     try:
         removing = len(rest) == 3 and rest[1] == "remove"
         if removing:
-            others = (args.pdf, args.part, args.quote, args.url, args.published, *given.values())
+            others = (args.pdf, args.part, args.quote, args.url, args.published, *given.values(),
+                      *answers.values())
             if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18) or any(
                     v is not None for v in others):
                 raise CliError("usage", PRINTED_USAGE)
@@ -1238,12 +1241,14 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
         if other is not None and detail["sources"]["primary"] != _source_of(company).value:
             currency = other.currency or currency  # the analysis reads the other source: its currency
         report: dict[str, str] = {}
+        kind = kind_in(company)
         created = add_printed_measure(
             ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
             parts=args.part or (), facts=_facts(ctx, company), today=today, reporting_currency=currency,
             basis_events=detail.get("basis_events", ()), url=url, published=published,
             own_companies=[other.company_id] if other is not None else [],
-            folder=ctx.config.docs_dir / "pdf", report=report, **given)
+            folder=ctx.config.docs_dir / "pdf", report=report,
+            kind=kinds.record_kind(kind.kind, kind.candidate), qualifiers=answers, **given)
     except PrintedMeasureError as exc:
         raise CliError(exc.code, str(exc)) from exc
     name = company.ticker or company.company_id
@@ -2583,6 +2588,8 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--effect", help="raises, lowers or absent: what the item did to the result")
     s.add_argument("--negative", action="store_const", const=True,
                    help="the figure is a loss or a net cash (only the measures that can be below zero)")
+    for qualifier in qualifier_defs().values():
+        s.add_argument(qualifier.option, help=qualifier.help)
     s.add_argument("--absent", action="store_const", const=True,
                    help="there is none in that year: --page and the --quote that shows it, and no figure "
                         "(only the measures the catalogue marks)")
```

Modify `src/valor/data/printed_measures.toml`:

```diff
@@ -4,6 +4,27 @@
 # read_by: the metric, row or sentence that reads it; scope: what the figure holds and leaves out, where it
 # could be read two ways.
 
+# The qualifiers a figure may carry, in the order they are printed. A measure says which it asks for
+# (``qualifiers``) or takes (``optional_qualifiers``); a kind of company may ask for one on all of its figures.
+[[qualifier]]
+id = "perimeter"
+help = "group or solo: the accounts the figure is of"
+kind = "choice"
+label_es = "{value}"
+choices = { group = "perímetro del grupo", solo = "perímetro individual" }
+
+[[qualifier]]
+id = "as_of"
+help = "YYYY-MM-DD: the date the figure is of"
+kind = "date"
+label_es = "a {value}"
+
+[[qualifier]]
+id = "excludes"
+help = "what the figure leaves out, in one line"
+kind = "text"
+label_es = "excluye: {value}"
+
 [[measure]]
 id = "total_debt"
 label_es = "Deuda financiera total"
```

Modify `src/valor/interrogation.py`:

```diff
@@ -58,7 +58,7 @@ from valor.judgements import MARKER, UNKNOWN, paragraph_bounds
 from valor.judgements import parse as parse_marker
 from valor.labels import label_es
 from valor.pdf import text as pdf_text
-from valor.printed import catalogue
+from valor.printed import catalogue, qualifiers_es
 from valor.references import RefError, candidates, resolve
 from valor.runfile import judgements_of, sha256_file
 from valor.sharecount import DILUTED_BASIS
@@ -240,8 +240,9 @@ def _listed(entry: dict[str, Any]) -> str:
     if entry.get("at_most"):
         figure = f"sin importe propio (no pasa de {entry['at_most']} {unit})"
     pages = ", ".join(map(str, cited_pages(entry)))
+    said = qualifiers_es(entry)
     return (f"id {entry['id']}: {entry['label_es']}, {figure}, ejercicio {entry['fiscal_year']}, "
-            f"PDF p. {pages}")
+            + (f"{said}, " if said else "") + f"PDF p. {pages}")
 
 
 def asked_about(run: dict[str, Any], kind: str, ident: int) -> dict[str, Any] | None:
```

Modify `src/valor/printed.py`:

```diff
@@ -15,7 +15,7 @@ import sqlite3
 import tomllib
 from collections.abc import Collection, Iterator, Mapping, Sequence
 from contextlib import contextmanager
-from dataclasses import asdict, dataclass, replace
+from dataclasses import asdict, dataclass, field, replace
 from datetime import date, datetime
 from decimal import Context, Decimal, localcontext
 from functools import lru_cache
@@ -26,6 +26,7 @@ from valor.calc import Grid
 from valor.calc import signed as signed  # its callers import it from here
 from valor.documents import normalise_for_match
 from valor.http import BENIGN_PARAMETERS, redact_url_secrets
+from valor.kinds import spec as kind_spec
 from valor.metrics.blocks import LEASE_LINES, tagged_debt
 from valor.model import Fact, Source
 from valor.owncash import SCALES, _pointed_at
@@ -92,6 +93,81 @@ class MeasureDef:
     place_required: bool = False  # every figure says its place, so --value is refused
     signed_parts: bool = False  # parts of opposite sign add up, each with the sign it is printed with
     absent: bool = False  # --absent: there is none in that year, with the page and the passage that show it
+    qualifiers: tuple[str, ...] = ()  # compulsory
+    optional_qualifiers: tuple[str, ...] = ()
+    choices: dict[str, dict[str, str]] = field(default_factory=dict)  # of a qualifier, in place of its own
+    solo: bool = False  # the parent company's figure is accepted: --perimeter solo
+    as_of_close: bool = False  # --as-of is the close of the fiscal year
+
+
+@dataclass(frozen=True)
+class Qualifier:
+    """What a figure has to say of itself: the option ``--<id>`` of ``valor printed-measure``."""
+
+    id: str
+    help: str
+    kind: str  # "choice" | "date" | "text"
+    label_es: str  # how it is printed, with {value}
+    choices: dict[str, str] = field(default_factory=dict)  # what is typed -> what is printed
+
+    @property
+    def option(self) -> str:
+        return f"--{self.id.replace('_', '-')}"
+
+
+@lru_cache(maxsize=1)
+def qualifier_defs() -> dict[str, Qualifier]:
+    data = tomllib.loads(CATALOGUE.read_text(encoding="utf-8"))
+    return {row["id"]: Qualifier(**row) for row in data.get("qualifier", [])}
+
+
+def qualifiers_es(entry: Mapping[str, Any]) -> str:
+    """The qualifiers of a record as they are printed; "" when it has none."""
+    given = entry.get("qualifiers") or {}
+    if not given:
+        return ""
+    definition = catalogue()[entry["measure"]]
+    said = []
+    for ident, qualifier in qualifier_defs().items():
+        if ident in given:
+            choices = definition.choices.get(ident, qualifier.choices)
+            said.append(qualifier.label_es.format(value=choices.get(given[ident], given[ident])))
+    return "; ".join(said)
+
+
+def _qualified(definition: MeasureDef, kind: str, given: Mapping[str, str]) -> dict[str, str]:
+    """The qualifiers of a record, checked, in the order of the catalogue."""
+    needed = {*definition.qualifiers, *kind_spec(kind).qualifiers}
+    if stray := sorted(given.keys() - needed - set(definition.optional_qualifiers)):
+        raise _usage(f"{qualifier_defs()[stray[0]].option} is not of {definition.id}")
+    out = {}
+    for ident, qualifier in qualifier_defs().items():
+        value = given.get(ident)
+        choices = definition.choices.get(ident, qualifier.choices)
+        if value is None:
+            if ident in needed:
+                wanted = "|".join(choices) if qualifier.kind == "choice" else f"<{qualifier.kind}>"
+                raise PrintedMeasureError("printed_measure_no_qualifier",
+                                          f"{definition.id} needs {qualifier.option} {wanted}")
+            continue
+        if qualifier.kind == "choice" and value not in choices:
+            raise _usage(f"{qualifier.option} is one of {', '.join(choices)}, not {value!r}")
+        if ident == "perimeter" and value == "solo" and not definition.solo:
+            raise PrintedMeasureError("perimeter_not_group",
+                                      f"{definition.id} is a figure of the group: the parent company's is "
+                                      "not recorded")
+        if qualifier.kind == "date":
+            try:
+                date.fromisoformat(value)
+            except ValueError:
+                raise _usage(f"{qualifier.option} is a date, YYYY-MM-DD, not {value!r}") from None
+        if qualifier.kind == "text":
+            _check_typed_text(qualifier.option, value)
+            value = " ".join(value.split())
+            if not value:
+                raise _usage(f"{qualifier.option} is empty")
+        out[ident] = value
+    return out
 
 
 @lru_cache(maxsize=1)
@@ -158,6 +234,7 @@ class PrintedMeasure:
     created_at: str
     removed_at: str | None = None
     at_most: Decimal | None = None  # in units of the currency; the value is then 0
+    qualifiers: dict[str, str] | None = None
 
     @property
     def active(self) -> bool:
@@ -174,7 +251,8 @@ class PrintedMeasure:
                 "definition_page": self.definition_page, "basis": self.basis, "appraiser": self.appraiser,
                 "holders": self.holders, "later": later, "pdf_sha256": self.pdf_sha256,
                 "pdf_path": self.pdf_path, "reason": self.reason,
-                **({} if self.at_most is None else {"at_most": format(self.at_most, "f")})}
+                **({} if self.at_most is None else {"at_most": format(self.at_most, "f")}),
+                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {})}
 
 
 CHECK_TOLERANCE = Decimal("0.005")
@@ -220,6 +298,7 @@ def with_printed(company: Company, rows: Sequence[PrintedMeasure]) -> Company:
 MIN_DEFINITION_WORDS = 5
 MAX_TYPED = {"--reason": 1000, "--appraiser": 120, "--definition": 1000, "--name": 120,
              "--adjusted-name": 120}
+MAX_QUALIFIER = 200  # a text qualifier
 TRANSLATED = {"share_count_no_folder": "printed_measure_no_folder",
               "share_count_pdf_of_another_company": "printed_measure_pdf_of_another_company",
               "share_count_document_conflict": "printed_measure_document_conflict",
@@ -253,8 +332,9 @@ def _check_typed_text(option: str, text: str | None) -> None:
         return
     if len(text.strip().splitlines()) > 1:
         raise _usage(f"{option} is one line: no line breaks")
-    if len(text) > MAX_TYPED[option]:
-        raise _usage(f"{option} has {len(text)} characters: {MAX_TYPED[option]} at most")
+    at_most = MAX_TYPED.get(option, MAX_QUALIFIER)
+    if len(text) > at_most:
+        raise _usage(f"{option} has {len(text)} characters: {at_most} at most")
 
 
 def _sign_hint(definition: MeasureDef) -> str:
@@ -409,7 +489,8 @@ def add_printed_measure(
         basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
         published: str | None = None, folder: Path | None = None, own_companies: Sequence[str] = (),
         negative: bool | None = None, report: dict[str, str] | None = None,
-        at_most: str | None = None, absent: bool | None = None) -> PrintedMeasure:
+        at_most: str | None = None, absent: bool | None = None, kind: str = "general",
+        qualifiers: Mapping[str, str] | None = None) -> PrintedMeasure:
     """Record a measure after every check; nothing is written if one fails (a refused command leaves no
     row, no document and no file)."""
     found = catalogue().get(measure)
@@ -457,6 +538,8 @@ def add_printed_measure(
             raise _usage("--at-most is of total_leases, with --page and --scale, in place of --value")
         value = at_most
 
+    said = _qualified(found, kind, qualifiers or {})
+
     # the figure and its pages
     scaled = found.unit in ("money", "shares")
     if effect == "absent":
@@ -593,6 +676,11 @@ def add_printed_measure(
             raise _usage("the parts add up to nothing: that is --effect absent")
     if found.unit == "shares" and total is not None and total <= 0:
         raise _usage("the treasury shares are not fewer than the shares issued")
+    close = Grid(list(facts), basis_events).period_end(fiscal_year)
+    if found.as_of_close and "as_of" in said and said["as_of"] != close:
+        raise PrintedMeasureError("printed_measure_as_of_not_close",
+                                  f"--as-of of {measure} is the close of fiscal {fiscal_year}, {close}")
+
     if negative and total is not None:
         total = total.copy_negate()
 
@@ -607,7 +695,8 @@ def add_printed_measure(
            None if appraiser is None else appraiser.strip(), holders,
            None if after is None else json.dumps({**asdict(after), "amount": format(after.amount, "f")},
                                                  ensure_ascii=False),
-           None if bound is None else format(bound, "f"))
+           None if bound is None else format(bound, "f"),
+           json.dumps(said, ensure_ascii=False) if said else None)
     stamp = (now or datetime.now()).isoformat(timespec="seconds")
     return _write(store, row, (reason.strip(), stamp), pdf=pdf, today=today, url=url, published=published,
                   folder=folder, companies={company_id, *own_companies}, report=report)
@@ -656,8 +745,8 @@ def _write(store: Store, row: tuple, tail: tuple[str, str], *, pdf: Path, today:
                 cur = db.execute(
                     """INSERT INTO printed_measure (company_id, measure, fiscal_year, value, effect,
                            currency, printed, quotes, definition, definition_page, basis, appraiser,
-                           holders, later, at_most, pdf_sha256, pdf_path, reason, created_at)
-                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
+                           holders, later, at_most, qualifiers, pdf_sha256, pdf_path, reason, created_at)
+                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (*row, digest, str(pdf.resolve()), *tail))
         except sqlite3.IntegrityError as exc:
             raise PrintedMeasureError("printed_measure_exists",
@@ -685,7 +774,8 @@ def _row(row: sqlite3.Row) -> PrintedMeasure:
         **data, "value": None if data["value"] is None else Decimal(data["value"]),
         "printed": tuple(Part(**p) for p in json.loads(data["printed"])),
         "quotes": tuple(json.loads(data["quotes"])), "later": later,
-        "at_most": None if data.get("at_most") is None else Decimal(data["at_most"])})
+        "at_most": None if data.get("at_most") is None else Decimal(data["at_most"]),
+        "qualifiers": None if data.get("qualifiers") is None else json.loads(data["qualifiers"])})
 
 
 def _get(store: Store, ident: int) -> PrintedMeasure:
```

Modify `src/valor/report.py`:

```diff
@@ -52,7 +52,7 @@ from valor.metrics.blocks import TOTAL_DEBT
 from valor.metrics.normalised import ADJUSTMENT_LINES
 from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS, KIND_RULE
 from valor.model import INSUFFICIENT_HISTORY, Flag, Status
-from valor.printed import MeasureDef, catalogue
+from valor.printed import MeasureDef, catalogue, qualifiers_es
 from valor.realestate import INVESTMENT_PROPERTY, Kind
 from valor.reasons import (  # noqa: F401  (re-exported)
     GAP_TEXT,
@@ -633,6 +633,8 @@ def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
     if bound := entry.get("at_most"):
         footnotes.append(AT_MOST_NOTE.format(amount=_million_text(Decimal(bound), currency)))
     footnotes += [reasons.cell_sentence(code) for code in cell["checks"]]
+    if said_of_it := qualifiers_es(entry):
+        footnotes.append(clean(said_of_it))
     block = analysis.get(REAL_ESTATE)
     if block and block["mixed"] and definition.id in NOTE_MEASURES:
         footnotes.append(SECTION_4_NOTE)
```

Modify `src/valor/store.py`:

```diff
@@ -303,8 +303,14 @@ CREATE TABLE IF NOT EXISTS group_lender (
     created_at TEXT NOT NULL);
 """
 
+# what a recorded figure says of itself (perimeter, date, what it leaves out), as JSON
+SCHEMA_V12 = """
+ALTER TABLE printed_measure ADD COLUMN qualifiers TEXT;
+"""
+
 MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7,
-                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11]
+                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11,
+                         SCHEMA_V12]
 
 
 def _code(value: str | None) -> str | None:
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_printed_qualifiers.py tests/test_printed.py tests/test_printed_cli.py tests/test_store.py tests/test_store_v9.py tests/test_interrogation_printed.py tests/test_skill_contract.py tests/test_parts_record.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-7"
file = "src/valor/printed.py"
old = 'if ident == "perimeter" and value == "solo" and not definition.solo:'
new = 'if False:'
tests = ["tests/test_printed_qualifiers.py"]
note = "a bank records the parent company's figure"

[[mutation]]
task = "fin-7"
file = "src/valor/printed.py"
old = 'needed = {*definition.qualifiers, *kind_spec(kind).qualifiers}'
new = 'needed = {*definition.qualifiers}'
tests = ["tests/test_printed_qualifiers.py"]
note = "a bank's figure needs no perimeter"
```

Run: `.venv/bin/python tools/mutate.py --task fin-7`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/cli.py src/valor/data/printed_measures.toml src/valor/interrogation.py src/valor/printed.py src/valor/report.py src/valor/store.py tests/test_parts_record.py tests/test_printed_qualifiers.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: qualifiers of printed measures, and the perimeter a bank must say"
```

## Task 8: Tangible book value, price to it, PER and payout

One set of formulas for both kinds, on `Equity` less minorities (`metrics/equity.py`). Hybrid
capital, its coupon, the shares outstanding and the dividends are records: each missing one is its own gap, never
a zero. An insurer may take the tagged dividends; a bank never does. A loss, or a profit the coupon takes whole,
gives «no aplicable» for PER and payout; tangible equity at or below zero gives no TBV ratio. The figures are not
in the catalogue until Task 9: the tests put the records in the run by hand, and nothing prints them yet. The
five new gaps are pinned in `tests/test_reasons.py`.

The intangibles are one figure, `equity.intangibles`. Some filers tag `ifrs-full:IntangibleAssetsAndGoodwill`,
alone or next to one of its two parts, so the fetch of a bank or an insurer keeps it as a sign of the balance
sheet (`detail["intangibles_total"]`, zeros kept, every close with figures); it is not a line of the chart and
`valor accounts` changes for nobody. In order:

1. The total is tagged: it is what is taken off. If the tagged parts add up to more than it, by
   more than the rounding of the three figures (`numbers.tolerance`), the gap `intangibles_conflict`.
2. No total, both lines tagged: both.
3. No total, one line tagged: that one, with a note that says the other is not tagged.
4. Nothing tagged: the gap `intangibles_not_read`.

A line in conflict or not read is never a zero. A coupon recorded with `--effect lowers` is the gap
`hybrid_coupon_negative`: it would be added to the profit. A company fetched before this task holds no total until
it is fetched again, and no company of today is a bank or an insurer.

**Assumes:** of `feat/ffo`, `hybrid_coupon` records with `effect "raises"` or `"absent"`, which `calc.signed`
reads. Of `feat/sotp`, nothing.

**Files:**

- Create: `src/valor/metrics/equity.py`
- Modify: `src/valor/analysis.py`, `src/valor/esef/pipeline.py`, `src/valor/kinds.py`, `src/valor/metrics/graham.py`, `src/valor/reasons.py`, `src/valor/stakes.py`
- Test: `tests/test_equity.py`, `tests/test_kinds.py`, `tests/test_reasons.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `Grid`, `calc.signed`, `metrics.market.Market`, `spec(kind).dividends_from_tag`, `stakes.balance_signs`.
- Produces: `valor.metrics.equity`; the gap codes, the notes and the names of «Formulas»; `KindSpec.intangibles_total`; `stakes.INTANGIBLES_TOTAL`; the detail key `intangibles_total`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_equity.py`:

```python
"""Tangible book value, PER and payout of the kinds valued on their equity, with hand-computed figures."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from esef_support import LEI, fact
from metric_support import C, facts_of
from realestate_support import entry, printed
from test_kind_cli import run
from test_realestate import END, property_company

from valor import kinds
from valor.calc import Grid
from valor.metrics import equity
from valor.metrics import market as mk
from valor.model import Flag, Status
from valor.realestate import Kind
from valor.reasons import FAMILIES
from valor.stakes import INTANGIBLES_TOTAL
from valor.store import Store

YEAR = 2025
LINES = {"total_equity": [6000], "minorities_bs": [500], "goodwill": [300], "other_intangibles": [200],
         "net_profit_attrib": [900], "net_profit": [950], "minorities_pl": [50], "dividends_paid": [-280]}
RECORDS = {"hybrid_capital": 1000, "hybrid_coupon": 100, "shares_outstanding": 800, "dividends_paid": 300,
           "share_repurchases": 100}


def grid(*, kind="bank", without=(), lines=(), records=(), total=None, effects=()):
    given = {**LINES, **dict(lines)}
    kept = {**RECORDS, **dict(records)}
    said = {"hybrid_coupon": "raises", **dict(effects)}
    entries = [entry(name, YEAR, value=value, effect="absent" if value is None else said.get(name))
               for name, value in kept.items() if name not in without]
    return Grid(facts_of({k: v for k, v in given.items() if v is not None}, years=[YEAR]),
                printed=printed(*entries), kind=Kind(kind, None, None, {}, None),
                raw=None if total is None else {str(YEAR): {INTANGIBLES_TOTAL: str(total)}})


def market(price=10, guard=None, lifted=False):
    value = mk.Val("price", D(price), Status.OFFICIAL)
    return mk.Market(value, value, value, guard, None, guard_lifted=lifted)


def test_the_five_figures_of_a_year():
    g = grid()
    assert equity.owners_equity(g, YEAR).value == D(5500)
    assert equity.tangible_equity(g, YEAR).value == D(4000)
    assert equity.tbv_per_share(g, YEAR).value == D(5)
    assert equity.price_tbv(g, YEAR, market()).value == D(2)
    assert equity.per(g, YEAR, market()).value == D(10)
    assert equity.payout(g, YEAR).value == D("0.5")
    assert "payout_dividends_only" not in equity.payout(g, YEAR).notes
    assert Flag.JUDGEMENT in equity.price_tbv(g, YEAR, market()).flags  # it rests on records


@pytest.mark.parametrize(("record", "gap", "blocked"), [
    ("hybrid_capital", "hybrid_capital_not_answered", ("tangible_equity", "tbv_per_share", "price_tbv")),
    ("hybrid_coupon", "hybrid_coupon_not_answered", ("per", "payout")),
    ("shares_outstanding", "shares_outstanding_not_answered", ("tbv_per_share", "price_tbv", "per")),
    ("dividends_paid", "dividends_paid_not_answered", ("payout",))])
def test_a_missing_record_is_a_gap_of_what_is_built_on_it(record, gap, blocked):
    g = grid(without=(record,))
    figures = {"tangible_equity": equity.tangible_equity(g, YEAR),
               "tbv_per_share": equity.tbv_per_share(g, YEAR),
               "price_tbv": equity.price_tbv(g, YEAR, market()), "per": equity.per(g, YEAR, market()),
               "payout": equity.payout(g, YEAR)}
    assert [name for name, val in figures.items() if val.value is None] == list(blocked)
    assert all(gap in figures[name].reason for name in blocked), {n: figures[n].reason for n in blocked}


def test_an_absent_record_counts_as_zero():
    assert equity.tangible_equity(grid(records={"hybrid_capital": None}), YEAR).value == D(5000)


@pytest.mark.parametrize(("gone", "expected", "note"), [
    ("goodwill", D(4300), "intangibles_without_goodwill"),
    ("other_intangibles", D(4200), "intangibles_without_other")])
def test_one_intangible_untagged_and_no_total_takes_off_the_other_and_says_so(gone, expected, note):
    g = grid(lines={gone: [C(None)]})
    found = equity.tangible_equity(g, YEAR)
    assert (found.value, said(found)) == (expected, (note,))
    assert note in equity.price_tbv(g, YEAR, market()).notes


def said(found):
    return tuple(note for note in found.notes if note != "printed_measure")


def company(owners, *, goodwill=None, other=None, total=None):
    """A grid with no minorities and no hybrid capital, the two intangible lines tagged only where given."""
    return grid(lines={"total_equity": [owners], "minorities_bs": [0], "goodwill": [C(goodwill)],
                       "other_intangibles": [C(other)]}, records={"hybrid_capital": None}, total=total)


@pytest.mark.parametrize(("given", "expected", "notes"), [
    # Revo 2025: goodwill and the total are tagged, not the rest; the total is what is taken off
    (dict(owners="263.9", goodwill="74.3", total="103.2"), D("160.7"), ()),
    # ING 2025 and 2024: the total alone
    (dict(owners="49698", total="1510"), D("48188"), ()),
    (dict(owners="50314", total="1334"), D("48980"), ()),
    # both lines, no total: made-up figures
    (dict(owners="196.5", goodwill="35", other="15"), D("146.5"), ()),
    # Línea Directa 2025, thousands: the rest of the intangibles alone, chosen to give 0.322 a share
    (dict(owners="404455", other="54366"), D("350089"), ("intangibles_without_goodwill",))])
def test_the_tangible_equity_of_the_four_ways_a_filing_tags_its_intangibles(given, expected, notes):
    found = equity.tangible_equity(company(**given), YEAR)
    assert (found.value, said(found)) == (expected, notes)


def test_parts_above_their_total_are_a_conflict_and_nothing_is_taken_off():
    found = equity.tangible_equity(company("263.9", goodwill="74.3", other="40", total="103.2"), YEAR)
    assert found.value is None and "(intangibles_conflict)" in found.reason


def test_parts_above_their_total_by_rounding_alone_are_no_conflict():
    found = equity.tangible_equity(
        company("263900000", goodwill="74300000", other="29000000", total="103200000"), YEAR)
    assert found.value == D("160700000")


def test_an_intangible_in_conflict_is_no_zero():
    conflicted = C(None, status=Status.CONFLICT, reason="conflicting_values")
    g = grid(lines={"goodwill": [conflicted], "other_intangibles": [C(200)]})
    assert equity.tangible_equity(g, YEAR).value is None
    assert equity.tangible_equity(grid(lines={"goodwill": [conflicted]}, total=500), YEAR).value == D(4000)


def test_a_coupon_with_the_opposite_effect_is_never_added_to_the_profit():
    g = grid(effects={"hybrid_coupon": "lowers"})
    for found in (equity.owners_profit_after_coupon(g, YEAR), equity.per(g, YEAR, market()),
                  equity.payout(g, YEAR)):
        assert found.value is None and "hybrid_coupon_negative" in found.reason


def test_neither_intangible_tagged_is_a_gap():
    g = grid(lines={"goodwill": [C(None)], "other_intangibles": [C(None)]})
    found = equity.tangible_equity(g, YEAR)
    assert found.value is None and "(intangibles_not_read)" in found.reason


def test_no_tangible_equity_gives_no_price_to_it():
    g = grid(records={"hybrid_capital": 6000})
    assert equity.tbv_per_share(g, YEAR).value == D("-1.25")
    found = equity.price_tbv(g, YEAR, market())
    assert (found.value, found.reason) == (None, "denominator<=0:tangible_equity")


def test_a_loss_year_has_no_per_and_no_payout():
    g = grid(records={"hybrid_coupon": 900})  # the coupon takes the whole profit
    for found in (equity.per(g, YEAR, market()), equity.payout(g, YEAR)):
        assert (found.value, found.reason) == (None, "denominator<=0:owners_profit_after_coupon")


def test_a_split_guard_refuses_both_figures_set_against_the_price():
    g = grid()
    for found in (equity.per(g, YEAR, market(guard="x")), equity.price_tbv(g, YEAR, market(guard="x"))):
        assert (found.value, found.reason) == (None, "per_share_refused:x")
    assert "split_check_by_official_count" in equity.per(g, YEAR, market(lifted=True)).notes


def test_without_a_tagged_owners_profit_it_is_the_profit_less_the_minorities():
    g = grid(lines={"net_profit_attrib": None})
    assert equity.owners_profit(g, YEAR).value == D(900)
    assert equity.owners_profit_after_coupon(g, YEAR).value == D(800)


def test_the_payout_without_a_repurchase_record_says_it_is_of_dividends_only():
    found = equity.payout(grid(without=("share_repurchases",)), YEAR)
    assert found.value == D("0.375") and found.notes[-1] == "payout_dividends_only"


def test_a_year_with_nothing_paid_is_a_payout_of_zero():
    found = equity.payout(grid(records={"dividends_paid": 0, "share_repurchases": None}), YEAR)
    assert (found.value, found.reason) == (D(0), None)


def test_an_insurer_without_the_record_takes_the_tagged_dividends_and_a_bank_does_not():
    assert equity.dividends(grid(kind="insurer", without=("dividends_paid",)), YEAR).value == D(280)
    assert equity.dividends(grid(without=("dividends_paid",)), YEAR).value is None
    assert equity.dividends(grid(kind="insurer"), YEAR).value == D(300)  # the record wins


def test_every_gap_of_the_module_has_its_words():
    heads = {family.prefix for family in FAMILIES}
    codes = [equity.HYBRID_CAPITAL_GAP, equity.HYBRID_COUPON_GAP, equity.SHARES_GAP, equity.DIVIDENDS_GAP,
             equity.INTANGIBLES_GAP, equity.ONLY_DIVIDENDS, equity.CONFLICT_GAP, equity.NEGATIVE_COUPON_GAP,
             *equity.ONE_LINE.values()]
    assert set(codes) <= heads


def test_the_total_of_the_intangibles_is_kept_for_a_financial_company_alone(capsys, tmp_path, monkeypatch):
    total = fact(INTANGIBLES_TOTAL, 103_200_000, END)
    property_company(tmp_path, owned=5, inventories=0, extra=[total])

    def kept():
        store = Store(tmp_path / "valor.sqlite")
        try:
            return store.company(f"lei:{LEI}").detail
        finally:
            store.close()

    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert "intangibles_total" not in kept()  # a general company keeps what it kept before
    monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")  # as a candidate records
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert kept()["intangibles_total"] == {"2025": {INTANGIBLES_TOTAL: "103200000"}}
    assert equity.grid_raw(kept()) == kept()["intangibles_total"]
```

Modify `tests/test_kinds.py`:

```diff
@@ -47,6 +47,7 @@ def test_the_two_financial_kinds_are_candidates_with_their_own_refusal_and_are_n
     assert kinds.spec("bank").qualifiers == ("perimeter",) and not kinds.spec("insurer").qualifiers
     assert all(kinds.spec(k).takes_perimeter for k in kinds.FINANCIAL)
     assert not kinds.spec("bank").dividends_from_tag and kinds.spec("insurer").dividends_from_tag
+    assert [k for k, entry in kinds.SPECS.items() if entry.intangibles_total] == list(kinds.FINANCIAL)
 
 
 def test_a_candidate_records_as_the_kind_it_waits_for():
```

Modify `tests/test_reasons.py`:

```diff
@@ -427,6 +427,29 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'part_rest_not_small': (
         'el resto del grupo pesa demasiado para dar un descuento'
     ),
+    'hybrid_capital_not_answered': (
+        'falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay'
+    ),
+    'hybrid_coupon_not_answered': (
+        'falta anotar el cupón de los híbridos cargado al patrimonio, o que no lo hay'
+    ),
+    'shares_outstanding_not_answered': (
+        'faltan las acciones en circulación al cierre (emitidas menos autocartera)'
+    ),
+    'dividends_paid_not_answered': (
+        'faltan los dividendos pagados a los accionistas en el año'
+    ),
+    'intangibles_not_read': (
+        'no se ha leído ni el fondo de comercio ni el resto del intangible: '
+        'no se toman como cero'
+    ),
+    'intangibles_conflict': (
+        'el fondo de comercio y el resto del intangible etiquetados suman más que el total del intangible: '
+        'no se resta ninguno'
+    ),
+    'hybrid_coupon_negative': (
+        'el cupón de los híbridos está anotado con signo contrario: no se suma al beneficio'
+    ),
 }
 
 def test_the_family_sentence_of_every_family_with_a_cell_of_its_own_is_pinned():
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_equity.py tests/test_kinds.py tests/test_reasons.py`

Expected: FAIL at collection, `ImportError: cannot import name 'equity' from 'valor.metrics'`.

- [ ] **Step 3: implement**

Create `src/valor/metrics/equity.py`:

```python
"""Tangible book value and what is returned to the shareholders, for the kinds that are valued on their equity
(spec of banks, D and «Shared with insurers»). One formula each, the same for a bank and for an insurer; a
general company is asked for none of them.

Every figure no tag gives comes from ``valor printed-measure``: without its record it is a gap, never a zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.metrics import blocks
from valor.metrics import market as mk
from valor.model import NOT_TAGGED, Status
from valor.numbers import tolerance
from valor.stakes import INTANGIBLES_TOTAL

HYBRID_CAPITAL_GAP = "hybrid_capital_not_answered"
HYBRID_COUPON_GAP = "hybrid_coupon_not_answered"
SHARES_GAP = "shares_outstanding_not_answered"
DIVIDENDS_GAP = "dividends_paid_not_answered"
INTANGIBLES_GAP = "intangibles_not_read"
CONFLICT_GAP = "intangibles_conflict"
NEGATIVE_COUPON_GAP = "hybrid_coupon_negative"
# notes: one of the two lines is not tagged and no total is, so only the other is taken off
ONE_LINE = {"goodwill": "intangibles_without_goodwill", "other_intangibles": "intangibles_without_other"}
ONLY_DIVIDENDS = "payout_dividends_only"  # a note: no share repurchase is recorded


def owners_equity(g: Grid, y: int) -> Val:
    """Total equity less the minorities. Never ``equity_attrib``, which not every filer tags as the whole of
    the owners' part."""
    return calc(f"owners_equity@{y}", lambda total, minorities: total - minorities, g.v("total_equity", y),
                g.opt("minorities_bs", y))


def grid_raw(detail: Mapping[str, Any] | None) -> dict[str, dict[str, str]]:
    """The raw signs a ``Grid`` is given from the detail of a company: those of its property and the tagged
    total of its intangibles."""
    out: dict[str, dict[str, str]] = {}
    for key in ("real_estate", "intangibles_total"):
        for year, figures in (detail or {}).get(key, {}).items():
            out.setdefault(year, {}).update(figures)
    return out


def intangibles(g: Grid, y: int) -> Val:
    """Goodwill and the other intangibles at the close, as one figure. The tagged total of both stands for
    them; without it, the two lines, or the one that is tagged, with a note. Nothing tagged, a line in
    conflict or a line not read is a gap, never a zero."""
    name = f"intangibles@{y}"
    lines = {line: g.v(line, y) for line in ONE_LINE}
    total = g.raw.get(y, {}).get(INTANGIBLES_TOTAL)
    if total is not None:
        whole = Decimal(total)
        parts = sum((found.value for found in lines.values() if found.value is not None), Decimal(0))
        if parts - whole > 3 * tolerance(parts, whole):  # each of the three figures was rounded on its own
            return missing(name, CONFLICT_GAP)
        return Val(name, whole, Status.OFFICIAL)
    untagged = [line for line, found in lines.items() if found.reason == NOT_TAGGED]
    if len(untagged) == len(lines):
        return missing(name, INTANGIBLES_GAP)
    return calc(name, lambda *found: sum(found, Decimal(0)),
                *(found for line, found in lines.items() if line not in untagged),
                notes=[ONE_LINE[line] for line in untagged])


def tangible_equity(g: Grid, y: int) -> Val:
    """The owners' equity less the perpetual instruments booked inside it, goodwill and the other intangibles
    (``intangibles``)."""
    return calc(f"tangible_equity@{y}", lambda owners, hybrid, taken: owners - hybrid - taken,
                owners_equity(g, y), blocks.recorded(g, "hybrid_capital", y, HYBRID_CAPITAL_GAP),
                intangibles(g, y))


def _shares(g: Grid, y: int) -> Val:
    return blocks.recorded(g, "shares_outstanding", y, SHARES_GAP)


def tbv_per_share(g: Grid, y: int) -> Val:
    return calc(f"tbv_per_share@{y}", lambda equity, shares: div(equity, shares, "shares_outstanding"),
                tangible_equity(g, y), _shares(g, y))


def price_tbv(g: Grid, y: int, m: mk.Market) -> Val:
    name = f"price_tbv@{y}"
    if m.guard:
        return missing(name, f"per_share_refused:{m.guard}")
    value = calc(name, lambda price, book: div(price, book, "tangible_equity"), m.price, tbv_per_share(g, y))
    return mk.judged_by_official_count(value, m)


def owners_profit(g: Grid, y: int) -> Val:
    """The profit of the owners of the parent: the tag, or the profit less the minorities' part."""
    tagged = g.v("net_profit_attrib", y)
    if tagged.reason != NOT_TAGGED:
        return tagged
    return calc(f"net_profit_attrib@{y}", lambda profit, minorities: profit - minorities,
                g.v("net_profit", y), g.opt("minorities_pl", y))


def owners_profit_after_coupon(g: Grid, y: int) -> Val:
    """Less the coupon of the perpetual instruments, which the accounts charge to equity and not to the profit
    (``hybrid_coupon``, recorded as ``--effect raises`` like for the FFO)."""
    name = f"owners_profit_after_coupon@{y}"
    coupon = blocks.recorded(g, "hybrid_coupon", y, HYBRID_COUPON_GAP)
    if coupon.value is not None and coupon.value < 0:  # ``--effect lowers``: a coupon is never added
        return missing(name, NEGATIVE_COUPON_GAP)
    return calc(name, lambda profit, paid: profit - paid, owners_profit(g, y), coupon)


def _positive(profit: Decimal) -> Decimal:
    if profit <= 0:  # a loss year gives «no aplicable»
        raise NotMeaningful("denominator<=0:owners_profit_after_coupon")
    return profit


def per(g: Grid, y: int, m: mk.Market) -> Val:
    """Price over the profit after the coupon per share outstanding at the close of the year."""
    name = f"per@{y}"
    if m.guard:
        return missing(name, f"per_share_refused:{m.guard}")
    value = calc(name, lambda price, profit, shares: price * shares / _positive(profit), m.price,
                 owners_profit_after_coupon(g, y), _shares(g, y))
    return mk.judged_by_official_count(value, m)


def dividends(g: Grid, y: int) -> Val:
    """The cash dividends to the owners' shares: the record, or for an insurer without one the tag."""
    if g.recorded("dividends_paid", y) is None and g.spec.dividends_from_tag:
        return calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.v("dividends_paid", y))
    return blocks.recorded(g, "dividends_paid", y, DIVIDENDS_GAP)


def payout(g: Grid, y: int) -> Val:
    """Dividends and share repurchases over the profit after the coupon. With no repurchase recorded it is of
    the dividends only, and says so."""
    bought = ([] if g.recorded("share_repurchases", y) is None
              else [blocks.recorded(g, "share_repurchases", y, "")])

    def ratio(paid: Decimal, profit: Decimal, *repurchased: Decimal) -> Decimal:
        return (paid + sum(repurchased, Decimal(0))) / _positive(profit)

    value = calc(f"payout@{y}", ratio, dividends(g, y), owners_profit_after_coupon(g, y), *bought)
    if bought or value.value is None:
        return value
    return replace(value, notes=(*value.notes, ONLY_DIVIDENDS))
```

Modify `src/valor/analysis.py`:

```diff
@@ -16,7 +16,7 @@ from typing import Any
 from valor import discontinued
 from valor.calc import Grid, Val, missing
 from valor.fx import FxBook
-from valor.metrics import blocks, capex, contrast, growth, ratios, real_estate, returns
+from valor.metrics import blocks, capex, contrast, equity, growth, ratios, real_estate, returns
 from valor.metrics import market as mk
 from valor.metrics import normalised as figures
 from valor.metrics.windows import WINDOW_MIN, mean_meaningful, normalised
@@ -223,7 +223,7 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
              standard=company.accounting_standard,
              possible_adjustments=(company.detail or {}).get("possible_adjustments"),
              kind=kind_in(company), printed=(company.detail or {}).get("printed_measures"),
-             raw=(company.detail or {}).get("real_estate"))
+             raw=equity.grid_raw(company.detail))
     stored = g.years  # the windows, means, counts and stability look at all of them
     if not stored:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -314,6 +314,11 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
     # A general company with nothing to say keeps the detail it had before there were kinds.
     said = not kinds.spec(kind.kind).plain or kind.candidate is not None or kind.set_by_hand is not None
     signs = kinds.keeps_property_signs(kind.kind, kind.candidate)
+    # a bank and an insurer are valued on their tangible equity, at every close that has figures
+    intangibles = (stakes.balance_signs(raw, result.currency,
+                                        {date.fromisoformat(f.period_end) for f in facts},
+                                        (stakes.INTANGIBLES_TOTAL,), zeros=True)
+                   if kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).intangibles_total else {})
     if moved is not None:
         # a candidate of ``also`` alone leaves the kind taken: only the second business is open
         open_now = "kind" in (kind.candidate or {})
@@ -356,6 +361,7 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
                 else realestate.raw_signs(raw, result.currency)} if signs else {}),
             **({"balance_signs": held}
                if (held := stakes.balance_signs(raw, result.currency, window)) else {}),
+            **({"intangibles_total": intangibles} if intangibles else {}),
         }))
     store.replace_facts(company_id, Source.ESEF_XBRL, facts)
     store.replace_gaps(company_id, gaps)
```

Modify `src/valor/kinds.py`:

```diff
@@ -87,6 +87,7 @@ class KindSpec:
     pending_code: str | None = None  # the error of a candidate that has not answered everything
     takes_perimeter: bool = False  # the ``perimeter`` reading of ``valor basis-reading``
     dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing
+    intangibles_total: bool = False  # the fetch keeps the tagged total of its intangibles
 
 
 SPECS: dict[str, KindSpec] = {s.id: s for s in (
@@ -99,9 +100,10 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
              judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
     KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
-             pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False),
+             pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
+             intangibles_total=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
-             pending_code="insurer_check_pending", takes_perimeter=True),
+             pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True),
 )}
 
 
```

Modify `src/valor/metrics/graham.py`:

```diff
@@ -19,7 +19,7 @@ from typing import Any
 from valor.analysis import AnalysisError
 from valor.calc import Grid, Val, calc, div, missing
 from valor.fx import FxBook
-from valor.metrics import eur
+from valor.metrics import equity, eur
 from valor.metrics import market as mk
 from valor.metrics.blocks import (
     TOTAL_DEBT,
@@ -226,7 +226,7 @@ def price_book(g: Grid, last: int, m: mk.Market, per3: Val) -> dict[str, Any]:
 def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBook, *,
            today: date, min_revenue_eur: Decimal = MIN_REVENUE_EUR) -> dict[str, Any]:
     g = Grid(facts, (company.detail or {}).get("basis_events", ()), kind=kind_in(company),
-             printed=(company.detail or {}).get("printed_measures"))
+             printed=(company.detail or {}).get("printed_measures"), raw=equity.grid_raw(company.detail))
     if not g.years:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
     last = g.years[-1]
```

Modify `src/valor/reasons.py`:

```diff
@@ -365,6 +365,30 @@ FAMILIES: tuple[Family, ...] = (
     _gap("item_not_in_operating_result", "la partida no está en el resultado operativo: no se ha copiado su "
          "importe"),
     _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
+    # ---- tangible book value and payout (metrics/equity.py)
+    _gap("hybrid_capital_not_answered",
+         "falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay",
+         "falta anotar el capital híbrido"),
+    _gap("hybrid_coupon_not_answered",
+         "falta anotar el cupón de los híbridos cargado al patrimonio, o que no lo hay",
+         "falta anotar el cupón de los híbridos"),
+    _gap("shares_outstanding_not_answered",
+         "faltan las acciones en circulación al cierre (emitidas menos autocartera)",
+         "faltan las acciones en circulación"),
+    _gap("dividends_paid_not_answered", "faltan los dividendos pagados a los accionistas en el año",
+         "faltan los dividendos pagados"),
+    _gap("intangibles_not_read",
+         "no se ha leído ni el fondo de comercio ni el resto del intangible: no se toman como cero",
+         "no se ha leído el intangible"),
+    _gap("intangibles_conflict", "el fondo de comercio y el resto del intangible etiquetados suman más que "
+         "el total del intangible: no se resta ninguno", "las cifras del intangible no casan"),
+    _note("intangibles_without_goodwill",
+          "el fondo de comercio no está etiquetado: solo se resta el resto del intangible"),
+    _note("intangibles_without_other",
+          "el resto del intangible no está etiquetado: solo se resta el fondo de comercio"),
+    _gap("hybrid_coupon_negative", "el cupón de los híbridos está anotado con signo contrario: no se suma "
+         "al beneficio", "el cupón anotado es negativo"),
+    _note("payout_dividends_only", "solo dividendos: no hay recompra de acciones anotada"),
     _gap("nav_measures_differ:", "el valor neto total y el valor por acción no son la misma medida (otra "
          "base, otro tasador o con minoritarios): sin ella no se sabe con cuántas acciones se calculó"),
     _gap("minority_property_not_recorded", "los socios minoritarios tienen más del 5 % del patrimonio (o no "
@@ -468,6 +492,11 @@ JUDGEMENT_TEXT: tuple[tuple[str, str], ...] = tuple(
 
 # The Spanish name of a figure the engine derives (the lines of the chart are in ``labels_es``).
 DERIVED_NAMES_ES = {
+    "intangibles": "Fondo de comercio e intangible",
+    "owners_equity": "Patrimonio de los propietarios", "tangible_equity": "Patrimonio tangible",
+    "tbv_per_share": "Valor contable tangible por acción", "price_tbv": "Precio / valor contable tangible",
+    "owners_profit_after_coupon": "Beneficio de la dominante menos el cupón",
+    "shares_outstanding": "Acciones en circulación",
     "accruals": "Devengos", "adjusted_ev": "VE ajustado", "capex": "Capex",
     "capex_floor": "Suelo del capex", "capex_revenue": "Capex / ventas",
     "capital_employed": "Capital empleado", "cash_conversion": "Conversión en caja",
```

Modify `src/valor/stakes.py`:

```diff
@@ -58,6 +58,11 @@ def financial_line(signs: Mapping[str, str]) -> Decimal | None:
     return at_fair_value if held else None
 
 
+# Goodwill and the other intangibles together, as some banks and insurers tag them: what a tangible equity
+# takes off (``metrics/equity.py``). A sign of the balance sheet, not a line of the chart.
+INTANGIBLES_TOTAL = "ifrs-full:IntangibleAssetsAndGoodwill"
+
+
 def financial_ceiling(signs: Mapping[str, str]) -> Decimal | None:
     """The most the tagged financial assets leave room for; ``None`` when no tag says. A part is refused
     only when it surely does not fit, so unlike ``financial_line`` it is generous: the larger of the two
@@ -105,16 +110,18 @@ def pdf_evidence(balance: Mapping[int, Mapping[str, Decimal]]) -> dict | None:
     return {"fiscal_year": latest, "stakes": str(held.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))}
 
 
-def balance_signs(facts: Iterable[RawFact], currency: str,
-                  closes: Collection[date]) -> dict[str, dict[str, str]]:
-    """Fiscal year -> {concept: value} of ``BALANCE_SIGNS`` at ``closes``, the closing days of the reports
-    read, zeros left out; the latest close of the year wins, and at the same date the newest report."""
+def balance_signs(facts: Iterable[RawFact], currency: str, closes: Collection[date],
+                  concepts: Collection[str] = BALANCE_SIGNS, *, zeros: bool = False
+                  ) -> dict[str, dict[str, str]]:
+    """Fiscal year -> {concept: value} of ``concepts`` at ``closes``, the closing days of the reports read,
+    zeros left out unless asked for; the latest close of the year wins, and at the same date the newest
+    report."""
     figures: dict[tuple[str, str], Decimal] = {}
     for f in sorted(facts, key=lambda f: (f.end, f.filed)):
-        if f.concept in BALANCE_SIGNS and f.unit == currency and f.start is None and f.end in closes:
+        if f.concept in concepts and f.unit == currency and f.start is None and f.end in closes:
             figures[str(fiscal_year_label(f.end)), f.concept] = f.value
     out: dict[str, dict[str, str]] = {}
     for (year, concept), value in sorted(figures.items()):
-        if value != 0:
+        if value != 0 or zeros:
             out.setdefault(year, {})[concept] = str(value)
     return out
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_equity.py tests/test_reasons.py tests/test_calc.py tests/test_kinds.py tests/test_analysis.py tests/test_graham.py tests/test_esef_pipeline.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'return missing(name, INTANGIBLES_GAP)'
new = 'pass'
tests = ["tests/test_equity.py"]
note = "untagged intangibles count as none"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'if profit <= 0:'
new = 'if profit < 0:'
tests = ["tests/test_equity.py"]
note = "a year with no profit left has a PER"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'and g.spec.dividends_from_tag:'
new = ':'
tests = ["tests/test_equity.py"]
note = "a bank takes the tagged dividends"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'if sum((found.value for found in lines.values() if found.value is not None), Decimal(0)) > whole:'
new = 'if False:'
tests = ["tests/test_equity.py"]
note = "parts above their total are taken as read"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'return Val(name, whole, Status.OFFICIAL)'
new = 'pass'
tests = ["tests/test_equity.py"]
note = "the tagged total is not what is taken off"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'notes=[ONE_LINE[line] for line in untagged]'
new = 'notes=[]'
tests = ["tests/test_equity.py"]
note = "an untagged intangible is a silent zero"

[[mutation]]
task = "fin-8"
file = "src/valor/metrics/equity.py"
old = 'if coupon.value is not None and coupon.value < 0:'
new = 'if False:'
tests = ["tests/test_equity.py"]
note = "a negative coupon is added to the profit"

[[mutation]]
task = "fin-8"
file = "src/valor/esef/pipeline.py"
old = 'if kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).intangibles_total else {})'
new = 'if False else {})'
tests = ["tests/test_equity.py"]
note = "the total of the intangibles is not kept"
```

Run: `.venv/bin/python tools/mutate.py --task fin-8`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/analysis.py src/valor/esef/pipeline.py src/valor/kinds.py src/valor/metrics/equity.py src/valor/metrics/graham.py src/valor/reasons.py src/valor/stakes.py tests/test_equity.py tests/test_kinds.py tests/test_reasons.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: tangible book value, price to it, PER and payout"
```

## Task 9: The six shared figures

`insurance_liabilities`, `hybrid_capital`, `shares_outstanding`, `dividends_paid` and
`share_repurchases` enter the catalogue, and `hybrid_coupon`, which the FFO already has, gets the groups of the
two kinds and `--absent`. The wording of each is the spec's table. A measure says its group for a general
company in `group` and for a kind in `groups`; `printed.group_of` answers, and `cli.py` asks it. Recorded
dividends that differ from the tagged ones are accepted with a note, and `printed.py` joins the modules that
name a chart line.

The wording is the spec's table whole: the coupon paid in the year on every issue, also when the principal is
booked as a liability; an instrument in liabilities is `--absent` as capital; of a mixed buy-back programme only
the part for the two ends that count. The guide says that the coupon is recorded with `--effect raises`.

**Assumes:** of `feat/sotp` and `feat/ffo` together, 34 measures before this task, of which `hybrid_coupon` is
one (`group = "result"`, with an effect). The count of the test becomes 39. A property company may record all
six: none is read for it.

**Files:**

- Modify: `plugin/skills/value-analyst/contract.toml`, `plugin/skills/value-analyst/references/printed-measures.md`, `src/valor/cli.py`, `src/valor/data/printed_measures.toml`, `src/valor/printed.py`, `src/valor/reasons.py`
- Test: `tests/test_chart_closure.py`, `tests/test_printed.py`, `tests/test_printed_shared.py`, `tests/test_skill_real_estate.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: Tasks 5 to 8.
- Produces: the six measures; `MeasureDef.groups`, `printed.group_of`; `[vocabulary] financials`; note `dividends_paid_differ_from_tag`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_printed_shared.py`:

```python
"""The six figures banks and insurers share: how each is recorded and grouped."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of
from pdf_support import NOTE, Page, make_pdf

from valor import printed
from valor.calc import Grid
from valor.store import Company, Store

SHARED = ["insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding", "dividends_paid",
          "share_repurchases"]
ISSUED = "Acciones emitidas al cierre 901.549 miles"
HELD = "Acciones en autocartera al cierre (2.310) miles"
PAID = "Dividendos pagados a las acciones ordinarias 300 millones"
NONE = "No hay recompras de acciones en el ejercicio 2025"


@pytest.mark.parametrize(("kind", "groups"), [
    ("bank", ["check_result"] * 6),
    ("insurer", ["underwriting", "capital", "capital", "capital", "capital", "capital"]),
    ("general", ["value", "value", "result", "value", "result", "result"])])
def test_each_shared_figure_is_asked_in_the_group_of_the_kind(kind, groups):
    assert [printed.group_of(printed.catalogue()[m], kind) for m in SHARED] == groups


def test_the_units_and_what_each_accepts():
    found = {m: printed.catalogue()[m] for m in SHARED}
    assert [d.unit for d in found.values()] == ["money", "money", "money", "shares", "money", "money"]
    assert [m for m, d in found.items() if d.absent] == [
        "insurance_liabilities", "hybrid_capital", "hybrid_coupon", "share_repurchases"]
    assert found["shares_outstanding"].places == ("treasury",) and found["dividends_paid"].zero
    assert found["hybrid_coupon"].effect and not found["share_repurchases"].effect


@pytest.fixture
def add(tmp_path):
    rows = tuple((line, None, None) for line in (ISSUED, HELD, PAID, NONE))
    pdf = make_pdf(tmp_path / "informe.pdf", [Page(title="Cifras", years=None, note=NOTE, rows=rows)])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))
    facts = facts_of({"dividends_paid": [-280_000_000]}, years=[2025])

    def run(measure, *quotes, **given):
        return printed.add_printed_measure(
            store, company_id="lei:X", measure=measure, fiscal_year=2025, pdf=pdf, quotes=quotes,
            reason="read on the page", facts=facts, today=date(2026, 12, 27), reporting_currency="EUR",
            kind="insurer", **given)

    run.facts = facts
    yield run
    store.close()


def test_the_shares_outstanding_are_those_issued_less_the_treasury_ones(add):
    made = add("shares_outstanding", ISSUED, HELD,
               parts=["901549@1:thousands", "2310@1:thousands/treasury"])
    assert made.value == Decimal(899_239_000)


def test_dividends_that_differ_from_the_tag_are_said(add):
    made = add("dividends_paid", PAID, value="300", scale="millions", page=1)
    g = Grid(add.facts)
    assert printed.cross_checks(made.as_entry(), g) == ["dividends_paid_differ_from_tag"]
    assert printed.cross_checks({**made.as_entry(), "value": "281000000"}, g) == []


def test_no_repurchase_is_recorded_as_absent(add):
    made = add("share_repurchases", NONE, absent=True, page=1)
    assert (made.value, made.effect) == (None, "absent")
```

Modify `tests/test_chart_closure.py`:

```diff
@@ -170,9 +170,11 @@ READERS = ("analysis.py", "compare.py", "latest.py", "report.py", "discontinued.
 # sheet, to ask at the import whether the company is a holding: no figure of the report comes from it.
 # parts.py names the lines that can or cannot hold a part of a group, only to refuse a recorded part larger
 # than them: it computes no metric.
+# printed.py (banks, phase 1) compares recorded dividends with the tagged line, only to note that they
+# differ.
 SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py",
               "capexzero.py", "pdf/assemble.py", "pdf/labels.py", "sharecount.py", "keyfigures.py",
-              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py")
+              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "printed.py")
 
 # Reads that name no line id: each entry says where, and the lines it reads.
 DYNAMIC = {
```

Modify `tests/test_printed.py`:

```diff
@@ -136,9 +136,13 @@ GROUPS = {
                "epra_earnings", "shareholder_distributions", "rent_result", "development_result",
                "development_one_off_sales", "development_margin", "impairments", "financial_value_change",
                "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon",
-               "trading_margin", "trading_sales", "trading_cost", "company_ffo"],
+               "trading_margin", "trading_sales", "trading_cost", "company_ffo", "dividends_paid",
+               "share_repurchases"],
     "value": ["nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy",
-              "development_inventory", "order_book"]}
+              "development_inventory", "order_book", "insurance_liabilities", "hybrid_capital",
+              "shares_outstanding"]}
+# read by the check that accepts a bank or an insurer, which the plan of each kind writes
+READ_LATER = {"insurance_liabilities"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
@@ -150,27 +154,27 @@ EFFECTS = {"fair_value_change", "jv_result_in_operating_result", "disposal_and_b
 FRACTIONS = {"average_debt_cost", "ltv", "occupancy", "development_margin", "net_initial_yield"}
 
 
-def test_the_catalogue_is_the_34_measures_of_the_specs():
+def test_the_catalogue_is_the_39_measures_of_the_specs():
     found = catalogue()
-    assert len(found) == 34 and list(found) == [m for group in GROUPS.values() for m in group]
+    assert len(found) == 39 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
     for group, ids in GROUPS.items():
         assert [m for m, d in found.items() if d.group == group] == ids
     assert {m for m, d in found.items() if d.needs_definition} == DEFINED
     assert {m for m, d in found.items() if d.effect} == EFFECTS
     assert {m for m, d in found.items() if d.unit == "fraction"} == FRACTIONS
-    assert {m for m, d in found.items() if d.unit == "shares"} == {"diluted_shares"}
+    assert {m for m, d in found.items() if d.unit == "shares"} == {"diluted_shares", "shares_outstanding"}
     assert {m for m, d in found.items() if d.unit == "per_share"} == {"nav_per_share"}
     assert all(d.unit == "money" for m, d in found.items()
-               if m not in FRACTIONS | {"diluted_shares", "nav_per_share"})
+               if m not in FRACTIONS | {"diluted_shares", "shares_outstanding", "nav_per_share"})
     assert all(d.id == m and d.label_es and d.read_by for m, d in found.items())
 
 
 def test_every_measure_of_the_catalogue_is_read_by_the_code():
     src = Path(printed.__file__).parent
     readers = [src / "metrics" / "real_estate.py", src / "metrics" / "blocks.py", src / "metrics" / "ffo.py",
-               src / "report.py", src / "keyfigures.py"]
+               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py"]
     code = "".join(p.read_text(encoding="utf-8") for p in readers if p.is_file())
-    assert [m for m in catalogue() if f'"{m}"' not in code] == []
+    assert [m for m in catalogue() if m not in READ_LATER and f'"{m}"' not in code] == []
 
 
 # ---- one figure --------------------------------------------------------------------------------------
```

Modify `tests/test_skill_real_estate.py`:

```diff
@@ -267,9 +267,10 @@ def test_step_one_no_longer_refuses_a_property_company():
 
 
 def test_the_words_of_the_property_group_of_the_vocabulary_are_the_engines():
-    words = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))["vocabulary"]["real_estate"]
+    vocabulary = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))["vocabulary"]
+    words = vocabulary["real_estate"]
     source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))
-    assert set(catalogue()) <= set(words)
+    assert set(catalogue()) <= set(words) | set(vocabulary["financials"])
     missing = [w for w in words if w not in catalogue() and not w.startswith("kind.") and w not in source]
     assert not missing, missing
 
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_chart_closure.py tests/test_printed.py tests/test_printed_shared.py tests/test_skill_real_estate.py`

Expected: FAIL: `KeyError: 'insurance_liabilities'` and `'financials'`, no `group_of`, 34 measures where the test counts 39.

- [ ] **Step 3: implement**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -282,5 +282,8 @@ fcf = ["leases_inside_debt", "simple_vs_total_capex", "lease_principal_not_tagge
 # block and why one of them is a gap, the effect of an item and the cross-checks of a recorded figure.
 real_estate = ["kind.kind", "kind.also", "kind.candidate", "property_owner", "developer", "holding", "total_debt", "total_leases", "company_net_debt", "debt_due_3y", "average_debt_cost", "ltv", "jv_net_debt_share", "fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains", "epra_earnings", "shareholder_distributions", "rent_result", "development_result", "development_one_off_sales", "development_margin", "impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon", "trading_margin", "trading_sales", "trading_cost", "company_ffo", "nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy", "development_inventory", "order_book", "property_operating_result", "operating_yield", "result_on_property", "net_debt_operating_result", "interest_cover_property", "debt_due_3y_share", "fair_value_share", "payout_epra", "diluted_shares_growth", "distributions", "shares_diluted", "rent_yield", "debt_cost", "development_return", "mixed_company", "absent", "lowers", "total_debt_below_tags", "total_leases_differ_from_tags", "tag_sign_differs", "tag_amount_differs"]
 
+# the measures and the check that banks and insurers share
+financials = ["insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding", "dividends_paid", "share_repurchases", "dividends_paid_differ_from_tag", "treasury", "absent"]
+
 # Added by Task 15: words of the auditors, the judge and the guides (a round of the record, the run file).
 interrogation = ["auditors.model", "change", "reason", "verdict", "seen", "falls", "group", "asked", "listed", "at_most"]
```

Modify `plugin/skills/value-analyst/references/printed-measures.md`:

```diff
@@ -160,6 +160,27 @@ that it adds is `--effect lowers`.
    `--reason` and in the note.
 5. **Not printed** is not estimated from other figures: it goes in «Lo que no sé».
 
+## Shared by banks and insurers
+
+A bank and an insurer are not analysed yet. Their shared measures are already in the catalogue:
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
 ## Using one
 
 - The note names it as the company's: «valor neto de los activos según la empresa», with its definition at the first mention.
```

Modify `src/valor/cli.py`:

```diff
@@ -99,6 +99,7 @@ from valor.printed import (
     add_printed_measure,
     catalogue,
     cross_checks,
+    group_of,
     printed_measures_for,
     qualifier_defs,
     remove_printed_measure,
@@ -1727,11 +1728,11 @@ def _kind_judgement(kind: Kind) -> list[dict[str, Any]]:
     return [{"id": 1, "kind": kind.kind, "also": kind.also, **kind.set_by_hand, "evidence": kind.evidence}]
 
 
-def _measure_judgement(record: PrintedMeasure) -> dict[str, Any]:
+def _measure_judgement(record: PrintedMeasure, kind: str) -> dict[str, Any]:
     """A record as the auditors read it in the run: with the group it is asked by, what it is called and,
     where the name could be read two ways, what it holds."""
     definition = catalogue()[record.measure]
-    return {**record.as_entry(), "group": definition.group, "label_es": definition.label_es,
+    return {**record.as_entry(), "group": group_of(definition, kind), "label_es": definition.label_es,
             "unit": definition.unit, **({"scope": definition.scope} if definition.scope else {})}
 
 
@@ -1784,6 +1785,7 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     records = printed_measures_for(ctx.store, company.company_id, include_removed=True)
     # any company but a property one can quote its debt and its leases alone
     every = kinds.spec(kind.kind).all_records
+    record_kind = kinds.record_kind(kind.kind, kind.candidate)
     printed = [r for r in records if r.active and (every or r.measure in GENERAL_MEASURES)]
     documents = _with_count_pdfs(document_entries(_documents(ctx, company)), [*counts, *owns, *printed])
     made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
@@ -1813,9 +1815,9 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
                             "share_counts": [c.as_entry() for c in counts],
                             "own_cash": [o.as_entry() for o in owns],
                             "company_kind": _kind_judgement(kind),
-                            "printed_measures": [_measure_judgement(r) for r in printed]},
+                            "printed_measures": [_measure_judgement(r, record_kind) for r in printed]},
                 kind=kind.as_dict() if not kinds.spec(kind.kind).plain or kind.set_by_hand else None,
-                removed_measures=[_measure_judgement(r)
+                removed_measures=[_measure_judgement(r, record_kind)
                                   for r in records if r not in printed],
                 removed_share_counts=[
                     {"id": c.id, "cross_check": c.reference}
```

Modify `src/valor/data/printed_measures.toml`:

```diff
@@ -233,10 +233,12 @@ id = "hybrid_coupon"
 label_es = "Cupón de los híbridos contabilizado en el patrimonio"
 unit = "money"
 group = "result"
+groups = { bank = "check_result", insurer = "capital" }
 needs_definition = false
 effect = true
-read_by = "metric ffo"
-scope = "the coupon of hybrids booked in equity, never one already charged to the profit"
+absent = true
+read_by = "metric ffo, metric per and payout"
+scope = "paid in the year on perpetual instruments and charged to equity, never to profit: every issue added, as the page charges it; it counts also when the principal is a liability"
 
 [[measure]]
 id = "trading_margin"
@@ -352,3 +354,64 @@ group = "value"
 needs_definition = true
 effect = false
 read_by = "section 4 of a mixed company"
+
+# Shared by banks and insurers. ``group`` is what any other kind reads; ``groups`` says it kind by kind.
+[[measure]]
+id = "insurance_liabilities"
+label_es = "Pasivos por contratos de seguro emitidos"
+unit = "money"
+group = "value"
+groups = { bank = "check_result", insurer = "underwriting" }
+needs_definition = false
+effect = false
+absent = true
+read_by = "the check of a bank and of an insurer"
+scope = "on the balance sheet; investment contracts without insurance risk are out"
+
+[[measure]]
+id = "hybrid_capital"
+label_es = "Capital híbrido dentro del patrimonio"
+unit = "money"
+group = "value"
+groups = { bank = "check_result", insurer = "capital" }
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric tangible_equity"
+scope = "principal at the close of the perpetual instruments booked inside equity, every issue added; one booked as a liability does not count: there is none here"
+
+[[measure]]
+id = "shares_outstanding"
+label_es = "Acciones en circulación al cierre"
+unit = "shares"
+group = "value"
+groups = { bank = "check_result", insurer = "capital" }
+needs_definition = false
+effect = false
+places = ["treasury"]
+read_by = "metric tbv_per_share"
+scope = "issued less treasury shares at the close (the latter as <N>@<page>/treasury); never the average"
+
+[[measure]]
+id = "dividends_paid"
+label_es = "Dividendos pagados en efectivo a las acciones ordinarias"
+unit = "money"
+group = "result"
+groups = { bank = "check_result", insurer = "capital" }
+needs_definition = false
+effect = false
+zero = true
+read_by = "metric payout"
+scope = "paid in the year to the owners' ordinary shares: no coupon of hybrids, no minorities' part"
+
+[[measure]]
+id = "share_repurchases"
+label_es = "Recompra de acciones para reducir capital o retribuir"
+unit = "money"
+group = "result"
+groups = { bank = "check_result", insurer = "capital" }
+needs_definition = false
+effect = false
+absent = true
+read_by = "metric payout"
+scope = "paid in the year under a programme to reduce capital or return cash; not for staff, a liquidity contract or trading; of a mixed programme, only what was paid for those two ends, if the split is printed"
```

Modify `src/valor/printed.py`:

```diff
@@ -98,6 +98,7 @@ class MeasureDef:
     choices: dict[str, dict[str, str]] = field(default_factory=dict)  # of a qualifier, in place of its own
     solo: bool = False  # the parent company's figure is accepted: --perimeter solo
     as_of_close: bool = False  # --as-of is the close of the fiscal year
+    groups: dict[str, str] = field(default_factory=dict)  # the group of a kind of company, in place of group
 
 
 @dataclass(frozen=True)
@@ -121,6 +122,14 @@ def qualifier_defs() -> dict[str, Qualifier]:
     return {row["id"]: Qualifier(**row) for row in data.get("qualifier", [])}
 
 
+def group_of(definition: MeasureDef, kind: str) -> str:
+    """The group a measure is asked in for a company of ``kind``: one of that kind's groups (the last one for
+    a measure that says none of them)."""
+    own = [group for group, _ in kind_spec(kind).groups]
+    group = definition.groups.get(kind, definition.group)
+    return group if group in own else own[-1]
+
+
 def qualifiers_es(entry: Mapping[str, Any]) -> str:
     """The qualifiers of a record as they are printed; "" when it has none."""
     given = entry.get("qualifiers") or {}
@@ -278,6 +287,9 @@ def cross_checks(entry: Mapping[str, Any], g: Grid) -> list[str]:
             found.append("tag_sign_differs")
         if abs(abs(value) - abs(tag)) > abs(tag) * CHECK_TOLERANCE:
             found.append("tag_amount_differs")
+    if entry["measure"] == "dividends_paid" and (paid := g.v("dividends_paid", year).value) is not None:
+        if abs(signed(entry) + paid) > abs(paid) * CHECK_TOLERANCE:  # the tag is negative: cash out
+            found.append("dividends_paid_differ_from_tag")
     return found
 
 
```

Modify `src/valor/reasons.py`:

```diff
@@ -444,6 +444,9 @@ FAMILIES: tuple[Family, ...] = (
           shown=False),
     _note("ffo_no_trading", "existencias a cero al cierre del año anterior y ninguna distinta de cero "
           "etiquetada al cierre de este: no se pide el margen de edificios vendidos", shown=False),
+    _note("dividends_paid_differ_from_tag",
+          "los dividendos anotados difieren de los etiquetados, que pueden llevar el cupón de los híbridos o "
+          "la parte de los minoritarios"),
     _note("total_debt_below_tags",
           "la deuda total copiada del informe es menor que la que etiqueta el informe", shown=False),
     _note("tag_sign_differs", "las cuentas en formato electrónico traen esta cifra con el signo contrario; "
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_printed_shared.py tests/test_printed.py tests/test_skill_real_estate.py tests/test_skill_contract.py tests/test_equity.py tests/test_reasons.py tests/test_chart_closure.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-9"
file = "src/valor/printed.py"
old = 'return group if group in own else own[-1]'
new = 'return definition.group'
tests = ["tests/test_printed_shared.py"]
note = "a bank is asked by the groups of a general company"

[[mutation]]
task = "fin-9"
file = "src/valor/printed.py"
old = 'if abs(signed(entry) + paid) > abs(paid) * CHECK_TOLERANCE:'
new = 'if False:'
tests = ["tests/test_printed_shared.py"]
note = "dividends that differ from the tag are not said"
```

Run: `.venv/bin/python tools/mutate.py --task fin-9`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml plugin/skills/value-analyst/references/printed-measures.md src/valor/cli.py src/valor/data/printed_measures.toml src/valor/printed.py src/valor/reasons.py tests/test_chart_closure.py tests/test_printed.py tests/test_printed_shared.py tests/test_skill_real_estate.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the figures banks and insurers share"
```

## Task 10: The auditors ask by the groups of each kind

Section 11 asks the printed measures one group at a time. The groups come from the kind of the
run (`debt, result, value` for general and property companies, three of their own for a bank and for an insurer),
and the id of each question stays the place of its group in that list. A run file of today reads as before.

**Assumes:** of `feat/ffo`, nothing: its measures are in the groups they had. Of `feat/sotp`, its questions of
the parts do not use `GROUPS`; if a later task of it did, use `groups_of(run)` there.

**Files:**

- Modify: `src/valor/interrogation.py`
- Test: `tests/test_interrogation_groups.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `spec(kind).groups`, `printed.group_of` (the record already carries its group).
- Produces: `interrogation.groups_of(run)`; `SHOWN_GROUP` of every group of `kinds.SPECS`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_interrogation_groups.py`:

```python
"""The groups the printed measures are asked by are those of the kind of the company."""

from __future__ import annotations

import pytest

from valor.interrogation import SHOWN_GROUP, _about, asked_about, groups_of, mandatory_items


def record(ident, group):
    return {"id": ident, "group": group, "label_es": "Una cifra", "unit": "money", "currency": "EUR",
            "value": "1000", "fiscal_year": 2025, "printed": [{"figure": "1", "page": 3, "scale": "units"}],
            "quotes": [], "definition": None, "definition_page": None, "later": None}


def run_of(kind, *groups):
    run = {"judgements": {"printed_measures": [record(n, g) for n, g in enumerate(groups, start=1)]}}
    return run if kind is None else {**run, "kind": {"kind": kind}}


@pytest.mark.parametrize(("kind", "groups", "shown"), [
    (None, ("debt", "result", "value"), ("deuda", "resultado", "valor")),
    ("developer", ("debt", "result", "value"), ("deuda", "resultado", "valor")),
    ("bank", ("check_result", "credit", "capital_funding"),
     ("resultado", "crédito", "capital y financiación")),
    ("insurer", ("underwriting", "reserves", "capital"), ("suscripción", "reservas", "capital"))])
def test_the_question_of_a_group_is_its_place_in_the_list_of_the_kind(kind, groups, shown):
    run = run_of(kind, groups[2], groups[0])
    assert groups_of(run) == groups
    assert mandatory_items(run) == [("printed_measures", 1), ("printed_measures", 3)]
    assert asked_about(run, "printed_measures", 3)["asked"] == [1]
    assert asked_about(run, "printed_measures", 2) is None
    assert [SHOWN_GROUP[g] for g in groups] == list(shown)
    said = _about({"kind": "printed_measures", "id": 3}, run)
    assert said.endswith(shown[2]), said
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_interrogation_groups.py`

Expected: FAIL at collection, `ImportError: cannot import name 'groups_of' from 'valor.interrogation'`.

- [ ] **Step 3: implement**

Modify `src/valor/interrogation.py`:

```diff
@@ -56,6 +56,8 @@ from typing import Any
 from valor.citations import Source, sources_of, verify
 from valor.judgements import MARKER, UNKNOWN, paragraph_bounds
 from valor.judgements import parse as parse_marker
+from valor.kinds import SPECS
+from valor.kinds import spec as kind_spec
 from valor.labels import label_es
 from valor.pdf import text as pdf_text
 from valor.printed import catalogue, qualifiers_es
@@ -79,9 +81,8 @@ VERDICTS = ("respaldada", "no_respaldada", "disputada")
 MANDATORY_KINDS = {"override": "overrides", "basis_reading": "basis_readings",
                    "share_count": "share_counts", "own_cash": "own_cash", "company_kind": "company_kind",
                    "printed_measures": "printed_measures"}
-# The printed measures are asked by group, not one by one: the id of the question is the group's place here,
-# so that removing a figure never moves a turn.
-GROUPS = ("debt", "result", "value")
+# The printed measures are asked by group, not one by one: the id of the question is the group's place in the
+# list of the kind of company (``valor.kinds``), so that removing a figure never moves a turn.
 # A question of these two holds what it asked (``mandatory.asked``, written by the engine when the auditor
 # saves its return): a record or a kind not in it was asked of nobody, and needs a question of its own.
 FROZEN = ("company_kind", "printed_measures")
@@ -223,13 +224,18 @@ def squash(text: str) -> str:
     return " ".join(text.split()).casefold()
 
 
+def groups_of(run: dict[str, Any]) -> tuple[str, ...]:
+    """The groups the printed measures of this run are asked by: those of the kind of its company."""
+    return tuple(group for group, _ in kind_spec((run.get("kind") or {}).get("kind")).groups)
+
+
 def mandatory_items(run: dict[str, Any]) -> list[tuple[str, int]]:
     """The judgements of the run that each need their question, in the order they are dealt to the
     auditors: the overrides, the readings, the share counts, the own cash and the kind of company, each by id,
     then the groups that hold a printed measure."""
-    found = judgements_of(run)
+    found, groups = judgements_of(run), groups_of(run)
     return [(kind, ident) for kind, key in MANDATORY_KINDS.items() for ident in sorted(
-        {GROUPS.index(item["group"]) + 1 for item in found[key]} if kind == "printed_measures"
+        {groups.index(item["group"]) + 1 for item in found[key]} if kind == "printed_measures"
         else (item["id"] for item in found[key]))]
 
 
@@ -252,12 +258,13 @@ def asked_about(run: dict[str, Any], kind: str, ident: int) -> dict[str, Any] |
     found = judgements_of(run)[MANDATORY_KINDS[kind]]
     if kind == "company_kind":
         return {"asked": _pair(found[0])} if found and ident == 1 else None
-    records = _of_group(found, ident)
+    records = _of_group(found, ident, groups_of(run))
     return {"asked": [e["id"] for e in records], "listed": [_listed(e) for e in records]} if records else None
 
 
-def _of_group(records: list[dict[str, Any]], ident: int) -> list[dict[str, Any]]:
-    return sorted((e for e in records if GROUPS.index(e["group"]) + 1 == ident), key=lambda e: e["id"])
+def _of_group(records: list[dict[str, Any]], ident: int,
+              groups: tuple[str, ...]) -> list[dict[str, Any]]:
+    return sorted((e for e in records if groups.index(e["group"]) + 1 == ident), key=lambda e: e["id"])
 
 
 def _pair(entry: dict[str, Any]) -> dict[str, Any]:
@@ -403,7 +410,8 @@ def _not_asked(run: dict[str, Any], item: tuple[str, int], questions: list[dict[
     after the panel."""
     kind, ident = item
     found = judgements_of(run)[MANDATORY_KINDS[kind]]
-    now = _pair(found[0]) if kind == "company_kind" else [e["id"] for e in _of_group(found, ident)]
+    now = (_pair(found[0]) if kind == "company_kind"
+           else [e["id"] for e in _of_group(found, ident, groups_of(run))])
     way = (f"make a copy with `valor audit-copy ... --follow-up`, give auditor {auditor} the mandatory "
            f"question {kind} {ident}, collect its return, add the question to the record and answer it")
     if kind == "company_kind":
@@ -826,7 +834,7 @@ ABOUT = {"override": ("{line_of}", "{from} a {to}"),
          "basis_reading": ("{event_name}", "desde el ejercicio {first_fiscal_year}"),
          "share_count": ("a fecha {as_of}",), "own_cash": ("ejercicio {fiscal_year}",)}
 SHOWN_EVENT = {"asc606": "ASC 606", "ifrs15": "NIIF 15", "ifrs9": "NIIF 9"}
-SHOWN_GROUP = {"debt": "deuda", "result": "resultado", "value": "valor"}
+SHOWN_GROUP = {group: shown for spec in SPECS.values() for group, shown in spec.groups}
 REMOVE_COMMAND = {"override": "valor override remove", "basis_reading": "valor basis-reading remove",
                   "share_count": "valor share-count remove", "own_cash": "valor own-cash <company> remove",
                   "company_kind": "valor fetch <company> --kind auto",
@@ -949,7 +957,7 @@ def _about(item: dict[str, Any], run: dict[str, Any]) -> str:
     kind, ident = item["kind"], item["id"]
     words = [SHOWN_KIND[kind]]
     if kind == "printed_measures":  # its id is a group, not a record
-        words.append(SHOWN_GROUP[GROUPS[ident - 1]])
+        words.append(SHOWN_GROUP[groups_of(run)[ident - 1]])
     elif kind in ABOUT:
         entry = dict(next((e for e in judgements_of(run)[MANDATORY_KINDS[kind]] if e.get("id") == ident), {}))
         if entry.get("event") in SHOWN_EVENT:
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_interrogation_groups.py tests/test_interrogation_record.py tests/test_interrogation_printed.py tests/test_interrogation_real_estate.py tests/test_interrogation_answers.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-10"
file = "src/valor/interrogation.py"
old = 'return tuple(group for group, _ in kind_spec((run.get("kind") or {}).get("kind")).groups)'
new = 'return tuple(group for group, _ in kind_spec(None).groups)'
tests = ["tests/test_interrogation_groups.py"]
note = "every run is asked by the groups of a general company"
```

Run: `.venv/bin/python tools/mutate.py --task fin-10`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/interrogation.py tests/test_interrogation_groups.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: the printed measures are asked by the groups of each kind"
```

## Task 11: The table of accounting breaks

`valor/breaks.py` lists, by kind, each standard with the first comparable year, the year of
adoption and the lines it moves. `Grid` adds them to its events once a stored year is reported on the new basis
(ruling 7): no growth crosses one, and a mean whose two balances straddle it is the gap `first_year_of_standard`.
An event of perimeter may mark every total (`every_total`) and keeps the per-share lines; with
`across_perimeter=True` its mean is kept and flagged.

`breaks.py` joins the modules that name a chart line, and the two new gaps are pinned.

A line name nothing produces yet is listed in `breaks.PLANNED`, and a test says each other name exists.

**Assumes:** of `feat/sotp` and `feat/ffo`, that `Grid` takes `kind=` as they leave it. `latest.py` and
`compare.py` build a `Grid` without a kind: the kind plans pass it (see «What opening a kind takes»).

**Files:**

- Create: `src/valor/breaks.py`
- Modify: `src/valor/calc.py`, `src/valor/reasons.py`
- Test: `tests/test_breaks.py`, `tests/test_chart_closure.py`, `tests/test_reasons.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `Grid.spec`.
- Produces: `valor.breaks`; `Grid(..., conditions=)`, `Grid.average(..., across_perimeter=)`; gaps `accounting_break_<id>` and `first_year_of_standard`.

- [ ] **Step 1: write the failing tests**

Create `tests/test_breaks.py`:

```python
"""Changes of standard and of perimeter: where a series of a bank or an insurer is cut."""

from __future__ import annotations

from decimal import Decimal

import pytest
from metric_support import facts_of

from valor import breaks
from valor.calc import Grid
from valor.chart import load_chart
from valor.model import Flag
from valor.printed import catalogue
from valor.realestate import Kind

PERIMETER = {"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}
EQUITY = ["equity_attrib"]


def grid(kind, events=(), **more):
    facts = facts_of({"equity_attrib": [100, 200, 300, 400]}, years=[2021, 2022, 2023, 2024])
    return Grid(facts, events, kind=Kind(kind, None, None, {}, None), **more)


def mean(g, year, **more):
    return g.average(f"m@{year}", year, lambda y: g.v("equity_attrib", y), EQUITY, **more)


def ids(events):
    return [e["id"] for e in events]


def test_every_line_of_a_break_is_known():
    # ``insurance_liabilities`` is a shared figure: its own task brings it into the catalogue, before or after
    known = set(load_chart().ids()) | set(catalogue()) | {"insurance_liabilities"}
    named = {line for table in breaks.BREAKS.values() for b in table for line in b.lines}
    assert named - known - breaks.PLANNED == set()
    assert breaks.PLANNED <= named and not breaks.PLANNED & known


@pytest.mark.parametrize(("kind", "latest", "expected"), [
    ("general", 2027, []), ("property_owner", 2027, []), ("developer", 2027, []),
    ("bank", 2024, ["ifrs9"]),
    ("bank", 2026, ["ifrs9", "crr3"]),
    ("bank", 2027, ["ifrs9", "crr3", "ifrs18"]),
    ("insurer", 2022, []),
    ("insurer", 2025, ["ifrs17"]),
    ("insurer", 2027, ["ifrs17", "ifrs18", "solvency2_review"])])
def test_a_break_applies_once_a_report_is_on_the_new_basis(kind, latest, expected):
    assert ids(breaks.events_for(kind, latest)) == expected


def test_ifrs17_moves_a_bank_only_with_an_insurer_inside():
    assert "ifrs17" not in ids(breaks.events_for("bank", 2025))
    assert "ifrs17" in ids(breaks.events_for("bank", 2025, ("insurer_inside",)))
    assert "ifrs17" in ids(grid("bank", conditions=("insurer_inside",)).events)


def test_no_mean_or_growth_crosses_a_change_of_standard():
    g = grid("insurer")
    assert g.crossed(2021, 2022, EQUITY) == "accounting_break_ifrs17:2022"
    assert g.crossed(2022, 2024, EQUITY) is None
    assert g.crossed(2021, 2024, ["cash"]) is None
    assert (mean(g, 2022).value, mean(g, 2022).reason) == (None, "first_year_of_standard:2022")
    assert mean(g, 2023).value == Decimal(250)
    assert mean(g, 2022, across_perimeter=True).value is None


@pytest.mark.parametrize("kind", ["general", "property_owner", "developer"])
def test_the_other_kinds_have_no_break(kind):
    g = grid(kind)
    assert g.events == [] and mean(g, 2022).value == Decimal(150)


def test_a_change_of_perimeter_cuts_every_total_and_no_figure_per_share():
    g = grid("bank", [PERIMETER])
    assert g.crossed(2023, 2024, EQUITY) == "accounting_break_perimeter:2024"
    assert g.crossed(2023, 2024, ["eps_diluted"]) is None
    assert g.crossed(2022, 2023, EQUITY) is None
    assert (mean(g, 2024).value, mean(g, 2024).reason) == (None, "accounting_break_perimeter:2024")
    kept = mean(g, 2024, across_perimeter=True)
    assert kept.value == Decimal(350) and Flag.BASIS_BREAK in kept.flags
    assert "basis_break:perimeter@2024" in kept.notes


def test_a_change_of_standard_wins_over_the_kept_mean_of_a_change_of_perimeter():
    both = grid("insurer", [{**PERIMETER, "first_fiscal_year": 2022}])
    found = mean(both, 2022, across_perimeter=True)
    assert (found.value, found.reason) == (None, "first_year_of_standard:2022")
    assert both.crossed(2021, 2022, ["eps_diluted"]) == "accounting_break_ifrs17:2022"
```

Modify `tests/test_chart_closure.py`:

```diff
@@ -172,9 +172,10 @@ READERS = ("analysis.py", "compare.py", "latest.py", "report.py", "discontinued.
 # than them: it computes no metric.
 # printed.py (banks, phase 1) compares recorded dividends with the tagged line, only to note that they
 # differ.
+# breaks.py names the lines each accounting standard moves, only to cut a series there.
 SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py",
               "capexzero.py", "pdf/assemble.py", "pdf/labels.py", "sharecount.py", "keyfigures.py",
-              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "printed.py")
+              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "printed.py", "breaks.py")
 
 # Reads that name no line id: each entry says where, and the lines it reads.
 DYNAMIC = {
```

Modify `tests/test_reasons.py`:

```diff
@@ -450,6 +450,12 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'hybrid_coupon_negative': (
         'el cupón de los híbridos está anotado con signo contrario: no se suma al beneficio'
     ),
+    'accounting_break_': (
+        'a caballo de un cambio de norma contable o de perímetro: no se compara'
+    ),
+    'first_year_of_standard': (
+        'primer año de una norma contable nueva: no hay saldo de apertura comparable'
+    ),
 }
 
 def test_the_family_sentence_of_every_family_with_a_cell_of_its_own_is_pinned():
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_breaks.py tests/test_chart_closure.py tests/test_reasons.py`

Expected: FAIL at collection, `ImportError: cannot import name 'breaks' from 'valor'`.

- [ ] **Step 3: implement**

Create `src/valor/breaks.py`:

```python
"""The changes that leave two years of a series on two bases, by kind of company (spec of banks, G, and of
insurers, F): no mean, growth or percentile is computed across one.

A change of the accounts cuts the lines it moves. A ``perimeter`` event (a merger, a purchase, a sale: a
reading a person records) cuts every total and no figure per share. A general or a property company has none
here: its changes are those of ``basis`` and ``readings``, which flag and do not cut.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

from valor.kinds import BANK, INSURER

PERIMETER = "perimeter"
# what a merger or a sale does not cut: a figure per share, and a number of shares
PER_SHARE_LINES = frozenset({"eps_basic", "eps_diluted", "dps", "shares_basic", "shares_diluted",
                             "shares_issued", "treasury_shares", "shares_outstanding", "tbv_per_share",
                             "book_per_share"})


@dataclass(frozen=True)
class Break:
    id: str
    first_fiscal_year: int  # the first year on the new basis, comparable with the later ones
    adopted_year: int  # the first annual report on it: before that the stored series is all on the old one
    lines: tuple[str, ...]
    condition: str | None = None  # a fact about the company without which it does not move


_IFRS17_INSURER = (
    "insurance_revenue", "insurance_service_expenses", "insurance_service_result", "reinsurance_result",
    "insurance_liabilities", "insurance_assets", "reinsurance_assets", "reinsurance_liabilities", "float",
    "combined_ratio", "loss_ratio", "expense_ratio", "past_claims_estimate", "underwriting_margin", "revenue",
    "net_profit", "net_profit_attrib", "eps_diluted", "equity_attrib", "total_equity", "roe", "float_cost",
    "investment_yield")

BREAKS: dict[str, tuple[Break, ...]] = {
    BANK: (
        Break("ifrs9", 2018, 2018, ("loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio",
                                    "coverage_printed", "cost_of_risk")),
        Break("ifrs17", 2022, 2023, ("gross_income", "operating_costs", "efficiency", "equity_attrib",
                                     "total_equity"), condition="insurer_inside"),
        Break("crr3", 2025, 2025, ("risk_weighted_assets", "cet1_ratio_printed", "cet1_ratio", "rwa_density",
                                   "cet1_headroom")),
        Break("ifrs18", 2026, 2027, ("net_interest_income", "gross_income", "operating_costs",
                                     "efficiency")),
    ),
    INSURER: (
        Break("ifrs17", 2022, 2023, _IFRS17_INSURER),
        Break("ifrs18", 2026, 2027, ("investment_result", "insurance_finance_result", "investment_yield")),
        Break("solvency2_review", 2027, 2027, ("solvency_ratio", "solvency_ratio_unadjusted",
                                               "solvency_requirement", "own_funds")),
    ),
}
# Names above that are neither a chart line nor a printed measure: the name of a metric, or a figure that the
# plan of a kind adds (that plan takes it out of here when it enters the chart or the catalogue).
PLANNED = frozenset({
    "loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio", "coverage_printed", "cost_of_risk",
    "gross_income", "operating_costs", "efficiency", "risk_weighted_assets", "cet1_ratio_printed",
    "cet1_ratio", "rwa_density", "cet1_headroom", "net_interest_income", "insurance_revenue",
    "insurance_service_expenses", "insurance_service_result", "reinsurance_result", "insurance_assets",
    "reinsurance_assets", "reinsurance_liabilities", "float", "combined_ratio", "loss_ratio",
    "expense_ratio", "past_claims_estimate", "underwriting_margin", "roe", "float_cost", "investment_yield",
    "investment_result", "insurance_finance_result", "solvency_ratio", "solvency_ratio_unadjusted",
    "solvency_requirement", "own_funds"})


def events_for(kind: str, latest_year: int, conditions: Collection[str] = ()) -> list[dict[str, Any]]:
    """The changes of ``kind`` as basis events that cut, once a stored year is reported on the new basis."""
    return [{"id": b.id, "first_fiscal_year": b.first_fiscal_year, "lines": list(b.lines), "cut": True}
            for b in BREAKS.get(kind, ())
            if latest_year >= b.adopted_year and (b.condition is None or b.condition in conditions)]
```

Modify `src/valor/calc.py`:

```diff
@@ -10,11 +10,12 @@ asks for (``Grid.opt``), and it carries a note.
 
 from __future__ import annotations
 
-from collections.abc import Callable, Iterable, Mapping, Sequence
+from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
 from dataclasses import dataclass, field
 from decimal import Decimal
 from typing import TYPE_CHECKING, Any
 
+from valor.breaks import PER_SHARE_LINES, PERIMETER, events_for
 from valor.chart import Chart, load_chart
 from valor.kinds import KindSpec
 from valor.kinds import spec as kind_spec
@@ -205,7 +206,7 @@ class Grid:
                  chart: Chart | None = None, *, standard: str | None = None,
                  possible_adjustments: Mapping[str, Sequence[Mapping[str, str]]] | None = None,
                  kind: Kind | None = None, printed: Printed | None = None,
-                 raw: Mapping[str, Mapping[str, str]] | None = None):
+                 raw: Mapping[str, Mapping[str, str]] | None = None, conditions: Collection[str] = ()):
         annual = [f for f in facts if Flag.INTERIM not in f.flags]
         self._facts: dict[tuple[str, int], Fact] = {}
         for f in annual:
@@ -236,6 +237,8 @@ class Grid:
         self.years: list[int] = sorted(covered)  # the years with a report
         self.first_year: int | None = self.years[0] if self.years else None
         self.events = [dict(e) for e in basis_events]
+        if self.years and kind is not None:  # ``conditions``: what of the company a change needs to move it
+            self.events += events_for(kind.kind, self.years[-1], conditions)
         self._ends: dict[int, str] = {}
         self._starts: dict[int, str] = {}
         for f in annual:  # a year displaced by a label collision has no figure, hence no date
@@ -323,22 +326,38 @@ class Grid:
 
     def crossed(self, start: int, end: int, lines: Sequence[str]) -> str | None:
         """``restated_basis:<year>`` when a change that restated ``lines`` leaves the figure of ``start`` as
-        it was published and that of ``end`` restated: no mean or growth is computed between the two."""
+        it was published and that of ``end`` restated, and ``accounting_break_<id>:<year>`` when a change of
+        ``valor.breaks`` does: no mean or growth is computed between the two."""
         for e in self.events:
             if (e["id"] == RESTATED_BASIS and start < e["first_fiscal_year"] <= end
                     and set(lines) & set(e["lines"])):
                 return f"{RESTATED_BASIS}:{e['first_fiscal_year']}"
+        if cuts := self._cuts(start, end, lines):
+            return f"accounting_break_{cuts[0]['id']}:{cuts[0]['first_fiscal_year']}"
         return None
 
+    def _cuts(self, start: int, end: int, lines: Sequence[str]) -> list[dict[str, Any]]:
+        """The events that leave the figures of ``start`` and ``end`` on two bases."""
+        touched = set(lines)
+        return [e for e in self.events
+                if e.get("cut") and start < e["first_fiscal_year"] <= end
+                and (touched & set(e["lines"]) or (e.get("every_total") and touched - PER_SHARE_LINES))]
+
     def average(self, name: str, year: int, series: Callable[[int], Val],
-                lines: Sequence[str]) -> Val:
+                lines: Sequence[str], *, across_perimeter: bool = False) -> Val:
         """Mean of the closing balances of ``year - 1`` and ``year``. Flagged ``basis_break``
         when an accounting-basis event that touches ``lines`` starts in ``year``: the opening
-        balance is then on the old basis. Across a restated basis there is no mean: a gap."""
-        if reason := self.crossed(year - 1, year, lines):
+        balance is then on the old basis. Across a restated basis or a change that cuts there is no mean: a
+        gap. ``across_perimeter`` keeps the mean over a change of perimeter, flagged: the return on equity of
+        an insurer alone."""
+        cuts = self._cuts(year - 1, year, lines)
+        if any(e["id"] != PERIMETER for e in cuts):
+            return missing(name, f"first_year_of_standard:{year}")
+        reason = self.crossed(year - 1, year, lines)
+        if reason and not (across_perimeter and reason.startswith(f"accounting_break_{PERIMETER}:")):
             return missing(name, reason)
         crossed = [e for e in self.events
-                   if e["first_fiscal_year"] == year and set(lines) & set(e["lines"])]
+                   if e["first_fiscal_year"] == year and (set(lines) & set(e["lines"]) or e in cuts)]
         return calc(name, lambda a, b: (a + b) / 2, series(year - 1), series(year),
                     flags=[Flag.BASIS_BREAK] if crossed else (),
                     notes=[f"basis_break:{e['id']}@{year}" for e in crossed])
```

Modify `src/valor/reasons.py`:

```diff
@@ -299,6 +299,10 @@ FAMILIES: tuple[Family, ...] = (
     _note("approximation:", "aproximación: EBIT menos los intereses de arrendamientos"),
     _note("left_out:", "un año no significativo queda fuera de la media"),
     _note("basis_break:", "media a caballo de un cambio de base contable"),
+    _gap("accounting_break_", "a caballo de un cambio de norma contable o de perímetro: no se compara",
+         "a caballo de un cambio de norma o de perímetro"),
+    _gap("first_year_of_standard", "primer año de una norma contable nueva: no hay saldo de apertura "
+         "comparable", "primer año de la norma"),
     _gap("restated_basis", "a caballo de un cambio de criterio contable: la cifra anterior está como se "
          "publicó y la posterior, reexpresada"),
     _gap("paid_tagged_as_receipt", "el informe la etiqueta como dinero cobrado, no pagado: no se toma y no "
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_breaks.py tests/test_calc.py tests/test_analysis.py tests/test_graham.py tests/test_reasons.py tests/test_report_baseline.py tests/test_chart_closure.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-11"
file = "src/valor/breaks.py"
old = 'if latest_year >= b.adopted_year and'
new = 'if latest_year >= b.first_fiscal_year and'
tests = ["tests/test_breaks.py"]
note = "a series all on the old standard is cut before the first new report"

[[mutation]]
task = "fin-11"
file = "src/valor/calc.py"
old = 'if any(e["id"] != PERIMETER for e in cuts):'
new = 'if False:'
tests = ["tests/test_breaks.py"]
note = "the return of an insurer is kept over a change of standard"

[[mutation]]
task = "fin-11"
file = "src/valor/calc.py"
old = '(e.get("every_total") and touched - PER_SHARE_LINES)'
new = 'e.get("every_total")'
tests = ["tests/test_breaks.py"]
note = "a merger cuts the figures per share too"
```

Run: `.venv/bin/python tools/mutate.py --task fin-11`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add src/valor/breaks.py src/valor/calc.py src/valor/reasons.py tests/test_breaks.py tests/test_chart_closure.py tests/test_reasons.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: series are cut at the accounting breaks of banks and insurers"
```

## Task 12: Reading a change of perimeter

`valor basis-reading <company> perimeter --first-year Y --name "<other>"` records a merger or
a purchase that changes what the series measure, with a passage that names the other entity. Only a bank or an
insurer, candidate or accepted, records it (ruling 11). It cuts every total of that year and no per-share line,
and a company may have several, one per other entity and year; every other event stays one per company.
`SCHEMA_V13` adds the name and remakes the unique index; readings in force survive it, and the two dump tests
allow the objects it redefines.

A merger of years before is read in a later filing, and the series of filings of a company starts late, so the
window of a change of standard (the adoption or the next year) does not fit: a perimeter reading takes any filing
filed from June of its first year on, with its own words under the same code `reading_filing_year`. A company may
have several, so the run keeps them as a list: `basis["readings"]["perimeter"]`, built by `readings.by_event`.

**Assumes:** of `feat/sotp`, the store ends at `SCHEMA_V11` plus Task 7's `SCHEMA_V12`. Of `feat/ffo`,
nothing.

**Files:**

- Modify: `plugin/skills/value-analyst/contract.toml`, `src/valor/cli.py`, `src/valor/interrogation.py`, `src/valor/readings.py`, `src/valor/store.py`
- Test: `tests/test_basis_reading_perimeter.py`, `tests/test_parts_record.py`, `tests/test_store.py`
- Modify: `tools/mutations.toml`

**Interfaces:**

- Consumes: `spec(kind).takes_perimeter`, `record_kind`, `breaks.PERIMETER`, the events of Task 11.
- Produces: `add_reading(..., kind=, name=)`, `BasisReading.other_name`, `readings.by_event`, two error codes.

- [ ] **Step 1: write the failing tests**

Create `tests/test_basis_reading_perimeter.py`:

```python
"""A merger, a purchase or a sale is a break of one company: a reading records it, the series is cut there."""

from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest
from test_basis_reading import ADOPTION, env, world  # noqa: F401  (world is a fixture)

from valor import store as stored
from valor.citations import Source
from valor.cli import main
from valor.readings import (
    ReadingError,
    add_reading,
    basis_events_of,
    by_event,
    readings_for,
    with_readings,
)
from valor.store import Company, Store

MERGER = "On 30 July 2021 the merger by absorption of Liberbank, S.A. into the Bank took effect"
SALE = "In 2021 the Bank sold the insurance portfolio of Example Vida to a third party"
DOC = "LEI-2021-12-31-ESEF-ES-0"


@pytest.fixture
def setting(tmp_path):
    text = tmp_path / "report.txt"
    text.write_text(f"Note 6 - Business combinations\n{MERGER}.\n{SALE}.\nNote 7 - Other\n", encoding="utf-8")
    source = Source(DOC, "esef_report", str(text), hashlib.sha256(text.read_bytes()).hexdigest())
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", accounting_standard="ifrs-full"))
    yield store, {DOC: source}
    store.close()


def read(store, sources, **more):
    args = dict(company_id="lei:X", event="perimeter", first_fiscal_year=2021, name="Liberbank", quote=MERGER,
                document=DOC, section="Note 6", reason="the merger of the year", filed="2022-02-28",
                standard="ifrs-full", kind="bank")
    return add_reading(store, sources, **{**args, **more})


def test_a_change_of_perimeter_is_recorded_without_a_method_and_cuts_every_total(setting):
    store, sources = setting
    made = read(store, sources)
    assert (made.event, made.method, made.other_name) == ("perimeter", "none", "Liberbank")
    assert made.as_entry()["name"] == "Liberbank"
    [event] = basis_events_of(readings_for(store, "lei:X"))
    assert (event["id"], event["first_fiscal_year"], event["cut"], event["every_total"]) == (
        "perimeter", 2021, True, True)


def test_two_changes_of_perimeter_are_both_kept(setting):
    store, sources = setting
    read(store, sources)
    read(store, sources, name="Example Vida", quote=SALE)
    company = with_readings(Company("lei:X", "Ejemplo"), readings_for(store, "lei:X"))
    assert [e["id"] for e in company.detail["basis_events"]] == ["perimeter", "perimeter"]
    with pytest.raises(ReadingError) as caught:
        read(store, sources, name="liberbank")
    assert caught.value.code == "reading_exists"


def test_a_merger_the_tags_already_show_does_not_hide_a_reading(setting):
    store, sources = setting
    read(store, sources)
    tagged = {"id": "perimeter", "first_fiscal_year": 2018, "lines": [], "cut": True, "every_total": True}
    held = Company("lei:X", "Ejemplo", detail={"basis_events": [tagged]})
    events = with_readings(held, readings_for(store, "lei:X")).detail["basis_events"]
    assert [e["first_fiscal_year"] for e in events] == [2018, 2021]


@pytest.mark.parametrize(("more", "code"), [
    ({"kind": "general"}, "reading_wrong_kind"),
    ({"kind": "property_owner"}, "reading_wrong_kind"),
    ({"name": "Caja Rural"}, "reading_quote_name"),
    ({"name": " "}, "usage"),
    ({"name": None}, "usage"),
    ({"method": "not_material"}, "usage"),
    ({"filed": "2020-02-28"}, "reading_filing_year"),
    ({"event": "ifrs9", "method": "not_material"}, "usage")])  # --name is of a perimeter alone
def test_what_a_reading_of_the_perimeter_refuses(setting, more, code):
    store, sources = setting
    with pytest.raises(ReadingError) as caught:
        read(store, sources, **more)
    assert caught.value.code == code
    assert readings_for(store, "lei:X") == []


def test_a_database_of_before_keeps_its_readings_and_one_per_event(tmp_path, monkeypatch):
    insert = ("INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document, section, "
              "quote, reason, created_at) "
              "VALUES ('lei:X', 'ifrs9', ?, 'not_material', 'D', 'S', 'q', 'r', 't')")
    monkeypatch.setattr(stored, "MIGRATIONS", stored.MIGRATIONS[:12])
    old = Store(tmp_path / "valor.sqlite")
    old.upsert_company(Company("lei:X", "Ejemplo"))
    with old.transaction() as db:
        db.execute(insert, (2018,))
    old.close()
    monkeypatch.undo()
    new = Store(tmp_path / "valor.sqlite")
    [reading] = readings_for(new, "lei:X")
    assert (reading.event, reading.other_name) == ("ifrs9", None)
    with pytest.raises(sqlite3.IntegrityError), new.transaction() as db:
        db.execute(insert, (2019,))
    new.close()


def test_an_insurer_reads_it_too(setting):
    store, sources = setting
    assert read(store, sources, kind="insurer").event == "perimeter"


def test_the_command_refuses_it_for_a_general_company(world, capsys):  # noqa: F811
    capsys.readouterr()
    assert main(["basis-reading", "AAPL", "perimeter", "--first-year", "2019", "--name", "Other",
                 "--document", ADOPTION, "--section", "Note 1", "--quote", "x", "--reason", "r"],
                env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_wrong_kind"


def test_a_merger_of_years_before_is_read_in_a_later_filing(setting):
    store, sources = setting
    assert read(store, sources, filed="2026-02-27").first_fiscal_year == 2021
    with pytest.raises(ReadingError, match="one filed from June 2021 on") as caught:
        read(store, sources, name="Example Vida", quote=SALE, filed="2021-02-28")
    assert caught.value.code == "reading_filing_year" and "adoption" not in str(caught.value)


def test_the_run_keeps_every_reading_of_the_perimeter_and_one_of_each_other_event():
    entries = [{"event": "perimeter", "id": 1}, {"event": "ifrs9", "id": 2}, {"event": "perimeter", "id": 3}]
    assert by_event(entries) == {"ifrs9": entries[1], "perimeter": [entries[0], entries[2]]}
    assert by_event(entries[1:2]) == {"ifrs9": entries[1]}
```

Modify `tests/test_parts_record.py`:

```diff
@@ -333,7 +333,8 @@ def test_a_database_at_schema_10_gets_the_two_tables_and_loses_nothing(tmp_path,
     assert new.schema_version == len(store_module.MIGRATIONS)
     after_rows, after_sql = _dump(new.conn)
     assert rows["company"] and rows["fact"] and rows["printed_measure"]
-    redefined = {"printed_measure"}  # V12 adds qualifiers, NULL on what was there
+    # V12 adds printed_measure.qualifiers, NULL on what was there; V13 the name of a perimeter
+    redefined = {"printed_measure", "basis_reading", "basis_reading_event"}
     assert after_rows["printed_measure"] == [(*r, None) for r in rows["printed_measure"]]
     assert {n: r for n, r in after_rows.items() if n in rows and n not in redefined} == {
         n: r for n, r in rows.items() if n not in redefined}
```

Modify `tests/test_store.py`:

```diff
@@ -424,7 +424,9 @@ def test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact
     before_rows, before_sql = before
     assert before_rows["fact"] and before_rows["company"]  # the fixture is populated
     assert {n: r for n, r in after_rows.items() if n in before_rows} == before_rows  # every row unchanged
-    assert {n: s for n, s in after_sql.items() if n in before_sql} == before_sql  # no object redefined
+    redefined = {"basis_reading", "basis_reading_event"}  # V13: the name of a perimeter and its index
+    assert {n: s for n, s in after_sql.items() if n in before_sql and n not in redefined} == {
+        n: s for n, s in before_sql.items() if n not in redefined}  # no other object redefined
     added = {"group_lender", "group_part", "own_cash", "printed_measure", "share_count"}
     assert set(after_rows) - set(before_rows) == added  # the only additions
     assert after_rows["share_count"] == []
```

- [ ] **Step 2: see them fail**

Run: `$T tests/test_basis_reading_perimeter.py tests/test_parts_record.py tests/test_store.py`

Expected: FAIL: `perimeter` is not a choice of `basis-reading`, and `add_reading` takes no `kind`.

- [ ] **Step 3: implement**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -50,7 +50,7 @@ errors = ["override", "not_fetched", "usage", "ambiguous"]
 
 [commands.basis-reading]
 reads = ["id", "next"]
-errors = ["reading_unknown_document", "reading_exists", "reading_not_found", "reading_quote_standard", "reading_quote_method", "reading_filing_year", "reading_wrong_standard", "citation_quote_not_found", "citation_quote_elsewhere", "citation_quote_too_short", "usage", "ambiguous", "not_fetched"]
+errors = ["reading_unknown_document", "reading_exists", "reading_not_found", "reading_quote_standard", "reading_quote_method", "reading_filing_year", "reading_wrong_standard", "reading_wrong_kind", "reading_quote_name", "citation_quote_not_found", "citation_quote_elsewhere", "citation_quote_too_short", "usage", "ambiguous", "not_fetched"]
 modules = ["readings.py", "citations.py"]
 
 [commands.share-count]
```

Modify `src/valor/cli.py`:

```diff
@@ -28,6 +28,7 @@ from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, ana
 from valor.auditcollect import audit_collect
 from valor.auditcopy import AuditCopyError, audit_copy
 from valor.auditreturn import append_return, audit_return
+from valor.breaks import PERIMETER
 from valor.calc import ASSUMED_ZERO, Grid
 from valor.chart import Chart, ChartError, load_chart, load_ifrs, load_us_gaap
 from valor.chart import Mapping as ChartMapping
@@ -107,6 +108,7 @@ from valor.printed import (
 )
 from valor.printrefs import name_problem, same_name
 from valor.readings import ReadingError, add_reading, readings_for, remove_reading, with_readings
+from valor.readings import by_event as readings_by_event
 from valor.realestate import Kind, KindError, kind_in
 from valor.reasons import CHECK_NOT_BUILT, kind_candidate_sentence, kind_pending_sentence
 from valor.redact import redact
@@ -1043,6 +1045,8 @@ def cmd_override(ctx: Context, args: argparse.Namespace) -> None:
 BASIS_READING_USAGE = ('usage: valor basis-reading <company> asc606|ifrs15|ifrs9 --first-year <FY> --method '
                        'full_retrospective|modified_retrospective|not_material --document <id> '
                        '--section "<section>" --quote "<text>" --reason "<text>"; '
+                       'or: valor basis-reading <company> perimeter --first-year <FY> --name "<other>" '
+                       '--document <id> --section "<section>" --quote "<text>" --reason "<text>"; '
                        'or: valor basis-reading remove <id>')
 
 
@@ -1059,18 +1063,22 @@ def cmd_basis_reading(ctx: Context, args: argparse.Namespace) -> None:
             _emit({**removed.__dict__, "next": "removed; the next `valor report-tables ... --run` no "
                                                "longer uses it"})
             return
-        given = (args.first_year, args.method, args.document, args.section, args.quote, args.reason)
+        perimeter = len(rest) == 2 and rest[1] == PERIMETER
+        given = (args.first_year, args.name if perimeter else args.method, args.document, args.section,
+                 args.quote, args.reason)
         if len(rest) != 2 or any(v is None for v in given):
             raise CliError("usage", BASIS_READING_USAGE)
         company = _resolve_stored(ctx, rest[0])
         stored = _documents(ctx, company)
         sources = sources_of({"documents": document_entries(stored)})
         filed = next((d.filed for d in stored if document_id(d) == args.document), None)
+        kind = realestate.kind_in(company)
         created = add_reading(ctx.store, sources, company_id=company.company_id, event=rest[1],
                               first_fiscal_year=args.first_year, method=args.method,
                               document=args.document, section=args.section, quote=args.quote,
                               reason=args.reason, filed=filed,
-                              standard=company.accounting_standard or "us-gaap")
+                              standard=company.accounting_standard or "us-gaap", name=args.name,
+                              kind=kinds.record_kind(kind.kind, kind.candidate))
     except ReadingError as exc:
         raise CliError(exc.code, str(exc)) from exc
     ref = company.ticker or company.company_id
@@ -1772,7 +1780,7 @@ def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
     analysis["basis"] = accounts["basis"] = {
         "standard": company.accounting_standard or "us-gaap",
         "events": list((company.detail or {}).get("basis_events", ())),
-        "readings": {r["event"]: r for r in readings}}
+        "readings": readings_by_event(readings)}
     in_force = sorted(
         [*_overrides_in_force(ctx, company, [*main_entry.facts, *interim]),
          *(row for peer in peers for row in _overrides_in_force(ctx, peer.company, peer.facts))],
@@ -2530,10 +2538,12 @@ def build_parser() -> argparse.ArgumentParser:
                         "quotable figures and stored documents")
     s.set_defaults(func=cmd_report_tables)
     s = sub.add_parser("basis-reading", help="record what a filing says of an accounting-basis change "
-                                             "(ASC 606, IFRS 15, IFRS 9), or `basis-reading remove <id>`")
+                                             "(ASC 606, IFRS 15, IFRS 9) or of a change of perimeter, or "
+                                             "`basis-reading remove <id>`")
     s.add_argument("rest", nargs="+")
     s.add_argument("--first-year", type=int, help="the first fiscal year on the new basis")
     s.add_argument("--method", help="full_retrospective, modified_retrospective or not_material")
+    s.add_argument("--name", help="with perimeter: the other company or business, as the quotation names it")
     s.add_argument("--document", help="the stored filing it was read in (its accession)")
     s.add_argument("--section", help="where in that filing (Item 8, Note 1...)")
     s.add_argument("--quote", help="the passage that says it, as the filing prints it")
```

Modify `src/valor/interrogation.py`:

```diff
@@ -831,9 +831,10 @@ SHOWN_KIND = {"override": "clasificación de una partida de las cuentas",
               "printed_measures": "cifras del informe"}
 # And what it is about, from the entry of the run: each part is said when the entry holds what it names.
 ABOUT = {"override": ("{line_of}", "{from} a {to}"),
-         "basis_reading": ("{event_name}", "desde el ejercicio {first_fiscal_year}"),
+         "basis_reading": ("{event_name}", "{name}", "desde el ejercicio {first_fiscal_year}"),
          "share_count": ("a fecha {as_of}",), "own_cash": ("ejercicio {fiscal_year}",)}
-SHOWN_EVENT = {"asc606": "ASC 606", "ifrs15": "NIIF 15", "ifrs9": "NIIF 9"}
+SHOWN_EVENT = {"asc606": "ASC 606", "ifrs15": "NIIF 15", "ifrs9": "NIIF 9",
+               "perimeter": "cambio de perímetro"}
 SHOWN_GROUP = {group: shown for spec in SPECS.values() for group, shown in spec.groups}
 REMOVE_COMMAND = {"override": "valor override remove", "basis_reading": "valor basis-reading remove",
                   "share_count": "valor share-count remove", "own_cash": "valor own-cash <company> remove",
```

Modify `src/valor/readings.py`:

```diff
@@ -16,11 +16,15 @@ from __future__ import annotations
 
 import re
 import sqlite3
+from collections.abc import Mapping, Sequence
 from dataclasses import dataclass, replace
 from datetime import date, datetime
 from typing import Any
 
+from valor.breaks import PERIMETER
 from valor.citations import Source, verify
+from valor.documents import normalise_for_match
+from valor.kinds import spec as kind_spec
 from valor.store import Company, Store
 
 # The fiscal years an adoption can fall in (early adoption: 2017; a year that starts in 2018 and ends in
@@ -29,6 +33,7 @@ EVENTS = {"asc606": (2017, 2019), "ifrs15": (2017, 2019), "ifrs9": (2017, 2019)}
 # Which events a company may read, by its accounting standard: an IFRS filer has no ASC 606 to read.
 STANDARD_READINGS = {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
 METHODS = ("full_retrospective", "modified_retrospective", "not_material")
+NO_METHOD = "none"  # what a reading of a change of perimeter stores: it has no method
 # What the quotation must say, by words (the engine reads no meaning: what the passage means in its
 # context, and whether it is the filer's own adoption, is the interrogation's to attack). It must name
 # the standard (a quotation of the lease standard backs nothing here), name the method, and not deny it
@@ -114,6 +119,7 @@ class BasisReading:
     reason: str
     created_at: str
     removed_at: str | None = None
+    other_name: str | None = None  # of a change of perimeter: the other company or business
 
     @property
     def active(self) -> bool:
@@ -121,41 +127,58 @@ class BasisReading:
 
     def as_entry(self) -> dict[str, Any]:
         """What the run file lists of it (``judgements.basis_readings``)."""
-        return {"id": self.id, "event": self.event, "first_fiscal_year": self.first_fiscal_year,
-                "method": self.method, "document": self.document, "section": self.section,
-                "quote": self.quote, "reason": self.reason}
+        entry = {"id": self.id, "event": self.event, "first_fiscal_year": self.first_fiscal_year,
+                 "method": self.method, "document": self.document, "section": self.section,
+                 "quote": self.quote, "reason": self.reason}
+        return entry if self.other_name is None else {**entry, "name": self.other_name}
 
 
 def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, event: str,
-                first_fiscal_year: int, method: str, document: str, section: str, quote: str,
-                reason: str, filed: str | None = None, now: datetime | None = None,
-                standard: str = "us-gaap") -> BasisReading:
-    """Record a reading after checking its quotation against the stored filing it cites."""
-    if event not in EVENTS:
-        raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join(EVENTS)}")
-    if event not in STANDARD_READINGS.get(standard, ()):
-        raise ReadingError("reading_wrong_standard", f"{event} is not a change of {standard}: read one of "
-                           f"{', '.join(STANDARD_READINGS.get(standard, ())) or 'none'}")
-    if method not in METHODS:
-        raise ReadingError("usage", f"--method must be one of {', '.join(METHODS)}, not {method!r}")
-    low, high = EVENTS[event]
-    if not low <= first_fiscal_year <= high:
-        raise ReadingError("usage", f"{event} cannot be first applied in fiscal year {first_fiscal_year} "
-                                    f"(only {low} to {high})")
+                first_fiscal_year: int, document: str, section: str, quote: str, reason: str,
+                method: str | None = None, filed: str | None = None, now: datetime | None = None,
+                standard: str = "us-gaap", kind: str = "general",
+                name: str | None = None) -> BasisReading:
+    """Record a reading after checking its quotation against the stored filing it cites. A change of
+    standard has a ``method``; a change of ``perimeter`` has the ``name`` of the other company instead, and
+    only a company of a ``kind`` that takes it records one."""
+    if event == PERIMETER:
+        name = _perimeter_name(kind, name, method, quote)
+        method = NO_METHOD
+    else:
+        if event not in EVENTS:
+            raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join([*EVENTS, PERIMETER])}")
+        if name is not None:
+            raise ReadingError("usage", "--name is of a reading of the perimeter alone")
+        if event not in STANDARD_READINGS.get(standard, ()):
+            raise ReadingError("reading_wrong_standard", f"{event} is not a change of {standard}: read one "
+                               f"of {', '.join(STANDARD_READINGS.get(standard, ())) or 'none'}")
+        if method not in METHODS:
+            raise ReadingError("usage", f"--method must be one of {', '.join(METHODS)}, not {method!r}")
+        low, high = EVENTS[event]
+        if not low <= first_fiscal_year <= high:
+            raise ReadingError("usage", f"{event} cannot be first applied in fiscal year "
+                                        f"{first_fiscal_year} (only {low} to {high})")
     if not reason.strip() or not section.strip():
         raise ReadingError("usage", "a reading needs the section it was read in and a justification")
-    if not STANDARDS[event].search(quote):
-        raise ReadingError("reading_quote_standard", f"the quotation does not name {STANDARD_NAMES[event]}: "
-                           "quote the sentence that says which standard it is about")
-    if not names_method(quote, method, event):
-        raise ReadingError("reading_quote_method", f"the quotation does not say {method.replace('_', ' ')}, "
-                                                   "or it denies it: quote the sentence of the filing "
-                                                   "that names the method the company used")
+    if event != PERIMETER:
+        if not STANDARDS[event].search(quote):
+            raise ReadingError("reading_quote_standard", f"the quotation does not name "
+                               f"{STANDARD_NAMES[event]}: quote the sentence that says which standard it is "
+                               "about")
+        if not names_method(quote, method, event):
+            raise ReadingError("reading_quote_method",
+                               f"the quotation does not say {method.replace('_', ' ')}, or it denies it: "
+                               "quote the sentence of the filing that names the method the company used")
     source = sources.get(document)
     if source is None or source.kind == "web":
         raise ReadingError("reading_unknown_document", f"{document!r} is not a filing stored for this "
                                                        "company: cite the filing the policy is in")
-    if not _filed_in_time(filed, first_fiscal_year):
+    if event == PERIMETER:
+        if not _filed_since(filed, first_fiscal_year):
+            raise ReadingError("reading_filing_year", f"{document} was filed {filed or '(no date)'}: "
+                               f"a change of perimeter of {first_fiscal_year} is cited from a filing that "
+                               f"reports it, one filed from June {first_fiscal_year} on")
+    elif not _filed_in_time(filed, first_fiscal_year):
         raise ReadingError("reading_filing_year", f"{document} was filed {filed or '(no date)'}: cite the "
                            f"filing of fiscal year {first_fiscal_year} (the adoption) or the next, filed "
                            f"between June {first_fiscal_year} and June {first_fiscal_year + 2}")
@@ -167,9 +190,9 @@ def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, ev
         with store.transaction() as db:
             cur = db.execute(
                 """INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document,
-                       section, quote, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
+                       section, quote, reason, created_at, other_name) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                 (company_id, event, first_fiscal_year, method, document, section.strip(),
-                 " ".join(quote.split()), reason.strip(), stamp))
+                 " ".join(quote.split()), reason.strip(), stamp, name))
     except sqlite3.IntegrityError as exc:
         raise ReadingError("reading_exists", f"there is already a reading of {event} for this company: "
                                              "remove it first (`valor basis-reading remove <id>`)") from exc
@@ -177,6 +200,21 @@ def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, ev
     return get_reading(store, cur.lastrowid)
 
 
+def _perimeter_name(kind: str, name: str | None, method: str | None, quote: str) -> str:
+    """The name of the other company or business, once the reading of a change of perimeter may be made."""
+    if not kind_spec(kind).takes_perimeter:
+        raise ReadingError("reading_wrong_kind", "a change of perimeter is read for a bank or an insurer: "
+                           "this company is neither")
+    name = " ".join((name or "").split())
+    if not name or method is not None:
+        raise ReadingError("usage", "a reading of the perimeter has --name (the other company or business) "
+                                    "and no --method")
+    if normalise_for_match(name) not in normalise_for_match(quote):
+        raise ReadingError("reading_quote_name", f"the quotation does not name {name!r}: quote the sentence "
+                                                 "that says what was merged, bought or sold")
+    return name
+
+
 def _filed_in_time(filed: str | None, first_fiscal_year: int) -> bool:
     """A filing of the adoption year or the next: filed from June of the adoption year (before it, the
     company can only say what it will do) to June two years on."""
@@ -187,6 +225,25 @@ def _filed_in_time(filed: str | None, first_fiscal_year: int) -> bool:
     return date(first_fiscal_year, 6, 1) <= day <= date(first_fiscal_year + 2, 6, 30)
 
 
+def _filed_since(filed: str | None, first_fiscal_year: int) -> bool:
+    """Any later filing may tell of a merger of years before, and the series of filings starts late: only a
+    filing from before the year could have happened is refused."""
+    try:
+        day = date.fromisoformat(filed or "")
+    except ValueError:
+        return False
+    return day >= date(first_fiscal_year, 6, 1)
+
+
+def by_event(entries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
+    """The readings in force as the run keeps them: one per event, and for the perimeter, which a company
+    may have several of, the list of them."""
+    out: dict[str, Any] = {e["event"]: e for e in entries if e["event"] != PERIMETER}
+    if perimeters := [e for e in entries if e["event"] == PERIMETER]:
+        out[PERIMETER] = perimeters
+    return out
+
+
 def get_reading(store: Store, reading_id: int) -> BasisReading:
     row = store.conn.execute("SELECT * FROM basis_reading WHERE id = ?", (reading_id,)).fetchone()
     if row is None:
@@ -216,10 +273,18 @@ def basis_events_of(readings: list[BasisReading]) -> list[dict[str, Any]]:
     """The events of the basis register a set of readings adds: an adoption by the modified method
     adjusted the opening balances of its first year, so the average of that year and the one before
     straddles the change. The full method restated the comparatives and adds none here (the restated
-    values come from the later filing, marked R); no material effect adds none."""
-    return [{"id": r.event, "first_fiscal_year": r.first_fiscal_year, "lines": list(EVENT_LINES[r.event]),
-             "evidence": f"basis reading {r.id}: {r.document}, {r.section}"}
-            for r in readings if r.active and r.method == "modified_retrospective"]
+    values come from the later filing, marked R); no material effect adds none. A change of perimeter adds an
+    event that cuts every total (``valor.breaks``)."""
+    out = []
+    for r in readings:
+        evidence = f"basis reading {r.id}: {r.document}, {r.section}"
+        if r.active and r.event == PERIMETER:
+            out.append({"id": PERIMETER, "first_fiscal_year": r.first_fiscal_year, "lines": [], "cut": True,
+                        "every_total": True, "evidence": evidence})
+        elif r.active and r.method == "modified_retrospective":
+            out.append({"id": r.event, "first_fiscal_year": r.first_fiscal_year,
+                        "lines": list(EVENT_LINES[r.event]), "evidence": evidence})
+    return out
 
 
 def with_readings(company: Company, readings: list[BasisReading]) -> Company:
@@ -228,5 +293,6 @@ def with_readings(company: Company, readings: list[BasisReading]) -> Company:
     detail = dict(company.detail or {})
     events = list(detail.get("basis_events", ()))
     known = {e["id"] for e in events}
-    events += [e for e in basis_events_of(readings) if e["id"] not in known]
+    events += [e for e in basis_events_of(readings)
+               if e["id"] == PERIMETER or e["id"] not in known]  # two mergers are two breaks
     return replace(company, detail={**detail, "basis_events": events})
```

Modify `src/valor/store.py`:

```diff
@@ -308,9 +308,19 @@ SCHEMA_V12 = """
 ALTER TABLE printed_measure ADD COLUMN qualifiers TEXT;
 """
 
+# A change of perimeter is a reading that names the other company: one in force per name and first year, while
+# a change of standard stays one in force per event.
+SCHEMA_V13 = """
+ALTER TABLE basis_reading ADD COLUMN other_name TEXT;
+DROP INDEX basis_reading_event;
+CREATE UNIQUE INDEX basis_reading_event ON basis_reading (company_id, event,
+    lower(coalesce(other_name, '')), CASE WHEN event = 'perimeter' THEN first_fiscal_year ELSE 0 END)
+    WHERE removed_at IS NULL;
+"""
+
 MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7,
                          SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11,
-                         SCHEMA_V12]
+                         SCHEMA_V12, SCHEMA_V13]
 
 
 def _code(value: str | None) -> str | None:
```

- [ ] **Step 4: see them pass**

Run: `$T tests/test_basis_reading_perimeter.py tests/test_basis_reading.py tests/test_basis_reading_ifrs.py tests/test_store.py tests/test_skill_contract.py tests/test_interrogation_cli.py tests/test_parts_record.py && .venv/bin/ruff check src tests`

Expected: PASS, `All checks passed!`.

- [ ] **Step 5: seed the bugs**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "fin-12"
file = "src/valor/readings.py"
old = 'if not kind_spec(kind).takes_perimeter:'
new = 'if False:'
tests = ["tests/test_basis_reading_perimeter.py"]
note = "a general company reads a change of perimeter"

[[mutation]]
task = "fin-12"
file = "src/valor/readings.py"
old = 'if e["id"] == PERIMETER or e["id"] not in known]'
new = 'if e["id"] not in known]'
tests = ["tests/test_basis_reading_perimeter.py"]
note = "a merger the tags showed hides the one a person read"

[[mutation]]
task = "fin-12"
file = "src/valor/store.py"
old = "CASE WHEN event = 'perimeter' THEN first_fiscal_year ELSE 0 END"
new = 'first_fiscal_year'
tests = ["tests/test_basis_reading_perimeter.py"]
note = "a change of standard may be read once per year"

[[mutation]]
task = "fin-12"
file = "src/valor/readings.py"
old = 'return day >= date(first_fiscal_year, 6, 1)'
new = 'return _filed_in_time(filed, first_fiscal_year)'
tests = ["tests/test_basis_reading_perimeter.py"]
note = "a merger of years before cannot be read in a later filing"

[[mutation]]
task = "fin-12"
file = "src/valor/readings.py"
old = 'out[PERIMETER] = perimeters'
new = 'out[PERIMETER] = perimeters[-1]'
tests = ["tests/test_basis_reading_perimeter.py"]
note = "the run keeps one perimeter only"
```

Run: `.venv/bin/python tools/mutate.py --task fin-12`

Expected: every row `KILLED`.

- [ ] **Step 6: commit**

```bash
git add plugin/skills/value-analyst/contract.toml src/valor/cli.py src/valor/interrogation.py src/valor/readings.py src/valor/store.py tests/test_basis_reading_perimeter.py tests/test_parts_record.py tests/test_store.py tools/mutations.toml
git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com \
  commit -m "feat: a change of perimeter is read and cut by"
```

## Review focus

The inputs most likely to be met and least likely to be thought of; each has a test in the task that owns it.

1. **A database from before this phase** with a reading in force: it survives the migration, and a second reading
   of the same standard is still refused (Task 12, `test_a_database_of_before_keeps_its_readings_and_one_per_event`).
2. **«There is none», then a figure for the same year**: refused until the first is removed (Task 6,
   `test_an_absent_year_takes_no_figure_until_it_is_removed`).
3. **A bank that tags only the total of its intangibles**, or one part and no total: what is taken off, or a note,
   never a silent zero (Task 8, `test_the_tangible_equity_of_the_four_ways_a_filing_tags_its_intangibles`). And a
   year with nothing distributed is a payout of 0, not a gap (`test_a_year_with_nothing_paid_is_a_payout_of_zero`).
4. **A change of standard and one of perimeter in the same year**: the gap of the standard wins even where the
   mean over a change of perimeter is kept (Task 11,
   `test_a_change_of_standard_wins_over_the_kept_mean_of_a_change_of_perimeter`).
5. **A run file with no block of the kind** (every run of today): its figures are asked by the same three groups,
   in the same places (Task 10, `test_the_question_of_a_group_is_its_place_in_the_list_of_the_kind`, case `None`).

## Interfaces for the two next plans

Everything here exists after Task 12. «Its plan» is the bank plan or the insurer plan.

### `valor.kinds`

```python
GENERAL, PROPERTY_OWNER, DEVELOPER, HOLDING, BANK, INSURER = (
    "general", "property_owner", "developer", "holding", "bank", "insurer")
FINANCIAL = (BANK, INSURER)
NOT_READY: frozenset[str]          # {BANK, INSURER}: its plan takes its kind out when it opens it
LATER_INSURERS = ("reinsurer", "composite")   # --kind takes them and answers kind_not_ready; no plan opens them
PLAIN_GROUPS, BANK_GROUPS, INSURER_GROUPS: tuple[tuple[str, str], ...]   # (id, Spanish), three each
RuleOut(measures: frozenset[str], reason: str, ratios: tuple[str, ...] = (),
        yields_kept: str | None = None, yields_ruled: str | None = None)
PROPERTY_RULE_OUT: RuleOut
KindSpec(id, name_es, plural_es="", plain=False, tagged_debt=False, block=None, all_records=True,
         diluted_shares=False, restates=False, property_signs=False, interim_from_filings=False,
         comparable=False, has_parts=False, by_pdf=False, rule_out=None, judgement_keys=(),
         groups=PLAIN_GROUPS, qualifiers=(), pending_code=None, takes_perimeter=False,
         dividends_from_tag=True, intangibles_total=False)
SPECS: dict[str, KindSpec]         # general, property_owner, developer, bank, insurer; no holding
spec(kind: str | None) -> KindSpec                                  # None is general; holding raises KeyError
pending(candidate: Mapping[str, Any] | None) -> str | None          # "bank", "insurer" or None
record_kind(kind: str, candidate: Mapping[str, Any] | None) -> str  # the kind a record is made for
keeps_property_signs(kind: str, candidate: Mapping[str, Any] | None) -> bool
```

The rows of the two financial kinds today: `bank` has `block="bank"`, `groups=BANK_GROUPS`,
`qualifiers=("perimeter",)`, `pending_code="bank_check_pending"`, `takes_perimeter=True`,
`dividends_from_tag=False`, `intangibles_total=True`; `insurer` has `block="insurer"`, `groups=INSURER_GROUPS`,
`pending_code="insurer_check_pending"`, `takes_perimeter=True`, `intangibles_total=True`. Both have `plural_es` («bancos»,
«aseguradoras») and every other field at its default.

### What opening a kind takes

1. Take it out of `kinds.NOT_READY`. `tests/test_kinds.py` then demands a `rule_out` with measures and a
   reason that `reasons` explains, and `FIRST_PAGES[block]`.
2. Register the check: `cli.KIND_CHECKS["bank"] = check`, with
   `check(ctx: cli.Context, company: Company) -> list[str]`. It takes the company as `_analysable` gives it and
   returns what is missing as Spanish phrases, without full stops; they are joined with «; ». Empty accepts: the
   company that reaches the command has `detail["kind"]["kind"] == "bank"` and no candidate. **Nothing is
   written to the store**: the check runs on every command.
3. Fill its `rule_out`, `judgement_keys`, and `restates` if its restated figures are to be read.
4. Its block: `out["bank"]` in `analysis.analyse`, and `keyfigures.FIRST_PAGES["bank"] = rows`, with
   `rows(analysis, money, ratio, shares) -> list[Choice]`, the signature of `real_estate_rows`.
5. **Pass `kind=kind_in(company)` and `raw=equity.grid_raw(company.detail)` to `Grid`** in `latest.py` (and
   `compare.py` when peers come): the breaks apply only where `Grid` is given the kind, and the total of the
   intangibles only where it is given the raw signs. `analysis.py` and `metrics/graham.py` already do both.
6. A record made before a person named the company has no qualifiers: the check treats it as not answered.
7. The check also applies the refusals by tag («From phase 1 only the bank test names a bank»): see ruling 1.
8. A company whose tags show a bank or an insurer reaches the store as a candidate only with `--kind` of that kind
   (Task 3). The SEC path still refuses it by its SIC code.

`cli._figures(ctx, ref)` is what `metrics`, `latest`, `graham`, `report-tables`, `compare` and its peers call:
any new command that computes a figure calls it, never `_analysable`. `accounts`, `gaps`, `printed-measure` and
`basis-reading` work on a candidate.

### Recorded figures (`valor.printed`, `data/printed_measures.toml`)

Keys of a `[[measure]]`, all optional and new: `maximum` (int, 100; of a percentage, as typed), `places`
(list), `place_required` (bool), `signed_parts` (bool), `absent` (bool), `qualifiers` (list, compulsory),
`optional_qualifiers` (list), `choices` (table: qualifier -> {typed: printed}), `solo` (bool), `as_of_close`
(bool), `groups` (table: kind -> group). A measure of one kind alone says that kind's group in `group`.

A `[[qualifier]]` is `id`, `help`, `kind` (`choice`, `date` or `text`), `label_es` (with `{value}`), `choices`.
There are three: `perimeter` (`group`, `solo`), `as_of`, `excludes`. **Its plan adds its own rows** (`--model`,
`--rules`, `--average`, `--base`, `--reinsurance`...): the command, the check, the storage and the footnote need no
code. **A qualifier that is compulsory only with another one** (or with a value of another one) does need code: the
catalogue says compulsory or optional per measure, nothing conditional.

Two refusals of the parts: in a measure of shares with the `treasury` place, the parts are one figure without a
place and one or more `/treasury` (`usage`); a signed part quoted both with and without a minus is
`printed_measure_negative`.

```python
PLACED      # <figure>@<page>[:<scale>][/<place>]
TREASURY = "treasury"                                     # a part subtracted whatever its sign
MAX_QUALIFIER = 200
Qualifier(id, help, kind, label_es, choices={})           # .option -> "--as-of"
qualifier_defs() -> dict[str, Qualifier]
group_of(definition: MeasureDef, kind: str) -> str        # one of spec(kind).groups
qualifiers_es(entry: Mapping[str, Any]) -> str            # "" when the record has none
add_printed_measure(..., absent: bool | None = None, kind: str = "general",
                    qualifiers: Mapping[str, str] | None = None) -> PrintedMeasure
```

`PrintedMeasure.qualifiers: dict[str, str] | None` (in `as_entry` only when there are some). A part has
`place: str | None`, written only when it has one. An absent record has `value None`, `effect "absent"`, and
`calc.signed` gives 0 for it; it is of one fiscal year.

The six shared measures, with the group each kind asks them in:

| Id | Unit | bank | insurer | Notes |
|---|---|---|---|---|
| `insurance_liabilities` | money | check_result | underwriting | `absent`; **no code reads it yet**: the check of its plan does, and takes it out of `READ_LATER` in `tests/test_printed.py` |
| `hybrid_capital` | money | check_result | capital | `absent` |
| `hybrid_coupon` | money | check_result | capital | `absent`, or `--effect raises` with its amount |
| `shares_outstanding` | shares | check_result | capital | `places = ["treasury"]` |
| `dividends_paid` | money | check_result | capital | `zero`; compared with the tag |
| `share_repurchases` | money | check_result | capital | `absent` |

Its plan may move a shared figure to another of its groups by changing `groups`.

### Formulas (`valor.metrics.equity`)

Each returns a `Val`; `m` is `metrics.market.Market`.

```python
owners_equity(g, y)        # total_equity - minorities_bs
grid_raw(detail)           # -> dict[str, dict[str, str]]: the "raw=" of a Grid (not a Val)
intangibles(g, y)          # the tagged total; else goodwill + other_intangibles, or the one tagged
tangible_equity(g, y)      # owners_equity - hybrid_capital - intangibles
tbv_per_share(g, y)        # tangible_equity / shares_outstanding
price_tbv(g, y, m)         # price / tbv_per_share
owners_profit(g, y)        # net_profit_attrib, or net_profit - minorities_pl
owners_profit_after_coupon(g, y)
per(g, y, m)               # price * shares_outstanding / owners_profit_after_coupon
dividends(g, y)            # the record; for an insurer without one, the tag
payout(g, y)               # (dividends + share_repurchases) / owners_profit_after_coupon
```

Gaps: `hybrid_capital_not_answered`, `hybrid_coupon_not_answered`, `hybrid_coupon_negative`,
`shares_outstanding_not_answered`, `dividends_paid_not_answered`, `intangibles_not_read`, `intangibles_conflict`,
`denominator<=0:tangible_equity`, `denominator<=0:owners_profit_after_coupon`, `per_share_refused:<guard>`. Notes:
`payout_dividends_only`, `intangibles_without_goodwill`, `intangibles_without_other`. **A gap of a figure used by
another arrives nested** (`missing_input:intangibles@2025(intangibles_not_read)`): test with `in`, not `==`. The
codes are the constants `HYBRID_CAPITAL_GAP`, `HYBRID_COUPON_GAP`, `NEGATIVE_COUPON_GAP`, `SHARES_GAP`,
`DIVIDENDS_GAP`, `INTANGIBLES_GAP`, `CONFLICT_GAP`, `ONLY_DIVIDENDS` and the table `ONE_LINE`.
Names in `reasons.DERIVED_NAMES_ES`: `owners_equity`, `intangibles`, `tangible_equity`, `tbv_per_share`,
`price_tbv`, `owners_profit_after_coupon`, `shares_outstanding`. Nothing calls these formulas yet: the block of
each kind does.

`valor.stakes`: `INTANGIBLES_TOTAL = "ifrs-full:IntangibleAssetsAndGoodwill"` and
`balance_signs(facts, currency, closes, concepts=BALANCE_SIGNS, *, zeros=False) -> dict[str, dict[str, str]]`.
The fetch of a bank or an insurer (candidate included) keeps `detail["intangibles_total"]`: fiscal year ->
`{INTANGIBLES_TOTAL: value}`.

### Breaks (`valor.breaks`, `valor.calc`)

```python
PERIMETER = "perimeter"
PER_SHARE_LINES: frozenset[str]     # what a merger does not cut
Break(id, first_fiscal_year, adopted_year, lines, condition=None)
BREAKS: dict[str, tuple[Break, ...]]   # bank: ifrs9, ifrs17, crr3, ifrs18; insurer: ifrs17, ifrs18, solvency2_review
PLANNED: frozenset[str]             # names with no chart line nor measure yet: take yours out when you add it
events_for(kind: str, latest_year: int, conditions: Collection[str] = ()) -> list[dict]
Grid(..., kind=None, ..., conditions: Collection[str] = ())
Grid.spec -> KindSpec
Grid.crossed(start, end, lines) -> str | None      # also "accounting_break_<id>:<year>"
Grid.average(name, year, series, lines, *, across_perimeter: bool = False) -> Val
```

**The means over a window of years do not look at the breaks** (`metrics/windows.py`): each block calls
`Grid.crossed` for its window before it averages. A mean of two balances over a change of standard is the gap
`first_year_of_standard:<year>`; over a change of perimeter,
`accounting_break_perimeter:<year>`, or with `across_perimeter=True` (the insurers' ROE, and no other) the mean
flagged `basis_break`. The line names a metric passes must be those of `BREAKS`, or the cut does not happen.
Growth goes through `Grid.crossed`. The charts of `report.py` draw nothing new: its plan cuts its own.

### Readings (`valor.readings`)

```python
NO_METHOD = "none"
add_reading(store, sources, *, company_id, event, first_fiscal_year, document, section, quote, reason,
            method=None, filed=None, now=None, standard="us-gaap", kind="general", name=None) -> BasisReading
BasisReading.other_name: str | None      # as_entry() calls it "name", only for a perimeter
```

`valor basis-reading <company> perimeter --first-year Y --name "<other>" --document <id> --section "<s>"
--quote "<text>" --reason "<text>"`. Its event is `{"id": "perimeter", "first_fiscal_year", "lines": [],
"cut": True, "every_total": True, "evidence"}`. It is taken from any filing filed from June of `Y` on.

`valor.readings.by_event(entries) -> dict[str, Any]` is how the run keeps the readings:
`basis["readings"][<event>]` is one entry, **but `basis["readings"]["perimeter"]` is a list of entries**. The
insurers' `portfolio_moved` reads that list.

### Auditors (`valor.interrogation`)

`groups_of(run) -> tuple[str, ...]`; `SHOWN_GROUP` comes from `kinds.SPECS`; `SHOWN_EVENT["perimeter"]`. The id
of a question of printed measures is the place of its group in the list, so **a list only grows at its end**, and
a kind has three groups (`tests/test_kinds.py`, `NUMBERS["printed_measures"] == (1, 2, 3)`).

### Error codes, store and contract

| Code | Command | When |
|---|---|---|
| `kind_not_ready` | `fetch --kind` | the kind is in `NOT_READY`, or is `reinsurer` or `composite` |
| `bank_check_pending`, `insurer_check_pending` | `metrics`, `latest`, `graham`, `compare`, `report-tables`; in `not_covered` of `compare` for a peer | a candidate with something missing |
| `printed_measure_no_qualifier`, `perimeter_not_group`, `printed_measure_as_of_not_close` | `printed-measure` | section B |
| `reading_wrong_kind`, `reading_quote_name` | `basis-reading` | a perimeter reading |
| `reading_filing_year` | `basis-reading` | a perimeter filed before June of its first year |

Store: `SCHEMA_V12` (`printed_measure.qualifiers`, JSON), `SCHEMA_V13` (`basis_reading.other_name`, and its
unique index). Company detail: `intangibles_total`. Contract: those codes; `[vocabulary] financials`, where its plan adds its ids
(`tests/test_skill_real_estate.py` reads it). `references/printed-measures.md` has «Shared by banks and insurers»:
a measure added to the catalogue is named there, or in a reference of its own that the guide test reads.

## Later phases

- **Bank plan (2a, 2b, 3, 4):** the test of the refusals and the check; `regulatory_charges` and its places,
  `bond_hedges`, the measures of credit and capital and their qualifiers; `pdf-fetch --accounts parent`; its
  formulas with average tangible equity; block, first page, tables, rule-out table; IFRS 9 and CRR3 lines into the
  chart or the catalogue; a merger or a sale found by the tags (section D); the insurer inside (`conditions`).
- **Insurer plan:** the test of acceptance and its refusals (composite, reinsurer, life), its measures and
  qualifiers, the float and the combined ratio, ROE with `across_perimeter=True`, «norma antigua», and, in the
  merge of the filings, both rules of its section F: the old tags do not stay in 2022, and the balances of
  1 January 2022 are never read as those of 2021.
