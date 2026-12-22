# value-analyst: real estate, phase 1 (Merlin and Grupo Insur)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer and one
> reviewer per task). Steps use checkbox (`- [ ]`) syntax. A task marked **[controller]** is not for a subagent:
> it needs the network or money.

**Goal:** `valor` analyses Merlin and Grupo Insur with figures that mean something, and gives a named gap where the
accounts do not say. Nothing else enters this phase.

**Spec:** `docs/superpowers/specs/2026-12-22-real-estate-design.md`, third version (binding; its letters are used here).

**Architecture:** `realestate.py` decides the kind and keeps the raw signs in `company.detail`; `printed.py` records figures
from a page; `blocks.financial_debt` reads the recorded debt for these kinds; one metric module, `metrics/real_estate.py`;
a reader rule for restated balances; and the first page, two tables, the interrogation and the skill that use them. **No new
chart line.** No new dependency.

## Before the first task

- Two engine fixes are **merged into `main`** and this branch is rebased on them: the IFRS concept names (`fix/ifrs-names`, which was Task 1 here)
  and the debt guard (`fix/untagged-debt`, with the gap when a total such as `ifrs-full:Borrowings` is larger than the debt read). Tasks 3, 4 and 5 touch files
  they touch: `blocks.py`, `graham.py`, `latest.py`, `calc.py`, `esef/pipeline.py`. Check that both are in before Task 0, by name:
  `mapping_ifrs.toml` has `InvestmentAccountedForUsingEquityMethod`, and `tests/test_untagged_debt.py` has, green, the test of the `Borrowings`
  condition (`test_a_tagged_long_term_line_that_holds_only_a_part_is_a_gap` on 2026-12-22). `debtsigns.py` alone does not prove it: it existed before.
- Task numbers did not move when Task 1 left, so that reviews and drafts keep pointing at the right one.
- J1 to J10 are decided in the spec. Nothing waits for Josemi before Task 9.

## Global constraints

- TDD: the failing test first. Keys that the store, the run file and `contract.toml` have today keep their meaning.
- Every task closes with the whole suite, in the background (30 to 40 minutes), and `.venv/bin/ruff check .` (110 columns):
  `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/re-<task>`
- `tools/mutations.toml` is append-only: each task adds rows under its own name (`re-1`...) and sees each killed by an assertion.
- Every derived name goes into `DERIVED_NAMES_ES` and every reason or note into `FAMILIES` (`reasons.py`).
- **A `general` company changes by not one byte** against the baseline of Task 0, except version stamps.
- No network and no pip in a subagent's task. No golden file is edited by hand.
- A figure of the spec that the frozen files contradict: stop and report it.

## Order

```
0 ──┬── 2 ──┬── 4 ── 5 ── 6 ── 7 ── 8 ── 9
    └── 3 ──┘
```

Task 0 can be first: `tools/capture_esef.py` never asks the engine whether the company is in scope (it uses the client, the trimming and
`read_report`, not `financial_kind`), so Merlin and Insur can be frozen before the engine accepts them. What cannot exist before Task 3 is a
report of theirs, and the baseline does not ask for one.

Only 2 and 3 can run at once, and only in this split: 2 owns `store.py`, `owncash.py` and `cli.py`; 3 leaves its options of
`fetch` in `cli.py` until 2 is merged. The rest is a chain because the files are shared: `report.py` (6), `reasons.py` (2 to 7),
`cli.py` (2, 3, 6, 7), `calc.py` (4, 5), `esef/pipeline.py` (3, 5). Task 5 goes after 4 **by rule, not for convenience**: restated balances
without the recorded debt turn a gap into a false net cash.

## Sizes

Estimates, code and tests together.

