# value-analyst: banks that live from lending (banks, phase 2: 2a engine, 2b skill)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer and one
> reviewer per task). Steps use checkbox (`- [ ]`) syntax.

**Goal:** `valor fetch <LEI> --kind bank` answers for a lender of the EU or the EEA: a candidate is checked, its
figures are read from the tags or recorded from the page, its metrics and report are the bank's, its note is
checked by rules of its own, and the skill writes it. 2a builds the engine while `bank` still answers
`kind_not_ready`; 2b adds the guide, the template and the auditors, and opens it.

**Spec:** `docs/superpowers/specs/2026-12-26-banks-design.md`.
**Depends on:** `docs/superpowers/plans/2026-12-27-financials-shared-base.md`, all its tasks merged before
Task 1.

**Architecture:** the base gives a bank its row in `kinds.SPECS`, the candidate, the recorded figures, tangible
book, PER and payout, and the breaks. This plan adds: `valor/banktags.py` (a closed list of tagged figures kept
in `company.detail["bank"]`), `valor/metrics/bank.py` (the block: one formula per measure), `valor/bank.py` (the
check, registered in `cli.KIND_CHECKS`), `valor/pdf/register.py` (the CNMV's tagged page printed to a PDF),
`valor/docmarks.py` (what is said of a document), the bank's rule-out table, first page and report tables,
`valor/banknote.py` (rule 8 of `check-note`), and the skill text.

**Tech stack:** Python 3.11+, SQLite, PyMuPDF, WeasyPrint, lxml, pytest, ruff (110 columns).

## Rulings needed

Each is decided here the prudent way; say otherwise before the task named.

1. **«From phase 1 only this test names a bank»** (Phase 0; the base plan's ruling 1 left it here). No company is
   named a bank without a person: the tags keep refusing what they refuse today, and the refusal is lifted only
   for a company whose `--kind` of this fetch, or else whose stored kind or candidate, is the kind the tags found.
   `--kind general` never lifts it. Once `bank` is open, every bank refusal asks for `--kind bank`, not only the
   one of the interbank lines: the program cannot tell a lender from the rest before it stores (Task 2).
2. **The tagged figures of a bank are a closed list in `company.detail["bank"]`**, written only for a bank or a
   candidate, so that no other company changes. Two different values of one tag in the latest filing that gives
   it are `conflict`, and a conflict counts as absent (Task 1).
3. **Record over tag.** A recorded figure wins over its tag. A record without its perimeter is no figure: the
   base's `blocks.recorded` answers `record_without_qualifier:perimeter`. `customer_loans` is never read from a tag (the tag holds bonds at some banks). `Revenue` is never read
   for gross income: only `GrossProfit` or the record (the spec allows `Revenue` once «confirmed on page», which
   is exactly what the record is). Two impairment tags that disagree are a gap, not the larger one (Tasks 1, 4).
4. **No tag for discontinued operations or held for sale means there is none**; a tag in conflict is a gap. The
   spec does not say what an untagged sale is: the report cannot see it (Task 4).
5. **Administrative expense without tagged depreciation is no cost figure** (`operating_costs` is then asked
   from the page), not the administrative expense alone (Task 4).
6. **`--unquantified <place>@<page>` only goes with quantified `--part`s**: a year where no levy has an amount is
   not recorded, and `--absent` with `--unquantified` is refused. Levies are magnitudes: a part is typed without
   a sign, whether the page prints the charge in brackets or not (Task 3).
7. **CET1, RWA, the printed CET1 ratio and NSFR are dated at the fiscal close** (`as_of_close`): a later
   quarter's figure is refused, not put beside December's balance (Task 3).
8. **The three bad-loan figures carry `--base` and must agree on it**; a printed ratio that the two printed
   amounts contradict is a gap; when one amount is missing the ratio is shown unchecked (Task 4). The same for
   CET1 (`--rules`, `--as-of`) and coverage.
9. **The check.** Loans are asked at both closings (cost of risk needs the mean); insurance liabilities only at
   the last; loans ≥ 40 % of assets is read at the last closing and net interest ≥ 50 % of gross income on the
   mean of the two years; a gross income of zero or less is refused; the 15 % limit is read before the 3 % one
   (Task 5).
10. **A new command, `valor register-print <address> [--file <saved page>] [--accounts parent]`**, is the helper
    the spec asks for. **A mark of a document** (our print, parent-only, replaced) is a new table keyed by the
    hash of the PDF (`SCHEMA_V14`), set by `register-print`, `pdf-fetch --accounts parent` and
    `valor pdf-mark <pdf> parent|replaced`, and printed as a footnote of every figure read in that document. A
    group figure from a parent-only document needs `--group-quote` and `--group-page` (Tasks 6 and 7).
11. **What the bank rules out** is one table in `kinds.py` (Task 8), and the report says why in one paragraph
    for all of it rather than a reason per row. Its rows say «en un banco:» (Task 9).
12. **`tagged_debt` is false for a bank but its debt lines are not hidden** from the accounts: that hiding is for
    property companies, whose total debt is recorded (`debt_lines_hidden`, Task 8).
13. **The bank's market figures**: PER on the owners' profit after the AT1 coupon over the shares at the close;
    price / book is price / tangible book; the enterprise values and the yields are ruled out (Task 8).
14. **Graham**: size and liquidity are «No aplicable», with their count in the summary line; EPS is recomputed
    (the tagged one may be in another unit and holds the coupon); dividends come from the record (Task 8).
15. **The sentence about a business for sale** prints its amount only when a discontinued result is tagged
    (Task 9).
16. **No mean over several years in the block.** Every figure of two years goes through `Grid.average` or
    `Grid.crossed`, the two report sentences that compare years included: the base says a window mean does not
    look at the breaks, so the block computes none (Tasks 4 and 9).
17. **Rule 8 of `check-note`** reads references, never words: a «definition or basis» is a paragraph with a
    `[cita: …]` or a verified `[dato: …]`; `rote` (computed here) needs none; price to book is
    `market.price_book`; a break is crossed when one paragraph uses two years of one figure on both sides of it
    (Task 10).
18. **Acceptance within the spec's tolerance.** ING's CET1 headroom is 13.08 − 11.03 = 2.05 points from the
    documents; the spec prints +2.1. The test asserts the computed figure within 0.1 point (Task 4).
19. **Version.** Opening the kind bumps the contract to `2026.10` and the plugin to `0.6.0` (Task 14); use the
    next free number if the base or another plan took one.
20. **The tags find a sale only as section D says** (a discontinued result, or assets held for sale over 1 %):
    either one gaps the ratios of income over an average balance. Section G also names breaks found «by the tags»,
    and the base plan's «Later phases» hands them to this plan, but no tag says merger or purchase: those are
    recorded with `basis-reading perimeter` by the session (Tasks 4 and 10).
21. **A bank has no PER on the last twelve months** (`valor latest`): `per_cap_ltm` is the gap
    `ltm_coupon_unknown`. The general figure is the capitalisation over a profit that still holds the AT1
    coupon, and no half-year gives the coupon (Task 8).
22. **Tangible book plus dividends stays across a merger and is a gap across a restatement of equity** (a
    restated basis or IFRS 17 on `total_equity`). Section G says figures per share stay across a merger and says
    nothing of a restatement (Task 4).

## What this plan assumes of the base plan

It was written against `2026-12-27-financials-shared-base.md` as of `f7be934` (corrected after its review) and
tried on a trial merge of `main`, `feat/sotp`, `feat/ffo` and that plan. The later `058ba40` only lets the
rounding of three figures pass in the test of `intangibles_conflict`. Check each point before Task 1; if one is
not so, keep the meaning and say it in the task's report.

1. «Interfaces for the two next plans» exist as written: `kinds.KindSpec`/`SPECS`/`NOT_READY`/`LATER_INSURERS`,
   `cli.KIND_CHECKS`, `add_printed_measure(..., absent, kind, qualifiers)`, the measure keys `places`, `absent`,
   `qualifiers`, `as_of_close`, `groups`, `metrics/equity.py`, `breaks.py` and `breaks.PLANNED`, the `perimeter`
   reading, and `FIRST_PAGES`.
2. `KindSpec.intangibles_total` is true for a bank, and `equity.tangible_equity` takes off
   `equity.intangibles`: the tagged total, or goodwill plus the other intangibles, or the one that is tagged
   (notes `intangibles_without_goodwill` and `intangibles_without_other`; gaps `intangibles_not_read` and
   `intangibles_conflict`). The test data gives each bank's total as the line `other_intangibles`: the values
   asserted are the same, and no test of this plan asserts those notes.
3. A gap of a figure used by another arrives nested (`missing_input:x@y(gap)`): the tests compare with `in`
   wherever that happens.
4. The base's Task 3 already lets a matching `--kind` through the refusal by tags, inline in
   `esef/pipeline.py`. Task 2 replaces that condition with `scope.let_through` and its tests: keep **one**
   implementation.
5. `equity.grid_raw(detail)` is the `raw=` of a `Grid`, with `detail["real_estate"]` and
   `detail["intangibles_total"]`. Task 4a adds `detail["bank"]`; every `Grid` that reads a bank's figures takes
   it. `compare.py` is not touched: it refuses every kind but the general one before it builds a `Grid` (the
   peers of a bank are a later phase).
6. `shares_outstanding` in parts needs exactly one part with no place and at least one `/treasury`, and a
   negative `hybrid_coupon` is the gap `hybrid_coupon_negative`. The bank guide (Task 11) says both.
7. The run keeps the perimeter readings as a list; `banknote._cuts` (Task 10) loops over
   `judgements.basis_readings`, the flat list of the run.
8. The catalogue of measures has the six shared figures, and `tests/test_printed.py` has `GROUPS`, `READ_LATER`
   and the count of measures. Counts in this plan assume 39 before Task 3 and 64 after it.
9. `tests/test_report_baseline.py` freezes a general company and, from the base's Task 0, a property owner and
   a developer. It is the proof that no other company changes a byte: it must stay green in every task.
10. The store ends at `SCHEMA_V13`. If not, `SCHEMA_V14` of Task 7 takes the next free number.

**Added after the reviews, and written on the branches, not in this plan.** `claude/banks-task-3` (catalogue:
`credit_provisions` and `coverage_printed` ask `--base`) and `claude/banks-task-4` (block: base and rules of
each year with a note when they change, the published CET1 ratio with a note when an amount is missing, whose
the coverage is, `held_for_sale` out if no table reads it). The later tasks take what those branches end with.

## Before the first task

- [ ] The base plan is merged into `main`; this branch starts from that `main` (or merges it).
- [ ] `tools/mutations.toml` parses (`python3 -c 'import tomllib; tomllib.load(open("tools/mutations.toml","rb"))'`):
  keeping both sides of a merge can drop a `[[mutation]]` header. It happened in the trial merge.
- [ ] `.venv/bin/python -m pytest -q` is green on it (the controller runs it in the background).
- [ ] Line numbers and hunks below are those of the trial tree. If a hunk no longer applies, apply the change by
  hand and keep the meaning; never drop a test to make a hunk fit.
- [ ] `valor register-print` needs WeasyPrint, already a dependency of the engine. Nothing is installed.

## Global constraints

- TDD: the failing test first, seen failing for the stated reason.
- Every task closes with its own test files (the `Run:` line) and `.venv/bin/ruff check src tests`, not with the
  whole suite. The controller runs the whole suite after Task 5, Task 10 and Task 15, in the background.
- **A company that is not a bank does not change one byte** (`tests/test_report_baseline.py`).
- **What is missing is a gap with its reason in Spanish, never a zero; two figures that disagree count as
  none.** Every new rule of this kind has a test and a mutation row.
- Every new reason or note goes into `FAMILIES` (`reasons.py`), and every new figure name into
  `DERIVED_NAMES_ES`.
- No printed sentence of a report names a command. No code compares the name of a kind outside `kinds.py`,
  `realestate.py` and `esef/scope.py` (`tests/test_kinds.py`): dispatch by a table.
- Code, comments and commit messages in English; printed text in Spanish.
- No PDF and no large file in git: the PDF of a test is made by `tests/pdf_support.make_pdf` (a text layer needs
  20 words a page).
- No network and no pip in a task.
- `tools/mutations.toml` is append-only: each task adds its rows under `task = "bank-N"` and sees each killed
  with `.venv/bin/python tools/mutate.py --task bank-N`. Each `old` text must appear exactly once in its file;
  if the code written differs from the plan's, change the row, not the code.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`,
  with the attribution lines the controller gives.

Commands run from the root of the worktree. `$T` is
`PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/bank-test`.

## Order, and what may run at once

| Task | Delivers | Needs | Main files |
|---|---|---|---|
| 1 | tagged figures kept by the fetch | base | `banktags.py`, `esef/pipeline.py`, `kinds.py` |
| 2 | the refusal by tags lifted only by a matching kind | 1 | `esef/scope.py`, `esef/pipeline.py` |
| 3 | the bank's recorded figures | base | `printed_measures.toml`, `printed.py`, `cli.py`, `breaks.py` |
| 4a | the block: equity, returns, balance sheet, payout | 1, 3 | `metrics/bank.py`, `metrics/equity.py`, `printed.py`, `cli.py`, `reasons.py` |
| 4b | the levies and the efficiency | 4a | `metrics/bank.py`, `reasons.py` |
| 4c | bad loans, capital, the crosses, `block()` | 4b | `metrics/bank.py`, `reasons.py` |
| 5 | the check of a candidate | 4c | `bank.py`, `cli.py` |
| 6 | the CNMV page printed to a PDF | 5 | `pdf/register.py`, `pdf/fetch.py`, `cli.py` |
| 7 | marks of a document, the group's passage | 3, 6 | `docmarks.py`, `store.py`, `printed.py`, `cli.py`, `report.py` |
| 8 | what a bank rules out, its market figures, Graham | 4, 7 | `kinds.py`, `analysis.py`, `latest.py`, `metrics/graham.py`, `report.py` |
| 9 | first page, table and sentences of the report | 8 | `report.py`, `keyfigures.py` |
| 10 | rule 8 of `check-note` | 9 | `banknote.py`, `notecheck.py`, `judgements.py` |
| 11 | the bank guide | 10 | `SKILL.md`, `references/` |
| 12 | the note template | 11 | `templates/note-bank.md`, `SKILL.md` |
| 13 | the auditors' theses | 11 | `plugin/agents/` |
| 14 | description and versions | 12, 13 | `SKILL.md`, manifests, `contract.toml` |
| 15 | `--kind bank` is answered | 14 | `kinds.py` |

**At once without touching the same file:** Tasks 1 and 3 (and then Task 2 alongside 3 if 3 is still open:
Task 2 touches only `esef/` and its own test). Nothing else: from Task 4 on the tasks share `cli.py`,
`report.py`, `contract.toml` or a test file, so run them one after another. Task 3 touches `breaks.py` and
`printed.py`, which the insurer plan also touches: merge one plan's task before the other's.

## Task 1: The tagged figures of a bank, kept by the fetch

No line of the chart holds net interest, gross income, loans or deposits, and adding lines would change every
company. The fetch keeps them apart, in `company.detail["bank"]`, only for a company that records as a bank
(a candidate included).

**Files:**
- Create: `src/valor/banktags.py`
- Modify: `src/valor/esef/pipeline.py`
- Modify: `src/valor/kinds.py`
- Test (create): `tests/test_bank_tags.py`
- Modify: `tools/mutations.toml` (rows `bank-1`)

**Interfaces:**
- Consumes: `kinds.KindSpec`, `kinds.SPECS`, `kinds.record_kind(kind, candidate)`, `periods.is_annual_duration`,
  `esef.report.fiscal_year_label`.
- Produces: `banktags.tagged(reports: Iterable[Sequence[RawFact]], currency: str) -> dict[str, dict[str, str]]`
  (year as text -> `ifrs-full` concept name -> value as text, or `banktags.CONFLICT`); `banktags.TAGS:
  dict[str, tuple[str, ...]]` with the keys `net_interest_income`, `gross_income`, `administrative_expense`,
  `depreciation`, `loan_impairment`, `loans`, `deposits`, `insurance_liabilities`, `held_for_sale`,
  `discontinued`; `banktags.HELD_FOR_SALE`; `KindSpec.bank_tags: bool`; `company.detail["bank"]`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_bank_tags.py`:

```python
"""The tagged figures of a bank kept by the fetch (``valor.banktags``)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from valor import banktags
from valor.sec.facts import RawFact


def fact(concept, year, value, *, start=True, unit="EUR"):
    return RawFact(f"ifrs-full:{concept}", unit, date(year, 1, 1) if start else None, date(year, 12, 31),
                   Decimal(value), "a", "esef", date(year + 1, 3, 1), year, "FY")


def test_the_newest_filing_wins_and_keeps_zeros():
    old = [fact("GrossProfit", 2024, 1), fact("ProfitLossFromDiscontinuedOperations", 2024, 7)]
    new = [fact("GrossProfit", 2024, 2), fact("ProfitLossFromDiscontinuedOperations", 2024, 0)]
    assert banktags.tagged([old, new], "EUR") == {
        "2024": {"GrossProfit": "2", "ProfitLossFromDiscontinuedOperations": "0"}}


def test_two_values_of_one_filing_are_a_conflict_not_a_choice():
    facts = [fact("GrossProfit", 2025, 1), fact("GrossProfit", 2025, 2)]
    assert banktags.tagged([facts], "EUR") == {"2025": {"GrossProfit": banktags.CONFLICT}}


def test_only_the_closed_list_of_ifrs_concepts_in_the_currency_of_the_accounts():
    other = replace(fact("GrossProfit", 2025, 9), concept="bank:GrossProfit")
    facts = [fact("OperatingExpense", 2025, 9), fact("Revenue", 2025, 9), other,
             fact("GrossProfit", 2025, 9, unit="USD")]
    assert banktags.tagged([facts], "EUR") == {}


def test_a_balance_is_read_at_its_close_and_a_half_year_is_not_a_year():
    half = replace(fact("GrossProfit", 2025, 1), end=date(2025, 6, 30), fp="H1")
    facts = [half, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert banktags.tagged([facts], "EUR") == {"2025": {"DepositsFromCustomers": "5"}}


def test_of_two_closes_of_one_year_the_latest_is_read():
    june = replace(fact("DepositsFromCustomers", 2025, 9, start=False), end=date(2025, 6, 30))
    facts = [june, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert banktags.tagged([facts], "EUR") == {"2025": {"DepositsFromCustomers": "5"}}
```

- [ ] **Step 2: Run it and see it fail**

Run: `$T tests/test_bank_tags.py`

Expected: FAIL at collection, `ImportError: cannot import name 'banktags' from 'valor'`.

- [ ] **Step 3: The reader of the tags**

Create `src/valor/banktags.py`:

```python
"""The tagged figures of a bank that no line of the chart holds (spec of banks, B «Tagged»), as the fetch
keeps them in ``company.detail["bank"]``: year -> concept -> figure. A closed list, so that no other
company's accounts change."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date
from decimal import Decimal

from valor.esef.report import fiscal_year_label
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

CONFLICT = "conflict"  # one filing gives two figures: it counts as none
IMPAIRMENT = ("ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9",
              "ImpairmentLossOnFinancialAssets",
              "AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets")
INSURANCE = ("InsuranceContractsThatAreLiabilities", "InsuranceContractsIssuedThatAreLiabilities")
HELD_FOR_SALE = "NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners"
# figure -> the concepts that may hold it, the first one found first
TAGS: dict[str, tuple[str, ...]] = {
    "net_interest_income": ("InterestRevenueExpense",),
    "gross_income": ("GrossProfit",),  # ``Revenue`` is total income at some: it is recorded from the page
    "administrative_expense": ("AdministrativeExpense",),
    "depreciation": ("DepreciationAndAmortisationExpense", "AmortisationExpense"),
    "loan_impairment": IMPAIRMENT,
    "loans": ("LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost"),
    "deposits": ("DepositsFromCustomers", "DepositsFromCustomersAtAmortisedCost"),
    "insurance_liabilities": INSURANCE,
    "held_for_sale": (HELD_FOR_SALE,),
    "discontinued": ("ProfitLossFromDiscontinuedOperations",),
}
CONCEPTS = frozenset(c for concepts in TAGS.values() for c in concepts)


def tagged(reports: Iterable[Sequence[RawFact]], currency: str) -> dict[str, dict[str, str]]:
    """``reports`` are the facts of each filing, oldest first. For a year and a concept the newest filing that
    gives it wins, at its latest close; two different values in that filing are ``conflict``. Zeros are kept:
    a discontinued result of zero is an answer."""
    found: dict[tuple[int, str], str] = {}
    for facts in reports:
        here: dict[tuple[int, str], dict[date, set[Decimal]]] = {}
        for f in facts:
            prefix, _, concept = f.concept.partition(":")
            if (prefix == "ifrs-full" and concept in CONCEPTS and f.unit == currency
                    and (f.start is None or is_annual_duration(f.start, f.end))):
                here.setdefault((fiscal_year_label(f.end), concept), {}).setdefault(f.end, set()).add(f.value)
        for key, by_end in here.items():
            values = by_end[max(by_end)]
            found[key] = str(values.pop()) if len(values) == 1 else CONFLICT
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(found.items()):
        out.setdefault(str(year), {})[concept] = value
    return out
```

- [ ] **Step 4: Keep them at the fetch**

Modify `src/valor/kinds.py`:

```diff
@@ -88,6 +88,7 @@ class KindSpec:
     takes_perimeter: bool = False  # the ``perimeter`` reading of ``valor basis-reading``
     dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing
     intangibles_total: bool = False  # the fetch keeps the tagged total of its intangibles
+    bank_tags: bool = False  # the bank tags let it through the fetch, which keeps them in ``detail["bank"]``
 
 
 SPECS: dict[str, KindSpec] = {s.id: s for s in (
@@ -101,7 +102,7 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
     KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
              pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
-             intangibles_total=True),
+             intangibles_total=True, bank_tags=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
              pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True),
 )}
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -32,7 +32,7 @@ from functools import partial
 from pathlib import Path
 from typing import Any
 
-from valor import kinds, realestate, stakes
+from valor import banktags, kinds, realestate, stakes
 from valor.adjustments import possible_adjustments
 from valor.basis import basis_coverage, detect_basis_events
 from valor.chart import Chart, Mapping, note_only_lines
@@ -328,6 +328,7 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
                                            None if open_now else kind.kind, kind.evidence))
     if kind.candidate is not None:
         notes.append(kind_candidate_sentence(kind.evidence, kind.candidate))
+    bank_tags = kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).bank_tags
     reports = {str(chosen[end].report.fiscal_year): {
         "filing": chosen[end].row.filing_id, "period_end": end.isoformat(), "day": chosen[end].row.day,
         "country": chosen[end].row.country, "twins": chosen[end].twins,
@@ -351,6 +352,8 @@ def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored
             "basis_events": [*detect_basis_events(raw, result.labels, facts, "ifrs-full"), *changes],
             "possible_adjustments": possible_adjustments(raw, chart, mapping, result.labels),
             "basis_coverage": basis_coverage(facts, "ifrs-full"), "xbrl_lag": None,
+            **({"bank": banktags.tagged([r.facts for r in reports_read], result.currency)}
+               if bank_tags else {}),
             "esef": {"register": "filings.xbrl.org", "reports": reports, "ignored": ignored,
                      "carve_out": carve_out_years},
             "sector": {"source": "the IFRS elements of the statements (data/financial_concepts.toml)",
```

- [ ] **Step 5: Run the tests and ruff**

Run: `$T tests/test_bank_tags.py tests/test_esef_pipeline.py tests/test_kinds.py && .venv/bin/ruff check src tests`

Expected: PASS, no ruff finding.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-1"
file = "src/valor/banktags.py"
old = 'found[key] = str(values.pop()) if len(values) == 1 else CONFLICT'
new = 'found[key] = str(max(values))'
tests = ["tests/test_bank_tags.py"]
note = "two figures of one tag count as none"

[[mutation]]
task = "bank-1"
file = "src/valor/banktags.py"
old = 'and f.unit == currency'
new = 'and f.unit'
tests = ["tests/test_bank_tags.py"]
note = "only the currency of the report"

[[mutation]]
task = "bank-1"
file = "src/valor/banktags.py"
old = 'values = by_end[max(by_end)]'
new = 'values = by_end[min(by_end)]'
tests = ["tests/test_bank_tags.py"]
note = "the latest close of the year"

[[mutation]]
task = "bank-1"
file = "src/valor/banktags.py"
old = '"gross_income": ("GrossProfit",),'
new = '"gross_income": ("GrossProfit", "Revenue"),'
tests = ["tests/test_bank_tags.py"]
note = "Revenue is never the gross income"
```

Run: `.venv/bin/python tools/mutate.py --task bank-1`

Expected: 4 of 4 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src/valor/banktags.py src/valor/kinds.py src/valor/esef/pipeline.py tests/test_bank_tags.py tools/mutations.toml
git commit -m "feat: the fetch keeps the tagged figures of a bank"
```

## Task 2: The refusal by tags is lifted only by a matching kind

Today a company whose tags name a bank is refused before anything is stored. It must go on when, and only when,
a person has named it that kind: with `--kind` in this fetch or, without one, stored from before (ruling 1).

**Files:**
- Modify: `src/valor/esef/pipeline.py`
- Modify: `src/valor/esef/scope.py`
- Test (create): `tests/test_bank_gate.py`
- Modify: `tools/mutations.toml` (rows `bank-2`)

**Interfaces:**
- Consumes: `kinds.NOT_READY`, `kinds.record_kind`, `realestate.Choice`.
- Produces: `scope.let_through(found: str, asked: str | None, stored: str | None) -> bool`;
  `scope.refusal(who: str, found: str, evidence: str) -> str`.

If the base already lets a matching `--kind` through (assumption 3), replace its condition with `let_through` and
keep its tests.

- [ ] **Step 1: Write the failing test**

Create `tests/test_bank_gate.py`:

```python
"""The fetch lets a company the bank tags name go on only when a person has named it a bank."""

from __future__ import annotations

import pytest
from esef_support import LEI, fact
from test_kind_cli import run
from test_realestate import END, property_company

from valor import cli, kinds
from valor.esef.scope import let_through, refusal
from valor.store import Store

DEPOSITS = fact("ifrs-full:DepositsFromCustomers", 500 * 10**6, END)


@pytest.mark.parametrize(("found", "asked", "stored", "through"), [
    ("bank", "bank", None, True), ("bank", None, "bank", True), ("bank", "bank", "general", True),
    ("bank", "general", "bank", False), ("bank", None, "general", False), ("bank", None, None, False),
    ("insurer", "insurer", None, True), ("insurer", "bank", None, False)])
def test_only_the_kind_the_tags_detect_lets_a_financial_company_through(found, asked, stored, through):
    assert let_through(found, asked, stored) is through


def test_the_refusal_asks_for_the_kind_only_once_banks_are_open(monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset({"insurer"}))
    assert "--kind bank" in refusal("X", "bank", "evidence")
    assert refusal("X", "insurer", "evidence").endswith("out of scope in phase 1")
    monkeypatch.setattr(kinds, "NOT_READY", frozenset({"bank", "insurer"}))
    assert refusal("X", "bank", "evidence") == (
        "X is a financial company (bank: evidence): banks and insurers are out of scope in phase 1")


def stored(tmp_path):
    store = Store(tmp_path / "valor.sqlite")
    try:
        return store.company(f"lei:{LEI}")
    finally:
        store.close()


def test_a_named_bank_keeps_its_tags_and_its_name_for_the_next_fetch(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setattr(cli, "KIND_CHECKS", {})
    property_company(tmp_path, owned=5, inventories=0, extra=[DEPOSITS])
    assert run(capsys, tmp_path, "fetch", LEI)[1]["error"] == "out_of_scope"
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out
    assert stored(tmp_path).detail["bank"]["2025"]["DepositsFromCustomers"] == "500000000"
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0  # the stored answer carries over
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "general", "--kind-reason", "r")
    assert (code, out["error"]) == (3, "out_of_scope"), out


def test_a_general_company_has_no_bank_figures(capsys, tmp_path):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert "bank" not in stored(tmp_path).detail
```

- [ ] **Step 2: Run it and see it fail**

Run: `$T tests/test_bank_gate.py`

Expected: FAIL at collection, `ImportError: cannot import name 'let_through' from 'valor.esef.scope'`.

- [ ] **Step 3: Implement**

Modify `src/valor/esef/scope.py`:

```diff
@@ -19,6 +19,7 @@ import tomllib
 from collections.abc import Iterable
 from importlib import resources
 
+from valor import kinds
 from valor.sec.facts import RawFact
 
 
@@ -54,6 +55,21 @@ def bank_by_share(facts: Iterable[RawFact]) -> str | None:
     return None
 
 
+def let_through(found: str, asked: str | None, stored: str | None) -> bool:
+    """A company the tags name (``found``: bank or insurer) goes on only when a person has named it that
+    same kind: ``asked`` is the ``--kind`` of this fetch and, without one, ``stored`` is the kind the company
+    records as."""
+    return (asked if asked is not None else stored) == found
+
+
+def refusal(who: str, found: str, evidence: str) -> str:
+    """Why a financial company is not fetched. While banks are not open it reads as it did."""
+    said = f"{who} is a financial company ({found}: {evidence}): "
+    if found == "bank" and "bank" not in kinds.NOT_READY:
+        return said + "if it is a lender, run valor fetch again with --kind bank and --kind-reason"
+    return said + "banks and insurers are out of scope in phase 1"
+
+
 def financial_kind(facts: Iterable[RawFact]) -> tuple[str, str] | None:
     """``(kind, evidence)`` when the facts are those of a financial company (bank, insurer), else None.
     Only plain facts of the standard taxonomy count; a zero is no evidence. Only the latest balance sheet
```

Modify `src/valor/esef/pipeline.py`:

```diff
@@ -44,7 +44,7 @@ from valor.esef.client import NOT_INDEXED, ClientError, EsefClient, YearChoice,
 from valor.esef.combined import ambiguous, combined_reading, names
 from valor.esef.package import PackageError, read_package
 from valor.esef.report import ReportError, read_report
-from valor.esef.scope import financial_kind
+from valor.esef.scope import financial_kind, let_through, refusal
 from valor.http import CachedFetcher, FetchError, SourceRefused
 from valor.integrity import NOT_CHECKED, PASS, SKIPPED, check_integrity
 from valor.model import Fact, Flag, Source, Status
@@ -202,11 +202,11 @@ def fetch_esef(store: Store, client: EsefClient, fetcher: CachedFetcher, docs_di
     stored = realestate.kind_in(before) if before is not None else None
     # What a person answers, now or in an earlier fetch, lets in the financial company the tags show: it waits
     # as a candidate of that kind, and of no other.
-    asked = choice.kind if choice is not None else kinds.pending(stored.candidate if stored else None)
     financial = financial_kind(latest)
-    if financial is not None and financial[0] != asked:
-        raise OutOfScope(f"{name or lei} is a financial company ({financial[0]}: {financial[1]}): banks "
-                         "and insurers are out of scope in phase 1")
+    recorded_as = None if stored is None else kinds.record_kind(stored.kind, stored.candidate)
+    if financial is not None and not let_through(financial[0], None if choice is None else choice.kind,
+                                                 recorded_as):
+        raise OutOfScope(refusal(name or lei, *financial))
     found = realestate.resolve(realestate.kind_of(latest), choice, stored,
                                (fetched_on or date.today()).isoformat())
     # The kind the rule gave before and gives no more, or a candidate that went without an answer: asked by
```

- [ ] **Step 4: Run the tests and ruff**

Run: `$T tests/test_bank_gate.py tests/test_esef_scope.py tests/test_kind_cli.py && .venv/bin/ruff check src tests`

Expected: PASS. `test_finecobank_is_refused_before_anything_is_stored` keeps its message while `bank` is closed.

- [ ] **Step 5: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-2"
file = "src/valor/esef/pipeline.py"
old = 'if bank_tags else {}'
new = 'if True else {}'
tests = ["tests/test_bank_gate.py"]
note = "no other company keeps the bank tags"

[[mutation]]
task = "bank-2"
file = "src/valor/esef/scope.py"
old = 'return (asked if asked is not None else stored) == found'
new = 'return found in (asked, stored)'
tests = ["tests/test_bank_gate.py"]
note = "--kind general never lifts the refusal of a stored bank"

[[mutation]]
task = "bank-2"
file = "src/valor/esef/scope.py"
old = 'if found == "bank" and "bank" not in kinds.NOT_READY:'
new = 'if found == "bank":'
tests = ["tests/test_bank_gate.py"]
note = "while closed the refusal reads as before"

[[mutation]]
task = "bank-2"
file = "src/valor/esef/pipeline.py"
old = 'if financial is not None and not let_through('
new = 'if False and not let_through('
tests = ["tests/test_bank_gate.py"]
note = "the tags still refuse"
```

Run: `.venv/bin/python tools/mutate.py --task bank-2`

Expected: 4 of 4 rows KILLED.

- [ ] **Step 6: Commit**

```bash
git add src/valor/esef tests/test_bank_gate.py tools/mutations.toml
git commit -m "feat: a lender the tags name goes on only when a person named it a bank"
```

## Task 3: The recorded figures of a bank

The twenty-five measures of the spec (section B), their three qualifiers, and the two things no measure of
today needs: levies are charges whatever sign the page prints them with, and a levy that the page places but
gives no amount for is named (`--unquantified`).

**Files:**
- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `plugin/skills/value-analyst/references/printed-measures.md`
- Modify: `src/valor/breaks.py`
- Modify: `src/valor/cli.py`
- Modify: `src/valor/data/printed_measures.toml`
- Modify: `src/valor/printed.py`
- Test (create): `tests/test_bank_records.py`
- Test (modify): `tests/test_no_commands_printed.py`
- Test (modify): `tests/test_printed.py`
- Modify: `tools/mutations.toml` (rows `bank-3`)

**Interfaces:**
- Consumes: the base's `add_printed_measure(..., absent, kind, qualifiers)`, the keys `places`, `absent`,
  `qualifiers`, `as_of_close`, `maximum`, `group` of a `[[measure]]`, `[[qualifier]]`, `breaks.PLANNED`.
- Produces: the measure ids `customer_loans`, `net_interest_income`, `gross_income`, `loan_impairment`,
  `operating_costs`, `regulatory_charges`, `rote_printed`, `efficiency_printed`, `bad_loans`, `bad_loan_base`,
  `bad_loan_ratio`, `credit_provisions`, `coverage_printed`, `refinanced_loans`, `foreclosed_net`,
  `cet1_capital`, `risk_weighted_assets`, `cet1_ratio_printed`, `cet1_requirement`, `lcr`, `nsfr`,
  `insured_deposits`, `bonds_book`, `bonds_fair_value`, `bond_hedges`; the qualifiers `base`, `rules`,
  `average`; `printed.half_unit(entry) -> Decimal`, `printed.place_amounts(entry) -> dict[str, Decimal]`,
  `printed.unquantified_places(entry) -> frozenset[str]`; `add_printed_measure(..., unquantified:
  Sequence[str] = ())`; `valor printed-measure --unquantified <place>@<page>`.

`printed-measures.md` here lists the measures; its pointer to the bank guide comes with the guide (Task 11).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_bank_records.py`:

```python
"""What ``valor printed-measure`` takes that only a bank's figures need: levies are charges whatever sign
they are printed with, and a place with no amount of its own is named."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor import printed
from valor.model import Fact, Source, Status
from valor.store import Company, Store

LEI = "lei:959800TEST0000000000"
FUND = "Contribution to the guarantee fund (4,335)"
LEVY = "Temporary levy on the margin 95,001"
NAMED = "The deposit tax is inside other operating expenses"
COUNTED = "Levies are the fund contribution, the temporary levy and the deposit tax"
PAGES = [Page(title="Note 40", years=None, note="Invented.",
              rows=(("Contribution to the guarantee fund", "(4,335)", None),
                    ("Temporary levy on the margin", "95,001", None), (NAMED, None, None),
                    (COUNTED, None, None),
                    ("The accounts of the year were drawn up by the board and audited", None, None)))]


def facts():
    return [Fact(LEI, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(1))
            for y in (2024, 2025)]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
    yield s
    s.close()


def add(store, tmp_path, **changes):
    args = dict(company_id=LEI, measure="regulatory_charges", fiscal_year=2025,
                pdf=make_pdf(tmp_path / "annual.pdf", PAGES), quotes=[FUND, LEVY, NAMED],
                reason="printed in the note", definition=COUNTED, definition_page=1, facts=facts(),
                today=date(2026, 12, 27), reporting_currency="EUR", value=None, scale=None, page=None,
                parts=["4335@1:thousands/in_income", "95001@1:thousands/in_costs"], kind="bank",
                qualifiers={"perimeter": "group"})
    return printed.add_printed_measure(store, **(args | changes))


def test_charges_printed_with_and_without_a_minus_add_up_as_charges(store, tmp_path):
    held = add(store, tmp_path)
    assert held.value == Decimal(99_336_000)
    assert printed.place_amounts(held.as_entry()) == {"in_income": Decimal(4_335_000),
                                                      "in_costs": Decimal(95_001_000)}
    assert printed.half_unit(held.as_entry()) == Decimal(1000)


def test_a_place_with_no_amount_is_kept_beside_the_amounts(store, tmp_path):
    held = add(store, tmp_path, unquantified=["in_income@1"])
    assert printed.unquantified_places(held.as_entry()) == {"in_income"}
    assert held.value == Decimal(99_336_000)


@pytest.mark.parametrize("changes", [
    {"unquantified": ["elsewhere@1"]}, {"unquantified": ["in_income"]},
    {"unquantified": ["in_income@1"], "parts": (), "value": "4335", "scale": "thousands", "page": 1},
    {"unquantified": ["in_income@1"], "measure": "gross_income", "parts": (), "value": "4335",
     "scale": "thousands", "page": 1, "definition": None, "definition_page": None}])
def test_unquantified_is_refused_where_it_says_nothing(store, tmp_path, changes):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, tmp_path, **changes)
    assert caught.value.code == "usage", caught.value
    assert printed.printed_measures_for(store, LEI) == []


def refused(store, tmp_path, **changes):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, tmp_path, **changes)
    assert caught.value.code == "usage", caught.value
    assert printed.printed_measures_for(store, LEI) == []
    return str(caught.value)


def test_a_year_recorded_as_none_has_no_place_without_an_amount(store, tmp_path):
    said = refused(store, tmp_path, absent=True, parts=(), page=1, unquantified=["in_income@1"])
    assert "a year with no amount at all is not recorded" in said


def test_unquantified_is_not_of_a_figure_whose_places_say_something_else(store, tmp_path):
    said = refused(store, tmp_path, measure="shares_outstanding", unquantified=["treasury@1"],
                   parts=["4335@1:units", "95001@1:units/treasury"], definition=None, definition_page=None)
    assert "--unquantified is not of shares_outstanding" in said
```

Modify `tests/test_printed.py`:

```diff
@@ -137,26 +137,40 @@ GROUPS = {
                "development_one_off_sales", "development_margin", "impairments", "financial_value_change",
                "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon",
                "trading_margin", "trading_sales", "trading_cost", "company_ffo", "dividends_paid",
-               "share_repurchases"],
+               "share_repurchases", "net_interest_income", "gross_income", "loan_impairment",
+               "operating_costs", "regulatory_charges", "rote_printed", "efficiency_printed"],
     "value": ["nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy",
               "development_inventory", "order_book", "insurance_liabilities", "hybrid_capital",
-              "shares_outstanding"]}
-# read by the check that accepts a bank or an insurer, which the plan of each kind writes
-READ_LATER = {"insurance_liabilities"}
+              "shares_outstanding",
+              "customer_loans", "bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions",
+              "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital",
+              "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
+              "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"]}
+# read by a later task of the banks plan (the check, the block or the tables of a bank)
+READ_LATER = {"insurance_liabilities", "customer_loans", "net_interest_income", "gross_income",
+              "loan_impairment", "operating_costs", "regulatory_charges", "rote_printed",
+              "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions",
+              "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital",
+              "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
+              "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
+DEFINED |= {"operating_costs", "regulatory_charges", "rote_printed", "efficiency_printed", "bad_loans",
+            "bad_loan_base", "bad_loan_ratio", "credit_provisions", "coverage_printed", "insured_deposits"}
 # the terms that take the profit to the FFO (spec of 2026-12-27), besides the two of the operating result
 FFO_EFFECTS = ["impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments",
                "minority_adjustments", "hybrid_coupon", "trading_margin"]
 EFFECTS = {"fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains",
            "development_one_off_sales", *FFO_EFFECTS}
-FRACTIONS = {"average_debt_cost", "ltv", "occupancy", "development_margin", "net_initial_yield"}
+FRACTIONS = {"average_debt_cost", "ltv", "occupancy", "development_margin", "net_initial_yield",
+             "rote_printed", "efficiency_printed", "bad_loan_ratio", "coverage_printed",
+             "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr"}
 
 
-def test_the_catalogue_is_the_39_measures_of_the_specs():
+def test_the_catalogue_is_the_64_measures_of_the_specs():
     found = catalogue()
-    assert len(found) == 39 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
+    assert len(found) == 64 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
     for group, ids in GROUPS.items():
         assert [m for m, d in found.items() if d.group == group] == ids
     assert {m for m, d in found.items() if d.needs_definition} == DEFINED
@@ -172,7 +186,8 @@ def test_the_catalogue_is_the_39_measures_of_the_specs():
 def test_every_measure_of_the_catalogue_is_read_by_the_code():
     src = Path(printed.__file__).parent
     readers = [src / "metrics" / "real_estate.py", src / "metrics" / "blocks.py", src / "metrics" / "ffo.py",
-               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py"]
+               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py",
+               src / "metrics" / "bank.py", src / "bank.py"]
     code = "".join(p.read_text(encoding="utf-8") for p in readers if p.is_file())
     assert [m for m in catalogue() if m not in READ_LATER and f'"{m}"' not in code] == []
 
@@ -565,7 +580,7 @@ def margin(**changes):
 def test_the_measures_that_can_be_below_zero():
     assert {m.id for m in catalogue().values() if m.negative} == {
         "company_net_debt", "epra_earnings", "rent_result", "development_result", "development_margin",
-        "company_ffo"}
+        "company_ffo", "rote_printed", "bond_hedges"}
 
 
 @pytest.mark.parametrize("measure", FFO_EFFECTS)
```

Modify `tests/test_no_commands_printed.py`:

```diff
@@ -102,6 +102,12 @@ def test_no_text_of_the_printed_measures_names_the_engine():
 CODE_WORD = re.compile(r"(?<![\w{.:-])[a-z]+(?:_[a-z0-9]+)+(?![\w}])|\b[A-Z][A-Z0-9_]{2,}\b")
 # the words all in capitals that are Spanish accounting or names of the trade, one by one
 ACRONYMS = {
+    "AT1": "additional tier 1, the perpetual instruments of a bank",
+    "CET1": "the core capital of a bank",
+    "EBITDA": "the profit before interest, tax and depreciation, as the trade writes it",
+    "LCR": "the liquidity coverage ratio",
+    "NSFR": "the net stable funding ratio",
+    "ROTE": "return on tangible equity",
     "ASC": "the US revenue standard, ASC 606",
     "BPA": "earnings per share, in Spanish",
     "CAGR": "compound annual growth, as the trade writes it",
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_records.py tests/test_printed.py`

Expected: FAIL, `PrintedMeasureError: unknown measure 'regulatory_charges'` (and the same for every new id).

- [ ] **Step 3: The catalogue**

Modify `src/valor/data/printed_measures.toml`:

```diff
@@ -25,6 +25,27 @@ help = "what the figure leaves out, in one line"
 kind = "text"
 label_es = "excluye: {value}"
 
+[[qualifier]]
+id = "base"
+help = "loans, loans_and_guarantees or all_exposures: what the bad loans are divided by"
+kind = "choice"
+label_es = "{value}"
+choices = { loans = "sobre los préstamos", loans_and_guarantees = "sobre préstamos y garantías", all_exposures = "sobre toda la exposición" }
+
+[[qualifier]]
+id = "rules"
+help = "transitional or full: the capital rules the figure applies"
+kind = "choice"
+label_es = "{value}"
+choices = { transitional = "reglas transitorias", full = "reglas completas" }
+
+[[qualifier]]
+id = "average"
+help = "closing or twelve_months: the date or the average the LCR is of"
+kind = "choice"
+label_es = "{value}"
+choices = { closing = "al cierre", twelve_months = "media de doce meses" }
+
 [[measure]]
 id = "total_debt"
 label_es = "Deuda financiera total"
@@ -415,3 +436,305 @@ effect = false
 absent = true
 read_by = "metric payout"
 scope = "paid in the year under a programme to reduce capital or return cash; not for staff, a liquidity contract or trading; of a mixed programme, only what was paid for those two ends, if the split is printed"
+
+[[measure]]
+id = "customer_loans"
+label_es = "Préstamos a clientes netos, sin bonos"
+unit = "money"
+group = "value"
+groups = { bank = "check_result" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "net of provisions; loans only: debt securities are out, also when the line of the balance holds them"
+
+[[measure]]
+id = "net_interest_income"
+label_es = "Margen de intereses"
+unit = "money"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "only when the tag is missing or wrong"
+
+[[measure]]
+id = "gross_income"
+label_es = "Margen bruto"
+unit = "money"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "total net income before costs and loan losses; only when the tag is missing or wrong"
+
+[[measure]]
+id = "loan_impairment"
+label_es = "Pérdidas por deterioro del crédito"
+unit = "money"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "the charge of the year, as a positive figure; only when the tag is missing or wrong"
+
+[[measure]]
+id = "operating_costs"
+label_es = "Gastos de explotación, con amortizaciones"
+unit = "money"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = true
+effect = false
+read_by = "the bank block"
+scope = "administrative expenses and depreciation, after the expenses recovered from customers"
+
+[[measure]]
+id = "regulatory_charges"
+label_es = "Tasas, gravámenes y aportaciones a fondos"
+unit = "money"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = true
+effect = false
+places = ["in_income", "in_costs", "separate", "in_tax", "in_equity", "unknown"]
+place_required = true
+absent = true
+magnitudes = true
+unquantified = true
+read_by = "the bank block"
+scope = "deposit guarantee and resolution funds, taxes on deposits and on a bank's margins, income or balance sheet, wherever booked; not the corporate tax nor the fee for monetisable tax assets"
+
+[[measure]]
+id = "rote_printed"
+label_es = "ROTE que publica el banco"
+unit = "fraction"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = true
+effect = false
+negative = true
+read_by = "the bank block"
+scope = "as the bank words it, in its own terms"
+
+[[measure]]
+id = "efficiency_printed"
+label_es = "Eficiencia que publica el banco"
+unit = "fraction"
+group = "result"
+groups = { bank = "check_result" }
+needs_definition = true
+effect = false
+maximum = 1000
+read_by = "the bank block"
+scope = "as the bank words it, in its own terms"
+
+[[measure]]
+id = "bad_loans"
+label_es = "Dudosos (fase 3)"
+unit = "money"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = true
+effect = false
+qualifiers = ["base"]
+read_by = "the bank block"
+scope = "stage 3, of the same exposure as bad_loan_base"
+
+[[measure]]
+id = "bad_loan_base"
+label_es = "Exposición sobre la que se mide la morosidad"
+unit = "money"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = true
+effect = false
+qualifiers = ["base"]
+read_by = "the bank block"
+scope = "the denominator of the bank's own ratio"
+
+[[measure]]
+id = "bad_loan_ratio"
+label_es = "Morosidad que publica el banco"
+unit = "fraction"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = true
+effect = false
+qualifiers = ["base"]
+read_by = "the bank block"
+scope = "the bank's own ratio, on the same base"
+
+[[measure]]
+id = "credit_provisions"
+label_es = "Provisiones de crédito, todas"
+unit = "money"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = true
+effect = false
+read_by = "the bank block"
+scope = "all the credit provisions, of the three stages"
+
+[[measure]]
+id = "coverage_printed"
+label_es = "Cobertura que publica el banco"
+unit = "fraction"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = true
+effect = false
+maximum = 2000
+read_by = "the bank block"
+scope = "all the provisions over the bad loans, as the bank computes it"
+
+[[measure]]
+id = "refinanced_loans"
+label_es = "Créditos refinanciados"
+unit = "money"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = false
+effect = false
+absent = true
+read_by = "the bank block"
+scope = "refinanced and restructured loans, gross"
+
+[[measure]]
+id = "foreclosed_net"
+label_es = "Activos adjudicados netos"
+unit = "money"
+group = "value"
+groups = { bank = "credit" }
+needs_definition = false
+effect = false
+absent = true
+read_by = "the bank block"
+scope = "assets taken in payment of debts, net of their provisions"
+
+[[measure]]
+id = "cet1_capital"
+label_es = "Capital CET1"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+qualifiers = ["rules", "as_of"]
+as_of_close = true
+read_by = "the bank block"
+scope = "of the prudential group"
+
+[[measure]]
+id = "risk_weighted_assets"
+label_es = "Activos ponderados por riesgo"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+qualifiers = ["rules", "as_of"]
+as_of_close = true
+read_by = "the bank block"
+scope = "total, of the prudential group"
+
+[[measure]]
+id = "cet1_ratio_printed"
+label_es = "Ratio CET1 que publica el banco"
+unit = "fraction"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+qualifiers = ["rules", "as_of"]
+as_of_close = true
+read_by = "the bank block"
+scope = "on the same rules and date as its amounts"
+
+[[measure]]
+id = "cet1_requirement"
+label_es = "CET1 exigido (Pilar 1, Pilar 2 y colchones)"
+unit = "fraction"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "Pillar 1 plus the Pillar 2 requirement plus the buffers; the supervisor's guidance is not in it"
+
+[[measure]]
+id = "lcr"
+label_es = "LCR que publica el banco"
+unit = "fraction"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+maximum = 2000
+qualifiers = ["average"]
+read_by = "the bank block"
+scope = "liquidity coverage ratio of the group"
+
+[[measure]]
+id = "nsfr"
+label_es = "NSFR que publica el banco"
+unit = "fraction"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+maximum = 1000
+qualifiers = ["as_of"]
+as_of_close = true
+read_by = "the bank block"
+scope = "net stable funding ratio"
+
+[[measure]]
+id = "insured_deposits"
+label_es = "Depósitos garantizados"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = true
+effect = false
+read_by = "the bank block"
+scope = "deposits covered by a guarantee scheme"
+
+[[measure]]
+id = "bonds_book"
+label_es = "Bonos a coste amortizado, en libros"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "debt securities at amortised cost only"
+
+[[measure]]
+id = "bonds_fair_value"
+label_es = "Bonos a coste amortizado, a valor razonable"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+read_by = "the bank block"
+scope = "the same bonds, at fair value"
+
+[[measure]]
+id = "bond_hedges"
+label_es = "Ajuste por coberturas dentro del valor en libros"
+unit = "money"
+group = "value"
+groups = { bank = "capital_funding" }
+needs_definition = false
+effect = false
+negative = true
+signed_parts = true
+absent = true
+read_by = "the bank block"
+scope = "the hedge adjustment inside bonds_book, with its sign"
```

- [ ] **Step 4: The command and the checks**

Modify `src/valor/printed.py`:

```diff
@@ -92,6 +92,8 @@ class MeasureDef:
     places: tuple[str, ...] = ()  # where a part was booked, or what it is; one part alone is then enough
     place_required: bool = False  # every figure says its place, so --value is refused
     signed_parts: bool = False  # parts of opposite sign add up, each with the sign it is printed with
+    magnitudes: bool = False  # parts add up whatever sign each is printed with: they are all charges
+    unquantified: bool = False  # --unquantified: a place that holds some of it and prints no amount
     absent: bool = False  # --absent: there is none in that year, with the page and the passage that show it
     qualifiers: tuple[str, ...] = ()  # compulsory
     optional_qualifiers: tuple[str, ...] = ()
@@ -264,6 +266,40 @@ class PrintedMeasure:
                 **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {})}
 
 
+def _figure_amounts(entry: Mapping[str, Any]) -> list[tuple[str | None, Decimal, Decimal]]:
+    """(place, amount, half a unit of its last printed decimal) of each quantified figure of a record."""
+    out = []
+    for part in entry["printed"]:
+        if part.get("figure") is None:
+            continue
+        typed = Decimal(part["figure"].replace(",", ""))
+        scale = SCALES[part["scale"]] if part.get("scale") else Decimal("0.01")  # no scale: a percentage
+        half = Decimal(5).scaleb(typed.as_tuple().exponent - 1)
+        out.append((part.get("place"), typed * scale, half * scale))
+    return out
+
+
+def half_unit(entry: Mapping[str, Any]) -> Decimal:
+    """How far the figure of a record can be from its value by the rounding of what is printed, in the units
+    of the value."""
+    return sum((half for _, _, half in _figure_amounts(entry)), Decimal(0))
+
+
+def place_amounts(entry: Mapping[str, Any]) -> dict[str, Decimal]:
+    """The amounts of a record with places, added up by place. Empty for ``--absent``."""
+    out: dict[str, Decimal] = {}
+    for place, amount, _ in _figure_amounts(entry):
+        out[place] = out.get(place, Decimal(0)) + amount
+    return out
+
+
+def unquantified_places(entry: Mapping[str, Any]) -> frozenset[str]:
+    """The places a record names with no amount of its own (``--unquantified``)."""
+    if entry["effect"] == "absent":
+        return frozenset()
+    return frozenset(p["place"] for p in entry["printed"] if p.get("figure") is None and p.get("place"))
+
+
 CHECK_TOLERANCE = Decimal("0.005")
 LEASE_TAG_TOLERANCE = Decimal("0.01")
 FAIR_VALUE_TAG = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"
@@ -397,6 +433,16 @@ def _units(figure: str, scale: str, definition: MeasureDef) -> Decimal:
     return units.to_integral_value()
 
 
+def _blank(item: str, definition: MeasureDef) -> Part:
+    """``<place>@<page>`` of ``--unquantified``."""
+    place, at, page = item.partition("@")
+    if not definition.unquantified:
+        raise _usage(f"--unquantified is not of {definition.id}")
+    if not at or place not in definition.places or not (page.isascii() and page.isdecimal()):
+        raise _usage(f"--unquantified is <place>@<page>, the place one of {', '.join(definition.places)}")
+    return Part(None, int(page), None, place)
+
+
 def _value(definition: MeasureDef, parts: Sequence[Part], below: Sequence[bool] = ()) -> Decimal:
     """``below`` says, part by part, which are printed as negative: it is given for ``signed_parts`` only."""
     if definition.unit in ("money", "shares"):
@@ -502,7 +548,8 @@ def add_printed_measure(
         published: str | None = None, folder: Path | None = None, own_companies: Sequence[str] = (),
         negative: bool | None = None, report: dict[str, str] | None = None,
         at_most: str | None = None, absent: bool | None = None, kind: str = "general",
-        qualifiers: Mapping[str, str] | None = None) -> PrintedMeasure:
+        qualifiers: Mapping[str, str] | None = None,
+        unquantified: Sequence[str] = ()) -> PrintedMeasure:
     """Record a measure after every check; nothing is written if one fails (a refused command leaves no
     row, no document and no file)."""
     found = catalogue().get(measure)
@@ -584,7 +631,11 @@ def add_printed_measure(
         if not scaled and scale not in (None, "units"):
             raise _usage(f"{measure} is typed as printed: it takes no --scale")
         figures = [Part(value, page, scale if scaled else None)]
-    if any(f.page < 1 for f in figures):
+    blanks = [_blank(item, found) for item in unquantified]
+    if blanks and not parts:
+        raise _usage("--unquantified goes with the amounts that are printed, each in a --part: a year with "
+                     "no amount at all is not recorded")
+    if any(f.page < 1 for f in (*figures, *blanks)):
         raise _usage("the page is 1 or more")
 
     total = None
@@ -631,14 +682,16 @@ def add_printed_measure(
                                   "--definition-page)")
 
     # the pages: the quotations, each figure, the event and the definition
-    placed = [*figures, *([] if after is None else [Part(after.figure, after.page, after.scale)])]
+    placed = [*figures, *blanks,
+              *([] if after is None else [Part(after.figure, after.page, after.scale)])]
     with _as_printed():
         check_quotes(quotes, BACKS, max(MAX_QUOTES, len(placed)))
         held = _quoted_on(pdf, quotes, [f.page for f in placed])
         marks = {page: quoted_marks(pdf, page, held[page]) for page in held}
         if effect != "absent" and not zero:
             for part in placed:
-                _check_figure(pdf, part, held, marks[part.page])
+                if part.figure is not None:
+                    _check_figure(pdf, part, held, marks[part.page])
             signs = [_only_negative(f.figure, held[f.page], marks[f.page]) for f in figures]
             added = [below for f, below in zip(figures, signs, strict=True) if f.place != TREASURY]
             if parts and found.signed_parts:
@@ -650,7 +703,7 @@ def add_printed_measure(
                             f"{part.figure} is quoted both with and without a minus, so its sign cannot be "
                             "told: quote a narrower passage, one that prints it once")
                 total = _value(found, figures, signs)
-            elif parts and any(added) and not all(added):
+            elif parts and not found.magnitudes and any(added) and not all(added):
                 raise PrintedMeasureError("printed_measure_negative",
                                           "some parts are printed with a minus or in parentheses and others "
                                           "are not: they cannot be added; record the total the document "
@@ -701,7 +754,7 @@ def add_printed_measure(
         bound, total = total, Decimal(0)
 
     row = (company_id, measure, fiscal_year, None if total is None else format(total, "f"), effect,
-           stored_currency, json.dumps([f.as_dict() for f in figures]),
+           stored_currency, json.dumps([f.as_dict() for f in (*figures, *blanks)]),
            json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
            None if definition is None else " ".join(definition.split()), definition_page, basis,
            None if appraiser is None else appraiser.strip(), holders,
```

Modify `src/valor/cli.py`:

```diff
@@ -1211,6 +1211,7 @@ PRINTED_USAGE = ('usage: valor printed-measure <company> --measure <id> --fiscal
                  '--quote "<text>" [...] --reason "<text>" [--definition "<text>" --definition-page <N>] '
                  '[--basis nta|nrv|ndv|assets_less_debt --appraiser "<name>"] [--holders parent|all] '
                  '[--later "<N>@<page>" --later-quote "<text>" --later-page <N> --later-until <year>] '
+                 '[--unquantified <place>@<page>] '
                  '[--currency <code>] [--url <address> [--published YYYY-MM-DD]]; '
                  'or: valor printed-measure <company> remove <id>')
 # the options of the command that are arguments of ``add_printed_measure`` under the same name
@@ -1228,8 +1229,8 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
     try:
         removing = len(rest) == 3 and rest[1] == "remove"
         if removing:
-            others = (args.pdf, args.part, args.quote, args.url, args.published, *given.values(),
-                      *answers.values())
+            others = (args.pdf, args.part, args.unquantified, args.quote, args.url, args.published,
+                      *given.values(), *answers.values())
             if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18) or any(
                     v is not None for v in others):
                 raise CliError("usage", PRINTED_USAGE)
@@ -1253,7 +1254,8 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
         kind = kind_in(company)
         created = add_printed_measure(
             ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
-            parts=args.part or (), facts=_facts(ctx, company), today=today, reporting_currency=currency,
+            parts=args.part or (), unquantified=args.unquantified or (),
+            facts=_facts(ctx, company), today=today, reporting_currency=currency,
             basis_events=detail.get("basis_events", ()), url=url, published=published,
             own_companies=[other.company_id] if other is not None else [],
             folder=ctx.config.docs_dir / "pdf", report=report,
@@ -2597,6 +2599,8 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--scale", help="units, thousands, millions or billions (money and shares)")
     s.add_argument("--part", action="append", help="<N>@<page>[:<scale>], 2 to 8, added up, in place of "
                                                    "--value and --page")
+    s.add_argument("--unquantified", action="append", metavar="PLACE@PAGE",
+                   help="regulatory_charges: a place that holds part of it with no amount of its own")
     s.add_argument("--effect", help="raises, lowers or absent: what the item did to the result")
     s.add_argument("--negative", action="store_const", const=True,
                    help="the figure is a loss or a net cash (only the measures that can be below zero)")
```

Modify `src/valor/breaks.py`:

```diff
@@ -58,9 +58,7 @@ BREAKS: dict[str, tuple[Break, ...]] = {
 # Names above that are neither a chart line nor a printed measure: the name of a metric, or a figure that the
 # plan of a kind adds (that plan takes it out of here when it enters the chart or the catalogue).
 PLANNED = frozenset({
-    "loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio", "coverage_printed", "cost_of_risk",
-    "gross_income", "operating_costs", "efficiency", "risk_weighted_assets", "cet1_ratio_printed",
-    "cet1_ratio", "rwa_density", "cet1_headroom", "net_interest_income", "insurance_revenue",
+    "cost_of_risk", "efficiency", "cet1_ratio", "rwa_density", "cet1_headroom", "insurance_revenue",
     "insurance_service_expenses", "insurance_service_result", "reinsurance_result", "insurance_assets",
     "reinsurance_assets", "reinsurance_liabilities", "float", "combined_ratio", "loss_ratio",
     "expense_ratio", "past_claims_estimate", "underwriting_margin", "roe", "float_cost", "investment_yield",
```

- [ ] **Step 5: What the skill contract and the list of measures say**

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -283,7 +283,7 @@ fcf = ["leases_inside_debt", "simple_vs_total_capex", "lease_principal_not_tagge
 real_estate = ["kind.kind", "kind.also", "kind.candidate", "property_owner", "developer", "holding", "total_debt", "total_leases", "company_net_debt", "debt_due_3y", "average_debt_cost", "ltv", "jv_net_debt_share", "fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains", "epra_earnings", "shareholder_distributions", "rent_result", "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy", "development_inventory", "order_book", "property_operating_result", "operating_yield", "result_on_property", "net_debt_operating_result", "interest_cover_property", "debt_due_3y_share", "fair_value_share", "payout_epra", "diluted_shares_growth", "distributions", "shares_diluted", "rent_yield", "debt_cost", "development_return", "mixed_company", "absent", "lowers", "total_debt_below_tags", "total_leases_differ_from_tags", "tag_sign_differs", "tag_amount_differs", "impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon", "trading_margin", "trading_sales", "trading_cost", "company_ffo"]
 
 # the measures and the check that banks and insurers share
-financials = ["insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding", "dividends_paid", "share_repurchases", "dividends_paid_differ_from_tag", "treasury", "absent"]
+financials = ["insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding", "dividends_paid", "share_repurchases", "dividends_paid_differ_from_tag", "treasury", "absent", "in_income", "in_costs", "separate", "in_tax", "in_equity", "unknown", "customer_loans", "net_interest_income", "gross_income", "loan_impairment", "operating_costs", "regulatory_charges", "rote_printed", "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions", "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital", "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr", "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges", "bank"]
 
 # Added by Task 15: words of the auditors, the judge and the guides (a round of the record, the run file).
 interrogation = ["auditors.model", "change", "reason", "verdict", "seen", "falls", "group", "asked", "listed", "at_most"]
```

Modify `plugin/skills/value-analyst/references/printed-measures.md`:

```diff
@@ -14,10 +14,11 @@ and marks them as printed.
 - A figure is typed without marks of thousands, with at most a decimal point, whatever the page does: «64.250»
   and «31,400» are refused as ambiguous: type `64250@41` or `31400@42` in a part, 31400 after `--value`. No
   sign is typed.
-- A percentage (`average_debt_cost`, `ltv`, `occupancy`, `development_margin`, `net_initial_yield`) is the number before the sign,
+- A percentage (`average_debt_cost`, `ltv`, `occupancy`, `development_margin`, `net_initial_yield`, `rote_printed`,
+  `efficiency_printed`, `bad_loan_ratio`, `coverage_printed`, `cet1_ratio_printed`, `cet1_requirement`, `lcr`, `nsfr`) is the number before the sign,
   3.15 for «3.15 %», and takes no `--scale`; `nav_per_share` takes none either.
 - `--negative` when the figure is a loss or a net cash (`company_net_debt`, `epra_earnings`, `rent_result`,
-  `development_result`, `development_margin`, `company_ffo`).
+  `development_result`, `development_margin`, `company_ffo`, `rote_printed`, `bond_hedges`).
 - `--effect raises|lowers|absent` for `fair_value_change`, `jv_result_in_operating_result`,
   `disposal_and_bargain_gains`, `development_one_off_sales`, `impairments`, `financial_value_change`,
   `tax_on_adjustments`, `jv_adjustments`, `minority_adjustments`, `hybrid_coupon` and `trading_margin`; `absent`
@@ -181,6 +182,24 @@ A bank and an insurer are not analysed yet. Their shared measures are already in
   When `valor printed-measure` answers `dividends_paid_differ_from_tag` in `checks`, the page and the
   tagged accounts differ.
 
+## A bank's figures
+
+Every one of them takes `--perimeter group`:
+
+- Check and result: `customer_loans` (net, without bonds), `net_interest_income`, `gross_income`, `loan_impairment` (only
+  when the tag is missing or wrong), `operating_costs`, `regulatory_charges`, `rote_printed`, `efficiency_printed`.
+- Credit: `bad_loans`, `bad_loan_base` and `bad_loan_ratio` (each with `--base`), `credit_provisions`, `coverage_printed`,
+  `refinanced_loans`, `foreclosed_net`.
+- Capital and funding: `cet1_capital`, `risk_weighted_assets` and `cet1_ratio_printed` (each with `--rules` and `--as-of`),
+  `cet1_requirement`, `lcr` (`--average`), `nsfr` (`--as-of`), `insured_deposits`, `bonds_book`, `bonds_fair_value`,
+  `bond_hedges`.
+
+`regulatory_charges` is one record per year with one `--part` per amount, ending in the place where it was booked
+(`in_income`, `in_costs`, `separate`, `in_tax`, `in_equity`, `unknown`):
+`--part "29563@93:thousands/in_income" --part "123@94:thousands/in_tax"`. A place that holds part of it and prints no
+amount goes in `--unquantified in_income@93`, with a `--quote` of that page. `refinanced_loans`, `foreclosed_net`,
+`bond_hedges` and `regulatory_charges` take `--absent`.
+
 ## Using one
 
 - The note names it as the company's: «valor neto de los activos según la empresa», with its definition at the first mention.
```

- [ ] **Step 6: Run the tests and ruff**

Run: `$T tests/test_bank_records.py tests/test_printed.py tests/test_skill_contract.py tests/test_no_commands_printed.py tests/test_no_raw_codes.py tests/test_reasons.py && .venv/bin/ruff check src tests`

Expected: PASS (about 6 minutes on a loaded machine).

- [ ] **Step 7: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-3"
file = "src/valor/printed.py"
old = 'half = Decimal(5).scaleb(typed.as_tuple().exponent - 1)'
new = 'half = Decimal(0)'
tests = ["tests/test_bank_records.py"]
note = "the rounding of what is printed"

[[mutation]]
task = "bank-3"
file = "src/valor/printed.py"
old = 'if not at or place not in definition.places or not (page.isascii() and page.isdecimal()):'
new = 'if not at:'
tests = ["tests/test_bank_records.py"]
note = "an unquantified place is one of the measure's, with its page"

[[mutation]]
task = "bank-3"
file = "src/valor/printed.py"
old = 'if blanks and not parts:'
new = 'if False:'
tests = ["tests/test_bank_records.py"]
note = "--unquantified never records a year with no amount"

[[mutation]]
task = "bank-3"
file = "src/valor/printed.py"
old = 'if not definition.unquantified:'
new = 'if False:'
tests = ["tests/test_bank_records.py"]
note = "--unquantified only for the charges"

[[mutation]]
task = "bank-3"
file = "src/valor/printed.py"
old = 'elif parts and not found.magnitudes and any(added) and not all(added):'
new = 'elif parts and any(added) and not all(added):'
tests = ["tests/test_bank_records.py"]
note = "parts of the charges may be printed with both signs"
```

Run: `.venv/bin/python tools/mutate.py --task bank-3`

Expected: 5 of 5 rows KILLED.

- [ ] **Step 8: Commit**

```bash
git add src plugin tests tools/mutations.toml
git commit -m "feat: the recorded figures of a bank, and a levy with no amount of its own"
```

## Task 4a: The figures of a bank on its equity and over its income

The first of the three parts of the block: tangible book value, returns, the balance sheet and what is paid out.
4b adds the levies and the efficiency; 4c adds bad loans, capital, the crosses and `block()`. None of it is in
`valor metrics` yet (Task 8).

**Where to start.** `claude/banks-task-3` (`4c1b90b`, which already holds the base's shared figures) with
`claude/banks-tasks-1-2` (`fa6db89`) merged into it: this task reads `banktags` of Task 1. The merge conflicts
in three files. In `src/valor/kinds.py` and `tests/test_kinds.py` keep both new fields, `intangibles_total` and
`bank_tags` (both true for a bank). In `tools/mutations.toml` keep the rows of both sides and check that it
still parses: a `[[mutation]]` header is easily lost or doubled.

**Decided here.**

- **A record without a perimeter needs no rule of its own.** The base's `metrics.blocks.recorded` answers
  `record_without_qualifier:perimeter`, and the command refuses `--perimeter solo` for a bank's measures. An
  earlier draft dropped those records in `calc.py`: redundant, and it hid the reason.
- **A tagged impairment below zero is a gap**, `bank_tag_sign:loan_impairment`. It is a net release or the
  expense tagged the wrong way round, and the filing does not say which. The record from the page settles it.
- **`operating_costs` says when it differs from its two tags** (`record_differs_from_tag`), like the other
  records that stand in for a tag: in the Italian format the tags give 592 where the statement prints 356.
- **Year-end shares are issued less treasury**, not the average: 898,696,272 and 898,677,068 at Bankinter
  (p. 79 and 80).
- **Row 12 is labelled «Crecimiento del valor contable tangible por acción más dividendos»**, because it is a
  growth, and the bond row «Ganancia (+) o pérdida (−) latente en bonos / CET1», because the figure keeps its
  sign. Both differ in words from the spec's table.

**Files:**
- Modify: `src/valor/cli.py`
- Create: `src/valor/metrics/bank.py`
- Modify: `src/valor/metrics/equity.py`
- Modify: `src/valor/printed.py`
- Modify: `src/valor/reasons.py`
- Test (create): `tests/bank_support.py`
- Test (create): `tests/test_bank_acceptance.py`
- Test (create): `tests/test_bank_metrics.py`
- Test (create): `tests/test_bank_traps.py`
- Test (modify): `tests/test_printed.py`
- Test (modify): `tests/test_reasons.py`
- Modify: `tools/mutations.toml` (rows `bank-4a`)

**Interfaces:**
- Consumes: `banktags.TAGS` and `banktags.CONFLICT` (Task 1), `company.detail["bank"]` (as `Grid.raw`),
  `metrics.equity` (`owners_profit_after_coupon`, `tangible_equity`, `tbv_per_share`, `dividends`, `payout`,
  `SHARES_GAP`), `metrics.blocks.recorded(g, measure, y, concept)`, `Grid.average`, `Grid.crossed`,
  `Grid.recorded`.
- Produces, in `valor.metrics.bank`: `figure(g, measure, y) -> Val` (the record, else the tag for the four
  measures that have one, else a gap); `deposits(g, y)`, `operating_costs(g, y)`; `SERIES: dict[str,
  Callable[[Grid, int], Val]]` with `tangible_equity`, `tbv_per_share`, `rote`, `return_on_assets`,
  `asset_leverage`, `net_interest_on_assets`, `cost_of_risk`, `losses_over_margin`, `loans_to_deposits`,
  `tbv_growth_with_dividends`, `payout`; `series(g, years) -> dict[str, dict[str, Val]]`; `FOR_SALE_GAP`,
  `CONFLICT_GAP`, `NO_TAG_GAP`, `SIGN_GAP`, `FOR_SALE_SHARE`.
- Also produces, in `printed.cross_checks`: `record_differs_from_tag`, when a recorded figure stands in for a
  tag of `banktags.TAGS` (or `operating_costs` for the two it replaces) and is more than 0.5 % from it. A tag in
  conflict is compared with nothing. It never blocks.
- Also produces: `equity.grid_raw` covers `detail["bank"]`, and the grid of `cli.py` that cross-checks a record
  takes it as `raw=`.
- `tbv_growth_with_dividends` is not cut by a merger or a sale (a figure per share) and is a gap across a
  restated basis or a change of standard that moves `total_equity`.
- Gap codes: `bank_business_for_sale`, `bank_tag_conflict:<key>`, `bank_tag_missing:<key>`,
  `bank_tag_sign:<key>`, `customer_loans_not_answered`.

Every figure of the tests was read on the page their comment names (`~/.cache/banks`: the CNMV's printed
accounts; ING's annual report; FinecoBank's Accounts and Reports 2025; CaixaBank's from the tagged notes of its
filing, which have no page). Bankinter's 2023 openings are the comparatives that its 2024 filing tags. The data
files hold records and tags that only 4b and 4c read: they are written whole here.

- [ ] **Step 1: The test data**

Create `tests/bank_support.py`:

```python
"""A bank for the tests of the banks plan: the figures of Bankinter 2025 and 2024, in thousands of euros, from
the group's accounts as the CNMV publishes them (page = page of the printed register file). Public figures;
no PDF is stored."""

from __future__ import annotations

from decimal import Decimal as D

from metric_support import C, facts_of
from realestate_support import entry, printed

from valor.banktags import HELD_FOR_SALE
from valor.calc import Grid
from valor.realestate import Kind

THOUSAND = D(1000)
BANK = Kind("bank", None, None, {}, None)
YEARS = [2023, 2024, 2025]
# chart lines. 2023 is the comparative that the 2024 filing tags (not read on a page).
LINES = {"total_assets": (113_011_600, 121_971_823, 131_018_892),          # p. 12
         "other_intangibles": (302_000, 320_446, 370_906),                 # p. 12, goodwill included
         "total_equity": (5_322_940, 5_877_665, 6_411_484),                # p. 14
         "net_profit_attrib": (None, 952_971, 1_089_976)}                  # p. 15
TAGGED = {"InterestRevenueExpense": (None, 2_278_408, 2_237_092),           # p. 15
          "GrossProfit": (None, 2_901_478, 3_046_869),                      # p. 15
          "AdministrativeExpense": (None, 966_269, 1_009_125),              # p. 15
          "DepreciationAndAmortisationExpense": (None, 87_453, 90_358),     # p. 15
          "ImpairmentLossOnFinancialAssets": (None, 359_100, 312_500),      # ESEF tag
          "LoansAndAdvancesToCustomers": (74_199_000, 77_060_329, 80_675_874),
          "DepositsFromCustomers": (None, 86_308_704, 96_190_234),          # p. 13
          HELD_FOR_SALE: (None, 164_523, 133_362)}                          # p. 12
MONEY = {"customer_loans": (74_199_000, 77_060_329, 80_675_874),
         "shares_outstanding": (None, None, None),
         "hybrid_coupon": (None, 30_758, 41_350),                           # p. 82
         "dividends_paid": (None, 462_348, 516_717),                        # p. 19
         "bad_loans": (None, 1_883_804, 1_811_685),                         # p. 134 and 202
         "bad_loan_base": (None, 89_204_429, 93_184_129),
         "credit_provisions": (None, 1_296_822, 1_230_032),
         "cet1_capital": (None, 5_272_237, 5_781_431),                      # p. 167
         "risk_weighted_assets": (None, 42_475_608, 45_453_891),
         "bonds_book": (None, 14_226_418, 15_101_561),                      # p. 112 and 115
         "bonds_fair_value": (None, 13_941_980, 15_058_078)}
PERCENT = {"bad_loan_ratio": (None, "2.11", "1.94"), "cet1_ratio_printed": (None, "12.41", "12.72"),
           "cet1_requirement": (None, "8.01", "8.36"), "lcr": (None, None, "181.2")}  # p. 143 and 167
SHARES = {2024: D(898_677_068), 2025: D(898_696_272)}  # p. 79 and 80, issued less treasury
CHARGES = {2024: [("3,791", "in_income"), ("95,001", "in_income"), (None, "in_income")],     # p. 93
           2025: [("4,335", "in_income"), (None, "in_income")]}


def record(measure, year, *, thousands=None, percent=None, shares=None, parts=None, absent=False,
           group=True, **qualifiers):
    """An entry as ``printed`` stores it, with what the page prints."""
    figures, value, effect = [], None, None
    if thousands is not None:
        value = D(thousands) * THOUSAND
        figures = [{"figure": str(thousands), "page": 1, "scale": "thousands"}]
    if percent is not None:
        value, figures = D(percent) / 100, [{"figure": percent, "page": 1, "scale": None}]
    if shares is not None:
        value, figures = D(shares), [{"figure": str(int(shares)), "page": 1, "scale": "units"}]
    if parts is not None:
        figures = [{"figure": f and f.replace(",", ""), "page": 93, "scale": "thousands" if f else None,
                    "place": p} for f, p in parts]
        value = sum((D(f.replace(",", "")) * THOUSAND for f, _ in parts if f), D(0))
    if absent:
        value, effect, figures = None, "absent", [{"figure": None, "page": 1, "scale": None}]
    if measure == "hybrid_coupon" and not absent:
        effect = "raises"
    out = entry(measure, year, value=value, effect=effect)
    said = dict({"perimeter": "group"} if group else {}, **qualifiers)
    return {**out, "printed": figures, **({"qualifiers": said} if said else {})}


def qualifiers_of(measure, year):
    """The qualifiers the command asks of these measures."""
    if measure.startswith("bad_loan"):
        return {"base": "loans_and_guarantees"}
    if measure in ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed"):
        return {"rules": "full", "as_of": f"{year}-12-31"}
    return {"average": "closing"} if measure == "lcr" else {}


def records(*, without=()):
    out = []
    for i, year in enumerate(YEARS):
        for measure, values in MONEY.items():
            if values[i] is not None:
                out.append(record(measure, year, thousands=values[i], **qualifiers_of(measure, year)))
        for measure, values in PERCENT.items():
            if values[i] is not None:
                out.append(record(measure, year, percent=values[i], **qualifiers_of(measure, year)))
        out.append(record("hybrid_capital", year, absent=True))      # p. 14: no instrument inside equity
        if year > 2023:
            out.append(record("shares_outstanding", year, shares=SHARES[year]))
            out.append(record("share_repurchases", year, absent=True))
            out.append(record("regulatory_charges", year, parts=CHARGES[year]))
    return [e for e in out if (e["measure"], e["fiscal_year"]) not in without
            and e["measure"] not in without]


def lines(**changed):
    out = {name: [C(None) if v is None else D(v) * THOUSAND for v in values]
           for name, values in LINES.items()}
    return {**out, **changed}


def tagged(**changed):
    """``detail["bank"]``; ``changed`` is concept -> (2023, 2024, 2025) in thousands, or ``conflict``."""
    out = {}
    for concept, values in {**TAGGED, **changed}.items():
        for year, value in zip(YEARS, values, strict=True):
            if value is not None:
                out.setdefault(str(year), {})[concept] = (value if value == "conflict"
                                                          else str(D(value) * THOUSAND))
    return out


def bank_grid(*, entries=None, raw=None, events=(), chart_lines=None):
    return Grid(facts_of(chart_lines or lines(), years=YEARS), events, kind=BANK,
                printed=printed(*(records() if entries is None else entries)),
                raw=tagged() if raw is None else raw)


__all__ = ["BANK", "YEARS", "bank_grid", "lines", "record", "records", "tagged"]
```

- [ ] **Step 2: The failing tests**

Create `tests/test_bank_metrics.py`:

```python
"""The formulas of a bank against the figures of the spec (Bankinter 2025 and 2024)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest
from bank_support import bank_grid, record, records, tagged

from valor.banktags import HELD_FOR_SALE
from valor.metrics import bank, equity

# name: (2024, 2025, scale, places), as the spec prints them
ACCEPTANCE = {
    "tbv_per_share": ("6.18", "6.72", 1, 2), "rote": ("17.4", "18.1", 100, 1),
    "return_on_assets": ("0.78", "0.83", 100, 2), "asset_leverage": ("22.2", "21.8", 1, 1),
    "net_interest_on_assets": ("1.94", "1.77", 100, 2), "cost_of_risk": ("0.47", "0.40", 100, 2),
    "loans_to_deposits": ("89", "84", 100, 0), "payout": ("50", "49", 100, 0),
    "tbv_growth_with_dividends": (None, "18.0", 100, 1),
}


def shown(val, scale, places):
    assert val.value is not None, val
    return str((val.value * scale).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


@pytest.mark.parametrize("name", ACCEPTANCE)
def test_the_figures_of_the_acceptance_case(name):
    before, last, scale, places = ACCEPTANCE[name]
    g = bank_grid()
    for year, expected in ((2024, before), (2025, last)):
        if expected is not None:
            assert shown(bank.SERIES[name](g, year), scale, places) == expected, (name, year)


@pytest.mark.parametrize(("gone", "gap", "blocked"), [
    ("customer_loans", "customer_loans_not_answered", ("cost_of_risk", "loans_to_deposits"))])
def test_a_missing_record_is_a_gap(gone, gap, blocked):
    g = bank_grid(entries=records(without=(gone,)))
    for name in blocked:
        val = bank.SERIES[name](g, 2025)
        assert val.value is None and gap in val.reason, val  # wrapped: missing_input:x@y(gap)


def test_a_closing_without_an_answer_is_never_averaged():
    g = bank_grid(entries=records(without=(("customer_loans", 2024),)))
    assert bank.cost_of_risk(g, 2025).value is None
    assert "customer_loans_not_answered" in bank.cost_of_risk(g, 2025).reason


def test_a_record_without_perimeter_is_not_read():
    g = bank_grid(entries=[record("customer_loans", 2025, thousands=1, group=False)])
    got = bank.figure(g, "customer_loans", 2025)
    assert (got.value, got.reason) == (None, "record_without_qualifier:perimeter")


def test_two_tags_that_disagree_are_a_gap():
    raw = tagged(ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9=(
        None, 1, 1))
    val = bank.figure(bank_grid(raw=raw), "loan_impairment", 2025)
    assert (val.value, val.reason) == (None, "bank_tag_conflict:loan_impairment")


def test_a_tag_in_conflict_is_a_gap():
    g = bank_grid(raw=tagged(GrossProfit=(None, "conflict", "conflict")))
    assert "bank_tag_conflict:gross_income" in bank.losses_over_margin(g, 2025).reason


def test_a_tagged_impairment_below_zero_is_a_gap():
    g = bank_grid(raw=tagged(ImpairmentLossOnFinancialAssets=(None, 359_100, -312_500)))
    val = bank.figure(g, "loan_impairment", 2025)
    assert (val.value, val.reason) == (None, "bank_tag_sign:loan_impairment")
    assert "bank_tag_sign" in bank.cost_of_risk(g, 2025).reason
    assert bank.figure(g, "loan_impairment", 2024).value == D(359_100_000)


@pytest.mark.parametrize(("assets_share", "expected"), [("0.0099", True), ("0.0101", False)])
def test_a_business_for_sale(assets_share, expected):
    held = int(D(131_018_892) * D(assets_share))
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, held)}))
    assert (bank.cost_of_risk(g, 2025).value is not None) is expected
    assert bank.rote(g, 2025).value is not None


def test_a_discontinued_result():
    g = bank_grid(raw=tagged(ProfitLossFromDiscontinuedOperations=(None, None, 5)))
    assert bank.net_interest_on_assets(g, 2025).reason == bank.FOR_SALE_GAP
    assert bank.return_on_assets(g, 2025).value is not None


def test_the_grid_of_a_company_holds_the_tags_of_a_bank():
    detail = {"bank": {"2025": {"GrossProfit": "1"}}, "intangibles_total": {"2025": {"Total": "2"}}}
    assert equity.grid_raw(detail) == {"2025": {"GrossProfit": "1", "Total": "2"}}


def test_costs_without_the_depreciation_tag_are_a_gap_not_the_expenses_alone():
    g = bank_grid(raw=tagged(DepreciationAndAmortisationExpense=(None, None, None)))
    assert bank.operating_costs(g, 2025).reason == "measure_not_recorded:operating_costs"


def test_a_held_for_sale_figure_in_conflict_stops_the_ratio():
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, "conflict")}))
    assert bank.cost_of_risk(g, 2025).reason == "bank_tag_conflict:held_for_sale"
```

Create `tests/test_bank_traps.py`:

```python
"""The traps of the spec's acceptance that the three banks do not spring by themselves. In each the right
answer is a gap or a note, never a zero."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import BANK, bank_grid, lines, record, records, tagged
from metric_support import C, facts_of
from realestate_support import printed

from valor.calc import Grid
from valor.metrics import bank, equity
from valor.printed import cross_checks

PERIMETER_2025 = {"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True, "every_total": True,
                  "evidence": "basis reading 1"}


def without(*names):
    return bank_grid(entries=records(without=names))


@pytest.mark.parametrize(("name", "gap"), [
    ("hybrid_capital", "hybrid_capital_not_answered"), ("hybrid_coupon", "hybrid_coupon_not_answered")])
def test_principal_and_coupon_unanswered_are_two_gaps(name, gap):
    got = bank.rote(without((name, 2025)), 2025)
    assert got.value is None and gap in got.reason, got


def test_a_dividend_tag_never_stands_in_for_the_record():
    g = without(("dividends_paid", 2025))
    for name in ("payout", "tbv_growth_with_dividends"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "dividends_paid_not_answered" in got.reason, got


def test_minorities_are_not_the_owners_equity():
    plain = bank.tangible_equity(bank_grid(), 2025).value
    held = bank_grid(chart_lines=lines(minorities_bs=[C(None), C(0), D(1_000_000_000)]))
    assert bank.tangible_equity(held, 2025).value == plain - D(1_000_000_000)


def test_a_tangible_book_under_zero_gives_no_return_and_no_leverage():
    g = bank_grid(chart_lines=lines(other_intangibles=[D(10**13)] * 3))
    for name in ("tangible_equity", "rote", "asset_leverage"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "denominator<=0:tangible_equity" in got.reason, (name, got)


def test_a_year_of_loss_is_a_negative_return_and_no_payout():
    values = [C(None), D(952_971_000), D(-1_000_000_000)]
    g = bank_grid(chart_lines=lines(net_profit_attrib=values))
    assert bank.rote(g, 2025).value < 0
    assert bank.payout(g, 2025).value is None


@pytest.mark.parametrize("name", ["rote", "return_on_assets", "asset_leverage", "net_interest_on_assets",
                                  "cost_of_risk"])
def test_no_average_across_a_merger(name):
    g = bank_grid(events=[PERIMETER_2025])
    got = bank.SERIES[name](g, 2025)
    assert got.value is None and "accounting_break_perimeter:2025" in got.reason, got


def test_the_figures_per_share_stay_across_a_merger():
    g = bank_grid(events=[PERIMETER_2025])
    assert bank.tbv_growth_with_dividends(g, 2025).value is not None


@pytest.mark.parametrize("change", [
    {"id": "restated_basis", "first_fiscal_year": 2025, "lines": ["total_equity"]},
    {"id": "ifrs17", "first_fiscal_year": 2025, "lines": ["total_equity"], "cut": True}])
def test_no_growth_of_the_book_across_a_restatement_of_the_equity(change):
    got = bank.tbv_growth_with_dividends(bank_grid(events=[change]), 2025)
    assert got.value is None and got.reason.endswith(":2025"), got


def test_gross_income_is_never_read_from_revenue():
    raw = tagged()
    for year in raw.values():
        if "GrossProfit" in year:
            year["Revenue"] = year.pop("GrossProfit")
    got = bank.losses_over_margin(bank_grid(raw=raw), 2025)
    assert got.value is None and "measure_not_recorded:gross_income" in got.reason, got


def test_a_figure_the_record_gives_replaces_the_tag():
    g = bank_grid(entries=[*records(), record("gross_income", 2025, thousands=4_000_000)])
    assert bank.figure(g, "gross_income", 2025).value == D(4_000_000_000)
    assert bank.losses_over_margin(g, 2025).value < bank.losses_over_margin(bank_grid(), 2025).value


@pytest.mark.parametrize(("thousands", "said"), [(2_237_092, False), (2_240_000, False), (2_100_000, True)])
def test_a_record_that_differs_from_its_tag_says_so(thousands, said):
    entry = record("net_interest_income", 2025, thousands=thousands)
    assert ("record_differs_from_tag" in cross_checks(entry, bank_grid())) is said


def test_a_record_with_no_tag_or_with_a_tag_in_conflict_is_compared_with_nothing():
    entry = record("net_interest_income", 2025, thousands=1)
    for tags in ({}, {"InterestRevenueExpense": "conflict"}):
        assert cross_checks(entry, Grid([], raw={"2025": tags})) == [], tags


def test_the_formula_with_the_perpetual_bonds_inside_equity():
    """FinecoBank 2024 and 2025, thousands (Accounts and Reports 2025): equity and intangibles p. 15, the
    AT1 bonds p. 69, the profit p. 18, the coupon net of tax p. 70. It is refused as a bank (it lives on
    fees); the formula is tested on its figures all the same."""
    chart = {"total_equity": (2_389_312, 2_553_324), "goodwill": (89_602, 89_602),
             "other_intangibles": (35_242, 34_014), "net_profit_attrib": (652_285, 647_041)}
    entries = [*(record("hybrid_capital", year, thousands=500_000) for year in (2024, 2025)),
               record("hybrid_coupon", 2025, thousands=27_200)]
    g = Grid(facts_of({name: [D(v) * 1000 for v in values] for name, values in chart.items()},
                      years=[2024, 2025]), kind=BANK, printed=printed(*entries))
    assert bank.tangible_equity(g, 2025).value == D(1_929_708_000)
    assert bank.rote(g, 2025).value.quantize(D("0.001")) == D("0.336")


@pytest.mark.parametrize(("thousands", "said"), [(356_272, True), (592_239, False)])
def test_in_the_italian_format_the_tagged_costs_are_not_the_costs(thousands, said):
    """FinecoBank 2025: the tagged administrative costs (564,496, p. 285) hold the taxes it recovers from
    its clients, so with the depreciation they make 592,239; the reclassified statement prints 356,272
    (p. 18). The record replaces the tags and says that it differs."""
    raw = {"2025": {"AdministrativeExpense": "564496000",
                    "DepreciationAndAmortisationExpense": "27743000"}}
    entry = record("operating_costs", 2025, thousands=thousands)
    g = bank_grid(entries=[entry], raw=raw)
    assert bank.operating_costs(g, 2025).value == D(thousands) * 1000
    assert bank.operating_costs(bank_grid(entries=[], raw=raw), 2025).value == D(592_239_000)
    assert ("record_differs_from_tag" in cross_checks(entry, g)) is said


def test_own_funds_are_not_the_owners_equity():
    """CaixaBank, millions (tagged notes of 2025): equity 38,526, of which 16 of the minorities; the
    «fondos propios», 38,962, leave out the other comprehensive income, and are what some tag as the owners'
    equity."""
    chart = {"total_equity": [C(38_526)], "minorities_bs": [C(16)], "equity_attrib": [C(38_962)]}
    g = Grid(facts_of(chart, years=[2025]), kind=BANK)
    assert equity.owners_equity(g, 2025).value == D(38_510)
    del chart["minorities_bs"]
    g = Grid(facts_of(chart, years=[2025]), kind=BANK)
    assert equity.owners_equity(g, 2025).reason == equity.MINORITIES_GAP
```

Create `tests/test_bank_acceptance.py`:

```python
"""The other two banks of the spec's acceptance, ING and Unicaja 2025, with the tolerance it sets: 0.1 points
on a ratio, 1 basis point on the cost of risk. Figures from the groups' annual accounts (page = page of the
document: ING's annual report, Unicaja's printed register file). Public figures; no PDF is stored."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import BANK, record
from metric_support import facts_of
from realestate_support import printed

from valor.calc import Grid
from valor.metrics import bank

YEARS = [2024, 2025]
PAIR = (2024, 2025)


def money(measure, pair, scale, **qualifiers):
    """One record per year; ``pair`` in millions (``scale`` 1000) or thousands (``scale`` 1)."""
    return [record(measure, year, thousands=int(D(str(value)) * scale), **qualifiers)
            for year, value in zip(PAIR, pair, strict=True) if value is not None]


def grid(lines, tags, entries, scale):
    chart = {name: [D(str(v)) * scale * 1000 for v in values] for name, values in lines.items()}
    raw = {str(year): {concept: str(D(str(values[i])) * scale * 1000) for concept, values in tags.items()}
           for i, year in enumerate(YEARS)}
    return Grid(facts_of(chart, years=YEARS), (), kind=BANK, printed=printed(*entries), raw=raw)


def ing():
    """Millions. AT1 are liabilities (no hybrid inside equity). No gross profit, administrative expense or
    impairment among the three tags: they are read on p. 28 and 219."""
    base = {"base": "all_exposures"}
    lines = {"total_assets": (1_020_545, 1_054_405),        # p. 218
             "other_intangibles": (1_334, 1_510),           # p. 218, the total with goodwill
             "total_equity": (51_309, 50_953),              # p. 218, 50,314 + 995 and 49,698 + 1,255
             "minorities_bs": (995, 1_255),
             "net_profit_attrib": (6_392, 6_327)}           # p. 219
    tags = {"InterestRevenueExpense": (15_023, 14_681), "DepositsFromCustomers": (691_661, 721_367)}
    entries = [*money("customer_loans", (680_233, 721_705), 1000),
               *money("gross_income", (22_615, 23_035), 1000),
               *money("operating_costs", (12_121, 12_583), 1000),        # p. 28, levies inside
               *money("loan_impairment", (1_194, 1_304), 1000),
               *money("cet1_capital", (45_260, 44_567), 1000, rules="full"),
               *money("risk_weighted_assets", (333_708, 340_739), 1000, rules="full"),
               *money("bonds_book", (50_273, 53_867), 1000),             # p. 290
               *money("bonds_fair_value", (48_303, 52_796), 1000),
               *money("dividends_paid", (None, 3_691), 1000),            # p. 221
               *money("share_repurchases", (None, 3_705), 1000),
               *money("bad_loans", (13_742, 13_590), 1000, **base),      # p. 182
               *money("bad_loan_base", (1_048_574, 1_135_409), 1000, **base),
               record("bad_loan_ratio", 2025, percent="1.2", **base),
               record("cet1_requirement", 2025, percent="11.03"),        # p. 150
               record("lcr", 2025, percent="140", average="twelve_months"),  # p. 203
               record("shares_outstanding", 2024, shares=3_096_291_000),  # p. 257, issued less treasury
               record("shares_outstanding", 2025, shares=2_902_443_000)]
    entries += [record(m, y, absent=True) for m in ("hybrid_capital", "hybrid_coupon") for y in PAIR]
    entries += [record("regulatory_charges", 2024, parts=[("882,000", "in_costs")]),
                record("regulatory_charges", 2025, parts=[("866,000", "in_costs")])]
    return grid(lines, tags, entries, 1000)


def unicaja():
    """Thousands. AT1 inside equity; levies inside gross income (p. 250), in the tax (p. 199) and one with no
    line: the tax on deposits, printed only in a table of taxes paid (p. 559)."""
    base = {"base": "loans_and_guarantees"}
    lines = {"total_assets": (97_365_429, 98_427_639),      # p. 18
             "other_intangibles": (88_838, 104_874),        # p. 18, goodwill included
             "total_equity": (6_740_148, 7_090_804),        # p. 20
             "minorities_bs": (436, 17_394),
             "net_profit_attrib": (573_334, 632_356)}       # p. 21
    tags = {"InterestRevenueExpense": (1_538_082, 1_494_845), "GrossProfit": (2_040_861, 2_094_673),
            "AdministrativeExpense": (818_687, 861_792),
            "DepreciationAndAmortisationExpense": (86_850, 92_209),
            "ImpairmentLossOnFinancialAssets": (110_700, 124_300),
            "DepositsFromCustomers": (75_528_522, 75_430_361)}
    entries = [*money("customer_loans", (47_645_000, 48_278_000), 1),     # p. 344
               *money("bad_loans", (1_292_000, 1_033_000), 1, **base),
               *money("bad_loan_base", (47_645_000, 48_278_000), 1, **base),
               *money("hybrid_capital", (547_360, 547_360), 1),           # p. 20
               *money("hybrid_coupon", (None, 31_225), 1),                # p. 112 and 196: both issues
               *money("cet1_capital", (4_373_610, 4_754_390), 1, rules="full"),
               *money("risk_weighted_assets", (28_894_000, 29_647_000), 1, rules="full"),
               *money("dividends_paid", (286_157, 358_477), 1),           # p. 111
               record("shares_outstanding", 2024, shares=2_569_276_701),  # p. 193 and 196, issued less
               record("shares_outstanding", 2025, shares=2_568_884_506),  # treasury
               record("cet1_requirement", 2025, percent="8.73"),          # p. 45
               record("lcr", 2025, percent="301", average="closing"),     # p. 317
               record("share_repurchases", 2025, absent=True),
               record("regulatory_charges", 2024,
                      parts=[("410", "in_income"), ("88,251", "in_income"), ("21,352", "unknown")]),
               record("regulatory_charges", 2025,
                      parts=[("524", "in_income"), ("20,339", "in_tax"), ("22,716", "unknown")])]
    return grid(lines, tags, entries, 1)


# name: (value, tolerance); a ratio as a fraction, a leverage in times
EXPECTED = {
    ing: {"rote": ("0.130", "0.001"), "return_on_assets": ("0.0061", "0.001"),
          "asset_leverage": ("21.4", "0.1"), "net_interest_on_assets": ("0.0142", "0.001"),
          "cost_of_risk": ("0.0019", "0.0001"), "loans_to_deposits": ("1.00", "0.005"),
          "tbv_growth_with_dividends": ("0.130", "0.001"), "payout": ("1.17", "0.005")},
    unicaja: {"rote": ("0.096", "0.001"), "return_on_assets": ("0.0061", "0.001"),
              "asset_leverage": ("15.6", "0.1"), "net_interest_on_assets": ("0.0153", "0.001"),
              "cost_of_risk": ("0.0026", "0.0001"), "loans_to_deposits": ("0.64", "0.005"),
              "tbv_growth_with_dividends": ("0.111", "0.001"), "payout": ("0.60", "0.005")},
}


@pytest.mark.parametrize(("make", "name"), [(m, n) for m, names in EXPECTED.items() for n in names],
                         ids=lambda x: getattr(x, "__name__", x))
def test_the_figures_of_the_acceptance_case(make, name):
    value, tolerance = EXPECTED[make][name]
    got = bank.SERIES[name](make(), 2025)
    assert got.value is not None and abs(got.value - D(value)) <= D(tolerance), got
```

- [ ] **Step 3: Run them and see them fail**

Run: `$T tests/test_bank_metrics.py tests/test_bank_traps.py tests/test_bank_acceptance.py`

Expected: FAIL at collection, `ImportError: cannot import name 'bank' from 'valor.metrics'`.

- [ ] **Step 4: The block**

Create `src/valor/metrics/bank.py`:

```python
"""The figures of a bank (spec of banks, D). One formula each.

A figure comes from its record (``valor printed-measure``, a figure of the group) or else from its tag
(``company.detail["bank"]``). Without either it is a gap, never a zero, and two tags that disagree count as
neither. ``customer_loans`` is never read from a tag: the tag holds bonds at some banks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

from valor import banktags
from valor.breaks import PERIMETER
from valor.calc import Grid, Val, calc, div, missing
from valor.metrics import blocks, equity
from valor.model import Status

FOR_SALE_GAP = "bank_business_for_sale"
CONFLICT_GAP = "bank_tag_conflict"
NO_TAG_GAP = "bank_tag_missing"
SIGN_GAP = "bank_tag_sign"
FOR_SALE_SHARE = Decimal("0.01")


def _tag(g: Grid, key: str, y: int) -> Val:
    """The tagged figure ``key`` of ``banktags.TAGS``."""
    name = f"{key}@{y}"
    figures = g.raw.get(y, {})
    present = [c for c in banktags.TAGS[key] if c in figures]
    if not present:
        return missing(name, f"{NO_TAG_GAP}:{key}")
    read = present
    if key not in ("loan_impairment", "insurance_liabilities"):
        read = present[:1]
    if any(figures[c] == banktags.CONFLICT for c in read):
        return missing(name, f"{CONFLICT_GAP}:{key}")
    values = [Decimal(figures[c]) for c in read]
    if key == "loan_impairment":
        if len(set(values)) > 1:
            return missing(name, f"{CONFLICT_GAP}:{key}")
        if values[0] < 0:  # a net release, or the expense tagged the wrong way round: we cannot tell
            return missing(name, f"{SIGN_GAP}:{key}")
    return Val(name, max(values), Status.OFFICIAL, inputs=(name,))


def figure(g: Grid, measure: str, y: int) -> Val:
    """The record of ``measure``, else its tag, else a gap."""
    if g.recorded(measure, y) is not None:
        return blocks.recorded(g, measure, y, "")
    if measure in ("net_interest_income", "gross_income", "loan_impairment", "insurance_liabilities"):
        found = _tag(g, measure, y)
        if found.value is not None or not found.reason.startswith(NO_TAG_GAP):
            return found
    name = f"{measure}@{y}"
    if measure == "customer_loans":
        return missing(name, "customer_loans_not_answered")
    return missing(name, f"measure_not_recorded:{measure}")


def deposits(g: Grid, y: int) -> Val:
    return _tag(g, "deposits", y)


def operating_costs(g: Grid, y: int) -> Val:
    """The record, else the administrative expenses and the depreciation the filing tags, both."""
    if g.recorded("operating_costs", y) is not None:
        return figure(g, "operating_costs", y)
    admin, depreciation = _tag(g, "administrative_expense", y), _tag(g, "depreciation", y)
    if admin.value is None or depreciation.value is None:
        gap = admin if admin.value is None else depreciation
        if gap.reason.startswith(NO_TAG_GAP):
            return missing(f"operating_costs@{y}", "measure_not_recorded:operating_costs")
        return replace(gap, name=f"operating_costs@{y}")
    return calc(f"operating_costs@{y}", lambda a, d: a + d, admin, depreciation)


def _for_sale(g: Grid, y: int) -> str | None:
    """Why no income of the continuing business is put over an average balance in ``y``."""
    figures = g.raw.get(y, {})
    for key in ("held_for_sale", "discontinued"):
        concept = banktags.TAGS[key][0]
        if figures.get(concept) == banktags.CONFLICT:
            return f"{CONFLICT_GAP}:{key}"
    if Decimal(figures.get(banktags.TAGS["discontinued"][0], 0)) != 0:
        return FOR_SALE_GAP
    held = Decimal(figures.get(banktags.TAGS["held_for_sale"][0], 0))
    assets = g.v("total_assets", y).value
    if held and (assets is None or held > assets * FOR_SALE_SHARE):
        return FOR_SALE_GAP
    return None


def tangible_equity(g: Grid, y: int) -> Val:
    """Above zero or nothing: no return or leverage is measured on a negative book."""
    found = equity.tangible_equity(g, y)
    if found.value is not None and found.value <= 0:
        return replace(found, value=None, status=Status.NOT_MEANINGFUL,
                       reason="denominator<=0:tangible_equity")
    return found


def _mean(g: Grid, name: str, y: int, series: Callable[[Grid, int], Val], lines: tuple[str, ...]) -> Val:
    return g.average(f"{name}@{y}", y, lambda year: series(g, year), lines)


def _assets(g: Grid, y: int) -> Val:
    return g.v("total_assets", y)


def rote(g: Grid, y: int) -> Val:
    return calc(f"rote@{y}", lambda profit, book: div(profit, book, "tangible_equity"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "tangible_equity", y, tangible_equity, ("total_equity",)))


def return_on_assets(g: Grid, y: int) -> Val:
    return calc(f"return_on_assets@{y}", lambda profit, assets: div(profit, assets, "total_assets"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "total_assets", y, _assets, ("total_assets",)))


def asset_leverage(g: Grid, y: int) -> Val:
    return calc(f"asset_leverage@{y}", lambda assets, book: div(assets, book, "tangible_equity"),
                _mean(g, "total_assets", y, _assets, ("total_assets",)),
                _mean(g, "tangible_equity", y, tangible_equity, ("total_equity",)))


def tbv_growth_with_dividends(g: Grid, y: int) -> Val:
    name = f"tbv_growth_with_dividends@{y}"
    # a merger leaves a figure per share comparable (spec of banks, G); a restatement of the equity does not
    reason = g.crossed(y - 1, y, ("tbv_per_share",))
    restated = g.crossed(y - 1, y, ("total_equity",))
    if restated and not restated.startswith(f"accounting_break_{PERIMETER}:"):
        reason = reason or restated
    if reason:
        return missing(name, reason)

    def growth(now: Decimal, before: Decimal, paid: Decimal, shares: Decimal) -> Decimal:
        return div(now + div(paid, shares, "shares_outstanding"), before, "tbv_per_share") - 1

    return calc(name, growth, equity.tbv_per_share(g, y), equity.tbv_per_share(g, y - 1),
                equity.dividends(g, y), blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP))


def net_interest_on_assets(g: Grid, y: int) -> Val:
    name = f"net_interest_on_assets@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    return calc(name, lambda income, assets: div(income, assets, "total_assets"),
                figure(g, "net_interest_income", y),
                _mean(g, "total_assets", y, _assets, ("total_assets", "net_interest_income")))


def cost_of_risk(g: Grid, y: int) -> Val:
    name = f"cost_of_risk@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    loans = _mean(g, "customer_loans", y, lambda g_, year: figure(g_, "customer_loans", year),
                  ("cost_of_risk", "loan_impairment"))
    return calc(name, lambda losses, mean: div(losses, mean, "customer_loans"),
                figure(g, "loan_impairment", y), loans)


def losses_over_margin(g: Grid, y: int) -> Val:
    return calc(f"losses_over_margin@{y}",
                lambda losses, gross, costs: div(losses, gross - costs, "margin_before_losses"),
                figure(g, "loan_impairment", y), figure(g, "gross_income", y), operating_costs(g, y))


def loans_to_deposits(g: Grid, y: int) -> Val:
    return calc(f"loans_to_deposits@{y}", lambda loans, held: div(loans, held, "deposits"),
                figure(g, "customer_loans", y), deposits(g, y))


def payout(g: Grid, y: int) -> Val:
    return equity.payout(g, y)


# name -> formula, in the order of the tables
SERIES: dict[str, Callable[[Grid, int], Val]] = {
    "tangible_equity": tangible_equity, "tbv_per_share": equity.tbv_per_share, "rote": rote,
    "return_on_assets": return_on_assets, "asset_leverage": asset_leverage,
    "net_interest_on_assets": net_interest_on_assets, "cost_of_risk": cost_of_risk,
    "losses_over_margin": losses_over_margin, "loans_to_deposits": loans_to_deposits,
    "tbv_growth_with_dividends": tbv_growth_with_dividends, "payout": payout,
}


def series(g: Grid, years: list[int]) -> dict[str, dict[str, Val]]:
    return {name: {str(y): formula(g, y) for y in years} for name, formula in SERIES.items()}
```

- [ ] **Step 5: The tags in the grid, and the note of a record that differs**

Modify `src/valor/metrics/equity.py`:

```diff
@@ -51,7 +51,7 @@ def grid_raw(detail: Mapping[str, Any] | None) -> dict[str, dict[str, str]]:
     """The raw signs a ``Grid`` is given from the detail of a company: those of its property and the tagged
     total of its intangibles."""
     out: dict[str, dict[str, str]] = {}
-    for key in ("real_estate", "intangibles_total"):
+    for key in ("real_estate", "intangibles_total", "bank"):
         for year, figures in (detail or {}).get(key, {}).items():
             out.setdefault(year, {}).update(figures)
     return out
```

Modify `src/valor/cli.py`:

```diff
@@ -60,6 +60,7 @@ from valor.interrogation import (
 from valor.judgebrief import judge_brief
 from valor.latest import latest
 from valor.marks import NO_VALUE, legend, legend_entries, mark
+from valor.metrics import equity
 from valor.metrics import parts as parts_metrics
 from valor.metrics.blocks import (
     GENERAL_MEASURES,
@@ -1268,7 +1269,7 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
     except PrintedMeasureError as exc:
         raise CliError(exc.code, str(exc)) from exc
     name = company.ticker or company.company_id
-    g = Grid(_facts(ctx, company), raw=detail.get("real_estate"))
+    g = Grid(_facts(ctx, company), raw=equity.grid_raw(detail))
     checks = cross_checks(created.as_entry(), g)
     warnings = entry_warnings(created, printed_measures_for(ctx.store, company.company_id), g)
     _emit({**created.as_entry(), **report, **({"checks": checks} if checks else {}),
```

Modify `src/valor/printed.py`:

```diff
@@ -22,6 +22,7 @@ from functools import lru_cache
 from pathlib import Path
 from typing import Any
 
+from valor import banktags
 from valor.calc import Grid
 from valor.calc import signed as signed  # its callers import it from here
 from valor.documents import normalise_for_match
@@ -321,6 +322,10 @@ def unquantified_places(entry: Mapping[str, Any]) -> frozenset[str]:
 CHECK_TOLERANCE = Decimal("0.005")
 LEASE_TAG_TOLERANCE = Decimal("0.01")
 FAIR_VALUE_TAG = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"
+# the measures of a bank that stand in for a tag of ``banktags.TAGS``
+REPLACES_TAG = {"customer_loans": "loans", "net_interest_income": "net_interest_income",
+                "gross_income": "gross_income", "loan_impairment": "loan_impairment",
+                "insurance_liabilities": "insurance_liabilities"}
 
 
 def cross_checks(entry: Mapping[str, Any], g: Grid) -> list[str]:
@@ -344,6 +349,19 @@ def cross_checks(entry: Mapping[str, Any], g: Grid) -> list[str]:
     if entry["measure"] == "dividends_paid" and (paid := g.v("dividends_paid", year).value) is not None:
         if abs(signed(entry) + paid) > abs(paid) * CHECK_TOLERANCE:  # the tag is negative: cash out
             found.append("dividends_paid_differ_from_tag")
+    if key := REPLACES_TAG.get(entry["measure"]):
+        figures = g.raw.get(year, {})
+        tags = [Decimal(value) for concept in banktags.TAGS[key]
+                if (value := figures.get(concept)) not in (None, banktags.CONFLICT)]
+        if tags and all(abs(signed(entry) - tag) > abs(tag) * CHECK_TOLERANCE for tag in tags):
+            found.append("record_differs_from_tag")
+    if entry["measure"] == "operating_costs":  # it stands in for two tags added up
+        figures = g.raw.get(year, {})
+        parts = [next((Decimal(value) for concept in banktags.TAGS[key]
+                       if (value := figures.get(concept)) not in (None, banktags.CONFLICT)), None)
+                 for key in ("administrative_expense", "depreciation")]
+        if None not in parts and abs(signed(entry) - sum(parts)) > sum(parts) * CHECK_TOLERANCE:
+            found.append("record_differs_from_tag")
     return found
 
 
```

- [ ] **Step 6: The reasons, the labels and the two lists of the older tests**

Modify `src/valor/reasons.py`:

```diff
@@ -375,6 +375,17 @@ FAMILIES: tuple[Family, ...] = (
     _gap("item_not_in_operating_result", "la partida no está en el resultado operativo: no se ha copiado su "
          "importe"),
     _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
+    # ---- a bank (metrics/bank.py): a figure that is not there is a gap, and two that disagree are none
+    _gap("customer_loans_not_answered",
+         "falta anotar los préstamos a clientes de ese cierre, netos y sin bonos",
+         "faltan los préstamos anotados"),
+    _gap("bank_tag_missing:", "el informe no etiqueta esta cifra y no está anotada", "sin etiqueta"),
+    _gap("bank_tag_conflict:", "el informe etiqueta dos cifras distintas y no se usa ninguna",
+         "dos etiquetas que no coinciden"),
+    _gap("bank_tag_sign:", "el informe etiqueta esta cifra con el signo contrario al esperado y no se usa",
+         "etiqueta con el signo contrario"),
+    _gap("bank_business_for_sale", "hay un negocio en venta o interrumpido: la renta del que sigue no se "
+         "pone sobre saldos que lo incluyen", "hay negocio en venta"),
     # ---- tangible book value and payout (metrics/equity.py)
     _gap("hybrid_capital_not_answered",
          "falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay",
@@ -473,6 +484,9 @@ FAMILIES: tuple[Family, ...] = (
     _note("dividends_paid_differ_from_tag",
           "los dividendos anotados difieren de los etiquetados, que pueden llevar el cupón de los híbridos o "
           "la parte de los minoritarios"),
+    _note("record_differs_from_tag",
+          "la cifra copiada del informe sustituye a la etiquetada en las cuentas electrónicas, "
+          "que es distinta"),
     _note("total_debt_below_tags",
           "la deuda total copiada del informe es menor que la que etiqueta el informe", shown=False),
     _note("tag_sign_differs", "las cuentas en formato electrónico traen esta cifra con el signo contrario; "
@@ -528,6 +542,31 @@ DERIVED_NAMES_ES = {
     "tbv_per_share": "Valor contable tangible por acción", "price_tbv": "Precio / valor contable tangible",
     "owners_profit_after_coupon": "Beneficio de la dominante menos el cupón",
     "shares_outstanding": "Acciones en circulación",
+    "asset_leverage": "Activos / patrimonio tangible", "bad_loans": "Dudosos",
+    "bond_gap": "Ganancia (+) o pérdida (−) latente en bonos / CET1", "cet1_capital": "Capital CET1",
+    "cet1_headroom": "Margen sobre el CET1 exigido",
+    "cet1_headroom_amount": "Margen sobre el CET1 exigido, en importe", "cet1_ratio": "Ratio CET1",
+    "cost_of_risk": "Coste del riesgo", "coverage": "Cobertura",
+    "credit_provisions": "Provisiones de crédito", "customer_loans": "Préstamos a clientes",
+    "deposits": "Depósitos de clientes", "efficiency": "Eficiencia",
+    "efficiency_without_charges": "Eficiencia sin tasas ni fondos", "gross_income": "Margen bruto",
+    "loans_to_deposits": "Créditos / depósitos",
+    "losses_over_margin": "Pérdidas por crédito / margen antes de pérdidas",
+    "margin_before_losses": "margen antes de pérdidas",
+    "net_interest_on_assets": "Margen de intereses / activos medios",
+    "operating_costs": "Gastos de explotación", "return_on_assets": "Rentabilidad de los activos",
+    "risk_weighted_assets": "Activos ponderados por riesgo", "rote": "ROTE",
+    "rwa_density": "Activos ponderados / activo total",
+    "tbv_growth_with_dividends": "Crecimiento del valor contable tangible por acción más dividendos",
+    "uncovered_bad_loans": "Dudosos menos todas las provisiones",
+    "bad_loan_base": "Exposición de la morosidad", "bond_hedges": "Coberturas de los bonos",
+    "bonds_book": "Bonos en libros", "bonds_fair_value": "Bonos a valor razonable",
+    "cet1_requirement": "CET1 exigido", "cet1_ratio_printed": "Ratio CET1 publicada",
+    "coverage_printed": "Cobertura publicada", "efficiency_printed": "Eficiencia publicada",
+    "foreclosed_net": "Adjudicados netos", "insured_deposits": "Depósitos asegurados",
+    "lcr": "LCR", "loan_impairment": "Dotaciones por créditos", "net_interest_income": "Margen de intereses",
+    "refinanced_loans": "Préstamos refinanciados", "regulatory_charges": "Tasas y aportaciones a fondos",
+    "rote_printed": "ROTE publicado", "bad_loan_ratio": "Morosidad", "nsfr": "NSFR",
     "accruals": "Devengos", "adjusted_ev": "VE ajustado", "capex": "Capex",
     "capex_floor": "Suelo del capex", "capex_revenue": "Capex / ventas",
     "capital_employed": "Capital empleado", "cash_conversion": "Conversión en caja",
```

Modify `tests/test_reasons.py`:

```diff
@@ -470,6 +470,16 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'first_year_of_standard': (
         'primer año de una norma contable nueva: no hay saldo de apertura comparable'
     ),
+    'customer_loans_not_answered': (
+        'falta anotar los préstamos a clientes de ese cierre, netos y sin bonos'
+    ),
+    'bank_tag_missing:': 'el informe no etiqueta esta cifra y no está anotada',
+    'bank_tag_conflict:': 'el informe etiqueta dos cifras distintas y no se usa ninguna',
+    'bank_tag_sign:': 'el informe etiqueta esta cifra con el signo contrario al esperado y no se usa',
+    'bank_business_for_sale': (
+        'hay un negocio en venta o interrumpido: la renta del que sigue no se pone sobre saldos que lo '
+        'incluyen'
+    ),
 }
 
 def test_the_family_sentence_of_every_family_with_a_cell_of_its_own_is_pinned():
```

Modify `tests/test_printed.py`:

```diff
@@ -147,12 +147,11 @@ GROUPS = {
               "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
               "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"]}
 # read by a later task of the banks plan (the check, the block or the tables of a bank)
-READ_LATER = {"insurance_liabilities", "customer_loans", "net_interest_income", "gross_income",
-              "loan_impairment", "operating_costs", "regulatory_charges", "rote_printed",
-              "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions",
-              "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital",
-              "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
-              "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"}
+READ_LATER = {"regulatory_charges", "rote_printed", "efficiency_printed", "bad_loans", "bad_loan_base",
+              "bad_loan_ratio", "credit_provisions", "coverage_printed", "refinanced_loans",
+              "foreclosed_net", "cet1_capital", "risk_weighted_assets", "cet1_ratio_printed",
+              "cet1_requirement", "lcr", "nsfr", "insured_deposits", "bonds_book", "bonds_fair_value",
+              "bond_hedges"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
```

The labels of the whole block go in now, so that 4b and 4c add none.

- [ ] **Step 7: Run everything this task touches**

Run: `$T tests/test_bank_metrics.py tests/test_bank_traps.py tests/test_bank_acceptance.py tests/test_bank_records.py tests/test_printed.py tests/test_printed_cli.py tests/test_reasons.py tests/test_equity.py tests/test_kinds.py tests/test_no_commands_printed.py && .venv/bin/ruff check src tests`

Expected: all pass (1056 on the starting point above), ruff clean.

- [ ] **Step 8: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if any(figures[c] == banktags.CONFLICT for c in read):'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'a tag in conflict is absent'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if len(set(values)) > 1:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'two impairment tags that disagree are neither'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if values[0] < 0:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'a tagged impairment below zero is a gap'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if found.value is not None or not found.reason.startswith(NO_TAG_GAP):'
new = 'if found.value is not None:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'a conflict is said as a conflict'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'return missing(name, "customer_loans_not_answered")'
new = 'return _tag(g, "loans", y)'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'loans are never read from the tag'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if admin.value is None or depreciation.value is None:'
new = 'if admin.value is None:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'costs need the depreciation too'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if figures.get(concept) == banktags.CONFLICT:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'an unread held-for-sale figure stops the ratio'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if Decimal(figures.get(banktags.TAGS["discontinued"][0], 0)) != 0:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'a discontinued result stops cost of risk and NII/assets'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if held and (assets is None or held > assets * FOR_SALE_SHARE):'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'held for sale over 1 % of assets'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if found.value is not None and found.value <= 0:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'no return on a negative tangible book'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if restated and not restated.startswith(f"accounting_break_{PERIMETER}:"):'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'no growth of the book across a restatement of the equity'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'if restated and not restated.startswith(f"accounting_break_{PERIMETER}:"):'
new = 'if restated:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'a merger leaves a figure per share comparable'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/bank.py"
old = 'return g.average(f"{name}@{y}", y, lambda year: series(g, year), lines)'
new = 'return calc(f"{name}@{y}", lambda a, b: (a + b) / 2, series(g, y - 1), series(g, y))'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'no mean across a break'

[[mutation]]
task = "bank-4a"
file = "src/valor/metrics/equity.py"
old = '"intangibles_total", "bank"):'
new = '"intangibles_total"):'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'the grid takes the tags of a bank'

[[mutation]]
task = "bank-4a"
file = "src/valor/printed.py"
old = 'if None not in parts and abs(signed(entry) - sum(parts)) > sum(parts) * CHECK_TOLERANCE:'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py"]
note = 'costs that differ from the two tags they replace say so'

[[mutation]]
task = "bank-4a"
file = "src/valor/printed.py"
old = 'if tags and all(abs(signed(entry) - tag) > abs(tag) * CHECK_TOLERANCE for tag in tags):'
new = 'if False:'
tests = ["tests/test_bank_traps.py"]
note = 'a record that differs from its tag says so'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-4a`

Expected: 16 of 16 rows KILLED.

- [ ] **Step 9: Commit**

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the figures of a bank on its equity and over its income"
```

## Task 4b: The levies: efficiency with and without them

**Where to start.** On the commit of Task 4a.

**Decided here.** `regulatory_charges` has one amount per place, and places with no amount (`--unquantified`).

| What is printed | Efficiency with charges | Without charges |
|---|---|---|
| amount `in_income` | added to costs and to gross income | gross income gets it back |
| amount `separate`, `in_tax` | added to costs | nothing |
| amount `in_costs` | already inside | taken out of costs |
| amount `in_equity` | told, not added | nothing |
| amount `unknown` (no line) | told, not added, «al menos» | gap `charge_place_unknown` |
| no amount, `in_income` | «al menos» | «como mucho» |
| no amount, `separate`, `in_tax` | «al menos» | exact |
| no amount, `in_costs` | exact | «como mucho» |
| no amount, `unknown` | «al menos» | gap `charge_place_unknown` |
| no amount, `in_equity` | exact | exact |

The earlier draft said «al menos» and «como mucho» for any place with no amount, which is false for a levy
already in the costs or in the tax, and said nothing for an amount with no line. Unicaja's tax on deposits
(22,716 and 21,352, p. 559, a table of taxes paid) is the second kind: its efficiency is at least 46.53 and
46.69 %, and without levies there is none. A record without its perimeter gives no amount either: the bank
reads places only through `_entry`.

**Files:**
- Modify: `src/valor/metrics/bank.py`
- Modify: `src/valor/reasons.py`
- Test (modify): `tests/test_bank_acceptance.py`
- Test (modify): `tests/test_bank_metrics.py`
- Test (modify): `tests/test_bank_traps.py`
- Test (modify): `tests/test_printed.py`
- Test (modify): `tests/test_reasons.py`
- Modify: `tools/mutations.toml` (rows `bank-4b`)

**Interfaces:**
- Consumes: `printed.place_amounts`, `printed.unquantified_places`, `metrics.blocks.unqualified`, and `figure`,
  `operating_costs` of Task 4a.
- Produces, in `valor.metrics.bank`: `efficiency`, `efficiency_without_charges` (both in `SERIES`);
  `_entry(g, measure, y) -> dict | None`; `_charges(g, y) -> (Val, dict[str, Decimal], frozenset[str])`;
  `CHARGED_TO_RATIO`, `RAISES_THE_RATIO`, `LOWERS_IT_WITHOUT`.
- Gap code: `charge_place_unknown`. Notes: `bank_charges_at_least`, `bank_charges_at_most`,
  `bank_charges_not_added`.

The figures of Sabadell (spec, from its tagged notes) and FinecoBank (p. 18, 70 and 79 of its accounts) are
public. Sabadell's ratios are compared to a hundredth of a point and FinecoBank's to a twentieth, because the
amounts here are rounded to millions or thousands.

- [ ] **Step 1: The failing tests**

Modify `tests/test_bank_metrics.py`:

```diff
@@ -16,6 +16,7 @@ ACCEPTANCE = {
     "tbv_per_share": ("6.18", "6.72", 1, 2), "rote": ("17.4", "18.1", 100, 1),
     "return_on_assets": ("0.78", "0.83", 100, 2), "asset_leverage": ("22.2", "21.8", 1, 1),
     "net_interest_on_assets": ("1.94", "1.77", 100, 2), "cost_of_risk": ("0.47", "0.40", 100, 2),
+    "efficiency": ("38.4", "36.2", 100, 1), "efficiency_without_charges": ("35.1", "36.0", 100, 1),
     "loans_to_deposits": ("89", "84", 100, 0), "payout": ("50", "49", 100, 0),
     "tbv_growth_with_dividends": (None, "18.0", 100, 1),
 }
@@ -36,7 +37,9 @@ def test_the_figures_of_the_acceptance_case(name):
 
 
 @pytest.mark.parametrize(("gone", "gap", "blocked"), [
-    ("customer_loans", "customer_loans_not_answered", ("cost_of_risk", "loans_to_deposits"))])
+    ("customer_loans", "customer_loans_not_answered", ("cost_of_risk", "loans_to_deposits")),
+    ("regulatory_charges", "measure_not_recorded:regulatory_charges",
+     ("efficiency", "efficiency_without_charges"))])
 def test_a_missing_record_is_a_gap(gone, gap, blocked):
     g = bank_grid(entries=records(without=(gone,)))
     for name in blocked:
```

Modify `tests/test_bank_traps.py`:

```diff
@@ -142,3 +142,61 @@ def test_own_funds_are_not_the_owners_equity():
     del chart["minorities_bs"]
     g = Grid(facts_of(chart, years=[2025]), kind=BANK)
     assert equity.owners_equity(g, 2025).reason == equity.MINORITIES_GAP
+
+
+def with_charges(*parts, year=2025, **said):
+    """The bank with the levies of ``year`` replaced."""
+    return bank_grid(entries=[*records(without=(("regulatory_charges", year),)),
+                              record("regulatory_charges", year, parts=list(parts), **said)])
+
+
+# place of a charge with no amount: does the ratio with charges say «at least», the one without «at most»
+@pytest.mark.parametrize(("place", "least", "most"), [
+    ("in_income", True, True), ("in_costs", False, True), ("separate", True, False), ("in_tax", True, False),
+    ("in_equity", False, False)])
+def test_a_charge_with_no_amount_says_which_way_each_ratio_can_move(place, least, most):
+    g = with_charges(("4,335", "in_costs"), (None, place))
+    assert (bank.AT_LEAST in bank.efficiency(g, 2025).notes) is least
+    assert (bank.AT_MOST in bank.efficiency_without_charges(g, 2025).notes) is most
+
+
+@pytest.mark.parametrize("amount", ["1,000", None])
+def test_a_charge_with_no_place_is_told_and_leaves_the_ratio_without_charges_open(amount):
+    g = with_charges(("4,335", "in_income"), (amount, "unknown"))
+    got = bank.efficiency(g, 2025)
+    assert got.value == bank.efficiency(with_charges(("4,335", "in_income")), 2025).value
+    assert bank.AT_LEAST in got.notes
+    assert (bank.TOLD_APART in got.notes) is (amount is not None)
+    assert bank.efficiency_without_charges(g, 2025).reason == "charge_place_unknown"
+
+
+def test_a_total_of_levies_with_a_place_outside_the_ratio_is_told_and_not_added():
+    g = with_charges(("4,335", "in_income"), ("1,000", "in_equity"))
+    alone = with_charges(("4,335", "in_income"))
+    assert bank.efficiency(g, 2025).value == bank.efficiency(alone, 2025).value
+    notes = bank.efficiency(g, 2025).notes
+    assert bank.TOLD_APART in notes and bank.AT_LEAST not in notes
+
+
+@pytest.mark.parametrize("place", ["separate", "in_tax"])
+def test_a_levy_outside_gross_income_is_added_to_the_costs(place):
+    apart, inside = with_charges(("10,000", place)), with_charges(("10,000", "in_costs"))
+    assert bank.efficiency(apart, 2025).value > bank.efficiency(inside, 2025).value
+    costs_without = bank.efficiency_without_charges
+    assert costs_without(inside, 2025).value < costs_without(apart, 2025).value
+
+
+def test_a_year_of_levies_recorded_as_none_adds_nothing():
+    entries = [*records(without=(("regulatory_charges", 2025),)),
+               record("regulatory_charges", 2025, absent=True)]
+    g = bank_grid(entries=entries)
+    assert bank.efficiency(g, 2025).value == bank.efficiency_without_charges(g, 2025).value
+
+
+def test_levies_recorded_without_their_perimeter_are_not_read():
+    g = bank_grid(entries=[*records(without=(("regulatory_charges", 2025),)),
+                           record("regulatory_charges", 2025, parts=[("1,000", "unknown")], group=False)])
+    for formula in (bank.efficiency, bank.efficiency_without_charges):
+        got = formula(g, 2025)
+        assert got.value is None and "record_without_qualifier:perimeter" in got.reason, got
+        assert not got.notes, got
```

Modify `tests/test_bank_acceptance.py`:

```diff
@@ -102,11 +102,13 @@ def unicaja():
 EXPECTED = {
     ing: {"rote": ("0.130", "0.001"), "return_on_assets": ("0.0061", "0.001"),
           "asset_leverage": ("21.4", "0.1"), "net_interest_on_assets": ("0.0142", "0.001"),
+          "efficiency": ("0.546", "0.001"), "efficiency_without_charges": ("0.509", "0.001"),
           "cost_of_risk": ("0.0019", "0.0001"), "loans_to_deposits": ("1.00", "0.005"),
           "tbv_growth_with_dividends": ("0.130", "0.001"), "payout": ("1.17", "0.005")},
     unicaja: {"rote": ("0.096", "0.001"), "return_on_assets": ("0.0061", "0.001"),
               "asset_leverage": ("15.6", "0.1"), "net_interest_on_assets": ("0.0153", "0.001"),
-              "cost_of_risk": ("0.0026", "0.0001"), "loans_to_deposits": ("0.64", "0.005"),
+              "efficiency": ("0.465", "0.001"), "cost_of_risk": ("0.0026", "0.0001"),
+              "loans_to_deposits": ("0.64", "0.005"),
               "tbv_growth_with_dividends": ("0.111", "0.001"), "payout": ("0.60", "0.005")},
 }
 
@@ -117,3 +119,48 @@ def test_the_figures_of_the_acceptance_case(make, name):
     value, tolerance = EXPECTED[make][name]
     got = bank.SERIES[name](make(), 2025)
     assert got.value is not None and abs(got.value - D(value)) <= D(tolerance), got
+
+
+@pytest.mark.parametrize(("year", "at_least"), [(2025, "0.4653"), (2024, "0.4669")])
+def test_a_levy_with_an_amount_and_no_line_is_told_and_not_added(year, at_least):
+    """Unicaja's tax on deposits (22,716 and 21,352, p. 559) is in no line of the accounts."""
+    g = unicaja()
+    got = bank.efficiency(g, year)
+    assert abs(got.value - D(at_least)) <= D("0.00005"), got
+    assert {bank.AT_LEAST, bank.TOLD_APART} <= set(got.notes)
+    without = bank.efficiency_without_charges(g, year)
+    assert (without.value, without.reason) == (None, "charge_place_unknown")
+
+
+def only_the_ratio(costs, gross, charges, scale):
+    """A bank of which only what the efficiency needs is known; ``charges`` is (2024 parts, 2025 parts)."""
+    entries = [*money("operating_costs", costs, scale), *money("gross_income", gross, scale),
+               *(record("regulatory_charges", year, parts=parts) for year, parts in zip(PAIR, charges,
+                                                                                       strict=True))]
+    return grid({}, {}, entries, scale)
+
+
+def sabadell():
+    """Millions, from its tagged notes (spec of banks): the old levy in other operating expenses in 2024, part
+    of the new one in the income tax in 2025."""
+    return only_the_ratio((2_262, 2_288), (4_958, 4_896), (
+        [("24,700", "in_income"), ("38,000", "in_income"), ("191,900", "in_income")],
+        [("29,600", "in_income"), ("40,000", "in_income"), ("123,000", "in_tax")]), 1000)
+
+
+def finecobank():
+    """Thousands (Accounts and Reports 2025): revenues and costs of the reclassified statement (p. 18), the
+    contributions to the funds (p. 79) and the one taken straight to equity in 2025 (p. 70)."""
+    return only_the_ratio((331_998, 356_272), (1_316_475, 1_316_500), (
+        [("36,600", "separate")], [("4,100", "separate"), ("8,400", "in_equity")]), 1)
+
+
+# the spec prints Sabadell's to a hundredth of a point (from unrounded millions) and FinecoBank's to a tenth
+@pytest.mark.parametrize(("make", "year", "with_charges", "without", "tolerance"), [
+    (sabadell, 2024, "0.4828", "0.4340", "0.0001"), (sabadell, 2025, "0.4996", "0.4608", "0.0001"),
+    (finecobank, 2024, "0.280", "0.252", "0.0005"), (finecobank, 2025, "0.274", "0.271", "0.0005")])
+def test_the_levies_of_other_banks(make, year, with_charges, without, tolerance):
+    g = make()
+    for formula, expected in ((bank.efficiency, with_charges), (bank.efficiency_without_charges, without)):
+        got = formula(g, year).value
+        assert abs(got - D(expected)) <= D(tolerance), (year, got)
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_metrics.py tests/test_bank_traps.py tests/test_bank_acceptance.py`

Expected: FAIL, `AttributeError: module 'valor.metrics.bank' has no attribute 'efficiency'` and
`KeyError: 'efficiency'`.

- [ ] **Step 3: The formulas**

Modify `src/valor/metrics/bank.py`:

```diff
@@ -9,17 +9,26 @@ from __future__ import annotations
 from collections.abc import Callable
 from dataclasses import replace
 from decimal import Decimal
+from typing import Any
 
 from valor import banktags
 from valor.breaks import PERIMETER
 from valor.calc import Grid, Val, calc, div, missing
 from valor.metrics import blocks, equity
 from valor.model import Status
+from valor.printed import place_amounts, unquantified_places
 
 FOR_SALE_GAP = "bank_business_for_sale"
 CONFLICT_GAP = "bank_tag_conflict"
 NO_TAG_GAP = "bank_tag_missing"
 SIGN_GAP = "bank_tag_sign"
+AT_LEAST = "bank_charges_at_least"  # notes: a charge with no amount, or no place, is not inside the sum
+AT_MOST = "bank_charges_at_most"
+TOLD_APART = "bank_charges_not_added"
+CHARGED_TO_RATIO = ("in_income", "separate", "in_tax")  # added to the costs; in_costs are already inside
+# where a charge with no amount would move each ratio: up the one with charges, down the one without them
+RAISES_THE_RATIO = frozenset({*CHARGED_TO_RATIO, "unknown"})
+LOWERS_IT_WITHOUT = frozenset({"in_costs", "in_income"})
 FOR_SALE_SHARE = Decimal("0.01")
 
 
@@ -168,6 +177,51 @@ def losses_over_margin(g: Grid, y: int) -> Val:
                 figure(g, "loan_impairment", y), figure(g, "gross_income", y), operating_costs(g, y))
 
 
+def _entry(g: Grid, measure: str, y: int) -> dict[str, Any] | None:
+    """The record of ``measure`` to read more than its figure from: None for one without its perimeter, which
+    is no figure (``blocks.unqualified``)."""
+    entry = g.recorded(measure, y)
+    return None if entry is None or blocks.unqualified(g, entry) else entry
+
+
+def _charges(g: Grid, y: int) -> tuple[Val, dict[str, Decimal], frozenset[str]]:
+    """The record of the levies (or its gap), its amounts by place and the places with no amount."""
+    found = figure(g, "regulatory_charges", y)
+    entry = _entry(g, "regulatory_charges", y)
+    if entry is None:
+        return found, {}, frozenset()
+    return found, place_amounts(entry), unquantified_places(entry)
+
+
+def _with_notes(value: Val, *notes: str) -> Val:
+    return value if value.value is None else replace(value, notes=(*value.notes, *notes))
+
+
+def efficiency(g: Grid, y: int) -> Val:
+    """Costs and levies over gross income, wherever each levy was booked."""
+    record, by_place, unquantified = _charges(g, y)
+    income = by_place.get("in_income", Decimal(0))
+    added = sum((by_place.get(p, Decimal(0)) for p in CHARGED_TO_RATIO), Decimal(0))
+    value = calc(f"efficiency@{y}",
+                 lambda costs, gross, _: div(costs + added, gross + income, "gross_income"),
+                 operating_costs(g, y), figure(g, "gross_income", y), record)
+    notes = [AT_LEAST] if unquantified & RAISES_THE_RATIO or "unknown" in by_place else []
+    if {"in_equity", "unknown"} & by_place.keys():
+        notes.append(TOLD_APART)
+    return _with_notes(value, *notes)
+
+
+def efficiency_without_charges(g: Grid, y: int) -> Val:
+    name = f"efficiency_without_charges@{y}"
+    record, by_place, unquantified = _charges(g, y)
+    if "unknown" in by_place or "unknown" in unquantified:
+        return missing(name, "charge_place_unknown")
+    inside, income = by_place.get("in_costs", Decimal(0)), by_place.get("in_income", Decimal(0))
+    value = calc(name, lambda costs, gross, _: div(costs - inside, gross + income, "gross_income"),
+                 operating_costs(g, y), figure(g, "gross_income", y), record)
+    return _with_notes(value, *([AT_MOST] if unquantified & LOWERS_IT_WITHOUT else []))
+
+
 def loans_to_deposits(g: Grid, y: int) -> Val:
     return calc(f"loans_to_deposits@{y}", lambda loans, held: div(loans, held, "deposits"),
                 figure(g, "customer_loans", y), deposits(g, y))
@@ -181,7 +235,8 @@ def payout(g: Grid, y: int) -> Val:
 SERIES: dict[str, Callable[[Grid, int], Val]] = {
     "tangible_equity": tangible_equity, "tbv_per_share": equity.tbv_per_share, "rote": rote,
     "return_on_assets": return_on_assets, "asset_leverage": asset_leverage,
-    "net_interest_on_assets": net_interest_on_assets, "cost_of_risk": cost_of_risk,
+    "net_interest_on_assets": net_interest_on_assets, "efficiency": efficiency,
+    "efficiency_without_charges": efficiency_without_charges, "cost_of_risk": cost_of_risk,
     "losses_over_margin": losses_over_margin, "loans_to_deposits": loans_to_deposits,
     "tbv_growth_with_dividends": tbv_growth_with_dividends, "payout": payout,
 }
```

- [ ] **Step 4: The reasons**

Modify `src/valor/reasons.py`:

```diff
@@ -386,6 +386,12 @@ FAMILIES: tuple[Family, ...] = (
          "etiqueta con el signo contrario"),
     _gap("bank_business_for_sale", "hay un negocio en venta o interrumpido: la renta del que sigue no se "
          "pone sobre saldos que lo incluyen", "hay negocio en venta"),
+    _gap("charge_place_unknown", "hay un cargo que no se sabe dónde se contabilizó",
+         "hay un cargo sin lugar"),
+    _note("bank_charges_at_least", "al menos: hay un cargo sin importe o sin lugar que no está sumado"),
+    _note("bank_charges_at_most", "como mucho: hay un cargo sin importe propio que no está restado"),
+    _note("bank_charges_not_added", "hay cargos llevados al patrimonio, o sin lugar, que no están en la "
+          "ratio"),
     # ---- tangible book value and payout (metrics/equity.py)
     _gap("hybrid_capital_not_answered",
          "falta anotar el capital híbrido que hay dentro del patrimonio, o que no lo hay",
```

Modify `tests/test_reasons.py`:

```diff
@@ -476,6 +476,7 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'bank_tag_missing:': 'el informe no etiqueta esta cifra y no está anotada',
     'bank_tag_conflict:': 'el informe etiqueta dos cifras distintas y no se usa ninguna',
     'bank_tag_sign:': 'el informe etiqueta esta cifra con el signo contrario al esperado y no se usa',
+    'charge_place_unknown': 'hay un cargo que no se sabe dónde se contabilizó',
     'bank_business_for_sale': (
         'hay un negocio en venta o interrumpido: la renta del que sigue no se pone sobre saldos que lo '
         'incluyen'
```

Modify `tests/test_printed.py`:

```diff
@@ -147,11 +147,10 @@ GROUPS = {
               "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
               "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"]}
 # read by a later task of the banks plan (the check, the block or the tables of a bank)
-READ_LATER = {"regulatory_charges", "rote_printed", "efficiency_printed", "bad_loans", "bad_loan_base",
-              "bad_loan_ratio", "credit_provisions", "coverage_printed", "refinanced_loans",
-              "foreclosed_net", "cet1_capital", "risk_weighted_assets", "cet1_ratio_printed",
-              "cet1_requirement", "lcr", "nsfr", "insured_deposits", "bonds_book", "bonds_fair_value",
-              "bond_hedges"}
+READ_LATER = {"rote_printed", "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio",
+              "credit_provisions", "coverage_printed", "refinanced_loans", "foreclosed_net",
+              "cet1_capital", "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr",
+              "nsfr", "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
```

- [ ] **Step 5: Run everything this task touches**

Run: `$T tests/test_bank_metrics.py tests/test_bank_traps.py tests/test_bank_acceptance.py tests/test_reasons.py tests/test_printed.py tests/test_kinds.py && .venv/bin/ruff check src tests`

Expected: all pass (392 on the starting point of 4a), ruff clean.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'CHARGED_TO_RATIO = ("in_income", "separate", "in_tax")'
new = 'CHARGED_TO_RATIO = ("in_income", "separate")'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a levy booked as tax is a cost'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'lambda costs, gross, _: div(costs + added, gross + income, "gross_income"),'
new = 'lambda costs, gross, _: div(costs + added, gross, "gross_income"),'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a levy netted in income is added back to it'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'RAISES_THE_RATIO = frozenset({*CHARGED_TO_RATIO, "unknown"})'
new = 'RAISES_THE_RATIO = frozenset({*CHARGED_TO_RATIO, "unknown", "in_costs"})'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a levy already in the costs does not make the ratio a floor'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'LOWERS_IT_WITHOUT = frozenset({"in_costs", "in_income"})'
new = 'LOWERS_IT_WITHOUT = frozenset({"in_costs", "in_income", "in_tax"})'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a levy in the tax does not make the ratio without charges a ceiling'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'notes = [AT_LEAST] if unquantified & RAISES_THE_RATIO or "unknown" in by_place else []'
new = 'notes = [AT_LEAST] if unquantified & RAISES_THE_RATIO else []'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'an amount with no line says at least'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = '*([AT_MOST] if unquantified & LOWERS_IT_WITHOUT else [])'
new = '*[]'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a levy with no amount makes the ratio without charges a ceiling'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'if "unknown" in by_place or "unknown" in unquantified:'
new = 'if "unknown" in by_place:'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'an unplaced levy with no amount: no ratio without charges'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'if "unknown" in by_place or "unknown" in unquantified:'
new = 'if "unknown" in unquantified:'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'an unplaced amount: no ratio without charges'

[[mutation]]
task = "bank-4b"
file = "src/valor/metrics/bank.py"
old = 'return None if entry is None or blocks.unqualified(g, entry) else entry'
new = 'return entry'
tests = ["tests/test_bank_traps.py", "tests/test_bank_acceptance.py", "tests/test_bank_metrics.py"]
note = 'a record without its perimeter is not read for its places'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-4b`

Expected: 9 of 9 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the levies of a bank, and its efficiency with and without them"
```

## Task 4c: Bad loans, capital, the crosses and `block()`

**Where to start.** On the commit of Task 4b.

**Decided here.**

- **The three bad loan figures share one base.** Amount, base and ratio are compared; an earlier draft left the
  amount out.
- **The rules and the date of the capital are read from any of the three records** (`cet1_capital`,
  `risk_weighted_assets`, `cet1_ratio_printed`). A bank may record only the two amounts, and transitional capital
  must still be said. If two records say otherwise, neither is said and `cet1_ratio` is already a gap.
- **Coverage without a printed one is the division of its two amounts.** With a printed one, it is checked
  against them.
- **A record without its perimeter is skipped wherever the block reads more than the figure** (`_entry`).

**Files:**
- Modify: `src/valor/metrics/bank.py`
- Modify: `src/valor/reasons.py`
- Test (modify): `tests/test_bank_acceptance.py`
- Test (modify): `tests/test_bank_metrics.py`
- Test (modify): `tests/test_printed.py`
- Test (modify): `tests/test_reasons.py`
- Modify: `tools/mutations.toml` (rows `bank-4c`)

**Interfaces:**
- Consumes: `printed.half_unit`, `metrics.equity` (`price_tbv`, `per`), `metrics.market.Market`,
  `Grid.first_year`, and `figure`, `deposits`, `_entry`, `_charges`, `FOR_SALE_SHARE` of 4a and 4b.
- Produces, in `valor.metrics.bank`: `bad_loan_ratio`, `bad_loans`, `coverage`, `credit_provisions`,
  `uncovered_bad_loans`, `cet1_ratio`, `cet1_headroom` (in points), `cet1_headroom_amount`, `rwa_density`, `lcr`,
  `bond_gap`; `SERIES` is now complete, in the order of the tables; `CAPITAL`;
  `block(g, shown: list[int], m: Market) -> {"series", "market": {"price_tbv", "per"}, "first_year",
  "sentences"}`, the sentence facts being `compares_years`, `discontinued`, `held_for_sale`, `held_over_limit`,
  `equity_charges`, `rules`, `average`, `base`, `capital_date`, `hedges`.
- Gap codes: `bad_loan_bases_differ`, `bad_loans_disagree`, `coverage_disagrees`, `cet1_bases_differ`,
  `cet1_disagrees`.

- [ ] **Step 1: The failing tests**

Modify `tests/test_bank_metrics.py`:

```diff
@@ -2,14 +2,22 @@
 
 from __future__ import annotations
 
+from datetime import date
 from decimal import ROUND_HALF_UP
 from decimal import Decimal as D
 
 import pytest
-from bank_support import bank_grid, record, records, tagged
+from bank_support import bank_grid, qualifiers_of, record, records, tagged
+from pdf_support import Page, make_pdf
 
+from valor import printed as printed_command
 from valor.banktags import HELD_FOR_SALE
 from valor.metrics import bank, equity
+from valor.metrics import market as mk
+from valor.model import Fact, Source, Status
+from valor.store import Company, Store
+
+LEI = "lei:959800TEST0000000000"
 
 # name: (2024, 2025, scale, places), as the spec prints them
 ACCEPTANCE = {
@@ -19,6 +27,9 @@ ACCEPTANCE = {
     "efficiency": ("38.4", "36.2", 100, 1), "efficiency_without_charges": ("35.1", "36.0", 100, 1),
     "loans_to_deposits": ("89", "84", 100, 0), "payout": ("50", "49", 100, 0),
     "tbv_growth_with_dividends": (None, "18.0", 100, 1),
+    "bad_loan_ratio": ("2.11", "1.94", 100, 2), "cet1_ratio": ("12.4", "12.7", 100, 1),
+    "cet1_headroom": ("4.4", "4.4", 100, 1), "bond_gap": ("-5.4", "-0.8", 100, 1),
+    "lcr": (None, "181", 100, 0),
 }
 
 
@@ -39,7 +50,8 @@ def test_the_figures_of_the_acceptance_case(name):
 @pytest.mark.parametrize(("gone", "gap", "blocked"), [
     ("customer_loans", "customer_loans_not_answered", ("cost_of_risk", "loans_to_deposits")),
     ("regulatory_charges", "measure_not_recorded:regulatory_charges",
-     ("efficiency", "efficiency_without_charges"))])
+     ("efficiency", "efficiency_without_charges")),
+    ("cet1_requirement", "measure_not_recorded:cet1_requirement", ("cet1_headroom",))])
 def test_a_missing_record_is_a_gap(gone, gap, blocked):
     g = bank_grid(entries=records(without=(gone,)))
     for name in blocked:
@@ -59,6 +71,15 @@ def test_a_record_without_perimeter_is_not_read():
     assert (got.value, got.reason) == (None, "record_without_qualifier:perimeter")
 
 
+def test_a_printed_ratio_that_does_not_follow_from_its_amounts():
+    entries = [*records(without=(("bad_loan_ratio", 2025),)),
+               record("bad_loan_ratio", 2025, percent="1.95", base="loans_and_guarantees")]
+    g = bank_grid(entries=entries)
+    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loans_disagree"
+    assert bank.bad_loans(g, 2025).reason == "bad_loans_disagree"
+    assert bank.uncovered_bad_loans(g, 2025).value is None
+
+
 def test_two_tags_that_disagree_are_a_gap():
     raw = tagged(ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9=(
         None, 1, 1))
@@ -93,6 +114,12 @@ def test_a_discontinued_result():
     assert bank.return_on_assets(g, 2025).value is not None
 
 
+def instead(measure, year, **said):
+    """The records with that of ``measure`` and ``year`` replaced by one that says ``said``."""
+    said = {**qualifiers_of(measure, year), **said}
+    return bank_grid(entries=[*records(without=((measure, year),)), record(measure, year, **said)])
+
+
 def test_the_grid_of_a_company_holds_the_tags_of_a_bank():
     detail = {"bank": {"2025": {"GrossProfit": "1"}}, "intangibles_total": {"2025": {"Total": "2"}}}
     assert equity.grid_raw(detail) == {"2025": {"GrossProfit": "1", "Total": "2"}}
@@ -106,3 +133,100 @@ def test_costs_without_the_depreciation_tag_are_a_gap_not_the_expenses_alone():
 def test_a_held_for_sale_figure_in_conflict_stops_the_ratio():
     g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, "conflict")}))
     assert bank.cost_of_risk(g, 2025).reason == "bank_tag_conflict:held_for_sale"
+
+
+def test_a_ratio_and_a_base_on_different_exposures():
+    g = instead("bad_loan_base", 2025, thousands=93_184_129, base="loans")
+    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loan_bases_differ"
+    assert bank.bad_loans(g, 2025).reason == "bad_loan_bases_differ"
+
+
+def test_a_base_of_zero_agrees_with_no_ratio():
+    g = instead("bad_loan_base", 2025, thousands=0)
+    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loans_disagree"
+
+
+@pytest.mark.parametrize(("percent", "agrees"), [("67.89", True), ("70.00", False)])
+def test_the_printed_coverage_against_its_amounts(percent, agrees):
+    g = bank_grid(entries=[*records(), record("coverage_printed", 2025, percent=percent)])
+    for formula in (bank.coverage, bank.credit_provisions):
+        got = formula(g, 2025)
+        assert (got.value is not None) is agrees, got
+        assert agrees or got.reason == "coverage_disagrees", got
+
+
+def test_capital_and_weighted_assets_of_two_sets_of_rules():
+    g = instead("risk_weighted_assets", 2025, thousands=45_453_891, rules="transitional")
+    assert bank.cet1_ratio(g, 2025).reason == "cet1_bases_differ"
+
+
+def test_a_printed_capital_ratio_that_does_not_follow_from_its_amounts():
+    g = instead("cet1_ratio_printed", 2025, percent="13.00")
+    assert bank.cet1_ratio(g, 2025).reason == "cet1_disagrees"
+
+
+@pytest.mark.parametrize("measure", ["bad_loans", "bad_loan_base", "bad_loan_ratio"])
+def test_any_of_the_three_bad_loan_figures_on_another_exposure(measure):
+    said = {"percent": "1.94"} if measure == "bad_loan_ratio" else {"thousands": 1_811_685}
+    g = instead(measure, 2025, base="loans", **said)
+    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loan_bases_differ"
+
+
+def test_the_coverage_of_a_bank_that_prints_none_comes_from_its_amounts():
+    got = bank.coverage(bank_grid(), 2025)
+    assert got.value.quantize(D("0.001")) == D("0.679")  # 1,230,032 / 1,811,685
+    assert bank.coverage(bank_grid(entries=records(without=(("credit_provisions", 2025),))), 2025).value \
+        is None
+
+
+def without_the_printed_ratio(rules, capital_rules=None):
+    """2025 with capital and weighted assets recorded and no printed CET1 ratio."""
+    said = {"as_of": "2025-12-31"}
+    return bank_grid(entries=[
+        *records(without=(("cet1_ratio_printed", 2025), ("cet1_capital", 2025),
+                          ("risk_weighted_assets", 2025))),
+        record("cet1_capital", 2025, thousands=5_781_431, rules=capital_rules or rules, **said),
+        record("risk_weighted_assets", 2025, thousands=45_453_891, rules=rules, **said)])
+
+
+def sentences(g):
+    value = mk.Val("price", D(10), Status.OFFICIAL)
+    return bank.block(g, [2024, 2025], mk.Market(value, value, value, None, None))["sentences"]
+
+
+def test_transitional_capital_is_said_even_with_no_printed_ratio():
+    said = sentences(without_the_printed_ratio("transitional"))
+    assert (said["rules"], said["capital_date"]) == ("transitional", "2025-12-31")
+
+
+def test_two_sets_of_rules_say_neither_and_give_no_ratio():
+    g = without_the_printed_ratio("transitional", capital_rules="full")
+    assert sentences(g)["rules"] is None
+    assert bank.cet1_ratio(g, 2025).reason == "cet1_bases_differ"
+
+
+def test_the_command_takes_a_liquidity_ratio_of_958_per_cent(tmp_path):
+    """FinecoBank prints 958 %: a percentage over 100 is not an error for this measure."""
+    line = "The liquidity coverage ratio of the group was 958% at the close"
+    pages = [Page(title="Liquidity", years=None, note="Invented.",
+                  rows=((line, None, None), ("The accounts were drawn up by the board and audited", None,
+                                             None)))]
+    facts = [Fact(LEI, "revenue", 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=D(1))]
+    store = Store(tmp_path / "valor.sqlite")
+    try:
+        store.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
+        held = printed_command.add_printed_measure(
+            store, company_id=LEI, measure="lcr", fiscal_year=2025, value="958", scale=None, page=1,
+            pdf=make_pdf(tmp_path / "annual.pdf", pages), quotes=[line], reason="printed in the report",
+            definition=None, definition_page=None, facts=facts, today=date(2026, 12, 27),
+            reporting_currency="EUR", kind="bank",
+            qualifiers={"perimeter": "group", "average": "closing"})
+    finally:
+        store.close()
+    assert held.value == D("9.58")
+
+
+@pytest.mark.parametrize(("group", "said"), [(True, True), (False, False)])
+def test_hedges_are_said_only_from_a_record_of_the_group(group, said):
+    hedges = record("bond_hedges", 2025, thousands=-366_800, group=group)
+    assert sentences(bank_grid(entries=[*records(), hedges]))["hedges"] is said
```

Modify `tests/test_bank_acceptance.py`:

```diff
@@ -104,12 +104,16 @@ EXPECTED = {
           "asset_leverage": ("21.4", "0.1"), "net_interest_on_assets": ("0.0142", "0.001"),
           "efficiency": ("0.546", "0.001"), "efficiency_without_charges": ("0.509", "0.001"),
           "cost_of_risk": ("0.0019", "0.0001"), "loans_to_deposits": ("1.00", "0.005"),
-          "tbv_growth_with_dividends": ("0.130", "0.001"), "payout": ("1.17", "0.005")},
+          "tbv_growth_with_dividends": ("0.130", "0.001"), "payout": ("1.17", "0.005"),
+          "bad_loan_ratio": ("0.012", "0.001"), "cet1_ratio": ("0.131", "0.001"),
+          "cet1_headroom": ("0.021", "0.001"), "bond_gap": ("-0.024", "0.001"), "lcr": ("1.40", "0.001")},
     unicaja: {"rote": ("0.096", "0.001"), "return_on_assets": ("0.0061", "0.001"),
               "asset_leverage": ("15.6", "0.1"), "net_interest_on_assets": ("0.0153", "0.001"),
               "efficiency": ("0.465", "0.001"), "cost_of_risk": ("0.0026", "0.0001"),
               "loans_to_deposits": ("0.64", "0.005"),
-              "tbv_growth_with_dividends": ("0.111", "0.001"), "payout": ("0.60", "0.005")},
+              "tbv_growth_with_dividends": ("0.111", "0.001"), "payout": ("0.60", "0.005"),
+              "bad_loan_ratio": (None, None), "cet1_ratio": ("0.160", "0.001"),
+              "cet1_headroom": ("0.073", "0.001"), "lcr": ("3.01", "0.001")},
 }
 
 
@@ -118,6 +122,9 @@ EXPECTED = {
 def test_the_figures_of_the_acceptance_case(make, name):
     value, tolerance = EXPECTED[make][name]
     got = bank.SERIES[name](make(), 2025)
+    if value is None:  # no printed ratio recorded: the amounts alone give none
+        assert got.value is None and "bad_loan_ratio" in got.reason, got
+        return
     assert got.value is not None and abs(got.value - D(value)) <= D(tolerance), got
 
 
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_metrics.py tests/test_bank_acceptance.py`

Expected: FAIL, `AttributeError: module 'valor.metrics.bank' has no attribute 'bad_loan_ratio'` and
`KeyError: 'bad_loan_ratio'`.

- [ ] **Step 3: The formulas and the block**

Modify `src/valor/metrics/bank.py`:

```diff
@@ -15,8 +15,9 @@ from valor import banktags
 from valor.breaks import PERIMETER
 from valor.calc import Grid, Val, calc, div, missing
 from valor.metrics import blocks, equity
+from valor.metrics import market as mk
 from valor.model import Status
-from valor.printed import place_amounts, unquantified_places
+from valor.printed import half_unit, place_amounts, unquantified_places
 
 FOR_SALE_GAP = "bank_business_for_sale"
 CONFLICT_GAP = "bank_tag_conflict"
@@ -222,25 +223,170 @@ def efficiency_without_charges(g: Grid, y: int) -> Val:
     return _with_notes(value, *([AT_MOST] if unquantified & LOWERS_IT_WITHOUT else []))
 
 
+def _qualifiers(g: Grid, y: int, measures: tuple[str, ...], keys: tuple[str, ...]) -> bool:
+    """Whether the records there are of ``measures`` in ``y`` agree on the qualifiers ``keys``."""
+    said = {tuple((entry.get("qualifiers") or {}).get(k) for k in keys)
+            for m in measures if (entry := _entry(g, m, y)) is not None}
+    return len(said) <= 1
+
+
+def _agree(g: Grid, y: int, ratio: str, part: str, whole: str) -> bool:
+    """Whether the printed ratio and the division of its two printed amounts can be the same figure, given the
+    rounding of the three. True when one of them is not recorded: there is nothing to check."""
+    entries = [_entry(g, m, y) for m in (ratio, part, whole)]
+    if any(e is None for e in entries):
+        return True
+    r, a, b = (Decimal(e["value"]) for e in entries)
+    dr, da, db = (half_unit(e) for e in entries)
+    if b - db <= 0:
+        return False
+    return (a - da) / (b + db) <= r + dr and (a + da) / (b - db) >= r - dr
+
+
+def bad_loan_ratio(g: Grid, y: int) -> Val:
+    name = f"bad_loan_ratio@{y}"
+    if not _qualifiers(g, y, ("bad_loan_ratio", "bad_loans", "bad_loan_base"), ("base",)):
+        return missing(name, "bad_loan_bases_differ")
+    if not _agree(g, y, "bad_loan_ratio", "bad_loans", "bad_loan_base"):
+        return missing(name, "bad_loans_disagree")
+    return replace(figure(g, "bad_loan_ratio", y), name=name)
+
+
+def bad_loans(g: Grid, y: int) -> Val:
+    ratio = bad_loan_ratio(g, y)
+    if ratio.reason in ("bad_loan_bases_differ", "bad_loans_disagree"):
+        return missing(f"bad_loans@{y}", ratio.reason)
+    return figure(g, "bad_loans", y)
+
+
+def _provisions_agree(g: Grid, y: int) -> bool:
+    return _agree(g, y, "coverage_printed", "credit_provisions", "bad_loans")
+
+
+def coverage(g: Grid, y: int) -> Val:
+    """The printed one, or else that of the two amounts."""
+    name = f"coverage@{y}"
+    if not _provisions_agree(g, y):
+        return missing(name, "coverage_disagrees")
+    if g.recorded("coverage_printed", y) is not None:
+        return replace(figure(g, "coverage_printed", y), name=name)
+    return calc(name, lambda held, bad: div(held, bad, "bad_loans"), figure(g, "credit_provisions", y),
+                bad_loans(g, y))
+
+
+def credit_provisions(g: Grid, y: int) -> Val:
+    if not _provisions_agree(g, y):
+        return missing(f"credit_provisions@{y}", "coverage_disagrees")
+    return figure(g, "credit_provisions", y)
+
+
+def uncovered_bad_loans(g: Grid, y: int) -> Val:
+    def uncovered(bad: Decimal, provisions: Decimal, foreclosed: Decimal, book: Decimal) -> Decimal:
+        return div(bad - provisions + foreclosed, book, "tangible_equity")
+
+    return calc(f"uncovered_bad_loans@{y}", uncovered, bad_loans(g, y), credit_provisions(g, y),
+                figure(g, "foreclosed_net", y), tangible_equity(g, y))
+
+
+CAPITAL = ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed")
+
+
+def cet1_ratio(g: Grid, y: int) -> Val:
+    name = f"cet1_ratio@{y}"
+    if not _qualifiers(g, y, CAPITAL, ("rules", "as_of")):
+        return missing(name, "cet1_bases_differ")
+    if not _agree(g, y, "cet1_ratio_printed", "cet1_capital", "risk_weighted_assets"):
+        return missing(name, "cet1_disagrees")
+    return calc(name, lambda capital, rwa: div(capital, rwa, "risk_weighted_assets"),
+                figure(g, "cet1_capital", y), figure(g, "risk_weighted_assets", y))
+
+
+def cet1_headroom(g: Grid, y: int) -> Val:
+    """In points over the requirement."""
+    return calc(f"cet1_headroom@{y}", lambda ratio, required: ratio - required, cet1_ratio(g, y),
+                figure(g, "cet1_requirement", y))
+
+
+def cet1_headroom_amount(g: Grid, y: int) -> Val:
+    return calc(f"cet1_headroom_amount@{y}", lambda headroom, rwa: headroom * rwa, cet1_headroom(g, y),
+                figure(g, "risk_weighted_assets", y))
+
+
+def rwa_density(g: Grid, y: int) -> Val:
+    return calc(f"rwa_density@{y}", lambda rwa, assets: div(rwa, assets, "total_assets"),
+                figure(g, "risk_weighted_assets", y), _assets(g, y))
+
+
 def loans_to_deposits(g: Grid, y: int) -> Val:
     return calc(f"loans_to_deposits@{y}", lambda loans, held: div(loans, held, "deposits"),
                 figure(g, "customer_loans", y), deposits(g, y))
 
 
+def bond_gap(g: Grid, y: int) -> Val:
+    return calc(f"bond_gap@{y}", lambda fair, book, capital: div(fair - book, capital, "cet1_capital"),
+                figure(g, "bonds_fair_value", y), figure(g, "bonds_book", y), figure(g, "cet1_capital", y))
+
+
 def payout(g: Grid, y: int) -> Val:
     return equity.payout(g, y)
 
 
+def lcr(g: Grid, y: int) -> Val:
+    return figure(g, "lcr", y)
+
+
 # name -> formula, in the order of the tables
 SERIES: dict[str, Callable[[Grid, int], Val]] = {
     "tangible_equity": tangible_equity, "tbv_per_share": equity.tbv_per_share, "rote": rote,
     "return_on_assets": return_on_assets, "asset_leverage": asset_leverage,
     "net_interest_on_assets": net_interest_on_assets, "efficiency": efficiency,
     "efficiency_without_charges": efficiency_without_charges, "cost_of_risk": cost_of_risk,
-    "losses_over_margin": losses_over_margin, "loans_to_deposits": loans_to_deposits,
+    "losses_over_margin": losses_over_margin, "bad_loan_ratio": bad_loan_ratio, "coverage": coverage,
+    "uncovered_bad_loans": uncovered_bad_loans, "cet1_ratio": cet1_ratio, "cet1_headroom": cet1_headroom,
+    "cet1_headroom_amount": cet1_headroom_amount, "rwa_density": rwa_density, "lcr": lcr,
+    "loans_to_deposits": loans_to_deposits, "bond_gap": bond_gap,
     "tbv_growth_with_dividends": tbv_growth_with_dividends, "payout": payout,
 }
 
 
 def series(g: Grid, years: list[int]) -> dict[str, dict[str, Val]]:
     return {name: {str(y): formula(g, y) for y in years} for name, formula in SERIES.items()}
+
+
+def _said(g: Grid, measures: tuple[str, ...], y: int, key: str) -> str | None:
+    """The qualifier ``key`` of the records of ``measures``: None where none says it or two say otherwise."""
+    said = {value for m in measures
+            if (value := ((_entry(g, m, y) or {}).get("qualifiers") or {}).get(key)) is not None}
+    return said.pop() if len(said) == 1 else None
+
+
+def _sentence_facts(g: Grid, y: int) -> dict[str, Any]:
+    """What the fixed sentences of the report need of the last year and no series says."""
+    figures = g.raw.get(y, {})
+
+    def tagged_amount(key: str) -> str | None:
+        value = figures.get(banktags.TAGS[key][0])
+        return None if value in (None, banktags.CONFLICT) else value
+
+    held, assets = tagged_amount("held_for_sale"), g.v("total_assets", y).value
+    in_equity, hedges = _charges(g, y)[1].get("in_equity"), _entry(g, "bond_hedges", y)
+    return {"compares_years": g.crossed(y - 1, y, ("efficiency", "bonds_book")) is None,
+            "discontinued": tagged_amount("discontinued"), "held_for_sale": held,
+            "held_over_limit": bool(held and assets and Decimal(held) > assets * FOR_SALE_SHARE),
+            "equity_charges": None if in_equity is None else str(in_equity),
+            "rules": _said(g, CAPITAL, y, "rules"),
+            "average": _said(g, ("lcr",), y, "average"),
+            "base": _said(g, ("bad_loan_ratio", "bad_loans", "bad_loan_base"), y, "base"),
+            "capital_date": _said(g, CAPITAL, y, "as_of"),
+            "hedges": hedges is not None and hedges["effect"] != "absent"}
+
+
+def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
+    """The ``bank`` block of ``valor metrics``: the yearly series, the two figures at today's price and what
+    the fixed sentences of the report ask."""
+    last = shown[-1]
+    return {"series": {name: {year: value.as_dict() for year, value in by_year.items()}
+                       for name, by_year in series(g, shown).items()},
+            "market": {"price_tbv": equity.price_tbv(g, last, m).as_dict(),
+                       "per": equity.per(g, last, m).as_dict()},
+            "first_year": g.first_year, "sentences": _sentence_facts(g, last)}
```

- [ ] **Step 4: The reasons, and the list of measures nothing reads yet**

Modify `src/valor/reasons.py`:

```diff
@@ -386,6 +386,17 @@ FAMILIES: tuple[Family, ...] = (
          "etiqueta con el signo contrario"),
     _gap("bank_business_for_sale", "hay un negocio en venta o interrumpido: la renta del que sigue no se "
          "pone sobre saldos que lo incluyen", "hay negocio en venta"),
+    _gap("bad_loan_bases_differ",
+         "los dudosos, su base y la morosidad no están anotados sobre la misma exposición",
+         "bases distintas"),
+    _gap("bad_loans_disagree", "la morosidad que publica el banco no sale de dividir sus dos importes",
+         "la morosidad no cuadra con sus importes"),
+    _gap("coverage_disagrees", "la cobertura que publica el banco no sale de sus provisiones y sus dudosos",
+         "la cobertura no cuadra con sus importes"),
+    _gap("cet1_bases_differ", "el capital, los activos ponderados y la ratio no son de las mismas reglas "
+         "y fecha", "reglas o fechas distintas"),
+    _gap("cet1_disagrees", "la ratio CET1 que publica el banco no sale de dividir sus dos importes",
+         "el CET1 no cuadra con sus importes"),
     _gap("charge_place_unknown", "hay un cargo que no se sabe dónde se contabilizó",
          "hay un cargo sin lugar"),
     _note("bank_charges_at_least", "al menos: hay un cargo sin importe o sin lugar que no está sumado"),
```

Modify `tests/test_reasons.py`:

```diff
@@ -476,6 +476,13 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'bank_tag_missing:': 'el informe no etiqueta esta cifra y no está anotada',
     'bank_tag_conflict:': 'el informe etiqueta dos cifras distintas y no se usa ninguna',
     'bank_tag_sign:': 'el informe etiqueta esta cifra con el signo contrario al esperado y no se usa',
+    'bad_loan_bases_differ': (
+        'los dudosos, su base y la morosidad no están anotados sobre la misma exposición'
+    ),
+    'bad_loans_disagree': 'la morosidad que publica el banco no sale de dividir sus dos importes',
+    'coverage_disagrees': 'la cobertura que publica el banco no sale de sus provisiones y sus dudosos',
+    'cet1_bases_differ': 'el capital, los activos ponderados y la ratio no son de las mismas reglas y fecha',
+    'cet1_disagrees': 'la ratio CET1 que publica el banco no sale de dividir sus dos importes',
     'charge_place_unknown': 'hay un cargo que no se sabe dónde se contabilizó',
     'bank_business_for_sale': (
         'hay un negocio en venta o interrumpido: la renta del que sigue no se pone sobre saldos que lo '
```

Modify `tests/test_printed.py`:

```diff
@@ -147,10 +147,7 @@ GROUPS = {
               "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
               "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"]}
 # read by a later task of the banks plan (the check, the block or the tables of a bank)
-READ_LATER = {"rote_printed", "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio",
-              "credit_provisions", "coverage_printed", "refinanced_loans", "foreclosed_net",
-              "cet1_capital", "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr",
-              "nsfr", "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"}
+READ_LATER = {"rote_printed", "efficiency_printed", "refinanced_loans", "nsfr", "insured_deposits"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
```

- [ ] **Step 5: Run everything this task touches**

Run: `$T tests/test_bank_metrics.py tests/test_bank_traps.py tests/test_bank_acceptance.py tests/test_bank_records.py tests/test_printed.py tests/test_printed_cli.py tests/test_reasons.py tests/test_equity.py tests/test_kinds.py tests/test_no_commands_printed.py tests/test_skill_contract.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: all pass (1169 on the starting point of 4a), ruff clean.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'return missing(name, "bad_loan_bases_differ")'
new = 'pass'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'ratio and base on different bases'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = '("bad_loan_ratio", "bad_loans", "bad_loan_base"), ("base",)'
new = '("bad_loan_ratio", "bad_loan_base"), ("base",)'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'the three bad loan figures are on one base'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'return missing(name, "bad_loans_disagree")'
new = 'pass'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'printed ratio against its amounts'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = '''if b - db <= 0:
        return False'''
new = '''if b - db <= 0:
        return True'''
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'a base of zero agrees with nothing'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'if ratio.reason in ("bad_loan_bases_differ", "bad_loans_disagree"):'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'bad loans that disagree are not used'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'return missing(name, "coverage_disagrees")'
new = 'pass'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'printed coverage against its amounts'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'if g.recorded("coverage_printed", y) is not None:'
new = 'if True:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'a bank that prints no coverage still has one'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'if not _qualifiers(g, y, CAPITAL, ("rules", "as_of")):'
new = 'if False:'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'capital and RWA of one basis and date'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'return missing(name, "cet1_disagrees")'
new = 'pass'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'printed CET1 ratio against its amounts'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = '"rules": _said(g, CAPITAL, y, "rules"),'
new = '"rules": _said(g, ("cet1_ratio_printed",), y, "rules"),'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'transitional capital is said with no printed ratio'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = '"capital_date": _said(g, CAPITAL, y, "as_of"),'
new = '"capital_date": _said(g, ("cet1_ratio_printed",), y, "as_of"),'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'the date of the capital is said with no printed ratio'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'return said.pop() if len(said) == 1 else None'
new = 'return said.pop() if said else None'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'two sets of rules say neither'

[[mutation]]
task = "bank-4c"
file = "src/valor/metrics/bank.py"
old = 'hedges = _charges(g, y)[1].get("in_equity"), _entry(g, "bond_hedges", y)'
new = 'hedges = _charges(g, y)[1].get("in_equity"), g.recorded("bond_hedges", y)'
tests = ["tests/test_bank_metrics.py", "tests/test_bank_traps.py", "tests/test_bank_acceptance.py"]
note = 'hedges are said only from a record of the group'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-4c`

Expected: 13 of 13 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the bad loans and the capital of a bank, and its block"
```

## Task 5: The check that accepts a candidate

**Where to start.** On the commit of Task 4c, over `claude/banks-task-3` with `claude/base`,
`claude/base-lane-a`, `claude/base-lane-b`, `claude/base-task-12`, `claude/base-task-9`,
`claude/banks-tasks-1-2`, `claude/banks-register` and `claude/banks-note-rule`: that is where it was tried.
`claude/base-cuts` was left out: it conflicts with `claude/base-task-12` in `breaks.py` and `calc.py`, which is
for the base to settle. On that merge, before any of this plan's tasks,
`test_every_command_and_option_the_skill_names_exists` already fails (`printed-measures.md` names
`check-note --absent`): not this task's, and it must be green before Task 14.

**Decided here.**

- **The check goes into the table the base shares**, `kinds.KIND_CHECKS` (`cli.KIND_CHECKS` is the same
  object): `reasons` reads it to tell a candidate that it can answer. Rebinding the name in `cli` would leave
  «esta versión todavía no analiza bancos» said of a bank that is analysed.
- **Two tests of the base clear that table first.** They test the door of a kind whose check is not written
  (`tests/test_kind_cli.py`, `tests/test_kind_pending.py`), and there is none for banks any more.
- **The six commands that run the check declare its two errors**: the five that compute figures and
  `group-part`, which asks for the figures of the company before anything.

**Files:**
- Modify: `plugin/skills/value-analyst/contract.toml`
- Create: `src/valor/bank.py`
- Modify: `src/valor/cli.py`
- Test (create): `tests/test_bank_check.py`
- Test (create): `tests/test_bank_cli.py`
- Test (modify): `tests/test_kind_cli.py`
- Test (modify): `tests/test_kind_pending.py`
- Modify: `tools/mutations.toml` (rows `bank-5`)

**Interfaces:**
- Consumes: `metrics.bank.figure`, `kinds.KIND_CHECKS`, `cli._facts`, `realestate.kind_in`, `equity.grid_raw`.
- Produces: `bank.check(g: Grid) -> list[str]` (what is missing, in Spanish; empty accepts), `bank.Refused`
  with `code` `kind_not_ready` or `bank_with_insurer`; `KIND_CHECKS[BANK]`. Nothing is written to the store.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_bank_check.py`:

```python
"""The check of a candidate bank: what is missing is named, the limits refuse, nothing is taken as zero."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import YEARS, bank_grid, lines, record, records, tagged
from metric_support import C

from valor import bank


def test_the_four_inputs_make_a_bank():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    assert bank.check(bank_grid(entries=entries)) == []


@pytest.mark.parametrize(("without", "phrase"), [
    (("customer_loans", 2024), "los préstamos a clientes netos y sin bonos de 2024"),
    ("insurance_liabilities", "los pasivos por seguros de 2025")])
def test_a_missing_input_is_named(without, phrase):
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    g = bank_grid(entries=[e for e in entries
                           if without not in (e["measure"], (e["measure"], e["fiscal_year"]))])
    missing = bank.check(g)
    assert len(missing) == 1 and missing[0].startswith(phrase), missing


def test_an_insurance_tag_answers_and_the_larger_of_two_counts():
    raw = tagged(InsuranceContractsThatAreLiabilities=(None, None, 100),
                 InsuranceContractsIssuedThatAreLiabilities=(None, None, 7_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(raw=raw))
    assert refused.value.code == "kind_not_ready" and "5,3 %" in str(refused.value)


@pytest.mark.parametrize(("thousands", "code"), [(3_900_000, None), (4_000_000, "kind_not_ready"),
                                                 (20_000_000, "bank_with_insurer")])
def test_the_insurance_limits(thousands, code):
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=thousands)])
    if code is None:
        assert bank.check(g) == []
        return
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == code


def test_a_lender_with_few_loans_is_not_answered():
    entries = [*records(without=("customer_loans",)), record("insurance_liabilities", 2025, absent=True),
               record("customer_loans", 2024, thousands=20_000_000),
               record("customer_loans", 2025, thousands=20_000_000)]
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries))
    assert refused.value.code == "kind_not_ready" and "15,3 %" in str(refused.value)


def test_a_bank_that_lives_on_fees_is_not_answered():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    raw = tagged(InterestRevenueExpense=(None, 1_000_000, 1_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries, raw=raw))
    assert refused.value.code == "kind_not_ready"


def test_the_interest_share_is_the_mean_of_the_two_years():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(InterestRevenueExpense=(None, 2_278_408, 300_000)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "44,2 %" in str(refused.value)


def test_a_total_of_assets_that_is_not_there_is_named():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  chart_lines=lines(total_assets=[D(113_011_600_000), D(121_971_823_000), C(None)]))
    assert bank.check(g) == ["el activo total de 2025"]


def test_one_year_of_accounts_is_not_enough():
    short = {name: values[-1:] for name, values in lines().items()}
    from metric_support import facts_of

    from valor.calc import Grid

    assert bank.check(Grid(facts_of(short, years=YEARS[-1:]))) == ["dos ejercicios de cuentas"]


def test_a_gross_income_that_is_not_positive_is_refused_not_divided():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(GrossProfit=(None, -1, 3_046_869)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "no es positivo" in str(refused.value)
```

Create `tests/test_bank_cli.py`:

```python
"""The banks' doors on the command line: the check of a candidate."""

from __future__ import annotations

from esef_support import LEI
from test_kind_cli import run
from test_realestate import property_company

from valor import kinds


def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    property_company(tmp_path, owned=5, inventories=0)
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out
    code, out = run(capsys, tmp_path, "metrics", LEI)
    assert (code, out["error"]) == (1, "bank_check_pending"), out
    assert "dos ejercicios de cuentas" in out["message"], out  # the check ran: one year of accounts
```

Modify `tests/test_kind_cli.py`:

```diff
@@ -99,6 +99,8 @@ def test_a_bank_stays_out_of_scope_with_and_without_the_kind(capsys, tmp_path, o
 @pytest.mark.parametrize("kind", ["bank", "insurer"])
 def test_an_open_financial_kind_is_stored_as_a_candidate_and_kept(capsys, tmp_path, monkeypatch, kind):
     monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    for written in list(cli.KIND_CHECKS):  # first as a kind whose check is not written
+        monkeypatch.delitem(cli.KIND_CHECKS, written)
     property_company(tmp_path, owned=5, inventories=0)
     code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", kind, "--kind-reason", "p. 12: it lends")
     assert code == 0, out
```

Modify `tests/test_kind_pending.py`:

```diff
@@ -24,6 +24,8 @@ FIGURES = [("metrics", LEI), ("latest", LEI), ("graham", LEI), ("compare", LEI,
 def candidate(request, capsys, tmp_path, monkeypatch):
     """(data directory, kind) of a company a person has just named."""
     monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    for written in list(cli.KIND_CHECKS):  # the door alone, as for a kind whose check is not written
+        monkeypatch.delitem(cli.KIND_CHECKS, written)
     property_company(tmp_path, owned=5, inventories=0)
     code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", request.param, "--kind-reason", "p. 12")
     assert code == 0, out
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_check.py tests/test_bank_cli.py tests/test_kind_pending.py tests/test_kind_cli.py`

Expected: FAIL at collection, `ImportError: cannot import name 'bank' from 'valor'`.

- [ ] **Step 3: The check**

Create `src/valor/bank.py`:

```python
"""Whether a candidate is a bank this version answers (spec of banks, A): what ``cli.KIND_CHECKS`` asks
before any figure is computed. A figure that is not there is named as missing: never taken as zero, never as
passed."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid
from valor.metrics.bank import figure

LOANS_SHARE = Decimal("0.40")  # of total assets
INTEREST_SHARE = Decimal("0.50")  # of gross income, the mean of the two years
INSURANCE_LATER = Decimal("0.03")
INSURANCE_NEVER = Decimal("0.15")
NOT_READY_CODE = "kind_not_ready"
INSURER_CODE = "bank_with_insurer"

WANTED = {"customer_loans": "los préstamos a clientes netos y sin bonos de {year} (printed-measure "
                            "customer_loans, siempre desde la página)",
          "net_interest_income": "el margen de intereses de {year}",
          "gross_income": "el margen bruto de {year}",
          "insurance_liabilities": "los pasivos por seguros de {year} (o que no los hay)"}
TOTAL_ASSETS_MISSING = "el activo total de {year}"
TWO_YEARS_MISSING = "dos ejercicios de cuentas"


class Refused(Exception):
    """A company the four figures say is not a bank this version answers."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _not_ready(message: str) -> Refused:
    return Refused(NOT_READY_CODE, message)


def _percent(share: Decimal) -> str:
    return f"{share * 100:.1f}".replace(".", ",") + " %"


def check(g: Grid) -> list[str]:
    """What is missing, as Spanish phrases; empty when the company is a bank. Raises ``Refused``."""
    if len(g.years) < 2:
        return [TWO_YEARS_MISSING]
    before, last = g.years[-2], g.years[-1]
    wanted = [("customer_loans", before), ("customer_loans", last), ("net_interest_income", before),
              ("net_interest_income", last), ("gross_income", before), ("gross_income", last),
              ("insurance_liabilities", last)]
    values = {(m, y): figure(g, m, y).value for m, y in wanted}
    missing = [WANTED[m].format(year=y) for (m, y), value in values.items() if value is None]
    assets = g.v("total_assets", last).value
    if assets is None or assets <= 0:
        missing.append(TOTAL_ASSETS_MISSING.format(year=last))
    if missing:
        return missing
    insurance = values["insurance_liabilities", last] / assets
    said = _percent(insurance)
    if insurance > INSURANCE_NEVER:
        raise Refused(INSURER_CODE, f"Banco con aseguradora: los pasivos por seguros son el {said} del "
                                    "activo (más del 15 %), y el programa no lo analiza.")
    if insurance > INSURANCE_LATER:
        raise _not_ready(f"Banco con aseguradora dentro: los pasivos por seguros son el {said} del activo "
                         "(más del 3 %), y el programa todavía no lo responde.")
    loans = values["customer_loans", last] / assets
    if loans < LOANS_SHARE:
        raise _not_ready(f"Los préstamos a clientes son el {_percent(loans)} del activo (se piden al menos "
                         "el 40 %): el programa todavía no responde un banco que no vive de prestar.")
    if min(values["gross_income", y] for y in (before, last)) <= 0:
        raise _not_ready("El margen bruto no es positivo: el programa no puede comprobar que sea un banco "
                         "que vive del margen de intereses.")
    shares = [values["net_interest_income", y] / values["gross_income", y] for y in (before, last)]
    if (interest := sum(shares) / 2) < INTEREST_SHARE:
        raise _not_ready(f"El margen de intereses es el {_percent(interest)} del margen bruto (media de dos "
                         "ejercicios; se pide al menos el 50 %): el programa todavía no responde un banco "
                         "que vive de las comisiones.")
    return []
```

- [ ] **Step 4: Register it, and its two errors in the contract**

Modify `src/valor/cli.py`:

```diff
@@ -24,7 +24,7 @@ from urllib.parse import unquote, urlsplit
 
 import valor.fx as fx
 import valor.quote as market
-from valor import __version__, discontinued, kinds, parts, realestate
+from valor import __version__, bank, discontinued, kinds, parts, realestate
 from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
 from valor.auditcollect import audit_collect
 from valor.auditcopy import AuditCopyError, audit_copy
@@ -596,6 +596,21 @@ def _analysable(ctx: Context, ref: str) -> Company:
 KIND_CHECKS: dict[str, Callable[[Context, Company], list[str]]] = kinds.KIND_CHECKS
 
 
+def _check_bank(ctx: Context, company: Company) -> list[str]:
+    """What a candidate bank still has to answer: the four figures and the two closings (``valor.bank``)."""
+    detail = company.detail or {}
+    g = Grid(_facts(ctx, company), detail.get("basis_events", ()),
+             kind=replace(kind_in(company), kind=kinds.BANK, candidate=None),
+             printed=detail.get("printed_measures"), raw=equity.grid_raw(detail))
+    try:
+        return bank.check(g)
+    except bank.Refused as exc:
+        raise CliError(exc.code, str(exc)) from exc
+
+
+KIND_CHECKS[kinds.BANK] = _check_bank
+
+
 def _answered(ctx: Context, company: Company) -> Company:
     """The company as figures may be computed for it: a candidate bank or insurer has none until its check
     misses nothing, and then it is of that kind."""
```

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -75,7 +75,7 @@ reads = ["id", "fiscal_year", "name", "value", "amounts", "next"]
 errors = ["usage", "lender_not_answered", "financial_part_consolidated", "parts_not_for_kind",
           "parts_not_for_sec_filer", "group_part_negative", "group_part_definition_not_text",
           "group_part_pdf_of_another_company", "group_part_from_financial", "ambiguous", "not_fetched",
-          "bank_check_pending", "insurer_check_pending",
+          "bank_check_pending", "kind_not_ready", "bank_with_insurer", "insurer_check_pending",
           "kind_undecided", "group_part_exists", "group_part_not_found", "group_part_year_not_stored",
           "group_part_currency", "group_part_date_not_close", "group_part_figures_disagree",
           "group_part_value_in_use", "group_part_too_large", "page_unreadable", "page_no_text_layer",
@@ -83,7 +83,7 @@ errors = ["usage", "lender_not_answered", "financial_part_consolidated", "parts_
           "group_part_shares_against_stake", "group_part_from_not_stored", "group_part_from_other_date",
           "group_part_from_other_currency",
           "group_part_settled_without_group", "group_part_settled_by_other_company"]
-modules = ["parts.py", "pagequote.py", "kinds.py"]
+modules = ["bank.py", "parts.py", "pagequote.py", "kinds.py"]
 
 [commands.quote]
 reads = ["quote.status", "quote.detail.reason", "hint"]
@@ -98,31 +98,31 @@ errors = ["fx_failed", "usage"]
 reads = ["series", "averages", "stability", "counts", "market", "market.shares", "fcf_cash_means",
          "fcf_contrast", "fcf_contrast.apart", "fcf_contrast.shown", "fcf_contrast.pair",
          "fcf_contrast.last5.years", "fcf_contrast.last3.years", "warnings"]
-errors = ["not_fetched", "stale_data", "ambiguous", "usage", "bank_check_pending", "insurer_check_pending"]
-modules = ["kinds.py"]
+errors = ["not_fetched", "stale_data", "ambiguous", "usage", "bank_check_pending", "kind_not_ready", "bank_with_insurer", "insurer_check_pending"]
+modules = ["bank.py", "kinds.py"]
 
 [commands.latest]
 reads = ["available"]
-errors = ["not_fetched", "ambiguous", "stale_data", "bank_check_pending", "insurer_check_pending"]
-modules = ["kinds.py"]
+errors = ["not_fetched", "ambiguous", "stale_data", "bank_check_pending", "kind_not_ready", "bank_with_insurer", "insurer_check_pending"]
+modules = ["bank.py", "kinds.py"]
 
 [commands.graham]
 reads = ["criteria", "passed", "of"]
-errors = ["not_fetched", "ambiguous", "stale_data", "usage", "bank_check_pending", "insurer_check_pending"]
-modules = ["kinds.py"]
+errors = ["not_fetched", "ambiguous", "stale_data", "usage", "bank_check_pending", "kind_not_ready", "bank_with_insurer", "insurer_check_pending"]
+modules = ["bank.py", "kinds.py"]
 
 [commands.compare]
 reads = ["companies", "rows", "not_covered"]
-errors = ["not_fetched", "ambiguous", "stale_data", "kind_not_comparable", "bank_check_pending",
+errors = ["not_fetched", "ambiguous", "stale_data", "kind_not_comparable", "bank_check_pending", "kind_not_ready", "bank_with_insurer",
           "insurer_check_pending"]
-modules = ["compare.py", "kinds.py"]
+modules = ["bank.py", "compare.py", "kinds.py"]
 
 [commands.report-tables]
 reads = ["order", "tables", "legend", "run"]
 optional_reads = ["latest_note", "kept_from_run"]  # without an interim report; over an existing run
 errors = ["run_of_another_company", "run_file", "no_data", "not_fetched", "stale_data", "usage", "ambiguous",
-          "kind_undecided", "kind_not_comparable", "bank_check_pending", "insurer_check_pending"]
-modules = ["analysis.py", "compare.py", "kinds.py"]
+          "kind_undecided", "kind_not_comparable", "bank_check_pending", "kind_not_ready", "bank_with_insurer", "insurer_check_pending"]
+modules = ["bank.py", "analysis.py", "compare.py", "kinds.py"]
 
 [commands.snapshot]
 reads = ["id", "tier", "stale", "published"]
```

- [ ] **Step 5: Run the tests and ruff**

Run: `$T tests/test_bank_check.py tests/test_bank_cli.py tests/test_kind_pending.py tests/test_kind_cli.py tests/test_skill_contract.py tests/test_kinds.py tests/test_reasons.py tests/test_printed.py tests/test_printed_cli.py tests/test_no_raw_codes.py tests/test_no_commands_printed.py && .venv/bin/ruff check src tests`

Expected: PASS, but for the failure named above if the base still has it; ruff clean.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if len(g.years) < 2:'
new = 'if len(g.years) < 1:'
tests = ["tests/test_bank_check.py"]
note = 'two years of accounts'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = '("insurance_liabilities", last)]'
new = ']'
tests = ["tests/test_bank_check.py"]
note = 'insurance not answered is pending, never zero'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if assets is None or assets <= 0:'
new = 'if False:'
tests = ["tests/test_bank_check.py"]
note = 'no total of assets is pending'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if insurance > INSURANCE_NEVER:'
new = 'if False:'
tests = ["tests/test_bank_check.py"]
note = 'bank with insurer over 15 %'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if insurance > INSURANCE_LATER:'
new = 'if False:'
tests = ["tests/test_bank_check.py"]
note = 'insurer inside over 3 %'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if loans < LOANS_SHARE:'
new = 'if False:'
tests = ["tests/test_bank_check.py"]
note = 'loans 40 % of assets'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if min(values["gross_income", y] for y in (before, last)) <= 0:'
new = 'if False:'
tests = ["tests/test_bank_check.py"]
note = 'gross income not positive'

[[mutation]]
task = "bank-5"
file = "src/valor/bank.py"
old = 'if (interest := sum(shares) / 2) < INTEREST_SHARE:'
new = 'if (interest := max(shares)) < INTEREST_SHARE:'
tests = ["tests/test_bank_check.py"]
note = 'mean of two years'

[[mutation]]
task = "bank-5"
file = "src/valor/cli.py"
old = '''KIND_CHECKS[kinds.BANK] = _check_bank
'''
new = '''pass
'''
tests = ["tests/test_bank_cli.py"]
note = 'the check of a bank is in the table of the kinds'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-5`

Expected: 9 of 9 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src tests plugin tools/mutations.toml
git commit -m "feat: the check that accepts a candidate bank"
```

## Task 6: `register-print`, the command of the CNMV's page

Unicaja and Bankinter publish their audited accounts where we are refused; the CNMV gives the same accounts as
one XHTML file with one `div.pageView` per page. `valor.pdf.register`, which prints it with one PDF page per
block and takes it only from the company and close asked, is already written on `claude/banks-register`
(`print_page(address, file, lei=, name=, tax_id=, close=)`, with `register_address`,
`register_wrong_company` and `register_wrong_close` among its codes) and is not written again. This task is
its command.

A whole annual report takes tens of minutes and about 1 GB of memory (20 blocks: 101 s, 764 MB, measured while
planning): it is run once per report.

**Where to start.** On the commit of Task 5 (that branch already holds `claude/banks-register`).

**Decided here.**

- **Whose page and of which year are typed**, `--close` and `--lei` or `--name` with `--tax-id`: the command
  reads no store, as `pdf-fetch` does not, and works for a company that has no filing to take them from.
- **The answer carries `perimeter`** (`group`, `solo` or null) as the module reads it from the cover, so that
  whoever prints a parent's report sees it before marking it (Task 7).
- **No test downloads.** The addresses are invented, the files are local, and the offline test replaces the
  download so that a missing guard fails the test instead of asking a server.

**Files:**
- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `src/valor/cli.py`
- Test (modify): `tests/test_bank_cli.py`
- Test (modify): `tests/test_skill_contract.py`
- Modify: `tools/mutations.toml` (rows `bank-6`)

**Interfaces:**
- Consumes: `pdf.register.print_page`, `store_pdf`, `RegisterError`, `pdf.fetch.PdfFetchError`.
- Produces: `valor register-print <address> --close YYYY-MM-DD [--lei L] [--name N] [--tax-id T] [--file F]`,
  answering `path`, `sha256`, `bytes`, `pages`, `url`, `perimeter`.

- [ ] **Step 1: Write the failing tests**

Modify `tests/test_bank_cli.py`:

```diff
@@ -1,12 +1,20 @@
-"""The banks' doors on the command line: the check of a candidate."""
+"""The banks' doors on the command line: the check of a candidate and the printing of a register's page."""
 
 from __future__ import annotations
 
+from pathlib import Path
+
+import pytest
 from esef_support import LEI
+from test_bank_register import ADDRESS, NAME, PRINTED, TAX_ID, said
 from test_kind_cli import run
 from test_realestate import property_company
 
 from valor import kinds
+from valor.pdf import register
+from valor.runfile import sha256_file
+
+WHOSE = ("--name", NAME, "--tax-id", TAX_ID, "--close", "2025-12-31")
 
 
 def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeypatch):
@@ -17,3 +25,32 @@ def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeyp
     code, out = run(capsys, tmp_path, "metrics", LEI)
     assert (code, out["error"]) == (1, "bank_check_pending"), out
     assert "dos ejercicios de cuentas" in out["message"], out  # the check ran: one year of accounts
+
+
+def register_print(capsys, tmp_path, *options, raw=None):
+    path = tmp_path / "saved.xhtml"
+    path.write_bytes(said(*PRINTED) if raw is None else raw)
+    return run(capsys, tmp_path, "register-print", ADDRESS, "--file", str(path), *options)
+
+
+def test_a_saved_register_page_is_printed(capsys, tmp_path):
+    code, out = register_print(capsys, tmp_path, *WHOSE)
+    assert code == 0, out
+    assert (out["pages"], out["url"], out["perimeter"]) == (1, ADDRESS, None), out
+    assert out["path"].endswith(f"{out['sha256']}.pdf") and sha256_file(Path(out["path"])) == out["sha256"]
+
+
+@pytest.mark.parametrize(("options", "code"), [
+    (("--name", "Otro Banco, S.A.", "--tax-id", TAX_ID, "--close", "2025-12-31"), "register_wrong_company"),
+    (("--name", NAME, "--tax-id", TAX_ID, "--close", "2024-12-31"), "register_wrong_close"),
+    (("--close", "2025-12-31"), "usage")])
+def test_the_page_of_another_company_or_year_is_not_stored(capsys, tmp_path, options, code):
+    status, out = register_print(capsys, tmp_path, *options)
+    assert status != 0 and out["error"] == code, out
+    assert not list(tmp_path.rglob("*.pdf"))
+
+
+def test_without_a_file_nothing_is_downloaded_offline(capsys, tmp_path, monkeypatch):
+    monkeypatch.setattr(register.fetch, "download", lambda *args, **kwargs: pytest.fail("downloaded"))
+    code, out = run(capsys, tmp_path, "register-print", ADDRESS, *WHOSE)
+    assert code == 1 and out["error"] == "register_offline", out
```

Modify `tests/test_skill_contract.py`:

```diff
@@ -437,7 +437,8 @@ def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
     # ``group-part`` needs a PDF page: test_parts_record runs it
     untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                 "pdf-recheck",
-                "share-count", "own-cash", "printed-measure", "group-part"}
+                "share-count", "own-cash", "printed-measure", "group-part",
+                "register-print"}  # needs a tagged page: test_bank_cli runs it
     for name, entry in CONTRACT["commands"].items():
         if name in untested:
             assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_cli.py`

Expected: FAIL, the new tests get `usage`: «argument command: invalid choice: 'register-print'».

- [ ] **Step 3: The command and its entry in the contract**

Modify `src/valor/cli.py`:

```diff
@@ -89,6 +89,7 @@ from valor.owncash import OwnCashError, add_own_cash, own_cash_for, remove_own_c
 from valor.pdf import fetch as pdf_fetch
 from valor.pdf import importer as pdf_importer
 from valor.pdf import merge as pdf_merge
+from valor.pdf import register as pdf_register
 from valor.pdf import text as pdf_text
 from valor.pdf.candidates import CandidateError
 from valor.pdf.candidates import load as load_candidates
@@ -2396,6 +2397,27 @@ def cmd_pdf_fetch(config: Config, args: argparse.Namespace) -> None:
            "text_layer_pages": got.text_layer_pages, "url": got.url})
 
 
+def cmd_register_print(config: Config, args: argparse.Namespace) -> None:
+    """Print the tagged page a register publishes (the CNMV's) to ``<docs_dir>/pdf/<sha256>.pdf``, one PDF
+    page for each page block, only if the company asked files it and the close asked closes its period. A 403
+    or a 429 is final."""
+    if not (args.lei or args.name):
+        raise CliError("usage", "say whose page it is: --lei, or --name with --tax-id")
+    try:
+        printed = pdf_register.print_page(args.address, args.file, close=args.close, lei=args.lei,
+                                          name=args.name, tax_id=args.tax_id, offline=config.offline)
+    except pdf_register.RegisterError as exc:
+        raise CliError(exc.code, str(exc)) from exc
+    except pdf_fetch.PdfFetchError as exc:
+        if not exc.final:
+            raise
+        raise CliError(exc.code, f"{exc}; stop here: do not try another way to the page, ask Josemi for the "
+                                 "file and give it with --file") from exc
+    path = pdf_register.store_pdf(printed.pdf, config.docs_dir / "pdf")
+    _emit({"path": str(path), "sha256": sha256_file(path), "bytes": len(printed.pdf), "pages": printed.pages,
+           "url": printed.url, "perimeter": printed.perimeter})
+
+
 def _printed_page_arg(value: str) -> pdf_text.Page:
     """``12`` is the plain page 12 and ``F-12`` the prospectus's page F-12: two pages that never meet."""
     label = pdf_text.page_label(value.strip())
@@ -2910,6 +2932,15 @@ def build_parser() -> argparse.ArgumentParser:
     s = sub.add_parser("pdf-fetch", help="download a public PDF into the document store")
     s.add_argument("url", help="the address of the PDF (a 403 or a 429 is final: ask Josemi for the file)")
     s.set_defaults(func=cmd_pdf_fetch, on_files=True)
+    s = sub.add_parser("register-print", help="print the tagged page of a register to a PDF, by page blocks")
+    s.add_argument("address", help="the address the register gives the page at (recorded with its figures)")
+    s.add_argument("--close", required=True, type=date.fromisoformat,
+                   help="the close of the year the page must be of (YYYY-MM-DD)")
+    s.add_argument("--lei", help="the LEI of the company that files it")
+    s.add_argument("--name", help="its registered name, as the page prints it (with --tax-id)")
+    s.add_argument("--tax-id", help="its tax number, as the page prints it")
+    s.add_argument("--file", help="the page already on disk: nothing is downloaded")
+    s.set_defaults(func=cmd_register_print, on_files=True)
     s = sub.add_parser("pdf-locate", help="the PDF pages that print a page number of the report")
     s.add_argument("pdf", help="the PDF")
     s.add_argument("printed", type=_printed_page_arg,
```

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -188,6 +188,14 @@ reads = ["path", "sha256", "bytes", "pages", "text_layer_pages", "url"]
 errors = ["pdf_refused", "pdf_too_large", "pdf_not_a_pdf", "pdf_offline", "io"]
 modules = ["pdf/fetch.py"]
 
+[commands.register-print]
+reads = ["path", "sha256", "bytes", "pages", "url", "perimeter"]
+errors = ["register_address", "register_not_a_page", "register_no_blocks", "register_text_outside_blocks",
+          "register_too_deep", "register_page_count", "register_page_size", "register_offline",
+          "register_unreadable", "register_wrong_company", "register_close_unknown", "register_wrong_close",
+          "pdf_refused", "pdf_too_large", "pdf_not_a_pdf", "pdf_offline", "usage", "io"]
+modules = ["pdf/register.py", "pdf/fetch.py"]
+
 [commands.pdf-locate]
 reads = ["pdf_pages", "text_layer", "pdf_sha256"]
 errors = ["pdf_unreadable", "page_out_of_range", "io"]
```

- [ ] **Step 4: Run the tests and ruff**

Run: `$T tests/test_bank_cli.py tests/test_bank_register.py tests/test_skill_contract.py tests/test_no_raw_codes.py tests/test_no_commands_printed.py && .venv/bin/ruff check src tests`

Expected: PASS, but for the failure of the base named in Task 5 if it is still there; ruff clean.

- [ ] **Step 5: Mutation rows**

The module's own rows are on its branch, under the same task name.

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-6"
file = "src/valor/cli.py"
old = 'if not (args.lei or args.name):'
new = 'if False:'
tests = ["tests/test_bank_cli.py"]
note = 'a page is asked of a company'

[[mutation]]
task = "bank-6"
file = "src/valor/cli.py"
old = 'close=args.close, lei=args.lei,'
new = 'close=date(2025, 12, 31), lei=args.lei,'
tests = ["tests/test_bank_cli.py"]
note = 'the close asked is the one checked'

[[mutation]]
task = "bank-6"
file = "src/valor/cli.py"
old = 'name=args.name, tax_id=args.tax_id, offline=config.offline)'
new = 'name=args.name, tax_id=args.tax_id)'
tests = ["tests/test_bank_cli.py"]
note = 'offline downloads nothing'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-6`

Expected: every row of `bank-6` KILLED (the module's and these three).

- [ ] **Step 6: Commit**

```bash
git add src tests plugin tools/mutations.toml
git commit -m "feat: register-print, a register's tagged page printed to a PDF"
```

## Task 7: What is said of a document, and the group's figure in the parent's accounts

A printed page is ours, not the company's; an individual report of the parent also prints group figures; a
Pillar 3 is republished. Each is a mark of the document's hash, and every figure read in it says so.

**Where to start.** On the commit of Task 6.

**Decided here.**

- **A printed page keeps its address with its mark** (finding 6 of the plan's review). `printed-measure`
  without `--url` takes it as the address of the document. The first address given for a hash stays.
- **A record remembers the page of its group passage** (`group_page`). Without it there is no telling, once a
  document is marked, whether a record was made with the passage or before the mark.
- **Marking a document as the parent's revises what was recorded from it** (review, minor): a record that says
  `perimeter = group`, has no group passage and comes from a marked document is a gap,
  `record_of_parent_document`, and `pdf-mark` answers with those records (`to_record_again`). The rule is in
  `metrics.blocks.unqualified`, so every reader of a record has it.
- **The schema takes the next free version** (`SCHEMA_V14` here: the table of marks and the new column). If
  another plan has taken 14 by then, take 15 and keep the text.

**Files:**
- Modify: `plugin/skills/value-analyst/contract.toml`
- Modify: `src/valor/cli.py`
- Create: `src/valor/docmarks.py`
- Modify: `src/valor/metrics/blocks.py`
- Modify: `src/valor/printed.py`
- Modify: `src/valor/reasons.py`
- Modify: `src/valor/report.py`
- Modify: `src/valor/store.py`
- Test (modify): `tests/test_bank_cli.py`
- Test (create): `tests/test_bank_marks.py`
- Test (modify): `tests/test_parts_record.py`
- Test (modify): `tests/test_skill_contract.py`
- Test (modify): `tests/test_store.py`
- Modify: `tools/mutations.toml` (rows `bank-7`)

**Interfaces:**
- Consumes: `add_printed_measure`, `pdf.register.MARK`, `cmd_register_print`, `pagequote`'s checks,
  `store.transaction`, `metrics.blocks.unqualified`.
- Produces: the table `document_mark (pdf_sha256, mark, address, created_at)` and the column
  `printed_measure.group_page`; `docmarks.add_mark(store, digest, mark, address=None)`, `marks_of`,
  `address_of`, `unproven(store, digest) -> list[dict]`, `printed_from_register(pdf)`, `REGISTER_PAGE`,
  `PARENT_ONLY`, `REPLACED`, `MARKS_ES`; `PrintedMeasure.marks`, `.group_page`;
  `add_printed_measure(..., group_quote=None, group_page=None)`; `report.document_notes(entry)`;
  `valor pdf-mark <pdf> parent|replaced`; `--accounts parent` of `pdf-fetch` and `register-print`; errors
  `printed_measure_no_group_passage`; gap `record_of_parent_document`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_bank_marks.py`:

```python
"""What is said of a document (printed by us, the parent's accounts, replaced) by every figure recorded
from it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pymupdf
import pytest
from pdf_support import Page, make_pdf

from valor import docmarks, printed, report
from valor.calc import Grid
from valor.metrics import blocks
from valor.model import Fact, Source, Status
from valor.pdf import register
from valor.realestate import Kind
from valor.store import Company, Store

LEI = "lei:959800TEST0000000000"
QUOTE = "Gross income of the year 2,237,092"
GROUP = "These figures are those of the consolidated group"
PAGES = [Page(title="Accounts", years=None, note="Invented.",
              rows=(("Gross income of the year", "2,237,092", None), (GROUP, None, None),
                    ("The accounts of the year were drawn up by the board and audited", None, None)))]
def facts():
    return [Fact(LEI, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(1))
            for y in (2024, 2025)]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", PAGES)


def add(store, pdf, **changes):
    args = dict(company_id=LEI, measure="gross_income", fiscal_year=2025, pdf=pdf, quotes=[QUOTE],
                reason="printed in the accounts", facts=facts(), today=date(2026, 12, 27),
                reporting_currency="EUR", value="2237092", scale="thousands", page=1, kind="bank",
                qualifiers={"perimeter": "group"})
    return printed.add_printed_measure(store, **(args | changes))


def test_a_figure_of_a_parent_only_document_needs_the_passage_of_the_group(store, pdf):
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.PARENT_ONLY)
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, pdf)
    assert caught.value.code == "printed_measure_no_group_passage"
    assert printed.printed_measures_for(store, LEI) == []
    created = add(store, pdf, group_quote=GROUP, group_page=1)
    assert created.marks == ("parent_only",) and GROUP in created.quotes


def test_a_passage_that_is_not_on_its_page_is_refused(store, pdf):
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.PARENT_ONLY)
    with pytest.raises(printed.PrintedMeasureError):
        add(store, pdf, group_quote="These figures are those of the whole group of companies", group_page=1)


def test_a_mark_said_after_the_figure_was_recorded_is_read_with_it(store, pdf):
    add(store, pdf)
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.REPLACED)
    held = printed.printed_measures_for(store, LEI)[0]
    assert held.marks == ("replaced",) and held.as_entry()["marks"] == ["replaced"]


def test_a_pdf_we_printed_marks_its_figures(store, pdf, tmp_path):
    marked = tmp_path / "printed.pdf"
    with pymupdf.open(pdf) as doc:
        doc.set_metadata({"keywords": register.MARK})
        doc.save(marked)
    assert add(store, marked).marks == ("register_page",)


def test_the_marks_are_printed_under_the_figure():
    notes = report.document_notes({"marks": ["register_page", "replaced"]})
    assert notes == ["impreso por nosotros de la página etiquetada", "versión anterior a la corregida"]


def figure(store):
    entries = {2025: {"gross_income": printed.printed_measures_for(store, LEI)[0].as_entry()}}
    bank = Kind(kind="bank", also=None, candidate=None, evidence={}, set_by_hand=None)
    g = Grid(facts(), kind=bank, printed=entries)
    return blocks.recorded(g, "gross_income", 2025, "not_recorded")


def test_a_group_figure_recorded_before_the_parents_mark_is_not_used(store, pdf):
    created = add(store, pdf)
    assert figure(store).value == Decimal("2237092000")
    digest = printed.sha256_file(pdf)
    docmarks.add_mark(store, digest, docmarks.PARENT_ONLY)
    got = figure(store)
    assert (got.value, got.reason) == (None, "record_of_parent_document"), got
    assert [r["id"] for r in docmarks.unproven(store, digest)] == [created.id]
    printed.remove_printed_measure(store, LEI, created.id)
    assert docmarks.unproven(store, digest) == []
    again = add(store, pdf, group_quote=GROUP, group_page=1)
    assert figure(store).value == Decimal("2237092000") and again.group_page == 1
    assert docmarks.unproven(store, digest) == []


def test_the_address_of_a_printed_page_is_that_of_what_is_recorded_from_it(store, pdf, tmp_path):
    digest = printed.sha256_file(pdf)
    docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE, "https://register.example/doc?e=1")
    docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE, "https://register.example/other")
    add(store, pdf, folder=tmp_path / "docs")
    assert [d.detail["url"] for d in store.documents(LEI)] == ["https://register.example/doc?e=1"]
```

Modify `tests/test_bank_cli.py`:

```diff
@@ -1,4 +1,5 @@
-"""The banks' doors on the command line: the check of a candidate and the printing of a register's page."""
+"""The banks' doors on the command line: the check of a candidate, the printing of a register's page and the
+marks of a document."""
 
 from __future__ import annotations
 
@@ -10,9 +11,11 @@ from test_bank_register import ADDRESS, NAME, PRINTED, TAX_ID, said
 from test_kind_cli import run
 from test_realestate import property_company
 
-from valor import kinds
+from valor import docmarks, kinds
+from valor.pdf import fetch as pdf_fetch
 from valor.pdf import register
 from valor.runfile import sha256_file
+from valor.store import Store
 
 WHOSE = ("--name", NAME, "--tax-id", TAX_ID, "--close", "2025-12-31")
 
@@ -27,6 +30,18 @@ def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeyp
     assert "dos ejercicios de cuentas" in out["message"], out  # the check ran: one year of accounts
 
 
+def stored(root, call, digest):
+    store = Store(root / "valor.sqlite")
+    try:
+        return call(store, digest)
+    finally:
+        store.close()
+
+
+def marks(root, digest):
+    return stored(root, docmarks.marks_of, digest)
+
+
 def register_print(capsys, tmp_path, *options, raw=None):
     path = tmp_path / "saved.xhtml"
     path.write_bytes(said(*PRINTED) if raw is None else raw)
@@ -54,3 +69,35 @@ def test_without_a_file_nothing_is_downloaded_offline(capsys, tmp_path, monkeypa
     monkeypatch.setattr(register.fetch, "download", lambda *args, **kwargs: pytest.fail("downloaded"))
     code, out = run(capsys, tmp_path, "register-print", ADDRESS, *WHOSE)
     assert code == 1 and out["error"] == "register_offline", out
+
+
+def test_a_printed_page_keeps_its_address_and_says_whose_accounts_it_holds(capsys, tmp_path):
+    code, out = register_print(capsys, tmp_path, *WHOSE)
+    assert code == 0 and marks(tmp_path, out["sha256"]) == (docmarks.REGISTER_PAGE,), out
+    assert stored(tmp_path, docmarks.address_of, out["sha256"]) == ADDRESS
+    code, out = register_print(capsys, tmp_path, *WHOSE, "--accounts", "parent")
+    assert code == 0 and docmarks.PARENT_ONLY in marks(tmp_path, out["sha256"]), out
+
+
+def test_a_pdf_is_marked_as_the_parents_or_as_replaced(capsys, tmp_path):
+    pdf = tmp_path / "a.pdf"
+    pdf.write_bytes(b"%PDF-1.4 invented")
+    for said_of_it, mark in (("parent", docmarks.PARENT_ONLY), ("replaced", docmarks.REPLACED)):
+        code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), said_of_it)
+        assert code == 0 and (out["mark"], out["to_record_again"]) == (mark, []), out
+    assert marks(tmp_path, sha256_file(pdf)) == (docmarks.PARENT_ONLY, docmarks.REPLACED)
+
+
+def test_a_fetched_pdf_of_the_parents_accounts_is_marked(capsys, tmp_path, monkeypatch):
+    got = pdf_fetch.FetchedPdf(tmp_path / "x.pdf", "ab" * 32, 1, "https://bank.example/a.pdf", 1, 1)
+    monkeypatch.setattr(pdf_fetch, "fetch_pdf", lambda url, folder, offline=False: got)
+    code, out = run(capsys, tmp_path, "pdf-fetch", got.url, "--accounts", "parent")
+    assert code == 0, out
+    assert marks(tmp_path, got.sha256) == (docmarks.PARENT_ONLY,)
+
+
+@pytest.mark.parametrize("options", [("--group-quote", "x"), ("--group-page", "2")])
+def test_the_group_passage_options_are_refused_on_a_removal(capsys, tmp_path, options):
+    property_company(tmp_path)
+    code, out = run(capsys, tmp_path, "printed-measure", LEI, "remove", "1", *options)
+    assert code == 1 and out["error"] == "usage", out
```

Modify `tests/test_store.py`:

```diff
@@ -427,7 +427,7 @@ def test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact
     redefined = {"basis_reading", "basis_reading_event"}  # V13: the name of a perimeter and its index
     assert {n: s for n, s in after_sql.items() if n in before_sql and n not in redefined} == {
         n: s for n, s in before_sql.items() if n not in redefined}  # no other object redefined
-    added = {"group_lender", "group_part", "own_cash", "printed_measure", "share_count"}
+    added = {"document_mark", "group_lender", "group_part", "own_cash", "printed_measure", "share_count"}
     assert set(after_rows) - set(before_rows) == added  # the only additions
     assert after_rows["share_count"] == []
     assert sorted(f.line_item for f in new.facts("sec:0000320193")) == ["net_income", "revenue"]
```

Modify `tests/test_parts_record.py`:

```diff
@@ -339,14 +339,14 @@ def test_a_database_at_schema_10_gets_the_two_tables_and_loses_nothing(tmp_path,
     assert new.schema_version == len(store_module.MIGRATIONS)
     after_rows, after_sql = _dump(new.conn)
     assert rows["company"] and rows["fact"] and rows["printed_measure"]
-    # V12 adds printed_measure.qualifiers, NULL on what was there; V13 the name of a perimeter
+    # V12 adds printed_measure.qualifiers, V14 group_page, NULL on what was there
     redefined = {"printed_measure", "basis_reading", "basis_reading_event"}
-    assert after_rows["printed_measure"] == [(*r, None) for r in rows["printed_measure"]]
+    assert after_rows["printed_measure"] == [(*r, None, None) for r in rows["printed_measure"]]
     assert {n: r for n, r in after_rows.items() if n in rows and n not in redefined} == {
         n: r for n, r in rows.items() if n not in redefined}
     assert {n: s for n, s in after_sql.items() if n in sql and n not in redefined} == {
         n: s for n, s in sql.items() if n not in redefined}
-    assert set(after_rows) - set(rows) == {"group_lender", "group_part"}
+    assert set(after_rows) - set(rows) == {"group_lender", "group_part", "document_mark"}
     assert after_rows["group_part"] == [] and after_rows["group_lender"] == []
     new.close()
 
```

Modify `tests/test_skill_contract.py`:

```diff
@@ -438,7 +438,7 @@ def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
     untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                 "pdf-recheck",
                 "share-count", "own-cash", "printed-measure", "group-part",
-                "register-print"}  # needs a tagged page: test_bank_cli runs it
+                "register-print", "pdf-mark"}  # both need a document: test_bank_cli runs them
     for name, entry in CONTRACT["commands"].items():
         if name in untested:
             assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_marks.py tests/test_bank_cli.py tests/test_store.py`

Expected: FAIL at collection, `ImportError: cannot import name 'docmarks' from 'valor'`.

- [ ] **Step 3: The marks and their table**

Create `src/valor/docmarks.py`:

```python
"""What is said of a document, by the hash of its bytes: that we printed it from a register's tagged page,
that it holds the parent company's own accounts, or that a later version has replaced it. A figure recorded
from a marked document says so wherever it is printed."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from valor.store import Store

REGISTER_PAGE = "register_page"
PARENT_ONLY = "parent_only"
REPLACED = "replaced"
MARKS_ES = {REGISTER_PAGE: "impreso por nosotros de la página etiquetada",
            PARENT_ONLY: "cifra del grupo impresa en las cuentas de la matriz",
            REPLACED: "versión anterior a la corregida"}


def add_mark(store: Store, digest: str, mark: str, address: str | None = None) -> None:
    with store.transaction() as db:
        db.execute("INSERT INTO document_mark (pdf_sha256, mark, address, created_at) VALUES (?, ?, ?, ?) "
                   "ON CONFLICT (pdf_sha256, mark) DO UPDATE SET "
                   "address = COALESCE(address, excluded.address)",
                   (digest, mark, address, datetime.now().isoformat(timespec="seconds")))


def address_of(store: Store, digest: str) -> str | None:
    """Where the register gives the page a PDF of ours was printed from."""
    row = store.conn.execute("SELECT address FROM document_mark WHERE pdf_sha256 = ? AND mark = ?",
                             (digest, REGISTER_PAGE)).fetchone()
    return None if row is None else row[0]


def unproven(store: Store, digest: str) -> list[dict[str, object]]:
    """The records in force, read in this document, that claim to be the group's with no passage saying so."""
    rows = store.conn.execute(
        "SELECT id, company_id, measure, fiscal_year FROM printed_measure WHERE pdf_sha256 = ? "
        "AND removed_at IS NULL AND group_page IS NULL AND json_extract(qualifiers, '$.perimeter') = 'group' "
        "ORDER BY id", (digest,))
    return [dict(row) for row in rows]


def marks_of(store: Store, digest: str) -> tuple[str, ...]:
    rows = store.conn.execute("SELECT mark FROM document_mark WHERE pdf_sha256 = ?", (digest,))
    held = {row[0] for row in rows}
    return tuple(mark for mark in MARKS_ES if mark in held)


def printed_from_register(pdf: Path) -> bool:
    """Whether ``register-print`` made this PDF: it says so in its keywords."""
    import pymupdf  # a second to load: only a PDF needs it

    from valor.pdf.register import MARK

    with pymupdf.open(pdf) as doc:
        return MARK in ((doc.metadata or {}).get("keywords") or "")
```

Modify `src/valor/store.py`:

```diff
@@ -319,8 +319,20 @@ CREATE UNIQUE INDEX basis_reading_event ON basis_reading (company_id, event,
     WHERE removed_at IS NULL;
 """
 
+# what is said of a document by its bytes: we printed it, it holds the parent's accounts, it was replaced
+SCHEMA_V14 = """
+CREATE TABLE document_mark (
+    pdf_sha256 TEXT NOT NULL,
+    mark TEXT NOT NULL CHECK (mark IN ('register_page', 'parent_only', 'replaced')),
+    address TEXT,  -- of a page we printed: where the register gives it
+    created_at TEXT NOT NULL,
+    PRIMARY KEY (pdf_sha256, mark));
+ALTER TABLE printed_measure ADD COLUMN group_page INTEGER;
+"""
+
 MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7,
-                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13]
+                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11,
+                         SCHEMA_V12, SCHEMA_V13, SCHEMA_V14]
 
 
 def _code(value: str | None) -> str | None:
```

- [ ] **Step 4: The record and what reads it**

Modify `src/valor/printed.py`:

```diff
@@ -22,7 +22,7 @@ from functools import lru_cache
 from pathlib import Path
 from typing import Any
 
-from valor import banktags
+from valor import banktags, docmarks
 from valor.breaks import crossed_by
 from valor.calc import Grid
 from valor.calc import signed as signed  # its callers import it from here
@@ -272,6 +272,8 @@ class PrintedMeasure:
     removed_at: str | None = None
     at_most: Decimal | None = None  # in units of the currency; the value is then 0
     qualifiers: dict[str, str] | None = None
+    marks: tuple[str, ...] = ()  # of its document (``docmarks``), read with the record
+    group_page: int | None = None  # of the passage that says a figure in a parent's document is the group's
 
     @property
     def active(self) -> bool:
@@ -289,7 +291,9 @@ class PrintedMeasure:
                 "holders": self.holders, "later": later, "pdf_sha256": self.pdf_sha256,
                 "pdf_path": self.pdf_path, "reason": self.reason,
                 **({} if self.at_most is None else {"at_most": format(self.at_most, "f")}),
-                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {})}
+                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {}),
+                **({"marks": list(self.marks)} if self.marks else {}),
+                **({} if self.group_page is None else {"group_page": self.group_page})}
 
 
 def _figure_amounts(entry: Mapping[str, Any]) -> list[tuple[str | None, Decimal, Decimal]]:
@@ -676,7 +680,8 @@ def add_printed_measure(
         negative: bool | None = None, report: dict[str, str] | None = None,
         at_most: str | None = None, absent: bool | None = None, kind: str = "general",
         qualifiers: Mapping[str, str] | None = None,
-        unquantified: Sequence[str] = ()) -> PrintedMeasure:
+        unquantified: Sequence[str] = (), group_quote: str | None = None,
+        group_page: int | None = None) -> PrintedMeasure:
     """Record a measure after every check; nothing is written if one fails (a refused command leaves no
     row, no document and no file)."""
     found = catalogue().get(measure)
@@ -731,6 +736,17 @@ def add_printed_measure(
         value = at_most
 
     said = _qualified(found, kind, qualifiers or {})
+    digest = sha256_file(pdf)
+    if url is None and folder is not None:  # a page we printed: the address it was printed from
+        url = docmarks.address_of(store, digest)
+    parent_only = docmarks.PARENT_ONLY in docmarks.marks_of(store, digest)
+    if (group_quote is None) != (group_page is None):
+        raise _usage("--group-quote and --group-page go together")
+    if parent_only and "perimeter" in said and group_quote is None:
+        raise PrintedMeasureError("printed_measure_no_group_passage",
+                                  "the document holds the parent company's accounts: a group figure in it "
+                                  "needs the passage that says it is the group's (--group-quote, "
+                                  "--group-page)")
 
     # the figure and its pages
     scaled = found.unit in ("money", "shares")
@@ -892,6 +908,9 @@ def add_printed_measure(
             if Decimal(after.until) not in printed_values(MINUS.sub("(", after.quote)):
                 raise PrintedMeasureError("printed_measure_year_not_quoted",
                                           f"the passage of the event does not print {after.until}")
+        if group_quote is not None:
+            check_quotes([group_quote], BACKS)
+            check_on_page(pdf, group_page, [group_quote], BACKS)
         if definition is not None:
             check_quotes([definition], BACKS)
             _check_definition(definition, quotes, [f.figure for f in figures if f.figure is not None])
@@ -946,16 +965,19 @@ def add_printed_measure(
 
     row = (company_id, measure, fiscal_year, None if total is None else format(total, "f"), effect,
            stored_currency, json.dumps([f.as_dict() for f in (*figures, *blanks)]),
-           json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
+           json.dumps([" ".join(q.split()) for q in (*quotes, *([group_quote] if group_quote else []))],
+                      ensure_ascii=False),
            None if definition is None else " ".join(definition.split()), definition_page, basis,
            None if appraiser is None else appraiser.strip(), holders,
            None if after is None else json.dumps({**asdict(after), "amount": format(after.amount, "f")},
                                                  ensure_ascii=False),
            None if bound is None else format(bound, "f"),
-           json.dumps(said, ensure_ascii=False) if said else None)
+           json.dumps(said, ensure_ascii=False) if said else None, group_page)
     stamp = (now or datetime.now()).isoformat(timespec="seconds")
     created = _write(store, row, (reason.strip(), stamp), pdf=pdf, today=today, url=url, published=published,
                      folder=folder, companies={company_id, *own_companies}, report=report)
+    if docmarks.printed_from_register(pdf):
+        docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE)
     if unread and report is not None:  # recorded as before: the answer asks to look
         report["minus"] = (f"the page prints a minus sign, or what may be one, next to {unread}, and it "
                            "was recorded as positive: check it; if it is below zero, remove the record and "
@@ -964,7 +986,7 @@ def add_printed_measure(
         report["minus"] = ("some parts are printed with a minus or in parentheses and others are not, and "
                            "all were added: if one is a refund, remove the record and type it "
                            "--part=-<figure>@<page>/<place>")
-    return created
+    return replace(created, marks=docmarks.marks_of(store, digest))
 
 
 def _check_store(store: Store, company_id: str, measure: str, fiscal_year: int,
@@ -1010,8 +1032,9 @@ def _write(store: Store, row: tuple, tail: tuple[str, str], *, pdf: Path, today:
                 cur = db.execute(
                     """INSERT INTO printed_measure (company_id, measure, fiscal_year, value, effect,
                            currency, printed, quotes, definition, definition_page, basis, appraiser,
-                           holders, later, at_most, qualifiers, pdf_sha256, pdf_path, reason, created_at)
-                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
+                           holders, later, at_most, qualifiers, group_page, pdf_sha256, pdf_path, reason,
+                           created_at)
+                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (*row, digest, str(pdf.resolve()), *tail))
         except sqlite3.IntegrityError as exc:
             raise PrintedMeasureError("printed_measure_exists",
@@ -1073,4 +1096,5 @@ def printed_measures_for(store: Store, company_id: str, *,
     sql = "SELECT * FROM printed_measure WHERE company_id = ?"
     if not include_removed:
         sql += " AND removed_at IS NULL"
-    return [_row(r) for r in store.conn.execute(sql + " ORDER BY fiscal_year, id", (company_id,))]
+    rows = store.conn.execute(sql + " ORDER BY fiscal_year, id", (company_id,)).fetchall()
+    return [replace(_row(r), marks=docmarks.marks_of(store, r["pdf_sha256"])) for r in rows]
```

Modify `src/valor/metrics/blocks.py`:

```diff
@@ -13,6 +13,7 @@ from dataclasses import replace
 from decimal import Decimal
 from typing import Any
 
+from valor import docmarks
 from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing, signed
 from valor.chart import load_chart
 from valor.debtsigns import (
@@ -210,13 +211,19 @@ TOTAL_DEBT_NOT_RECORDED = "total_debt_not_recorded"
 TOTAL_LEASES_NO_AMOUNT = "total_leases_no_own_amount"  # an at-most record, as a recorded figure
 PRINTED_NOTE = "printed_measure"
 UNQUALIFIED = "record_without_qualifier"  # made before the company was of a kind that asks for one
+PARENT_UNPROVEN = "record_of_parent_document"  # of the parent's accounts, nothing saying it is the group's
 
 
 def unqualified(g: Grid, entry: Mapping[str, Any]) -> str | None:
     """Why a record is no figure of this company: it lacks a qualifier its kind asks of every record."""
     given = entry.get("qualifiers") or {}
     lacking = next((q for q in g.spec.qualifiers if q not in given), None)
-    return None if lacking is None else f"{UNQUALIFIED}:{lacking}"
+    if lacking is not None:
+        return f"{UNQUALIFIED}:{lacking}"
+    if (docmarks.PARENT_ONLY in entry.get("marks", ()) and given.get("perimeter") == "group"
+            and entry.get("group_page") is None):
+        return PARENT_UNPROVEN  # recorded before the document was said to hold the parent's accounts
+    return None
 
 
 def recorded(g: Grid, measure: str, y: int, reason: str) -> Val:
```

Modify `src/valor/reasons.py`:

```diff
@@ -361,6 +361,8 @@ FAMILIES: tuple[Family, ...] = (
     _gap("measure_not_recorded:", "cifra sin copiar del informe anual"),
     _gap("record_without_qualifier:", "registrada sin decir su perímetro, antes de que la empresa fuese un "
          "banco: no se usa hasta quitarla y registrarla de nuevo"),
+    _gap("record_of_parent_document", "leída en las cuentas de la matriz sin el pasaje que dice que es la "
+         "del grupo: no se usa hasta quitarla y registrarla de nuevo con ese pasaje"),
     _gap("recorded_as_absent", "el informe muestra que no la hay: no es una cifra que se pueda citar"),
     _gap("other_distributions_tagged:", "la empresa etiqueta además otro reparto a los accionistas: sin la "
          "cifra copiada del informe, los dividendos pagados se quedarían cortos"),
```

Modify `src/valor/report.py`:

```diff
@@ -16,7 +16,7 @@ from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, S
 from decimal import ROUND_HALF_UP, Context, Decimal
 from typing import Any
 
-from valor import reasons
+from valor import docmarks, reasons
 from valor.breaks import PERIMETER, between
 from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM, derived_note, signed
 from valor.chart import load_chart
@@ -631,6 +631,11 @@ def typed_signs_es(entry: Mapping[str, Any]) -> str:
     return f"signo puesto a mano al registrar: {', '.join(typed)}" if typed else ""
 
 
+def document_notes(entry: Mapping[str, Any]) -> list[str]:
+    """What is said of the document a record was read in."""
+    return [docmarks.MARKS_ES[mark] for mark in entry.get("marks", ())]
+
+
 def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
                  cell: Mapping[str, Any], crossing: Sequence[str] = ()) -> Row:
     entry, currency = cell["entry"], analysis["currency"]
@@ -683,6 +688,7 @@ def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
     if bound := entry.get("at_most"):
         footnotes.append(AT_MOST_NOTE.format(amount=_million_text(Decimal(bound), currency)))
     footnotes += [reasons.cell_sentence(code) for code in cell["checks"]]
+    footnotes += document_notes(entry)
     if said_of_it := qualifiers_es(entry):
         footnotes.append(clean(said_of_it))
     block = analysis.get(REAL_ESTATE)
```

- [ ] **Step 5: The commands**

Modify `src/valor/cli.py`:

```diff
@@ -24,7 +24,7 @@ from urllib.parse import unquote, urlsplit
 
 import valor.fx as fx
 import valor.quote as market
-from valor import __version__, bank, discontinued, kinds, parts, realestate
+from valor import __version__, bank, discontinued, docmarks, kinds, parts, realestate
 from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
 from valor.auditcollect import audit_collect
 from valor.auditcopy import AuditCopyError, audit_copy
@@ -1240,7 +1240,7 @@ PRINTED_USAGE = ('usage: valor printed-measure <company> --measure <id> --fiscal
                  '--quote "<text>" [...] --reason "<text>" [--definition "<text>" --definition-page <N>] '
                  '[--basis nta|nrv|ndv|assets_less_debt --appraiser "<name>"] [--holders parent|all] '
                  '[--later "<N>@<page>" --later-quote "<text>" --later-page <N> --later-until <year>] '
-                 '[--unquantified <place>@<page>] '
+                 '[--unquantified <place>@<page>] [--group-quote "<text>" --group-page <N>] '
                  '[--currency <code>] [--url <address> [--published YYYY-MM-DD]]; '
                  'or: valor printed-measure <company> remove <id>')
 # the options of the command that are arguments of ``add_printed_measure`` under the same name
@@ -1259,6 +1259,7 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
         removing = len(rest) == 3 and rest[1] == "remove"
         if removing:
             others = (args.pdf, args.part, args.unquantified, args.quote, args.url, args.published,
+                      args.group_quote, args.group_page,
                       *given.values(), *answers.values())
             if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18) or any(
                     v is not None for v in others):
@@ -1284,6 +1285,7 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
         created = add_printed_measure(
             ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
             parts=args.part or (), unquantified=args.unquantified or (),
+            group_quote=args.group_quote, group_page=args.group_page,
             facts=_facts(ctx, company), today=today, reporting_currency=currency,
             basis_events=detail.get("basis_events", ()), url=url, published=published,
             own_companies=[other.company_id] if other is not None else [],
@@ -2393,6 +2395,8 @@ def cmd_pdf_fetch(config: Config, args: argparse.Namespace) -> None:
             raise
         raise CliError(exc.code, f"{exc}; stop here: do not try another way to the PDF, ask Josemi for the "
                                  "file and import the one he gives you") from exc
+    if args.accounts == "parent":
+        _mark(config, got.sha256, docmarks.PARENT_ONLY)
     _emit({"path": str(got.path), "sha256": got.sha256, "bytes": got.bytes, "pages": got.pages,
            "text_layer_pages": got.text_layer_pages, "url": got.url})
 
@@ -2414,10 +2418,34 @@ def cmd_register_print(config: Config, args: argparse.Namespace) -> None:
         raise CliError(exc.code, f"{exc}; stop here: do not try another way to the page, ask Josemi for the "
                                  "file and give it with --file") from exc
     path = pdf_register.store_pdf(printed.pdf, config.docs_dir / "pdf")
-    _emit({"path": str(path), "sha256": sha256_file(path), "bytes": len(printed.pdf), "pages": printed.pages,
+    digest = sha256_file(path)
+    _mark(config, digest, docmarks.REGISTER_PAGE, printed.url)
+    if args.accounts == "parent":
+        _mark(config, digest, docmarks.PARENT_ONLY)
+    _emit({"path": str(path), "sha256": digest, "bytes": len(printed.pdf), "pages": printed.pages,
            "url": printed.url, "perimeter": printed.perimeter})
 
 
+def _mark(config: Config, digest: str, mark: str, address: str | None = None) -> list[dict[str, object]]:
+    """Mark a document, and give the records in force that the mark leaves unproven."""
+    store = Store(config.db_path)
+    try:
+        docmarks.add_mark(store, digest, mark, address)
+        return docmarks.unproven(store, digest) if mark == docmarks.PARENT_ONLY else []
+    finally:
+        store.close()
+
+
+def cmd_pdf_mark(config: Config, args: argparse.Namespace) -> None:
+    """Say of a PDF on disk that it holds the parent company's own accounts, or that a later version has
+    replaced it: every figure recorded from it then says so, and one that claims to be the group's with no
+    passage saying so is no longer used."""
+    digest = sha256_file(Path(args.pdf))
+    mark = {"parent": docmarks.PARENT_ONLY, "replaced": docmarks.REPLACED}[args.mark]
+    again = _mark(config, digest, mark)
+    _emit({"sha256": digest, "mark": mark, "to_record_again": again})
+
+
 def _printed_page_arg(value: str) -> pdf_text.Page:
     """``12`` is the plain page 12 and ``F-12`` the prospectus's page F-12: two pages that never meet."""
     label = pdf_text.page_label(value.strip())
@@ -2822,6 +2850,9 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--reason", help="why this figure; if the report prints another, say it and its page")
     s.add_argument("--definition", help="the passage where the company defines the measure")
     s.add_argument("--definition-page", type=int, help="the page of that passage")
+    s.add_argument("--group-quote",
+                   help="a group figure in the parent's document: the passage that says it is the group's")
+    s.add_argument("--group-page", type=int, help="the page of the --group-quote passage")
     s.add_argument("--basis", help="nta, nrv, ndv or assets_less_debt (nav and nav_per_share)")
     s.add_argument("--appraiser", help="who valued the assets (nav and nav_per_share)")
     s.add_argument("--holders", help="parent or all (nav)")
@@ -2931,6 +2962,8 @@ def build_parser() -> argparse.ArgumentParser:
     s.set_defaults(func=cmd_pdf_pages, on_files=True, no_config=True)
     s = sub.add_parser("pdf-fetch", help="download a public PDF into the document store")
     s.add_argument("url", help="the address of the PDF (a 403 or a 429 is final: ask Josemi for the file)")
+    s.add_argument("--accounts", choices=["parent"],
+                   help="the PDF holds the parent company's own accounts, not the group's")
     s.set_defaults(func=cmd_pdf_fetch, on_files=True)
     s = sub.add_parser("register-print", help="print the tagged page of a register to a PDF, by page blocks")
     s.add_argument("address", help="the address the register gives the page at (recorded with its figures)")
@@ -2940,7 +2973,13 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--name", help="its registered name, as the page prints it (with --tax-id)")
     s.add_argument("--tax-id", help="its tax number, as the page prints it")
     s.add_argument("--file", help="the page already on disk: nothing is downloaded")
+    s.add_argument("--accounts", choices=["parent"],
+                   help="the page holds the parent company's own accounts, not the group's")
     s.set_defaults(func=cmd_register_print, on_files=True)
+    s = sub.add_parser("pdf-mark", help="say that a PDF holds the parent's accounts or was replaced")
+    s.add_argument("pdf", help="the PDF")
+    s.add_argument("mark", choices=["parent", "replaced"], help="what it is")
+    s.set_defaults(func=cmd_pdf_mark, on_files=True)
     s = sub.add_parser("pdf-locate", help="the PDF pages that print a page number of the report")
     s.add_argument("pdf", help="the PDF")
     s.add_argument("printed", type=_printed_page_arg,
```

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -67,7 +67,7 @@ modules = ["owncash.py"]
 reads = ["id", "next"]
 # only when the page and the tagged accounts disagree, a term of the FFO looks wrong or a minus was not read
 optional_reads = ["checks", "warnings"]
-errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_no_qualifier", "perimeter_not_group", "printed_measure_as_of_not_close", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
+errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_no_qualifier", "printed_measure_no_group_passage", "perimeter_not_group", "printed_measure_as_of_not_close", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
 modules = ["printed.py"]
 
 [commands.group-part]
@@ -196,6 +196,10 @@ errors = ["register_address", "register_not_a_page", "register_no_blocks", "regi
           "pdf_refused", "pdf_too_large", "pdf_not_a_pdf", "pdf_offline", "usage", "io"]
 modules = ["pdf/register.py", "pdf/fetch.py"]
 
+[commands.pdf-mark]
+reads = ["sha256", "mark", "to_record_again"]
+errors = ["io"]
+
 [commands.pdf-locate]
 reads = ["pdf_pages", "text_layer", "pdf_sha256"]
 errors = ["pdf_unreadable", "page_out_of_range", "io"]
```

- [ ] **Step 6: Run the tests and ruff**

Run: `$T tests/test_bank_marks.py tests/test_bank_cli.py tests/test_store.py tests/test_skill_contract.py tests/test_printed*.py tests/test_parts_record.py tests/test_reasons.py tests/test_no_raw_codes.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS, ruff clean.

- [ ] **Step 7: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-7"
file = "src/valor/printed.py"
old = 'if parent_only and "perimeter" in said and group_quote is None:'
new = 'if False:'
tests = ["tests/test_bank_marks.py"]
note = '''a group figure in the parent's document needs its passage'''

[[mutation]]
task = "bank-7"
file = "src/valor/printed.py"
old = 'check_on_page(pdf, group_page, [group_quote], BACKS)'
new = 'pass'
tests = ["tests/test_bank_marks.py"]
note = 'the passage is on its page'

[[mutation]]
task = "bank-7"
file = "src/valor/printed.py"
old = 'docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE)'
new = 'pass'
tests = ["tests/test_bank_marks.py"]
note = 'our own print says so'

[[mutation]]
task = "bank-7"
file = "src/valor/cli.py"
old = '_mark(config, got.sha256, docmarks.PARENT_ONLY)'
new = 'pass'
tests = ["tests/test_bank_cli.py", "tests/test_bank_marks.py"]
note = 'pdf-fetch --accounts parent marks'

[[mutation]]
task = "bank-7"
file = "src/valor/metrics/blocks.py"
old = 'and entry.get("group_page") is None):'
new = 'and False):'
tests = ["tests/test_bank_marks.py"]
note = '''a record made before the parent's mark is not used'''

[[mutation]]
task = "bank-7"
file = "src/valor/printed.py"
old = 'url = docmarks.address_of(store, digest)'
new = 'url = None'
tests = ["tests/test_bank_marks.py"]
note = 'a printed page gives its address to what is recorded from it'

[[mutation]]
task = "bank-7"
file = "src/valor/docmarks.py"
old = 'AND removed_at IS NULL AND group_page IS NULL'
new = 'AND removed_at IS NULL'
tests = ["tests/test_bank_marks.py"]
note = 'a record with its passage is not asked again'

[[mutation]]
task = "bank-7"
file = "src/valor/cli.py"
old = '_mark(config, digest, docmarks.REGISTER_PAGE, printed.url)'
new = 'pass'
tests = ["tests/test_bank_cli.py"]
note = 'a printed page keeps its address'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-7`

Expected: 8 of 8 rows KILLED.

- [ ] **Step 8: Commit**

```bash
git add src plugin tests tools/mutations.toml
git commit -m "feat: a figure says what its document is, and a group figure in the parent's proves it is one"
```

## Task 8: What a bank rules out, its market figures and Graham

`valor metrics` of a bank now holds its block, refuses by rule the figures that mean nothing (spec, F), prices
it on tangible book and on the profit after the AT1 coupon, and asks Graham what a bank can be asked.

**Where to start.** On the commit of Task 7.

**Shared with the insurers' plan** (finding 12 of the plan's review). `RuleOut.evs`, its loop in
`metrics.real_estate.rule_out`, the two enterprise values of `latest.market_ltm`, `NOT_APPLICABLE`,
`LIQUIDITY_LABEL` and the `not_applicable` count of Graham are written **with the words of their Tasks 9b and
12**. If one of those is merged, the lines are there: add the bank's condition next to the insurer's and do not
write them twice.

**Files:**
- Modify: `src/valor/analysis.py`
- Modify: `src/valor/kinds.py`
- Modify: `src/valor/latest.py`
- Modify: `src/valor/metrics/equity.py`
- Modify: `src/valor/metrics/graham.py`
- Modify: `src/valor/metrics/real_estate.py`
- Modify: `src/valor/reasons.py`
- Modify: `src/valor/references.py`
- Modify: `src/valor/report.py`
- Test (create): `tests/test_bank_analysis.py`
- Test (create): `tests/test_bank_report.py`
- Test (modify): `tests/test_kinds.py`
- Test (modify): `tests/test_reasons.py`
- Modify: `tools/mutations.toml` (rows `bank-8`)

**Interfaces:**
- Consumes: `metrics.bank.block`, `metrics.equity.per` / `price_tbv` / `dividends` / `owners_profit_after_coupon`,
  `metrics.real_estate.rule_out(out, table)`.
- Produces: `RuleOut.evs`, `kinds.BANK_RULE_OUT` (reason `bank_rule`), `KindSpec.debt_lines_hidden`,
  `KindSpec.valued_on_equity`; `equity.eps_after_coupon(g, y)`; `analysis.analyse(...)["bank"]`, with
  `market.ratios.per` and `price_book` of the bank; Graham verdict `not_applicable` and the answer's
  `not_applicable` count; reference `graham.not_applicable`.
- Also: `latest.market_ltm` gives a kind `valued_on_equity` the gap `ltm_coupon_unknown` for `per_cap_ltm` (no
  half-year gives the AT1 coupon), and the grid of `latest.latest` takes `kind=` and `raw=` as the base asks.

- [ ] **Step 0: Freeze `latest` of the frozen companies, before any change of code** (finding 10)

`tools/report_baseline.py` compares `accounts`, `metrics`, `graham` and `report-tables`; this task changes the
grid of `latest`. Add it, on the untouched code:

```diff
-        for command in ("accounts", "metrics", "graham", "report-tables"):
-            years = () if command == "graham" else ("--years", "10")
+        for command in ("accounts", "metrics", "latest", "graham", "report-tables"):
+            years = () if command in ("latest", "graham") else ("--years", "10")
```

Name `latest` too in the module docstring, then:

```bash
PYTHONPATH=$PWD/src .venv/bin/python tools/report_baseline.py --write
git diff tests/golden/report_baseline.json | grep '^-[^-]'
```

Expected: the second command prints nothing: the file only gains `latest/...` lines.

```bash
git add tools/report_baseline.py tests/golden/report_baseline.json
git commit -m "test: the frozen reports compare latest too"
```

- [ ] **Step 1: Write the failing tests**

Create `tests/test_bank_analysis.py`:

```python
"""A bank from its stored figures to what ``valor metrics``, ``valor graham`` and the references give."""

from __future__ import annotations

from decimal import Decimal as D

from bank_support import BANK, YEARS, lines
from metric_support import facts_of
from test_bank_report import ACCOUNTS, TODAY, answers, company

from valor.analysis import analyse
from valor.calc import missing
from valor.fx import FxBook
from valor.latest import market_ltm
from valor.metrics.graham import graham
from valor.references import build_references
from valor.report import without_tagged_debt, without_tagged_identity
from valor.store import QuoteRow

QUOTE = QuoteRow("lei:BANK", "2026-12-27T09:00:00", "manual", D("10"), "EUR", "2026-12-23")


def test_graham_does_not_fail_a_bank_for_what_it_is_not_asked():
    _, checked = answers(company())
    verdicts = {c["id"]: c["verdict"] for c in checked["criteria"]}
    assert verdicts["size"] == verdicts["liquidity"] == "not_applicable" and checked["not_applicable"] == 2
    assert checked["of"] == 7


def test_the_market_ratios_of_a_bank_are_its_own():
    analysis, _ = answers(company())
    ratios = analysis["market"]["ratios"]
    assert ratios["per"]["reason"] != "bank_rule" and ratios["price_book"]["reason"] != "bank_rule"
    assert ratios["ev_ebit"]["reason"] == "bank_rule"
    assert {c["reason"] for c in analysis["market"]["ev"].values()} == {"bank_rule"}
    assert analysis["series"]["solidity"]["net_debt"]["2025"]["reason"] == "bank_rule"
    assert analysis["series"]["returns"]["roe"]["2025"].get("reason") != "bank_rule"


def test_what_graham_does_not_ask_of_a_bank_can_be_quoted():
    analysis, checked = answers(company())
    refs = build_references(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"})
    assert {"metric.payout", "graham.not_applicable"} <= set(refs)


def test_the_market_ratios_are_over_the_profit_after_the_coupon_and_the_tangible_book():
    analysis, checked = priced(lines())
    ratios, block = analysis["market"]["ratios"], analysis["bank"]["market"]
    assert ratios["per"]["value"] == block["per"]["value"] is not None
    assert ratios["price_book"]["value"] == block["price_tbv"]["value"] is not None
    assert D(ratios["per"]["value"]).quantize(D("0.01")) == D("8.57")  # 10 x 898.866 M / 1,048,626 k
    asked = next(c for c in checked["criteria"] if c["id"] == "price_book")["figures"]["price_tbv"]
    assert asked["value"] == D(block["price_tbv"]["value"])


def test_the_accounts_of_a_bank_keep_their_tagged_lines():
    accounts, identity = {"fiscal_years": ["2025"]}, {"concept_changes": {"lt_debt": []}}
    assert without_tagged_debt(accounts, BANK, {}) is accounts
    assert without_tagged_identity(identity, BANK) is identity


def test_the_tagged_earnings_per_share_are_ruled_out():
    analysis, _ = answers(company())
    assert analysis["series"]["per_share"]["eps_diluted"]["2025"]["reason"] == "bank_rule"


def priced(chart_lines):
    """The company with a price that its figures per share can meet, through both commands."""
    firm, facts = company(), facts_of(chart_lines, years=YEARS)
    firm.detail["share_count_check"] = "ok"  # without it no figure per share meets a price
    return (analyse(firm, facts, QUOTE, FxBook({}), today=TODAY),
            graham(firm, facts, QUOTE, FxBook({}), today=TODAY))


def test_a_tagged_earnings_per_share_of_1050_reaches_no_figure():
    """Renta 4 tags 1,050.0 where its accounts print 1.050: the tag of a bank is never read."""
    tagged_eps = {**lines(), "eps_diluted": [D("1050")] * len(YEARS)}
    assert priced(tagged_eps) == priced(lines())


def test_graham_reads_the_dividends_a_bank_recorded_not_a_tag():
    _, checked = answers(company())
    paid = next(c for c in checked["criteria"] if c["id"] == "dividends")
    assert paid["series"]["2025"]["value"] == D("516717000")


def test_no_twelve_months_per_of_a_bank_without_the_coupon():
    nothing = {"net_profit_attrib": missing("net_profit_ltm", "no_interim"),
               "fcf_before_split": missing("fcf", "no_interim"), "ebit": missing("ebit", "no_interim")}
    out = market_ltm(company(), None, FxBook({}), TODAY, None, nothing)
    assert out["per_cap_ltm"]["reason"] == "ltm_coupon_unknown"
    assert out["adjusted_ev"]["reason"] == out["ev_with_leases"]["reason"] == "bank_rule"
```

Create `tests/test_bank_report.py`:

```python
"""A company of the bank kind for the tests of what ``valor metrics`` and ``valor graham`` answer."""

from __future__ import annotations

from datetime import date

from bank_support import BANK, YEARS, lines, records, tagged
from metric_support import facts_of
from realestate_support import printed

from valor.analysis import analyse
from valor.fx import FxBook
from valor.metrics.graham import graham
from valor.store import Company

TODAY = date(2026, 12, 27)


def company(entries=None, raw=None):
    kept = records() if entries is None else entries
    detail = {"kind": BANK.as_dict(), "printed_measures": printed(*kept),
              "bank": tagged() if raw is None else raw}
    return Company("lei:BANK", "Banco de prueba", currency="EUR", accounting_standard="ifrs-full",
                   detail=detail)


def answers(firm, chart_lines=None):
    facts = facts_of(chart_lines or lines(), years=YEARS)
    return (analyse(firm, facts, None, FxBook({}), today=TODAY),
            graham(firm, facts, None, FxBook({}), today=TODAY))


ACCOUNTS = {"currency": "EUR", "fiscal_years": YEARS, "lines": []}
```

`tests/test_bank_report.py` starts with its helpers only: its tests come with Task 9.

Modify `tests/test_kinds.py`:

```diff
@@ -40,10 +40,11 @@ PROPERTY = {"plural_es": "empresas inmobiliarias", "plain": False, "tagged_debt"
             "by_pdf": False, "rule_out": kinds.PROPERTY_RULE_OUT,
             "groups": (("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
             "qualifiers": (), "pending_code": None, "takes_perimeter": False, "dividends_from_tag": True,
-            "intangibles_total": False, "bank_tags": False, "capital_names": False}
+            "intangibles_total": False, "bank_tags": False, "capital_names": False,
+            "debt_lines_hidden": True, "valued_on_equity": False}
 FINANCE = {"plain": False, "tagged_debt": False, "all_records": True, "diluted_shares": False,
            "restates": False, "property_signs": False, "interim_from_filings": False, "comparable": False,
-           "has_parts": False, "by_pdf": False, "rule_out": None, "judgement_keys": (),
+           "has_parts": False, "by_pdf": False, "judgement_keys": (), "debt_lines_hidden": False,
            "takes_perimeter": True, "intangibles_total": True, "capital_names": True}
 # the table of the plan, «Where the engine asks for the kind of a company», every field of every row
 TABLE = {
@@ -53,7 +54,8 @@ TABLE = {
         interim_from_filings=True, comparable=True, has_parts=True, by_pdf=True, rule_out=None,
         judgement_keys=(), groups=(("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
         qualifiers=(), pending_code=None, takes_perimeter=False, dividends_from_tag=True,
-        intangibles_total=False, bank_tags=False, capital_names=False),
+        intangibles_total=False, bank_tags=False, capital_names=False, debt_lines_hidden=False,
+        valued_on_equity=False),
     "property_owner": kinds.KindSpec(
         id="property_owner", name_es="patrimonialista", **PROPERTY,
         judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
@@ -65,11 +67,12 @@ TABLE = {
         groups=(("check_result", "resultado"), ("credit", "crédito"),
                 ("capital_funding", "capital y financiación")),
         qualifiers=("perimeter",), pending_code="bank_check_pending", dividends_from_tag=False,
-        bank_tags=True),
+        bank_tags=True, rule_out=kinds.BANK_RULE_OUT, valued_on_equity=True),
     "insurer": kinds.KindSpec(
         id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer", **FINANCE,
         groups=(("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital")),
-        qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, bank_tags=False),
+        qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, bank_tags=False,
+        rule_out=None, valued_on_equity=False),
 }
 
 
```

Modify `tests/test_reasons.py`:

```diff
@@ -472,6 +472,7 @@ FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family who
     'first_year_of_standard': (
         'primer año de una norma contable nueva: no hay saldo de apertura comparable'
     ),
+    'ltm_coupon_unknown': 'no se conoce el cupón de los AT1 de los últimos doce meses',
     'customer_loans_not_answered': (
         'falta anotar los préstamos a clientes de ese cierre, netos y sin bonos'
     ),
```

In `tests/test_chart_closure.py`, add `"kinds.py"` to `SUPPORTERS`, keeping what the tuple already holds:
`BANK_RULE_OUT` names the line `eps_diluted`, to rule it out, and nothing else reads it there. Without it
`test_the_role_of_each_line_matches_who_reads_it` fails once Step 3 is in.

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_analysis.py`

Expected: FAIL: Graham still asks a bank for its size and its current ratio (`'unknown' == 'not_applicable'`),
`KeyError: 'bank'` where the block is missing.

- [ ] **Step 3: The table of the kind**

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
 
 
+# banks design, F: lending and taking deposits are the operating cash flow, deposits are raw material and
+# interest is the cost of sales. ``roe``, the revenue growth and the goodwill ratios still say something.
+BANK_RULE_OUT = RuleOut(frozenset({
+    "roce", "roic", "roic_with_leases", "gross_margin", "ebit_margin", "net_margin",
+    "net_profit_attrib_margin",
+    "capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases", "fcf_before_split",
+    "fcf_simple", "fcf_simple_before_leases", "wc_change", "fcf_simple_ex_wc", "fcf_minus_sbc",
+    "cash_conversion", "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
+    "fcf_normalised_total_capex_before_leases", "accruals", "capex_revenue", "sbc_revenue",
+    "financial_debt", "liquid", "net_debt", "net_debt_with_noncurrent_securities", "leases",
+    "net_debt_ebit", "net_debt_leases_ebit", "ebit_without_leases", "net_debt_ebit_ex_leases",
+    "net_debt_own_cash", "net_debt_own_cash_ebit", "interest_cover", "interest_cover_paid",
+    "current_ratio", "client_float",
+    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10", "fcf_normalised_yoy", "fcf_normalised_cagr3",
+    "fcf_normalised_cagr5", "fcf_normalised_cagr10", "fcf_yield_ltm", "ev_ebit",
+    # over the tagged earnings per share, which a bank's filing may give in another unit and which holds
+    # the coupon of the AT1
+    "eps_diluted", "eps_diluted_yoy", "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10",
+    "payout", "dps_over_eps"}),
+    reason="bank_rule", ratios=("ev_ebit",), evs=True)
+
+
 @dataclass(frozen=True)
 class KindSpec:
     """One kind, question by question. A field left at its default is what a company with measures of its own
@@ -90,6 +113,10 @@ class KindSpec:
     dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing
     intangibles_total: bool = False  # the fetch keeps the tagged total of its intangibles
     bank_tags: bool = False  # the fetch keeps the tagged figures of a bank in ``detail["bank"]``
+    debt_lines_hidden: bool = False  # the report does not print its tagged debt lines: they may hold a part
+    # valued on its equity: PER on the owners' profit after the coupon over the shares at the close, the
+    # tangible book, and no size, current ratio or long-term debt in Graham
+    valued_on_equity: bool = False
 
 
 SPECS: dict[str, KindSpec] = {s.id: s for s in (
@@ -97,13 +124,15 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              comparable=True, has_parts=True, by_pdf=True),
     KindSpec(PROPERTY_OWNER, "patrimonialista", "empresas inmobiliarias", block="real_estate",
              diluted_shares=True, restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
+             debt_lines_hidden=True,
              judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
     KindSpec(DEVELOPER, "promotora", "empresas inmobiliarias", block="real_estate", diluted_shares=True,
-             restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
+             restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT, debt_lines_hidden=True,
              judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
     KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
              pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
-             intangibles_total=True, bank_tags=True, capital_names=True),
+             intangibles_total=True, bank_tags=True, capital_names=True, rule_out=BANK_RULE_OUT,
+             valued_on_equity=True),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
              pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True,
              capital_names=True),
```

- [ ] **Step 4: The analysis, Graham and the references**

In `analysis.py` the `if` of `real_estate` stays as it is, with its `ffo.epra_warnings` inside: the bank's
block is a branch of its own (finding 1 of the plan's review).

Modify `src/valor/analysis.py`:

```diff
@@ -17,7 +17,18 @@ from valor import discontinued
 from valor.breaks import report_years
 from valor.calc import Grid, Val, missing
 from valor.fx import FxBook
-from valor.metrics import blocks, capex, contrast, equity, ffo, growth, ratios, real_estate, returns
+from valor.metrics import (
+    bank,
+    blocks,
+    capex,
+    contrast,
+    equity,
+    ffo,
+    growth,
+    ratios,
+    real_estate,
+    returns,
+)
 from valor.metrics import market as mk
 from valor.metrics import normalised as figures
 from valor.metrics.windows import WINDOW_MIN, mean_meaningful, normalised
@@ -303,7 +314,8 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
             "falling_revenue_years": _d(growth.falling_years(
                 g, stored, growth.revenue, "falling_revenue_years")),
             "falling_eps_years": _d(growth.falling_years(
-                g, stored, growth.eps_diluted, "falling_eps_years"))},
+                g, stored, equity.eps_after_coupon if g.spec.valued_on_equity else growth.eps_diluted,
+                "falling_eps_years"))},
         "stability": {
             "revenue_growth": {k: _d(v) for k, v in growth.stability("revenue_growth", [
                 (y, growth.yoy(g, y, growth.revenue, "revenue")) for y in stored]).items()},
@@ -337,6 +349,11 @@ def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxB
     if g.spec.block == "real_estate":
         out["real_estate"] = real_estate.block(g, shown, m)
         out["warnings"] += ffo.epra_warnings(out["real_estate"])
+    if g.spec.valued_on_equity:  # after the rule: these two are the ones such a company is priced on
+        out["market"]["ratios"]["per"] = _d(equity.per(g, last, m))
+        out["market"]["ratios"]["price_book"] = _d(equity.price_tbv(g, last, m))
+    if build := {"bank": bank.block}.get(g.spec.block):
+        out[g.spec.block] = build(g, shown, m)
     printed = (company.detail or {}).get("printed_measures") or {}
     if recorded := real_estate.recorded_figures(g, printed, shown):
         out["recorded"] = recorded
```

Modify `src/valor/metrics/equity.py`:

```diff
@@ -158,6 +158,15 @@ def per(g: Grid, y: int, m: mk.Market) -> Val:
     return mk.judged_by_official_count(value, m)
 
 
+def eps_after_coupon(g: Grid, y: int) -> Val:
+    """The earnings per share a kind valued on its equity is judged on: not the tagged one."""
+    return calc(f"eps_after_coupon@{y}", lambda profit, shares: div(profit, shares, "shares_outstanding"),
+                owners_profit_after_coupon(g, y), _shares(g, y))
+
+
+eps_after_coupon.lines = ("eps_diluted",)  # read by ``growth.falling_years``: what a restated basis moves
+
+
 def dividends(g: Grid, y: int) -> Val:
     """The cash dividends to the owners' shares: the record, or for an insurer without one the tag."""
     if g.recorded("dividends_paid", y) is None and g.spec.dividends_from_tag:
```

Modify `src/valor/metrics/real_estate.py`:

```diff
@@ -453,7 +453,7 @@ def recorded_figures(g: Grid, printed: Mapping[str, Mapping[str, Any]],
     found: dict[str, dict[str, Any]] = {}
     for y in shown:
         for measure, entry in printed.get(str(y), {}).items():
-            if g.spec.all_records or measure in blocks.GENERAL_MEASURES:
+            if (g.spec.all_records or measure in blocks.GENERAL_MEASURES) and g.recorded(measure, y):
                 cell = blocks.recorded(g, measure, y, "")
                 left_out = blocks.unqualified(g, entry)
                 if "at_most" in entry and not left_out:  # only bounded: no reader may print or quote a zero
@@ -486,6 +486,8 @@ def rule_out(out: dict[str, Any], table: RuleOut = PROPERTY_RULE_OUT) -> None:
     for block_ in (market, own) if own else (market,):
         for ratio in table.ratios:
             _ruled(block_["ratios"], ratio, table.reason)
+        for key in block_["ev"] if table.evs else ():
+            _ruled(block_["ev"], key, table.reason)
         for key in block_["yields"]:
             kept = table.yields_kept is not None and key.startswith(table.yields_kept) and not (
                 table.yields_ruled is not None and key.startswith(table.yields_ruled))
@@ -494,6 +496,8 @@ def rule_out(out: dict[str, Any], table: RuleOut = PROPERTY_RULE_OUT) -> None:
     for cells in groups:
         for key in cells:
             _ruled(cells, key, table.reason)
+    if table.evs:
+        out.pop("unread_financial_assets", None)
     out["fcf_contrast"] = None
 
 
```

Modify `src/valor/metrics/graham.py`:

```diff
@@ -35,6 +35,7 @@ from valor.realestate import kind_in
 from valor.store import Company, QuoteRow
 
 PASS, FAIL, UNKNOWN, COVERED = "pass", "fail", "unknown", "covered"
+NOT_APPLICABLE = "not_applicable"  # a criterion the rule of the kind does not ask
 MIN_REVENUE_EUR = Decimal(2000)  # millions of euros
 EARNINGS_YEARS = 10
 DIVIDEND_YEARS = 20
@@ -71,6 +72,8 @@ def _holds(val: Val, test: Callable[[Decimal], bool]) -> bool | None:
 
 def size(g: Grid, last: int, company: Company, fx: FxBook, minimum: Decimal) -> dict[str, Any]:
     label = f"Tamaño: ventas de al menos {format(minimum, 'f')} millones de euros"
+    if g.spec.valued_on_equity:
+        return _criterion("size", label, NOT_APPLICABLE, "bank_rule", years=[last])
     revenue = eur.flow_eur(g, last, g.v("revenue", last), company.currency, fx)
     if revenue.value is None:
         return _criterion("size", label, UNKNOWN, revenue.reason, years=[last],
@@ -97,7 +100,13 @@ def _long_term_debt(g: Grid, y: int) -> Val:
     return _judged(g.opt("lt_debt", y))
 
 
+LIQUIDITY_LABEL = ("Liquidez: ratio corriente de al menos 2 y deuda a largo plazo no superior al activo "
+                   "corriente neto")
+
+
 def liquidity(g: Grid, last: int) -> dict[str, Any]:
+    if g.spec.valued_on_equity:  # never «no cumple»: a bank's balance sheet has no current part
+        return _criterion("liquidity", LIQUIDITY_LABEL, NOT_APPLICABLE, "bank_rule", years=[last])
     ratio = current_ratio(g, last)
     debt = _long_term_debt(g, last)
     net_current = calc(f"net_current_assets@{last}", lambda assets, debts: assets - debts,
@@ -108,8 +117,7 @@ def liquidity(g: Grid, last: int) -> dict[str, Any]:
             None if debt.value is None or net_current.value is None
             else debt.value <= net_current.value)}
     verdict, why = _all_hold(checks)
-    return _criterion("liquidity", "Liquidez: ratio corriente de al menos 2 y deuda a largo plazo "
-                      "no superior al activo corriente neto", verdict, why, years=[last],
+    return _criterion("liquidity", LIQUIDITY_LABEL, verdict, why, years=[last],
                       figures={"current_ratio": ratio, "long_term_debt": debt,
                                "net_current_assets": net_current}, checks=checks)
 
@@ -149,15 +157,22 @@ def every_year(id_: str, label: str, g: Grid, last: int, need: int,
 
 
 def _dividends(g: Grid, y: int) -> Val:
+    if g.spec.valued_on_equity:  # read on the page, or a gap (banks design, B)
+        return equity.dividends(g, y)
     return calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.v("dividends_paid", y))
 
 
+def _eps(g: Grid, y: int) -> Val:
+    """The tagged diluted EPS; a kind valued on its equity has its own, over the owners' profit."""
+    return equity.eps_after_coupon(g, y) if g.spec.valued_on_equity else g.v("eps_diluted", y)
+
+
 def _sum3(name: str, g: Grid, last: int) -> Val:
     """The EPS of three consecutive fiscal years added up (the average is this over 3)."""
     if reason := g.crossed(last - 2, last, ("eps_diluted",)):
         return missing(name, reason)
     return calc(name, lambda a, b, c: a + b + c,
-                *(g.v("eps_diluted", y) for y in (last - 2, last - 1, last)))
+                *(_eps(g, y) for y in (last - 2, last - 1, last)))
 
 
 def _average(total: Val, name: str) -> Val:
@@ -209,8 +224,10 @@ def per(per3: Val, last: int) -> dict[str, Any]:
 
 def price_book(g: Grid, last: int, m: mk.Market, per3: Val) -> dict[str, Any]:
     label = "Precio / valor contable no superior a 1,5, o PER x P/VC no superior a 22,5"
-    pb = mk.price_book(g, last, m)
-    figures = {"price_book": pb, "per3": per3}
+    if g.spec.valued_on_equity:
+        label = "Precio / valor contable tangible no superior a 1,5, o PER x P/VC no superior a 22,5"
+    pb = equity.price_tbv(g, last, m) if g.spec.valued_on_equity else mk.price_book(g, last, m)
+    figures = {"price_tbv" if g.spec.valued_on_equity else "price_book": pb, "per3": per3}
     if pb.value is not None and pb.value <= PB_MAX:
         return _criterion("price_book", label, PASS, years=[last], figures=figures)
     if pb.value is None:
@@ -250,11 +267,14 @@ def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBo
     count[COVERED] = sum(c["figures"].get("holds_in_available_years") is True for c in criteria)
     count[UNKNOWN] -= count[COVERED]
     lag = (company.detail or {}).get("xbrl_lag")
+    if ruled := sum(c["verdict"] == NOT_APPLICABLE for c in criteria):  # only a kind with a rule has it
+        count[NOT_APPLICABLE] = ruled
     return {"company": company.name, "ticker": company.ticker, "currency": company.currency,
             "last_fiscal_year": last, "period_end": g.period_end(last),
             "minimum_revenue_eur_millions": format(min_revenue_eur, "f"),
             "price": m.price.as_dict(), "criteria": criteria,
             "passed": count[PASS], "covered": count[COVERED], "failed": count[FAIL],
             "unknown": count[UNKNOWN], "of": len(criteria), "xbrl_lag": lag,
+            **({NOT_APPLICABLE: count[NOT_APPLICABLE]} if NOT_APPLICABLE in count else {}),
             "warnings": ([f"data from the latest filing are missing: the {lag['form']} filed on "
                           f"{lag['filed']} is not in the XBRL facts yet"] if lag else [])}
```

Modify `src/valor/references.py`:

```diff
@@ -225,7 +225,8 @@ def build_references(analysis: dict[str, Any], accounts: dict[str, Any], graham:
             key, label, kind, unit = PARTS_FIGURES[name]
             refs[f"parts.{name}"] = _entry(label, kind, unit, analysis["currency"],
                                            {CURRENT: parts_block["rows"][key]}, series=False)
-    for key in ("passed", "covered", "failed", "unknown", "of"):
+    for key in ("passed", "covered", "failed", "unknown", "of",
+                *(["not_applicable"] if "not_applicable" in graham else [])):
         refs[f"graham.{key}"] = _entry(f"Graham: {key}", "int", "", currency,
                                        {CURRENT: _count(graham[key])}, series=False)
     if latest.get("available"):
```

Modify `src/valor/reasons.py`:

```diff
@@ -381,6 +381,9 @@ FAMILIES: tuple[Family, ...] = (
          "importe"),
     _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
     # ---- a bank (metrics/bank.py): a figure that is not there is a gap, and two that disagree are none
+    _gap("bank_rule", "no se muestra, por regla, en un banco: no es falta de datos"),
+    _gap("ltm_coupon_unknown", "no se conoce el cupón de los AT1 de los últimos doce meses",
+         "no se conoce el cupón"),
     _gap("customer_loans_not_answered",
          "falta anotar los préstamos a clientes de ese cierre, netos y sin bonos",
          "faltan los préstamos anotados"),
@@ -591,6 +594,7 @@ DERIVED_NAMES_ES = {
     "owners_equity": "Patrimonio de los propietarios", "tangible_equity": "Patrimonio tangible",
     "tbv_per_share": "Valor contable tangible por acción", "price_tbv": "Precio / valor contable tangible",
     "owners_profit_after_coupon": "Beneficio de la dominante menos el cupón",
+    "eps_after_coupon": "BPA con el beneficio del accionista",
     "shares_outstanding": "Acciones en circulación",
     "asset_leverage": "Activos / patrimonio tangible", "bad_loans": "Dudosos",
     "bond_gap": "Ganancia (+) o pérdida (−) latente en bonos / CET1", "cet1_capital": "Capital CET1",
```

Modify `src/valor/report.py`:

```diff
@@ -1422,7 +1422,7 @@ def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
     """The accounts of a property owner or a mixed company without the tagged lines of its debt, and with
     the note that the balance sheet carries in their place: the recorded total of each year
     (``detail.printed_measures``). A general company's come back as they are."""
-    if kind_spec(kind.kind).tagged_debt:
+    if not kind_spec(kind.kind).debt_lines_hidden:
         return accounts
     copied, lacking = [], []
     for year in sorted(accounts["fiscal_years"], key=int, reverse=True):
@@ -1445,7 +1445,7 @@ def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
 def without_tagged_identity(identity: dict[str, Any], kind: Kind) -> dict[str, Any]:
     """The Ficha of those companies without what it says of the debt lines: their concepts by year and the
     other measures of them, which carry figures."""
-    if kind_spec(kind.kind).tagged_debt:
+    if not kind_spec(kind.kind).debt_lines_hidden:
         return identity
     return {**identity, **{key: {line: v for line, v in identity[key].items() if line not in TAGGED_DEBT}
                            for key in ("concept_changes", "also_reported") if key in identity}}
```

- [ ] **Step 4b: The twelve months**

Modify `src/valor/latest.py`:

```diff
@@ -30,7 +30,7 @@ from valor.debtsigns import (
 from valor.fx import FxBook
 from valor.integrity import check_integrity
 from valor.kinds import spec as kind_spec
-from valor.metrics import blocks, ratios
+from valor.metrics import blocks, equity, ratios
 from valor.metrics import market as mk
 from valor.metrics.blocks import DEBT_LINES
 from valor.metrics.capex import CAPEX_DOUBLE_COUNT, double_counts
@@ -484,16 +484,22 @@ def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date
             raise NotMeaningful("denominator<=0:adjusted_ev")
         return div(value, ebit, "ebit_ltm")
 
+    # a kind valued on its equity is priced over the profit after the AT1 coupon, which no half-year gives
+    coupon_unknown = kind_spec(kind_in(company).kind).valued_on_equity
     out = {
         "market_cap": m.cap,
-        "per_cap_ltm": calc("per_cap_ltm", lambda cap, profit: div(cap, profit, "net_profit_ltm"),
-                            m.cap, ltm["net_profit_attrib"]),
+        "per_cap_ltm": (missing("per_cap_ltm", "ltm_coupon_unknown") if coupon_unknown else
+                        calc("per_cap_ltm", lambda cap, profit: div(cap, profit, "net_profit_ltm"),
+                             m.cap, ltm["net_profit_attrib"])),
         "adjusted_ev": ev,
         "ev_ebit_ltm": (missing("ev_ebit_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                         _with_detail(calc("ev_ebit_ltm", multiple, ev, ltm["ebit"]), ev)),
         "ev_with_leases": ev_leases,
         "fcf_yield_ltm": (missing("fcf_yield_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                           mk.fcf_yield("fcf_yield_ltm", ltm["fcf_before_split"], ev_leases))}
+    if ruled and ruled.evs:
+        for name in ("adjusted_ev", "ev_with_leases"):
+            out[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL)
     price = {"price": m.price.as_dict()} if m.price.value is not None else {}  # with its age
     return _relabel({"per_share_guard": m.guard, "shares": m.shares.as_dict(), **price,
                      **{k: v.as_dict() for k, v in out.items()}})
@@ -516,7 +522,8 @@ def _warnings(company: Company, market: dict[str, Any] | None) -> list[str]:
 
 def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: QuoteRow | None,
            fx: FxBook, chart: Chart, mapping: Mapping, *, today: date) -> dict[str, Any]:
-    g = Grid(annual, (company.detail or {}).get("basis_events", ()), chart)
+    g = Grid(annual, (company.detail or {}).get("basis_events", ()), chart, kind=kind_in(company),
+             raw=equity.grid_raw(company.detail))
     if not g.years:
         raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
     head: dict[str, Any] = {"company": company.name, "currency": company.currency}
```

- [ ] **Step 5: Run the tests and ruff**

Run: `$T tests/test_bank_analysis.py tests/test_reasons.py tests/test_latest.py tests/test_graham.py tests/test_real_estate_metrics.py tests/test_kinds.py tests/test_report_baseline.py tests/test_references.py tests/test_report.py tests/test_analysis.py tests/test_chart_closure.py && .venv/bin/ruff check src tests`

Expected: PASS, the baseline of the non-banks included, `latest` and all.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-8"
file = "src/valor/kinds.py"
old = '"eps_diluted", "eps_diluted_yoy", "eps_diluted_cagr3"'
new = '"eps_diluted_yoy", "eps_diluted_cagr3"'
tests = ["tests/test_bank_analysis.py"]
note = 'the tagged EPS is ruled out'

[[mutation]]
task = "bank-8"
file = "src/valor/kinds.py"
old = 'reason="bank_rule", ratios=("ev_ebit",), evs=True)'
new = 'reason="bank_rule", ratios=("ev_ebit",), evs=False)'
tests = ["tests/test_bank_analysis.py"]
note = 'no enterprise value for a bank'

[[mutation]]
task = "bank-8"
file = "src/valor/analysis.py"
old = 'out["market"]["ratios"]["per"] = _d(equity.per(g, last, m))'
new = 'pass'
tests = ["tests/test_bank_analysis.py"]
note = 'PER after the AT1 coupon'

[[mutation]]
task = "bank-8"
file = "src/valor/analysis.py"
old = 'out["market"]["ratios"]["price_book"] = _d(equity.price_tbv(g, last, m))'
new = 'pass'
tests = ["tests/test_bank_analysis.py"]
note = 'price to tangible book'

[[mutation]]
task = "bank-8"
file = "src/valor/latest.py"
old = 'coupon_unknown = kind_spec(kind_in(company).kind).valued_on_equity'
new = 'coupon_unknown = False'
tests = ["tests/test_bank_analysis.py"]
note = 'no PER on twelve months without the coupon'

[[mutation]]
task = "bank-8"
file = "src/valor/metrics/graham.py"
old = 'return _criterion("size", label, NOT_APPLICABLE, "bank_rule", years=[last])'
new = 'pass'
tests = ["tests/test_bank_analysis.py"]
note = 'size is not asked of a bank'

[[mutation]]
task = "bank-8"
file = "src/valor/metrics/graham.py"
old = 'return _criterion("liquidity", LIQUIDITY_LABEL, NOT_APPLICABLE, "bank_rule", years=[last])'
new = 'pass'
tests = ["tests/test_bank_analysis.py"]
note = 'liquidity is never failed by a bank'

[[mutation]]
task = "bank-8"
file = "src/valor/metrics/graham.py"
old = 'return equity.dividends(g, y)'
new = 'pass'
tests = ["tests/test_bank_analysis.py"]
note = 'dividends from the record'

[[mutation]]
task = "bank-8"
file = "src/valor/latest.py"
old = 'if ruled and ruled.evs:'
new = 'if False:'
tests = ["tests/test_bank_analysis.py"]
note = 'no enterprise value of the twelve months for a bank'

[[mutation]]
task = "bank-8"
file = "src/valor/analysis.py"
old = 'equity.eps_after_coupon if g.spec.valued_on_equity else growth.eps_diluted,'
new = 'growth.eps_diluted,'
tests = ["tests/test_bank_analysis.py"]
note = 'the years of falling earnings do not read the tag'

[[mutation]]
task = "bank-8"
file = "src/valor/metrics/graham.py"
old = 'return equity.eps_after_coupon(g, y) if g.spec.valued_on_equity else g.v("eps_diluted", y)'
new = 'return g.v("eps_diluted", y)'
tests = ["tests/test_bank_analysis.py"]
note = 'Graham does not read the tagged EPS of a bank'

[[mutation]]
task = "bank-8"
file = "src/valor/metrics/graham.py"
old = 'pb = equity.price_tbv(g, last, m) if g.spec.valued_on_equity else mk.price_book(g, last, m)'
new = 'pb = mk.price_book(g, last, m)'
tests = ["tests/test_bank_analysis.py"]
note = 'Graham asks the tangible book'

[[mutation]]
task = "bank-8"
file = "src/valor/report.py"
old = '''if not kind_spec(kind.kind).debt_lines_hidden:
        return accounts'''
new = '''if kind_spec(kind.kind).tagged_debt:
        return accounts'''
tests = ["tests/test_bank_analysis.py"]
note = 'a bank keeps its tagged debt lines'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-8`

Expected: 13 of 13 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src tests tools/mutations.toml
git commit -m "feat: a bank is priced on its equity, and what means nothing for it is ruled out"
```

## Task 9: The first page, the table and the sentences of the report

Thirteen rows that are all there whatever is missing (spec, E), the table «El banco, año a año», and the fixed
sentences, each printed if and only if it is true. A sentence that compares two years is not printed across a
merger or a change of standard.

**Where to start.** On the commit of Task 8, over the block as `claude/banks-task-4` leaves it (`4ecbb33`):
`sentences` gives `held_over_limit` (None when unknown) and no `held_for_sale`; the notes `bank_ratio_unchecked`,
`bank_coverage_computed`, `bank_base_changed` and `bank_rules_changed` come on the cells of the series.

**The same house as the insurers** (their Task 10). The rows are `keyfigures.Choice` with its lowercase `short`,
and the count of what does not apply is written in `report.graham_table` with their words.

**Files:**
- Modify: `src/valor/keyfigures.py`
- Modify: `src/valor/report.py`
- Test (modify): `tests/test_bank_report.py`
- Test (modify): `tests/test_kinds.py`
- Test (modify): `tests/test_printed.py`
- Test (modify): `tests/test_report.py`
- Modify: `tools/mutations.toml` (rows `bank-9`)

**Interfaces:**
- Consumes: the block of Task 4 as `analysis["bank"]`, `keyfigures.FIRST_PAGES`, `keyfigures.Choice`,
  `analysis["recorded"]`, `report.METRIC_GROUPS`, `report.TABLE_ORDER`.
- Produces: `keyfigures.bank_rows(analysis, money, ratio, shares) -> list[Choice]`, `Choice.then`;
  `report.BANK_ROWS` (table `metrics_bank`, reference ids `metric.bank_<name>`), `report.BANK_NOTES`,
  `report.BANK_COVERAGE_PUBLISHED` / `_OURS` / `_BOTH`, `report._bank_sentences`, `report.BANK_RULED_WHY`,
  `report.BANK_YEAR_END_SHARES` (always printed: the shares are those of the year end, not the average;
  spec, D).
- A long table comes in parts, `metrics_bank_1` and `metrics_bank_2`: whoever reads it takes the names that
  start with `metrics_bank`.

**Decisions taken here**, each with its reason:
- The row of the bonds is «Ganancia (+) o pérdida (−) latente en bonos / CET1», the words `reasons.py` already
  has for the figure: a row called «Pérdida» with a positive number reads backwards (finding 5).
- «El ROTE incluye un beneficio / una pérdida de N de negocios vendidos o en venta»: the sentence of the spec
  with the sign in words. In the sentence of a business held for sale the amount keeps its sign.
- The sentence of the hedges also asks that there was a latent loss the year before: «que baje la pérdida
  latente» is false over two years of gains.
- The notes of a bank's figures are footnoted by `report.figure` itself (`BANK_NOTES`), so the first page and
  the table of the years say the same.
- The row of the coverage says whose the figure is: the bank's, ours, or the bank's except where a note says
  otherwise.

- [ ] **Step 1: Write the failing tests**

`tests/test_report.py` pins every table by id, label and kind: without these changes 22 of its tests fail once
`metrics_bank` exists.

Modify `tests/test_bank_report.py`:

```diff
@@ -1,16 +1,21 @@
-"""A company of the bank kind for the tests of what ``valor metrics`` and ``valor graham`` answer."""
+"""A bank from its stored figures to the tables of the report: the first page, the series, what is not shown
+by rule, the fixed sentences and Graham."""
 
 from __future__ import annotations
 
 from datetime import date
 
-from bank_support import BANK, YEARS, lines, records, tagged
+import pytest
+from bank_support import BANK, YEARS, lines, qualifiers_of, record, records, tagged
 from metric_support import facts_of
 from realestate_support import printed
 
+from valor import report
 from valor.analysis import analyse
+from valor.banktags import HELD_FOR_SALE, TAGS
 from valor.fx import FxBook
 from valor.metrics.graham import graham
+from valor.references import build_references
 from valor.store import Company
 
 TODAY = date(2026, 12, 27)
@@ -24,10 +29,180 @@ def company(entries=None, raw=None):
                    detail=detail)
 
 
-def answers(firm, chart_lines=None):
-    facts = facts_of(chart_lines or lines(), years=YEARS)
+def answers(firm, chart_lines=None, years=YEARS):
+    facts = facts_of(chart_lines or lines(), years=years)
     return (analyse(firm, facts, None, FxBook({}), today=TODAY),
             graham(firm, facts, None, FxBook({}), today=TODAY))
 
 
 ACCOUNTS = {"currency": "EUR", "fiscal_years": YEARS, "lines": []}
+
+
+def tables(firm, **series):
+    analysis, checked = answers(firm, **series)
+    return report.report_tables(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"}, None)
+
+
+def yearly(block):
+    """The table «El banco, año a año», whole: a long table comes in parts."""
+    return "\n".join(text for name, text in sorted(block.items()) if name.startswith("metrics_bank"))
+
+
+def rows(block):
+    return [line.split(" | ")[0].strip("| ") for line in block.splitlines()
+            if line.startswith("| ") and not line.startswith("| Cifra |")]
+
+
+def test_the_first_page_has_its_thirteen_rows_whatever_is_missing():
+    full = tables(company())["summary_figures"]
+    empty = tables(company(entries=[], raw={}))["summary_figures"]
+    assert len(rows(full)) == 13 == len(rows(empty)), (full, empty)
+    assert rows(full)[0].startswith("Precio / valor contable tangible")
+    assert rows(full)[-1] == "Pagado en el año / beneficio"
+    assert report.BANK_YEAR_END_SHARES in full and report.BANK_YEAR_END_SHARES in empty
+
+
+def test_what_a_bank_is_not_shown_is_named_and_says_it_is_a_bank():
+    everything = "\n".join(tables(company()).values())
+    assert "en un banco:" in everything and "inmobiliaria" not in everything
+    assert report.BANK_RULED_WHY in everything
+
+
+def test_the_graham_table_says_what_does_not_apply():
+    _, checked = answers(company())
+    assert "no aplicables 2" in report.graham_table(checked)
+
+
+@pytest.mark.parametrize("sentence, entries, said", [
+    (report.BANK_TRANSITIONAL, "transitional", True), (report.BANK_TRANSITIONAL, "full", False),
+    (report.BANK_CLOSING_LCR, "closing", True), (report.BANK_CLOSING_LCR, "twelve_months", False)])
+def test_a_fixed_sentence_is_printed_if_and_only_if_it_is_true(sentence, entries, said):
+    capital = {"cet1_ratio_printed": {"percent": "12.72"}, "cet1_capital": {"thousands": 5_000_000},
+               "risk_weighted_assets": {"thousands": 39_000_000}}
+    measures = capital if entries in ("transitional", "full") else {"lcr": {"percent": "181.2"}}
+    key = "rules" if measures is capital else "average"
+    kept = records(without={(measure, 2025) for measure in measures})
+    new = [record(measure, 2025, **figure, **{**qualifiers_of(measure, 2025), key: entries})
+           for measure, figure in measures.items()]
+    block = tables(company(entries=[*kept, *new]))
+    assert (sentence in block["summary_figures"]) is said
+
+
+def test_the_printed_rote_is_told_only_when_it_differs():
+    near = tables(company(entries=[*records(), record("rote_printed", 2025, percent="18.1")]))
+    far = tables(company(entries=[*records(), record("rote_printed", 2025, percent="19.6")]))
+    assert "El banco publica un ROTE" not in near["summary_figures"]
+    assert "El banco publica un ROTE del 19,6 %" in far["summary_figures"]
+
+
+def test_the_held_for_sale_sentence_follows_the_one_per_cent():
+    over = tagged()
+    over["2025"][HELD_FOR_SALE] = "2000000000000"
+    assert "negocio en venta" in tables(company(raw=over))["summary_figures"]
+    assert "negocio en venta" not in tables(company())["summary_figures"]
+
+
+def test_the_cycle_sentence_goes_with_a_series_that_starts_after_2015():
+    assert report.BANK_NO_CYCLE in tables(company())["summary_figures"]
+
+
+def test_no_sentence_compares_two_years_across_a_merger():
+    hedged = company(entries=[*records(), record("bond_hedges", 2025, thousands=100_000)])
+    plain = tables(hedged)["summary_figures"]
+    assert "Sin tasas ni aportaciones" in plain and "coberturas" in plain
+    hedged.detail["basis_events"] = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True,
+                                      "every_total": True, "evidence": "basis reading 1"}]
+    merged = tables(hedged)["summary_figures"]
+    assert "Sin tasas ni aportaciones" not in merged and "coberturas" not in merged
+
+
+def test_a_solo_record_is_listed_as_a_gap_and_not_read():
+    solo = [e for e in records() if e["measure"] != "customer_loans"]
+    solo.append(record("customer_loans", 2025, thousands=1, group=False))
+    analysis, _ = answers(company(entries=solo))
+    assert analysis["recorded"]["customer_loans"]["2025"]["value"] is None
+    assert analysis["bank"]["series"]["cost_of_risk"]["2025"]["value"] is None
+
+
+def test_the_figures_of_a_bank_are_quoted_apart_from_the_general_ones():
+    analysis, checked = answers(company())
+    refs = build_references(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"})
+    assert {"metric.bank_rote", "metric.bank_payout", "metric.payout"} <= set(refs)
+
+
+def row_of(block, label):
+    return next(line for line in block.splitlines() if line.startswith(f"| {label}"))
+
+
+def test_no_efficiency_sentence_when_the_levies_change_nothing():
+    kept = records(without=("regulatory_charges",))
+    none = [record("regulatory_charges", year, absent=True) for year in (2024, 2025)]
+    assert "Sin tasas ni aportaciones" not in tables(company(entries=[*kept, *none]))["summary_figures"]
+
+
+def test_hedges_are_not_mentioned_when_the_latent_loss_grew():
+    kept = records(without={("bonds_fair_value", 2025)})
+    entries = [*kept, record("bonds_fair_value", 2025, thousands=14_000_000),
+               record("bond_hedges", 2025, thousands=100_000)]
+    assert "coberturas" not in tables(company(entries=entries))["summary_figures"]
+
+
+def test_hedges_are_not_mentioned_when_there_was_no_latent_loss():
+    kept = records(without={("bonds_fair_value", 2024), ("bonds_fair_value", 2025)})
+    gains = [record("bonds_fair_value", 2024, thousands=15_000_000),  # both years above the book value
+             record("bonds_fair_value", 2025, thousands=16_000_000)]
+    entries = [*kept, *gains, record("bond_hedges", 2025, thousands=100_000)]
+    assert "coberturas" not in tables(company(entries=entries))["summary_figures"]
+
+
+@pytest.mark.parametrize(("tag", "said"), [
+    ("12000000", "un beneficio de 12,0 M EUR"), ("-12000000", "una pérdida de 12,0 M EUR")])
+def test_what_was_sold_is_told_as_a_profit_or_a_loss(tag, said):
+    raw = tagged()
+    raw["2025"][TAGS["discontinued"][0]] = tag
+    assert f"El ROTE incluye {said} de negocios" in tables(company(raw=raw))["summary_figures"]
+
+
+def test_a_business_held_for_sale_keeps_the_sign_of_its_result():
+    raw = tagged()
+    raw["2025"] |= {HELD_FOR_SALE: "2000000000000", TAGS["discontinued"][0]: "-12000000"}
+    assert "negocio en venta (-12,0 M EUR)" in tables(company(raw=raw))["summary_figures"]
+
+
+def test_the_bond_row_says_which_sign_is_a_loss():
+    everything = tables(company())
+    for block in (everything["summary_figures"], yearly(everything)):
+        assert "Ganancia (+) o pérdida (−) latente en bonos / CET1" in block
+
+
+def test_the_table_of_the_years_keeps_the_notes_of_the_figures():
+    assert "al menos: hay un cargo sin importe" in yearly(tables(company()))
+
+
+@pytest.mark.parametrize(("years", "said"), [
+    ((), "BANK_COVERAGE_OURS"), ((2024, 2025), "BANK_COVERAGE_PUBLISHED"), ((2025,), "BANK_COVERAGE_BOTH")])
+def test_the_coverage_row_says_whose_the_figure_is(years, said):
+    agreeing = {2024: "68.8", 2025: "67.9"}  # what the two amounts give
+    printed = [record("coverage_printed", y, percent=agreeing[y], **qualifiers_of("coverage_printed", y))
+               for y in years]
+    block = yearly(tables(company(entries=[*records(), *printed])))
+    labels = [label for label in rows(block) if label.startswith("Cobertura")]
+    assert labels == [getattr(report, said)]
+
+
+def test_no_cycle_sentence_when_the_series_starts_before_2015():
+    longer = {name: [values[0], *values] for name, values in lines().items()}
+    block = tables(company(), chart_lines=longer, years=[2012, *YEARS])
+    assert report.BANK_NO_CYCLE not in block["summary_figures"]
+
+
+def test_the_first_page_says_at_least_and_names_the_worst_year():
+    first = tables(company())["summary_figures"]
+    assert "al menos: hay un cargo sin importe" in first  # the footnote of the efficiency row
+    assert "peor año de la serie: 0,47 %" in row_of(first, "Coste del riesgo")
+
+
+def test_the_mark_of_a_document_is_printed_with_the_figure():
+    entry = {**record("gross_income", 2025, thousands=3_046_869), "marks": ["register_page"]}
+    everything = "\n".join(tables(company(entries=[*records(), entry])).values())
+    assert "impreso por nosotros de la página etiquetada" in everything
```

Modify `tests/test_kinds.py`:

```diff
@@ -232,7 +232,7 @@ def test_the_ficha_names_a_bank():
 
 
 def test_the_first_page_is_chosen_by_the_block_of_the_analysis(monkeypatch):
-    assert set(FIRST_PAGES) == {"real_estate"}
+    assert set(FIRST_PAGES) == {"real_estate", "bank"}
     monkeypatch.setitem(FIRST_PAGES, "bank", lambda analysis, money, ratio, shares: ["the bank's page"])
     assert key_rows({"bank": {"rows": 1}}) == ["the bank's page"]
 
```

Modify `tests/test_printed.py`:

```diff
@@ -146,8 +146,8 @@ GROUPS = {
               "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital",
               "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
               "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"]}
-# read by a later task of the banks plan (the check, the block or the tables of a bank)
-READ_LATER = {"rote_printed", "efficiency_printed", "refinanced_loans", "nsfr", "insured_deposits"}
+# read only by the table of recorded figures (report.printed_tables), which takes every measure
+READ_LATER = {"efficiency_printed", "refinanced_loans", "nsfr", "insured_deposits"}
 DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
            "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
            "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
```

Modify `tests/test_report.py`:

```diff
@@ -295,7 +295,7 @@ def test_the_accounts_tables_show_the_r_mark_beside_the_restated_figure():
 
 def metrics_stub():
     sample = {"millions": 2_500_000, "pct": "0.5", "times": "2.5", "plain": "1.5",
-              "net_millions": 2_500_000, "net_times": "2.5"}
+              "net_millions": 2_500_000, "net_times": "2.5", "pct_two": "0.012", "points": "0.044"}
     series = {group: {key: {"2023": cell(sample[kind])} for key, _, kind in rows}
               for _, group, rows in METRIC_GROUPS.values()}
     return {"currency": "USD", "fiscal_years": [2023], "series": series}
@@ -1000,6 +1000,29 @@ PINNED_METRICS = {
         ("result_on_property", "Resultado operativo / inmuebles", "pct"),
         ("rent_yield", "Rentabilidad de los inmuebles alquilados", "pct"),
         ("development_return", "Rentabilidad de la promoción, sin ventas de suelo ni locales", "pct")]),
+    "metrics_bank": ("El banco, año a año", "bank", [
+        ("bank_tangible_equity", "Patrimonio tangible", "millions"),
+        ("bank_tbv_per_share", "Valor contable tangible por acción", "plain"),
+        ("bank_rote", "ROTE, tras el cupón de los AT1", "pct"),
+        ("bank_return_on_assets", "Rentabilidad de los activos", "pct_two"),
+        ("bank_asset_leverage", "Activos / patrimonio tangible", "times"),
+        ("bank_net_interest_on_assets", "Margen de intereses / activos medios", "pct_two"),
+        ("bank_efficiency", "Eficiencia, con tasas y fondos de garantía", "pct"),
+        ("bank_efficiency_without_charges", "Eficiencia sin tasas ni aportaciones a fondos", "pct"),
+        ("bank_cost_of_risk", "Coste del riesgo", "pct_two"),
+        ("bank_losses_over_margin", "Pérdidas por crédito / margen antes de pérdidas", "pct"),
+        ("bank_bad_loan_ratio", "Morosidad, según el banco", "pct_two"),
+        ("bank_coverage", "Cobertura, según el banco", "pct"),
+        ("bank_uncovered_bad_loans", "Dudosos menos todas las provisiones / patrimonio tangible", "pct"),
+        ("bank_cet1_ratio", "Ratio CET1", "pct"),
+        ("bank_cet1_headroom", "Margen sobre el CET1 exigido", "points"),
+        ("bank_cet1_headroom_amount", "Margen sobre el CET1 exigido, en importe", "millions"),
+        ("bank_rwa_density", "Activos ponderados por riesgo / activo total (dos perímetros)", "pct"),
+        ("bank_lcr", "LCR", "pct"),
+        ("bank_loans_to_deposits", "Créditos / depósitos", "pct"),
+        ("bank_bond_gap", "Ganancia (+) o pérdida (−) latente en bonos / CET1", "pct"),
+        ("bank_tbv_growth_with_dividends", "Valor contable tangible por acción más dividendos", "pct"),
+        ("bank_payout", "Pagado en el año / beneficio", "pct")]),
 }
 
 
@@ -1009,9 +1032,13 @@ def test_every_row_of_the_metric_tables_is_pinned_by_id_label_and_kind():
 
 def test_every_metric_id_of_the_tables_is_a_series_of_the_engine():
     from valor.analysis import YEARLY
+    from valor.metrics import bank
 
     for _, group, rows in METRIC_GROUPS.values():
-        series = real_estate.SERIES if group == "real_estate" else YEARLY[group]
+        if group == "bank":  # the prefix keeps the references of a bank apart
+            series = {f"bank_{key}" for key in bank.SERIES}
+        else:
+            series = real_estate.SERIES if group == "real_estate" else YEARLY[group]
         assert {key for key, _, _ in rows} <= set(series), group
 
 
@@ -1577,8 +1604,9 @@ def full_analysis():
     return {**analysis_stub(), "series": series, "market": market, "stability": stability_stub()}
 
 
-# the tables of a property company only, or of one with parts recorded (the sum of the parts)
-PROPERTY_TABLES = ("metrics_real_estate", "ffo", "printed_measures", "price_discount", "sum_of_parts")
+# the tables of a property company or of a bank only, or of one with parts recorded (the sum of the parts)
+PROPERTY_TABLES = ("metrics_real_estate", "ffo", "printed_measures", "price_discount", "sum_of_parts",
+                   "metrics_bank")
 
 
 def test_the_tables_come_in_report_order_and_are_the_same_every_time():
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_report.py tests/test_kinds.py`

Expected: FAIL, `AttributeError: module 'valor.report' has no attribute 'BANK_TRANSITIONAL'`.

- [ ] **Step 3: The first page**

Modify `src/valor/keyfigures.py`:

```diff
@@ -137,6 +137,7 @@ class Choice:
     footnotes: tuple[tuple[str, tuple[int, ...]], ...] = ()  # (template with {years}, years)
     ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None  # the range of the cell shown
     short: str = ""  # the row in a few words, for the line of quality marks: no comma and no semicolon
+    then: tuple[str, dict[str, Any], str] | None = None  # (text with {x}, a second cell, its format)
 
 
 def has_value(cell: dict[str, Any] | None) -> bool:
@@ -431,8 +432,59 @@ def real_estate_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]],
     return rows
 
 
+# what the printed bases are called, and the two readings of an LCR (``data/printed_measures.toml``)
+BASE_NAMES = {"loans": "sobre los préstamos", "loans_and_guarantees": "sobre préstamos y garantías",
+              "all_exposures": "sobre toda la exposición"}
+RULES_NAMES = {"transitional": "reglas transitorias", "full": "reglas completas"}
+AVERAGE_NAMES = {"closing": "al cierre", "twelve_months": "media de doce meses"}
+
+
+def bank_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str],
+              ratio: Callable[[Any], str], shares: Callable[[Any], str]) -> list[Choice]:
+    """The first page of a bank (banks design, E): thirteen rows, every one there whatever is missing."""
+    last = str(analysis["latest_balance"]["fiscal_year"])
+    block = analysis["bank"]
+    series, facts = block["series"], block["sentences"]
+
+    def cell(name: str, year: str = last) -> dict[str, Any]:
+        return series[name][year]
+
+    def said(table: dict[str, str], key: str) -> str:
+        return f" ({table[facts[key]]})" if facts[key] in table else ""
+
+    values = [(Decimal(c["value"]), year) for year, c in series["cost_of_risk"].items() if has_value(c)]
+    worst = (" (peor año de la serie: {x})", series["cost_of_risk"][max(values)[1]], "pct_two") \
+        if values else None
+    capital = [w for w in (RULES_NAMES.get(facts["rules"]), facts["capital_date"]) if w]
+    def row(label: str, short: str, kind: str, figure: dict[str, Any], **more: Any) -> Choice:
+        return Choice(label, kind, figure, short=short, **more)
+
+    return [
+        row("Precio / valor contable tangible", "precio / valor tangible", "times_two",
+            block["market"]["price_tbv"]),
+        row("ROTE, tras el cupón de los AT1", "ROTE", "pct", cell("rote")),
+        row("…de dónde sale: rentabilidad de los activos × apalancamiento", "activos por apalancamiento",
+            "pct_two", cell("return_on_assets"), then=(" × {x}", cell("asset_leverage"), "times")),
+        row("PER, con el beneficio del accionista", "PER", "times", block["market"]["per"]),
+        row("Margen de intereses / activos medios", "margen de intereses", "pct_two",
+            cell("net_interest_on_assets")),
+        row("Eficiencia, con tasas y fondos de garantía", "eficiencia", "pct", cell("efficiency")),
+        row("Coste del riesgo", "coste del riesgo", "pct_two", cell("cost_of_risk"), then=worst),
+        row(f"Morosidad, según el banco{said(BASE_NAMES, 'base')}", "morosidad", "pct_two",
+            cell("bad_loan_ratio")),
+        row("CET1 y margen sobre lo exigido" + (f" ({', '.join(capital)})" if capital else ""), "CET1",
+            "pct", cell("cet1_ratio"), then=("; margen {x}", cell("cet1_headroom"), "points")),
+        row(f"Liquidez: LCR{said(AVERAGE_NAMES, 'average')} y créditos / depósitos", "liquidez", "pct",
+            cell("lcr"), then=("; créditos / depósitos {x}", cell("loans_to_deposits"), "pct")),
+        row("Ganancia (+) o pérdida (−) latente en bonos / CET1", "bonos / CET1", "pct", cell("bond_gap")),
+        row("Valor contable tangible por acción más dividendos", "valor tangible más dividendos", "pct",
+            cell("tbv_growth_with_dividends")),
+        row("Pagado en el año / beneficio", "pagado / beneficio", "pct", cell("payout")),
+    ]
+
+
 # a kind with a first page of its own: the key of its block in the analysis -> the rows of that page
-FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows}
+FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows, "bank": bank_rows}
 
 
 def key_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str] | None = None,
```

- [ ] **Step 4: The table and the sentences**

Modify `src/valor/report.py`:

```diff
@@ -73,6 +73,7 @@ NO_VALUE = "—"
 # to show.
 TABLE_ORDER = (
     "summary_figures", "overrides", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
+    "metrics_bank",
     "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
     "metrics_real_estate", "ffo", "printed_measures", "price_discount", "sum_of_parts",
     "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
@@ -270,6 +271,8 @@ KINDS: dict[str, tuple[Decimal, int, str]] = {
     "plain": (Decimal(1), 2, ""), "int": (Decimal(1), 0, ""),
     # price over net asset value: one decimal would show a discount of 0,86 as 0,9
     "times_two": (Decimal(1), 2, "x"),
+    # a bank: a cost of risk or a return on assets needs two decimals; a headroom is in points
+    "pct_two": (PERCENT, 2, " %"), "points": (PERCENT, 1, " puntos"),
     # a negative net debt is net cash: shown as such, with its absolute value
     "net_millions": (MILLION, 1, ""), "net_times": (Decimal(1), 1, "x")}
 NET_CASH = "Caja neta"
@@ -279,6 +282,11 @@ NO_PRINCIPAL_TEXT = ("principal de arrendamientos financieros sin etiquetar: el
                      "arrendamientos financieros y se toma como 0")
 DEBT_NOTES = ("total_less_current_debt", "total_without_current_debt", "debt_total_explained_by_leases",
               "debt_total_slightly_above", "debt_other_concepts_unread")
+# what the engine noted on a figure of a bank («al menos», «sin comprobar»): said wherever it is printed
+BANK_NOTES = ("bank_charges_at_least", "bank_charges_at_most", "bank_charges_not_added",
+              "bank_refunds_not_added", "bank_ratio_unchecked", "bank_coverage_computed", "bank_base_changed",
+              "bank_rules_changed", "bank_two_perimeters", "bank_tag_part_only", "payout_dividends_only",
+              "payout_dividends_from_tag")
 BY_IDENTITY = "calculada por identidad contable"
 BY_SUM = "calculada como suma de filas del balance"
 USES = "usa una cifra "  # a metric that rests on a derived line is not itself derived
@@ -409,7 +417,7 @@ def figure(cell: dict[str, Any] | None, kind: str, notes: Notes, *, bridge: bool
         text += f" [{notes.ref(NO_PRINCIPAL_TEXT)}]"
     if computed := _computed(cell):  # computed by the engine: not an official figure as printed
         text += f" [{notes.ref('; '.join(computed))}]"
-    for code in DEBT_NOTES:  # a debt that may not be the whole one, or was netted: said under the figure
+    for code in (*DEBT_NOTES, *BANK_NOTES):  # a figure that is not the whole or the usual one: said under it
         if code in cell.get("notes", ()):
             text += f" [{notes.reason(code)}]"
     if (cell.get("detail") or {}).get("not_converted"):  # a PDF net change the engine could not convert
@@ -704,9 +712,9 @@ def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
 
 
 def printed_tables(analysis: dict[str, Any]) -> dict[str, str]:
-    """Every recorded figure of a property company with what the page prints, in the order of the
+    """Every recorded figure of a property company or a bank with what the page prints, in the order of the
     catalogue. A general company has no such table."""
-    if not analysis.get(REAL_ESTATE):
+    if not (analysis.get(REAL_ESTATE) or analysis.get(BANK_BLOCK)):
         return {}
     recorded = analysis.get("recorded") or {}
     crossed = {measure: crossing_notes(measure, recorded) for measure in catalogue()}
@@ -721,6 +729,90 @@ def printed_tables(analysis: dict[str, Any]) -> dict[str, str]:
                  text_columns=(3, 4, 5), wrap=PRINTED_WRAP)
 
 
+BANK_PRINTED_ROTE = "El banco publica un ROTE del {theirs}; aquí es del {ours}. Su definición: «{words}»."
+BANK_EFFICIENCY = ("Sin tasas ni aportaciones a fondos, la eficiencia pasa {without}; con ellas, {with_}.")
+BANK_EQUITY_CHARGES = "Además, {amount} se cargaron directamente al patrimonio, fuera del beneficio."
+BANK_FOR_SALE = ("El ROTE incluye el resultado del negocio en venta{amount}; los créditos y depósitos de la "
+                 "tabla no lo incluyen, el capital sí.")
+BANK_DISCONTINUED = "El ROTE incluye {result} de {amount} de negocios vendidos o en venta."
+BANK_HEDGES = ("El valor en libros de los bonos ya recoge {amount} de coberturas: que baje la pérdida "
+               "latente no indica por sí solo que los bonos se hayan recuperado.")
+BANK_NO_CYCLE = ("La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo "
+                 "completo.")
+BANK_TRANSITIONAL = "El CET1 aplica reglas transitorias."
+BANK_CLOSING_LCR = "El LCR es del día de cierre, no la media de doce meses."
+BANK_YEAR_END_SHARES = ("El valor contable tangible por acción y el PER usan las acciones en circulación "
+                        "al cierre del ejercicio, no la media del año.")
+ROTE_APART = Decimal("0.001")  # 0,1 points
+EFFICIENCY_APART = Decimal("0.005")  # 0,5 points
+CYCLE_FROM = 2015  # a series that starts from here on has seen no credit crisis
+
+
+def _bank_efficiency(series: Mapping[str, Any], before: str, last: str) -> list[str]:
+    """Both ratios, both years, and only when their changes differ: no cause is named."""
+    with_, without = series["efficiency"], series["efficiency_without_charges"]
+    cells = [with_.get(before), with_.get(last), without.get(before), without.get(last)]
+    if not all(c and c.get("value") is not None for c in cells):
+        return []
+    old, new, old_without, new_without = (Decimal(c["value"]) for c in cells)
+    if abs((new - old) - (new_without - old_without)) < EFFICIENCY_APART:
+        return []
+
+    def pair(first: Decimal, second: Decimal, cell: Mapping[str, Any], note: str, words: str) -> str:
+        qualifier = f"{words} " if note in cell.get("notes", ()) else ""
+        return f"{qualifier}del {_percent_text(first)} al {_percent_text(second)}"
+
+    return [BANK_EFFICIENCY.format(
+        without=pair(old_without, new_without, cells[3], "bank_charges_at_most", "como mucho"),
+        with_=pair(old, new, cells[1], "bank_charges_at_least", "al menos"))]
+
+
+def _bank_sentences(analysis: dict[str, Any]) -> list[str]:
+    """The fixed sentences under the key figures of a bank: each printed if and only if it is true."""
+    block = analysis.get("bank")
+    if not block:
+        return []
+    last = str(analysis["latest_balance"]["fiscal_year"])
+    before, currency = str(int(last) - 1), analysis["currency"]
+    series, facts = block["series"], block["sentences"]
+
+    def recorded(measure: str, year: str = last) -> dict[str, Any] | None:
+        cell = ((analysis.get("recorded") or {}).get(measure) or {}).get(year)
+        return cell if cell and cell.get("value") is not None else None
+
+    said = [BANK_YEAR_END_SHARES]
+    theirs, ours = recorded("rote_printed"), series["rote"][last]
+    if theirs and ours.get("value") is not None:
+        a, b = Decimal(theirs["value"]), Decimal(ours["value"])
+        if abs(a - b) > ROTE_APART:
+            said.append(BANK_PRINTED_ROTE.format(theirs=_percent_text(a), ours=_percent_text(b),
+                                                 words=clean(theirs["entry"].get("definition") or "")))
+    if facts["compares_years"]:
+        said += _bank_efficiency(series, before, last)
+    if facts["equity_charges"] is not None:
+        said.append(BANK_EQUITY_CHARGES.format(amount=_million_text(facts["equity_charges"], currency)))
+    discontinued = Decimal(facts["discontinued"] or 0)
+    if facts["held_over_limit"]:  # the amount keeps its sign
+        said.append(BANK_FOR_SALE.format(
+            amount=f" ({_million_text(discontinued, currency)})" if discontinued else ""))
+    elif discontinued:
+        said.append(BANK_DISCONTINUED.format(result="un beneficio" if discontinued > 0 else "una pérdida",
+                                             amount=_million_text(abs(discontinued), currency)))
+    hedges = recorded("bond_hedges")
+    books = [recorded(m, y) for y in (before, last) for m in ("bonds_book", "bonds_fair_value")]
+    if facts["compares_years"] and facts["hedges"] and hedges and all(books):
+        old_book, old_fair, book, fair = (Decimal(c["value"]) for c in books)
+        if old_book > old_fair and book - fair < old_book - old_fair:  # a latent loss, now smaller
+            said.append(BANK_HEDGES.format(amount=_amount(hedges, currency)))
+    if block["first_year"] >= CYCLE_FROM:
+        said.append(BANK_NO_CYCLE)
+    if facts["rules"] == "transitional":
+        said.append(BANK_TRANSITIONAL)
+    if facts["average"] == "closing":
+        said.append(BANK_CLOSING_LCR)
+    return said
+
+
 def summary_figures(analysis: dict[str, Any]) -> str:
     last = str(analysis["latest_balance"]["fiscal_year"])
     choices = key_rows(analysis, lambda cell: _amount(cell, analysis["currency"]),
@@ -736,15 +828,20 @@ def summary_figures(analysis: dict[str, Any]) -> str:
         text = (figure(choice.cell, "millions" if amount else choice.kind, notes,
                        unit=f" M {analysis['currency']}" if amount else "", marked=False)
                 if choice.cell is not None else NO_VALUE)
+        if choice.then:
+            template, second, kind = choice.then
+            text += template.replace("{x}", figure(second, kind, notes, marked=False))
         text += range_suffix(choice.ends, notes)
         text += "".join(f" [{notes.ref(template, years)}]" for template, years in choice.footnotes)
         rows.append([cell_text(choice.label), text])  # a label may name the appraiser, typed by hand
-    years = set().union(*(cell_years(c.cell) | cell_years((c.ends or (None, None))[0]) for c in choices))
+    years = set().union(*(cell_years(c.cell) | cell_years((c.ends or (None, None))[0])
+                          | cell_years(c.then[1] if c.then else None) for c in choices))
     quality = "; ".join(f"{', '.join(labels)}, {mark}" for mark, labels in marked.items())
     extra = [*([QUALITY_LINE + quality] if quality else []),
              *_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),
              *basis_extra(years, analysis, (c.cell for c in choices)),
-             *_summary_funds_notes(analysis), *_real_estate_sentences(analysis)]
+             *_summary_funds_notes(analysis), *_real_estate_sentences(analysis),
+             *_bank_sentences(analysis)]
     return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                  notes, extra)
 
@@ -1650,12 +1747,49 @@ UNUSED_OVERRIDE = "no se usa en una inmobiliaria"
 
 # (id in the answer of ``analyse``, label, how it is shown)
 REAL_ESTATE = "real_estate"
+BANK_BLOCK = "bank"
+BANK_COVERAGE_PUBLISHED = "Cobertura, según el banco"
+BANK_COVERAGE_OURS = "Cobertura, calculada con las provisiones y los dudosos"
+BANK_COVERAGE_BOTH = "Cobertura, según el banco salvo donde se dice"
+# the rows of the table of a bank, over the series of its block; the prefix keeps their references apart
+BANK_ROWS = [(f"bank_{key}", label, kind) for key, label, kind in (
+    ("tangible_equity", "Patrimonio tangible", "millions"),
+    ("tbv_per_share", "Valor contable tangible por acción", "plain"),
+    ("rote", "ROTE, tras el cupón de los AT1", "pct"),
+    ("return_on_assets", "Rentabilidad de los activos", "pct_two"),
+    ("asset_leverage", "Activos / patrimonio tangible", "times"),
+    ("net_interest_on_assets", "Margen de intereses / activos medios", "pct_two"),
+    ("efficiency", "Eficiencia, con tasas y fondos de garantía", "pct"),
+    ("efficiency_without_charges", "Eficiencia sin tasas ni aportaciones a fondos", "pct"),
+    ("cost_of_risk", "Coste del riesgo", "pct_two"),
+    ("losses_over_margin", "Pérdidas por crédito / margen antes de pérdidas", "pct"),
+    ("bad_loan_ratio", "Morosidad, según el banco", "pct_two"),
+    ("coverage", BANK_COVERAGE_PUBLISHED, "pct"),
+    ("uncovered_bad_loans", "Dudosos menos todas las provisiones / patrimonio tangible", "pct"),
+    ("cet1_ratio", "Ratio CET1", "pct"),
+    ("cet1_headroom", "Margen sobre el CET1 exigido", "points"),
+    ("cet1_headroom_amount", "Margen sobre el CET1 exigido, en importe", "millions"),
+    ("rwa_density", "Activos ponderados por riesgo / activo total (dos perímetros)", "pct"),
+    ("lcr", "LCR", "pct"),
+    ("loans_to_deposits", "Créditos / depósitos", "pct"),
+    ("bond_gap", "Ganancia (+) o pérdida (−) latente en bonos / CET1", "pct"),
+    ("tbv_growth_with_dividends", "Valor contable tangible por acción más dividendos", "pct"),
+    ("payout", "Pagado en el año / beneficio", "pct"))]
+BANK_RULED_WHY = (
+    "En un banco no se calculan, porque no significan nada: el FCF, su rentabilidad y los devengos "
+    "(prestar y captar depósitos son la caja de explotación); el valor de empresa y sus múltiplos, la "
+    "deuda neta y sus ratios (los depósitos son materia prima, no financiación, y la caja no sobra); el "
+    "EBIT, el EBITDA, los márgenes, la cobertura de intereses, el ROCE y el ROIC (el interés es el coste "
+    "de las ventas y no hay capital empleado aparte de la financiación); el ratio corriente y el "
+    "circulante (el balance no tiene parte corriente); la caja neta de Lynch; y el capex (la caja es de "
+    "los depositantes: lo que limita el crecimiento es el capital, no las fábricas).")
 OWNER_RETURNS = ("result_on_property",)
 MIXED_RETURNS = ("rent_yield", "development_return")
 # the two figures of the block at today's price
 PROPERTY_MARKET_ROWS = (("price_nav", "Precio / valor neto de los activos", "times_two"),
                         ("operating_yield", "Rentabilidad operativa sobre VE (tras gastos generales)", "pct"))
 METRIC_GROUPS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
+    "metrics_bank": ("El banco, año a año", BANK_BLOCK, BANK_ROWS),
     "metrics_returns": ("Rentabilidad", "returns", [
         ("roe", "ROE", "pct"), ("roce", "ROCE", "pct"), ("roic", "ROIC", "pct"),
         ("roic_with_leases", "ROIC con arrendamientos", "pct"), ("tax_rate", "Tasa impositiva", "pct"),
@@ -1928,13 +2062,15 @@ def _without_empty_rows(entries: list[Entry], years: Sequence[str],
 
 
 BY_RULE_LINE = "No se muestran, por regla, en una empresa inmobiliaria: {rows}"
+RULE_REASONS = (KIND_RULE, "bank_rule")
+BANK_BY_RULE = ("en una empresa inmobiliaria:", "en un banco:")  # what ``by_rule`` says, and of a bank
 
 
 def ruled_row(cells: Iterable[dict[str, Any] | None]) -> bool:
     """The kind of the company refuses the row in every year or figure it has (``real_estate.rule_out``): it
     is not printed as a row of dashes, and a line below the table names it."""
     found = list(cells)
-    return bool(found) and all(c is not None and c.get("reason") == KIND_RULE for c in found)
+    return bool(found) and all(c is not None and c.get("reason") in RULE_REASONS for c in found)
 
 
 def by_rule(labels: Sequence[str]) -> list[str]:
@@ -1962,12 +2098,27 @@ def contrast_line(analysis: dict[str, Any]) -> list[str]:
         normalised=_million_text(window["normalised"]["value"], currency), ratio=percent)]
 
 
+def _coverage_labelled(rows: list[tuple[str, str, str]],
+                       cells: Mapping[str, Mapping[str, Any]]) -> list[tuple[str, str, str]]:
+    """The rows of the table of a bank, the one of the coverage saying whose its figures are."""
+    computed = ["bank_coverage_computed" in c.get("notes", ()) for c in cells.values()
+                if c.get("value") is not None]
+    if not any(computed):
+        return rows
+    label = BANK_COVERAGE_OURS if all(computed) else BANK_COVERAGE_BOTH
+    return [(key, label if key == "bank_coverage" else said, kind) for key, said, kind in rows]
+
+
 def metric_groups(analysis: Mapping[str, Any]
                   ) -> Iterator[tuple[str, str, str, list[tuple[str, str, str]], Mapping[str, Any]]]:
     """``(name, title, group, rows, series)`` of the metric tables this company has. The table of the
     ``real_estate`` block is a property company's only, with the returns of its kind."""
     for name, (title, group, rows) in METRIC_GROUPS.items():
-        if group != REAL_ESTATE:
+        if group == BANK_BLOCK:
+            if block := analysis.get(BANK_BLOCK):
+                series = {f"bank_{key}": cells for key, cells in block["series"].items()}
+                yield name, title, group, _coverage_labelled(rows, series["bank_coverage"]), series
+        elif group != REAL_ESTATE:
             yield name, title, group, rows, (analysis.get("series") or {}).get(group, {})
         elif block := analysis.get(REAL_ESTATE):
             not_its = OWNER_RETURNS if block["mixed"] else MIXED_RETURNS
@@ -2338,13 +2489,16 @@ def market_tables(analysis: dict[str, Any], budget: int | None = None) -> dict[s
             add(f"VE {EV_ES[key]} (M){OWN_CASH_ONLY}", own["ev"][key], "millions", ev=True)
         add(f"VE {EV_ES[key]} (M){whole}", cell, "millions", ev=True)
         close()
-    add(f"PER (BPA {last})", market["ratios"]["per"], "times")
+    bank = bool(analysis.get(BANK_BLOCK))
+    add(f"PER (beneficio tras el cupón, {last})" if bank else f"PER (BPA {last})", market["ratios"]["per"],
+        "times")
     close()
     if "ev_ebit" in (own.get("ratios") or {}):
         add(f"VE / EBIT ({last}){OWN_CASH_ONLY}", own["ratios"]["ev_ebit"], "times", ev=True)
     add(f"VE / EBIT ({last}){whole}", market["ratios"]["ev_ebit"], "times", ev=True)
     close()
-    add(f"Precio / valor contable ({last})", market["ratios"]["price_book"], "times")
+    book = "Precio / valor contable tangible" if bank else "Precio / valor contable"
+    add(f"{book} ({last})", market["ratios"]["price_book"], "times")
     close()
     for key in NORMALISED_YIELDS:
         if key not in market["yields"]:  # an analysis that predates the figure has none of these rows
@@ -2375,7 +2529,7 @@ def market_tables(analysis: dict[str, Any], budget: int | None = None) -> dict[s
              *_balance_lines(ev_based),
              *_ev_dates_line(analysis, ev_based), *basis_extra(years, analysis, cells),
              *client_funds_notes(analysis),
-             *by_rule(refused)]
+             *by_rule(refused), *([BANK_RULED_WHY] if bank else [])]
     if unread := unread_assets_note(analysis):
         extra.append(unread)
     title = f"{_ratios_title(market)} ({analysis['currency']})"
@@ -2514,7 +2668,8 @@ def latest_market_tables(latest: dict[str, Any], analysis: dict[str, Any]) -> di
 
 # ---- Graham and the competition --------------------------------------------------------------
 
-VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido"}
+VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido",
+            "not_applicable": "No aplicable"}
 COVERED_VERDICT = "Cumple (cubierto)"
 # the figures each criterion rests on: (key in ``figures``, label, how it is shown); ``{c}`` is the
 # reporting currency
@@ -2527,6 +2682,7 @@ GRAHAM_FIGURES: dict[str, tuple[tuple[str, str, str], ...]] = {
                    ("eps_avg_end", "BPA medio final", "plain")),
     "per": (("per3", "PER sobre el BPA medio de 3 años", "times"),),
     "price_book": (("price_book", "Precio / valor contable", "times"),
+                   ("price_tbv", "Precio / valor contable tangible", "times"),
                    ("per3", "PER sobre el BPA medio de 3 años", "times"))}
 PRICE_CRITERIA = ("per", "price_book")  # the verdicts that depend on the stored price
 PER_X_PB = re.compile(r"per_x_pb=(-?\d+(?:\.\d+)?)")
@@ -2564,7 +2720,8 @@ def graham_table(result: dict[str, Any]) -> str:
                      "; ".join(shown) or NO_VALUE, clean(reasons.explain_graham(why)) or NO_VALUE,
                      _years_text(criterion["years"])])
     extra = [f"Superados {result['passed']} de {result['of']}; cubiertos {result['covered']}; "
-             f"no superados {result['failed']}; desconocidos {result['unknown']}"]
+             f"no superados {result['failed']}; desconocidos {result['unknown']}"
+             + (f"; no aplicables {result['not_applicable']}" if result.get("not_applicable") else "")]
     lag = result.get("xbrl_lag")
     if price_valued or lag:  # PER and P/B rest on the stored price: say how it was obtained
         price = result.get("price") or {}
@@ -2754,6 +2911,9 @@ def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: di
     built.update(unknowns_tables(analysis, accounts, graham, latest))
     if comparison is not None:
         built.update(compare_tables(comparison))
+    if analysis.get(BANK_BLOCK):
+        built = {name: text.replace(f"por regla, {BANK_BY_RULE[0]}", f"por regla, {BANK_BY_RULE[1]}")
+                 for name, text in built.items()}
     rank = {base: i for i, base in enumerate(TABLE_ORDER)}
     return dict(sorted(built.items(), key=lambda item: rank[table_base(item[0])]))
 
```

- [ ] **Step 5: Run the tests and ruff**

Run: `$T tests/test_bank_report.py tests/test_report_baseline.py tests/test_report_real_estate.py tests/test_keyfigures.py tests/test_report_reasons.py tests/test_report_spanish.py tests/test_no_commands_printed.py tests/test_kinds.py tests/test_printed.py tests/test_references.py tests/test_report.py tests/test_notecheck.py && .venv/bin/ruff check src tests`

Expected: PASS.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'footnotes += document_notes(entry)'
new = 'pass'
tests = ["tests/test_bank_report.py"]
note = 'the mark is printed with the figure'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if abs(a - b) > ROTE_APART:'
new = 'if True:'
tests = ["tests/test_bank_report.py"]
note = 'printed ROTE only when it differs'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if abs((new - old) - (new_without - old_without)) < EFFICIENCY_APART:'
new = 'if False:'
tests = ["tests/test_bank_report.py"]
note = 'efficiency sentence only when the changes differ'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = '''if facts["compares_years"]:
        said += _bank_efficiency'''
new = '''if True:
        said += _bank_efficiency'''
tests = ["tests/test_bank_report.py"]
note = 'no comparison across a merger'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if facts["compares_years"] and facts["hedges"]'
new = 'if facts["hedges"]'
tests = ["tests/test_bank_report.py"]
note = 'hedges: no comparison across a merger'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if block["first_year"] >= CYCLE_FROM:'
new = 'if True:'
tests = ["tests/test_bank_report.py"]
note = 'no crisis in the series'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if facts["held_over_limit"]:'
new = 'if facts["held_for_sale"]:'
tests = ["tests/test_bank_report.py"]
note = 'held for sale over the limit'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if facts["rules"] == "transitional":'
new = 'if True:'
tests = ["tests/test_bank_report.py"]
note = 'transitional rules'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if facts["average"] == "closing":'
new = 'if True:'
tests = ["tests/test_bank_report.py"]
note = 'LCR at close'

[[mutation]]
task = "bank-9"
file = "src/valor/keyfigures.py"
old = 'worst = (" (peor año de la serie: {x})", series["cost_of_risk"][max(values)[1]], "pct_two")'
new = 'worst = (" (peor año de la serie: {x})", series["cost_of_risk"][min(values)[1]], "pct_two")'
tests = ["tests/test_bank_report.py"]
note = 'the worst year of the series'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if old_book > old_fair and book - fair < old_book - old_fair:'
new = 'if old_book > old_fair:'
tests = ["tests/test_bank_report.py"]
note = 'hedges only when the latent loss fell'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'if old_book > old_fair and book - fair < old_book - old_fair:'
new = 'if book - fair < old_book - old_fair:'
tests = ["tests/test_bank_report.py"]
note = 'no hedges sentence without a latent loss'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = '"bank_charges_at_least", "bank_charges_at_most", "bank_charges_not_added",'
new = '"bank_charges_at_most", "bank_charges_not_added",'
tests = ["tests/test_bank_report.py"]
note = '«al menos» is said with the figure'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'result="un beneficio" if discontinued > 0 else "una pérdida",'
new = 'result="un beneficio",'
tests = ["tests/test_bank_report.py"]
note = 'a loss is told as a loss'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = 'f" ({_million_text(discontinued, currency)})" if discontinued'
new = 'f" ({_million_text(abs(discontinued), currency)})" if discontinued'
tests = ["tests/test_bank_report.py"]
note = 'the amount keeps its sign'

[[mutation]]
task = "bank-9"
file = "src/valor/report.py"
old = '''if not any(computed):
        return rows'''
new = '''if True:
        return rows'''
tests = ["tests/test_bank_report.py"]
note = '''a coverage of ours is not said to be the bank's'''

[[mutation]]
task = "bank-9"
file = "src/valor/keyfigures.py"
old = 'row("Ganancia (+) o pérdida (−) latente en bonos / CET1"'
new = 'row("Pérdida latente en bonos / CET1"'
tests = ["tests/test_bank_report.py"]
note = 'the sign of the bond gap is said'
```

Run: `PYTHONPATH=$PWD/src .venv/bin/python tools/mutate.py --task bank-9`

Expected: 17 of 17 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the report of a bank"
```

## Task 10: What a bank's note may not say

`check-note` rule 8, on the references a paragraph uses, never on its words (ruling 17).

**Files:**
- Modify: `plugin/skills/value-analyst/contract.toml`
- Create: `src/valor/banknote.py`
- Modify: `src/valor/judgements.py`
- Modify: `src/valor/kinds.py`
- Modify: `src/valor/notecheck.py`
- Test (create): `tests/test_bank_note.py`
- Test (modify): `tests/test_skill_real_estate.py`
- Modify: `tools/mutations.toml` (rows `bank-10`)

**Interfaces:**
- Consumes: `notecheck.ANCHOR` matches, the offsets of the verified `[dato:]` markers, `judgements.CITED`,
  `judgements.paragraph_bounds`, `breaks.events_for`, `run["judgements"]["basis_readings"]`, `run["kind"]`.
- Produces: `banknote.check(text, run, anchors, passages, visible) -> list[Problem]` with codes
  `figure_without_basis`, `price_without_rote`, `break_crossed`; `notecheck` code `metric_ruled_out`; judgement
  keys `banca.provisiones` and `banca.depositos`; `KindSpec.judgement_keys` of the bank.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_bank_note.py`:

```python
"""Rule 8 of ``check-note``, one failing case for each thing a bank's note may not say, and its two
judgements."""

from __future__ import annotations

import pytest

from valor.judgements import check as check_judgements
from valor.notecheck import check_note
from valor.references import _entry


def cell(value, mark=""):
    return {"value": value, "mark": mark}


def ref(label, kind, years):
    return _entry(label, kind, "currency", "EUR", years, series=True)


def run(kind="bank", **judgements):
    refs = {
        "metric.bank_rote": ref("ROTE", "pct", {"2025": cell("0.181")}),
        "metric.bank_efficiency": ref("Eficiencia", "pct", {"2025": cell("0.362")}),
        "metric.bank_cet1_ratio": ref("CET1", "pct", {"2024": cell("0.124"), "2025": cell("0.127")}),
        "metric.roce": ref("ROCE", "pct", {"2025": {"value": None, "reason": "bank_rule"}}),
    }
    refs["market.price_book"] = _entry("P/VC", "times", "", "EUR", {"current": cell("1.5")}, series=False)
    return {"references": refs, "kind": {"kind": kind}, **judgements}


def anchor(run_, ref_id, year=None):
    values = run_["references"][ref_id]["values"]
    shown = values[year or "current"]["text"]
    return f"<!--valor:{ref_id}{'@' + year if year else ''}-->{shown}<!--/valor-->"


def found(text, run_):
    return [(f.rule, f.code) for f in check_note(text, run_).findings if f.rule == 8]


def test_a_figure_on_a_basis_quotes_it():
    r = run()
    bare = f"La eficiencia fue {anchor(r, 'metric.bank_efficiency', '2025')}."
    assert found(bare, r) == [(8, "figure_without_basis")]
    quoted = bare + " «costes entre margen» [cita: doc, p. 3]"
    assert found(quoted, r) == []
    assert found(bare, run(kind="general")) == []


def test_a_price_is_read_beside_the_return():
    r = run()
    alone = f"Se paga {anchor(r, 'market.price_book')} el valor tangible."
    assert found(alone, r) == [(8, "price_without_rote")]
    both = alone + f" Rinde {anchor(r, 'metric.bank_rote', '2025')}."
    assert found(both, r) == []
    assert found(alone + "\n\n" + f"Rinde {anchor(r, 'metric.bank_rote', '2025')}.", r) == [
        (8, "price_without_rote")]


def test_two_years_across_a_break_are_not_compared():
    r = run()
    text = (f"El capital pasó de {anchor(r, 'metric.bank_cet1_ratio', '2024')} a "
            f"{anchor(r, 'metric.bank_cet1_ratio', '2025')}. «reglas completas» [cita: doc, p. 3]")
    assert found(text, r) == [(8, "break_crossed")]


def test_a_merger_cuts_every_total():
    r = run(judgements={"basis_readings": [{"event": "perimeter", "first_fiscal_year": 2025}]})
    r["references"]["metric.bank_rote"] = ref("ROTE", "pct", {"2024": cell("0.17"), "2025": cell("0.18")})
    text = f"{anchor(r, 'metric.bank_rote', '2024')} y {anchor(r, 'metric.bank_rote', '2025')}."
    assert found(text, r) == [(8, "break_crossed")]


def test_a_figure_ruled_out_is_said_to_be_ruled_out():
    text = "El ROCE fue <!--valor:metric.roce@2025-->9,0 %<!--/valor-->."
    assert found(text, run()) == [(8, "metric_ruled_out")]


@pytest.mark.parametrize(("key", "value", "ok"), [
    ("banca.provisiones", "justas", True), ("banca.depositos", "mixtos", True),
    ("banca.provisiones", "estables", False), ("banca.depositos", "favorable", False)])
def test_the_two_judgements_of_a_bank_have_their_own_words(key, value, ok):
    text = f"[juicio: {key}={value}; fuentes: doc]"
    the_run = {"kind": {"kind": "bank"}, "documents": [{"id": "doc", "url": "https://a.example"}]}
    problems = check_judgements(text, the_run, lambda at: True)[1]
    assert [p.code for p in problems] == ([] if ok else ["judgement_unknown"])


def test_a_judgement_of_a_bank_is_refused_in_another_note():
    text = "[juicio: banca.depositos=estables; fuentes: doc]"
    the_run = {"documents": [{"id": "doc", "url": "https://a.example"}]}
    assert [p.code for p in check_judgements(text, the_run, lambda at: True)[1]] == ["judgement_wrong_kind"]
```

Modify `tests/test_skill_real_estate.py`:

```diff
@@ -326,7 +326,7 @@ def test_a_note_made_of_the_template_and_its_pieces_passes_the_checks_of_a_mixed
     for piece in PIECES.values():
         note = with_pieces(note, piece.read_text(encoding="utf-8"))
     written = fill(note, run)
-    for key in [k for keys in BUSINESS_KEYS.values() for k in keys]:
+    for key in [k for kind in ("property_owner", "developer") for k in BUSINESS_KEYS[kind]]:
         assert f"[juicio: {key}=no_lo_se]" in written, key
     for table in ("metrics_real_estate", "printed_measures"):
         assert written.count(f"{{{{valor-table:{table}}}}}") == 1, table
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_note.py`

Expected: FAIL, `assert [] == [(8, 'figure_without_basis')]`: `check-note` lets a bank's figure go with no basis.

- [ ] **Step 3: The rules**

Create `src/valor/banknote.py`:

```python
"""Rule 8 of ``check-note``: what a bank's note may not say (spec of banks, H). Each check reads the
references a paragraph uses, never its words. The fourth of the spec, a figure ruled out by rule, is read
where an anchor is (``notecheck.check_anchor``); a candidate has no run to check against."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from valor.breaks import PER_SHARE_LINES, PERIMETER, events_for
from valor.judgements import CITED, paragraph_bounds
from valor.kinds import BANK

# figures that mean nothing without the definition or the basis the bank gives them on
NEEDS_BASIS = frozenset({
    "metric.bank_efficiency", "metric.bank_efficiency_without_charges", "metric.bank_bad_loan_ratio",
    "metric.bank_cet1_ratio", "metric.bank_lcr", "printed.efficiency_printed", "printed.rote_printed",
    "printed.bad_loan_ratio", "printed.cet1_ratio_printed", "printed.lcr"})
PRICE_TO_BOOK = "market.price_book"  # of a bank: on tangible book
ROTE = "metric.bank_rote"
PREFIXES = ("metric.bank_", "printed.", "line.")


@dataclass(frozen=True)
class Problem:
    code: str
    at: int
    token: str
    message: str


def _cuts(run: dict[str, Any]) -> list[tuple[int, Callable[[str], bool]]]:
    """(first year on the new basis, which figures it cuts) of each break the run's company has."""
    years = [int(year) for entry in run["references"].values() for year in entry["values"] if year.isdigit()]
    out = []
    for event in events_for(BANK, max(years, default=0)):
        lines = frozenset(event["lines"])
        out.append((event["first_fiscal_year"], lines.__contains__))
    for reading in run.get("judgements", {}).get("basis_readings", []):
        if reading.get("event") == PERIMETER:  # a merger or a sale cuts every total, no figure per share
            out.append((reading["first_fiscal_year"], lambda name: name not in PER_SHARE_LINES))
    return out


def _name(ref: str) -> str:
    return next((ref[len(prefix):] for prefix in PREFIXES if ref.startswith(prefix)), ref)


def _paragraphs(text: str, anchors: Sequence[re.Match[str]]) -> Iterator[tuple[int, int, list]]:
    found: dict[tuple[int, int], list] = {}
    for m in anchors:
        found.setdefault(paragraph_bounds(text, m.start()), []).append(m)
    for (start, end), held in found.items():
        yield start, end, held


def check(text: str, run: dict[str, Any], anchors: Sequence[re.Match[str]], passages: Sequence[int],
          visible: Callable[[int], bool]) -> list[Problem]:
    """``anchors``: the matches of the figure anchors the reader sees; ``passages``: the offsets of the
    verified ``[dato: ...]`` markers. Empty for a company of a kind that has no rules of its own."""
    rules = RULES.get((run.get("kind") or {}).get("kind"))
    return [] if rules is None else rules(text, run, anchors, passages, visible)


def _bank(text: str, run: dict[str, Any], anchors: Sequence[re.Match[str]], passages: Sequence[int],
          visible: Callable[[int], bool]) -> list[Problem]:
    problems = []
    cuts = _cuts(run)
    for start, end, held in _paragraphs(text, anchors):
        refs = {m[1] for m in held}
        sourced = any(visible(c.start()) for c in CITED.finditer(text, start, end)) \
            or any(start <= at < end for at in passages)
        if not sourced:
            for m in held:
                if m[1] in NEEDS_BASIS:
                    problems.append(Problem("figure_without_basis", m.start(), m[1],
                                            f"{m[1]} is said with the definition or the basis the bank gives "
                                            "it: quote it in the same paragraph, with its [cita: ...] or "
                                            "[dato: ...]"))
        if PRICE_TO_BOOK in refs and ROTE not in refs:
            at = next(m.start() for m in held if m[1] == PRICE_TO_BOOK)
            problems.append(Problem("price_without_rote", at, PRICE_TO_BOOK,
                                    f"a price to tangible book is read beside the return on it: use {ROTE} "
                                    "in the same paragraph"))
        problems += _crossed(held, cuts)
    return problems


def _crossed(held: list, cuts: list[tuple[int, Callable[[str], bool]]]) -> list[Problem]:
    years: dict[str, list[tuple[int, int]]] = {}
    for m in held:
        if m[2] and m[2].isdigit():
            years.setdefault(m[1], []).append((int(m[2]), m.start()))
    out = []
    for ref, seen in years.items():
        for first, cut in cuts:
            if cut(_name(ref)) and min(seen)[0] < first <= max(seen)[0]:
                out.append(Problem("break_crossed", max(seen)[1], ref,
                                   f"{ref} changes basis in {first}: the two years are not compared"))
                break
    return out


# the kinds whose note has rules of its own
RULES = {BANK: _bank}
```

- [ ] **Step 4: Join them to `check-note`, the judgements and the contract**

Modify `src/valor/notecheck.py`:

```diff
@@ -43,6 +43,7 @@ from dataclasses import dataclass, field
 from decimal import Decimal
 from typing import Any
 
+from valor import banknote
 from valor.citations import (
     CITA,
     QUOTE,
@@ -308,6 +309,9 @@ def check_anchor(references: dict[str, Any], ref_id: str, year: str | None, show
         return Finding(2, "anchor_unknown", line, token_text,
                        f"{ref_id} has no value for {year or 'today'} in this run")
     cell = entry["values"][key]
+    if cell["value"] is None and cell.get("reason") == "bank_rule":
+        return Finding(8, "metric_ruled_out", line, token_text,
+                       f"{ref_id} means nothing for a bank: it is ruled out, not missing")
     if cell["value"] is None:
         return Finding(2, "anchor_unknown", line, token_text,
                        f"{ref_id} has no value for {year or 'today'} ({cell['reason']})")
@@ -341,6 +345,7 @@ def check_note(text: str, run: dict[str, Any]) -> CheckResult:
     passages = _passages(live, run, result, counts, view, seen)
     _citations(live, run, result, counts)
     _judgements(live, run, result, counts, passages)
+    _bank(live, run, result, passages)
     markers = _externals(live, run, result, counts)
     if live.unclosed is not None:
         result.findings.append(Finding(6, "comment_unterminated", live.line_of(live.unclosed), "<!--",
@@ -804,6 +809,15 @@ def _judgements(live: _Text, run: dict[str, Any], result: CheckResult, counts: d
             live.blank(problem.at, stop)
 
 
+def _bank(live: _Text, run: dict[str, Any], result: CheckResult, passages: list[int]) -> None:
+    """Rule 8: what a bank's note may not say (``banknote``)."""
+    anchors = [m for m in ANCHOR.finditer(live.original) if not live.in_comment(m.start(3))]
+    for problem in banknote.check(live.original, run, anchors, passages,
+                                  lambda at: not live.in_comment(at)):
+        result.findings.append(Finding(8, problem.code, live.line_of(problem.at), problem.token,
+                                       problem.message))
+
+
 def _addresses(snapshot: dict[str, Any]) -> list[Any]:
     """Every address that gave the bytes of a snapshot (``urls``; ``url`` is the first of them)."""
     urls = snapshot.get("urls")
```

Modify `src/valor/judgements.py`:

```diff
@@ -63,6 +63,9 @@ KEYS: dict[str, tuple[str, ...]] = {
     **{f"fisher.{p}": ("si", "no", UNKNOWN) for p in FISHER_POINTS},
     **{f"direccion.{m}": ASSESSMENT for m in MANAGEMENT},
     **{key: ASSESSMENT for keys in BUSINESS_KEYS.values() for key in keys},
+    # a bank's two judgements have words of their own
+    "banca.provisiones": ("prudentes", "justas", "insuficientes", UNKNOWN),
+    "banca.depositos": ("estables", "mixtos", "volatiles", UNKNOWN),
     "propiedad": ("fundador", "familiar", "estado", "financiero", "dispersa", UNKNOWN),
     **{f"virtud.{v}": ASSESSMENT for v in VIRTUES},
     "promesa": ("cumplida", "incumplida", "parcial", "pendiente"),
@@ -197,8 +200,8 @@ def check(text: str, run: dict[str, Any], visible,
         markers.append(found)
         if found.key in of_a_business and found.key not in theirs:
             problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80],
-                                    f"{found.key} is a judgement of a property company: the run does not "
-                                    "say this company has that business"))
+                                    f"{found.key} is a judgement of another kind of company: the run "
+                                    "does not say this company has that business"))
         problems += _problems(found, m[0], text, known)
         if found.key.startswith("fisher.") and found.value in KEYS.get(found.key, ()) \
                 and found.value != UNKNOWN:
```

Modify `src/valor/kinds.py`:

```diff
@@ -130,7 +130,8 @@ SPECS: dict[str, KindSpec] = {s.id: s for s in (
              judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
     KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
              pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
-             intangibles_total=True, bank_tags=True, rule_out=BANK_RULE_OUT, valued_on_equity=True),
+             intangibles_total=True, bank_tags=True, rule_out=BANK_RULE_OUT, valued_on_equity=True,
+             judgement_keys=("banca.provisiones", "banca.depositos")),
     KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
              pending_code="insurer_check_pending", takes_perimeter=True, intangibles_total=True),
 )}
```

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -241,8 +241,8 @@ modules = ["notes.py", "references.py"]
 codes = ["reference_without_value", "unknown_reference", "unknown_table", "table_not_alone", "duplicate_table", "malformed_reference", "year_required", "year_not_applicable", "year_not_available", "ambiguous_reference"]
 
 [findings.check-note]
-modules = ["notecheck.py", "judgements.py", "citations.py", "passages.py"]
-codes = ["passage_malformed", "passage_misplaced", "passage_unknown_document", "passage_opinion", "passage_characters", "passage_ellipsis", "passage_too_short", "passage_number_missing", "passage_scale", "passage_no_figure", "passage_unit_after", "passage_year", "passage_unit", "passage_source_unit", "passage_currency", "passage_sign", "passage_value", "passage_precision", "quotation_is_a_row", "quotation_not_in_spanish", "too_many_foreign_quotations", "uncited_number", "anchor_signed", "anchor_unknown", "table_changed", "table_required", "anchor_wrong_year", "anchor_wrong_line", "unrendered_reference", "citation_quote_not_found", "citation_quote_elsewhere", "quote_without_citation", "judgement_malformed", "judgement_weak", "judgement_company_only", "judgement_d_alone", "judgement_without_source", "opinion_as_fact", "promise_without_result", "lynch_without_figures", "voice_sample", "voice_one_site", "judgement_stale_source", "fisher_uncited", "anchor_malformed", "anchor_shape", "bidi_control", "citation_locator_unsupported", "citation_malformed", "citation_page_missing", "citation_pieces_far_apart", "citation_quote_too_short", "citation_section_missing", "citation_text_changed", "citation_text_missing", "comment_nested", "comment_unterminated", "duplicate_table", "entity_not_allowed", "external_malformed", "external_not_printed", "external_without_url", "image_not_allowed", "judgement_unknown", "judgement_unknown_source", "judgement_wrong_kind", "list_numbering", "markup_unplaced", "table_unknown", "table_unterminated", "number_in_words"]
+modules = ["notecheck.py", "judgements.py", "citations.py", "passages.py", "banknote.py"]
+codes = ["figure_without_basis", "price_without_rote", "break_crossed", "metric_ruled_out", "passage_malformed", "passage_misplaced", "passage_unknown_document", "passage_opinion", "passage_characters", "passage_ellipsis", "passage_too_short", "passage_number_missing", "passage_scale", "passage_no_figure", "passage_unit_after", "passage_year", "passage_unit", "passage_source_unit", "passage_currency", "passage_sign", "passage_value", "passage_precision", "quotation_is_a_row", "quotation_not_in_spanish", "too_many_foreign_quotations", "uncited_number", "anchor_signed", "anchor_unknown", "table_changed", "table_required", "anchor_wrong_year", "anchor_wrong_line", "unrendered_reference", "citation_quote_not_found", "citation_quote_elsewhere", "quote_without_citation", "judgement_malformed", "judgement_weak", "judgement_company_only", "judgement_d_alone", "judgement_without_source", "opinion_as_fact", "promise_without_result", "lynch_without_figures", "voice_sample", "voice_one_site", "judgement_stale_source", "fisher_uncited", "anchor_malformed", "anchor_shape", "bidi_control", "citation_locator_unsupported", "citation_malformed", "citation_page_missing", "citation_pieces_far_apart", "citation_quote_too_short", "citation_section_missing", "citation_text_changed", "citation_text_missing", "comment_nested", "comment_unterminated", "duplicate_table", "entity_not_allowed", "external_malformed", "external_not_printed", "external_without_url", "image_not_allowed", "judgement_unknown", "judgement_unknown_source", "judgement_wrong_kind", "list_numbering", "markup_unplaced", "table_unknown", "table_unterminated", "number_in_words"]
 
 [findings.interrogation]
 modules = ["interrogation.py", "verbatim.py"]
```

- [ ] **Step 5: Run the tests and ruff**

Run: `$T tests/test_bank_note.py tests/test_notecheck.py tests/test_judgements.py tests/test_skill_contract.py tests/test_skill_real_estate.py && .venv/bin/ruff check src tests`

Expected: PASS. **2a ends here**: the controller runs the whole suite, and `--kind bank` still answers
`kind_not_ready`.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-10"
file = "src/valor/banknote.py"
old = 'if not sourced:'
new = 'if False:'
tests = ["tests/test_bank_note.py"]
note = "a ratio without its basis"

[[mutation]]
task = "bank-10"
file = "src/valor/banknote.py"
old = 'if PRICE_TO_BOOK in refs and ROTE not in refs:'
new = 'if False:'
tests = ["tests/test_bank_note.py"]
note = "price to book without ROTE"

[[mutation]]
task = "bank-10"
file = "src/valor/banknote.py"
old = 'if cut(_name(ref)) and min(seen)[0] < first <= max(seen)[0]:'
new = 'if False:'
tests = ["tests/test_bank_note.py"]
note = "two years across a break"

[[mutation]]
task = "bank-10"
file = "src/valor/banknote.py"
old = 'out.append((reading["first_fiscal_year"], lambda name: name not in PER_SHARE_LINES))'
new = 'pass'
tests = ["tests/test_bank_note.py"]
note = "a merger cuts the totals"

[[mutation]]
task = "bank-10"
file = "src/valor/notecheck.py"
old = 'if cell["value"] is None and cell.get("reason") == "bank_rule":'
new = 'if False:'
tests = ["tests/test_bank_note.py"]
note = "a ruled-out figure is said as ruled out"
```

Run: `.venv/bin/python tools/mutate.py --task bank-10`

Expected: 5 of 5 rows KILLED.

- [ ] **Step 7: Commit**

```bash
git add src plugin tests tools/mutations.toml
git commit -m "feat: check-note refuses what a bank's note may not say"
```

## Task 11 (2b): The bank guide

**Files:**
- Modify: `plugin/skills/value-analyst/SKILL.md`
- Create: `plugin/skills/value-analyst/references/bank.md`
- Modify: `plugin/skills/value-analyst/references/printed-measures.md`
- Modify: `plugin/skills/value-analyst/references/research.md`
- Test (create): `tests/test_skill_bank.py`

**Interfaces:**
- Consumes: every command and code of Tasks 3 to 10.
- Produces: `references/bank.md`; `SKILL.md` steps 1 to 5 for a bank; its pointers from `research.md` and
  `printed-measures.md`.

The skill's texts are tested by their tests: no long sentence, every command it names exists, the guide holds
what a session needs. Read `tests/test_skill_real_estate.py` before editing them.

- [ ] **Step 1: Write the failing test**

Create `tests/test_skill_bank.py`:

```python
"""What the skill says of a bank: the guide, the pieces of the note and the run they go with."""

from __future__ import annotations

from test_skill_plan10 import SKILL, flat


def test_the_guide_is_read_where_the_bank_is_named():
    step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
    assert "read `references/bank.md` now" in step and "--kind bank --kind-reason" in step
```

- [ ] **Step 2: Run it and see it fail**

Run: `$T tests/test_skill_bank.py`

Expected: FAIL, `SKILL.md` does not say to read `references/bank.md`.

- [ ] **Step 3: The guide**

Create `plugin/skills/value-analyst/references/bank.md`:

```markdown
# A company that lives from lending

You are judging four things: whether the return comes from the business or from leverage and the moment of rates, what
the loans will cost when the cycle turns, whether the money that funds them stays, and what reaches the shareholder.

## Step 2: naming it

A lender is answered with `valor fetch <LEI> --kind bank --kind-reason "<pasaje y página>"`, the reason in Spanish.
It is stored as a candidate: recording and document commands work, and `valor metrics` stops with
`bank_check_pending`, as every figure command does, until four things are there, none of them ever taken as zero:

- `customer_loans`, always from the page, net and without bonds, for every closing used (three for two years);
- net interest income and gross income of the two latest years (tagged, or recorded when the tag is missing);
- insurance liabilities of the latest year: tagged, recorded, or recorded as none with a page that shows it
  (`valor printed-measure ... --absent`).

With the four, `valor metrics` applies the limits by itself: `kind_not_ready` (loans under 40 % of assets, net interest under half of
gross income, insurance above 3 %) and `bank_with_insurer` (above 15 %). Stop and tell Josemi: no option lifts them.

## The documents

- The group's annual accounts, never the parent's. A group figure printed inside the parent's document takes
  `--group-quote` and `--group-page` with the passage that says it is the group's; store such a document with
  `valor pdf-fetch <url> --accounts parent`.
- When the company's site refuses the PDF (403 or 429), do not try another way. If the CNMV register gives the tagged
  page, `valor register-print <address> [--file <saved page>]` prints it, one PDF page per block: cite the block
  number as the page. It takes many minutes for a whole report.
- The Pillar 3 report (PDF) fills what the annual report does not print: KM1 (capital, LCR, NSFR), CR1 (bad
  exposures), LIQ1 (stable retail deposits, an approximation of the insured ones), IRRBB1 (rate shocks), CC1
  (capital deductions). The annual report comes first; on the same basis, the document published last wins and the
  note quotes both. An earlier year is taken from that year's report. Say the publication date. Most banks publish
  it again: a copy you know was replaced is marked with `valor pdf-mark <pdf> replaced`.

## Recording

Every figure takes `--perimeter group`. `--rules transitional|full` and `--as-of` go with `cet1_capital`,
`risk_weighted_assets` and `cet1_ratio_printed`; `--as-of` with `nsfr`; `--average closing|twelve_months` with `lcr`;
`--base loans|loans_and_guarantees|all_exposures` with `bad_loans`, `bad_loan_base` and `bad_loan_ratio`.

`valor printed-measure <TICKER> --measure customer_loans --fiscal-year 2025 --value 80675874 --scale thousands --page 12
--perimeter group --pdf <path> --quote "<line as printed>" --reason "<why>"`

Record two years, in this order:

1. **Check and result:** `customer_loans`, `net_interest_income`, `gross_income` (the last two only if the tag is
   missing or wrong, as `loan_impairment`), `operating_costs` (only if missing; after expenses recovered from
   customers), `regulatory_charges`, `rote_printed`.
2. **Credit:** `bad_loans`, `bad_loan_base`, `bad_loan_ratio`; then `credit_provisions`, `coverage_printed`,
   `refinanced_loans`, `foreclosed_net`.
3. **Capital and funding:** `cet1_capital`, `risk_weighted_assets`, `cet1_ratio_printed`, `cet1_requirement`, `lcr`,
   `bonds_book`, `bonds_fair_value`, `shares_outstanding`, `hybrid_capital`, `hybrid_coupon`, `dividends_paid`; then
   `share_repurchases`, `bond_hedges`, `nsfr`, `insured_deposits`.

`hybrid_coupon` takes `--effect raises`: the coupon charged to equity in the year, of every issue, also when the
principal is a liability and only the coupon goes to reserves; `--absent` when there is none. `hybrid_capital` is
`--absent` when every instrument is a liability. `shares_outstanding` in parts takes one part with no place and at
least one `/treasury`. `share_repurchases` counts what was paid under a programme to reduce capital or return cash:
the shares bought for staff pay stay out of a mixed programme.

`regulatory_charges` is every payment to deposit-guarantee and resolution funds and every tax on deposits or on the
bank's margins, income or balance sheet, wherever it was booked: one `--part "<amount>@<page>/<place>"` each, with the
place `in_income`, `in_costs`, `separate`, `in_tax`, `in_equity` or `unknown`. A place that holds part of it and
prints no amount goes in `--unquantified in_income@<page>`. Ordinary corporate tax does not count.

## Twelve lessons

1. A charge can be booked inside income, inside costs, apart, in the tax or in equity, and it moves between years.
2. The printed ROTE is not one measure: quote the bank's definition.
3. An AT1 can be a liability with its coupon charged to reserves, or equity. Principal and coupon are two questions.
4. The tagged EPS may not take off the coupon. Never use it.
5. «Equity attributable to owners» can be another thing: the engine takes equity less minorities.
6. `OperatingExpense` can hold the loan losses.
7. One date can have three bad-loan ratios: the base is part of the figure.
8. An LCR at closing and a twelve-month average are two measures.
9. A sale breaks every average from the day it is agreed.
10. A levy can go straight to equity and never pass through profit.
11. «Loans to customers» can be mostly bonds: read the loans on the page.
12. The tagged dividend can hold the coupon or what the minorities got, and a «buyback» can be for the staff's pay.

## What not to compare

Two banks' printed ROTE, efficiency, bad-loan ratio or LCR when their definitions or bases differ; capital under
transitional rules with capital under full ones; risk-weighted assets or CET1 across 2024 and 2025 (CRR3); anything
across a merger or a sale.

## Said in the prose with a passage, not measured

Rate sensitivity, MREL, leverage ratio, stages 1 and 2, sectors and countries, wholesale maturities, legal cases.
A bank's ESEF series starts around 2020: it shows no credit cycle, and the note says so.

## What the interrogation will ask

Who gets the coupon, and is every issue in it; does each definition match its figure; what the profit would be with
the worst cost of risk seen and with rates 100 points lower by the bank's own table; where the levies are, and whether
any moved; how much of the bonds is hedged; what part of the deposits is insured and what the ten largest depositors
hold; how many loans were refinanced; whether the CET1 is transitional; whether the Pillar 3 was published again; how
large the adjustment for high inflation is; what the parent receives from its subsidiaries.

## The five lenses

- **Graham:** the record of profit and dividends, growth of the recomputed EPS, PER, price to tangible book. Size by
  sales, the current ratio and long-term debt do not apply, never «no cumple», and no other threshold is invented.
- **Lynch:** what kind of company it is, and whether loans grow ahead of the market.
- **Dorsey:** the cost of deposits against the central bank's rate, switching costs, low costs. Size alone is no moat.
- **Buffett, Munger, Fisher:** return on assets before leverage, who lends and how they are paid, candour on bad
  loans. No fair multiple is given.

## The note

Take the pieces of `templates/note-bank.md`, delete the markers of the tables fcf_bridge and compare, and give
`valor report-tables` no `--peers`, `--fcf-window` or `--lynch`. `valor check-note` refuses, for a bank: an efficiency, bad-loan ratio, CET1, ROTE or LCR with no
passage of its definition or basis in the same paragraph (`figure_without_basis`); the price to tangible book without
the ROTE beside it (`price_without_rote`); two years of a figure across a break (`break_crossed`); and a figure ruled out
for a bank (`metric_ruled_out`). The two judgements are
`[juicio: banca.provisiones=<prudentes|justas|insuficientes|no_lo_se>; fuentes: <ids>]` and
`[juicio: banca.depositos=<estables|mixtos|volatiles|no_lo_se>; fuentes: <ids>]`.
```

- [ ] **Step 4: The steps of the skill**

Modify `plugin/skills/value-analyst/SKILL.md`:

```diff
@@ -88,9 +88,10 @@ Each step names the command it runs; the fields and codes written after a comman
      with the same name. (`fetch` of an ambiguous name answers the error `ambiguous` (exit code 2).)
    - Once Josemi has chosen an SEC registrant, run `valor find <TICKER>` of the chosen one: with three
      candidates or fewer, `candidates[].in_scope` comes. If it is false, or `fetch` answers
-     `out_of_scope` (exit code 3), stop and say why: banks, insurers, funds and US property companies are
-     out of scope, and `--kind` does not bring them in (for an ESEF filer `fetch` says it from the bank or
-     insurer elements of its own statements).
+     `out_of_scope` (exit code 3), stop and say why: insurers, funds, US property companies and banks outside the
+     EU's ESEF register are out of scope (for an ESEF filer `fetch` says it from the bank or insurer elements of
+     its own statements). A European lender is the exception: the refusal names it and step 2 says how it comes in.
+     `--kind general` never lifts it.
 2. **Fetch twelve years.** `valor fetch <TICKER> --years 12` for an SEC registrant. For an ESEF filer
    `valor fetch <LEI> --years 12 --ticker <exchange ticker>` the first time (by its LEI or by one of its
    ISINs; `--ticker` names the company in the report, `--isin` records the ISIN of the share and GLEIF
@@ -166,6 +167,12 @@ Each step names the command it runs; the fields and codes written after a comman
    `kind_not_ready` today, so stop and say so. Answer `--kind general --kind-reason "…"` only for a group whose
    stakes serve its own business.
 
+   **A bank.** When the refusal of an ESEF `fetch` names a bank, read `references/bank.md` now, then answer
+   `valor fetch <LEI> --kind bank --kind-reason "<pasaje y página>"`, the reason in Spanish. It is stored as a
+   candidate: record its figures as that guide says. Until the four of them are there, `valor metrics` and the
+   other figure commands stop with `bank_check_pending`, which names what is missing; with them,
+   `kind_not_ready` and `bank_with_insurer` are companies this version does not answer: stop and tell Josemi.
+
    **A later half-year.** The register of an ESEF company holds annual reports, and `valor report-tables`
    gives a `latest_note` that, whatever its words, only means that none is stored. Look on the investors' page
    of the company for an interim report later than the last annual report, and import it as
@@ -288,6 +295,9 @@ Each step names the command it runs; the fields and codes written after a comman
      `valor share-count remove <id>`, `valor own-cash <TICKER> remove <id>` or
      `valor printed-measure <TICKER> remove <id>`; after an override or a reading, `valor fetch <TICKER>` again (an ESEF filer: its LEI or
      that ticker), and after any of them `valor report-tables` again.
+   - **A bank, before `valor report-tables`.** Record what `references/bank.md` lists, two years, in the three
+     groups it gives. It is done when `valor metrics <TICKER>` shows no gap in the latest year that a record could
+     close.
    - PDF years: the answer of `valor gaps` has a `pdf` part with what the PDF import quarantined
      (`pdf.quarantine`, each with its `check` and `why`), what stays `pdf.unverified`, the years only one report
      backs (`pdf.single_year`) and the printed labels no chart line names (`pdf.label_not_mapped`). Handle them
@@ -301,8 +311,8 @@ Each step names the command it runs; the fields and codes written after a comman
    in step 5 with `--fcf-window` and `--lynch cyclical`. The window widens the range printed beside the
    yield on the first page, adds to that row a note that says the company was analysed as a cyclical (the
    range cells carry J) and sets the window of `fcf_cash_means`; it no longer chooses the figure the yield
-   is made of. For a property company pass neither `--fcf-window` nor `--lynch` (one is refused without the
-   other): its free cash flow is not used, and the category goes only in the note.
+   is made of. For a property company or a bank pass neither `--fcf-window` nor `--lynch` (one is refused
+   without the other): its free cash flow is not used, and the category goes only in the note.
    - The «FCF normalizado» is one figure per fiscal year. It starts from the consolidated net profit;
      adds back the depreciation and amortisation and the impairments of non-current assets; takes out the
      gains on disposals (a loss is added back), the result of discontinued operations and the
@@ -361,6 +371,8 @@ Each step names the command it runs; the fields and codes written after a comman
    look at them first-hand: `valor graham <TICKER>` (`criteria`, `passed` out of `of`; the criteria it
    cannot cover are «no lo sé») and `valor compare <TICKER> <PEER>...` (`rows`; a peer in `not_covered` has no
    data: say so and replace it).
+   A bank is not compared yet either: run `valor report-tables <TICKER> --run "<run file>"` without `--peers`,
+   name three to five banks and why, and write section 8 from quoted passages of their reports.
    A property company is not compared yet: with `property_owner` or `developer` in the kind, run
    `valor report-tables <TICKER> --run "<run file>"` without `--peers`, and no `valor compare` (both answer
    `kind_not_comparable`). Still name three to five competitors and why, and write section 8 from quoted
```

Modify `plugin/skills/value-analyst/references/research.md`:

```diff
@@ -102,6 +102,8 @@ The keys and their values (`valor.judgements.KEYS`):
 - `inmuebles.valoracion`, `inmuebles.deuda`, `inmuebles.reparto` (a property owner) and `promotora.ciclo`,
   `promotora.suelo`, `promotora.caja` (a developer; a company that does both takes the six): `favorable`,
   `desfavorable`, `mixta`, `no_lo_se`.
+- `banca.provisiones` (`prudentes`, `justas`, `insuficientes`, `no_lo_se`) and `banca.depositos` (`estables`,
+  `mixtos`, `volatiles`, `no_lo_se`): the two of a bank's note and of no other.
 - `limite.financiera_cautiva`: `material`, `no_material`, `no_lo_se` (a captive finance arm that distorts
   leverage and EV; read in the segment note of the annual report, an A source).
 
```

Modify `plugin/skills/value-analyst/references/printed-measures.md`:

```diff
@@ -184,7 +184,7 @@ A bank and an insurer are not analysed yet. Their shared measures are already in
 
 ## A bank's figures
 
-Every one of them takes `--perimeter group`:
+What each means and where it is printed is in `references/bank.md`. Every one of them takes `--perimeter group`:
 
 - Check and result: `customer_loans` (net, without bonds), `net_interest_income`, `gross_income`, `loan_impairment` (only
   when the tag is missing or wrong), `operating_costs`, `regulatory_charges`, `rote_printed`, `efficiency_printed`.
```

- [ ] **Step 5: Run the tests**

Run: `$T tests/test_skill_bank.py tests/test_skill_contract.py tests/test_no_commands_printed.py && .venv/bin/ruff check src tests`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add plugin tests
git commit -m "feat(skill): how to analyse a bank"
```

## Task 12 (2b): The note template of a bank

**Files:**
- Modify: `plugin/skills/value-analyst/SKILL.md`
- Create: `plugin/skills/value-analyst/templates/note-bank.md`
- Test (modify): `tests/test_skill_bank.py`

**Interfaces:**
- Consumes: `valor.delivery.check_template`, the references `metric.bank_*` and the judgement keys of Task 10.
- Produces: `templates/note-bank.md` with its four pieces; the pointer in `SKILL.md`.

- [ ] **Step 1: Write the failing test**

Modify `tests/test_skill_bank.py`:

```diff
@@ -2,9 +2,60 @@
 
 from __future__ import annotations
 
+import json
+
+from esef_support import LEI
+from test_kind_cli import run as kind_run
+from test_realestate import property_company
 from test_skill_plan10 import SKILL, flat
+from test_skill_real_estate import sentences, with_pieces
+from test_skill_template import fill
+
+from valor import cli, kinds
+from valor.cli import main
+from valor.delivery import Delivery, check_template
+from valor.judgements import BUSINESS_KEYS
+
+GUIDE = SKILL / "references" / "bank.md"
+PIECES = SKILL / "templates" / "note-bank.md"
+
+
+def test_no_long_sentence_of_the_bank_files_is_in_another_file_of_the_skill():
+    for new in (GUIDE, PIECES):
+        for other in SKILL.rglob("*.md"):
+            if other != new:
+                assert not sentences(new) & sentences(other), (new.name, other.name)
 
 
 def test_the_guide_is_read_where_the_bank_is_named():
     step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
     assert "read `references/bank.md` now" in step and "--kind bank --kind-reason" in step
+    assert "templates/note-bank.md" in flat(SKILL / "SKILL.md")
+
+
+def test_a_note_made_of_the_template_and_the_bank_pieces_passes_the_checks(capsys, tmp_path, monkeypatch):
+    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+    monkeypatch.setitem(cli.KIND_CHECKS, "bank", lambda ctx, company: [])
+    property_company(tmp_path, owned=5, inventories=0)
+    code, out = kind_run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
+    assert code == 0, out
+    path = tmp_path / "bank.json"
+    code, out = kind_run(capsys, tmp_path, "report-tables", LEI, "--run", str(path))
+    assert code == 0, out
+    saved = json.loads(path.read_text(encoding="utf-8"))
+    saved["judgements"]["restatements"] = []
+    path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
+    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
+                       PIECES.read_text(encoding="utf-8"))
+    written = fill(note, saved)
+    for key in BUSINESS_KEYS["bank"]:
+        assert f"[juicio: {key}=no_lo_se]" in written, key
+    assert written.count("{{valor-table:metrics_bank") >= 1
+    written_to = path.with_suffix(".md")
+    written_to.write_text(written, encoding="utf-8")
+    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}
+    assert main(["render-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
+    assert main(["check-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
+    result = Delivery()
+    check_template(written_to.read_text(encoding="utf-8"), saved, result)
+    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]
```

- [ ] **Step 2: Run it and see it fail**

Run: `$T tests/test_skill_bank.py`

Expected: FAIL, `FileNotFoundError` on `templates/note-bank.md`.

- [ ] **Step 3: The pieces**

Create `plugin/skills/value-analyst/templates/note-bank.md`:

```markdown
What the note of a bank adds to `note.md`: the piece under «Resumen» replaces one line, and the others are added at
the foot of their section with the heading they carry. Nothing written here in English goes into the note.

In section 4 the return on capital is here the ROTE with its two parts. A row the general tables leave out by rule
stays as it is. Delete the lines of the tables fcf_bridge and compare. In section 5 the criteria that
say «No aplicable» are said as such, never as failed. In «Último periodo» of the summary the change of EBIT does not
exist: give the change of the net interest income, quoted from the interim report.

**Resumen**, in place of the line «De qué depende»:

De qué depende: <<en una o dos frases: qué tiene que pasar con los tipos y con la morosidad para que el banco siga ganando lo que gana, y el dato que avisaría primero>>.

**Section 1**

### De qué vive: el margen y los tipos

<<De dónde sale el ingreso: margen de intereses, comisiones y lo demás; a quién presta y a qué plazo; de qué países. Qué parte de los créditos es a tipo variable y qué dice el propio banco que pasa con el margen si los tipos bajan cien puntos, con su pasaje y su base. Lo que cuesta el depósito frente al tipo del banco central. Ninguna cifra de este apartado va sin su referencia o sin su [dato: id, lugar; «pasaje»].>>

**Section 4**, after the general tables

### El banco, año a año

{{valor-table:metrics_bank}}

{{valor-table:printed_measures}}

<<La rentabilidad y de dónde sale: qué parte es de la rentabilidad de los activos y qué parte del apalancamiento, y en qué momento de los tipos se logró.>>

### Los créditos: qué puede salir mal

<<Sectores y países donde se concentra, préstamos refinanciados, adjudicados, litigios, lo que el banco provisiona frente a lo que ha llegado a perder en el peor año visto; la serie no cubre una crisis de crédito si no llega antes de 2015.>> [juicio: banca.provisiones=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: <<ids>>]

### Los depósitos y la liquidez

<<Quién deposita, qué parte está asegurada, lo que pesan los diez mayores, el recurso a mercados mayoristas y sus vencimientos, y la pérdida latente de los bonos frente al capital, con sus coberturas.>> [juicio: banca.depositos=<<estables|mixtos|volatiles|no_lo_se>>; fuentes: <<ids>>]

### El capital y lo que llega al accionista

<<El capital exigido y el margen sobre él, con las reglas y la fecha; los AT1 y quién cobra antes que el accionista; las tasas y los fondos de garantía, dónde se apuntan y si alguno cambió de sitio; lo pagado en dividendos y recompras frente al beneficio.>>
```

Modify `plugin/skills/value-analyst/SKILL.md`:

```diff
@@ -399,8 +399,8 @@ Each step names the command it runs; the fields and codes written after a comman
      limite.financiera_cautiva=material; fuentes: <accession of the filing>]` and in «Lo que no sé». If the
      segment note shows none, `no_material`; if you cannot tell, `no_lo_se`.
 7. **Assemble and render.** Copy `templates/note.md` to the note. For a property company add the pieces of
-   `templates/note-property-owner.md`, and with a developer those of `templates/note-homebuilder.md` too, each
-   where its heading says and each table once. Fill every `<<...>>` except the ones
+   `templates/note-property-owner.md`, and with a developer those of `templates/note-homebuilder.md` too; for a
+   bank those of `templates/note-bank.md`; each where its heading says and each table once. Fill every `<<...>>` except the ones
    that start «tras el interrogatorio»: those wait for step 9. The favourable reading of «Dos lecturas» is
    not one of them: it is written now, so that the audit copies carry it and the auditors question it like
    the rest. Then `valor render-note "<note>" "<run
```

- [ ] **Step 4: Run the tests**

Run: `$T tests/test_skill_bank.py tests/test_skill_template.py && .venv/bin/ruff check src tests`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugin tests
git commit -m "feat(skill): the note of a bank"
```

## Task 13 (2b): The auditors' theses for a bank

**Files:**
- Modify: `plugin/agents/value-auditor-fable.md`
- Modify: `plugin/agents/value-auditor-opus.md`
- Modify: `plugin/agents/value-auditor-sonnet.md`
- Test (modify): `tests/test_skill_bank.py`

**Interfaces:**
- Consumes: the groups `check_result`, `credit`, `capital_funding` of `kinds.BANK_GROUPS`.
- Produces: the four contrary theses A to D in the three auditors, the same text in each.

- [ ] **Step 1: Write the failing test**

Modify `tests/test_skill_bank.py`:

```diff
@@ -3,6 +3,7 @@
 from __future__ import annotations
 
 import json
+from pathlib import Path
 
 from esef_support import LEI
 from test_kind_cli import run as kind_run
@@ -16,6 +17,7 @@ from valor.cli import main
 from valor.delivery import Delivery, check_template
 from valor.judgements import BUSINESS_KEYS
 
+ROOT = Path(__file__).resolve().parents[1]
 GUIDE = SKILL / "references" / "bank.md"
 PIECES = SKILL / "templates" / "note-bank.md"
 
@@ -33,6 +35,12 @@ def test_the_guide_is_read_where_the_bank_is_named():
     assert "templates/note-bank.md" in flat(SKILL / "SKILL.md")
 
 
+def test_each_auditor_has_the_four_theses_of_a_bank():
+    for name in ("sonnet", "opus", "fable"):
+        said = flat(ROOT / "plugin" / "agents" / f"value-auditor-{name}.md")
+        assert "For `bank`:" in said and "the CET1 transitional" in said, name
+
+
 def test_a_note_made_of_the_template_and_the_bank_pieces_passes_the_checks(capsys, tmp_path, monkeypatch):
     monkeypatch.setattr(kinds, "NOT_READY", frozenset())
     monkeypatch.setitem(cli.KIND_CHECKS, "bank", lambda ctx, company: [])
```

- [ ] **Step 2: Run it and see it fail**

Run: `$T tests/test_skill_bank.py`

Expected: FAIL, the auditor agents have no theses `For \`bank\`:`.

- [ ] **Step 3: The three auditors**

Modify `plugin/agents/value-auditor-fable.md`:

```diff
@@ -54,12 +54,24 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `bank`, `property_owner` or
 `developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
 
+For `bank`:
+
+1. The return comes from leverage and from a good moment for rates.
+2. Losses are below what these loans will cost, and refinancing or provisions hide it.
+3. The capital or the funding is weaker than its ratio says.
+4. Growth was bought with cheap loans, concentration or a purchase.
+
+And ask of a bank, where the note is silent: who gets the coupon of each AT1; does each definition match its figure;
+what would the profit be with the worst cost of risk seen and with rates 100 points lower; did a levy move; how much of
+the bonds is hedged and what part of the deposits is insured; is the CET1 transitional, and was the Pillar 3 published
+again?
+
 For `property_owner`:
 
 1. The appraisal lags the market, and the sales of the year show it.
```

Modify `plugin/agents/value-auditor-opus.md`:

```diff
@@ -54,12 +54,24 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `bank`, `property_owner` or
 `developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
 
+For `bank`:
+
+1. The return comes from leverage and from a good moment for rates.
+2. Losses are below what these loans will cost, and refinancing or provisions hide it.
+3. The capital or the funding is weaker than its ratio says.
+4. Growth was bought with cheap loans, concentration or a purchase.
+
+And ask of a bank, where the note is silent: who gets the coupon of each AT1; does each definition match its figure;
+what would the profit be with the worst cost of risk seen and with rates 100 points lower; did a levy move; how much of
+the bonds is hedged and what part of the deposits is insured; is the CET1 transitional, and was the Pillar 3 published
+again?
+
 For `property_owner`:
 
 1. The appraisal lags the market, and the sales of the year show it.
```

Modify `plugin/agents/value-auditor-sonnet.md`:

```diff
@@ -54,12 +54,24 @@ then and the run is today's: ask about what `judgements` of the run holds now, n
   never with an environment assignment, a cd, ls or cat: the permission rule only covers commands that
   start with `valor`, and anything else is refused. Read, Grep and Glob are for looking at files.
 
-**When the run says the kind.** Only if the run file has `kind` and its `kind` is `property_owner` or
+**When the run says the kind.** Only if the run file has `kind` and its `kind` is `bank`, `property_owner` or
 `developer`; otherwise skip this paragraph and its lists: nothing in it applies. Try one of the theses of the
 list of that `kind` against the note before settling on your contrary thesis, which stays yours: A
 (`value-auditor-sonnet`) the first, B (`value-auditor-opus`) the second, C (`value-auditor-fable`) the
 third; the fourth is for whoever finds it stronger.
 
+For `bank`:
+
+1. The return comes from leverage and from a good moment for rates.
+2. Losses are below what these loans will cost, and refinancing or provisions hide it.
+3. The capital or the funding is weaker than its ratio says.
+4. Growth was bought with cheap loans, concentration or a purchase.
+
+And ask of a bank, where the note is silent: who gets the coupon of each AT1; does each definition match its figure;
+what would the profit be with the worst cost of risk seen and with rates 100 points lower; did a levy move; how much of
+the bonds is hedged and what part of the deposits is insured; is the CET1 transitional, and was the Pillar 3 published
+again?
+
 For `property_owner`:
 
 1. The appraisal lags the market, and the sales of the year show it.
```

- [ ] **Step 4: Run the tests**

Run: `$T tests/test_skill_bank.py tests/test_skill_agents.py tests/test_skill_real_estate.py tests/test_skill_contract.py && .venv/bin/ruff check src tests`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugin tests
git commit -m "feat(skill): the auditors' theses against a bank"
```

## Task 14 (2b): Description and versions

**Files:**
- Modify: `.claude-plugin/marketplace.json`
- Modify: `plugin/.claude-plugin/plugin.json`
- Modify: `plugin/skills/value-analyst/SKILL.md`
- Modify: `plugin/skills/value-analyst/contract.toml`
- Test (modify): `tests/test_skill_bank.py`
- Test (modify): `tests/test_skill_real_estate.py`

**Interfaces:**
- Produces: the skill's description covers lending banks; contract `2026.10`; plugin `0.6.0`.

- [ ] **Step 1: Write the failing tests**

Modify `tests/test_skill_bank.py`:

```diff
@@ -5,6 +5,7 @@ from __future__ import annotations
 import json
 from pathlib import Path
 
+import pytest
 from esef_support import LEI
 from test_kind_cli import run as kind_run
 from test_realestate import property_company
@@ -20,6 +21,7 @@ from valor.judgements import BUSINESS_KEYS
 ROOT = Path(__file__).resolve().parents[1]
 GUIDE = SKILL / "references" / "bank.md"
 PIECES = SKILL / "templates" / "note-bank.md"
+DESCRIPTION = "European banks that live from lending"
 
 
 def test_no_long_sentence_of_the_bank_files_is_in_another_file_of_the_skill():
@@ -29,6 +31,13 @@ def test_no_long_sentence_of_the_bank_files_is_in_another_file_of_the_skill():
                 assert not sentences(new) & sentences(other), (new.name, other.name)
 
 
+@pytest.mark.parametrize("path", [SKILL / "SKILL.md", ROOT / "plugin" / ".claude-plugin" / "plugin.json",
+                                  ROOT / ".claude-plugin" / "marketplace.json"], ids=lambda p: p.name)
+def test_the_description_takes_in_a_bank_that_lends(path):
+    said = path.read_text(encoding="utf-8")
+    assert DESCRIPTION in said and "is not a bank" not in said
+
+
 def test_the_guide_is_read_where_the_bank_is_named():
     step = flat(SKILL / "SKILL.md", "2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
     assert "read `references/bank.md` now" in step and "--kind bank --kind-reason" in step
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

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_skill_bank.py tests/test_skill_real_estate.py`

Expected: FAIL, the description of the skill does not name «European banks that live from lending».

- [ ] **Step 3: Implement**

Modify `plugin/skills/value-analyst/SKILL.md`:

```diff
@@ -1,6 +1,6 @@
 ---
 name: value-analyst
-description: Analyse a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
+description: Analyse a listed company that is not an insurer or a fund, European banks that live from lending and European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
 ---
 
 # value-analyst
```

Modify `plugin/skills/value-analyst/contract.toml`:

```diff
@@ -9,7 +9,7 @@
 # codes of that entry: a code is looked for in them and nowhere else, so to add a code the engine gains
 # later it is one word in `errors` (or in `codes` below).
 
-version = "2026.9"
+version = "2026.10"
 
 # A global option, given before the command (`valor --copy <audit copy> <command> ...`): the auditors' way to the
 # read-only commands, because the permission rule of a headless session only covers commands that start with
```

Modify `plugin/.claude-plugin/plugin.json`:

```diff
@@ -1,6 +1,6 @@
 {
   "name": "value-analyst",
-  "version": "0.5.0",
-  "description": "Value-investing analysis of a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict.",
+  "version": "0.6.0",
+  "description": "Value-investing analysis of a listed company that is not an insurer or a fund, European banks that live from lending and European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict.",
   "author": {"name": "JMcordobamendez"}
 }
```

Modify `.claude-plugin/marketplace.json`:

```diff
@@ -5,7 +5,7 @@
     {
       "name": "value-analyst",
       "source": "./plugin",
-      "description": "Value-investing analysis of a listed company that is not a bank, an insurer or a fund, European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict."
+      "description": "Value-investing analysis of a listed company that is not an insurer or a fund, European banks that live from lending and European property companies (SOCIMIs, owners, developers with rented property) with an ESEF report included, on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict."
     }
   ]
 }
```

- [ ] **Step 4: Run the tests**

Run: `$T tests/test_skill_bank.py tests/test_skill_real_estate.py tests/test_skill_contract.py tests/test_skill_plan10.py && .venv/bin/ruff check src tests`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugin .claude-plugin tests
git commit -m "chore(skill): banks that live from lending, contract 2026.10, plugin 0.6.0"
```

## Task 15 (2b): `--kind bank` is answered

One line of code. Everything that said «not yet» says it of insurers only.

**Files:**
- Modify: `README.md`
- Modify: `src/valor/kinds.py`
- Test (modify): `tests/test_bank_cli.py`
- Test (modify): `tests/test_esef_scope.py`
- Test (modify): `tests/test_kind_cli.py`
- Test (modify): `tests/test_kinds.py`
- Test (modify): `tests/test_realestate.py`
- Modify: `tools/mutations.toml` (rows `bank-15`)

**Interfaces:**
- Produces: `kinds.NOT_READY == {"insurer"}`.

- [ ] **Step 1: Change what the tests expect**

Modify `tests/test_bank_cli.py`:

```diff
@@ -32,8 +32,8 @@ def page_file(tmp_path):
     return path
 
 
-def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeypatch):
-    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
+def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path):
+    assert kinds.NOT_READY == {"insurer"}  # --kind bank is answered
     property_company(tmp_path, owned=5, inventories=0)
     code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
     assert code == 0, out
```

Modify `tests/test_kinds.py`:

```diff
@@ -41,7 +41,7 @@ def test_a_kind_with_measures_of_its_own_says_its_names_and_three_groups(kind, n
 
 
 def test_the_two_financial_kinds_are_candidates_with_their_own_refusal_and_are_not_open():
-    assert kinds.NOT_READY == {"bank", "insurer"} and kinds.FINANCIAL == ("bank", "insurer")
+    assert kinds.NOT_READY == {"insurer"} and kinds.FINANCIAL == ("bank", "insurer")
     assert [kinds.spec(k).pending_code for k in kinds.FINANCIAL] == ["bank_check_pending",
                                                                      "insurer_check_pending"]
     assert kinds.spec("bank").qualifiers == ("perimeter",) and not kinds.spec("insurer").qualifiers
```

Modify `tests/test_kind_cli.py`:

```diff
@@ -59,7 +59,6 @@ def test_an_answer_that_changes_the_kind_is_not_announced_as_a_change(capsys, tm
 
 @pytest.mark.parametrize(("options", "error"), [
     (("--kind", "developer", "--kind-reason", "r"), "kind_not_ready"),
-    (("--kind", "bank", "--kind-reason", "r"), "kind_not_ready"),
     (("--kind", "insurer", "--kind-reason", "r"), "kind_not_ready"),
     (("--kind", "bank"), "usage"),
     (("--kind", "bank", "--also", "developer", "--kind-reason", "r"), "kind_refused"),
```

Modify `tests/test_realestate.py`:

```diff
@@ -227,7 +227,6 @@ def test_the_answer_of_the_options_of_fetch(args, expected):
     (("auto", "developer", None), "kind_refused"),
     (("property_owner", "property_owner", "r"), "kind_refused"),
     (("developer", "developer", "r"), "kind_refused"),
-    (("bank", None, "r"), "kind_not_ready"),
     (("insurer", None, "r"), "kind_not_ready"),
     (("bank", "developer", "r"), "kind_refused"),
     (("bank", None, ""), "usage"),
```

Modify `tests/test_esef_scope.py`:

```diff
@@ -128,7 +128,8 @@ def test_finecobank_is_refused_before_anything_is_stored(tmp_path):
         fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "d", *load_ifrs(), lei, name="FinecoBank")
     assert str(refused.value) == (
         "FinecoBank is a financial company (bank: ifrs-full:DepositsFromCustomersAtAmortisedCost is "
-        "87.0 % of Assets at 2025-12-31): banks and insurers are out of scope in phase 1")
+        "87.0 % of Assets at 2025-12-31): if it is a lender, run valor fetch again with --kind bank and "
+        "--kind-reason")
     assert store.companies() == []
 
 
```

- [ ] **Step 2: Run them and see them fail**

Run: `$T tests/test_bank_cli.py tests/test_kinds.py tests/test_esef_scope.py`

Expected: FAIL, `assert frozenset({'bank', 'insurer'}) == {'insurer'}`.

- [ ] **Step 3: Open it**

Modify `src/valor/kinds.py`:

```diff
@@ -17,7 +17,7 @@ HOLDING = "holding"  # a candidate of the sum of the parts: never the kind of a
 BANK, INSURER = "bank", "insurer"
 FINANCIAL = (BANK, INSURER)
 # No command is answered one of these yet. The plan that opens a kind takes it out; a test empties the set.
-NOT_READY: frozenset[str] = frozenset({BANK, INSURER})
+NOT_READY: frozenset[str] = frozenset({INSURER})
 # ``--kind`` also takes these, and answers ``kind_not_ready``: no plan opens them (spec of insurers, A).
 LATER_INSURERS = ("reinsurer", "composite")
 
```

Modify `README.md`:

```diff
@@ -194,7 +194,8 @@ until plan 7; quotes of European shares are given by hand; standard IFRS concept
 not listed as gaps (only extensions are); the IFRS candidate names were written from the IFRS taxonomy and
 are proved on the frozen data of Task 21 (Inditex, Diageo and Unilever, captured 2026-11-02, 44 figures
 checked by hand). A company outside the SEC whose own statements tag bank, insurer
-or property elements is read as financial and stops the analysis; an industrial with a captive finance arm
+or property elements is read as financial and stops the analysis, unless it is a lender fetched with
+`--kind bank`; an industrial with a captive finance arm
 that tags bank elements is a known false positive, with no override. `--primary` needs `--sec` (otherwise
 a usage error, exit 1), and a ticker held by two ESEF companies is `ambiguous` at `fetch`: use the LEI.
 When the `--ticker` of an ESEF company is the SEC ticker, `fetch <LEI> --sec <TICKER>` makes the ticker
```

- [ ] **Step 4: Run the tests and ruff**

Run: `$T tests/test_bank_cli.py tests/test_bank_gate.py tests/test_kinds.py tests/test_kind_cli.py tests/test_kind_pending.py tests/test_realestate.py tests/test_esef_scope.py tests/test_skill_bank.py tests/test_report_baseline.py && .venv/bin/ruff check src tests`

Expected: PASS. Then the controller runs the whole suite.

- [ ] **Step 5: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "bank-15"
file = "src/valor/kinds.py"
old = 'NOT_READY: frozenset[str] = frozenset({INSURER})'
new = 'NOT_READY: frozenset[str] = frozenset({BANK, INSURER})'
tests = ["tests/test_bank_cli.py"]
note = "--kind bank is answered"
```

Run: `.venv/bin/python tools/mutate.py --task bank-15`

Expected: 1 of 1 rows KILLED.

- [ ] **Step 6: Commit**

```bash
git add src tests README.md tools/mutations.toml
git commit -m "feat: banks that live from lending are analysed"
```

- [ ] **Step 7: The notes of the spec (by the controller, with Josemi's data)**

The spec's end of phase 2 is that ING, Bankinter and Unicaja have a note. It is not a step of an implementer:
report that the engine is open and stop.

## Review focus

The inputs most likely to be met and least likely to be thought of. Each has a test in the task that owns it; a
reviewer should try to break these first.

1. **A closing nobody answered, or a tag that gives two values.** The mean is not taken over the closing that is
   left, and the conflict is not resolved by picking one (Task 4, `test_a_closing_without_an_answer_is_never_averaged`,
   `test_two_tags_that_disagree_are_a_gap`, `test_a_tag_in_conflict_is_a_gap`).
2. **A merger in the middle of the series.** No average, no growth and no sentence that compares the two years; the
   figures per share stay (Tasks 4 and 9, `test_no_average_across_a_merger`,
   `test_the_figures_per_share_stay_across_a_merger`, `test_no_sentence_compares_two_years_across_a_merger`; Task 10,
   `test_two_years_across_a_break_are_not_compared`).
3. **A denominator that is zero or under it.** A tangible book under zero gives no return and no leverage, and a
   gross income that is not positive is refused, not divided (Tasks 4 and 5,
   `test_a_tangible_book_under_zero_gives_no_return_and_no_leverage`,
   `test_a_gross_income_that_is_not_positive_is_refused_not_divided`).
4. **The parent's figure, or a figure with no perimeter.** It is not read, not listed and not quoted as the group's
   (Tasks 4, 7 and 9, `test_a_record_without_perimeter_is_not_read`,
   `test_a_figure_of_a_parent_only_document_needs_the_passage_of_the_group`,
   `test_a_solo_record_is_not_read_nor_listed`).
5. **A levy with no amount, or with no place.** The ratio says «al menos» or «como mucho», or is a gap; it is never
   computed as if the levy were nil (Tasks 3 and 4, `test_unquantified_is_refused_where_it_says_nothing`,
   `test_an_unquantified_charge_says_at_least_and_at_most`,
   `test_a_charge_with_no_place_leaves_the_ratio_without_charges_open`).

## Later phases

- **Phase 3, banks with an insurer** (CaixaBank, KBC): the insurer inside as `conditions`, its lines apart from the
  banking ones, the capital perimeter that leaves it out, IFRS 17 as a break for them alone, and the 15 % refusal of
  Task 5 replaced by their own route.
- **Phase 4, banks that live on fees** (FinecoBank, Renta 4): client assets, net flows, fee over assets; the 50 %
  rule of Task 5 stops being a refusal for them.
- **Phase 5, the peers table** of banks: until then `report-tables --peers` is not given for a bank.
- **Not in this plan, and seen while writing it:**
  - `register-print` prints a whole annual report in tens of minutes and several hundred MB per 20 blocks. A way to
    print only the blocks asked for would break «page = block» of the spec, so it is not done.
  - No engine reference points at the definition of a measure: rule 8 of `check-note` takes a passage or a verified
    figure of the same paragraph as the definition (ruling 17).
  - A way for the engine to learn of a merger without the session.
