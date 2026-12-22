# value-analyst: property owners and residential developers

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer and one
> reviewer per task). Steps use checkbox (`- [ ]`) syntax. A task marked **[controller]** is not for a subagent:
> it needs the network, the SEC contact in the configuration, or money.

**Goal:** `valor` analyses property owners and homebuilders with figures that mean something for them, and
stops giving a homebuilder a debt of zero.

**Spec:** `docs/superpowers/specs/2026-12-22-real-estate-design.md` (binding; its section letters are used here).

**Architecture:** Six pieces, in the order they land: the debt fix (`chart.toml`, mappings, `derive.py`,
`blocks.py`); the new lines, with an optional `kinds`; `kind.py`, called by both pipelines; printed measures
(`printed.py` over a shared `pagequote.py`); two metric modules plugged into `analyse`; and the report, key
figures, comparison, interrogation and skill that read them.

**Tech stack:** what the repository has. No new dependency.

**What this plan does not do:** a portfolio value of the engine's own, a mid-cycle profit, proportional joint
ventures, mortgage REITs, funds, agencies.

## Before the first task

- Josemi answers J1 to J10 of the spec. Only J4 blocks Task 1. J1, J3 and J9 block Tasks 12 and 13; J5 to J8
  block Tasks 7 to 10 only if he departs from the recommendation; J10 blocks Task 15.
- Plan 10 is merged: Tasks 9, 10, 12 and 13 touch the files it touches. Rebase and re-read them first.

## Global constraints

- TDD: the failing test first. The keys the store, the run file and `contract.toml` have today never change
  meaning; new ones are added.
- Every task closes with the whole suite, in the background (it takes 30 to 40 minutes), and
  `.venv/bin/ruff check .` (110 columns):
  `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/re-<task>`
- `tools/mutations.toml` is append-only. Each task adds rows under its own name (`re-1`, `re-2`, ...), and sees
  each one killed by an assertion with `tools/mutate.py --task`.
- Every new derived name goes into `DERIVED_NAMES_ES` and every new reason or note into `FAMILIES`
  (`reasons.py`); `tests/test_reasons.py` closes both lists.
- **A company of kind `general` changes by not one byte** outside version stamps, except for the debt cases
  Task 1 lists. The pinned digests are the proof: a digest that moves is explained line by line in the report.
- A concept is mapped only when Task 0 found it in a frozen file, or with a J and a comment that says «taxonomy
  only». Nothing is mapped from memory.
- No network and no pip in a subagent's task. No golden file is edited by hand.

## Order and parallel work

```
0 ── 1 ── 2 ── 3 ──┬── 8 ──┬── 9 ───┐
4 ── 5 ────────────┤       ├── 10 ──┼── 13 ── 14 ── 15
        2 ── 6 ────┤       └── 11 ──┤
        2 ── 7 ────┘   3, 5 ── 12 ──┘
```

- In parallel from the start: 4 with 0 and 1. After 2: 3, 6 and 7 with each other and with 5.
- Shared files: `reasons.py` (each task appends its block; the second to merge rebases), `cli.py` (1, 3, 5, 12:
  never two at once), `report.py` (10 only; 9 lives in `keyfigures.py`; 11 in `compare.py`).
- Task 1 can be merged and used alone. **It bumps the chart, so every stored company answers `stale_data` until
  it is fetched again**; Task 2 bumps it a second time. If Josemi prefers one round of fetches, merge 1 and 2
  together.

## Sizes

Lines are estimates for code and tests together.

| Task | Files of `src/` | Lines | Model |
|---|---|---|---|
| 0 captures | none (tools, golden) | 150 | controller |
| 1 debt | 8 | 500 | sonnet |
| 2 lines | 6 | 450 | sonnet |
| 3 kind | 6 | 550 | sonnet |
| 4 pagequote | 2 | 250 | sonnet |
| 5 printed measures | 5 | 900 | sonnet |
| 6 owner metrics | 2 | 700 | sonnet |
| 7 developer metrics | 2 | 650 | sonnet |
| 8 analysis | 3 | 350 | sonnet |
| 9 first page | 2 | 500 | sonnet |
| 10 report | 3 | 700 | sonnet |
| 11 comparison | 2 | 250 | sonnet |
| 12 interrogation | 7 | 600 | sonnet |
| 13 skill and docs | none (plugin, docs) | 500 | sonnet |
| 14 acceptance | none (tests) | 350 | sonnet |
| 15 two paid notes | none | - | controller |