| Task | Files of `src/` | Lines | Who |
|---|---|---|---|
| 0 captures and baseline | none | 200 | controller |
| 2 recorded measures | 7 | 1,000 | sonnet |
| 3 kind | 5 | 500 | sonnet |
| 4 debt, metrics, cross-checks | 8 | 850 | sonnet |
| 5 restated balances | 8 | 550 | sonnet |
| 6 first page, tables, tagged debt left out | 6 | 800 | sonnet |
| 7 interrogation and delivery | 7 | 500 | sonnet |
| 8 skill, documents, acceptance | none | 600 | sonnet |
| 9 two paid notes | none | - | controller |

About 5,000 lines, 7 implementer tasks and two of the controller. Task 5 grew with the conditions of the second review (it was 350).

---

### Task 0 [controller]: freeze Merlin and Insur, and the baseline

**Files:** `tests/golden/esef/MERLIN/`, `tests/golden/esef/INSUR/`, `tests/golden/esef/SOURCES.md`, `tools/report_baseline.py` (new),
`tests/golden/report_baseline.json`, `tests/test_report_baseline.py`.

- [ ] Read the terms of use of filings.xbrl.org and of GLEIF that day; the tool refuses to run without them, or with a placeholder.
- [ ] Both are in the register for FY2020 to FY2025 with their JSON (checked on 2026-12-22). `<day>` is the day of the capture:

      ```
      .venv/bin/python tools/capture_esef.py MERLIN 959800L8KD863DP30X04 --as-of <day> --terms "<what they say>" --max-mb 6
      .venv/bin/python tools/capture_esef.py INSUR 959800WGUAJ7RBWZRY77 --as-of <day> --terms "<what they say>" --max-mb 6
      ```

      The default limit is 3 MB and the largest frozen one weighs 4.1: hence `--max-mb 6`. Over 6, stop. Check first that the LEI of Merlin is the
      one the register gives. Merlin has twin filings per year (ES, PT, two languages): note which one is picked, and that FY2022 carries four
      validation errors.
- [ ] **What the tools lack.** Nothing for the capture: the trimming keeps every fact with a unit, those of the restatement axis included.
      For the baseline, everything: no tool gives the digest of a whole report, and the digests pinned today cover a few tables.
- [ ] `tools/report_baseline.py [--write]`: for the frozen companies **the engine accepts today** (the four of the SEC, Diageo and Unilever by both
      routes, Inditex, Pluxee), a `fetch` from the frozen cache into a temporary store, a fixed quote, ECB rates and date, and the whole output of `accounts`,
      `metrics`, `graham` and `report-tables` without version stamps; one digest per table and company in
      `tests/golden/report_baseline.json`. **Written on the rebased commit, before any other change.** Merlin and Insur are not in it: the engine refuses
      both, and that refusal (`out_of_scope`) is the only thing asserted of them until Task 3.
- [ ] Check the captured years of Merlin against the spec, which only read FY2025: sign of the revaluation, distributions and
      concepts of each year. Write what differs in `SOURCES.md`.

**Done when** the baseline test is green on the unchanged engine and the fixtures weigh less than 6 MB each.

### Task 2: `valor printed-measure` (C1 to C5, C9, C10)

**Files:** `pagequote.py` (new), `printed.py` (new), `data/printed_measures.toml` (new), `store.py` (`SCHEMA_V8`), `owncash.py`, `cli.py`,
`reasons.py`. Tests: `tests/test_pagequote.py`, `tests/test_printed.py`, `tests/test_printed_cli.py`, `tests/test_store_v8.py`.

```python
# printed.py
@dataclass(frozen=True)
class MeasureDef: id: str; label_es: str; unit: str; group: str; needs_definition: bool; effect: bool; read_by: str
    # unit: "money" | "fraction" | "shares" | "per_share"; group: "debt" | "result" | "value"
@dataclass(frozen=True)
class PrintedMeasure:
    id: int; measure: str; fiscal_year: int
    value: Decimal | None        # in units of the currency, a fraction or whole shares; None when effect is "absent"
    effect: str | None           # "raises" | "lowers" | "absent"
    currency: str | None; printed: tuple[Part, ...]; quotes: tuple[str, ...]; definition: str | None
    basis: str | None; appraiser: str | None     # nav and nav_per_share only
    holders: str | None                          # nav only: "parent" | "all"
    later: Later | None                          # debt_due_3y only: amount, page, event passage, its page and the new year
    def as_entry(self) -> dict[str, Any]    # the contract Task 4 reads: keys pinned by a test
def signed(entry: Mapping[str, Any]) -> Decimal      # + raises, - lowers, 0 absent
def with_printed(company, rows) -> Company            # detail["printed_measures"][str(year)][measure] = entry
```