About 7,400 lines, 14 implementer tasks and two of the controller.

---

### Task 0 [controller]: freeze the companies

**Files:** `tools/capture_golden.py`, `tools/capture_esef.py` (their lists only), `tests/golden/<ticker>/`,
`tests/golden/esef/`, `tests/golden/SOURCES.md`.

- [ ] SEC: Realty Income, Agree Realty, Kite Realty, D.R. Horton, Tri Pointe, KB Home, FRP Holdings. ESEF: Merlin,
      Neinor (FY2024, and FY2025 if the register has it), Persimmon. Take the CIK from `valor find` or from the
      filing; the spec's research used 917251 Agree, 1286043 Kite, 1561680 Tri Pointe, 795266 KB Home, 844059 FRP.
- [ ] Submissions header only, for the refusals: one mortgage REIT, one real-estate agency.
- [ ] Write down the SIC of each company (the spec's table is from memory except 6500) and correct section B3 of
      the spec if one differs.
- [ ] For every concept marked T in section C, say whether a frozen file uses it. D.R. Horton's debt, inventories
      and interest concepts and Realty Income's income statement were **not** read as tags for the spec: list them.
- [ ] If the register does not hold a filer, freeze the package of its own website and say so in `SOURCES.md`.

**Done when** `tests/test_golden_sources.py` passes and the spec's concept table has no unchecked row that a
frozen company needs.

### Task 1: a debt that is not read is never zero (C6 to C8)

**Files:** `data/chart.toml`, `data/mapping_us_gaap.toml`, `data/mapping_ifrs.toml`, `data/labels_es.toml`,
`src/valor/debtsigns.py` (new), `derive.py`, `calc.py`, `metrics/blocks.py`, `metrics/graham.py`, `latest.py`,
`analysis.py`, `compare.py`, `pipeline.py`, `esef/pipeline.py`, `reasons.py`. Tests: `tests/test_debt_signs.py`,
`tests/test_derive.py`, `tests/test_blocks.py`, `tests/test_chart*.py` (the count of 99 and the versions).

**Interfaces:**

```python
# debtsigns.py, on the model of adjustments.possible_adjustments
def debt_signs(raw: list[RawFact], chart: Chart, mapping: Mapping, labels: YearLabels,
               extensions: Sequence[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    """Fiscal year -> [{"concept", "source": "standard" | "extension"}]: instants other than zero whose
    name says debt and that no line reads."""
# calc.Grid gains the keyword  debt_signs: Mapping[str, Sequence[Mapping[str, str]]] | None = None
# and  def debt_signs(self, year: int) -> list[str]
# derive.py gains  _debt_unclassified(by_line, template) -> Fact | None  and  _ifrs_debt(by_line, template)
```

**Rules:** `st_debt` and `lt_debt` that are tagged always win. `debt_unclassified` = `debt_total_reported`, else
the sum of `senior_notes`, `secured_debt`, `unsecured_debt`, `loans_payable`, `credit_line` and the short-term
borrowings. It is never a total plus parts. `financial_debt` reads it only when `lt_debt` is `not_tagged`.

- [ ] Failing tests on `Grid`, one figure each: KB Home (`NotesAndLoansPayable` 1,893,258) gives 1,893,258 and not
      0; Tri Pointe (456,468 + 647,586 + 90,570) gives 1,194,624; Merlin's four concepts give 4,972,361; Agree
      gives 2,974,228 with a J and `debt_may_miss:LineOfCreditAndCommercialPaperNotes`; Neinor 2024 is the gap
      `debt_concept_unread:DeudasConEntidadesDeCredito`.
- [ ] `InterestExpense` tagged 0 and `InterestCostsIncurred` above 0, no debt concept: a gap, not a zero.
- [ ] A total and its parts tagged together: the total, once. A filer with `LongTermDebt` and
      `LongTermDebtNoncurrent` (Apple): the figure of today and no note.
- [ ] A company with no debt, no interest and no sign of either: 0 with its J, as today.
- [ ] `graham._long_term_debt`, `latest._balance` and `compare` use the same guard: one test each.
- [ ] The override path: an override of `lt_debt` to the extension clears the note.
- [ ] The dimensioned or note-level value of a debt concept (a single bond) is not a sign: only the facts of
      the whole company, on the balance dates.
- [ ] Versions: chart and US mapping `2026.7`, IFRS mapping `2026.10`. Capture the reports of all the frozen
      companies before and after, and list every figure that moved.

**Mutations:** drop the guard; add the total to the parts; read `debt_unclassified` when `lt_debt` is tagged; ignore
interest incurred.

### Task 2: the chart lines (C table, C1 to C5, C9)

**Files:** the four data files, `chart.py` (`ChartLine.kinds: tuple[str, ...] = ()`), `report.py`
(`accounts_tables` only), `cli.py` (`accounts`, `unknowns` through the same filter). Tests:
`tests/test_property_lines.py`, `tests/test_chart_closure.py`, `tests/test_labels.py`.

- [ ] Failing test: `kinds` accepts only `property_owner` and `developer`; an unknown value is a `ChartError`.
- [ ] One test per line with the concept and the figure of a frozen company, sign included
      (`IncreaseDecreaseInInventories` is an outflow when positive).
- [ ] `RealEstateInventoryCapitalizedInterestCosts` appears in no mapping (a test that reads the files).
- [ ] An ordinary company's `accounts` output, tables and `unknowns` are byte for byte today's: the filter is
      `line.kinds and kind not in line.kinds`, in one function used by the three.
- [ ] `inventories` candidates in the order of C1; the closure table of `test_chart_closure.py` names the reader
      of each new line (Tasks 6 and 7 are the readers: mark them «read by re-6 / re-7» and close it there).
- [ ] Merlin tags its cash flow as `CashFlowsFromUsedInOperatingActivitiesContinuingOperations` (and investing,
      financing): add the three as later candidates of `cfo`, `cfi` and `cff`, with a J. The tests that say the
      carve-out filers do not reach them stay green.
- [ ] Versions: chart and US mapping `2026.8`, IFRS mapping `2026.11`.

### Task 3: the kind of company (B)

**Files:** `src/valor/kind.py` (new), `data/kinds.toml` (new: SIC lists, shares, mortgage concepts), `sec/client.py`,
`pipeline.py`, `esef/scope.py`, `esef/pipeline.py`, `cli.py` (`find`, `fetch`), `overrides`-like persistence in
`company.detail`. Tests: `tests/test_kind.py`, `tests/test_kind_cli.py`, `tests/test_sec_client.py`,
`tests/test_esef_scope.py`.

**Interfaces:**

```python
@dataclass(frozen=True)
class Kind:
    kind: str                    # general | property_owner | developer
    also: str | None             # the second business, share >= 0.10
    candidate: str | None        # what the engine suspects and cannot say
    evidence: dict[str, Any]     # {"sic", "concept", "share", "date", "second_share"}
    set_by_hand: dict[str, str] | None  # {"reason", "at"}; its judgement id is always 1

class KindError(Exception): code: str    # mortgage_reit | kind_undecided | kind_refused

def kind_of(facts: Iterable[RawFact], *, sic: str | None, standard: str) -> Kind
def sic_scope(sic: str | None) -> str    # "general" | "property" | "builder" | "refused"
```

`company.detail["kind"]` holds the dataclass as JSON; a company without the key is `general` (one accessor,
`kind_in(company)`, used by everybody). `is_financial_sic` stays and answers for `sic_scope(...) == "refused"`.
Errors at the command line: `mortgage_reit` and refused kinds keep exit code 3 and the code `out_of_scope` with a
`kind` field in the error; `kind_undecided` is a new code with exit code 2, naming `--kind`.

- [ ] Failing tests for every row of the table of B3 and for B4, with the frozen facts; the shares at 0.4999 and
      0.5000 and at 0.0999 and 0.1000.
- [ ] The latest annual balance only: an older year in which the share was larger does not count.
- [ ] `--kind developer` without `--kind-reason` is a usage error; with it, it is kept by the next `fetch`, and
      `--kind auto` drops it. It does not lift a refusal (one test per refusal).
- [ ] Persimmon and Neinor: `general` with `candidate: "developer"`. A frozen ordinary company: no `candidate`,
      and its output unchanged except the new key.
- [ ] `find`: `in_scope` and `kind_hint` for 6798, 6512, 6531, 1531 and 6022.

**Mutations:** `>=` to `>` on each share; the mortgage test after the owner test; `--kind` that lifts a refusal.

### Task 4: one home for the page and quotation checks (E5)

**Files:** `src/valor/pagequote.py` (new), `owncash.py`, `sharecount.py` where they share it. Tests:
`tests/test_pagequote.py`; `test_owncash.py` and `test_sharecount.py` stay as they are and green.

```python
class PageQuoteError(ValueError): code: str   # not_a_pdf, page_out_of_range, no_text_layer, quote_not_on_page,
                                              # value_not_quoted, quote_too_short
def printed_values(text: str) -> set[Decimal]             # moved, re-exported by owncash
def check_page(pdf: Path, page: int, quotes: Sequence[str], printed: str) -> None
def check_filing(source: Source, quotes: Sequence[str], printed: str) -> None   # over citations.verify
```

- [ ] A pure move first, with no test changed; then `check_filing`, for the HTML of a stored 10-K, with the
      passages of a frozen filing.
- [ ] A percentage («98.9 %», «98,9%»), a per-share figure («€ 15.36»), a multiple («4.4x») and years are read by
      `printed_values`; a page number or a year standing beside the figure is not taken for it.

### Task 5: `valor printed-measure` (E)

**Files:** `src/valor/printed.py` (new), `data/printed_measures.toml` (new), `store.py` (`SCHEMA_V8`), `cli.py`,
`documents` retention where `own_cash` is looked up (`owncash._pointed_at`, `store.py`). Tests:
`tests/test_printed.py`, `tests/test_printed_cli.py`, `tests/test_store_v8.py`.

```sql
CREATE TABLE printed_measure (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL, measure TEXT NOT NULL,
  fiscal_year INTEGER NOT NULL, value TEXT NOT NULL, printed TEXT NOT NULL, scale TEXT NOT NULL,
  source_kind TEXT NOT NULL CHECK (source_kind IN ('pdf','filing')), source TEXT NOT NULL, page INTEGER,
  quotes TEXT NOT NULL, definition TEXT, definition_page INTEGER, reason TEXT NOT NULL,
  cross_check TEXT, created_at TEXT NOT NULL, removed_at TEXT);
CREATE UNIQUE INDEX printed_measure_one ON printed_measure (company_id, measure, fiscal_year)
  WHERE removed_at IS NULL;
```

```python
@dataclass(frozen=True)
class MeasureDef: id: str; label_es: str; unit: str; group: str; needs_definition: bool; kinds: tuple[str, ...]
@dataclass(frozen=True)
class PrintedMeasure: ...; def as_entry(self) -> dict[str, Any]
def load_catalogue() -> dict[str, MeasureDef]
def add_measure(store, *, company_id, measure, fiscal_year, value, scale, quotes, definition, reason, facts, kind,
                source, today, ...) -> PrintedMeasure
def remove_measure(store, company_id, measure_id, *, now=None) -> PrintedMeasure
def measures_for(store, company_id, *, include_removed=False) -> list[PrintedMeasure]
def with_printed(company, rows) -> Company     # detail["printed_measures"][year][measure] = entry
```

Codes: `printed_measure_unknown`, `_wrong_kind`, `_year_not_stored`, `_exists`, `_not_found`, `_not_quoted`,
`_no_definition`, `_scale`, `_out_of_range`, `_tagged` (the chart already reads this figure in that year), and those
of `pagequote` with the prefix.

- [ ] Failing tests: recorded, listed, removed, refused twice; nothing written when any check fails.
- [ ] A quotation that prints the figure of another measure is not detected by the engine: the answer of the command
      repeats measure, label, definition and passage, so the auditors can. A test pins the answer's keys.
- [ ] Range and cross-checks of E4, each with a case on both sides. `epra_nta_ps` recorded with a scale of millions is
      refused by `_scale`.
- [ ] Migration from a store of V7 with rows in every table; a read-only command on an old store still works.
- [ ] Every entry of the catalogue says its reader (`read_by`: a metric, a first-page row or a judgement key of G1). A
      test closes the list against the code, marked `xfail(strict=True)` until Task 10.

### Task 6: owner metrics (D, first table)

**Files:** `src/valor/metrics/property.py` (new), `reasons.py`. Tests: `tests/test_property_metrics.py`.

```python
Printed = Mapping[int, Mapping[str, Mapping[str, Any]]]     # year -> measure -> entry
def cost_model(g: Grid) -> bool                              # fair_value_gains tagged in no year
def recurring_operating_result(g: Grid, y: int) -> Val       # ... one function per id of the table
def ffo_bridge(g: Grid, y: int, printed: Printed) -> dict[str, Val]
def property_ev(g: Grid, y: int, m: Market) -> Val           # and the yields of the market list
```

- [ ] One failing test per id with a round company made by `tests/factories.py`, one per gap, one per «not
      meaningful».
- [ ] Four real companies by hand: Agree FFO 442,676 and operating result 586,159; Kite FFO 431,837 and
      operating result by the path without EBIT 583,396; Merlin FFO 282,970 and operating result 399,472; Realty Income FFO
      about 3,876.5 M USD (the exact figure comes from the frozen file of Task 0).
- [ ] Merlin's depreciation (5,037) is **not** added to its FFO; Agree's is.
- [ ] Revaluations of a loss year have the right sign (Merlin 2024: a loss of 1,067).
- [ ] The year of a split: `ffo_ps` goes through the per-share guard.

**Mutations:** depreciation added in the fair-value model; the sign of `fair_value_gains`; preferred dividends taken
twice; associates left in both sides of the yield.

### Task 7: developer metrics (D, second table)

**Files:** `src/valor/metrics/development.py` (new), `reasons.py`. Tests: `tests/test_development_metrics.py`.

- [ ] As Task 6. By hand: Tri Pointe pre-interest profit 408,379, return on inventory 12.9 %, cover on incurred 5.0;
      Persimmon `cfo_before_inventory` 619.6 M and net debt with land creditors 506.4 M; Neinor 2025
      pre-interest profit without the 93.7 M (its interest in cost of sales is printed or a gap, never a zero).
- [ ] `interest_in_cost_of_sales` untagged with `interest_incurred` known: a gap. Both untagged: zero with a J.
- [ ] The windows: 4 years give a gap, 5 a figure, and the label carries the years.
- [ ] `cycle_payout` negative (more shares issued than distributed) is a figure, not a gap.
- [ ] `land_years_*` with homes closed of zero: not meaningful.

### Task 8: into the analysis

**Files:** `analysis.py`, `metrics/market.py` (the yields), `cli.py` (`with_printed` beside `with_own_cash`).
Tests: `tests/test_analysis_real_estate.py`.

- [ ] `analyse(...)` adds `kind`, and the blocks `property` and `development` (with `market.property` and
      `market.development`) only for the kinds of the company, `also` included. A general company's JSON gains only
      `kind`.
- [ ] A new `rule` status for the figures of «What stops being shown»: the cell exists, has no value and its reason is
      `kind_rule:<kind>`; it is `NOT_MEANINGFUL`, so `is_rule` treats it as a rule and `unknowns` leaves it out.
      It is applied in one table (`RULED_OUT: dict[str, frozenset[str]]`), not in each metric.
- [ ] Mixed company: both blocks.

### Task 9: the first page (F1, F2)

**Files:** `keyfigures.py`, `report.py` (`summary_figures` only). Tests: `tests/test_keyfigures_real_estate.py`.

- [ ] `key_rows` picks its plan by `analysis["kind"]`; the general plan does not move (pinned rows).
- [ ] Every chain of F1, both the preferred measure and each fallback, with its exact label.
- [ ] The dash of J7 for an owner at cost, with its sentence.
- [ ] The four fixed sentences, present and absent.

### Task 10: tables (F3, D «what stops being shown»)

**Files:** `report.py`, `references.py`, `reasons.py`. Tests: `tests/test_report_real_estate.py`,
`tests/test_references.py`, `tests/test_no_raw_codes.py`.

- [ ] `metrics_property`, `metrics_development`, `printed_measures`, `ffo_bridge` in `TABLE_ORDER` and
      `METRIC_GROUPS`; ids for every cell in `references.py`: `metric.<id>:<year>` and
      `market.<id>` as today, and the new namespace `printed.<measure>:<year>`.
- [ ] No table in the run of a general company: the digests of the frozen reports do not move.
- [ ] `printed_measures` prints the definition; a test fails if a row has none where D asks for it.
- [ ] Labels say «a valor de tasación» or «a coste» wherever the spec asks.
- [ ] The strict `xfail` of Task 5 is removed: the catalogue is closed.

### Task 11: comparison (F4)

**Files:** `compare.py`, `cli.py` (peers). Tests: `tests/test_compare_real_estate.py`.

- [ ] Rows by kind of the main company; a peer of another kind answers `not_covered` with `other_kind`.
- [ ] Two owners, one at cost and one at fair value: the rows whose base differs show the figure of each with its
      base and no ranking.

### Task 12: judgements, interrogation, delivery (G1, G4)

**Files:** `judgements.py`, `delivery.py`, `runfile.py`, `interrogation.py`, `auditcopy.py`, `template.py`, `cli.py`.
Tests: `tests/test_interrogation_real_estate.py`, `tests/test_check_delivery.py`, `tests/test_audit_copy.py`.

- [ ] `run["kind"]` and `run["judgements"]["printed_measures"]` and `["company_kind"]`. A run without those keys is
      read as a general one: the notes already delivered stay valid.
- [ ] Mandatory items: `company_kind` (id 1) when set by hand; `printed_measures` with ids 1 to 3, one per group that has
      a measure. The ids are fixed by group, so removing a measure never moves a turn.
- [ ] `_judgement_page` of a group accepts any page of the measures in it; the audit copy writes
      `sources/printed-measure-<id>.txt` for each PDF page and rewrites the paths of the copied store.
- [ ] A verdict `no_respaldada` on a group names the measures that fall (`falls: [ids]`, at least one); with one of
      them still active, `printed_measure_not_removed`; a kind that falls and stays, `company_kind_not_removed`. Only the measures go in
      `NO_FETCH`.
- [ ] The judgement keys of G1: required by kind, refused in a note of a general company.

### Task 13: the skill and the documents

**Files:** everything of `docs/superpowers/drafts/real-estate/` moved to its place as its `README.md` says;
`plugin/skills/value-analyst/contract.toml` (version, commands, fields, codes), `SKILL.md`, `templates/`,
`references/`, `plugin/agents/*.md`, `plugin.json`, `marketplace.json`, `README.md`, `docs/PENDIENTES.md`, a decision
under the next free number. Tests: `tests/test_skill_real_estate.py` and the closed lists of the plugin tests.

- [ ] Every command, option, field, code and figure id named in the moved text exists: the contract tests decide.
- [ ] The words of shared rules are not repeated in the two new references (a test: no sentence of twelve words or more
      appears in two files of the skill).
- [ ] The old text says nothing false any more: «non-financial company», «property companies are out of scope».
- [ ] The installed copy is refreshed by the controller, not by the implementer.

### Task 14: acceptance

**Files:** `tests/test_acceptance_real_estate.py`.

- [ ] Criteria 1 to 11 of the spec on the frozen companies, one test each, through the command line and not through
      the functions. A criterion that needs a printed measure uses a small PDF made for the test with the passage and
      page of the original, and its docstring cites the document.
- [ ] A figure of the spec that the frozen files contradict is not adjusted to pass: stop and report it.

### Task 15 [controller]: two paid notes

- [ ] Merlin and D.R. Horton (J10), whole workflow, `check-delivery` clean, read by Josemi before the skill's
      description is widened in the installed copy.

## Review focus

1. A zero that should be a gap: any `opt` of tables D that the spec does not list.
2. A figure at appraisal value compared with one at cost.
3. Double counting: joint ventures (result and EV), preferred equity (temporary equity and `preferred_equity`),
   land creditors (payables and debt), a total of debt and its parts.
4. Anything that moves in the report of a general company.
5. A printed measure shown without its definition.