- [ ] The pure move of `owncash.py`'s page and quotation checks first, with no test changed.
- [ ] Figures the checks must read: «2.69%», «96,23%», «57,6 %», «1.234.567», «(406)». The minus or the parentheses are not the sign:
      `--effect` is.
- [ ] Units: 2.69 on `average_debt_cost` is stored as 0.0269; 269 is refused (`_out_of_range`); money whose currency is not the
      company's reporting currency is refused.
- [ ] Parts: `--part 94172@91 --part 16958@95 --part 11947@95` with a passage for each gives 123,077 thousand; a part whose
      page has no passage that prints it is refused and nothing is written; nine parts are refused; `--part` with `--value` is a usage error.
- [ ] Parts with their own scale: `42,462@70:thousands`, `1,313@70:thousands`, `726,500@70:thousands`, `800@72:millions`, `500@72:millions` give
      2,070,275 thousand. `debt_due_3y` of a year that has no `total_debt` is stored; its share is the gap.
- [ ] `--later 28310@91` with its passage, the passage of p. 93 as the event and `--later-until 2030`: stored beside the figure, which does not change.
      Refused on another measure, without the event or the year, when it is larger than the figure, when the passage of the event does not print the
      year, and when the year is not after the fiscal year + 3: for FY2025, 2028 is refused and 2029 is not.
- [ ] `debt_due_3y` above `total_debt` of the year: `due_exceeds_total` in both orders of recording, and nothing is written. Equal is accepted.
- [ ] `nav` without `--holders` is refused, and `--holders` on any other measure. `nav` without `--basis` or `--appraiser` is refused, and both are refused on any other measure but `nav_per_share`. `nav_per_share` in a currency
      other than the euro: `per_share_currency_later`. `diluted_shares` 18.335.482 is read whole; with a fraction it is refused.
- [ ] `absent` without a passage is refused; with an amount, a usage error.
- [ ] Refused: unknown measure, year not stored, second active entry, D without definition. Removed and recorded again: works.
- [ ] Migration from V7 with rows in every table; a read-only command on an old store.
- [ ] The catalogue has the 21 measures of C5 and each names its reader. The test that closes the list against the code is
      `xfail(strict=True)` until Task 6.

**Mutations:** the scale of a part; the sign of `lowers`; percentages stored without dividing; `>` to `>=` on the year of `--later-until`.

### Task 3: the kind of company (B)

**Files:** `realestate.py` (new), `esef/scope.py`, `esef/pipeline.py`, `cli.py` (`fetch`), `reasons.py`. Tests: `tests/test_realestate.py`,
`tests/test_kind_cli.py`, `tests/test_esef_scope.py`.

```python
@dataclass(frozen=True)
class Kind:
    kind: str; also: str | None; candidate: dict[str, str] | None
    evidence: dict[str, Any]              # date, owned, development, and the concepts read
    set_by_hand: dict[str, str] | None    # {"reason", "at"}; its judgement id is always 1
class KindError(Exception): code: str     # kind_refused | kind_not_ready
def kind_of(facts: Iterable[RawFact]) -> Kind
def raw_signs(facts: Iterable[RawFact]) -> dict[str, dict[str, str]]   # year -> {concept: value}, closed list of B6
def kind_in(company: Company) -> Kind     # general when the key is missing: the one accessor
```

- [ ] Failing tests with the frozen facts: Merlin; Insur FY2025; Insur with the reports up to FY2024 only (a candidate, not `general` in
      silence); Diageo and Inditex `general` with no candidate.
- [ ] The edges: 0.4999 and 0.5000 owned; 0.0999 and 0.1000 of each.
- [ ] `financial_kind` still refuses banks and insurers, tested before any share, and `--kind` does not lift it.
- [ ] `--kind developer` alone: `kind_not_ready`, and the stored company does not change. Without `--kind-reason`: a usage error. Kept by the next `fetch`;
      `--kind auto` drops it.
- [ ] A `general` company with a candidate is answered with `--kind general` as well as with another kind; both clear the candidate.
- [ ] SEC companies: untouched. `is_financial_sic` stays as it is in this phase.

**Mutations:** `>=` to `>` on each share; joint ventures left out of the second share.

### Task 4: the recorded debt, the block and the cross-checks (C6, C8, D)

**Files:** `metrics/blocks.py`, `metrics/real_estate.py` (new), `metrics/graham.py`, `latest.py`, `analysis.py`, `calc.py` (the grid carries kind and
entries), `printed.py` (the cross-checks), `reasons.py`. Tests: `tests/test_recorded_debt.py`, `tests/test_real_estate_metrics.py`.

```python
# calc.Grid gains the keywords  kind: Kind | None = None, printed: Printed | None = None
Printed = Mapping[int, Mapping[str, Mapping[str, Any]]]      # year -> measure -> entry
def property_operating_result(g: Grid, y: int) -> Val       # one function per id of table D
```

- [ ] The rule of the kind, in `blocks.financial_debt`, **before** `unread_debt` and the `Borrowings` condition: the entry, or
      `total_debt_not_recorded`. Failing tests with frozen facts: Insur FY2024 with a record is 255,305 and not the guard's gap; without it,
      `total_debt_not_recorded` and no name of a concept; Merlin, whose long-term debt has no mapped concept, the same two.
- [ ] Graham's long-term debt and the interim net debt ask for the kind first too; with `adjusted_ev`, one test each, with and without a record.
- [ ] A test walks `src/valor` and fails if a module other than `blocks`, `debtsigns`, `derive`, `graham`, `latest`, `report` (the filter of Task 6) and
      `pdf/assemble` (which only builds lines) names `lt_debt` or `st_debt`.
- [ ] One failing test per id of table D, one per gap, one per «not meaningful»; then the figures of acceptance 1 and 2 of the spec.
- [ ] An item neither recorded nor `absent`: `item_not_recorded:<measure>`. Never an assumed zero.
- [ ] `distributions`: Merlin without the record is the gap `other_distributions_tagged:PaymentsOfOtherEquityInstruments`; Insur is 10,208.
- [ ] `development_return` is 14.7 % for Insur and a gap with `development_one_off_sales` neither recorded nor `absent`. The two records leave 28,606,
      the figure the company prints on the same page.
- [ ] `diluted_shares_growth`: Insur 2023 to 2025, -0.4 % a year; Merlin 2024 to 2025, +10.4 %; one year alone is a gap; a missing year in the middle does
      not matter, and the label has the first and the last.
- [ ] Cross-checks, a test each way, and none stops anything: `tag_sign_differs` (Merlin's revaluation), `tag_amount_differs` (a record 2 % off the tag;
      silent when the tag is absent, as in Insur FY2025), `total_debt_below_tags` (61,000 recorded for Insur FY2024 fires, 255,305 does not;
      Merlin's 4,967,543 against tags of 4,972,361 does not either: 0.1 %).
- [ ] Mixed: `operating_yield` and `result_on_property` answer `mixed_company`; `kind` and `also` swapped give the same block.
- [ ] `RULED_OUT`, one table, for what D5 does not show: `NOT_MEANINGFUL` with `kind_rule`.

**Mutations:** the tagged debt read when a record exists; an item subtracted by the sign of its tag; the depreciation left out; the guard asked before the kind.

### Task 5: restated balances (D, «The restated balance»)

**Files:** `esef/report.py`, `esef/pipeline.py`, `normalise.py`, `basis.py`, `calc.py`, `metrics/growth.py`, `analysis.py`, `reasons.py`. Tests:
`tests/test_esef_report.py`, `tests/test_restated.py`, `tests/test_calc.py`, `tests/test_growth.py`.

```python
# esef/report.py: found, never mixed with the plain facts there
Report.restated: dict[date, tuple[RawFact, ...]]            # only the dates that pass every condition of the spec
# esef/pipeline.py uses it when kind_in(company).kind != "general", after the kind is decided from the plain facts
# calc.Grid
def crossed(self, start: int, end: int, lines: Sequence[str]) -> str | None    # the restated_basis event in between, or None
```

- [ ] Failing test on Insur FY2025: 135 facts recovered on three dates (at the end of 2025 the member has no `Assets`: the plain one closes the sum); `equity_attrib` 275,306, current liabilities 181,806.
- [ ] Not read, one synthetic file each: a member of adjustments **that balance** (assets +100, liabilities +25, equity +75), with a plain `Equity` that differs;
      a date with neither `Equity` nor `Assets` plain; two members that pass; `PreviouslyStatedMember`; no total of assets; a second dimension on the
      fact; a sum that fails; any other concept reported both ways that disagrees. Start from a file that is read and change one thing, so that each test can fail.
- [ ] The same Insur file with the kind `general` recovers nothing, and `fetch --kind` afterwards recovers it.
- [ ] The plain fact wins (equity of 2023: 235,728 and not 235,727).
- [ ] On a recovered date, a concept only an older report has is `not_in_restated_balance`, not the older figure.
- [ ] `restated_basis` in the register, with the lines whose figure of the overlapping year changed. `Grid.average` gives a gap across it for those lines;
      `yoy` and `cagr` take the lines of their series and ask `Grid.crossed`. Failing test: Insur's EBIT 2024 is a gap and not +69 %; a series whose lines
      did not change still grows. A test fails if a growth series of `analysis.py` declares no lines.
- [ ] `ifrs16`, `asc842` and `asc606` keep marking and nothing else: the baseline proves it.
- [ ] With no `total_debt` recorded, net debt of 2025 is still a gap. This is the test that justifies the order.
- [ ] The frozen general companies: the baseline does not move.

**Mutations:** the plain total not required; the kind not asked; `restated_basis` marking a mean and not stopping it.

### Task 6: first page and tables (E)

**Files:** `keyfigures.py`, `report.py`, `references.py`, `cli.py`, `compare.py` (the refusal), `reasons.py`. Tests: `tests/test_keyfigures_real_estate.py`,
`tests/test_report_real_estate.py`.

- [ ] **The tagged debt is left out** (C7): `without_tagged_debt(accounts, kind, printed)` in `report.py`, called in `cmd_report_tables` right after the accounts are prepared, so that
      `accounts_tables`, `restatements_tables`, `restated_figures` and `build_references` get the filtered ones. **Assert on ids, never on the absence of a figure**: the
      tables print millions with one decimal, the references keep `"35070000"` and the restatements have no figure, so «35,070 is not there» passes with no filter.
      Failing test on `report-tables --run` for Insur, for each of `st_debt`, `lt_debt`, `lt_debt_current`, `st_borrowings_total`, `st_borrowings_other`,
      `commercial_paper`: no `line.<id>` in the references; no row of a table, and no name in «Sin dato en ningún año», with its Spanish label (`label_es`); no such
      `line_item` in `judgements.restatements`. Merlin, the same.
- [ ] **The control, in the same test**: Insur with `--kind general` has the six `line.<id>`, the three rows with a value and, in 2024, `"35070000"`
      («35,1») and `"25989000"` («26,0»). It has **no** restated debt line, frozen or not (checked on 2026-12-22), so the restatements need their own control:
      accounts made by hand with `lt_debt` flagged `restated` give one entry and one row as `general`, and none for the other kinds.
- [ ] The sentence is there with «235,1» and «255,3», and with «sin anotar» when a year has no record.
- [ ] The two plans of eleven rows with their exact labels, each row present and as a dash with its reason, and the twelfth only when `nav_per_share` is
      recorded. Row 1 prints the basis and the appraiser. The general plan does not move.
- [ ] The seven fixed sentences, present and absent, written with the figures as the engine prints them: the one of the later event with Insur
      («28,3», «2030» and «40,3 %»), the one of the two net debts with Insur («137,3» and «151,3») and with Merlin («3.742,6» and «3.752,6»). Its second
      part, on row 2, is absent when that year has no `ltv`.
- [ ] Row 1 with `--holders all` says that minorities are inside; with `parent` it does not.
- [ ] `metrics_real_estate` and `printed_measures` in `TABLE_ORDER` and `METRIC_GROUPS`; ids for every cell; the new namespace
      `printed.<measure>:<year>`. The parts and the definition are printed.
- [ ] `kind_undecided` stops `report-tables` while there is a candidate; `kind_not_comparable` in `compare`.
- [ ] The baseline does not move. The `xfail` of Task 2 goes.

**Mutations:** one of the six debt lines left in; the sentence without its year.

### Task 7: judgements, interrogation, delivery (F)

**Files:** `judgements.py`, `delivery.py`, `runfile.py`, `interrogation.py`, `auditcopy.py`, `template.py`, `cli.py`. Tests:
`tests/test_interrogation_real_estate.py`, `tests/test_check_delivery.py`, `tests/test_audit_copy.py`.

- [ ] `run["kind"]`, `run["judgements"]["company_kind"]` and `["printed_measures"]`. A run without them reads as general: the notes already delivered
      stay valid.
- [ ] Mandatory items: `company_kind` id 1; `printed_measures` ids 1 to 3, fixed by group, so that a removal never moves a turn.
- [ ] A verdict `no_respaldada` on a group names the measures that fall; still active, `printed_measure_not_removed`. `company_kind_not_removed` needs a
      fetch; the measures go in `NO_FETCH`.
- [ ] The audit copy writes `sources/printed-measure-<id>.txt` with every page the entry cites.
- [ ] The judgement keys of F1 by kind, refused in a note of a general company.

### Task 8: the skill, the documents and the acceptance

**Files:** the drafts moved as their `README.md` says; `contract.toml`, `SKILL.md`, `plugin.json`, `marketplace.json`, `README.md`,
`docs/PENDIENTES.md`, a decision under the next free number; `tests/test_skill_real_estate.py`, `tests/test_acceptance_real_estate.py`.

- [ ] Every command, option, field, code and id of the moved text exists: the contract tests decide.
- [ ] No sentence of twelve words or more appears in two files of the skill.
- [ ] Criteria 1 to 8 of the spec through the command line. The records use small PDFs made for the test, with the passage and page of the original;
      the docstring cites the document.
- [ ] `docs/PENDIENTES.md` gets the three later phases of the spec, one line each.

### Task 9 [controller]: two paid notes

- [ ] Merlin and Grupo Insur (`--kind developer --also property_owner`), whole workflow, `check-delivery` clean, read by Josemi before the
      description of the installed skill is widened. About 17 records for Merlin and 23 for Insur.

## Later phases

Not planned here; each starts with its own spec review. What is known is in the spec.

- **Phase 2:** US property owners (Realty Income, Agree, Kite, FRP): SIC rules, cost model, FFO, preferred equity, maturities.
- **Phase 3:** pure developers (KB Home and Tri Pointe; Persimmon and Neinor): interest in cost of sales, the cycle, land creditors.
- **Phase 4:** `valor compare` for companies of the same kind and valuation basis.

## Review focus

1. A zero that should be a gap, above all in the three items of the operating result.
2. Any path that still shows a tagged debt of these companies, or that turns a recorded one into the gap of the debt guard.
3. A ratio with two perimeters: consolidated over proportional, or one business over the group.
4. A figure at fair value beside one at cost, or a restated balance beside one as published.
5. Anything that moves in the report of a general company.
