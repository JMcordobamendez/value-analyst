# value-analyst: sum of the parts, phases 0 and 1

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer and one
> reviewer per task). Steps use checkbox (`- [ ]`) syntax.

**Goal:** close the holes of phase 0 (holding candidate, unsupported countries, leases nobody tagged) and give
a general company the table «Las partes y lo que paga el precio» (phase 1), so that Prosegur 2025 has its
table with the figures of the spec.

**Spec:** `docs/superpowers/specs/2026-12-26-sum-of-parts-design.md` (sections A, B, C, E, F, H, Acceptance,
Phases). Not in this plan: the kind `holding` itself (G, phase 2), segments with peers (D, phase 3), «Hoy»
(phase 4).

**Architecture:** two new record tables in the store and three new modules. `valor/stakes.py` says when a
balance sheet looks like a holding's and keeps the balance lines no chart line holds. `valor/parts.py` is the
record (`valor group-part`): it checks every figure and passage against the PDF and stores one row per part.
`valor/metrics/parts.py` is pure arithmetic: it takes the grids of the owner and of its consolidated
subsidiaries and the records, and returns one block. `report.py` prints that block as the table `sum_of_parts`;
the run, `check-note`, the interrogation and the audit copy read it as they read the other records.

**Tech stack:** Python 3.12, SQLite, PyMuPDF, pytest, ruff (110 columns).

## Before the first task

- [ ] `fix/unread-borrowings` is merged into `main`, and `main` is merged into `feat/sotp`. When this plan was
  last revised it had five commits (`0ecaddc`, `0abe54f`, `40eecd2`, `bc41137`, `dd80170`) on top of `1ffa2c1`
  and one more round of review fixes still uncommitted in its worktree. That round, on its own, moved the frozen
  reports of AAPL and DEO (`tests/test_report_baseline.py`; the committed five do not): its golden file must be
  generated again there, or the change undone, before the merge.
- [ ] A trial merge of `dd80170` into `feat/sotp` has one conflict, `tools/mutations.toml`: it is append-only,
  so both blocks of rows stay.
- [ ] After that merge, read again `blocks.leases`, `blocks.unread_leases`, `latest.py` (the lease gap of an
  interim), the reason families of the lease gaps in `reasons.py`, `mapping_ifrs.toml` and the version of
  `plugin/skills/value-analyst/contract.toml`. This plan assumes:
  - `leases(g, y)` returns the gap of `unread_leases(g, y)` when there is one (with the uncommitted round, after
    a first check, `no_balance_sheet_figures`). A tagged total with no current or non-current line is
    `lease_total_not_split`; a right-of-use asset under 0.1 % of the total assets (with the uncommitted round,
    and no lease payment or interest at or above it) is no gap; an interim balance inherits the gap of the last
    annual one. Task 1 puts the record **before** all of it, so a record closes the gap of the year it names;
    an interim keeps its own.
  - the reason text and the bullet of `SKILL.md` for `lease_liabilities_not_tagged` say that the amount cannot
    be recorded. Task 1 rewrites the bullet; the reason text is printed in frozen reports and stays (conflict
    11).
  - the mapping is `2026.12`; Task 2 makes it `2026.13`. Every stored IFRS company needs `valor fetch` again
    for 2026.12, and again for 2026.13: fetch once, after this branch is merged.
- [ ] `.venv/bin/python -m pytest -q` is green on the merged branch before Task 1.

## Global constraints

- TDD: the failing test first, seen failing for the stated reason.
- Every task closes with its own test files (the `Run:` line of its last step) and
  `.venv/bin/ruff check src tests`, not with the whole suite. The controller runs the whole suite after Task 4
  and after Task 12, in the background (30 to 40 minutes):
  `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q --basetemp=$HOME/.cache/sotp-test-all`.
  No golden file is edited by hand.
- A company with no records keeps its report **byte for byte** (`tests/test_report_baseline.py`). If a frozen
  company moves, stop and report it.
- Keys that the store, the run file and `contract.toml` have today keep their meaning.
- `tools/mutations.toml` is append-only: each task adds its rows under `task = "sotp-N"` and sees each of them
  killed with `.venv/bin/python tools/mutate.py --task sotp-N`. Each `old` text must appear exactly once in its
  file; if the code written differs from the plan's, change the row, not the code.
- Every new reason or note goes into `FAMILIES` (`reasons.py`).
- No printed sentence names a command (`tests/test_no_commands_printed.py`).
- Code, comments, commit messages in English; printed text in Spanish.
- No PDF and no large file in git: every PDF of a test is made by `tests/pdf_support.make_pdf`.
- No network and no pip in a task. Test data is synthetic, with the real figures where the spec gives them.
- A figure of the spec that the frozen files contradict: stop and report it.
- Migrations take the next free number when merged. This plan writes `SCHEMA_V10` (Task 1) and `SCHEMA_V11`
  (Task 5); if another branch took 10 first, renumber and keep the order.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`.

## Order

Everything in series, in the one worktree of `feat/sotp`, one task at a time and in the order of its number.
Phase 0 is Tasks 1 to 4 (`total_leases`, holding from ESEF, holding from a PDF, countries); phase 1 is Tasks 5
to 12 (record, its checks, formulas, closing lines, table and Prosegur, `check-note`, auditors, skill). Each
task consumes what the ones before it produce, and they share `cli.py`, `contract.toml` and
`tools/mutations.toml`.

## Sizes

| Task | What | Size |
|---|---|---|
| 1 | `total_leases`, zero and `--at-most` | medium |
| 2 | holding candidate from ESEF tags, `kind_not_ready` | medium |
| 3 | holding candidate from a PDF, `pdf-import --kind` | medium |
| 4 | `pdf_country_not_supported`, offshore seats | small |
| 5 | store, `valor group-part`, lender, core checks, `gaps` | large |
| 6 | own market value, subsidiaries, swapped names | large |
| 7 | formulas of C | medium |
| 8 | what the closing lines say | small |
| 9 | table, run, report, Prosegur acceptance | large |
| 10 | `check-note`, judgement, `VERDICT`, `check-pdf` | medium |
| 11 | interrogation and audit copy | medium |
| 12 | skill pages, templates, contract | medium |

## Decisions this plan takes that the spec does not

| # | Decision | Why |
|---|---|---|
| P1 | An `--at-most` record is stored with value 0 and the amount in a new column `at_most`. `blocks.leases`, and so every general figure, does **not** read it; only the net debt of the parts does, after the test of the spec. | The spec allows the zero only where it «would not change whether a discount is printed», which only the parts can test. A general EV must not take a silent zero. |
| P2 | `total_leases` is not recorded for a company whose figures are SEC XBRL (`usage`). | The record is «not inside total_debt», and the combined US GAAP debt concepts already hold the leases: a record on top would count them twice. `lease_liabilities_not_tagged` is an IFRS 16 gap, and the parts refuse SEC filers, so nothing needs the record there. |
| P3 | The fetch stores, for every ESEF company, `detail["balance_signs"]`: `InvestmentProperty`, `NoncurrentFinancialAssets`, `OtherNoncurrentFinancialAssets` and the fair-value lines (`stakes.STAKES`) by fiscal year, read without counting one twice (`stakes.financial_line`). Stored in phase 0 so that one re-fetch serves both phases. | The chart has no line for them, and phase 1 needs them for the fit of C and for «Siguen en libros» (the 47,3 of Prosegur). |
| P4 | Where a balance line of a `--held` is not tagged, the ceiling is what total assets leave after the lines that cannot hold it. | Same reason; a PDF company has no such tags. |
| P5 | The PDF holding test counts every balance **reading** of the non-stake lines, also those in quarantine. | A line quarantined as `no_check` (cash, in many reports) is still not a stake. With stored figures only, an ordinary PDF company would be asked and its report would stop. |
| P6 | `pdf-import --kind` accepts `general`, `holding` (`kind_not_ready`) and `auto`; `property_owner` and `developer` are `kind_refused`. | The property kinds need tagged figures that a PDF has not. |
| P7 | New options of `group-part`: `--issued` (shares issued by the part; value = issued × price × share), `--treasury` (with `--self`), `--settled-quote`, `--adjusted` and `--adjusted-name`. | The arithmetic of acceptance 1 and the closing line of E need them, and the spec names no option. |
| P8 | `--from` is required for `--held consolidated`; `--carrying` is required for every other part. | The engine computes the carrying amount of a subsidiary from its accounts; any other part with no carrying amount would be added on top of the equity. |
| P9 | A figure is «at the close» when a quotation on its page names the closing day (or «year-end»), and the quotation that prints the price (or the value) names no other date, nor «the date of exercise» and the like. | The only literal check that refuses the two examples of acceptance 9. |
| P10 | The table is printed with the marks of the other tables (½, J). | Every report table carries them. |
| P11 | The auditors' group `parts` is a mandatory kind `group_parts` (numbers 1 to 3), not a fourth entry of `GROUPS`. Only question 1 has `falls`. | `GROUPS` numbers the groups of printed measures; a part is another record. A «no respaldada» on «what would the reader wrongly conclude» must not force removing the parts. |
| P12 | The values of `partes.valoracion` are those of an assessment (`favorable`, `desfavorable`, `mixta`, `no_lo_se`); `lender none` asks for `no_material` and `lender unknown` for `no_lo_se`. | The spec names the key and says the note must agree, not with which words. |
| P13 | The filings of each subsidiary taken out with `--from` join the documents of the run. | Its figures are in the table, and question 1 says to read its report: it has to be a source the auditors have and the note can cite. |
| P14 | «vale», «valdría» and «debería valer» are refused when a number stands before «por acción» in the same sentence. | «Cada acción vale un voto» and the engine's «no dice lo que vale la acción» must pass. |
| P15 | A company, or a `--from`, whose figures are SEC XBRL or whose accounts are US GAAP gets `parts_not_for_sec_filer`. | The spec leaves them out (A, last row) and names no code. |
| P16 | `group-part` reuses three checks of `printed-measure` with its own codes (`group_part_negative`, `group_part_definition_not_text`) and adds `group_part_pdf_of_another_company`; `--name` and `--adjusted-name` take 120 characters at most. | A figure in parentheses would be recorded above zero, and another company's report would back a part. |
| P17 | A subsidiary whose own goodwill is not tagged is `part_goodwill_not_known`, a gap, even with `--group-goodwill`. | Untagged is not zero: the group's figure on top would count it twice. |
| P18 | Two closing lines beyond the spec: the company's own price of another class, and that the lines left in the books cannot be named when no line was read at fetch (a PDF-only company). | Silence would read as «nothing left» and as «all at a quoted price». |

---

### Task 1: `total_leases`, with zero and `--at-most`

**Files:**
- Modify: `src/valor/data/printed_measures.toml`
- Modify: `src/valor/printed.py` (`MeasureDef`, `PrintedMeasure`, `add_printed_measure`, `_write`, `_row`)
- Modify: `src/valor/store.py` (`SCHEMA_V10`, `MIGRATIONS`)
- Modify: `src/valor/metrics/blocks.py` (`TOTAL_LEASES`, `GENERAL_MEASURES`, `leases`)
- Modify: `src/valor/metrics/real_estate.py` (`recorded_figures`)
- Modify: `src/valor/cli.py` (`PRINTED_USAGE`, `PRINTED_OPTIONS`, parser, `cmd_report_tables` filter)
- Modify: `src/valor/report.py` (`_printed_row`), `src/valor/interrogation.py` (`_listed`)
- Modify: `plugin/skills/value-analyst/references/printed-measures.md`, `plugin/skills/value-analyst/contract.toml`,
  `plugin/skills/value-analyst/SKILL.md`
- Test: `tests/test_total_leases.py` (new); update `tests/test_printed.py` (catalogue), `tests/test_store.py`,
  `tests/test_store_v7.py`, `tests/test_store_v8.py` and `tests/test_store_v9.py` (schema number)

**Interfaces produced:**

```python
# blocks.py
TOTAL_LEASES = "total_leases"
GENERAL_MEASURES = (TOTAL_DEBT, TOTAL_LEASES)      # what a general company may record with printed-measure
# printed.py
MeasureDef.zero: bool; MeasureDef.at_most: bool
PrintedMeasure.at_most: Decimal | None             # entry key "at_most" only when set
add_printed_measure(..., at_most: str | None = None)
```

- [ ] **Step 1: write the failing tests**

`tests/test_total_leases.py`:

```python
"""``total_leases`` (spec of the sum of the parts, B): a record for leases nobody tagged, with zero and its
passage, and ``--at-most`` with the line that holds them."""

from dataclasses import replace
from decimal import Decimal

import pytest
from metric_support import facts_of
from pdf_support import make_pdf
from realestate_support import entry, printed
from test_printed import LEI, TODAY, facts, page

from valor.calc import Grid
from valor.metrics.blocks import leases
from valor.model import Source
from valor.printed import PrintedMeasureError, add_printed_measure, catalogue
from valor.store import Company, Store

PAGES = [page("Leases of the group in thousands of euros",
              ("Lease liabilities of the group", "136,052"),
              ("Other liabilities of the group", "314,000"),
              ("Deferred income of the group", "12,000")),
         page("Leases of the group at the end of the year",
              ("The group has no lease liabilities", None),
              ("No right of use asset is held by the group at all", None))]
OTHER = "Other liabilities of the group 314,000"
NONE_SAID = "The group has no lease liabilities"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Merlin", ticker="MRL", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "leases.pdf", PAGES)


def add(store, pdf, measure="total_leases", **changes):
    args = dict(company_id=LEI, measure=measure, fiscal_year=2025, pdf=pdf, facts=facts(), today=TODAY,
                reporting_currency="EUR", reason="no line of its own")
    return add_printed_measure(store, **(args | changes))


def test_the_catalogue_has_total_leases_beside_total_debt():
    found = catalogue()
    assert list(found)[:2] == ["total_debt", "total_leases"]
    leasing = found["total_leases"]
    assert leasing.group == "debt" and leasing.zero and leasing.at_most
    assert not found["total_debt"].zero and not found["total_debt"].at_most
    assert "not inside total_debt" in found["total_leases"].scope


def test_zero_is_accepted_with_its_passage(store, pdf):
    row = add(store, pdf, value="0", scale="units", page=2, quotes=[NONE_SAID])
    assert row.value == 0 and row.at_most is None and "at_most" not in row.as_entry()


def test_zero_still_needs_its_passage_on_the_page(store, pdf):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, value="0", scale="units", page=1, quotes=[NONE_SAID])
    assert caught.value.code == "printed_measure_quote_not_on_page"


def test_zero_of_any_other_measure_stays_refused(store, pdf):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, "total_debt", value="0", scale="units", page=2, quotes=[NONE_SAID])
    assert caught.value.code == "usage"


def test_at_most_is_stored_as_zero_with_the_line_that_holds_the_leases(store, pdf):
    row = add(store, pdf, at_most="314000", scale="thousands", page=1, quotes=[OTHER])
    assert row.value == 0 and row.at_most == Decimal("314000000")
    assert row.as_entry()["at_most"] == "314000000"
    assert row.printed[0].figure == "314000"


@pytest.mark.parametrize("changes", [
    dict(measure="total_debt", at_most="314000", scale="thousands", page=1),
    dict(at_most="314000", value="1", scale="thousands", page=1),
    dict(at_most="314000", scale="thousands")])
def test_at_most_is_of_total_leases_alone_and_in_place_of_the_value(store, pdf, changes):
    measure = changes.pop("measure", "total_leases")
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, quotes=[OTHER], **changes)
    assert caught.value.code == "usage"


def grid(entries, **lines):
    return Grid(facts_of(lines, years=(2025,)), printed=printed(*entries))


def test_leases_read_the_record_over_what_is_tagged():
    g = grid([entry("total_leases", 2025, 7)], lease_current=[1], lease_noncurrent=[2])
    found = leases(g, 2025)
    assert found.value == 7000 and "J" in found.mark and found.notes == ("printed_measure",)


def test_leases_do_not_read_an_at_most_record():
    held = {**entry("total_leases", 2025, value="0"), "at_most": "314000000"}
    g = grid([held], lease_current=[1], lease_noncurrent=[2])
    assert leases(g, 2025).value == 3


def test_an_sec_filer_records_no_total_leases(store, pdf):
    filed = [replace(f, source=Source.SEC_XBRL) for f in facts()]
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, value="136052", scale="thousands", page=1, quotes=[OTHER], facts=filed)
    assert caught.value.code == "usage" and "SEC" in str(caught.value)
```

And in the same file, the migration:

```python
def test_a_store_of_schema_9_gets_the_column(tmp_path, monkeypatch):
    import valor.store as store_module

    path = tmp_path / "old.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:9])
    Store(path).close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert "at_most" in [r[1] for r in new.conn.execute("PRAGMA table_info(printed_measure)")]
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_total_leases.py -q`
Expected: FAIL, `AssertionError` in the catalogue test and `TypeError: ... unexpected keyword argument 'at_most'`.

- [ ] **Step 3: the catalogue**

In `src/valor/data/printed_measures.toml`, right after the `total_debt` entry:

```toml
[[measure]]
id = "total_leases"
label_es = "Pasivos por arrendamiento"
unit = "money"
group = "debt"
needs_definition = false
effect = false
zero = true
at_most = true
read_by = "lease liabilities (blocks.leases): EV with leases and the net debt of the sum of the parts"
scope = "current and non-current lease liabilities, not inside total_debt"
```

- [ ] **Step 4: the store**

In `src/valor/store.py`, after `SCHEMA_V9`, and append `SCHEMA_V10` to `MIGRATIONS`:

```python
# Leases with no amount of their own: the line that holds them, which counts as zero only where the whole of
# it would change nothing (the sum of the parts). NULL: the value is the figure.
SCHEMA_V10 = """
ALTER TABLE printed_measure ADD COLUMN at_most TEXT;
"""
```

- [ ] **Step 5: `printed.py`**

`MeasureDef` gets, after `scope`:

```python
    zero: bool = False  # "there is none" can be recorded: value 0, with its passage and no figure
    at_most: bool = False  # --at-most: the line that holds it, when the report prints no amount of its own
```

`PrintedMeasure` gets, after `removed_at`:

```python
    at_most: Decimal | None = None  # in units of the currency; the value is then 0
```

and `as_entry` ends with:

```python
                "pdf_path": self.pdf_path, "reason": self.reason,
                **({} if self.at_most is None else {"at_most": format(self.at_most, "f")})}
```

`add_printed_measure` gets `at_most: str | None = None` after `negative` (break the signature line: ruff
cuts at 110). Before the block that starts with
`# the figure and its pages`:

`from valor.model import Fact` becomes `from valor.model import Fact, Source`.

```python
    if measure == "total_leases" and any(f.source == Source.SEC_XBRL for f in facts):
        raise _usage("total_leases is not recorded for an SEC filer: its debt concepts can hold the leases")
    zero = (found.zero and at_most is None and not parts and value is not None
            and _number(value, found) == 0)
    if at_most is not None:
        if not found.at_most or value is not None or parts or effect is not None or page is None:
            raise _usage("--at-most is of total_leases, with --page and --scale, in place of --value")
        value = at_most
```

The total and the checks of the figures become:

```python
    if effect != "absent":
        total = Decimal(0) if zero else _value(found, figures)
```

```python
        if effect != "absent" and not zero:
            for part in placed:
```

Before the `row = (...)` tuple:

```python
    bound = None
    if at_most is not None:  # the figure is the ceiling; what counts is zero
        bound, total = total, Decimal(0)
```

The tuple gets `None if bound is None else format(bound, "f")` as its last element (after the `later` JSON),
`_write` gets the column in its `INSERT`:

```python
                    """INSERT INTO printed_measure (company_id, measure, fiscal_year, value, effect,
                           currency, printed, quotes, definition, definition_page, basis, appraiser,
                           holders, later, at_most, pdf_sha256, pdf_path, reason, created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
```

and `_row` adds:

```python
        "at_most": None if data.get("at_most") is None else Decimal(data["at_most"]),
```

- [ ] **Step 6: `blocks.py`**

Beside `TOTAL_DEBT`:

```python
TOTAL_LEASES = "total_leases"
GENERAL_MEASURES = (TOTAL_DEBT, TOTAL_LEASES)  # what a general company may record from a page
```

And, as the first statements of `leases`, before anything `fix/unread-borrowings` put there (the gap,
`if (unread := unread_leases(g, y)) is not None:`, and, if it was committed, the `_no_balance_sheet` check):

```python
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is not None and "at_most" not in entry:  # an at-most record counts only in the parts
        return replace(recorded(g, TOTAL_LEASES, y, ""), name=f"leases@{y}")
```

- [ ] **Step 7: the other readers**

`real_estate.recorded_figures`: `if g.real_estate or measure in blocks.GENERAL_MEASURES:` and the docstring says
«only its debt and its leases».

`cli.cmd_report_tables`:

```python
    # any company but a property one can quote its debt and its leases alone
    printed = [r for r in records if r.active and (kind.kind != GENERAL or r.measure in GENERAL_MEASURES)]
```

(import `GENERAL_MEASURES` where `TOTAL_DEBT` is imported from `valor.metrics.blocks`; drop `TOTAL_DEBT` from
the import if ruff says it is unused).

`cli.py`: in `PRINTED_USAGE`, the second line becomes these two (one is over 110 columns):

```python
                 '(--value <N> --page <N> | --at-most <N> --page <N> | --part "<N>@<page>[:<scale>]" ... | '
                 '--effect absent --page <N>) '
```

`PRINTED_OPTIONS` gets `"at_most"`; the parser gets,
after `--value`:

```python
    s.add_argument("--at-most", help="total_leases with no amount of its own: the figure of the line that "
                                     "holds it, in place of --value (counts as zero in the sum of the parts "
                                     "when the whole of it changes nothing)")
```

`report._printed_row`, among the `footnotes`, before `footnotes += [reasons.cell_sentence(...)]`:

```python
    if bound := entry.get("at_most"):
        footnotes.append(AT_MOST_NOTE.format(amount=_million_text(Decimal(bound), currency)))
```

with, beside `LATER_NOTE`:

```python
AT_MOST_NOTE = ("el informe no imprime su importe: la línea que los contiene es de {amount}; solo cuentan "
                "como cero en la suma de las partes, y cuando esa cifra entera no cambia nada")
```

`interrogation._listed`, the figure:

```python
    figure = "sin importe" if entry.get("value") is None else f"{entry['value']} {unit}"
    if entry.get("at_most"):
        figure = f"sin importe propio (no pasa de {entry['at_most']} {unit})"
```

- [ ] **Step 8: the guide and the contract**

In `references/printed-measures.md`, in the list of measures, after `total_debt`:

```markdown
- `total_leases`: current and non-current lease liabilities, **not inside `total_debt`**. Record it only when
  the filing tags no lease line (the metrics show the gap). Three forms:
  - the amount: `--value <N> --page <N>`;
  - there are none: `--value 0 --scale units` with the passage that says so;
  - they are printed inside another line with no amount of their own: `--at-most <N>` with that line. It counts
    as zero only in the sum of the parts, and only when the whole of it would not change whether a discount is
    printed.
```

In `contract.toml`, add `"total_leases"` to `[vocabulary] real_estate`, after `"total_debt"`.

In `SKILL.md`, the bullet of `fix/unread-borrowings` says that the printed amount cannot be recorded, which
this task ends. (The reason text of the report says the same and is **not** touched: it is printed in frozen
reports. See «Conflicts with the spec», 11.)

The bullet `lease_liabilities_not_tagged` (the one of `lease_total_not_split`, after it, stays):

```markdown
   - `lease_liabilities_not_tagged`: the accounts show IFRS 16 leases (right-of-use assets of 0.1 % of the total
     assets or more, property that includes them, lease interest or lease payments) and tag no lease liability,
     so the figures that count the leases as debt are gaps, never zero. First record the leases from the report,
     `valor printed-measure <company> --measure total_leases` (the amount, zero, or `--at-most`; see
     `references/printed-measures.md`; `--at-most` counts only in the sum of the parts, so the other figures stay
     gaps). Override onto the lease lines only a concept the report shows to be lease liabilities and nothing
     else; if neither is possible say it in «Lo que no sé», and check in the report whether the short-term debt
     is inside «other financial liabilities» too.
```

- [ ] **Step 9: the three old tests**

`tests/test_printed.py`: `GROUPS["debt"]` gets `"total_leases"` after `"total_debt"`;
`test_the_catalogue_is_the_23_measures_of_the_specs` becomes `..._24_...` with `len(found) == 24`.
Every schema version written as a number goes, so that this migration and that of Task 5 break nothing: in
`tests/test_store.py` (one `== 9` in `test_a_new_database_records_its_schema_version`; three `== 10` after a
migration list is patched), `tests/test_store_v7.py`, `tests/test_store_v8.py` (two `== 9`) and
`tests/test_store_v9.py`, the line ends in `== len(store_module.MIGRATIONS)`, once and not twice. The versions of
a truncated list (`MIGRATIONS[:7]` and `== 7`) stay.

- [ ] **Step 10: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_total_leases.py tests/test_printed.py tests/test_printed_cli.py tests/test_store*.py tests/test_skill_real_estate.py tests/test_skill_contract.py tests/test_recorded_debt.py tests/test_unread_borrowings.py -q`
Expected: PASS. Then the mutations, the whole suite and ruff (see «Global constraints»).

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: total leases can be recorded, with zero and with the line that holds them"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-1"
file = "src/valor/metrics/blocks.py"
old = "if entry is not None and \"at_most\" not in entry:  # an at-most record counts only in the parts"
new = "if entry is not None:"
tests = ["tests/test_total_leases.py"]
note = "a line that only bounds the leases is read as their figure"

[[mutation]]
task = "sotp-1"
file = "src/valor/printed.py"
old = "if measure == \"total_leases\" and any("
new = "if False and any("
tests = ["tests/test_total_leases.py"]
note = "leases of an SEC filer counted twice over its combined debt"

[[mutation]]
task = "sotp-1"
file = "src/valor/printed.py"
old = "        bound, total = total, Decimal(0)"
new = "        bound = total"
tests = ["tests/test_total_leases.py"]
note = "the ceiling stored as the value"

[[mutation]]
task = "sotp-1"
file = "src/valor/printed.py"
old = "zero = (found.zero and at_most is None"
new = "zero = (at_most is None"
tests = ["tests/test_total_leases.py"]
note = "a zero accepted for any measure"
```

---

### Task 2: holding candidate from the ESEF tags, `kind_not_ready`, balance signs

**Files:**
- Create: `src/valor/stakes.py`
- Modify: `src/valor/realestate.py` (`choose`, `kind_of`)
- Modify: `src/valor/esef/pipeline.py` (`_store_run`)
- Modify: `src/valor/reasons.py` (`KIND_CANDIDATE_HOLDING`, `_kind_shares`, `kind_candidate_sentence`)
- Modify: `src/valor/report.py` (`identity_tables`)
- Modify: `src/valor/cli.py` (help of `--kind`)
- Modify: `src/valor/data/mapping_ifrs.toml` (version `2026.13`)
- Modify: `plugin/skills/value-analyst/SKILL.md` (kind paragraph), `references/esef.md` (re-fetch), `contract.toml`
- Test: `tests/test_holding.py` (new); in `tests/test_no_commands_printed.py`, `NOT_PRINTED` gains
  `reasons.KIND_CANDIDATE_HOLDING` (like `KIND_CANDIDATE`, it is the answer of the fetch and names
  `--kind`, never printed in a report); update the pinned mapping version in `tests/test_mapping_ifrs.py` and
  `tests/test_fcf_chart.py`

**Interfaces produced:**

```python
# stakes.py
HOLDING = "holding"
STAKE_SHARE = Decimal("0.5")
def stakes_of(balance: Mapping[str, Decimal]) -> Decimal          # largest non-overlapping sum
def financial_line(signs: Mapping[str, str]) -> Decimal | None    # Tasks 5 and 8: never one tag twice
def balance_signs(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str]]  # year -> concept
# Kind.candidate == {"kind": "holding"}; Kind.evidence["stakes"] = "0.6000" (only with that candidate)
# company.detail["balance_signs"]
```

- [ ] **Step 1: write the failing tests**

`tests/test_holding.py`:

```python
"""A balance sheet that is mostly stakes gives a candidate ``holding``, never a kind (spec of the sum of the
parts, A); until phase 2 the answer ``holding`` is ``kind_not_ready``."""

import json
from decimal import Decimal

import pytest
from esef_support import LEI, fact, year
from test_realestate import detail, fetch, property_company

from valor import realestate, stakes
from valor.cli import main
from valor.realestate import KindError

END = year(2025)[1]
FVTPL = "ifrs-full:NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss"
MANDATORY = "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue"
OCI = ("ifrs-full:FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOther"
       "ComprehensiveIncome")
ASSOCIATES = "ifrs-full:InvestmentAccountedForUsingEquityMethod"


def company(tmp_path, owned=0, name="cache", **stakes):
    """1000 million of assets; ``stakes``: concept -> per cent of them."""
    concepts = {"fvtpl": FVTPL, "mandatory": MANDATORY, "oci": OCI, "associates": ASSOCIATES}
    extra = [fact(concepts[k], v * 10**7, END) for k, v in stakes.items()]
    return property_company(tmp_path, owned=owned, inventories=0, extra=extra, name=name)


def test_mostly_stakes_is_a_candidate_holding_and_not_a_kind(tmp_path):
    store, report = fetch(company(tmp_path, fvtpl=60), tmp_path)
    kind = detail(store)["kind"]
    assert (kind["kind"], kind["candidate"]) == ("general", {"kind": "holding"})
    assert kind["evidence"]["stakes"] == "0.6000"
    assert "real_estate" not in detail(store)
    assert any("participaciones son el 60,0 %" in n for n in report.notes)


def test_the_sum_takes_the_larger_of_the_two_fair_value_tags_once(tmp_path):
    store, _ = fetch(company(tmp_path, associates=20, oci=10, fvtpl=25, mandatory=15), tmp_path)
    assert detail(store)["kind"]["evidence"]["stakes"] == "0.5500"


def test_the_two_fair_value_tags_are_not_added_together(tmp_path):
    store, _ = fetch(company(tmp_path, fvtpl=30, mandatory=30), tmp_path)
    assert "kind" not in detail(store)


def test_below_half_nothing_new_is_stored(tmp_path):
    store, report = fetch(company(tmp_path, fvtpl=45), tmp_path)
    assert "kind" not in detail(store) and "kind" not in report.as_dict()


def test_a_property_company_with_stakes_stays_one(tmp_path):
    store, _ = fetch(company(tmp_path, owned=60, fvtpl=40, associates=20), tmp_path)
    kind = detail(store)["kind"]
    assert kind["kind"] == "property_owner" and "stakes" not in kind["evidence"]


def test_the_balance_lines_no_chart_line_holds_are_kept(tmp_path):
    extra = [fact("ifrs-full:InvestmentProperty", 49 * 10**6, END),
             fact("ifrs-full:NoncurrentFinancialAssets", 220 * 10**6, END), fact(OCI, 172 * 10**6, END)]
    store, _ = fetch(property_company(tmp_path, owned=0, inventories=0, extra=extra), tmp_path)
    held = detail(store)["balance_signs"]["2025"]
    assert held["ifrs-full:NoncurrentFinancialAssets"] == "220000000" and held[OCI] == "172000000"


@pytest.mark.parametrize(("signs", "held"), [
    ({"ifrs-full:NoncurrentFinancialAssets": "220", OCI: "172", FVTPL: "10"}, Decimal(220)),
    ({"ifrs-full:NoncurrentFinancialAssets": "100", OCI: "172"}, Decimal(172)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "5", OCI: "172"}, Decimal(177)),
    ({OCI: "172", FVTPL: "10", MANDATORY: "8"}, Decimal(182)),
    ({"ifrs-full:InvestmentProperty": "49"}, None),
    ({}, None)])
def test_the_financial_line_counts_nothing_twice(signs, held):
    assert stakes.financial_line(signs) == held


@pytest.mark.parametrize(("args", "code"), [
    (("holding", None, "it holds listed stakes"), "kind_not_ready"),
    (("holding", "developer", "r"), "kind_refused"),
    (("holding", None, None), "usage")])
def test_the_answer_holding_waits_for_phase_2(args, code):
    with pytest.raises(KindError) as caught:
        realestate.choose(*args)
    assert caught.value.code == code


def run(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    return code, json.loads(capsys.readouterr().out)


def test_report_tables_waits_for_the_answer_and_general_says_the_share(capsys, tmp_path):
    company(tmp_path, fvtpl=60)  # its register goes into <tmp_path>/cache
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert run(capsys, tmp_path, "report-tables", LEI)[1]["error"] == "kind_undecided"
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "holding", "--kind-reason", "stakes")
    assert (code, out["error"]) == (1, "kind_not_ready")
    assert run(capsys, tmp_path, "report-tables", LEI)[1]["error"] == "kind_undecided"  # nothing stored
    assert run(capsys, tmp_path, "fetch", LEI, "--kind", "general", "--kind-reason",
               "the stakes serve its business")[0] == 0
    code, out = run(capsys, tmp_path, "report-tables", LEI)
    assert code == 0, out
    identity = out["tables"]["identity"]
    assert "participaciones son, o pueden ser, el 60,0 %" in identity
    assert "the stakes serve its business" in identity
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_holding.py -q`
Expected: FAIL, `KeyError: 'kind'` and `KindError: ... kind_refused` for `holding`.

- [ ] **Step 3: `src/valor/stakes.py`**

```python
"""When a balance sheet is mostly stakes (spec of the sum of the parts, A): the candidate ``holding``, and the
balance lines no chart line holds, which the sum of the parts needs. A candidate, never a kind: a person
answers it."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal

from valor.esef.report import fiscal_year_label
from valor.sec.facts import RawFact

HOLDING = "holding"
STAKE_SHARE = Decimal("0.5")  # of total assets
EQUITY_METHOD = "ifrs-full:InvestmentAccountedForUsingEquityMethod"
OCI_EQUITY = ("ifrs-full:FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOther"
              "ComprehensiveIncome")
# the two overlap (one is the noncurrent part, the other the mandatory part of the same category)
FVTPL = ("ifrs-full:NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss",
         "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue")
STAKES = (EQUITY_METHOD, OCI_EQUITY, *FVTPL)
INVESTMENT_PROPERTY = "ifrs-full:InvestmentProperty"
FINANCIAL_NONCURRENT = ("ifrs-full:NoncurrentFinancialAssets", "ifrs-full:OtherNoncurrentFinancialAssets")
TOTAL_FINANCIAL = FINANCIAL_NONCURRENT[0]
# every line that can hold a part, raw: ``financial_line`` puts them together without counting one twice
BALANCE_SIGNS = (INVESTMENT_PROPERTY, *FINANCIAL_NONCURRENT, OCI_EQUITY, *FVTPL)


def stakes_of(balance: Mapping[str, Decimal]) -> Decimal:
    """The largest sum of the stake tags in which nothing is counted twice."""
    zero = Decimal(0)
    return (balance.get(EQUITY_METHOD, zero) + balance.get(OCI_EQUITY, zero)
            + max(balance.get(concept, zero) for concept in FVTPL))


def financial_line(signs: Mapping[str, str]) -> Decimal | None:
    """What the balance sheet holds in financial assets that can be a part; ``None`` when no tag says. The
    total of the non-current ones already holds the stakes at fair value, so the larger of the two counts;
    "other" non-current financial assets are what is left beside them, so the two are added."""
    fair = [Decimal(signs[c]) for c in FVTPL if c in signs]
    held = [*([Decimal(signs[OCI_EQUITY])] if OCI_EQUITY in signs else []), *([max(fair)] if fair else [])]
    if TOTAL_FINANCIAL in signs:
        return max(Decimal(signs[TOTAL_FINANCIAL]), sum(held, Decimal(0)))
    held += [Decimal(signs[c]) for c in FINANCIAL_NONCURRENT[1:] if c in signs]
    return sum(held, Decimal(0)) if held else None


def balance_signs(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str]]:
    """Fiscal year -> {concept: value} of ``BALANCE_SIGNS`` at the close, zeros left out; the latest close of
    the year wins, and at the same date the newest report."""
    figures: dict[tuple[str, str], Decimal] = {}
    for f in sorted(facts, key=lambda f: (f.end, f.filed)):
        if f.concept in BALANCE_SIGNS and f.unit == currency and f.start is None:
            figures[str(fiscal_year_label(f.end)), f.concept] = f.value
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(figures.items()):
        if value != 0:
            out.setdefault(year, {})[concept] = str(value)
    return out
```

- [ ] **Step 4: `realestate.py`**

Add `from valor import stakes`. In `choose`, before the check `if kind not in (GENERAL, AUTO, *BUSINESSES)`:

```python
    if kind == stakes.HOLDING:
        if also is not None:
            raise KindError("kind_refused", "--also is the other business of a property company")
        if not reason:
            raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
        raise KindError("kind_not_ready", "a holding company is analysed from phase 2: nothing is stored. If "
                                          "its stakes serve its own business, answer --kind general")
```

In `kind_of`, after `if len(totals) > 1:` has moved a property owner to a candidate and before `shares = {...}`:

```python
    held = stakes.stakes_of(balance) / assets
    holding = kind == GENERAL and candidate is None and held >= stakes.STAKE_SHARE
    if holding:  # after the property tests: a candidate, never a kind
        candidate = {"kind": stakes.HOLDING}
        used += [c for c in stakes.STAKES if c in balance and c not in used]
```

and after `evidence = {...}` is built:

```python
    if holding:
        evidence["stakes"] = str(held.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))
```

- [ ] **Step 5: the pipeline**

Extend the line `from valor import realestate` to `from valor import realestate, stakes` (top of the file);
then, in `_store_run`:

```python
    signs = kind.kind != realestate.GENERAL or (
        kind.candidate is not None and kind.candidate.get("kind") != stakes.HOLDING)
```

and in `detail`, after the `real_estate` entry:

```python
            **({"balance_signs": held} if (held := stakes.balance_signs(raw, result.currency)) else {}),
```

- [ ] **Step 6: the sentences**

`reasons.py`, beside `KIND_CANDIDATE`:

```python
KIND_CANDIDATE_HOLDING = (
    'El tipo de esta empresa está sin decidir: sus participaciones son el {stakes} del activo, o pueden '
    'serlo. Responde con --kind-reason "…" y una de estas opciones: --kind holding (sociedad de cartera; '
    'todavía no se puede analizar) o --kind general (sus participaciones sirven a su propio negocio). Si es '
    'un fondo, no respondas: no se guarda nada y el análisis para.')
```

(This sentence names options, as `KIND_CANDIDATE` does, and is never printed in a report.)

`_kind_shares` starts with:

```python
    if "stakes" in evidence:
        return f"participaciones {_percent(evidence['stakes'])} del activo"
```

and `kind_candidate_sentence` becomes:

```python
def kind_candidate_sentence(evidence: Mapping[str, Any]) -> str:
    if "stakes" in evidence:
        out = KIND_CANDIDATE_HOLDING.format(stakes=_percent(evidence["stakes"]))
    else:
        out = KIND_CANDIDATE.format(owned=_percent(evidence["owned"]),
                                    development=_percent(evidence["development"]))
```

(the `two_totals_of_assets` lines stay as they are).

- [ ] **Step 7: the closing line of the Ficha**

In `report.identity_tables`, where `extra` is built, after the discontinued line:

```python
    if kind is not None and kind.kind == GENERAL and kind.set_by_hand and "stakes" in kind.evidence:
        extra.append(HOLDING_AS_GENERAL.format(share=reasons._percent(kind.evidence["stakes"]),
                                               reason=cell_text(kind.set_by_hand["reason"])))
```

with, beside `_kind_rows`:

```python
HOLDING_AS_GENERAL = ("Las participaciones son, o pueden ser, el {share} del activo; se analiza como una "
                      "empresa corriente: {reason}")
```

Rename `reasons._percent` to `reasons.percent_of_share` if ruff or the reviewer rejects the private access.

- [ ] **Step 8: versions, help, skill**

`mapping_ifrs.toml`: `version = "2026.13"`. Update the pinned strings: `grep -rn '"2026\.12"' tests` and change
those that pin the IFRS mapping (`tests/test_mapping_ifrs.py`, `tests/test_fcf_chart.py`).
`cli.py`, `--kind` help: `"ESEF only: general, property_owner, developer, holding (not ready) or auto (back to
the rule)"`.
`SKILL.md`, at the end of the paragraph «**The kind of a European company.**»:

```markdown
A second question of the same kind, asked by `valor fetch`: when half the assets or more are stakes, or may be,
the candidate is `holding`. It is a fund if the report calls it an alternative investment fund, a UCITS or an investment trust,
if a manager outside the group runs it for a fee, or if holders can redeem at net asset value: then answer
nothing and stop, as with any fund. Otherwise it is a holding, also as an investment entity under IFRS 10 or
for the taxman: `--kind holding --kind-reason "…"` answers `kind_not_ready` today, so stop and say so. Answer
`--kind general --kind-reason "…"` only for a group whose stakes serve its own business.
```

Keep `valor fetch` named in the first line of the paragraph: `tests/test_skill_contract.py` gives each code and
option to the last command named before it, and the text above ends in `report-tables`. In `contract.toml`, add
`"holding"` to `[vocabulary] real_estate`, after `"developer"`.

`references/esef.md`, where it says how a company is fetched again, add: «A company stored before the mapping
2026.13 is `stale_data` in every report command: fetch it once more».

- [ ] **Step 9: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_holding.py tests/test_realestate.py tests/test_kind_cli.py tests/test_mapping_ifrs.py tests/test_fcf_chart.py tests/test_report_baseline.py tests/test_skill_contract.py tests/test_no_commands_printed.py tests/test_reasons.py -q`
Expected: PASS.

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: a balance sheet that is mostly stakes is asked about before its report"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-2"
file = "src/valor/stakes.py"
old = "+ max(balance.get(concept, zero) for concept in FVTPL))"
new = "+ sum(balance.get(concept, zero) for concept in FVTPL))"
tests = ["tests/test_holding.py"]
note = "the two fair value tags counted twice"

[[mutation]]
task = "sotp-2"
file = "src/valor/stakes.py"
old = "return max(Decimal(signs[TOTAL_FINANCIAL]), sum(held, Decimal(0)))"
new = "return Decimal(signs[TOTAL_FINANCIAL])"
tests = ["tests/test_holding.py"]
note = "stakes at fair value larger than the total tagged are refused as parts"

[[mutation]]
task = "sotp-2"
file = "src/valor/realestate.py"
old = "holding = kind == GENERAL and candidate is None and held >= stakes.STAKE_SHARE"
new = "holding = False"
tests = ["tests/test_holding.py"]
note = "a holding is never asked about"

[[mutation]]
task = "sotp-2"
file = "src/valor/esef/pipeline.py"
old = "kind.candidate is not None and kind.candidate.get(\"kind\") != stakes.HOLDING)"
new = "kind.candidate is not None)"
tests = ["tests/test_holding.py"]
note = "a candidate holding gets the raw figures of a property company"
```

---

### Task 3: the holding candidate of a PDF-only company, `pdf-import --kind`

**Files:**
- Modify: `src/valor/stakes.py` (`NOT_STAKES`, `pdf_evidence`)
- Modify: `src/valor/pdf/assemble.py` (`Assembled.balance`)
- Modify: `src/valor/pdf/importer.py` (`reassemble`, `import_report`)
- Modify: `src/valor/cli.py` (`cmd_pdf_import`, parser, `REMOVE_COMMAND` message)
- Modify: `src/valor/data/labels_pdf.toml` (version `2026.5`), `tests/test_pdf_labels.py` (pinned version)
- Modify: `plugin/skills/value-analyst/references/pdf.md`, `contract.toml` (`pdf-import` errors)
- Test: `tests/test_holding_pdf.py` (new)

**Interfaces:**
- Consumes: `stakes.HOLDING`, `stakes.STAKE_SHARE`, `realestate.choose`, `realestate.resolve`, `realestate.kind_in`.
- Produces: `Assembled.balance: dict[int, dict[str, Decimal]]` (fiscal year -> chart line -> a reading of the
  annual figure, quarantined or not); `stakes.pdf_evidence(balance) -> dict | None`;
  `importer.reassemble(ctx, company_id, reports, choice=None)`;
  `importer.import_report(..., choice=None)`; the answer of `pdf-import` carries `kind` when there is one.

- [ ] **Step 1: write the failing tests**

`tests/test_holding_pdf.py`. It reuses the Acme helpers of `test_pdf_cli` (and its autouse label table, by
importing the fixture):

```python
"""The holding test of a PDF: a PDF has no tags, so total assets less the lines that are not stakes."""

from dataclasses import replace
from decimal import Decimal

from pdf_support import acme_statements
from test_pdf_cli import COMPANY, ISIN, imported, labels, report, run, store_of  # noqa: F401 - fixture

from valor import stakes


def test_total_assets_less_the_lines_that_are_not_stakes():
    balance = {2024: {"total_assets": Decimal(100), "cash": Decimal(3), "goodwill": Decimal(3)}}
    assert stakes.pdf_evidence(balance) == {"fiscal_year": 2024, "stakes": "0.9400"}
    assert stakes.pdf_evidence({2024: {"total_assets": Decimal(100), "ppe_net": Decimal(60)}}) is None
    assert stakes.pdf_evidence({2024: {"cash": Decimal(3)}}) is None
    assert stakes.pdf_evidence({}) is None


def holding_statements(year):
    """Acme with its plant printed as shares in listed companies: a label no table knows, 56 % of assets."""
    statements = acme_statements(year)
    statements["balance"] = [replace(ln, label="Shares in listed companies")
                             if ln.label == "Property, plant and equipment" else ln
                             for ln in statements["balance"]]
    return statements


def test_an_ordinary_report_asks_nothing_even_with_its_cash_in_quarantine(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    assert "kind" not in out
    assert "kind" not in store_of(tmp_path).company(COMPANY).detail


def test_a_report_that_is_mostly_stakes_is_asked_and_then_answered(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, lines=holding_statements(2024))
    assert out["kind"]["candidate"] == {"kind": "holding"}
    assert any("participaciones son el" in n for n in out["notes"])
    assert run(capsys, tmp_path, "report-tables", COMPANY)[1]["error"] == "kind_undecided"

    path = str(report(tmp_path, 2024, lines=holding_statements(2024)))
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, path, "--kind", "holding", "--kind-reason", "r")
    assert (code, err["error"]) == (1, "kind_not_ready")
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, path, "--kind", "property_owner",
                    "--kind-reason", "r")
    assert (code, err["error"]) == (1, "kind_refused")

    out = imported(capsys, tmp_path, 2024, "--kind", "general", "--kind-reason", "they serve it",
                   lines=holding_statements(2024))
    assert out["kind"]["set_by_hand"]["reason"] == "they serve it" and out["kind"]["candidate"] is None
    assert run(capsys, tmp_path, "report-tables", COMPANY)[1].get("error") != "kind_undecided"

    assert run(capsys, tmp_path, "pdf-recheck", COMPANY)[0] == 0  # the answer survives a recheck
    assert store_of(tmp_path).company(COMPANY).detail["kind"]["set_by_hand"]

    out = imported(capsys, tmp_path, 2024, "--kind", "auto", lines=holding_statements(2024))
    assert out["kind"]["candidate"] == {"kind": "holding"}
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_holding_pdf.py -q`
Expected: FAIL with `AttributeError: module 'valor.stakes' has no attribute 'pdf_evidence'`.

- [ ] **Step 3: `stakes.py`**

```python
# the chart lines of a balance sheet that are not stakes: cash and liquid lines, client funds, receivables,
# inventories, property, rights of use, goodwill and intangibles. It asks too often rather than too little.
NOT_STAKES = ("cash", "liquid_investments", "marketable_current", "restricted_cash", "client_funds_assets",
              "trade_receivables", "inventories", "ppe_net", "rou_assets", "goodwill", "other_intangibles")


def pdf_evidence(balance: Mapping[int, Mapping[str, Decimal]]) -> dict | None:
    """``{"fiscal_year", "stakes"}`` when what is left of total assets is half of them or more, on the latest
    year that reads a total; ``None`` otherwise."""
    years = [year for year, lines in balance.items() if lines.get("total_assets", Decimal(0)) > 0]
    if not years:
        return None
    latest = max(years)
    lines = balance[latest]
    assets = lines["total_assets"]
    held = (assets - sum((abs(lines.get(line, Decimal(0))) for line in NOT_STAKES), Decimal(0))) / assets
    if held < STAKE_SHARE:
        return None
    return {"fiscal_year": latest, "stakes": str(held.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))}
```

with `from decimal import ROUND_DOWN, Decimal`.

- [ ] **Step 4: `assemble.py`**

`Assembled` gets (with `field`, already imported there, from `dataclasses`):

```python
    balance: dict = field(default_factory=dict)  # year -> line -> a reading, quarantined or not
```

In `assemble`, just before `return Assembled(facts, quarantine, summary)`. `reads` holds every mapped
candidate, the failed ones too, with the reports in the order of their period, so the latest report wins:

```python
    balance: dict[int, dict] = {}
    for r in reads:
        if r.reading is not None and not r.interim:
            balance.setdefault(r.candidate.year, {})[r.line] = r.reading.value
    return Assembled(facts, quarantine, summary, balance)
```

Flow lines end up in the dict too; `pdf_evidence` reads only the balance lines it names.

- [ ] **Step 5: `importer.py`**

`reassemble(ctx, company_id, reports, choice=None)`; after `detail = {**(company.detail or {}), "pdf": made}`:

```python
    if detail.get("source") == Source.PDF.value:  # an ESEF or SEC company is asked at its fetch
        evidence = stakes.pdf_evidence(done.balance)
        found = realestate.Kind(realestate.GENERAL, None,
                                {"kind": stakes.HOLDING} if evidence else None, evidence or {}, None)
        kind = realestate.resolve(found, choice, realestate.kind_in(company), date.today().isoformat())
        if kind.candidate or kind.set_by_hand:
            detail["kind"] = kind.as_dict()
        else:
            detail.pop("kind", None)
```

The returned dict gets `"kind": detail.get("kind")`.

`import_report(..., choice=None)`: after `_company_for`:

```python
    if choice is not None and not new and (company.detail or {}).get("source") != Source.PDF.value:
        raise PdfImportError("usage", f"{company.company_id} was fetched: its kind is answered with "
                                      "`valor fetch <company> --kind ...`")
```

pass `choice=choice` to `reassemble`, and in the answer:

```python
    kind = result["kind"]
    # the rest of the function up to the answer stays as it is; the answer gains the two keys below
        "notes": [*notes, *result["notes"],
                  *([kind_candidate_sentence(kind["evidence"])] if kind and kind["candidate"] else [])],
        **({"kind": kind} if kind else {}),
```

- [ ] **Step 6: the command line**

`cmd_pdf_import`, first lines:

```python
    choice = realestate.choose(args.kind, None, args.kind_reason)  # a bad answer reads nothing
    if choice is not None and choice.kind in realestate.BUSINESSES:
        raise CliError("kind_refused", "a PDF-only company is answered general, holding or auto")
```

and `choice=choice` into `import_report`. Parser:

```python
    s.add_argument("--kind", help="a PDF-only company that is mostly stakes: general, holding (not ready) or "
                                  "auto")
    s.add_argument("--kind-reason", help="why: it is a judgement")
```

`from valor import realestate, stakes` and `from valor.reasons import kind_candidate_sentence` go at the top of
`importer.py`.

In `interrogation.REMOVE_COMMAND["company_kind"]` keep the text; where the problem `company_kind_not_removed`
writes its message, append `" (a PDF-only company: `valor pdf-import` again with `--kind auto`)"`.

- [ ] **Step 7: versions, skill, contract**

`labels_pdf.toml` version `2026.5` and `tests/test_pdf_labels.py` (`grep -n '2026\.4' tests/test_pdf_labels.py`).
`references/pdf.md`, before «## 7.»: a short paragraph «**A PDF that is mostly stakes** is asked as an ESEF
company is: answer with `valor pdf-import <company> <candidates> --kind general --kind-reason "…"`; `holding`
is `kind_not_ready`; a fund is answered nothing and the session stops. A company imported before the labels
2026.5 needs `valor pdf-recheck <company>` once before its report». Do not write `stale_data` there: the
contract test gives it to `pdf-import`, which has no such code.
`contract.toml`, `[commands.pdf-import]`: `errors` gets `"kind_refused"`, `"kind_not_ready"`, `"usage"` and
`modules` gets `"realestate.py"`.

- [ ] **Step 8: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_holding_pdf.py tests/test_pdf_cli.py tests/test_pdf_seeded.py tests/test_pdf_labels.py tests/test_skill_contract.py tests/test_report_baseline.py -q`
Expected: PASS. A golden PDF company that becomes `kind_undecided` is a fault of the test of Step 3: stop and
report it with its figures.

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: a PDF that is mostly stakes is asked about, at import and at recheck"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-3"
file = "src/valor/stakes.py"
old = "if held < STAKE_SHARE:\n        return None"
new = "if True:\n        return None"
tests = ["tests/test_holding_pdf.py"]
note = "a PDF holding imported with no question"

[[mutation]]
task = "sotp-3"
file = "src/valor/pdf/importer.py"
old = "kind = realestate.resolve(found, choice, realestate.kind_in(company), date.today().isoformat())"
new = "kind = found"
tests = ["tests/test_holding_pdf.py"]
note = "the hand answer is lost at the next recheck"
```

---

### Task 4: `pdf_country_not_supported` and the offshore seats

**Files:**
- Modify: `src/valor/pdf/importer.py` (`_company_for`, `import_report`)
- Modify: `src/valor/cli.py` (`cmd_pdf_import`, parser)
- Modify: `plugin/skills/value-analyst/references/pdf.md`, `contract.toml`
- Test: `tests/test_pdf_country.py` (new)

**Interfaces produced:** `importer.SUPPORTED_SEATS`, `importer.OFFSHORE_SEATS`,
`import_report(..., listed: tuple[str, int] | None = None)`, error `pdf_country_not_supported`,
`company.detail["listed"] = {"quote", "page"}`.

- [ ] **Step 1: write the failing tests**

`tests/test_pdf_country.py`:

```python
"""PDF import is of Europe and Switzerland (spec of the sum of the parts, H): refused with its name, not by
chance. Offshore seats of companies listed in Europe pass with the passage that names the market."""

import json

import pytest
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, EN, Page, acme_candidates, acme_statements, make_pdf
from test_pdf_cli import SWISS, imported, labels, run, store_of  # noqa: F401 - the fixture of the labels

from valor.store import Company

LONDON = "The shares are listed on the London Stock Exchange."
HONG_KONG = "The shares are listed on The Stock Exchange of Hong Kong."


def saying(tmp_path, isin, country, *said, name="acme"):
    """Acme's report of 2024 with its cover saying ``said``."""
    statements = acme_statements(2024)
    pages = [Page("Acme Holdings annual report", tuple((s, None, None) for s in said), years=None,
                  note="Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(2024, 2023)))
    folder = tmp_path / "reports"
    folder.mkdir(exist_ok=True)
    pdf = make_pdf(folder / f"{name}.pdf", pages)
    data = acme_candidates(pdf, 2024, company={**SWISS, "isin": isin, "country": country})
    read = [(ln, column) for lines in statements.values() for ln in lines for column in ("current",
                                                                                         "comparative")]
    for cand, (ln, column) in zip(data["candidates"], read, strict=True):
        cand.update(label=ln.label, printed=EN.render(ln.current if column == "current" else ln.comparative))
    path = folder / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def refused(capsys, tmp_path, isin, path, *more):
    code, err = run(capsys, tmp_path, "pdf-import", isin, path, *more)
    assert code == 1, err
    return err["error"]


def test_a_hong_kong_issuer_is_refused_with_the_reason(capsys, tmp_path):
    path = saying(tmp_path, "HK0000000007", "HK", HONG_KONG)
    assert refused(capsys, tmp_path, "HK0000000007", path) == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, "HK0000000007", path, "--no-esef") == "pdf_country_not_supported"


def test_switzerland_still_passes(capsys, tmp_path):
    imported(capsys, tmp_path, 2024)


@pytest.mark.parametrize("country,isin", [("JE", "JE0000000003"), ("BM", "BMG000000007")])
def test_an_offshore_seat_needs_the_passage_of_a_european_market(capsys, tmp_path, country, isin):
    path = saying(tmp_path, isin, country, LONDON, HONG_KONG)
    assert refused(capsys, tmp_path, isin, path) == "esef_not_fetched"
    assert refused(capsys, tmp_path, isin, path, "--no-esef") == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, isin, path, "--no-esef", "--listed-quote", HONG_KONG,
                   "--listed-page", "1") == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, isin, path, "--no-esef", "--listed-quote", LONDON,
                   "--listed-page", "2") == "pdf_country_not_supported"  # not on that page
    code, out = run(capsys, tmp_path, "pdf-import", isin, path, "--no-esef", "--listed-quote", LONDON,
                    "--listed-page", "1")
    assert code == 0, out
    assert store_of(tmp_path).company(f"pdf:{isin}").detail["listed"] == {"quote": LONDON, "page": 1}


def test_a_stored_company_of_another_seat_goes_on(capsys, tmp_path):
    store = store_of(tmp_path)
    store.upsert_company(Company("pdf:HK0000000007", "Acme Holdings", ticker="ACME", isin="HK0000000007",
                                 accounting_standard="ifrs-full", currency="CHF",
                                 detail={"source": "pdf", "country": "HK", "tickers": ["ACME"]}))
    store.close()
    path = saying(tmp_path, "HK0000000007", "HK", HONG_KONG)
    code, out = run(capsys, tmp_path, "pdf-import", "HK0000000007", path)
    assert code == 0, out
    assert run(capsys, tmp_path, "pdf-recheck", "pdf:HK0000000007")[0] == 0


def test_the_passage_is_of_offshore_seats_only(capsys, tmp_path):
    path = saying(tmp_path, "CH0000000015", "CH", LONDON)
    assert refused(capsys, tmp_path, "CH0000000015", path, "--listed-quote", LONDON,
                   "--listed-page", "1") == "usage"
    assert refused(capsys, tmp_path, "CH0000000015", path, "--listed-page", "1") == "usage"
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_pdf_country.py -q`
Expected: FAIL, the Hong Kong import answers `0` instead of `pdf_country_not_supported`.

- [ ] **Step 3: `importer.py`**

`import re` (if it is not there) and, after the line of `valor.overrides`,
`from valor.pagequote import PageQuoteError, check_on_page, check_quotes`.

```python
SUPPORTED_SEATS = ESEF_COUNTRIES | {"CH"}
# seats of companies listed in London and in Hong Kong: the seat decides nothing
OFFSHORE_SEATS = frozenset({"JE", "GG", "IM", "BM", "KY"})
EUROPEAN_MARKET = re.compile(
    r"(?i)\b(?:london stock exchange|alternative investment market|aim market|euronext|borsa italiana|"
    r"frankfurt stock exchange|frankfurter wertpapierbörse|deutsche börse|xetra|six swiss exchange|"
    r"bolsas? de madrid|nasdaq (?:stockholm|copenhagen|helsinki|iceland|nordic)|oslo børs|"
    r"oslo stock exchange|warsaw stock exchange|vienna stock exchange|wiener börse|"
    r"athens (?:stock )?exchange|luxembourg stock exchange)\b")
LISTED = "where the shares are listed"


def _listed(source: Path, quote: str, page: int) -> dict[str, object]:
    """The passage of the report that names a European market, as stored."""
    try:
        check_quotes([quote], LISTED)
        check_on_page(source, page, [quote], LISTED)
    except PageQuoteError as exc:
        raise PdfImportError("pdf_country_not_supported", str(exc)) from exc
    if not EUROPEAN_MARKET.search(quote):
        raise PdfImportError("pdf_country_not_supported", "the passage names no European market of the list")
    return {"quote": " ".join(quote.split()), "page": page}
```

`_company_for(store, ref, header, no_esef, source, listed)`. The ESEF test and what follows become:

```python
    country = header["country"].strip().upper()
    offshore = country in OFFSHORE_SEATS or (country not in SUPPORTED_SEATS and isin[:2] in OFFSHORE_SEATS)
    if not no_esef and (country in ESEF_COUNTRIES or isin[:2] in ESEF_COUNTRIES or offshore):
        raise PdfImportError("esef_not_fetched", ...)   # the message of today
    detail = {"source": Source.PDF.value, "country": country, "tickers": [ticker]}
    if offshore:
        if listed is None:
            raise PdfImportError("pdf_country_not_supported",
                                 f"{country} is a seat, not a market: --listed-quote and --listed-page give "
                                 "the passage of the report that names a European market")
        detail["listed"] = _listed(source, *listed)
    elif listed is not None:
        raise PdfImportError("usage", "--listed-quote is for a seat in Jersey, Guernsey, the Isle of Man, "
                                      "Bermuda or the Cayman Islands")
    elif country not in SUPPORTED_SEATS:
        raise PdfImportError("pdf_country_not_supported",
                             f"PDF import covers the EU, the EEA, the United Kingdom and Switzerland, not "
                             f"{country}")
```

The refusal is of a new company only: `_company_for` returns a stored one before this test, so a company of
another seat imported before goes on, with its `pdf-import` and its `pdf-recheck`.

and the `Company` is built with `detail=detail`. `import_report` gets `listed=None` and passes `source` and
`listed`.

- [ ] **Step 4: the command line**

`cmd_pdf_import`:

```python
    if (args.listed_quote is None) != (args.listed_page is None):
        raise CliError("usage", "--listed-quote and --listed-page go together")
    listed = None if args.listed_quote is None else (args.listed_quote, args.listed_page)
```

and `listed=listed`. Parser:

```python
    s.add_argument("--listed-quote", help="an offshore seat only: the passage naming the European market")
    s.add_argument("--listed-page", type=int, help="its page of the PDF")
```

- [ ] **Step 5: skill, contract, green, mutations, whole suite, commit**

`references/pdf.md`, where it says Europe and Switzerland: «The engine refuses any other seat
(`pdf_country_not_supported`) when the company is new; one already stored goes on. Jersey, Guernsey, the Isle of Man, Bermuda and Cayman are seats of companies
listed in London and in Hong Kong: import them with `--no-esef --listed-quote "<passage>" --listed-page <N>`,
the passage that names a European market». `contract.toml`: add `"pdf_country_not_supported"` to the errors of
`pdf-import` only (`pdf-recheck` creates no company, and the contract test refuses a code its modules do not
raise).

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_pdf_country.py tests/test_pdf_cli.py tests/test_skill_contract.py -q`
Expected: PASS (`test_an_issuer_of_great_britain_is_one_of_the_esef_register` keeps its `esef_not_fetched`).

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: PDF import refuses a seat outside Europe and Switzerland by name"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-4"
file = "src/valor/pdf/importer.py"
old = "elif country not in SUPPORTED_SEATS:"
new = "elif False:"
tests = ["tests/test_pdf_country.py"]
note = "any other country accepted at once"

[[mutation]]
task = "sotp-4"
file = "src/valor/pdf/importer.py"
old = "if not EUROPEAN_MARKET.search(quote):"
new = "if False:"
tests = ["tests/test_pdf_country.py"]
note = "a Hong Kong listing passes as European"
```

---

### Task 5: the record `valor group-part`, the lender answer and `gaps`

**Files:**
- Create: `src/valor/parts.py`
- Modify: `src/valor/store.py` (`SCHEMA_V11`, `MIGRATIONS`)
- Modify: `tests/test_skill_contract.py` (one command more with no real output)
- Modify: `tests/test_store.py` (the two tables are additions of a migration)
- Modify: `src/valor/printed.py` (`MAX_TYPED`)
- Modify: `src/valor/cli.py` (`cmd_group_part`, parser, `cmd_gaps`)
- Modify: `plugin/skills/value-analyst/contract.toml` (`[commands.group-part]`)
- Test: `tests/test_parts_record.py` (new)

**Interfaces:**
- Consumes: `printed._placed`, `printed._quoted_on`, `printed._check_figure`, `printed._only_negative`,
  `printed._check_definition`, `printed._check_typed_text`, `printed.Part`, `printed.FIGURE`, `stakes.financial_line`,
  `pagequote.check_quotes/check_on_page`, `sharecount.quoted_marks`, `runfile.sha256_file`, `realestate.kind_in`,
  `company.detail["balance_signs"]` (Task 2).
- Produces:

```python
# parts.py
METHODS = ("market", "appraised", "stated", "book"); VALUED = METHODS[:3]
HELD = ("consolidated", "associate", "financial", "property"); LENDER = ("none", "material", "unknown")
class PartError(Exception): code: str
def check_filer(company: Company) -> None                       # parts_not_for_sec_filer
def set_lender(store, *, company_id, answer, pdf, page, quote, kind, own_companies=(), now=None) -> dict
def lender_for(store, company_id) -> dict | None
def add_group_part(store, *, company_id, fiscal_year, pdf, quotes, reason, grid, signs, kind,
                   reporting_currency, name, method, held=None, value=None, shares=None, price=None,
                   share=None, carrying=None, less=None, scale=None, page=None, currency=None,
                   definition=None, definition_page=None, other_class=None, other_class_page=None,
                   own_companies=(), now=None) -> GroupPart
def remove_group_part(store, company_id, ident, *, now=None) -> GroupPart
def group_parts_for(store, company_id, include_removed=False) -> list[GroupPart]
GroupPart.as_entry() -> {"id", "company_id", "fiscal_year", "name", "own", "method", "held", "value",
    "currency", "figures": {role: {"figure", "page", "scale"}}, "amounts": {role: str}, "quotes",
    "definition", "definition_page", "other_class", "other_class_page", "from_company", "created_by_group",
    "created_by_group_page", "settled_by", "adjusted_name", "pdf_sha256", "pdf_path", "reason"}
```

`value` and every `amounts` entry are strings in units (currency units, or shares; `share` as a fraction).

- [ ] **Step 1: write the failing tests**

`tests/test_parts_record.py`:

```python
"""``valor group-part`` (spec of the sum of the parts, A and B): the lender answer first, then each part with
its figures and passages checked against the page."""

from datetime import date
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_printed import LEI, page
from test_printed_cli import run

from valor import parts
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.model import Fact, Source, Status
from valor.realestate import GENERAL, Kind
from valor.runfile import sha256_file
from valor.stakes import OCI_EQUITY
from valor.store import Company, Document, Store

CLOSE = "at 31 December 2025"
PAGES = [
    page("Stakes",
         (f"Telefonica shares held {CLOSE}", "49,545,262"),
         (f"Telefonica price {CLOSE}", "3.488"),
         (f"Telefonica stake value {CLOSE}", "172,812"),
         ("Telefonica shares carrying amount", "172,812"),
         (f"Buenos Aires appraisal value {CLOSE}", "67,759"),
         ("Buenos Aires property carrying amount", "49,368"),
         ("Exor closing price in March 2026", "70.00"),
         ("Telefonica hedge carrying amount", "(50,000)"),
         ("The group lends nothing to customers", None)),
    page("Definitions",
         ("The properties were appraised by an independent expert", None),
         (f"Value in use of the listed stake {CLOSE}", "36,633"),
         ("Listed stake carrying amount", "36,000")),
    page("Options",
         ("Inchcape price at the date of exercise", "7.60"),
         (f"Inchcape shares held {CLOSE}", "10,000,000"),
         ("Inchcape carrying amount of the shares", "70,000"),
         (f"Balance sheet {CLOSE}", None)),
]
SHARES = f"Telefonica shares held {CLOSE} 49,545,262"
PRICE = f"Telefonica price {CLOSE} 3.488"
VALUE = f"Telefonica stake value {CLOSE} 172,812"
CARRYING = "Telefonica shares carrying amount 172,812"
APPRAISAL = f"Buenos Aires appraisal value {CLOSE} 67,759"
PROPERTY = "Buenos Aires property carrying amount 49,368"
APPRAISER = "The properties were appraised by an independent expert"
NONE_LENDS = "The group lends nothing to customers"
SIGNS = {"ifrs-full:NoncurrentFinancialAssets": "220084000", "ifrs-full:InvestmentProperty": "49368000"}


def facts():
    lines = {"revenue": 4_930_329_000, "total_assets": 4_911_685_000, "associates_investments": 260_716_000,
             "cash": 1_180_348_000}
    return [Fact(LEI, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in lines.items()]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Prosegur", ticker="PSG", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "parts.pdf", PAGES)


def general(**changes):
    return Kind(**({"kind": GENERAL, "also": None, "candidate": None, "evidence": {}, "set_by_hand": None}
                   | changes))


def lend(store, pdf, answer="none", **changes):
    args = dict(company_id=LEI, answer=answer, pdf=pdf, page=1, quote=NONE_LENDS, kind=general())
    return parts.set_lender(store, **(args | changes))


def add(store, pdf, **changes):
    args = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="note 12", grid=Grid(facts()), signs=SIGNS,
                kind=general(), reporting_currency="EUR", name="Telefonica", method="market",
                held="financial", shares="49545262", price="3.488", carrying="172812", scale="thousands",
                page=1, quotes=[SHARES, PRICE, CARRYING])
    return parts.add_group_part(store, **(args | changes))


def refused(store, pdf, code, **changes):
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, **changes)
    assert caught.value.code == code, str(caught.value)


def test_no_record_before_the_lender_answer(store, pdf):
    refused(store, pdf, "lender_not_answered")


def test_a_material_lender_refuses_every_record(store, pdf):
    lend(store, pdf, "material")
    refused(store, pdf, "financial_part_consolidated")


def test_material_is_not_taken_over_parts_in_force(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        lend(store, pdf, "material")
    assert caught.value.code == "financial_part_consolidated"
    assert parts.lender_for(store, LEI)["answer"] == "none"


@pytest.mark.parametrize(("kind", "code"), [
    (general(kind="property_owner"), "parts_not_for_kind"),
    (general(candidate={"kind": "holding"}), "kind_undecided")])
def test_parts_are_of_a_general_company(store, pdf, kind, code):
    with pytest.raises(parts.PartError) as caught:
        lend(store, pdf, kind=kind)
    assert caught.value.code == code


def test_a_listed_stake_is_shares_by_price(store, pdf):
    lend(store, pdf)
    row = add(store, pdf)
    entry = row.as_entry()
    assert entry["value"] == "172813873.856" and entry["held"] == "financial" and not entry["own"]
    assert entry["amounts"] == {"shares": "49545262", "price": "3.488", "carrying": "172812000"}
    assert parts.group_parts_for(store, LEI) == [row]


def test_the_three_figures_must_agree(store, pdf):
    lend(store, pdf)
    add(store, pdf, value="172812", quotes=[SHARES, PRICE, VALUE, CARRYING])
    refused(store, pdf, "group_part_figures_disagree", name="Other", value="67759", shares="49545262",
            quotes=[SHARES, PRICE, APPRAISAL, CARRYING])


def test_the_same_part_is_recorded_once(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    refused(store, pdf, "group_part_exists")
    refused(store, pdf, "group_part_exists", name="Telefonica SA")  # the same figures under another name


def test_an_appraised_property_needs_its_definition(store, pdf):
    lend(store, pdf)
    args = dict(name="Buenos Aires property", method="appraised", held="property", shares=None, price=None,
                value="67759", carrying="49368", quotes=[APPRAISAL, PROPERTY])
    refused(store, pdf, "usage", **args)
    row = add(store, pdf, **args, definition=APPRAISER, definition_page=2)
    assert row.value == Decimal("67759000")


def test_a_value_in_use_is_no_value_of_a_part(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_value_in_use", name="VW", method="stated", shares=None, price=None,
            value="36633", carrying="36000", page=2, definition=APPRAISER, definition_page=2,
            quotes=[f"Value in use of the listed stake {CLOSE} 36,633",
                    "Listed stake carrying amount 36,000"])


def test_a_price_of_another_day_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", price="70.00",
            quotes=[SHARES, "Exor closing price in March 2026 70.00", CARRYING])
    refused(store, pdf, "group_part_date_not_close", name="Inchcape", shares="10000000", price="7.60",
            carrying="70000", page=3,
            quotes=["Inchcape price at the date of exercise 7.60", f"Inchcape shares held {CLOSE} 10,000,000",
                    "Inchcape carrying amount of the shares 70,000", f"Balance sheet {CLOSE}"])


@pytest.mark.parametrize(("text", "close", "other"), [
    ("cerro el 31 de diciembre en 2,60", True, False),
    ("At 31 December 2025, the price closed at EUR 0.63", True, False),
    ("December 31, 2025", True, False),
    ("31.12.2025 and 2025-12-31", True, False),
    ("at year-end", True, False),
    ("December 2025", True, False),
    ("March 2026", False, True),
    ("on 31 December 2024", False, True),
    ("at the date of exercise", False, True),
    ("1,484,913,487 shares", False, False)])
def test_what_a_quotation_says_of_the_date(text, close, other):
    end = date(2025, 12, 31)
    assert (parts.names_close(text, end), parts.other_date(text, end)) == (close, other)


def test_a_part_larger_than_its_balance_line_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_too_large", signs={"ifrs-full:NoncurrentFinancialAssets": "100000000"})


def test_a_stake_at_fair_value_is_not_refused_by_the_line_of_the_others(store, pdf):
    lend(store, pdf)
    add(store, pdf, signs={"ifrs-full:OtherNoncurrentFinancialAssets": "5000000", OCI_EQUITY: "172812000"})


def test_without_tags_the_ceiling_is_what_cannot_be_something_else(store, pdf):
    lend(store, pdf)
    add(store, pdf, signs={})


def test_a_year_not_stored_and_a_removed_part(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_year_not_stored", fiscal_year=2019)
    row = add(store, pdf)
    parts.remove_group_part(store, LEI, row.id)
    assert parts.group_parts_for(store, LEI) == [] and add(store, pdf).id != row.id
    with pytest.raises(parts.PartError) as caught:
        parts.remove_group_part(store, LEI, row.id)
    assert caught.value.code == "group_part_not_found"


@pytest.mark.parametrize("company", [
    Company("cik:1", "Loews", currency="USD", accounting_standard="us-gaap"),
    Company("cik:2", "Foreign filer", currency="USD", detail={"source": "sec_xbrl"}),
    Company("pdf:CH0000000015", "Swiss", currency="CHF", accounting_standard="us-gaap",
            detail={"source": "pdf"})])
def test_an_sec_filer_or_us_gaap_accounts_have_no_parts(company):
    with pytest.raises(parts.PartError) as caught:
        parts.check_filer(company)
    assert caught.value.code == "parts_not_for_sec_filer"


def test_an_esef_company_passes_the_filer_test():
    parts.check_filer(Company(LEI, "Prosegur", currency="EUR", detail={"source": "esef_xbrl"}))


def test_a_figure_printed_only_in_parentheses_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_negative", method="book", shares=None, price=None, carrying="50,000",
            quotes=["Telefonica hedge carrying amount (50,000)"])


def test_a_definition_is_not_the_quotation_of_the_figure(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_definition_not_text", name="Buenos Aires property", method="appraised",
            held="property", shares=None, price=None, value="67759", carrying="49368",
            definition=APPRAISAL, definition_page=1, quotes=[APPRAISAL, PROPERTY])


@pytest.mark.parametrize("changes", [dict(reason="one\ntwo"), dict(reason="x" * 1001), dict(name="N" * 121)])
def test_typed_text_is_one_short_line(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **changes)


def test_a_report_of_another_company_is_refused(store, pdf):
    lend(store, pdf)
    store.upsert_company(Company("lei:OTHER", "Other", currency="EUR"))
    digest = sha256_file(pdf)
    store.upsert_document(Document(f"pdf:{digest}", "lei:OTHER", "pdf_report", str(pdf), str(pdf), digest,
                                   "2026-01-01"))
    refused(store, pdf, "group_part_pdf_of_another_company")
    add(store, pdf, own_companies=["lei:OTHER"])  # its cross-check, or the subsidiary of the part


def test_book_is_a_name_and_its_carrying_amount(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, method="book", shares=None, price=None, quotes=[CARRYING])
    assert row.value is None
    refused(store, pdf, "usage", name="B", method="book", quotes=[SHARES, PRICE, CARRYING])
    refused(store, pdf, "usage", name="C", method="multiple")
    refused(store, pdf, "usage", name="D", carrying=None, quotes=[SHARES, PRICE])


def test_the_command_records_the_answer_about_lenders_and_gaps_shows_it(tmp_path, pdf):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    esef = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
            "mapping_version": load_ifrs(chart)[1].version}
    s.upsert_company(Company(LEI, "Prosegur", ticker="PSG", currency="EUR", accounting_standard="ifrs-full",
                             detail=esef))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert run(env, "group-part", "PSG")[1]["error"] == "usage"
    code, out = run(env, "group-part", "PSG", "lender", "none", "--pdf", str(pdf), "--page", "1", "--quote",
                    NONE_LENDS)
    assert code == 0, out
    assert run(env, "gaps", "PSG")[1]["lender"] == "none"
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_record.py -q`
Expected: FAIL at import, `ImportError: cannot import name 'parts' from 'valor'`.

- [ ] **Step 3: the tables**

In `tests/test_store.py`, `test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact` lists
the tables added since schema 5, which are now:

```python
    added = {"group_lender", "group_part", "own_cash", "printed_measure", "share_count"}
```

In `src/valor/store.py`, after `SCHEMA_V10`, and append `SCHEMA_V11` to `MIGRATIONS`:

```python
# The parts of a general company (sum of the parts, B): one row per part and year, plus the owner's own market
# value (own = 1), and the answer about lenders (A). The columns Task 6 fills are here from the start.
SCHEMA_V11 = """
CREATE TABLE IF NOT EXISTS group_part (
    id INTEGER PRIMARY KEY AUTOINCREMENT, company_id TEXT NOT NULL REFERENCES company(company_id),
    fiscal_year INTEGER NOT NULL, name TEXT NOT NULL, own INTEGER NOT NULL DEFAULT 0,
    method TEXT NOT NULL CHECK (method IN ('market','appraised','stated','book')),
    held TEXT CHECK (held IN ('consolidated','associate','financial','property')),
    value TEXT, currency TEXT NOT NULL, figures TEXT NOT NULL, quotes TEXT NOT NULL,
    definition TEXT, definition_page INTEGER, other_class TEXT, other_class_page INTEGER,
    from_company TEXT REFERENCES company(company_id), created_by_group TEXT, created_by_group_page INTEGER,
    settled_by TEXT, adjusted_name TEXT, pdf_sha256 TEXT NOT NULL, pdf_path TEXT NOT NULL,
    reason TEXT NOT NULL, created_at TEXT NOT NULL, removed_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS group_part_active ON group_part (company_id, fiscal_year, name)
    WHERE removed_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS group_part_own ON group_part (company_id, fiscal_year)
    WHERE own = 1 AND removed_at IS NULL;
CREATE TABLE IF NOT EXISTS group_lender (
    company_id TEXT PRIMARY KEY REFERENCES company(company_id),
    answer TEXT NOT NULL CHECK (answer IN ('none','material','unknown')),
    quote TEXT NOT NULL, page INTEGER NOT NULL, pdf_sha256 TEXT NOT NULL, pdf_path TEXT NOT NULL,
    created_at TEXT NOT NULL);
"""
```

- [ ] **Step 4: `src/valor/parts.py`**

```python
"""The parts of a general company (spec of the sum of the parts, A and B), recorded with
``valor group-part``. A part is what the report calls it, with its method, value and what the balance sheet
has for it, each figure read on a page with the passage that prints it, checked as a printed measure is.

That a figure is of this part and of this date is a judgement; the engine checks what is literal: the
passages, the figures in them, that the date quoted is the close, that value, shares and price agree, and that
the carrying amounts fit in their balance line. A multiple, a discounted cash flow or a target is not a
method."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Any

from valor.calc import Grid
from valor.model import Source
from valor.pagequote import MAX_QUOTES, PageQuoteError, check_on_page, check_quotes, printed_values
from valor.printed import (
    BACKS,
    FIGURE,
    Part,
    PrintedMeasureError,
    _check_definition,
    _check_figure,
    _check_typed_text,
    _only_negative,
    _placed,
    _quoted_on,
)
from valor.realestate import GENERAL, Kind
from valor.runfile import sha256_file
from valor.sharecount import quoted_marks
from valor.stakes import INVESTMENT_PROPERTY, financial_line
from valor.store import Company, Store

METHODS = ("market", "appraised", "stated", "book")
VALUED = METHODS[:3]
HELD = ("consolidated", "associate", "financial", "property")
LENDER = ("none", "material", "unknown")
SCALES = {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}
MONEY = ("value", "carrying", "less", "group_goodwill", "adjusted")
COUNTS = ("shares", "issued", "treasury")
TYPED = ("price", "share")
# balance lines that cannot hold a part, for the ceiling of one with no line of its own tagged
NOT_A_HOLDER = ("cash", "liquid_investments", "restricted_cash", "client_funds_assets", "trade_receivables",
                "inventories", "rou_assets", "goodwill", "other_intangibles", "associates_investments")
FIT = Decimal("1.005")  # the rounding of several printed figures
VALUE_IN_USE = re.compile(r"(?i)\b(?:value[- ]in[- ]use|valor en uso|nutzungswert|valeur d'utilité|"
                          r"valore d'uso)\b")


class PartError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _usage(message: str) -> PartError:
    return PartError("usage", message)


CHECKS = {"printed_measure_definition_not_text": "group_part_definition_not_text"}


@contextmanager
def _as_a_part() -> Iterator[None]:
    """A refusal of a check of ``printed``, under the codes of this command."""
    try:
        yield
    except PrintedMeasureError as exc:
        raise PartError(CHECKS.get(exc.code, exc.code), str(exc)) from exc


def check_filer(company: Company) -> None:
    """The section is not offered to an SEC filer in this design (A, last row)."""
    filed = (company.detail or {}).get("source", Source.SEC_XBRL.value) == Source.SEC_XBRL.value
    if filed or company.accounting_standard == "us-gaap":
        raise PartError("parts_not_for_sec_filer", "the parts of an SEC filer, or of US GAAP accounts, need "
                                                   "a design of their own: not offered")


def _check_owner(store: Store, pdf: Path, own: set[str]) -> None:
    """The PDF is not a stored report of a company that has nothing to do with this one."""
    digest = sha256_file(pdf)
    for other in store.companies():
        if other.company_id not in own and (
                any(r.report_id == digest for r in store.pdf_reports(other.company_id))
                or any(d.url == f"pdf:{digest}" for d in store.documents(other.company_id))):
            raise PartError("group_part_pdf_of_another_company",
                            f"this PDF is a report of {other.company_id}, not of this company")


@dataclass(frozen=True)
class GroupPart:
    id: int
    company_id: str
    fiscal_year: int
    name: str
    own: bool
    method: str
    held: str | None
    value: Decimal | None
    currency: str
    figures: Mapping[str, Part]
    quotes: tuple[str, ...]
    definition: str | None
    definition_page: int | None
    other_class: str | None
    other_class_page: int | None
    from_company: str | None
    created_by_group: str | None
    created_by_group_page: int | None
    settled_by: Mapping[str, Any] | None
    adjusted_name: str | None
    pdf_sha256: str
    pdf_path: str
    reason: str
    created_at: str
    removed_at: str | None = None

    def as_entry(self) -> dict[str, Any]:
        out = asdict(self)
        del out["created_at"], out["removed_at"]
        out["value"] = None if self.value is None else format(self.value, "f")
        out["figures"] = {role: asdict(part) for role, part in self.figures.items()}
        out["amounts"] = {role: format(amount(role, part), "f") for role, part in self.figures.items()}
        out["quotes"] = list(self.quotes)
        return out


# ---- figures ---------------------------------------------------------------------------------


def amount(role: str, part: Part) -> Decimal:
    """A figure in units: money and counts by their scale, a share of the capital as a fraction."""
    with localcontext(Context(prec=len(part.figure) + 20)):
        number = Decimal(part.figure.replace(",", ""))
        if role == "share":
            return number / 100
        return number if role == "price" else number * SCALES[part.scale]


def _half_unit(role: str, part: Part) -> Decimal:
    """Half of the last digit printed, in the units of ``amount``."""
    exponent = Decimal(part.figure.replace(",", "")).as_tuple().exponent
    half = Decimal(5).scaleb(exponent - 1)
    if role == "share":
        return half / 100
    return half if role == "price" else half * SCALES[part.scale]


def agree(found: Decimal, factors: Sequence[tuple[str, Part]], printed: tuple[str, Part]) -> bool:
    """Whether the product of ``factors``, ``found``, is the ``printed`` figure up to the rounding of the
    digits of all of them."""
    slack = sum((_half_unit(r, p) / amount(r, p) for r, p in factors), Decimal(0)) * abs(found)
    return abs(found - amount(*printed)) <= slack + _half_unit(*printed)


def _figure(role: str, text: str, page: int | None, scale: str | None) -> Part:
    """``<N>`` on ``--page``, or ``<N>@<page>[:<scale>]``. ``--scale`` is of the money figures; a count is in
    units unless it says otherwise; a price and a percentage have no scale."""
    option = f"--{role.replace('_', '-')}"
    default = scale if role in MONEY else "units"
    if "@" in text:
        try:
            part, _ = _placed(text, default, option)
        except PrintedMeasureError as exc:
            raise PartError(exc.code, str(exc)) from exc
    else:
        if page is None or page < 1:
            raise _usage(f"{option} needs its page: --page, or <figure>@<page>")
        if default not in SCALES:
            raise _usage(f"--scale is one of {', '.join(SCALES)}, not {default!r}")
        if not (text.isascii() and FIGURE.fullmatch(text)):
            raise _usage(f"{option} is a figure as printed, not {text!r}")
        part = Part(text, page, default)
    if Decimal(part.figure.replace(",", "")) <= 0:
        raise _usage(f"{option} is more than 0")
    return Part(part.figure, part.page, None if role in TYPED else part.scale)


def _value(figures: Mapping[str, Part]) -> Decimal | None:
    """Shares by price, or issued shares by price by the share owned; a printed value wins when it agrees."""
    roles: tuple[str, ...] = ()
    if "shares" in figures and "price" in figures:
        roles = ("shares", "price")
    elif all(r in figures for r in ("issued", "price", "share")):
        roles = ("issued", "price", "share")
    computed = None
    if roles:
        computed = Decimal(1)
        for role in roles:
            computed *= amount(role, figures[role])
    printed = figures.get("value")
    if printed is None:
        return computed
    if computed is not None and not agree(computed, [(r, figures[r]) for r in roles], ("value", printed)):
        raise PartError("group_part_figures_disagree",
                        f"{' x '.join(roles)} is {computed}, and --value says {amount('value', printed)}")
    return amount("value", printed)


# ---- dates -----------------------------------------------------------------------------------

_MONTHS = ("january enero januar janvier gennaio jan ene", "february febrero februar février febbraio feb",
           "march marzo märz mars mar", "april abril avril aprile apr abr", "may mayo mai maggio",
           "june junio juni juin giugno jun", "july julio juli juillet luglio jul",
           "august agosto août aug ago", "september septiembre septembre settembre sep sept",
           "october octubre oktober octobre ottobre oct", "november noviembre novembre nov",
           "december diciembre dezember décembre dicembre dec dic")
MONTHS = {name: number for number, names in enumerate(_MONTHS, start=1) for name in names.split()}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
_DMY = re.compile(rf"\b(\d{{1,2}})(?:\.|º)?\s+(?:de\s+)?({_MONTH})\b\.?(?:\s*(?:,|de|del)?\s*(\d{{4}})\b)?")
_MDY = re.compile(rf"\b({_MONTH})\.?\s+(\d{{1,2}})(?!\d)(?:\s*,?\s*(\d{{4}})\b)?")
_MY = re.compile(rf"\b({_MONTH})\.?\s+(?:de\s+|del\s+)?(\d{{4}})\b")
_NUMERIC = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
CLOSE_WORDS = re.compile(r"\b(?:year[- ]end|cierre del ejercicio|fecha de cierre|balance[- ]sheet date)\b")
OTHER_DAY = re.compile(r"\b(?:date of (?:exercise|grant|acquisition|signing|approval|the transaction|issue)|"
                       r"fecha de (?:ejercicio|concesión|adquisición|firma|formulación))\b")


def _dates(text: str) -> list[tuple[int | None, int, int | None]]:
    """(day, month, year) of every date of a quotation, the parts it does not give as ``None``."""
    found: list[tuple[int | None, int, int | None]] = []
    rest = text.casefold()

    def take(pattern: re.Pattern, read) -> None:
        nonlocal rest
        for m in pattern.finditer(rest):
            found.append(read(m))
        rest = pattern.sub(" ", rest)

    take(_ISO, lambda m: (int(m[3]), int(m[2]), int(m[1])))
    take(_NUMERIC, lambda m: (int(m[1]), int(m[2]), int(m[3])))
    take(_DMY, lambda m: (int(m[1]), MONTHS[m[2]], int(m[3]) if m[3] else None))
    take(_MDY, lambda m: (int(m[2]), MONTHS[m[1]], int(m[3]) if m[3] else None))
    take(_MY, lambda m: (None, MONTHS[m[1]], int(m[2])))
    return found


def _is_close(found: tuple[int | None, int, int | None], end: date) -> bool:
    day, month, year = found
    return month == end.month and day in (None, end.day) and year in (None, end.year)


def names_close(text: str, end: date) -> bool:
    return bool(CLOSE_WORDS.search(text.casefold())) or any(_is_close(d, end) for d in _dates(text))


def other_date(text: str, end: date) -> bool:
    return bool(OTHER_DAY.search(text.casefold())) or any(not _is_close(d, end) for d in _dates(text))


def _check_date(figures: Mapping[str, Part], held: Mapping[int, Sequence[str]], marks: Mapping,
                end: date) -> None:
    """The quotation that prints the price (or the value) names no other day, and a quotation of its page
    names the close."""
    part = figures.get("price") or figures.get("value")
    if part is None:
        return
    wanted = Decimal(part.figure.replace(",", ""))
    printing = [q for q in held[part.page] if wanted in printed_values(q, marks[part.page])]
    if not (any(names_close(q, end) for q in held[part.page])
            and any(not other_date(q, end) for q in printing)):
        raise PartError("group_part_date_not_close",
                        f"the figure of a part is of {end.isoformat()}: quote a passage of page {part.page} "
                        "that names that day, and the one that prints the figure names no other")


# ---- the balance sheet -----------------------------------------------------------------------


def ceiling(grid: Grid, signs: Mapping[str, str], year: int, held: str) -> Decimal | None:
    """What the balance sheet can hold of parts ``held`` that way; ``None`` when nothing says."""
    def line(name: str) -> Decimal:
        return grid.v(name, year).value or Decimal(0)

    if held == "associate" and grid.v("associates_investments", year).value is not None:
        return line("associates_investments")
    if held == "property" and INVESTMENT_PROPERTY in signs:
        return Decimal(signs[INVESTMENT_PROPERTY])
    tagged = financial_line(signs)
    if held == "financial" and tagged is not None:
        return tagged + sum(map(line, ("other_current_financial_assets", "marketable_current",
                                       "marketable_noncurrent")), Decimal(0))
    total = grid.v("total_assets", year).value
    if total is None:
        return None
    not_holders = (*NOT_A_HOLDER, *(("ppe_net",) if held == "financial" else ()))
    return total - sum(map(line, not_holders), Decimal(0))


# ---- the store -------------------------------------------------------------------------------


def _check_kind(kind: Kind) -> None:
    if kind.candidate is not None:
        raise PartError("kind_undecided", "the kind of this company is undecided: answer it first")
    if kind.kind != GENERAL:
        raise PartError("parts_not_for_kind", "the parts are of a general company: a property company or a "
                                              "developer has its own measures")


def lender_for(store: Store, company_id: str) -> dict[str, Any] | None:
    row = store.conn.execute("SELECT * FROM group_lender WHERE company_id = ?", (company_id,)).fetchone()
    return None if row is None else dict(row)


def set_lender(store: Store, *, company_id: str, answer: str, pdf: Path, page: int, quote: str, kind: Kind,
               own_companies: Sequence[str] = (), now: datetime | None = None) -> dict[str, Any]:
    """The answer about lenders (A), with its passage; a later answer replaces it."""
    if answer not in LENDER:
        raise _usage(f"lender is {'|'.join(LENDER)}")
    _check_kind(kind)
    _check_owner(store, pdf, {company_id, *own_companies})
    try:
        check_quotes([quote], BACKS)
        check_on_page(pdf, page, [quote], BACKS)
    except PageQuoteError as exc:
        raise PartError(exc.code, str(exc)) from exc
    if answer == "material" and group_parts_for(store, company_id):
        raise PartError("financial_part_consolidated",
                        "with a material lending business consolidated there are no parts: remove them first")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.atomic() as db:
        db.execute("INSERT OR REPLACE INTO group_lender (company_id, answer, quote, page, pdf_sha256, "
                   "pdf_path, created_at) VALUES (?,?,?,?,?,?,?)",
                   (company_id, answer, " ".join(quote.split()), page, sha256_file(pdf), str(pdf.resolve()),
                    stamp))
    return lender_for(store, company_id)


def _row(row: sqlite3.Row) -> GroupPart:
    data = dict(row)
    return GroupPart(**{
        **data, "own": bool(data["own"]),
        "value": None if data["value"] is None else Decimal(data["value"]),
        "figures": {role: Part(**p) for role, p in json.loads(data["figures"]).items()},
        "quotes": tuple(json.loads(data["quotes"])),
        "settled_by": None if data["settled_by"] is None else json.loads(data["settled_by"])})


def group_parts_for(store: Store, company_id: str, include_removed: bool = False) -> list[GroupPart]:
    query = "SELECT * FROM group_part WHERE company_id = ?"
    if not include_removed:
        query += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(query + " ORDER BY id", (company_id,))]


def remove_group_part(store: Store, company_id: str, ident: int, *,
                      now: datetime | None = None) -> GroupPart:
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.atomic() as db:
        cur = db.execute("UPDATE group_part SET removed_at = ? WHERE id = ? AND company_id = ? AND "
                         "removed_at IS NULL", (stamp, ident, company_id))
    if cur.rowcount != 1:
        raise PartError("group_part_not_found", f"no part {ident} in force for this company")
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (ident,)).fetchone())


def _check_once(held: Sequence[GroupPart], name: str, own: bool, figures: Mapping[str, Part]) -> None:
    """One part per name, and one name per figure: the value, or the shares, of one part is of no other."""
    for other in held:
        same = [r for r in ("value", "shares", "issued") if r in figures
                and other.figures.get(r) == figures[r]]
        if other.name.casefold() == name.casefold() or (own and other.own) or same:
            raise PartError("group_part_exists",
                            f"{other.name!r} (id {other.id}) already holds this name or figure: remove it "
                            "first")


def add_group_part(
        store: Store, *, company_id: str, fiscal_year: int, pdf: Path, quotes: Sequence[str], reason: str,
        grid: Grid, signs: Mapping[str, str], kind: Kind, reporting_currency: str | None, name: str | None,
        method: str | None, held: str | None = None, value: str | None = None, shares: str | None = None,
        price: str | None = None, share: str | None = None, carrying: str | None = None,
        less: str | None = None, scale: str | None = None, page: int | None = None,
        currency: str | None = None, definition: str | None = None, definition_page: int | None = None,
        other_class: str | None = None, other_class_page: int | None = None,
        own_companies: Sequence[str] = (), now: datetime | None = None) -> GroupPart:
    """Record a part after every check; nothing is written if one fails."""
    name = " ".join((name or "").split())
    if not name or not reason.strip():
        raise _usage("a part needs --name and --reason")
    with _as_a_part():
        for option, text in (("--name", name), ("--reason", reason), ("--definition", definition)):
            _check_typed_text(option, text)
    if method not in METHODS:
        raise _usage(f"--method is {'|'.join(METHODS)}: a multiple, a discounted cash flow or a target is "
                     "no value of a part")
    if held not in HELD:
        raise _usage(f"--held is {'|'.join(HELD)}")
    _check_kind(kind)
    lender = lender_for(store, company_id)
    if lender is None:
        raise PartError("lender_not_answered", "answer about lenders first: valor group-part <company> "
                                               "lender none|material|unknown --pdf --page --quote")
    if lender["answer"] == "material":
        raise PartError("financial_part_consolidated", "the company consolidates a material lending business")
    _check_owner(store, pdf, {company_id, *own_companies})

    texts = {"value": value, "shares": shares, "price": price, "share": share, "carrying": carrying,
             "less": less}
    figures = {role: _figure(role, text, page, scale) for role, text in texts.items() if text is not None}
    if carrying is None:
        raise _usage("--carrying is what the balance sheet has for the part, with its page")
    if method == "book" and {"value", "shares", "price"} & set(figures):
        raise _usage("--method book records the carrying amount only")
    if method == "market" and "value" not in figures and not {"shares", "price"} <= set(figures):
        raise _usage("--method market takes --shares and --price, or --value")
    if method in ("appraised", "stated"):
        if "value" not in figures or definition is None or definition_page is None:
            raise _usage(f"--method {method} takes --value, --definition and --definition-page")
    if ((definition is None) != (definition_page is None)
            or (other_class is None) != (other_class_page is None)):
        raise _usage("a passage and its page go together")

    currency = currency or reporting_currency
    if reporting_currency is None or not (currency and len(currency) == 3 and currency.isupper()):
        raise PartError("group_part_currency", "the company needs a stored currency, and --currency is a "
                                               "three letter code")
    years = grid.years
    if fiscal_year not in years:
        raise PartError("group_part_year_not_stored",
                        f"fiscal year {fiscal_year} is not stored (stored: {', '.join(map(str, years))})")
    end = date.fromisoformat(grid.period_end(fiscal_year))

    try:
        check_quotes(quotes, BACKS, max(MAX_QUOTES, len(figures) + 1))
        held_on = _quoted_on(pdf, quotes, [p.page for p in figures.values()])
        marks = {p: quoted_marks(pdf, p, held_on[p]) for p in held_on}
        for role, part in figures.items():
            _check_figure(pdf, part, held_on, marks[part.page])
            # what is taken away (--less, --treasury) may well be printed in parentheses
            taken_away = role in ("less", "treasury")
            if not taken_away and _only_negative(part.figure, held_on[part.page], marks[part.page]):
                raise PartError("group_part_negative",
                                f"{part.figure} is printed only with a minus or in parentheses: a part is "
                                "recorded with a figure above 0")
        if definition is not None:
            with _as_a_part():
                _check_definition(definition, quotes, [p.figure for p in figures.values()])
        for passage, on in ((definition, definition_page), (other_class, other_class_page)):
            if passage is not None:
                check_quotes([passage], BACKS)
                check_on_page(pdf, on, [passage], BACKS)
    except PageQuoteError as exc:
        raise PartError(exc.code, str(exc)) from exc
    if method in ("appraised", "stated") and any(VALUE_IN_USE.search(t) for t in (*quotes, definition)):
        raise PartError("group_part_value_in_use", "a value in use is no market value of a part")
    if method != "book":
        _check_date(figures, held_on, marks, end)
    total = None if method == "book" else _value(figures)

    in_year = [p for p in group_parts_for(store, company_id) if p.fiscal_year == fiscal_year]
    _check_once(in_year, name, False, figures)
    if held != "consolidated":
        booked = [amount("carrying", p.figures["carrying"])
                  - (amount("less", p.figures["less"]) if "less" in p.figures else 0)
                  for p in in_year if p.held == held and "carrying" in p.figures]
        mine = amount("carrying", figures["carrying"]) - (
            amount("less", figures["less"]) if "less" in figures else 0)
        most = ceiling(grid, signs, fiscal_year, held)
        if most is not None and sum(booked, mine) > most * FIT:
            raise PartError("group_part_too_large",
                            f"the {held} parts would carry {sum(booked, mine)} and the balance sheet holds "
                            f"{most}")

    row = dict(
        company_id=company_id, fiscal_year=fiscal_year, name=name, own=0, method=method, held=held,
        value=None if total is None else format(total, "f"), currency=currency,
        figures=json.dumps({r: asdict(p) for r, p in figures.items()}),
        quotes=json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
        definition=None if definition is None else " ".join(definition.split()),
        definition_page=definition_page,
        other_class=None if other_class is None else " ".join(other_class.split()),
        other_class_page=other_class_page, pdf_sha256=sha256_file(pdf), pdf_path=str(pdf.resolve()),
        reason=reason.strip(), created_at=(now or datetime.now()).isoformat(timespec="seconds"))
    return _insert(store, row)


def _insert(store: Store, row: Mapping[str, Any]) -> GroupPart:
    columns = ", ".join(row)
    marks = ", ".join("?" * len(row))
    try:
        with store.atomic() as db:
            cur = db.execute(f"INSERT INTO group_part ({columns}) VALUES ({marks})", tuple(row.values()))
    except sqlite3.IntegrityError as exc:
        raise PartError("group_part_exists", "there is already a part of that name in force") from exc
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (cur.lastrowid,)).fetchone())
```

If a reviewer prefers no private imports from `printed`, rename `_placed`, `_quoted_on` and `_check_figure` to public names in
`printed.py` in this task.

- [ ] **Step 5: the command**

In `cli.py`:

```python
GROUP_PART_USAGE = ('usage: valor group-part <company> --name "<name>" --fiscal-year <Y> '
                    '--method market|appraised|stated|book --held consolidated|associate|financial|property '
                    '[--value <N>] [--shares <N> --price <N>] [--share <N>] --carrying <N> [--less <N>] '
                    '--page <N> [--scale <s>] [--currency <code>] --pdf <path> --quote "<text>" [...] '
                    '--reason "<text>" [--definition "<text>" --definition-page <N>] '
                    '[--other-class "<text>" --other-class-page <N>]; '
                    'or: valor group-part <company> lender none|material|unknown --pdf <path> --page <N> '
                    '--quote "<text>"; or: valor group-part <company> remove <id>')
GROUP_PART_OPTIONS = ("name", "method", "held", "value", "shares", "price", "share", "carrying", "less",
                      "scale", "page", "currency", "definition", "definition_page", "other_class",
                      "other_class_page")


def cmd_group_part(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record a part of the sum of the parts, the answer about lenders, or remove a part."""
    rest = args.rest
    given = {name: getattr(args, name) for name in GROUP_PART_OPTIONS}
    try:
        company = _resolve_stored(ctx, rest[0])
        if len(rest) == 3 and rest[1] == "remove":
            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18):
                raise CliError("usage", GROUP_PART_USAGE)
            removed = parts.remove_group_part(ctx.store, company.company_id, int(rest[2]))
            _emit({**removed.as_entry(), "removed_at": removed.removed_at})
            return
        parts.check_filer(company)
        kind = realestate.kind_in(company)
        other = _linked(ctx, company)
        linked = [other.company_id] if other is not None else []
        if len(rest) == 3 and rest[1] == "lender":
            if args.pdf is None or args.page is None or args.quote is None or len(args.quote) != 1:
                raise CliError("usage", GROUP_PART_USAGE)
            _emit(parts.set_lender(ctx.store, company_id=company.company_id, answer=rest[2],
                                   pdf=Path(args.pdf), page=args.page, quote=args.quote[0], kind=kind,
                                   own_companies=linked))
            return
        needed = (args.fiscal_year, args.pdf, args.quote, args.reason)
        if len(rest) != 1 or any(v is None for v in needed):
            raise CliError("usage", GROUP_PART_USAGE)
        detail = company.detail or {}
        currency = company.currency
        if other is not None and detail["sources"]["primary"] != _source_of(company).value:
            currency = other.currency or currency
        created = parts.add_group_part(
            ctx.store, company_id=company.company_id, fiscal_year=args.fiscal_year, pdf=Path(args.pdf),
            quotes=args.quote, reason=args.reason, kind=kind, reporting_currency=currency,
            grid=Grid(_facts(ctx, company), detail.get("basis_events", ())),
            signs=detail.get("balance_signs", {}).get(str(args.fiscal_year), {}), own_companies=linked,
            **given)
    except parts.PartError as exc:
        raise CliError(exc.code, str(exc)) from exc
    name = company.ticker or company.company_id
    _emit({**created.as_entry(), "next": "recorded; `valor report-tables` uses it; undo with "
                                         f"`valor group-part {name} remove {created.id}`"})
```

In `printed.py`, `MAX_TYPED` gets `"--name": 120` and `"--adjusted-name": 120`.

Parser, beside `printed-measure`:

```python
    s = sub.add_parser("group-part", help="record a part of the sum of the parts, read on a page")
    s.add_argument("rest", nargs="+",
                   help="<company> | <company> lender none|material|unknown | <company> remove <id>")
    for option in ("--name", "--method", "--held", "--value", "--shares", "--price", "--share", "--carrying",
                   "--less", "--scale", "--definition", "--other-class", "--reason", "--pdf"):
        s.add_argument(option)
    s.add_argument("--currency", help="of --value and --price, when not that of the accounts; --carrying, "
                                      "--less and --adjusted are always in the reporting currency")
    for option in ("--fiscal-year", "--page", "--definition-page", "--other-class-page"):
        s.add_argument(option, type=int)
    s.add_argument("--quote", action="append")
    s.set_defaults(func=cmd_group_part)
```

(use the dispatch mechanism the other subcommands use, if it is not `set_defaults`).

- [ ] **Step 6: `gaps`**

In `cmd_gaps`, before its `_emit`, beside the listing of `printed_measures` (and `**of_parts,` goes into the
dict that `_emit` prints):

```python
    signs = (company.detail or {}).get("balance_signs", {})
    of_parts: dict[str, Any] = {}
    latest = latest_year(_facts(ctx, company))
    lines = {}
    if latest is not None:
        grid = Grid(_facts(ctx, company))
        year = latest[0]  # ``(fiscal year, period end)``
        held = grid.v("associates_investments", year).value
        lines = {**({"associates_investments": str(held)} if held else {}), **signs.get(str(year), {})}
    if lines and realestate.kind_in(company).kind == realestate.GENERAL:
        of_parts["may_hold_a_part"] = lines
    if recorded := parts.group_parts_for(ctx.store, company.company_id):
        of_parts["group_parts"] = [p.as_entry() for p in recorded]
    if lender := parts.lender_for(ctx.store, company.company_id):
        of_parts["lender"] = lender["answer"]
```

`latest_year` is `sharecount.latest_year`, which `cli.py` already imports.

- [ ] **Step 7: the contract**

In `contract.toml`, after `[commands.printed-measure]`, in its shape:

```toml
[commands.group-part]
reads = ["id", "fiscal_year", "name", "value", "amounts", "next"]
errors = ["usage", "lender_not_answered", "financial_part_consolidated", "parts_not_for_kind",
          "parts_not_for_sec_filer", "group_part_negative", "group_part_definition_not_text",
          "group_part_pdf_of_another_company", "ambiguous", "not_fetched",
          "kind_undecided", "group_part_exists", "group_part_not_found", "group_part_year_not_stored",
          "group_part_currency", "group_part_date_not_close", "group_part_figures_disagree",
          "group_part_value_in_use", "group_part_too_large", "page_unreadable", "page_no_text_layer",
          "page_quote_not_on_page", "page_figure_not_quoted"]
modules = ["parts.py", "pagequote.py"]
```

In `tests/test_skill_contract.py`, `test_every_json_field_the_skill_reads_is_in_the_real_output`, the command
needs a PDF page, so it joins `untested`, with its line in the comment above:

```python
    # ``group-part`` needs a PDF page: test_parts_record runs it
    untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                "pdf-recheck",
                "share-count", "own-cash", "printed-measure", "group-part"}
```

`tests/test_skill_contract.py` says which codes are missing or extra (it reads the `cli` function and the
modules named): add or remove exactly those.

- [ ] **Step 8: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_record.py tests/test_skill_contract.py tests/test_printed.py tests/test_printed_cli.py tests/test_store*.py tests/test_report_baseline.py -q`
Expected: PASS.

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: valor group-part records a part with its figures checked against the page"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if lender is None:"
new = "if False:"
tests = ["tests/test_parts_record.py"]
note = "a part recorded before the lender answer"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if computed is not None and not agree("
new = "if False and not agree("
tests = ["tests/test_parts_record.py"]
note = "a value that is not shares by price is taken"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if other.name.casefold() == name.casefold() or (own and other.own) or same:"
new = "if other.name.casefold() == name.casefold():"
tests = ["tests/test_parts_record.py"]
note = "one stake recorded twice under two names"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if method != \"book\":\n        _check_date("
new = "if False:\n        _check_date("
tests = ["tests/test_parts_record.py"]
note = "a price of another day is taken"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if most is not None and sum(booked, mine) > most * FIT:"
new = "if False:"
tests = ["tests/test_parts_record.py"]
note = "a part larger than its balance line"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "return month == end.month and day in (None, end.day) and year in (None, end.year)"
new = "return month == end.month"
tests = ["tests/test_parts_record.py"]
note = "a date of the year before passes as the close"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if filed or company.accounting_standard == \"us-gaap\":"
new = "if filed:"
tests = ["tests/test_parts_record.py"]
note = "US GAAP accounts from a PDF get the section"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if not taken_away and _only_negative("
new = "if False and _only_negative("
tests = ["tests/test_parts_record.py"]
note = "a figure in parentheses recorded above zero"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "_check_definition(definition, quotes, [p.figure for p in figures.values()])"
new = "pass"
tests = ["tests/test_parts_record.py"]
note = "the quotation of the figure passes as its definition"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "_check_typed_text(option, text)"
new = "pass"
tests = ["tests/test_parts_record.py"]
note = "a reason of many lines is stored"

[[mutation]]
task = "sotp-5"
file = "src/valor/parts.py"
old = "if other.company_id not in own and ("
new = "if False and ("
tests = ["tests/test_parts_record.py"]
note = "the report of another company backs a part"
```

---

### Task 6: own market value, consolidated subsidiaries and swapped names

**Files:**
- Modify: `src/valor/parts.py`
- Modify: `src/valor/cli.py` (`GROUP_PART_OPTIONS`, `GROUP_PART_USAGE`, `cmd_group_part`, parser)
- Modify: `plugin/skills/value-analyst/contract.toml`
- Test: `tests/test_parts_checks.py` (new)

**Interfaces:**
- Consumes: Task 5 (`parts.check_filer` too, for `--from`); `cli._analysable(ctx, ref)` for `--from`; `pdf_text.words_by_page(pdf)` (page, list of
  words), `pdf_text.rows(pdf, page)` (`Row.text`), `pagequote.printed_values`, `pagequote.fold`.
- Produces: `add_group_part` gains `own=False, issued=None, treasury=None, group_goodwill=None, adjusted=None,
  adjusted_name=None, sub: Sub | None = None, created_by_group=None, created_by_group_page=None,
  settled_by: Path | None = None, settled_quote=None`; `parts.Sub(company_id, currency, period_end)`;
  `parts.other_rows(pdf, figure, name, marks) -> list[int]`.

- [ ] **Step 1: write the failing tests**

`tests/test_parts_checks.py`:

```python
"""Own market value, a consolidated subsidiary and swapped names (spec of the sum of the parts, B)."""

from dataclasses import replace
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_parts_record import CLOSE, NONE_LENDS, facts, general
from test_printed import LEI, page
from test_printed_cli import run

from valor import parts
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.model import Source
from valor.store import Company, Store

SUB = parts.Sub("lei:CASH", "EUR", "2025-12-31")
# the holdings table of Industrivärden: the second row of pages 1 and 2 has the names swapped
PAGES = [
    page("Holdings",
         ("Skanska class A", "12,667,500"), ("Skanska class B", "19,500,000"),
         ("Skanska all classes", "32,167,500"),
         ("Ericsson class A", "86,052,615"), (f"Skanska price {CLOSE}", "245.00"),
         (f"Ericsson price {CLOSE}", "90.50"), ("Skanska stake per cent", "7.7"),
         ("Ericsson stake per cent", "2.6"), ("Skanska carrying amount", "7,881,000"),
         ("Ericsson carrying amount", "7,788,000"), (NONE_LENDS, None)),
    page("Note eleven",
         ("Ericsson class A", "12,667,500"), ("Skanska class A", "86,052,615")),
    page("Own shares",
         ("Shares issued at the year end", "545,026,866"), ("Treasury shares held", "12,295,374"),
         (f"The share closed {CLOSE} at", "2.60"), ("The group owns of its shares", "81.45"),
         (f"Cash share price {CLOSE}", "0.63"), ("Cash shares in issue", "1,484,913,487"),
         ("Goodwill of the subsidiary", "467,800"), ("The group floated the subsidiary in 2017", None)),
]
SETTLED = [page("Skanska annual report", ("Skanska shares issued at the year end", "418,000,000")),
           page("Ericsson annual report", ("Ericsson shares issued at the year end", "3,310,000,000"))]


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "holdings.pdf", PAGES)


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Holder", currency="EUR"))
    s.upsert_company(Company("lei:CASH", "Prosegur Cash", currency="EUR"))
    yield s
    s.close()


def big():
    """A balance sheet that can hold the stakes of a holding."""
    return [replace(f, value=f.value * 100) for f in facts()]


@pytest.fixture
def other(tmp_path):
    return make_pdf(tmp_path / "own-reports.pdf", SETTLED)


def lend(store, pdf):
    parts.set_lender(store, company_id=LEI, answer="none", pdf=pdf, page=1, quote=NONE_LENDS, kind=general())


def add(store, pdf, **changes):
    args = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="note", grid=Grid(big()), signs={},
                kind=general(), reporting_currency="EUR")
    return parts.add_group_part(store, **(args | changes))


def stake(company, shares, price, carrying, **changes):
    label = {"32,167,500": "Skanska all classes", "12,667,500": "Skanska class A",
             "86,052,615": "Ericsson class A"}[shares]
    stake_of = {"Skanska": "7.7", "Ericsson": "2.6"}[company]
    return dict(name=company, method="market", held="financial", shares=shares, price=price, share=stake_of,
                carrying=carrying, scale="thousands", page=1,
                quotes=[f"{label} {shares}", f"{company} price {CLOSE} {price}",
                        f"{company} stake per cent {stake_of}", f"{company} carrying amount {carrying}"],
                **changes)


def refused(store, pdf, code, **args):
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, **args)
    assert caught.value.code == code, str(caught.value)


def test_a_number_that_is_only_in_its_own_row_is_taken(store, pdf):
    lend(store, pdf)
    add(store, pdf, **stake("Skanska", "32,167,500", "245.00", "7,881,000"))


@pytest.mark.parametrize(("company", "shares"), [("Ericsson", "86,052,615"), ("Ericsson", "12,667,500")])
def test_a_number_in_the_row_of_another_name_is_refused(store, pdf, company, shares):
    lend(store, pdf)
    refused(store, pdf, "shares_under_two_names", **stake(company, shares, "90.50", "7,788,000"))


def settle(other, issued, on):
    company = {1: "Skanska", 2: "Ericsson"}[on]
    return dict(settled_by=other, issued=f"{issued}@{on}",
                settled_quote=f"{company} shares issued at the year end {issued}")


def test_the_own_report_settles_which_name_is_right(store, pdf, other):
    lend(store, pdf)
    add(store, pdf, **stake("Ericsson", "86,052,615", "90.50", "7,788,000",
                            **settle(other, "3,310,000,000", 2)))


def test_the_settling_figure_must_give_the_stake(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "group_part_shares_against_stake",
            **stake("Ericsson", "12,667,500", "90.50", "7,788,000", **settle(other, "3,310,000,000", 2)))


def test_the_settling_document_is_of_another_nature(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "usage", **stake("Ericsson", "86,052,615", "90.50", "7,788,000",
                                         settled_by=pdf, issued="86,052,615@1",
                                         settled_quote="Ericsson class A 86,052,615"))


OWN = dict(own=True, name="Prosegur", method="market", shares="545,026,866", treasury="12,295,374",
           price="2.60", page=3,
           quotes=["Shares issued at the year end 545,026,866", "Treasury shares held 12,295,374",
                   f"The share closed {CLOSE} at 2.60"])


def test_the_own_market_value_is_shares_in_circulation_by_price(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **OWN)
    assert row.own and row.held is None and row.value == Decimal("532731492") * Decimal("2.60")
    refused(store, pdf, "group_part_exists", **(OWN | {"name": "Prosegur again"}))


@pytest.mark.parametrize("extra", [dict(carrying="1"), dict(held="financial"), dict(method="book")])
def test_the_own_value_takes_no_carrying_amount(store, pdf, extra):
    lend(store, pdf)
    refused(store, pdf, "usage", **(OWN | extra))


CASH = dict(name="Prosegur Cash", method="market", held="consolidated", issued="1,484,913,487",
            price="0.63", share="81.45", page=3, sub=SUB, group_goodwill="467,800", scale="thousands",
            quotes=["Cash shares in issue 1,484,913,487", f"Cash share price {CLOSE} 0.63",
                    "The group owns of its shares 81.45", "Goodwill of the subsidiary 467,800"])


def test_a_consolidated_part_takes_its_subsidiary_and_no_carrying(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **CASH)
    entry = row.as_entry()
    assert entry["from_company"] == "lei:CASH" and "carrying" not in entry["amounts"]
    assert entry["amounts"]["group_goodwill"] == "467800000"
    assert round(Decimal(entry["value"]) / 10**6, 1) == Decimal("762.0")


@pytest.mark.parametrize(("changes", "code"), [
    (dict(sub=None), "usage"), (dict(share=None), "usage"), (dict(carrying="1"), "usage"),
    (dict(sub=parts.Sub("lei:CASH", "EUR", "2025-06-30")), "group_part_from_other_date"),
    (dict(sub=parts.Sub("lei:CASH", "USD", "2025-12-31")), "group_part_from_other_currency"),
    (dict(sub=parts.Sub(LEI, "EUR", "2025-12-31")), "usage")])
def test_what_a_consolidated_part_needs(store, pdf, changes, code):
    lend(store, pdf)
    refused(store, pdf, code, **(CASH | changes))


def test_a_subsidiary_is_taken_out_once(store, pdf):
    lend(store, pdf)
    first = add(store, pdf, **CASH)
    with pytest.raises(parts.PartError) as caught:
        parts._check_once([first], "Prosegur Cash again", False, {}, "lei:CASH")
    assert caught.value.code == "group_part_exists"


def world(tmp_path):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    esef = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
            "mapping_version": load_ifrs(chart)[1].version}
    s.upsert_company(Company(LEI, "Holder", ticker="HOLD", currency="EUR", accounting_standard="ifrs-full",
                             detail=esef))
    s.replace_facts(LEI, Source.ESEF_XBRL, big())
    s.upsert_company(Company("cik:1", "Loews", ticker="L", currency="USD", accounting_standard="us-gaap"))
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}


def test_the_command_takes_the_own_value_and_refuses_a_subsidiary_it_cannot_use(tmp_path, pdf):
    env = world(tmp_path)
    code, out = run(env, "group-part", "HOLD", "lender", "none", "--pdf", str(pdf), "--page", "1", "--quote",
                    NONE_LENDS)
    assert code == 0, out
    said = ["--fiscal-year", "2025", "--method", "market", "--pdf", str(pdf), "--page", "3", "--reason", "n"]
    own = ["group-part", "HOLD", "--self", "--shares", "545,026,866", "--treasury", "12,295,374", "--price",
           "2.60", *said]
    for quote in OWN["quotes"]:
        own += ["--quote", quote]
    code, out = run(env, *own)
    assert code == 0, out
    assert out["name"] == "Holder" and out["own"] is True  # its name is the stored one
    other = ["group-part", "HOLD", "--name", "Sub", "--held", "consolidated", "--share", "81.45", *said,
             "--quote", CASH["quotes"][2]]
    assert run(env, *other, "--from", "L")[1]["error"] == "parts_not_for_sec_filer"
    assert run(env, *other, "--from", "NOPE")[1]["error"] == "group_part_from_not_stored"


def test_created_by_the_group_is_said_with_its_passage(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **(CASH | {"group_goodwill": None, "quotes": CASH["quotes"][:3],
                                     "created_by_group": "The group floated the subsidiary in 2017",
                                     "created_by_group_page": 3}))
    assert row.created_by_group.startswith("The group floated")
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_checks.py -q`
Expected: FAIL, `AttributeError: module 'valor.parts' has no attribute 'Sub'`.

- [ ] **Step 3: `parts.py`**

```python
@dataclass(frozen=True)
class Sub:
    """The listed subsidiary of a consolidated part, already stored."""

    company_id: str
    currency: str | None
    period_end: str | None  # the close of the year of the record


# words of a row of a holdings table that name no company
GENERIC = frozenset("shares share number stock class total ordinary voting votes capital holding held the of "
                    "and in acciones acción número total aktier antal andel aktien anzahl actions nombre "
                    "azioni numero".split())


def _words(text: str, least: int) -> set[str]:
    return set(re.findall(rf"[^\W\d_]{{{least},}}", fold(text).casefold()))


def other_rows(pdf: Path, figure: str, name: str, marks: Collection[str]) -> list[int]:
    """The pages where the number of shares ``figure`` is in a row that names something else than ``name``:
    a short label with words of its own and none of the name's."""
    wanted = Decimal(figure.replace(",", ""))
    digits = str(int(wanted))
    mine = _words(name, 3)
    pages = set()
    for page, words in pdf_text.words_by_page(pdf):
        if digits not in re.sub(r"\D", "", "".join(words)):  # cheap: most pages do not print it
            continue
        for row in pdf_text.rows(pdf, page):
            if wanted not in printed_values(row.text, marks):
                continue
            label = re.split(r"\d", row.text, maxsplit=1)[0]
            if _words(label, 2) - GENERIC and len(label.split()) <= 8 and not mine & _words(label, 3):
                pages.add(page)
    return sorted(pages)
```

with `from collections.abc import Collection`, `from valor.pagequote import ..., fold, printed_values` and
`from valor.pdf import text as pdf_text`.

In `add_group_part`, the new parameters, then:

1. Own, in place of the `--held` check:

```python
    if own:
        nothing = held is None and carrying is None and less is None and sub is None
        if method != "market" or not nothing:
            raise _usage("--self takes --shares and --price, or --value, and nothing of the balance sheet")
    elif held not in HELD:
        raise _usage(f"--held is {'|'.join(HELD)}")
```

   `name` defaults to the company's stored name in the command line. The loop of `_check_typed_text` of Task 5
   gains `("--adjusted-name", adjusted_name)`. Skip the `--carrying` check, the ceiling, and the swapped names.
2. `texts` gains `issued`, `treasury`, `group_goodwill`, `adjusted`, and the
   `--method market` check of Task 5 takes the three figures of a subsidiary too:

```python
    priced = {"shares", "price"} <= set(figures) or {"issued", "price", "share"} <= set(figures)
    if method == "market" and "value" not in figures and not priced:
        raise _usage("--method market takes --shares and --price, --issued with --price and --share, or "
                     "--value")
```
 The ceiling block of Task 5 starts
   with `if not own and held != "consolidated":`.
3. Consolidated:

```python
    if held == "consolidated":
        if sub is None or share is None:
            raise _usage("a consolidated part takes --from, the subsidiary already fetched, and --share")
        if carrying is not None or less is not None:
            raise _usage("the carrying amount of a consolidated part is computed: no --carrying, no --less")
        if sub.company_id == company_id:
            raise _usage("--from is the subsidiary, not the company itself")
    elif sub is not None or group_goodwill is not None or created_by_group is not None:
        raise _usage("--from, --group-goodwill and --created-by-group are of --held consolidated")
    elif not own and carrying is None:
        raise _usage("--carrying is what the balance sheet has for the part, with its page")
    if group_goodwill is not None and created_by_group is not None:
        raise _usage("--group-goodwill or --created-by-group, not both")
    if (created_by_group is None) != (created_by_group_page is None):
        raise _usage("a passage and its page go together")
    if (adjusted is None) != (adjusted_name is None):
        raise _usage("--adjusted and --adjusted-name go together")
```

   After `end` is known:

```python
    if sub is not None:
        if sub.period_end != end.isoformat():
            raise PartError("group_part_from_other_date",
                            f"the subsidiary closes on {sub.period_end}, the group on {end.isoformat()}")
        if sub.currency != reporting_currency:
            raise PartError("group_part_from_other_currency",
                            f"the subsidiary reports in {sub.currency}, the group in {reporting_currency}")
```

   `created_by_group` joins the loop of passages checked with `check_on_page`.
4. The own value: `_value` receives the figures and, with `treasury`, the shares net of it:

In `_value` of Task 5, the loop over `roles` becomes (the rest of the function stands; `agree` keeps taking
the rounding of the shares as printed):

```python
    computed = None
    if roles:
        computed = Decimal(1)
        for role in roles:
            factor = amount(role, figures[role])
            if role == "shares" and "treasury" in figures:
                factor -= amount("treasury", figures["treasury"])
            computed *= factor
```

5. Shares against the stake, and swapped names, after `_value`:

```python
    settled = None
    if settled_by is not None:
        if settled_quote is None or "issued" not in figures or not {"shares", "share"} <= set(figures):
            raise _usage("--settled-by takes --settled-quote, --issued, --shares and --share")
        if sha256_file(settled_by) == sha256_file(pdf):
            raise _usage("--settled-by is another document: the part's own report, or its exchange")
    elif settled_quote is not None:
        raise _usage("--settled-quote is of --settled-by")
```

   The `issued` figure is then on a page of `settled_by`: take it out of the loop over `figures` that checks
   pages of `pdf`, and check it apart:

```python
    of_report = {r: p for r, p in figures.items() if not (settled_by and r == "issued")}
    ...   # check_quotes, _quoted_on and _check_figure over of_report
    if settled_by is not None:
        issued_part = figures["issued"]
        check_quotes([settled_quote], BACKS)
        on = _quoted_on(settled_by, [settled_quote], [issued_part.page])
        _check_figure(settled_by, issued_part, on, quoted_marks(settled_by, issued_part.page,
                                                                on[issued_part.page]))
        settled = {"pdf_sha256": sha256_file(settled_by), "pdf_path": str(settled_by.resolve()),
                   "quote": " ".join(settled_quote.split()), "page": issued_part.page}
```

   (inside the same `try` that turns `PageQuoteError` into `PartError`), and then:

```python
    if {"shares", "issued", "share"} <= set(figures):
        owned = amount("shares", figures["shares"]) / amount("issued", figures["issued"])
        if not agree(owned, [("shares", figures["shares"]), ("issued", figures["issued"])],
                     ("share", figures["share"])):
            raise PartError("group_part_shares_against_stake",
                            f"{figures['shares'].figure} of {figures['issued'].figure} shares is "
                            f"{owned:.4%}, and the stake printed is {figures['share'].figure} %")
    if not own and settled is None and "shares" in figures:
        part = figures["shares"]
        if found := other_rows(pdf, part.figure, name, marks[part.page]):
            raise PartError("shares_under_two_names",
                            f"{part.figure} is also in the row of another name (pages "
                            f"{', '.join(map(str, found))}): settle it with --settled-by, the part's own "
                            "report or its exchange, with --issued and --settled-quote")
```

   `_value` with `issued`, `price` and `share` gives the value of Prosegur Cash. `_check_once` also refuses a
   second part with the same subsidiary, whose debt would be taken out twice:

```python
def _check_once(held: Sequence[GroupPart], name: str, own: bool, figures: Mapping[str, Part],
                from_company: str | None = None) -> None:
    """One part per name, one name per figure, and one part per subsidiary."""
    for other in held:
        same = [r for r in ("value", "shares", "issued") if r in figures
                and other.figures.get(r) == figures[r]]
        twice = from_company is not None and other.from_company == from_company
        if other.name.casefold() == name.casefold() or (own and other.own) or same or twice:
            raise PartError("group_part_exists",
                            f"{other.name!r} (id {other.id}) already holds this name, figure or subsidiary: "
                            "remove it first")
```
6. The row gains `own=int(own)`, `from_company`, `created_by_group`, `created_by_group_page`,
   `settled_by` (JSON or `None`), `adjusted_name`; `_check_once(in_year, name, own, figures, None if sub is None else sub.company_id)`.

- [ ] **Step 4: the command line**

`GROUP_PART_OPTIONS` gains `"own", "issued", "treasury", "group_goodwill", "adjusted", "adjusted_name",
"created_by_group", "created_by_group_page", "settled_quote"`. Parser:

```python
    for option in ("--issued", "--treasury", "--group-goodwill", "--adjusted", "--adjusted-name",
                   "--created-by-group", "--settled-by", "--settled-quote", "--from"):
        s.add_argument(option, dest="from_company" if option == "--from" else None)
    s.add_argument("--created-by-group-page", type=int)
    s.add_argument("--self", dest="own", action="store_true")
```

(argparse refuses `dest=None` for some Python versions: write `--from` in its own `add_argument` call with
`dest="from_company"`.) In `cmd_group_part`:

```python
        sub = None
        if args.from_company is not None:
            try:
                parts.check_filer(_resolve_stored(ctx, args.from_company))  # before any stale_data
                found = _analysable(ctx, args.from_company)
            except CliError as exc:
                if exc.code != "not_fetched":
                    raise
                raise CliError("group_part_from_not_stored",
                               f"fetch {args.from_company} first: --from reads its accounts") from exc
            sub_grid = Grid(_facts(ctx, found), (found.detail or {}).get("basis_events", ()))
            end = sub_grid.period_end(args.fiscal_year) if args.fiscal_year in sub_grid.years else None
            sub = parts.Sub(found.company_id, found.currency, end)
        given["name"] = args.name or (company.name if args.own else None)  # ``given`` holds ``name`` already
        if sub is not None:
            linked = [*linked, sub.company_id]  # its report may print the figures of the part
```

and `sub=sub`, `settled_by=None if args.settled_by is None else Path(args.settled_by)`, `own_companies=linked`
in the call of `add_group_part`. `GROUP_PART_USAGE` names the new
options. `contract.toml` errors gain `shares_under_two_names`, `group_part_shares_against_stake`,
`group_part_from_not_stored`, `group_part_from_other_date`, `group_part_from_other_currency`, `stale_data`.

- [ ] **Step 5: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_record.py tests/test_parts_checks.py tests/test_skill_contract.py -q`
Expected: PASS.

```bash
git add src tests tools/mutations.toml plugin
git commit -m "feat: the own market value, consolidated subsidiaries and a shares figure under two names"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-6"
file = "src/valor/parts.py"
old = "if not own and settled is None and \"shares\" in figures:"
new = "if False:"
tests = ["tests/test_parts_checks.py"]
note = "the swapped names of Industrivarden pass"

[[mutation]]
task = "sotp-6"
file = "src/valor/parts.py"
old = "            factor -= amount(\"treasury\", figures[\"treasury\"])"
new = "            pass"
tests = ["tests/test_parts_checks.py"]
note = "treasury shares counted in the market value"

[[mutation]]
task = "sotp-6"
file = "src/valor/parts.py"
old = "if sha256_file(settled_by) == sha256_file(pdf):"
new = "if False:"
tests = ["tests/test_parts_checks.py"]
note = "the same report settles itself"

[[mutation]]
task = "sotp-6"
file = "src/valor/parts.py"
old = "if sub.period_end != end.isoformat():"
new = "if False:"
tests = ["tests/test_parts_checks.py"]
note = "a subsidiary with another closing date is taken"

[[mutation]]
task = "sotp-6"
file = "src/valor/parts.py"
old = "twice = from_company is not None and other.from_company == from_company"
new = "twice = False"
tests = ["tests/test_parts_checks.py"]
note = "a subsidiary taken out twice"
```

---

### Task 7: the formulas of C

**Files:**
- Create: `src/valor/metrics/parts.py`
- Modify: `src/valor/reasons.py` (`FAMILIES`)
- Test: `tests/test_parts_formulas.py` (new); `tests/test_reasons.py` (`FAMILY_SENTENCES`)

**Interfaces:**
- Consumes: `GroupPart.as_entry()` dicts (only the keys `id`, `fiscal_year`, `name`, `own`, `method`, `held`,
  `value`, `currency`, `amounts`, `from_company`, `created_by_group`, `adjusted_name`, `other_class`);
  `blocks.financial_debt/leases/liquid/TOTAL_DEBT/TOTAL_LEASES`,
  `real_estate._minorities/MINORITY_LIMIT`, `fx.FxBook/convert`.
- Produces: `metrics.parts.compute(g, y, entries, subs, fx, currency) -> dict | None`, where `subs` is
  `{company_id: Grid}` and the dict is:

```python
{"fiscal_year": int, "date": "YYYY-MM-DD", "currency": str,
 "parts": [{"id", "name", "method", "held", "share": str | None, "price": str | None, "price_currency": str,
            "value": Val.as_dict(), "book": Val.as_dict(), "other_class": bool}],
 "rows": {"parts_value", "parts_book", "cap", "debt_minorities", "paid", "book_rest", "profit", "times",
          "sum", "discount"},          # each a Val.as_dict()
 "shows_discount": bool, "equity_from_total": bool,
 "adjusted": {"name": str, "value": str} | None}
```

- [ ] **Step 1: write the failing tests**

`tests/test_parts_formulas.py`:

```python
"""The formulas of the sum of the parts (spec, C), with the figures of Prosegur 2025 (thousands of euros)."""

from datetime import date
from decimal import Decimal

import pytest

from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics import parts
from valor.model import Fact, Source, Status

NONE = FxBook({})


def grid(company="lei:G", **lines):
    return Grid([Fact(company, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                      value=Decimal(v)) for line, v in lines.items()])


def printed_grid(recorded, **lines):
    return Grid([Fact("lei:G", line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                      value=Decimal(v)) for line, v in lines.items()], printed={2025: recorded})


def part(name, value=None, *, method="market", held="financial", carrying=None, share=None, sub=None,
         own=False, ident=1, currency="EUR", **more):
    amounts = {k: str(v) for k, v in (("carrying", carrying), ("share", share)) if v is not None}
    amounts |= {k: str(v) for k, v in more.pop("amounts", {}).items()}
    return {"id": ident, "fiscal_year": 2025, "name": name, "own": own, "method": method,
            "held": None if own else held, "value": None if value is None else str(value),
            "currency": currency, "amounts": amounts, "from_company": sub, "created_by_group": None,
            "adjusted_name": None, "other_class": None, **more}


OWNER = dict(equity_attrib=720544, minorities_bs=81555, total_equity=802099, cash=1180348, st_debt=1217789,
             lt_debt=1429023, lease_current=47504, lease_noncurrent=88548, ebit=326722)
CASH = dict(equity_attrib=175806, minorities_bs=44298, total_equity=220104, cash=1019741, st_debt=1098651,
            lt_debt=705701, lease_current=34371, lease_noncurrent=64603, ebit=216236, goodwill=467840)
PROSEGUR = [
    part("Prosegur", 1385102, own=True, ident=1),
    part("Prosegur Cash", 761961, held="consolidated", share="0.8145", sub="lei:CASH", ident=2,
         created_by_group="The group floated it"),
    part("Telefonica", 172812, carrying=172812, ident=3),
    part("Buenos Aires", 67759, method="appraised", held="property", carrying=49368, ident=4)]


def prosegur(entries=PROSEGUR, owner=OWNER, cash=CASH):
    return parts.compute(grid(**owner), 2025, entries, {"lei:CASH": grid("lei:CASH", **cash)}, NONE, "EUR")


def row(block, name):
    return block["rows"][name]["value"]


def test_prosegur_2025():
    block = prosegur()
    assert round(row(block, "parts_value")) == 1002532
    assert round(row(block, "parts_book")) == 365374
    assert round(row(block, "sum")) == 1357702
    assert round(row(block, "debt_minorities")) == 723576
    assert round(row(block, "paid")) == 1106146
    assert round(row(block, "book_rest")) == 1078746
    assert row(block, "profit") == 110486
    assert round(row(block, "times"), 1) == Decimal("10.0")
    assert row(block, "discount") is None and not block["shows_discount"]
    assert [p["name"] for p in block["parts"]] == ["Prosegur Cash", "Telefonica", "Buenos Aires"]


def test_the_second_and_the_third_differ_by_cap_less_sum():
    block = prosegur()
    assert row(block, "paid") - row(block, "book_rest") == row(block, "cap") - row(block, "sum")


def test_a_subsidiary_bought_dearer_than_its_books_does_not_move_the_sum():
    owner = dict(equity_attrib=500, minorities_bs=0, total_equity=500, cash=0, st_debt=0, lt_debt=0,
                 lease_current=0, lease_noncurrent=0, ebit=50)
    sub = dict(equity_attrib=100, minorities_bs=0, total_equity=100, cash=0, st_debt=0, lt_debt=0,
               lease_current=0, lease_noncurrent=0, ebit=10, goodwill=0)
    bought = part("Sub", 150, held="consolidated", share="1", sub="lei:S", amounts={"group_goodwill": 50})
    block = parts.compute(grid(**owner), 2025, [bought], {"lei:S": grid("lei:S", **sub)}, NONE, "EUR")
    assert block["parts"][0]["book"]["value"] == 150 and row(block, "sum") == 500
    bare = part("Sub", 150, held="consolidated", share="1", sub="lei:S")
    block = parts.compute(grid(**owner), 2025, [bare], {"lei:S": grid("lei:S", **sub)}, NONE, "EUR")
    assert block["rows"]["sum"]["value"] is None
    assert "part_goodwill_not_known" in block["rows"]["sum"]["reason"]


def test_the_goodwill_the_subsidiary_has_already_is_not_added_again():
    # the group's 468.2 on top of an equity that holds 467.84 already: only the difference is new
    cash_part = part("Prosegur Cash", 761961, held="consolidated", share="0.8145", sub="lei:CASH", ident=2,
                     amounts={"group_goodwill": 468200})
    block = prosegur([cash_part])
    assert round(block["parts"][0]["book"]["value"]) == 143554
    cash = dict(CASH)
    del cash["goodwill"]
    book = prosegur([cash_part], cash=cash)["parts"][0]["book"]
    assert book["value"] is None and "part_goodwill_not_known" in book["reason"]


def small(rest, **lines):
    """Parts of 100 (value and books), a debt of 50 and a book value of the rest of ``rest``."""
    owner = dict(equity_attrib=50 + rest, minorities_bs=0, total_equity=50 + rest, cash=0, st_debt=0,
                 lt_debt=50, lease_current=0, lease_noncurrent=0, ebit=1) | lines
    return [grid(**{k: v for k, v in owner.items() if v is not None}), 2025,
            [part("Own", 40, own=True), part("P", 100, carrying=100, ident=2)], {}, NONE, "EUR"]


def test_the_limit_of_the_discount_is_of_the_sum_not_of_the_parts():
    block = parts.compute(*small(4))  # 4 of a sum of 54: 7.4 %
    assert row(block, "sum") == 54 and row(block, "discount") is None
    block = parts.compute(*small(0))
    assert row(block, "discount") == Decimal(40) / 50 - 1 and block["shows_discount"]


def test_a_sum_of_zero_or_less_has_no_discount():
    owner = dict(equity_attrib=-10, minorities_bs=0, total_equity=-10, cash=0, st_debt=0, lt_debt=50,
                 lease_current=0, lease_noncurrent=0, ebit=1)
    block = parts.compute(grid(**owner), 2025,
                          [part("Own", 40, own=True), part("P", 5, carrying=5, ident=2)], {}, NONE, "EUR")
    assert block["rows"]["discount"]["reason"] == "part_sum_not_positive"
    assert not block["shows_discount"]  # the rows of the rest are printed: it is all there is to read


@pytest.mark.parametrize("who", ["owner", "sub"])
def test_a_lease_nobody_tagged_is_a_gap_never_zero(who):
    owner, cash = dict(OWNER), dict(CASH)
    del (owner if who == "owner" else cash)["lease_current"]
    block = prosegur(owner=owner, cash=cash)
    assert block["rows"]["paid"]["value"] is None
    assert "part_leases_not_tagged" in block["rows"]["paid"]["reason"]


def test_half_a_debt_is_a_gap():
    owner = dict(OWNER)
    del owner["st_debt"]
    assert prosegur(owner=owner)["rows"]["paid"]["value"] is None


def test_equity_without_minorities_is_the_total_with_a_judgement():
    owner = dict(total_equity=500, cash=0, st_debt=0, lt_debt=0, lease_current=0, lease_noncurrent=0, ebit=1)
    entries = [part("P", 100, carrying=100)]
    block = parts.compute(grid(**owner), 2025, entries, {}, NONE, "EUR")
    assert block["equity_from_total"] and row(block, "sum") == 500 and "J" in block["rows"]["sum"]["mark"]
    block = parts.compute(grid(**owner, minorities_bs=30), 2025, entries, {}, NONE, "EUR")
    assert "part_equity_not_tagged" in block["rows"]["sum"]["reason"]


def test_large_minorities_outside_leave_the_rest_as_a_gap():
    owner = dict(OWNER, minorities_bs=200000, total_equity=920544)
    block = prosegur(owner=owner)
    assert block["rows"]["paid"]["reason"] == "rest_minorities_too_large"
    assert block["rows"]["sum"]["value"] is not None


@pytest.mark.parametrize(("bound", "gap"), [(1, False), (10, True)])
def test_an_at_most_record_counts_as_zero_only_when_it_changes_nothing(bound, gap):
    entry = {"value": "0", "effect": None, "at_most": str(bound), "id": 1}
    owner = dict(equity_attrib=50, minorities_bs=0, total_equity=50, cash=0, st_debt=0, lt_debt=50, ebit=1)
    block = parts.compute(printed_grid({"total_leases": entry}, **owner), 2025,
                          [part("Own", 40, own=True), part("P", 100, carrying=100, ident=2)], {}, NONE, "EUR")
    if gap:
        assert block["rows"]["paid"]["reason"] == "total_leases_at_most_decides"
    else:
        assert block["rows"]["paid"]["value"] == 40 + 50 - 100


def test_a_value_in_another_currency_is_converted_at_the_close():
    fx = FxBook({"USD": [(date(2025, 12, 31), Decimal("1.25"))]})
    entries = [part("P", 125, carrying=80, currency="USD")]
    block = parts.compute(grid(**OWNER), 2025, entries, {}, fx, "EUR")
    assert block["parts"][0]["value"]["value"] == 100 and block["parts"][0]["book"]["value"] == 80


def test_without_a_valued_part_there_is_no_block():
    assert prosegur([part("Own", 1, own=True), part("P", method="book", carrying=1, ident=2)]) is None
```

The figures of `test_prosegur_2025` use the values the records compute from the printed price of 0.63
(761,961); Task 9 records the same and prints 762,0.

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_formulas.py -q`
Expected: FAIL at import, `ImportError: cannot import name 'parts' from 'valor.metrics'`.

- [ ] **Step 3: `src/valor/metrics/parts.py`**

```python
"""The sum of the parts of a general company (spec, C): the equity of the owners plus, for each part with a
value from outside, that value less what the books have for it. Pure arithmetic over the grids and the records
of ``valor.parts``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from valor.calc import Grid, NotMeaningful, Val, calc, missing
from valor.fx import FxBook, convert
from valor.metrics.blocks import TOTAL_DEBT, TOTAL_LEASES, financial_debt, leases, liquid
from valor.metrics.real_estate import MINORITY_LIMIT, _minorities
from valor.model import NOT_TAGGED, Flag, Status

VALUED = ("market", "appraised", "stated")
PART_NOTE = "group_part"
REST_LIMIT = Decimal("0.05")  # of the sum: from here on no discount
ZERO = Decimal(0)


def _read(name: str, value: Decimal) -> Val:
    """A figure of a record: read on a page and quoted by hand."""
    return Val(name, value, Status.PDF_CHECKED_PARTIAL, flags=frozenset({Flag.JUDGEMENT}), notes=(PART_NOTE,))


def _sum(name: str, values: Sequence[Val]) -> Val:
    return calc(name, lambda *found: sum(found, ZERO), *values)


# ---- the balance sheet of the owner or of a subsidiary ----------------------------------------


def _debt(g: Grid, y: int) -> Val:
    """The financial debt; unlike the other figures of the engine, half of it untagged is a gap."""
    found = financial_debt(g, y)
    if found.value is None or g.recorded(TOTAL_DEBT, y) is not None or g.real_estate:
        return found
    for line in ("st_debt", "lt_debt"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_debt@{y}", f"part_debt_not_tagged:{line}@{y}")
    return found


def _bound(g: Grid, y: int) -> Decimal:
    """The line of an ``--at-most`` record of the year, which is counted as zero here; 0 without one."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is None or "at_most" not in entry:
        return ZERO
    return Decimal(entry["at_most"])


def _leases(g: Grid, y: int) -> Val:
    """The lease liabilities; a line nobody tagged and nobody recorded is a gap, never zero."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is not None and "at_most" not in entry:
        return leases(g, y)
    if entry is not None:
        return _read(f"part_leases@{y}", ZERO)
    for line in ("lease_current", "lease_noncurrent"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_leases@{y}", f"part_leases_not_tagged:{line}@{y}")
    return leases(g, y)


def _net_debt(g: Grid, y: int) -> Val:
    return calc(f"part_net_debt@{y}", lambda debt, lease, cash: debt + lease - cash,
                _debt(g, y), _leases(g, y), liquid(g, y))


def _equity(g: Grid, y: int) -> tuple[Val, bool]:
    """The equity of the owners, and whether it is the total equity: only when the filer tags no minority
    in any year."""
    own = g.v("equity_attrib", y)
    if own.value is not None or own.reason != NOT_TAGGED:
        return own, False
    if all(g.v(line, year).reason == NOT_TAGGED
           for line in ("minorities_bs", "minorities_pl") for year in g.years):
        return calc(f"part_equity@{y}", lambda total: total, g.v("total_equity", y),
                    flags=[Flag.JUDGEMENT]), True
    return missing(f"part_equity@{y}", f"part_equity_not_tagged@{y}"), False


def _minority(g: Grid, y: int, from_total: bool) -> Val:
    if from_total:
        return Val(f"part_minorities@{y}", ZERO, Status.OFFICIAL)
    found = _minorities(g, y)
    if found is None:
        return missing(f"part_minorities@{y}", f"part_minorities_unknown@{y}")
    return Val(f"part_minorities@{y}", found[0], Status.OFFICIAL)


# ---- the records -----------------------------------------------------------------------------


def _converted(entry: Mapping[str, Any], currency: str, end: date, fx: FxBook) -> Val:
    """The value of a record in the currency of the accounts, at the rate of the close."""
    name = "part_value"
    value = Decimal(entry["value"])
    if entry["currency"] == currency:
        return _read(name, value)
    source, target = fx.closing(entry["currency"], end), fx.closing(currency, end)
    found = convert(value, source, target)
    if found is None:
        return missing(name, source.reason or target.reason)
    return _read(name, found)


def _consolidated_book(entry: Mapping[str, Any], sub: Grid, sub_equity: Val, y: int) -> Val:
    """The share of the subsidiary's equity, plus the goodwill the group carries above the subsidiary's
    own books."""
    name = "part_book"
    share = Decimal(entry["amounts"]["share"])
    if entry.get("created_by_group"):
        return calc(name, lambda eq: share * eq, sub_equity, flags=[Flag.JUDGEMENT])
    goodwill = entry["amounts"].get("group_goodwill")
    own = sub.v("goodwill", y)  # untagged is not zero: added on top it would be counted twice
    if goodwill is None or own.value is None:
        return missing(name, f"part_goodwill_not_known@{y}")
    return calc(name, lambda eq, inside: share * eq + Decimal(goodwill) - inside, sub_equity, own,
                flags=[Flag.JUDGEMENT])


def _times(paid: Decimal, profit: Decimal) -> Decimal:
    if profit <= 0:
        raise NotMeaningful("part_rest_profit_not_positive")
    return paid / profit


def _discount(cap: Decimal, total: Decimal) -> Decimal:
    if total <= 0:
        raise NotMeaningful("part_sum_not_positive")
    return cap / total - 1


def _adjusted(own: Mapping[str, Any] | None, consolidated: Sequence[Mapping[str, Any]]) -> dict | None:
    """The adjusted profit of the rest, when the group and every subsidiary taken out print the same one."""
    if own is None or "adjusted" not in own["amounts"]:
        return None
    name = own["adjusted_name"]
    if any("adjusted" not in e["amounts"] or e["adjusted_name"] != name for e in consolidated):
        return None
    value = Decimal(own["amounts"]["adjusted"]) - sum((Decimal(e["amounts"]["adjusted"])
                                                      for e in consolidated), ZERO)
    return {"name": name, "value": format(value, "f")}


def compute(g: Grid, y: int, entries: Sequence[Mapping[str, Any]], subs: Mapping[str, Grid], fx: FxBook,
            currency: str) -> dict[str, Any] | None:
    """The block of year ``y``, or ``None`` when no part has a value from outside."""
    year = [e for e in entries if e["fiscal_year"] == y]
    valued = [e for e in year if not e["own"] and e["method"] in VALUED]
    if not valued:
        return None
    end = date.fromisoformat(g.period_end(y))
    own = next((e for e in year if e["own"]), None)
    equity, from_total = _equity(g, y)
    debt, minority, profit = _net_debt(g, y), _minority(g, y, from_total), g.v("ebit", y)
    low, high = ZERO, _bound(g, y)
    values, books, rows = [], [], []
    for entry in valued:
        amounts = entry["amounts"]
        value = _converted(entry, currency, end, fx)
        if entry["held"] == "consolidated":
            sub = subs[entry["from_company"]]
            share = Decimal(amounts["share"])
            sub_equity, sub_total = _equity(sub, y)
            book = _consolidated_book(entry, sub, sub_equity, y)
            debt = calc("part_debt_outside", lambda group, inside: group - inside, debt, _net_debt(sub, y))
            minority = calc("part_minorities_outside",
                            lambda group, inside, eq, share=share: group - inside - (1 - share) * eq,
                            minority, _minority(sub, y, sub_total), sub_equity)
            profit = calc("part_rest_profit", lambda group, inside: group - inside, profit, sub.v("ebit", y))
            low += _bound(sub, y)
        else:
            less = Decimal(amounts.get("less", "0"))
            book = _read("part_book", Decimal(amounts["carrying"]) - less)
        values.append(value)
        books.append(book)
        rows.append({"id": entry["id"], "name": entry["name"], "method": entry["method"],
                     "held": entry["held"], "share": amounts.get("share"), "price": amounts.get("price"),
                     "price_currency": entry["currency"], "value": value.as_dict(), "book": book.as_dict(),
                     "other_class": bool(entry.get("other_class"))})

    parts_value, parts_book = _sum("parts_value", values), _sum("parts_book", books)
    cap = (missing("parts_cap", "part_own_value_missing") if own is None
           else _converted(own, currency, end, fx))
    total = calc("parts_sum", lambda e, v, b: e + v - b, equity, parts_value, parts_book)
    outside = calc("parts_debt_minorities", lambda d, m: d + m, debt, minority)
    paid = calc("parts_paid", lambda c, o, v: c + o - v, cap, outside, parts_value)
    book_rest = calc("parts_book_rest", lambda e, o, b: e + o - b, equity, outside, parts_book)

    whole = g.v("total_equity", y).value
    if minority.value and (whole is None or whole <= 0 or abs(minority.value) > MINORITY_LIMIT * whole):
        paid = missing("parts_paid", "rest_minorities_too_large")
        book_rest = missing("parts_book_rest", "rest_minorities_too_large")
    if (low or high) and book_rest.value is not None and total.value is not None:
        # the leases nobody printed lie between 0 and their line: both ends must decide the same
        limit = REST_LIMIT * total.value
        least, most = book_rest.value - low, book_rest.value + high
        inside = total.value > 0 and max(abs(least), abs(most)) <= limit
        beyond = total.value <= 0 or least > limit or most < -limit
        if not inside and not beyond:
            paid = missing("parts_paid", "total_leases_at_most_decides")
            book_rest = missing("parts_book_rest", "total_leases_at_most_decides")

    small = (total.value is not None and book_rest.value is not None and total.value > 0
             and abs(book_rest.value) <= REST_LIMIT * total.value)
    negative = total.value is not None and total.value <= 0
    discount = (calc("parts_discount", _discount, cap, total) if small or negative
                else missing("parts_discount", "part_rest_not_small"))
    times = calc("parts_times", _times, paid, profit)
    consolidated = [e for e in valued if e["held"] == "consolidated"]
    figures = {"parts_value": parts_value, "parts_book": parts_book, "cap": cap, "debt_minorities": outside,
               "paid": paid, "book_rest": book_rest, "profit": profit, "times": times, "sum": total,
               "discount": discount}
    return {"fiscal_year": y, "date": end.isoformat(), "currency": currency, "parts": rows,
            "rows": {name: value.as_dict() for name, value in figures.items()},
            "shows_discount": small, "equity_from_total": from_total,
            "adjusted": _adjusted(own, consolidated)}
```

- [ ] **Step 4: the reasons**

In `FAMILIES` (`reasons.py`), before the `printed_measure` note, with a short cell text where the long one does
not fit a footnote:

```python
    # ---- the sum of the parts
    _gap("part_debt_not_tagged", "falta una parte de la deuda financiera sin etiquetar: con la deuda total "
         "anotada de su página se calcula", "falta parte de la deuda"),
    _gap("part_leases_not_tagged", "faltan los pasivos por arrendamiento sin etiquetar: con su importe "
         "anotado de su página se calculan", "faltan los arrendamientos"),
    _gap("total_leases_at_most_decides", "los arrendamientos no tienen importe propio y, según lo que sean, "
         "el resultado cambia", "arrendamientos sin importe"),
    _gap("part_goodwill_not_known", "no se sabe cuánto fondo de comercio de la filial lleva el grupo",
         "falta el fondo de comercio del grupo"),
    _gap("part_equity_not_tagged", "el patrimonio de los propietarios no está etiquetado y hay minoritarios",
         "falta el patrimonio de los propietarios"),
    _gap("part_minorities_unknown", "no se sabe qué parte del patrimonio es de los minoritarios",
         "faltan los minoritarios"),
    _gap("rest_minorities_too_large", "los minoritarios que quedan en el resto pasan del 5 % del patrimonio",
         "minoritarios demasiado grandes"),
    _gap("part_own_value_missing", "falta la capitalización de la sociedad al cierre, leída en su informe",
         "falta la capitalización al cierre"),
    _gap("part_rest_profit_not_positive", "no aplicable: el resto del grupo no tiene resultado de "
         "explotación positivo", "no aplicable"),
    _gap("part_sum_not_positive", "no aplicable: la suma de las partes es cero o negativa", "no aplicable"),
    _gap("part_rest_not_small", "el resto del grupo pesa demasiado para dar un descuento", "resto grande"),
    _note("group_part", "cifra copiada del informe anual"),
```

`tests/test_no_commands_printed.py` runs over these: none names a command.

And in `DERIVED_NAMES_ES` (a gap inside a formula is printed as «falta <name>: <reason>»):

```python
    "part_debt": "la deuda financiera", "part_leases": "los arrendamientos",
    "part_net_debt": "la deuda neta", "part_equity": "el patrimonio de los propietarios",
    "part_minorities": "los minoritarios", "part_value": "el valor de la parte",
    "part_book": "el importe en libros de la parte", "part_debt_outside": "la deuda neta del resto",
    "part_minorities_outside": "los minoritarios del resto", "part_rest_profit": "el resultado del resto",
    "parts_value": "el valor de las partes", "parts_book": "los libros de las partes",
    "parts_cap": "la capitalización al cierre", "parts_sum": "la suma de las partes",
    "parts_debt_minorities": "la deuda neta y los minoritarios",
    "parts_paid": "lo que el precio paga por el resto", "parts_book_rest": "los libros del resto",
    "parts_times": "las veces el resultado", "parts_discount": "el descuento o prima",
```

`tests/test_reasons.py` asks every derived name for a Spanish name (the block above has them) and pins the
long sentence of every family whose cell text differs. Add to the end of `FAMILY_SENTENCES` there:

```python
    'part_debt_not_tagged': (
        'falta una parte de la deuda financiera sin etiquetar: con la deuda total '
        'anotada de su página se calcula'
    ),
    'part_leases_not_tagged': (
        'faltan los pasivos por arrendamiento sin etiquetar: con su importe '
        'anotado de su página se calculan'
    ),
    'total_leases_at_most_decides': (
        'los arrendamientos no tienen importe propio y, según lo que sean, '
        'el resultado cambia'
    ),
    'part_goodwill_not_known': (
        'no se sabe cuánto fondo de comercio de la filial lleva el grupo'
    ),
    'part_equity_not_tagged': (
        'el patrimonio de los propietarios no está etiquetado y hay minoritarios'
    ),
    'part_minorities_unknown': (
        'no se sabe qué parte del patrimonio es de los minoritarios'
    ),
    'rest_minorities_too_large': (
        'los minoritarios que quedan en el resto pasan del 5 % del patrimonio'
    ),
    'part_own_value_missing': (
        'falta la capitalización de la sociedad al cierre, leída en su informe'
    ),
    'part_rest_profit_not_positive': (
        'no aplicable: el resto del grupo no tiene resultado de '
        'explotación positivo'
    ),
    'part_sum_not_positive': (
        'no aplicable: la suma de las partes es cero o negativa'
    ),
    'part_rest_not_small': (
        'el resto del grupo pesa demasiado para dar un descuento'
    ),
```

- [ ] **Step 5: green, mutations, whole suite, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_formulas.py tests/test_no_commands_printed.py tests/test_reasons.py tests/test_report_baseline.py -q`
Expected: PASS.

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the formulas of the sum of the parts"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "minority, _minority(sub, y, sub_total), sub_equity)"
new = "minority, _minority(sub, y, sub_total), _read(\"none\", ZERO))"
tests = ["tests/test_parts_formulas.py"]
note = "the minorities of the listed subsidiary stay in the rest"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "and abs(book_rest.value) <= REST_LIMIT * total.value)"
new = "and abs(book_rest.value) <= REST_LIMIT * parts_value.value)"
tests = ["tests/test_parts_formulas.py"]
note = "the limit of the discount taken on the parts"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "if g.v(line, y).reason == NOT_TAGGED:\n            return missing(f\"part_leases@{y}\""
new = "if False:\n            return missing(f\"part_leases@{y}\""
tests = ["tests/test_parts_formulas.py"]
note = "untagged leases read as zero"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "if not inside and not beyond:"
new = "if False:"
tests = ["tests/test_parts_formulas.py"]
note = "an at-most line that decides the discount is taken as zero"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "return calc(name, lambda eq, inside: share * eq + Decimal(goodwill) - inside,"
new = "return calc(name, lambda eq, inside: share * eq + Decimal(goodwill),"
tests = ["tests/test_parts_formulas.py"]
note = "the subsidiary's own goodwill counted twice"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "own = sub.v(\"goodwill\", y)"
new = "own = sub.opt(\"goodwill\", y)"
tests = ["tests/test_parts_formulas.py"]
note = "an untagged goodwill of the subsidiary read as zero"

[[mutation]]
task = "sotp-7"
file = "src/valor/metrics/parts.py"
old = "\"shows_discount\": small,"
new = "\"shows_discount\": small or negative,"
tests = ["tests/test_parts_formulas.py"]
note = "a negative sum hides the rows of the rest"
```
---

### Task 8: what the closing lines say about the sum of the parts

**Files:**
- Modify: `src/valor/metrics/parts.py` (`signs`, `left`, `unnamed`, `by_method`, `other_class_share`,
  `own_other_class`, `own_price`, `outside`, `associates_in_rest`, `at_most`, the join of rows)
- Test: `tests/test_parts_formulas.py`

**Interfaces:**
- Consumes: Task 7 `compute`; Task 2 `stakes.financial_line`, `stakes.INVESTMENT_PROPERTY`.
- Produces: `compute(g, y, entries, subs, fx, currency, signs: Mapping[str, str] = {})` adds the keys
  `by_method` (`{"market", "appraised", "stated"}` fractions as strings, or `None` with a gap),
  `other_class_share` (of the parts), `own_other_class` (bool: the company's own value), `own_price`,
  `own_currency`, `outside` (names of the subsidiaries taken out), `left`
  (`[{"line": "associates"|"financial"|"property", "amount": str}]`), `unnamed` (bool),
  `associates_in_rest` (bool), `at_most` (bool), and `parts` holds twelve rows at most.

- [ ] **Step 1: write the failing tests**

Append to `tests/test_parts_formulas.py`:

```python
def test_what_stays_in_the_books_of_the_rest_is_named():
    signs = {"ifrs-full:NoncurrentFinancialAssets": "220084", "ifrs-full:InvestmentProperty": "49368"}
    block = parts.compute(grid(**OWNER, associates_investments=260716), 2025, PROSEGUR,
                          {"lei:CASH": grid("lei:CASH", **CASH)}, NONE, "EUR", signs=signs)
    assert block["left"] == [{"line": "associates", "amount": "260716"},
                             {"line": "financial", "amount": "47272"}]
    assert round(Decimal(block["by_method"]["market"]), 2) == Decimal("0.93")


def test_a_stake_kept_at_fair_value_is_in_the_named_line():
    signs = {"ifrs-full:OtherNoncurrentFinancialAssets": "5000", OCI_EQUITY: "172800"}
    held = [part("Telefonica", 172812, carrying=172812, ident=3)]
    block = parts.compute(grid(**OWNER), 2025, held, {}, NONE, "EUR", signs=signs)
    assert block["left"] == [{"line": "financial", "amount": "4988"}] and not block["unnamed"]
    assert parts.compute(grid(**OWNER), 2025, held, {}, NONE, "EUR")["unnamed"]


def test_the_result_of_the_associates_is_mentioned_only_with_an_associate_part():
    g = grid(**OWNER, associates_share=1000)
    held = [part("Telefonica", 100, carrying=50, ident=3)]
    assert not parts.compute(g, 2025, held, {}, NONE, "EUR")["associates_in_rest"]
    held.append(part("Assoc", 100, held="associate", carrying=50, ident=9))
    assert parts.compute(g, 2025, held, {}, NONE, "EUR")["associates_in_rest"]


def test_another_class_of_share_in_a_part_and_in_the_company_itself():
    entries = [part("Porsche AG", 50, carrying=10, ident=1, other_class="p. 257"),
               part("Other", 50, carrying=10, ident=2),
               part("Self", 100, own=True, ident=3, other_class="p. 13")]
    block = parts.compute(grid(**OWNER), 2025, entries, {}, NONE, "EUR")
    assert Decimal(block["other_class_share"]) == Decimal("0.5") and block["own_other_class"]


def test_shares_of_the_class_that_is_quoted_say_nothing():
    entries = [part("A", 50, carrying=10, ident=1), part("Self", 100, own=True, ident=3)]
    block = parts.compute(grid(**OWNER), 2025, entries, {}, NONE, "EUR")
    assert block["other_class_share"] is None and not block["own_other_class"]


def test_no_more_than_twelve_rows():
    entries = [part(f"P{i}", 10 + i, carrying=1, ident=i) for i in range(14)]
    block = parts.compute(grid(**OWNER), 2025, entries, {}, NONE, "EUR")
    assert len(block["parts"]) == 12 and block["parts"][-1]["name"] == "Otras partes (3)"
    assert block["parts"][-1]["value"]["value"] == 10 + 11 + 12
    assert block["rows"]["parts_value"]["value"] == sum(10 + i for i in range(14))
```

Add `from valor.stakes import OCI_EQUITY` to the imports of the file.

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_formulas.py -q`
Expected: FAIL, `TypeError` (`signs`) and `KeyError: 'left'`.

- [ ] **Step 3: `metrics/parts.py`**

```python
MAX_ROWS = 12


def _by_method(valued: Sequence[Mapping[str, Any]], values: Sequence[Val], total: Val) -> dict | None:
    if not total.value:
        return None
    return {method: format(sum((v.value for e, v in zip(valued, values, strict=True)
                                if e["method"] == method), ZERO) / total.value, "f") for method in VALUED}


def _left(g: Grid, y: int, valued: Sequence[Mapping[str, Any]], signs: Mapping[str, str]) -> list[dict]:
    """The balance lines that could hold a part, less what the records cover."""
    held = Decimal(signs[INVESTMENT_PROPERTY]) if INVESTMENT_PROPERTY in signs else None
    left = []
    for line, kind, total in (("associates", "associate", g.v("associates_investments", y).value),
                              ("financial", "financial", financial_line(signs)),
                              ("property", "property", held)):
        covered = sum((Decimal(e["amounts"]["carrying"]) - Decimal(e["amounts"].get("less", "0"))
                       for e in valued if e["held"] == kind), ZERO)
        if total is not None and total - covered > 0:
            left.append({"line": line, "amount": format(total - covered, "f")})
    return left


def _joined(rows: list[dict], values: Sequence[Val], books: Sequence[Val]) -> list[dict]:
    """Twelve rows at most: the smallest parts are joined."""
    if len(rows) <= MAX_ROWS:
        return rows
    order = sorted(range(len(rows)), key=lambda i: values[i].value or ZERO, reverse=True)
    keep = sorted(order[:MAX_ROWS - 1])
    rest = sorted(order[MAX_ROWS - 1:])
    other = {"id": None, "name": f"Otras partes ({len(rest)})", "method": "several", "held": None,
             "share": None, "price": None, "price_currency": None,
             "value": _sum("part_value", [values[i] for i in rest]).as_dict(),
             "book": _sum("part_book", [books[i] for i in rest]).as_dict(),
             "other_class": any(rows[i]["other_class"] for i in rest)}
    return [rows[i] for i in keep] + [other]
```

`compute` gets `signs: Mapping[str, str] = MappingProxyType({})` and its returned dict gains:

```python
    other = sum((v.value for e, v in zip(valued, values, strict=True)
                 if e.get("other_class") and v.value is not None), ZERO)
    # and in the returned dict, "parts" changes and the other keys are new:
            "parts": _joined(rows, values, books),
            "by_method": _by_method(valued, values, parts_value),
            "other_class_share": (format(other / parts_value.value, "f")
                                  if other and parts_value.value else None),
            "own_price": None if own is None else own["amounts"].get("price"),
            "own_currency": None if own is None else own["currency"],
            "own_other_class": bool(own and own.get("other_class")),
            "unnamed": not signs,  # no line was read at fetch: what is left in them cannot be named
            "outside": [e["name"] for e in consolidated], "left": _left(g, y, valued, signs),
            "associates_in_rest": bool(g.v("associates_share", y).value)
                                  and any(e["held"] == "associate" for e in valued),
            "at_most": bool(low or high),
```

with `from types import MappingProxyType` and `from valor.stakes import INVESTMENT_PROPERTY,
financial_line`.

- [ ] **Step 4: green, ruff, mutations, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_formulas.py -q && .venv/bin/ruff check src tests`
Expected: PASS.

```bash
git add src tests tools/mutations.toml
git commit -m "feat: what the sum of the parts leaves in the books and on whose prices it rests"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-8"
file = "src/valor/metrics/parts.py"
old = "if total is not None and total - covered > 0:"
new = "if total is not None:"
tests = ["tests/test_parts_formulas.py"]
note = "a covered line named as still in the books"

[[mutation]]
task = "sotp-8"
file = "src/valor/metrics/parts.py"
old = "if len(rows) <= MAX_ROWS:\n        return rows"
new = "if True:\n        return rows"
tests = ["tests/test_parts_formulas.py"]
note = "a table of more than twelve parts"

[[mutation]]
task = "sotp-8"
file = "src/valor/metrics/parts.py"
old = "(\"financial\", \"financial\", financial_line(signs)),"
new = "(\"financial\", \"financial\", None),"
tests = ["tests/test_parts_formulas.py"]
note = "the financial lines are not named"

[[mutation]]
task = "sotp-8"
file = "src/valor/metrics/parts.py"
old = "and any(e[\"held\"] == \"associate\" for e in valued),"
new = "and True,"
tests = ["tests/test_parts_formulas.py"]
note = "a line about associates with no associate part"

[[mutation]]
task = "sotp-8"
file = "src/valor/metrics/parts.py"
old = "\"own_other_class\": bool(own and own.get(\"other_class\")),"
new = "\"own_other_class\": False,"
tests = ["tests/test_parts_formulas.py"]
note = "another class in the company's own value is not said"
```

---

### Task 9: the table `sum_of_parts`, the run and the Prosegur acceptance

**Files:**
- Modify: `src/valor/report.py` (`parts_tables`, `TABLE_ORDER`, `report_tables`)
- Modify: `src/valor/cli.py` (`_grid`, `_parts_block`, `cmd_report_tables`)
- Modify: `src/valor/references.py` (`parts.*`), `src/valor/runfile.py` (`REQUIRED_TABLES`,
  `OPTIONAL_JUDGEMENT_KINDS`), `src/valor/auditcopy.py` (one condition)
- Modify: `tests/test_report.py` (`PROPERTY_TABLES`), `tests/test_run_judgements.py` (the pinned list `every`
  gains `"group_parts"` after `"printed_measures"`)
- Test: `tests/test_parts_acceptance.py` (new)

**Interfaces:**
- Consumes: Tasks 7 and 8 `compute`; Task 5 `group_parts_for`, `lender_for`; `analysis["company"]`,
  `analysis["currency"]`, `analysis["fiscal_years"]`.
- Produces: `analysis["parts"]` (only when there is a valued part of the latest year);
  `run["judgements"]["group_parts"]` = `[{**GroupPart.as_entry(), "lender": str}]`; table `sum_of_parts`;
  references `parts.sum`, `parts.paid_rest`, `parts.book_rest`, `parts.times`, `parts.discount`.

- [ ] **Step 1: write the failing test**

`tests/test_parts_acceptance.py`, case 1 of the spec from the command line:

```python
"""Acceptance 1 of the sum of the parts: Prosegur 2025, with synthetic filings that carry the real figures
(thousands of euros) and a synthetic PDF with the passages."""

import json

import pytest
from esef_support import fact, filing_item, page, xbrl_json, year
from pdf_support import make_pdf
from test_printed import page as pdf_page

from valor.cli import main
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache
from valor.tablesyntax import open_tag

PSG = "529900PROSEGURTEST08"
CASH = "529900PROSEGURCASH74"
START, END = year(2025)


def lines(lei, flows, stocks):
    out = []
    for y in (2025, 2024):
        start, end = year(y)
        out += [fact(f"ifrs-full:{c}", v * 1000, end, start=start, lei=lei) for c, v in flows.items()]
        out += [fact(f"ifrs-full:{c}", v * 1000, end, lei=lei) for c, v in stocks.items()]
    return out


GROUP = lines(
    PSG,
    {"Revenue": 4_930_329, "ProfitLossFromOperatingActivities": 326_722, "ProfitLoss": 140_141,
     "ProfitLossAttributableToOwnersOfParent": 119_322,
     "ProfitLossAttributableToNoncontrollingInterests": 20_819,
     "CashFlowsFromUsedInOperatingActivities": 500_000},
    {"Assets": 4_911_685, "EquityAndLiabilities": 4_911_685, "Equity": 802_099,
     "EquityAttributableToOwnersOfParent": 720_544, "NoncontrollingInterests": 81_555,
     "Liabilities": 4_109_586, "CashAndCashEquivalents": 1_180_348, "Goodwill": 703_388,
     "CurrentLeaseLiabilities": 47_504, "NoncurrentLeaseLiabilities": 88_548,
     "InvestmentAccountedForUsingEquityMethod": 260_716, "InvestmentProperty": 49_368,
     "NoncurrentFinancialAssets": 220_084})
SUBSIDIARY = lines(
    CASH,
    {"Revenue": 1_987_329, "ProfitLossFromOperatingActivities": 216_236, "ProfitLoss": 90_000,
     "ProfitLossAttributableToOwnersOfParent": 80_000,
     "ProfitLossAttributableToNoncontrollingInterests": 10_000,
     "CashFlowsFromUsedInOperatingActivities": 250_000},
    {"Assets": 2_746_061, "EquityAndLiabilities": 2_746_061, "Equity": 220_104,
     "EquityAttributableToOwnersOfParent": 175_806, "NoncontrollingInterests": 44_298,
     "Liabilities": 2_525_957, "CashAndCashEquivalents": 1_019_741, "Goodwill": 467_840,
     "CurrentLeaseLiabilities": 34_371, "NoncurrentLeaseLiabilities": 64_603})

CLOSE = "at 31 December 2025"
NO_LENDER = "The group does not lend to its customers"
APPRAISER = "An independent expert appraised the Buenos Aires property"
FLOATED = "The group floated Prosegur Cash in 2017"
PAGES = [
    pdf_page("Business", (NO_LENDER, None), (FLOATED, None), (APPRAISER, None)),
    pdf_page("Shares", ("Shares issued at the close of the year", "545,026,866"),
             ("Treasury shares held at the close", "12,295,374"), (f"Share price closed {CLOSE} at", "2.60")),
    pdf_page("Prosegur Cash", ("Shares of Prosegur Cash in issue", "1,484,913,487"),
             (f"Prosegur Cash share price closed {CLOSE}", "0.63"),
             ("The group owns of its shares in per cent", "81.45")),
    pdf_page("Adjusted", ("Adjusted EBITA of the group in millions", "356.7"),
             ("Adjusted EBITA of Prosegur Cash in millions", "238.2")),
    pdf_page("Telefonica", (f"Telefonica stake valued {CLOSE}", "172,812"),
             ("Share of Telefonica held in per cent", "0.87")),
    pdf_page("Buenos Aires", (f"Appraised value of the property {CLOSE}", "67,759"),
             ("Carrying amount of the Buenos Aires property", "49,368")),
    pdf_page("Debt", ("Total financial debt of the group", "2,646,812"),
             ("Total financial debt of Prosegur Cash", "1,804,352")),
]


def run(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def seed(capsys, root, lei, facts):
    """The filing of ``lei`` in the cache, and fetched."""
    item = filing_item(END, lei=lei)
    seed_cache(root / "cache", URL_FILINGS.format(lei=lei), page([item]), "2026-10-31")
    seed_cache(root / "cache", REGISTER + item["attributes"]["json_url"], xbrl_json(facts),
               "2026-10-31")
    run(capsys, root, "fetch", lei)


@pytest.fixture
def world(capsys, tmp_path):
    for lei, facts in ((PSG, GROUP), (CASH, SUBSIDIARY)):
        seed(capsys, tmp_path, lei, facts)
    pdf = str(make_pdf(tmp_path / "passages.pdf", PAGES))
    for lei, debt, label in ((PSG, "2,646,812", "the group"), (CASH, "1,804,352", "Prosegur Cash")):
        run(capsys, tmp_path, "printed-measure", lei, "--measure", "total_debt", "--fiscal-year", "2025",
            "--value", debt.replace(",", ""), "--scale", "thousands", "--page", "7", "--pdf", pdf,
            "--quote", f"Total financial debt of {label} {debt}", "--reason", "note on debt")
    return tmp_path, pdf


def record(capsys, root, pdf, *argv, quotes):
    args = ["group-part", PSG, "--fiscal-year", "2025", "--pdf", pdf, "--reason", "annual report",
            "--scale", "thousands", *argv]
    for quote in quotes:
        args += ["--quote", quote]
    return run(capsys, root, *args)


def parts_of_prosegur(capsys, root, pdf):
    run(capsys, root, "group-part", PSG, "lender", "none", "--pdf", pdf, "--page", "1", "--quote", NO_LENDER)
    record(capsys, root, pdf, "--self", "--method", "market", "--shares", "545,026,866@2",
           "--treasury", "12,295,374@2", "--price", "2.60@2", "--adjusted", "356.7@4:millions",
           "--adjusted-name", "EBITA ajustado",
           quotes=["Shares issued at the close of the year 545,026,866",
                   "Treasury shares held at the close 12,295,374", f"Share price closed {CLOSE} at 2.60",
                   "Adjusted EBITA of the group in millions 356.7"])
    record(capsys, root, pdf, "--name", "Prosegur Cash", "--method", "market", "--held", "consolidated",
           "--from", CASH, "--share", "81.45@3", "--issued", "1,484,913,487@3", "--price", "0.63@3",
           "--created-by-group", FLOATED, "--created-by-group-page", "1", "--adjusted", "238.2@4:millions",
           "--adjusted-name", "EBITA ajustado",
           quotes=["Shares of Prosegur Cash in issue 1,484,913,487",
                   f"Prosegur Cash share price closed {CLOSE} 0.63",
                   "The group owns of its shares in per cent 81.45",
                   "Adjusted EBITA of Prosegur Cash in millions 238.2"])
    record(capsys, root, pdf, "--name", "Telefónica", "--method", "market", "--held", "financial",
           "--value", "172,812", "--carrying", "172,812", "--share", "0.87", "--page", "5",
           quotes=[f"Telefonica stake valued {CLOSE} 172,812", "Share of Telefonica held in per cent 0.87"])
    record(capsys, root, pdf, "--name", "Inmuebles de Buenos Aires", "--method", "appraised", "--held",
           "property", "--value", "67,759", "--carrying", "49,368", "--page", "6", "--definition", APPRAISER,
           "--definition-page", "1",
           quotes=[f"Appraised value of the property {CLOSE} 67,759",
                   "Carrying amount of the Buenos Aires property 49,368"])


def test_prosegur_2025_gets_its_table(capsys, world):
    root, pdf = world
    before = run(capsys, root, "report-tables", PSG)
    assert "sum_of_parts" not in before["tables"]
    parts_of_prosegur(capsys, root, pdf)
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    table = out["tables"]["sum_of_parts"]
    assert table.startswith(open_tag("sum_of_parts"))
    for text in ("31-12-2025, M EUR", "Prosegur Cash (81,45 %)", "Precio de cierre, 0,63 €", "143,2", "762,0",
                 "Telefónica (0,87 %)", "172,8", "Tasación independiente", "49,4", "67,8", "**365,4",
                 "**1.002,5", "1.385,1", "723,6", "**1.078,7", "**1.106,1", "110,5", "10,0x",
                 "el 93 % se valora con precio de mercado y el 7 % con tasación",
                 "participaciones por puesta en equivalencia, 260,7", "otros activos financieros, 47,3",
                 "la diferencia entre valor y libros es de 637,2", "antes de eliminar las operaciones",
                 "(EBITA ajustado) sería de 118,5"):
        assert text in table, text
    assert "Descuento" not in table
    for name, text in before["tables"].items():  # nothing else moves: only the sources gain the PDF
        assert name == "sources" or out["tables"][name] == text, name
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert [e["name"] for e in written["judgements"]["group_parts"]][1] == "Prosegur Cash"
    assert written["judgements"]["group_parts"][0]["lender"] == "none"
    assert "sum_of_parts" in written["required"]
    assert written["references"]["parts.times"]["values"]["current"]["text"].startswith("10,0")
```

- [ ] **Step 2: see it fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_acceptance.py -q`
Expected: FAIL, `KeyError: 'sum_of_parts'`.
If the fetch or the records fail instead, the synthetic data is at fault: mend the test, not the engine.

- [ ] **Step 3: `report.py`**

After `price_discount_tables`:

```python
# ---- the sum of the parts -------------------------------------------------------------------

PARTS_NOTICE = ("Es una cuenta con cifras publicadas y precios del día del cierre. No dice lo que vale "
                "la acción ni lo que debería valer. El descuento de una sociedad de cartera puede durar "
                "siempre.")
PART_METHODS = {"market": "Precio de cierre", "appraised": "Tasación independiente",
                "stated": "Valor declarado por la empresa", "several": "Varias"}
PART_LINES = {"associates": "participaciones por puesta en equivalencia",
              "financial": "otros activos financieros", "property": "inversiones inmobiliarias"}


def _closing_price(price: str, currency: str) -> str:
    return f"{PART_METHODS['market']}, {spanish(Decimal(price), 2)} {'€' if currency == 'EUR' else currency}"


def _share_text(fraction: str) -> str:
    return spanish(Decimal(fraction) * 100, 0)


def parts_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """``sum_of_parts``, for a company with a valued part in its latest year; nothing for any other."""
    block = analysis.get("parts")
    if not block:
        return {}
    notes = Notes(analysis["fiscal_years"][0])
    cells, currency = block["rows"], block["currency"]

    def money(cell: dict[str, Any]) -> str:
        return figure(cell, "millions", notes)

    def bold(cell: dict[str, Any]) -> str:
        return f"**{money(cell)}**"

    rows = []
    for part in block["parts"]:
        name = cell_text(part["name"])
        if part["share"]:
            name += f" ({spanish(Decimal(part['share']) * 100, 2)} %)"
        how = (_closing_price(part["price"], part["price_currency"])
               if part["method"] == "market" and part["price"] else PART_METHODS[part["method"]])
        rows.append([name, how, money(part["book"]), money(part["value"])])
    own = (_closing_price(block["own_price"], block["own_currency"]) if block["own_price"]
           else PART_METHODS["market"])
    outside = ", ".join(cell_text(n) for n in block["outside"])
    rows += [["**Partes con un valor de fuera**", "", bold(cells["parts_book"]), bold(cells["parts_value"])],
             [f"Capitalización de {cell_text(analysis['company'])}", own, "", money(cells["cap"])],
             ["Más deuda neta y minoritarios" + (f" fuera de {outside}" if outside else ""), "Balance", "",
              money(cells["debt_minorities"])],
             ["**Lo que el precio paga por el resto del grupo**", "Resta", bold(cells["book_rest"]),
              bold(cells["paid"])]]
    if block["shows_discount"]:
        rows += [["Suma de las partes", "", "", money(cells["sum"])],
                 ["Capitalización", "", "", money(cells["cap"])],
                 ["Descuento (−) o prima (+) del precio", "", "", figure(cells["discount"], "pct", notes)]]
    else:
        rows += [["Resultado de explotación del resto", "Cuentas de los dos" if outside else "Cuentas", "",
                  money(cells["profit"])],
                 ["Veces ese resultado", "", "", figure(cells["times"], "times", notes)]]
    day = "-".join(reversed(block["date"].split("-")))
    return {"sum_of_parts": table(
        "sum_of_parts", "Las partes y lo que el precio paga por el resto",
        [f"{day}, M {currency}", "Cómo se valora", "En libros", "Valor"], rows, notes,
        extra=_parts_lines(block), text_columns=(1,))}


def _parts_lines(block: dict[str, Any]) -> list[str]:
    """The closing lines, written by the engine."""
    lines = [PARTS_NOTICE]
    if by := block["by_method"]:
        lines.append(f"De las partes, el {_share_text(by['market'])} % se valora con precio de mercado y el "
                     f"{_share_text(by['appraised'])} % con tasación; el {_share_text(by['stated'])} % con "
                     "valor declarado por la empresa.")
    if block["left"]:
        held = "; ".join(f"{PART_LINES[x['line']]}, {spanish(Decimal(x['amount']) / MILLION, 1)}"
                         for x in block["left"])
        lines.append(f"Siguen en libros, dentro del resto: {held}.")
    value, book = (block["rows"][name]["value"] for name in ("parts_value", "parts_book"))
    if value is not None and book is not None:
        gap = (Decimal(str(value)) - Decimal(str(book))) / MILLION
        lines.append("No se descuentan los impuestos de vender: la diferencia entre valor y libros es de "
                     f"{spanish(gap, 1)}.")
    result = []
    if block["outside"]:
        result.append("Resultado del resto: las cifras de los dos informes, antes de eliminar las "
                      "operaciones entre ellos.")
    if adjusted := block["adjusted"]:
        result.append(f"Con el resultado ajustado de la empresa ({cell_text(adjusted['name'])}) sería de "
                      f"{spanish(Decimal(adjusted['value']) / MILLION, 1)}.")
    if result:
        lines.append(" ".join(result))
    if block["unnamed"]:
        lines.append("Las cuentas leídas no dan las líneas de activos financieros ni de inversiones "
                     "inmobiliarias: lo que quede de ellas dentro del resto no se puede nombrar.")
    if block["associates_in_rest"]:
        lines.append("Las partes asociadas se restan del precio; su resultado puede seguir en el resultado "
                     "de explotación del resto, si las cuentas lo incluyen en él.")
    if block["other_class_share"]:
        lines.append(f"El {_share_text(block['other_class_share'])} % del valor de las partes descansa en el "
                     "precio de otra clase de acción.")
    if block["own_other_class"]:
        lines.append("La capitalización de la sociedad usa el precio de otra clase de acción.")
    if block["equity_from_total"]:
        lines.append("El patrimonio es el total: la empresa no etiqueta minoritarios (criterio).")
    if block["at_most"]:
        lines.append("Los arrendamientos sin importe propio cuentan como cero: la línea que los contiene no "
                     "cambia el resultado.")
    if block.get("lender") == "unknown":
        lines.append("No se sabe si el grupo consolida un negocio de préstamo de importancia.")
    return lines
```

`TABLE_ORDER` gets `"sum_of_parts"` right after `"price_discount"`, and `report_tables` adds
`**parts_tables(analysis)` after `**price_discount_tables(analysis)`. The line of `report_tables` passes
110 columns: wrap it.

In `tests/test_report.py` (line 1580), the sum of the parts is one more table that only some companies get:

```python
PROPERTY_TABLES = ("metrics_real_estate", "printed_measures", "price_discount",
                   "sum_of_parts")  # only for a property company, or one with parts recorded
```

- [ ] **Step 4: the command**

In `cli.py`:

```python
def _grid(ctx: Context, company: Company) -> Grid:
    detail = company.detail or {}
    return Grid(_facts(ctx, company), detail.get("basis_events", ()), standard=company.accounting_standard,
                kind=kind_in(company), printed=detail.get("printed_measures", {}),
                raw=detail.get("real_estate"))


def _parts_block(ctx: Context, company: Company, analysis: dict[str, Any],
                 records: Sequence[parts.GroupPart]) -> dict[str, Any] | None:
    """The sum of the parts of the latest year, or ``None``, with its consolidated subsidiaries."""
    y = max(analysis["fiscal_years"])
    used = [r for r in records if r.fiscal_year == y]
    if not used:
        return None
    subs = {ref: _grid(ctx, _analysable(ctx, ref))
            for ref in sorted({r.from_company for r in used if r.from_company})}
    currency = analysis["currency"]
    fx_book = fx.FxBook.load(ctx.store, sorted({currency, *(r.currency for r in used)}))
    block = parts_metrics.compute(
        _grid(ctx, company), y, [r.as_entry() for r in used], subs, fx_book, currency,
        signs=(company.detail or {}).get("balance_signs", {}).get(str(y), {}))
    if block is None:
        return None
    lender = parts.lender_for(ctx.store, company.company_id)
    return {**block, "lender": lender["answer"] if lender else None}
```

(`from valor.metrics import parts as parts_metrics`.) In `cmd_report_tables`, after `analysis["basis"] = ...`:

```python
    records_of_parts = parts.group_parts_for(ctx.store, company.company_id)
    if block := _parts_block(ctx, company, analysis, records_of_parts):
        analysis["parts"] = block
    group_parts = [r for r in records_of_parts
                   if "parts" in analysis and r.fiscal_year == analysis["parts"]["fiscal_year"]]
```

`group_parts` joins the list given to `_with_count_pdfs` (`[*counts, *owns, *printed, *group_parts]`, on two
lines), and `judgements` gets the key only when there are parts, so that the run file of a company with no
records stays as it was:

```python
                            "printed_measures": [_measure_judgement(r) for r in printed],
                            **({"group_parts": [{**r.as_entry(), "lender": analysis["parts"]["lender"]}
                                                for r in group_parts]} if group_parts else {})},
```

- [ ] **Step 5: references, run file, audit copy**

`references.build_references`, after the loop over `market_rows` and before the `graham.` entries:

```python
    if parts_block := analysis.get("parts"):
        quoted = [("sum", "sum", "Suma de las partes", "millions", "currency"),
                  ("paid_rest", "paid", "Lo que el precio paga por el resto", "millions", "currency"),
                  ("book_rest", "book_rest", "Libros del resto", "millions", "currency"),
                  ("times", "times", "Veces el resultado del resto", "times", "")]
        if parts_block["shows_discount"]:
            quoted.append(("discount", "discount", "Descuento o prima de la suma de las partes", "pct", ""))
        for name, key, label, kind, unit in quoted:
            refs[f"parts.{name}"] = _entry(label, kind, unit, analysis["currency"],
                                           {CURRENT: parts_block["rows"][key]}, series=False)
```

`runfile.py`: `REQUIRED_TABLES = ("summary_figures", "overrides", "sum_of_parts")` (a table is required only
when the run has it) and `OPTIONAL_JUDGEMENT_KINDS = ("company_kind", "printed_measures", "group_parts")`.
`auditcopy.py`, in the rewrite of the judgements, `key != "printed_measures"` becomes
`key not in ("printed_measures", "group_parts")` (wrap the line: it passes 110 columns).

- [ ] **Step 6: green, ruff, mutations, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_acceptance.py tests/test_parts_formulas.py tests/test_report.py tests/test_report_baseline.py tests/test_runfile_bytes.py tests/test_run_judgements.py tests/test_references.py tests/test_audit_copy.py tests/test_notecheck.py -q && .venv/bin/ruff check src tests`
Expected: PASS, the baseline byte for byte.

```bash
git add src tests tools/mutations.toml
git commit -m "feat: the table of the parts and what the price pays for the rest"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-9"
file = "src/valor/report.py"
old = "if block[\"shows_discount\"]:\n        rows += [[\"Suma de las partes\""
new = "if True:\n        rows += [[\"Suma de las partes\""
tests = ["tests/test_parts_acceptance.py"]
note = "a discount printed over a large rest"

[[mutation]]
task = "sotp-9"
file = "src/valor/cli.py"
old = "for ref in sorted({r.from_company for r in used if r.from_company})}"
new = "for ref in ()}"
tests = ["tests/test_parts_acceptance.py"]
note = "the subsidiary is not read"
```

---

### Task 10: what the note owes for its parts

**Files:**
- Modify: `src/valor/judgements.py` (`KEYS`, `keys_of`, `check`)
- Modify: `src/valor/notecheck.py` (`parts_heading_missing`)
- Modify: `src/valor/printrefs.py` (`SUBJECTS`)
- Modify: `src/valor/delivery.py` (`VERDICT`)
- Modify: `plugin/skills/value-analyst/contract.toml` (two codes of `check-note`)
- Test: `tests/test_parts_note.py` (new), `tests/test_check_delivery.py`

**Interfaces:**
- Consumes: Task 9 `run["judgements"]["group_parts"]` (entries with `id` and `lender`).
- Produces: judgement key `partes.valoracion` (`favorable|desfavorable|mixta|no_lo_se`); findings
  `parts_heading_missing` (rule 1) and `judgement_lender_disagrees` (rule 7); heading constant
  `notecheck.PARTS_HEADING`.

- [ ] **Step 1: write the failing tests**

`check-pdf` needs no change: it already reports `table_split` for every table that is not in
`printlook.FLOWING`, and `sum_of_parts` is not in it.

`tests/test_parts_note.py`:

```python
"""What a note whose run has parts owes (spec of the sum of the parts, F)."""

import pytest

from valor.judgements import check, keys_of
from valor.notecheck import check_note

FILING = "0000320193-23-000106"
HEADING = "### Las partes y lo que paga el precio"


def run_with(lender="none"):
    return {"documents": [{"id": FILING, "url": "https://www.sec.gov/Archives/x.htm"}], "snapshots": [],
            "judgements": {"group_parts": [{"id": 1, "lender": lender}]}}


def codes(text, run):
    return [p.code for p in check(text, run, lambda at: True)[1]]


def test_a_run_with_parts_asks_for_the_two_judgements():
    assert set(keys_of(run_with())) == {"partes.valoracion", "limite.financiera_cautiva"}
    assert keys_of({"judgements": {}}) == ()


def test_the_judgement_of_the_parts_is_refused_without_them():
    marker = f"[juicio: partes.valoracion=mixta; fuentes: {FILING}]\n"
    assert codes(marker, run_with()) == []
    assert codes(marker, {**run_with(), "judgements": {}}) == ["judgement_wrong_kind"]


@pytest.mark.parametrize("lender, value, found", [
    ("none", "no_material", []), ("none", "no_lo_se", ["judgement_lender_disagrees"]),
    ("none", "material", ["judgement_lender_disagrees"]), ("unknown", "no_lo_se", []),
    ("unknown", "no_material", ["judgement_lender_disagrees"])])
def test_the_note_and_the_answer_about_lenders_agree(lender, value, found):
    marker = f"[juicio: limite.financiera_cautiva={value}; fuentes: {FILING}]\n"
    assert codes(marker, run_with(lender)) == found


def findings(text, run):
    return [f.code for f in check_note(text, run).findings]


def test_the_note_carries_the_heading_of_the_parts():
    assert "parts_heading_missing" in findings("## 4. Cuentas\n\nTexto.\n", run_with())
    assert "parts_heading_missing" in findings(f"<!-- {HEADING} -->\n", run_with())
    assert "parts_heading_missing" not in findings(f"{HEADING}\n\nTexto.\n", run_with())
    assert "parts_heading_missing" not in findings("Texto.\n", {})
```

Append to `tests/test_check_delivery.py`:

```python
@pytest.mark.parametrize("phrase", [
    "Prosegur valdría 3 € por acción.", "La acción vale 3,50 euros por acción.",
    "Prosegur valdría 3 €/acción.", "La acción vale 3,5 EUR / acción.",
    "El valor razonable de la acción es de 3 €.",
    "Debería valer unos 3 € por acción.", "Hay un potencial alcista.",
    "Un recorrido de revalorización.", "Un potencial del 30 % de revalorización.", "There is upside.",
    "El valor intrínseco de la acción es mayor.", "Su valor justo por acción."])
def test_a_value_per_share_of_the_sum_of_the_parts_is_a_verdict(analysis, phrase):
    gap = template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1))
    assert gap and set(gap) == {"verdict_in_note"}, phrase


@pytest.mark.parametrize("phrase", [
    "La marca vale mucho para sus clientes.", "Cada acción vale un voto.",
    "El potencial de la cartera depende de las rentas.", "Las partes no dicen lo que vale la acción.",
    "El dividendo fue de 0,20 €/acción.",
    "El valor razonable de la acción en la fecha de concesión fue de 2,10 €.",
    "En el plan de retribución en acciones se usa un valor razonable de la acción de 2,10 €."])
def test_the_new_phrases_leave_ordinary_prose_alone(analysis, phrase):
    assert template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1)) == [], phrase
```

A phrase of a list above that carries a digit may also raise a second finding of another rule: `check_template`
does not check figures, so only `verdict_in_note` is expected here.

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_note.py tests/test_check_delivery.py -q`
Expected: FAIL (`keys_of` returns `()`; the phrases pass unnoticed).

- [ ] **Step 3: `judgements.py`**

In `KEYS`, after the `BUSINESS_KEYS` comprehension:

```python
    "partes.valoracion": ASSESSMENT,
```

and:

```python
# a note whose run has parts marks these two too (spec of the sum of the parts, F): the second, any note may
PARTS_KEYS = ("partes.valoracion", "limite.financiera_cautiva")
LENDER_VALUE = {"none": "no_material", "unknown": UNKNOWN}


def _parts_of(run: dict[str, Any]) -> list[dict[str, Any]]:
    return (run.get("judgements") or {}).get("group_parts") or []


def keys_of(run: dict[str, Any]) -> tuple[str, ...]:
    """The judgements of the businesses the run says the company has, and of its parts; none for a general
    one with no parts, or for a run written before it said the kind."""
    kind = run.get("kind") or {}
    found = tuple(key for business, keys in BUSINESS_KEYS.items()
                  if business in (kind.get("kind"), kind.get("also")) for key in keys)
    return found + (PARTS_KEYS if _parts_of(run) else ())
```

In `check`, `of_a_business` becomes `{...} | {"partes.valoracion"}`, its message becomes:

```python
            problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80],
                                    f"{found.key} has nothing to judge: the run has neither that business "
                                    "nor those parts"))
```

(if a test pins the old message, keep it for the business keys and write this one only for
`partes.valoracion`), and after `problems += _problems(...)`:

```python
        lender = _parts_of(run)[0].get("lender") if _parts_of(run) else None
        if (found.key == "limite.financiera_cautiva" and lender in LENDER_VALUE
                and found.value != LENDER_VALUE[lender]):
            problems.append(Problem("judgement_lender_disagrees", found.start, m[0][:80],
                                    f"`valor group-part` was told «lender {lender}»: the note says "
                                    f"{LENDER_VALUE[lender]}, or the answer is recorded again"))
```

- [ ] **Step 4: `notecheck.py`, `printrefs.py`, `delivery.py`, contract**

```python
PARTS_HEADING = re.compile(r"(?m)^### +Las partes y lo que paga el precio[ \t]*$")


def _parts_heading(live: _Text, run: dict[str, Any], result: CheckResult) -> None:
    if not (run.get("judgements") or {}).get("group_parts"):
        return
    if not any(not live.in_comment(m.start()) for m in PARTS_HEADING.finditer(live.original)):
        result.findings.append(Finding(1, "parts_heading_missing", 1, "###",
                                       "a run with parts puts its table under «### Las partes y lo que "
                                       "paga el precio», in section 4"))
```

called in `check_note` right after `_judgements`. In `printrefs.SUBJECTS`:
`"partes.valoracion": "Valoración de las partes",`.

In `delivery.py`, before the closing `)\b` of `VERDICT` add:

```python
    # a value per share, or the room left to it (spec of the sum of the parts, E)
    r"|(?:valen?|valdr[íi]an?|deber[íi]an?\s+valer)\b[^.\n]{0,30}?\d[\d.,]*[^.\n]{0,20}?"
    r"(?:\bpor\s+(?:cada\s+)?acci[óo]n|(?:€|\beuros?|\bEUR)\s*/\s*acci[óo]n)"
    r"|(?:potencial|recorrido)(?:\s+del?\s+\d[\d.,]*\s*%)?\s+(?:alcista|de\s+revalorizaci[óo]n)|upside"
    r"|valor\s+(?:justo|razonable|intr[íi]nseco)\s+(?:de\s+la\s+acci[óo]n|por\s+acci[óo]n)"
```

(`[\d.,]*` takes the decimals, so `[^.\n]` does not stop inside «3.50».)

The fair value of a share at the grant date is an accounting figure of a payment in shares, not a verdict.
Beside `VERDICT`:

```python
SHARE_PAYMENT = re.compile(
    r"(?i)concesi[óo]n|(?:pagos?|retribuci[óo]n|remuneraci[óo]n)\s+(?:basad[oa]s?\s+)?en\s+acciones"
    r"|opciones\s+sobre\s+acciones|share[- ]based")
SENTENCE_END = re.compile(r"\.(?=\s)|\n[ \t]*\n")


def _grant_value(text: str, found: re.Match[str]) -> bool:
    """Is this «valor razonable de la acción» said in a sentence about a payment in shares?"""
    if "razonable" not in found[0].lower():
        return False
    start = max((m.end() for m in SENTENCE_END.finditer(text, 0, found.start())), default=0)
    end = SENTENCE_END.search(text, found.end())
    return bool(SHARE_PAYMENT.search(text[start:end.start() if end else len(text)]))
```

and in `check_template`, the first statement of the loop `for m in VERDICT.finditer(stated):` is

```python
        if _grant_value(stated, m):
            continue
```

Add `parts_heading_missing` and
`judgement_lender_disagrees` to the codes of the note findings in `contract.toml` (the list that holds
`table_required`).

- [ ] **Step 5: green, mutations, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_parts_note.py tests/test_check_delivery.py tests/test_judgements.py tests/test_skill_contract.py -q`
Expected: PASS.

```bash
git add src tests plugin tools/mutations.toml
git commit -m "feat: what a note with parts must carry, and no value per share in its prose"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-10"
file = "src/valor/judgements.py"
old = "and found.value != LENDER_VALUE[lender]):"
new = "and False):"
tests = ["tests/test_parts_note.py"]
note = "a note that says the group does not lend, against the record"

[[mutation]]
task = "sotp-10"
file = "src/valor/notecheck.py"
old = "if not any(not live.in_comment(m.start()) for m in PARTS_HEADING.finditer(live.original)):"
new = "if not PARTS_HEADING.search(live.original) and False:"
tests = ["tests/test_parts_note.py"]
note = "the parts with no heading"

[[mutation]]
task = "sotp-10"
file = "src/valor/delivery.py"
old = "\\bpor\\s+(?:cada\\s+)?acci[óo]n|(?:€"
new = "\\bpor\\s+(?:cada\\s+)?accionista|(?:€"
tests = ["tests/test_check_delivery.py"]
note = "a value per share gets through"

[[mutation]]
task = "sotp-10"
file = "src/valor/delivery.py"
old = "\\s*/\\s*acci[óo]n)"
new = "\\s*//\\s*acci[óo]n)"
tests = ["tests/test_check_delivery.py"]
note = "a value per share written with a slash gets through"

[[mutation]]
task = "sotp-10"
file = "src/valor/delivery.py"
old = "return bool(SHARE_PAYMENT.search("
new = "return False and bool(SHARE_PAYMENT.search("
tests = ["tests/test_check_delivery.py"]
note = "the fair value at the grant of a payment in shares refused as a verdict"
```

---

### Task 11: the three questions about the parts, and what the auditors can read

**Files:**
- Modify: `src/valor/interrogation.py`, `src/valor/judgebrief.py`, `src/valor/auditcopy.py`
- Modify: `src/valor/cli.py` (`cmd_report_tables`: the filings of the subsidiaries join the run's documents)
- Modify: `src/valor/runfile.py` (`removed_group_parts`)
- Modify: `plugin/agents/value-judge.md`, `plugin/agents/value-auditor-{fable,opus,sonnet}.md`,
  `plugin/skills/value-analyst/contract.toml`
- Modify: `tests/test_skill_agents.py` (the sentence of the new kind)
- Test: `tests/test_interrogation_parts.py` (new), `tests/test_parts_acceptance.py`

`auditcollect.py` and `auditreturn.py` need no change: they read `FROZEN`, `MANDATORY_KINDS` and `asked_about`.

**Interfaces:**
- Consumes: Task 9 `run["judgements"]["group_parts"]` (entries of `GroupPart.as_entry`, so with `id`, `name`,
  `method`, `value`, `currency`, `fiscal_year`, `figures`, `definition_page`, `other_class_page`,
  `created_by_group_page`, `settled_by`, `pdf_path`, `pdf_sha256`).
- Produces: mandatory kind `group_parts` with ids 1, 2, 3 (turns B, C, A); page source `group-part-<id>`;
  codes `group_part_not_asked`, `group_part_not_removed`; `run["removed_group_parts"]` (the removed records,
  `GroupPart.as_entry`, only when there are any).

A part that falls is removed, and the answers already judged cannot be rewritten: without the removed records
in the run, a `parts.*` figure or a page of that part would be `evidence_not_backed` for ever.

The spec says «a fourth group, `parts`, at the end of `GROUPS`, asked once». `GROUPS` are the groups of the
printed measures, one question each, and this one has three questions about another kind of record: it is a
mandatory kind of its own, `group_parts`, whose ids are the three questions (decision P11).

- [ ] **Step 1: write the failing tests**

`tests/test_interrogation_parts.py`:

```python
"""The three mandatory questions about the parts (spec of the sum of the parts, F)."""

from interrogation_support import question, record

from valor import interrogation, verbatim
from valor.interrogation import (
    MANDATORY_KINDS,
    MAX_QUESTIONS,
    asked_about,
    check_structure,
    cited_pages,
    mandatory_items,
    turn_of,
)

ASKED = [1, 2]


def entry(ident, **more):
    base = {"id": ident, "name": f"Part {ident}", "method": "market", "value": "100", "currency": "EUR",
            "fiscal_year": 2025, "figures": {"value": {"page": 5}}, "definition_page": None,
            "other_class_page": None, "created_by_group_page": None, "settled_by": None}
    return {**base, **more}


def run_of(*ids):
    return {"judgements": {"group_parts": [entry(i) for i in ids]}}


def parts_question(number, asked=ASKED, qid=None, **kw):
    mandatory = {"kind": "group_parts", "id": number, "asked": list(asked),
                 "listed": [f"id {i}: una parte" for i in asked]}
    return question(qid or f"g{number}", ["ABC"[turn_of("group_parts", number)]], mandatory=mandatory, **kw)


def codes(questions, run):
    return [p.code for p in check_structure(record(questions=questions), run, None)
            if p.code.startswith(("mandatory", "too_many", "group_part"))]


def test_a_run_with_parts_has_three_questions_one_for_each_auditor():
    assert MANDATORY_KINDS["group_parts"] == "group_parts"
    assert mandatory_items(run_of(*ASKED)) == [("group_parts", n) for n in (1, 2, 3)]
    assert mandatory_items(run_of()) == []
    assert [turn_of("group_parts", n) for n in (1, 2, 3)] == [1, 2, 0]
    found = asked_about(run_of(*ASKED), "group_parts", 2)
    assert found["asked"] == ASKED and "PDF p. 5" in found["listed"][0]
    assert asked_about(run_of(), "group_parts", 1) is None


def test_the_three_are_outside_the_cap_and_each_is_needed():
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    every = [parts_question(n) for n in (1, 2, 3)]
    assert codes([*ten, *every], run_of(*ASKED)) == []
    assert codes([*ten, *every[1:]], run_of(*ASKED)) == ["mandatory_missing"]


def test_a_part_recorded_after_the_panel_was_asked_of_nobody():
    every = [parts_question(n) for n in (1, 2, 3)]
    assert codes(every, run_of(1, 2, 3)) == ["group_part_not_asked"] * 3


def test_the_pages_of_a_part_are_all_it_cites_in_the_report():
    part = entry(1, figures={"shares": {"page": 2}, "issued": {"page": 9}, "price": {"page": 2}},
                 definition_page=7, settled_by={"page": 9})
    assert cited_pages(part) == [2, 7]  # «issued» is a page of the second PDF, not of the report


def removal(monkeypatch, tmp_path, questions, run):
    """What ``check_record`` asks of the run: the earlier steps, tested elsewhere, pass."""
    for module, name in ((interrogation, "check_structure"), (interrogation, "check_answers"),
                         (verbatim, "check_verbatim")):
        monkeypatch.setattr(module, name, lambda *a: [])
    note = "## 10. Lo que no sé\n\nLa parte no se sostiene.\n"
    found = interrogation.check_record(record(questions=questions), run, note, "", tmp_path)[1]
    return [p.code for p in found]


def test_a_part_the_judge_does_not_support_is_removed(monkeypatch, tmp_path):
    bad = [{"answer": "a", "outcome": "sostenida", "verdict": "no_respaldada", "reason": "r",
            "falls": [2], "evidence": []}]
    first = parts_question(1, rounds=bad * 2, withdrawn="La parte no se sostiene.")
    assert "group_part_not_removed" in removal(monkeypatch, tmp_path, [first], run_of(*ASKED))
    assert "group_part_not_removed" not in removal(monkeypatch, tmp_path, [first], run_of(1))


def test_the_parts_that_fell_move_no_share_count():
    fell = [{"answer": "a", "outcome": "sostenida", "verdict": "no_respaldada", "falls": [1],
             "evidence": []}]
    run = {**run_of(2), "removed_measures": [{"id": 1, "group": "debt", "measure": "diluted_shares",
                                              "fiscal_year": 2025}],
           "removed_share_counts": [
               {"id": 4, "cross_check": {"basis": "printed:diluted_shares", "fiscal_year": 2025}}]}
    from valor.interrogation import _counts_of_fallen_shares

    assert _counts_of_fallen_shares({"questions": [parts_question(1, rounds=fell)]}, run) == set()
```

(Give the rounds the fields `check_shape` asks, as `interrogation_support.question` builds them.)

And, in the same file, the answers already judged once a part is gone (`sha256_file` and `_evidence_problem`
added to the imports, from `valor.runfile` and `valor.interrogation`):

```python
def test_a_figure_of_the_table_that_went_with_its_parts_still_backs_an_answer(tmp_path):
    item = {"kind": "valor", "ref": "parts.times"}
    run = {"references": {}, "judgements": {}}
    assert _evidence_problem(item, run, tmp_path, {})  # never there: refused
    assert _evidence_problem(item, {**run, "removed_group_parts": [entry(1)]}, tmp_path, {}) is None
    other = {"kind": "valor", "ref": "revenue", "year": 2025}
    assert _evidence_problem(other, {**run, "removed_group_parts": [entry(1)]}, tmp_path, {})


def test_the_page_of_a_removed_part_still_backs_a_quotation(tmp_path):
    page = tmp_path / "group-part-1.txt"
    page.write_text("[PDF p. 5]\nShares of the part in issue at the close of the year 1,000,000\n",
                    encoding="utf-8")
    old = entry(1, text_path=str(page), text_sha256=sha256_file(page))
    item = {"kind": "cita", "source": "group-part-1", "locator": "",
            "quote": "Shares of the part in issue at the close"}
    run = {"references": {}, "judgements": {}, "documents": [], "snapshots": [], "removed_group_parts": [old]}
    assert _evidence_problem(item, run, tmp_path, {"_scratch": str(tmp_path)}) is None
```

In `tests/test_parts_acceptance.py`, after `test_prosegur_2025_gets_its_table` (the imports gain
`from valor.runfile import sha256_file` and `from valor.store import Document, Store`):

```python
def test_the_copy_of_the_auditors_holds_the_pages_of_each_part_and_the_subsidiary(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    report = root / "cash-annual-report.txt"  # a filing of the subsidiary, as `valor documents` stores one
    report.write_text("Annual report of Prosegur Cash\n", encoding="utf-8")
    url = "https://example.com/cash-annual-report.xhtml"
    store = Store(root / "valor.sqlite")
    store.upsert_document(Document(url, f"lei:{CASH}", "web", str(report), str(report),
                                   sha256_file(report), "2026-10-31"))
    store.close()
    folder = root / "analysis"  # the copy goes outside the folder of the note
    run(capsys, root, "report-tables", PSG, "--run", str(folder / "run.json"))
    written = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    assert url in [d["url"] for d in written["documents"]]
    note = folder / "note.md"
    note.write_text("{{valor-table:summary_figures}}\n\n### Las partes y lo que paga el precio\n\n"
                    "{{valor-table:sum_of_parts}}\n", encoding="utf-8")
    for command in ("render-note", "check-note"):  # the copy asks for a note that passed
        run(capsys, root, command, str(note), str(folder / "run.json"))
    run(capsys, root, "audit-copy", str(note), str(folder / "run.json"), "--out", str(root / "copy"),
        "--store", str(root / "valor.sqlite"))
    pages = (root / "copy" / "sources" / "group-part-1.txt").read_text(encoding="utf-8")
    assert "545,026,866" in pages
    assert str(root / "passages.pdf") not in (root / "copy" / "run.json").read_text(encoding="utf-8")
```

(Take the arguments of `audit-copy` from `tests/test_audit_copy.py`, and the file names of the copy too.)

And in the same file:

```python
def test_a_removed_part_leaves_the_table_and_stays_in_the_run(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    for ident in (1, 2, 3, 4):
        run(capsys, root, "group-part", PSG, "remove", str(ident))
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    assert "sum_of_parts" not in out["tables"]
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in written["removed_group_parts"]] == [1, 2, 3, 4]
```

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_interrogation_parts.py tests/test_parts_acceptance.py -q`
Expected: FAIL, `KeyError: 'group_parts'`.

- [ ] **Step 3: `interrogation.py`, the kind**

```python
MANDATORY_KINDS = {"override": "overrides", "basis_reading": "basis_readings",
                   "share_count": "share_counts", "own_cash": "own_cash", "company_kind": "company_kind",
                   "printed_measures": "printed_measures", "group_parts": "group_parts"}
FROZEN = ("company_kind", "printed_measures", "group_parts")
NUMBERS = {"company_kind": (1,), "printed_measures": (1, 2, 3), "group_parts": (1, 2, 3)}
TURN_OFFSET = {"override": 0, "basis_reading": 1, "share_count": 2, "own_cash": 1, "company_kind": 2,
               "printed_measures": 0, "group_parts": 1}
# The kinds whose questions list records: two of one item may ask of different ones.
OF_RECORDS = ("printed_measures", "group_parts")
PART_METHODS = {"market": "precio de mercado", "appraised": "tasación",
                "stated": "valor declarado por la empresa", "book": "en libros"}


def _ids_of(kind: str, found: list[dict[str, Any]]) -> set[int]:
    """The numbers of the questions the run asks of a kind."""
    if kind == "printed_measures":
        return {GROUPS.index(item["group"]) + 1 for item in found}
    if kind == "group_parts":
        return set(NUMBERS[kind]) if found else set()
    return {item["id"] for item in found}
```

`mandatory_items` becomes:

```python
    return [(kind, ident) for kind, key in MANDATORY_KINDS.items()
            for ident in sorted(_ids_of(kind, found[key]))]
```

For the lines the judge reads:

```python
def _listed_part(entry: dict[str, Any]) -> str:
    figure = ("acciones por precio" if entry.get("value") is None
              else f"{entry['value']} {entry.get('currency')}")
    pages = ", ".join(map(str, cited_pages(entry)))
    return (f"id {entry['id']}: {entry['name']}, {PART_METHODS[entry['method']]}, {figure}, ejercicio "
            f"{entry['fiscal_year']}, PDF p. {pages}")
```

In `asked_about`, before `records = _of_group(found, ident)`:

```python
    if kind == "group_parts":
        records = sorted(found, key=lambda e: e["id"])
        return ({"asked": [e["id"] for e in records], "listed": [_listed_part(e) for e in records]}
                if records and ident in NUMBERS[kind] else None)
```

`_overlap`: `if kind in OF_RECORDS:`. `_not_asked`:

```python
def _not_asked(run: dict[str, Any], item: tuple[str, int], questions: list[dict[str, Any]], auditor: str,
               where: str) -> list[Problem]:
    """What the run has of a group or of the parts, or the kind it says, that no question of it asked:
    recorded or answered after the panel."""
    kind, ident = item
    found = judgements_of(run)[MANDATORY_KINDS[kind]]
    way = (f"make a copy with `valor audit-copy ... --follow-up`, give auditor {auditor} the mandatory "
           f"question {kind} {ident}, collect its return, add the question to the record and answer it")
    if kind == "company_kind":
        now = _pair(found[0])
        if any(q["mandatory"]["asked"] == now for q in questions):
            return []
        return [Problem("company_kind_not_asked", where,
                        f"no auditor was asked about the kind the run says ({now['kind']}, "
                        f"{now['also']}): {way}")]
    records = found if kind == "group_parts" else _of_group(found, ident)
    code, noun = (("group_part_not_asked", "part") if kind == "group_parts"
                  else ("printed_measure_not_asked", "printed measure"))
    seen = {i for q in questions for i in q["mandatory"]["asked"]}
    return [Problem(code, where, f"no auditor was asked about {noun} {e['id']}: {way}")
            for e in records if e["id"] not in seen]
```

The message `mandatory_unknown` adds «and the parts are 1, 2 and 3».

- [ ] **Step 4: `interrogation.py`, falls, removal and section 11**

```python
def _has_falls(item: Any) -> bool:
    """A group of printed measures, or the first question of the parts: the judge names those that fail."""
    return isinstance(item, dict) and (item.get("kind") == "printed_measures"
                                       or (item.get("kind") == "group_parts" and item.get("id") == 1))
```

`_fallen_problems` uses `of_group = _has_falls(item)` and its messages end «or on the first question of the
parts». `_moot` reads `item.get("kind") in OF_RECORDS`. `_counts_of_fallen_shares` looks only at the falls of
the printed measures, whose ids are another series:

```python
    fallen = {i for q in record["questions"] if isinstance(q.get("mandatory"), dict)
              and q["mandatory"].get("kind") == "printed_measures" for i in _falls(q)}
```

`SHOWN_KIND["group_parts"] = "las partes"`; `REMOVE_COMMAND["group_parts"] = "valor group-part <company>
remove"`; `NOT_REMOVED["group_parts"] = "group_part_not_removed"`; `CITED_PAGES["group-part"] = "la página
citada para una parte"`; `PAGE_SOURCES["group-part"] = "group_parts"`. In the last loop of `check_record` (the one
that calls `_still_recorded`), before the `printed_measures` branch:

```python
        if item and item["kind"] == "group_parts":
            if item["id"] == 1:  # the other two withdraw a reading, never a record
                problems.extend(_still_recorded(q, finals[q["id"]][0], judged["group_parts"]))
            continue
```

and in `_still_recorded` the message names the noun by kind (`"part" if item["kind"] == "group_parts" else
"printed measure"`).

`cited_pages` and `page_source_text`:

```python
def cited_pages(entry: dict[str, Any]) -> list[Any]:
    if isinstance(entry.get("figures"), dict):  # a part of a sum: every page of its report it stands on
        other = {"issued"} if entry.get("settled_by") else set()
        pages = [p.get("page") for role, p in entry["figures"].items() if role not in other]
        pages += [entry.get("definition_page"), entry.get("other_class_page"),
                  entry.get("created_by_group_page")]
        found = [page for page in pages if page is not None]
        return sorted(set(found)) if all(type(page) is int for page in found) else found
    # from here, the function as it is (a count, an own cash, a printed measure)


def page_source_text(pdf: Path, entry: dict[str, Any]) -> str:
    """The text a judgement's source holds: its page, or each of its pages under its number; a part whose
    number of shares in issue is in a later report holds that page too."""
    part = isinstance(entry.get("figures"), dict)
    if len(cited_pages(entry)) == 1 and not isinstance(entry.get("printed"), list) and not part:
        return pdf_text.page_text(pdf, entry.get("pdf_page"))
    texts = [f"[PDF p. {page}]\n{pdf_text.page_text(pdf, page)}" for page in cited_pages(entry)]
    if part and (settled := entry.get("settled_by")):
        other = Path(str(settled.get("pdf_path") or ""))
        if sha256_file(other) != settled.get("pdf_sha256"):
            raise OSError("the second PDF is not the one the record was made from")
        texts.append(f"[second PDF p. {settled['page']}]\n{pdf_text.page_text(other, settled['page'])}")
    return "\n".join(texts)
```

- [ ] **Step 5: the judge, the copy and the documents**

`judgebrief.py`: the heading of the listed lines is

```python
        heading = "Parts asked" if item.get("kind") == "group_parts" else "Measures asked"
        parts.insert(3, f"## {heading}\n\n" + "\n".join(f"- {line}" for line in item["listed"]))
```

`value-judge.md`, after the paragraph of «Measures asked»:

```markdown
A brief with a section «Parts asked» is a question on the parts of a sum. Open the pages of every part it
lists (`sources/group-part-<id>.txt`). On the first question only, when your verdict is `no_respaldada`, add
`falls` as above with the ids of the parts that do not stand. A value the company declares itself is its own
word: ask who values it, and what a sale or a flotation gave since.
```

`auditcopy.py`: `PAGE_JUDGEMENTS` adds `"group_parts": ("group-part", "group part")`. In `point_page`,
`kept` also drops the path of the second PDF:

```python
        if kept.get("settled_by"):
            kept["settled_by"] = {k: v for k, v in kept["settled_by"].items() if k != "pdf_path"}
```

In `_forget_paths`, beside the other tables:

```python
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'group_part'").fetchone():
            db.execute("UPDATE group_part SET pdf_path = 'sources/group-part-' || id || '.txt'")
            db.execute("UPDATE group_part SET settled_by = json_set(settled_by, '$.pdf_path', '') "
                       "WHERE settled_by IS NOT NULL")
            db.execute("UPDATE group_lender SET pdf_path = ''")
```

`cli.cmd_report_tables`: the filings of each subsidiary are sources of the note too (question 1 says to read
its report):

```python
    if "parts" in analysis:
        known = {d["id"] for d in documents}
        for ref in sorted({r.from_company for r in group_parts if r.from_company}):
            sub = _analysable(ctx, ref)
            for found in document_entries(_documents(ctx, sub)):
                if found["id"] not in known:
                    known.add(found["id"])
                    documents.append(found)
```

**The removed records.** In `cli.cmd_report_tables`, the records are read with the removed ones and only the
active ones make the block:

```python
    all_parts = parts.group_parts_for(ctx.store, company.company_id, include_removed=True)
    records_of_parts = [r for r in all_parts if r.removed_at is None]
```

and `made_run = build_run(...)` gets, after `removed_measures=...`,
`removed_group_parts=[r.as_entry() for r in all_parts if r.removed_at is not None],` (the call has the name the
code gives it). In `runfile.py`, the function that builds the run takes
`removed_group_parts: list[dict[str, Any]] | None = None` and writes, beside `removed_measures`:

```python
            **({"removed_group_parts": removed_group_parts} if removed_group_parts else {}),
```

In `interrogation._evidence_problem`, the `valor` branch, before the `return` of the `RefError`:

```python
            # the parts that fell took the table and its figures with them: the answers already judged stand
            if ref.startswith("parts.") and run.get("removed_group_parts"):
                return None
```

and in the `cita` branch, after the block of the removed printed measures:

```python
        if source is None and run.get("removed_group_parts"):
            gone = {"judgements": {"group_parts": run["removed_group_parts"]}}
            source = _judgement_page(gone, str(item.get("source")),
                                     cache.setdefault("_removed_parts", {"_scratch": cache["_scratch"]}))
```

In `auditcopy._pointing_at`, after the lines of `removed_measures`:

```python
    if removed := run.get("removed_group_parts"):
        run = {**run, "removed_group_parts": [point_page("group_parts", e) for e in removed]}
```

and in the function that makes the copy, the loop over `run.get("removed_measures", [])` covers both lists:

```python
        for key, gone in (("printed_measures", "removed_measures"), ("group_parts", "removed_group_parts")):
            for entry in run.get(gone, []):  # an answer already judged may stand on one
                try:
                    name = _count_name(entry, key)
                    hashes[name] = _copy_count_page(entry, texts, seen, key)
                except AuditCopyError:
                    pass  # its PDF is gone or odd: nothing of it travels
```

**The three auditors** (`value-auditor-fable.md`, `-opus.md`, `-sonnet.md`, the same three changes in each):
after the sentence of the pages of each printed measure,

```markdown
for each part of `judgements.group_parts`, the text of the pages it cites (`sources/group-part-<id>.txt`,
its `text_path`),
```

in the JSON of the answer, the list of kinds ends `...|company_kind|printed_measures|group_parts`; and after
the paragraph of the groups of printed measures:

```markdown
The parts of a sum (`group_parts`) are three questions, each for one auditor, on all the entries of
`judgements.group_parts`: 1, is each part what its name says, on that date, and not in another line too (name
those that fail); 2, what does the table leave out that lowers or raises the rest; 3, what would a reader
wrongly conclude from it.
```

In `tests/test_skill_agents.py`, `wanted` gets:

```python
              "group_parts": "The parts of a sum (`group_parts`) are three questions, each for one auditor",
```

`contract.toml`: add `group_part_not_asked` and `group_part_not_removed` to the codes of
`[findings.interrogation]`, and `"judgements.group_parts"` to the list `run` of `[vocabulary]`, after
`"judgements.printed_measures"` (the auditors name it).

- [ ] **Step 6: green, mutations, commit**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_interrogation_parts.py tests/test_parts_acceptance.py tests/test_interrogation_real_estate.py tests/test_interrogation_printed.py tests/test_audit_copy.py tests/test_skill_agents.py tests/test_skill_contract.py tests/test_report_baseline.py -q`
Expected: PASS.

```bash
git add src tests plugin tools/mutations.toml
git commit -m "feat: three questions about the parts, and their pages in the auditors' copy"
```

**Mutations:**

```toml
[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "return set(NUMBERS[kind]) if found else set()"
new = "return set()"
tests = ["tests/test_interrogation_parts.py"]
note = "the parts are never asked about"

[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "other = {\"issued\"} if entry.get(\"settled_by\") else set()"
new = "other = set()"
tests = ["tests/test_interrogation_parts.py"]
note = "a page of the second PDF read in the report"

[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "and q[\"mandatory\"].get(\"kind\") == \"printed_measures\" for i in _falls(q)}"
new = "for i in _falls(q)}"
tests = ["tests/test_interrogation_parts.py"]
note = "a fallen part takes a share count with it"

[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "if ref.startswith(\"parts.\") and run.get(\"removed_group_parts\"):"
new = "if False:"
tests = ["tests/test_interrogation_parts.py"]
note = "an answer on a removed part blocks the note for ever"

[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "if source is None and run.get(\"removed_group_parts\"):"
new = "if False:"
tests = ["tests/test_interrogation_parts.py"]
note = "the page of a removed part backs nothing"

[[mutation]]
task = "sotp-11"
file = "src/valor/interrogation.py"
old = "if item[\"id\"] == 1:  # the other two withdraw a reading, never a record"
new = "if False:"
tests = ["tests/test_interrogation_parts.py"]
note = "a part that fell stays in the sum"
```

---

### Task 12: the skill, the versions and the two cases that close the phase

**Files:**
- Create: `plugin/skills/value-analyst/references/sum-of-parts.md`
- Modify: `plugin/skills/value-analyst/SKILL.md`, `templates/note.md`, `references/research.md`,
  `references/interrogation.md`, `references/pdf.md`, `contract.toml`
- Modify: `plugin/.claude-plugin/plugin.json`
- Test: `tests/test_skill_contract.py` (one test more; `test_the_values_the_skill_gives_are_the_engine_s_own`
  learns the second `--method`), `tests/test_parts_acceptance.py`

**Interfaces:**
- Consumes: everything above. Produces nothing for the engine.

- [ ] **Step 1: write the failing tests**

Append to `tests/test_skill_contract.py`:

```python
def test_the_skill_teaches_the_sum_of_the_parts():
    guide = (SKILL / "references" / "sum-of-parts.md").read_text(encoding="utf-8")
    main_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    note = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
    assert "references/sum-of-parts.md" in main_text
    assert "### Las partes y lo que paga el precio" in note and "{{valor-table:sum_of_parts}}" in note
    research = (SKILL / "references" / "research.md").read_text(encoding="utf-8")
    assert "`partes.valoracion`" in research
    for command in ("valor group-part", "valor gaps", "valor report-tables"):
        assert command in guide, command
    from valor.notecheck import PARTS_HEADING

    assert PARTS_HEADING.search(note)
```

`--method` is now an option of two commands, so in `test_the_values_the_skill_gives_are_the_engine_s_own` its
values are the two lists. Add the import `from valor import parts`, and replace the loop over `wanted`:

```python
    wanted = {"--method": set(METHODS) | set(parts.METHODS), "--tier": set(TIERS),
              "--sign": {str(c) for c in sign.choices}}
    whole = {"--method": [set(METHODS), set(parts.METHODS)]}  # one list of values for each command
    seen = {key: re.findall(rf"{key} ([^\s\]]+)", text) for key in wanted}
    for key, values in wanted.items():
        assert seen[key], key
        for given in seen[key]:
            named = set(given.split("|"))
            assert named <= values, (key, given)
            if "|" in given:  # a list of the values is the whole list
                assert named in whole.get(key, [values]), (key, given)
```

Case 6 of the spec (Pluxee: segments that are one business, associates that give zero, nothing recorded) in
`tests/test_parts_acceptance.py`. The figures are synthetic: the engine reads no segments.

```python
PLX = "529900PLUXEETEST0093"
PLUXEE = lines(
    PLX,
    {"Revenue": 1_287_000, "ProfitLossFromOperatingActivities": 371_000, "ProfitLoss": 200_000,
     "ProfitLossAttributableToOwnersOfParent": 195_000,
     "ProfitLossAttributableToNoncontrollingInterests": 5_000,
     "CashFlowsFromUsedInOperatingActivities": 400_000},
    {"Assets": 3_000_000, "EquityAndLiabilities": 3_000_000, "Equity": 600_000,
     "EquityAttributableToOwnersOfParent": 590_000, "NoncontrollingInterests": 10_000,
     "Liabilities": 2_400_000, "CashAndCashEquivalents": 900_000, "Goodwill": 500_000,
     "InvestmentAccountedForUsingEquityMethod": 0})


def test_a_company_with_nothing_recorded_keeps_its_report_byte_for_byte(capsys, tmp_path):
    """Acceptance 6 (Pluxee): the engine offers nothing on its own, and the answer about lenders alone moves
    nothing."""
    seed(capsys, tmp_path, PLX, PLUXEE)
    first = run(capsys, tmp_path, "report-tables", PLX, "--run", str(tmp_path / "a.json"))
    assert "sum_of_parts" not in first["tables"]
    a = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert "group_parts" not in a["judgements"] and "sum_of_parts" not in a["required"]
    assert not [r for r in a["references"] if r.startswith("parts.")]
    pdf = str(make_pdf(tmp_path / "passages.pdf", PAGES))
    run(capsys, tmp_path, "group-part", PLX, "lender", "none", "--pdf", pdf, "--page", "1",
        "--quote", NO_LENDER)
    assert run(capsys, tmp_path, "report-tables", PLX)["tables"] == first["tables"]
```

The byte-for-byte proof over real companies is `tests/test_report_baseline.py`.

Case 9 (refused inputs) is one test each, written with the task that refuses it:

| Refused input or small case | Test |
|---|---|
| Printed net debt for `D` | no option takes it; Task 7 `test_prosegur_2025` computes 723,576 from the lines |
| The same part twice | Task 5 `test_the_same_part_is_recorded_once` |
| «valdría 3 € por acción» | Task 10 `test_a_value_per_share_of_the_sum_of_the_parts_is_a_verdict` |
| A middle figure in prose | `check-note` today (`uncited_number`): a figure that is not in the run |
| Adjusted profit with «Veces» | Task 7: `times` comes from the EBIT line only; the adjusted one is its own line |
| A multiple as a method; value in use as `stated` | Task 5 (`METHODS`), Task 5 `group_part_value_in_use` |
| A price of another date | Task 5 `group_part_date_not_close` |
| Swapped names, same PDF as second document | Task 6 `shares_under_two_names` |
| Goodwill of a subsidiary, counted twice or unknown | Task 6, Task 7 `part_goodwill_not_known` |
| Rest of 4 and of 0 | Task 7 |
| Part larger than its balance line | Task 5 `group_part_too_large` |
| Another closing date | Task 6 `group_part_from_other_date` |
| Untagged lease | Task 1, Task 7 |
| `Equity` as `E` with a minority row | Task 7 `part_equity_not_tagged` |
| `--kind` in a PDF import; an offshore seat | Task 3, Task 4 |
| No records: same report | above |

Name each test of the table as it was really written; if a row has no test, write it now.

- [ ] **Step 2: see them fail**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_skill_contract.py tests/test_parts_acceptance.py -q`
Expected: FAIL, no `references/sum-of-parts.md`.

- [ ] **Step 3: `references/sum-of-parts.md`**

```markdown
# The sum of the parts

For a group that owns things with a value of their own, stated by someone outside the session: a listed
subsidiary or stake, a property with an appraisal, a stake that the audited accounts carry at fair value. It
says what the price of the shares pays for the rest of the group. It is not a value per share and not a
target.

## 1. Whether to do it

`valor gaps <company>`: `may_hold_a_part` lists the balance lines that could hold a part. Read the segment
note and the note of investments of the annual report.

- A property company: its net asset value is its sum of the parts. Do nothing here.
- A fund (the report calls it an alternative investment fund, a UCITS or an investment trust, a manager
  outside the group runs it for a fee, or holders redeem at net asset value): stop, as with any fund.
- A holding (most of its value is stakes in other companies): the engine does not take it yet. Say so to
  Josemi.
- Segments that are one business in several countries, or no part with a value from outside: record nothing
  and give the reason in «Lo que no sé».
- Lines in `may_hold_a_part` and nothing recorded: the reason goes in «Lo que no sé».

## 2. Lenders first

Before the first part, with the passage of the segment note that says it:

    valor group-part <company> lender none --pdf <report.pdf> --page <N> --quote "<passage>"

`lender material` if the group consolidates a bank, an insurer or a lending or leasing business that matters:
its debt is customers' money and there are no parts (`financial_part_consolidated`). `lender unknown` if the
report does not let you say. The note's `[juicio: limite.financiera_cautiva=...]` agrees with it: `none` goes
with `no_material`, `unknown` with `no_lo_se`.

## 3. The owner's market value

    valor group-part <company> --self --fiscal-year <Y> --method market --shares <N> --treasury <N> \
        --price <N> --pdf <report.pdf> --page <N> --quote "<shares>" --quote "<treasury>" --quote "<price>" \
        --reason "<why>"

A company with several classes prints its market value: `--value` instead of shares and price. A figure on
another page is written `<N>@<page>`, and with its scale `<N>@<page>:millions`. The price is the close of the
last day of the fiscal year, as the report prints it: a price of another date, an average or «at the date of
exercise» is refused (`group_part_date_not_close`).

## 4. Each part

One command per part, `valor group-part <company> --name "<name as the report calls it>"`, with its quotations
and pages.

- `--method market`: the listed price at the close times the shares owned, or that product as printed.
- `--method appraised`: property valued by an independent appraiser; never value in use.
- `--method stated`: a fair value the company gives in its audited accounts for that day, with no price for
  those same shares. Value in use of an impairment test and «strategic value» are not one
  (`group_part_value_in_use`).
- `--method book`: named and nothing else; it never changes the sum.
- `appraised` and `stated` ask for `--definition` and `--definition-page`: who valued it, how, and the level
  of fair value.
- `--held associate`, `financial` or `property`: `--carrying` with what the balance sheet has for it, and
  `--less` for a printed amount to take off.
- `--held consolidated`: `--from <company>` with a listed subsidiary already fetched, `--share`, and the
  goodwill the group carries for it, `--group-goodwill`, or `--created-by-group` with the passage that says
  the group founded it and `--created-by-group-page`. Never both, and never by guess.
- A price of another class of share: `--other-class` with the passage and `--other-class-page`.
- `--adjusted` and `--adjusted-name`: the company's own adjusted profit, on the owner and on each
  subsidiary; it is printed beside the profit, never instead of it.

Never record: a multiple, a discounted cash flow, a sum of the parts or a target of an analyst, a figure of
the press, a target of management.

## 5. Refusals

What `valor group-part` answers, and what to do:

- `shares_under_two_names`: the report prints that number of shares under another name too. Get the part's
  own report or its exchange's page and pass `--settled-by`, `--settled-quote` and `--issued`.
- `group_part_shares_against_stake`: shares over shares issued is not the stake. One of the three is of
  another part.
- `group_part_from_not_stored`, `group_part_from_other_date`, `group_part_from_other_currency`: fetch the
  subsidiary, or leave it out and say why in «Lo que no sé».
- `stale_data`: fetch the company again.

To undo one: `valor group-part <company> remove <id>`.

## 6. The note

`valor report-tables <company> --run <run file>` makes the table `sum_of_parts`. In section 4, under
«### Las partes y lo que paga el precio», the table and one paragraph: what the price pays for the rest, in
times its profit, which parts carry it and on whose word, and what the closing lines of the table leave out.
No value per share, no discount that the table does not print, no middle figure. Mark
`[juicio: partes.valoracion=<favorable|desfavorable|mixta|no_lo_se>; fuentes: <ids>]`.
```

Check every option against `cli.build_parser` and every code against `contract.toml`: the test of the skill
says which is wrong.

- [ ] **Step 4: the files that point at it**

`SKILL.md`, at the end of step 5 of the workflow («The figures»), before step 6:

```markdown
   - **A group with parts of their own.** If the company is not a property one and owns a listed subsidiary,
     a listed stake, an appraised property or a stake at fair value, follow `references/sum-of-parts.md` before step 7:
     the answer about lenders first, then each part with `valor group-part`, or nothing and the reason in
     «Lo que no sé».
```

and in step 7 add «a run with no table `sum_of_parts` takes the heading and its hole out of the note».

`templates/note.md`, between the paragraph that follows `{{valor-table:market}}` and `### Último periodo`:

```markdown
### Las partes y lo que paga el precio

{{valor-table:sum_of_parts}}

<<Qué paga el precio por el resto del grupo, a cuántas veces su resultado, qué partes pesan y de quién es su valor, y qué deja fuera la cuenta. Sin cifra por acción ni cifra intermedia. Si el run no tiene la tabla, fuera este apartado entero.>> [juicio: partes.valoracion=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]
```

`research.md`, after the line of the real estate judgements in section 4:

```markdown
- `partes.valoracion` (a run with parts only): `favorable`, `desfavorable`, `mixta`, `no_lo_se`. With parts,
  `limite.financiera_cautiva` is compulsory too and agrees with the answer given to `valor group-part`.
```

`interrogation.md`, in section 2, after the paragraph on the printed measures:

```markdown
With parts in the run (`judgements.group_parts`) there are three more mandatory questions, `"mandatory":
{"kind": "group_parts", "id": 1}`, 2 and 3, asked by auditor B, C and A:

1. Is each part what its name says, on that date, and not in another line too? Read its own report, its
   goodwill included.
2. What is still at book or outside, and does it change the reading? Debt, guarantees and minorities inside
   the parts; taxes; what management says of selling.
3. What would the reader wrongly conclude? Who controls the group, what has the discount been in past years,
   who could close it, and is the profit of the rest a normal year?

Every value the company declares itself is attacked: who values it, and what a sale or a flotation gave since.
`valor audit-return` writes what was asked, as with the printed measures. The pages of a part are in each copy
as `sources/group-part-<id>.txt`, quoted with `"source": "group-part-<id>"`. Only the first question has
`falls`: the parts the judge does not support are removed.
```

`pdf.md`, in section 6 (Import): one paragraph saying that a company whose statements look like a holding's is
not stored until `--kind general` with `--kind-reason` (or stops, if it is a fund), and that an issuer seated
offshore needs `--listed-quote` and `--listed-page` with the passage that names its European market (Tasks 3
and 4 give the codes: copy them from `contract.toml`).

`contract.toml`: `version` to the next free number (`2026.10` today; check after the merge of
`fix/unread-borrowings`); `[commands.gaps]` gains `"may_hold_a_part", "group_parts", "lender"` in
`optional_reads`, and `[vocabulary]` a list for the values the guide writes alone (the engine's `METHODS`,
`HELD` and `LENDER` of `parts.py`):
`parts = ["market", "appraised", "stated", "book", "consolidated", "associate", "financial", "property",
"none", "material", "unknown"]`. `plugin.json`: `0.6.0`.

- [ ] **Step 5: green, ruff, commit; then the whole suite**

Run: `PYTHONPATH=$PWD/src .venv/bin/python -m pytest tests/test_skill_contract.py tests/test_parts_acceptance.py tests/test_report_baseline.py -q && .venv/bin/ruff check src tests`
Expected: PASS.

After the commit the controller runs the whole suite as the Global Constraints say, with the three golden
gates, and `tools/mutate.py --task sotp-1` up to `sotp-11`: every mutant killed.

```bash
git add plugin tests
git commit -m "docs: teach the sum of the parts in the skill; plugin 0.6.0"
```

No mutation rows: nothing of the engine changes here.

---

## Review focus

Ordered by what would hurt the reader most if it were wrong.

1. **A discount or a value where the spec forbids it** (`report.parts_tables`, `metrics/parts.compute`):
   «Descuento» only when the rest is small and the sum positive; no per-share figure anywhere; a part with an
   unknown figure leaves the sum unknown, never smaller.
2. **Debt counted as zero** (`total_leases`, Task 1; `_net_debt` of each subsidiary, Task 7): an unread borrowing
   must reach the parts as a gap. Recheck after `fix/unread-borrowings`.
3. **The page checks of `valor group-part`** (Tasks 5 and 6): the date of the close, the units, the three
   factors, the second name. Try each with a real report from `~/.cache/sotp`.
4. **Byte for byte** for every company with no records: `test_report_baseline.py`, and no new key in its
   `analysis`, run or references.
5. **The stored versions**: a store made before SCHEMA_V10 and V11 opens, and a company fetched before the new
   mapping answers `stale_data` where the parts need `balance_signs`.
6. **The audit copy** carries no path of the analyst's machine (`group_part`, `group_lender`, `settled_by`).

## Later phases

Not written here; nothing in these tasks closes them.

- **Phase 2, the kind `holding`**: `KINDS` and `--kind holding` stop answering `kind_not_ready`; the `nav`
  basis `holding` with a definition instead of an appraiser; the passage for a difference with the company's
  net asset value (`check-note`); the holding's last rows of `sum_of_parts`; the parts of a holding use the
  same `group_part` rows (`held` has no holding-only value).
- **Phase 3, peers**: `segment_line` and `segment_peers` are new tables beside `group_part`; a `book` part is
  already the way to take a part out of a segment; `compute` returns `shows_discount`, which phase 3 sets
  when every segment has a value; the fourth question is `group_parts` id 4 (`NUMBERS`).
- **Phase 4, «Hoy»**: a second column of `sum_of_parts`. Each part keeps its `shares` and its price apart, so
  a price of another day can replace the printed one.

## Conflicts with the spec

Each with what the plan does. To be settled by the owner of the spec.

1. **The chart has no line for investment property nor for non-current financial assets**, so «a part larger
   than its balance line» and the line «Siguen en libros» cannot be read from the facts. The plan stores two
   tags at fetch (`detail["balance_signs"]`, Task 2) and falls back to what is left of total assets.
2. **The arithmetic needs figures the table of options of B does not list**: shares issued, treasury shares,
   the company's adjusted profit and its name, the quotation of the second document. The plan adds `--issued`,
   `--treasury`, `--adjusted`, `--adjusted-name`, `--settled-quote` (decision P7).
3. **«The checks and the options of `printed-measure`»**: `--effect`, `--basis`, `--appraiser`, `--holders`,
   `--later` and `--measure` have no meaning for a part; `group_part` is a table of its own.
4. **«A fourth group, `parts`, at the end of `GROUPS`»**: `GROUPS` are groups of printed measures with one
   question each. The plan makes a mandatory kind of its own with three ids (decision P11).
5. **`--kind property_owner` or `developer` in `pdf-import`, «As today»**: today `pdf-import` has no `--kind`.
   The plan answers those two with `kind_refused` and leaves the kind to `valor fetch` (decision P6).
6. **`segments_one_business` and `no_valued_part`** cannot be codes of the engine in phase 1, which knows
   nothing of segments: the session answers them in «Lo que no sé».
7. **`check-note` and «the new phrases of `VERDICT`»**: `check-note` does not run `VERDICT` today,
   `check-delivery` does (E says `delivery.py`). The plan leaves it there.
8. **«A difference with the company's net asset value has a passage»** needs the net asset value of the
   company, which a `general` one does not give the engine until phase 2. Left for phase 2.
9. **The check of equity against the group's own figure** (case 1, 220.1) has no option that records it: it is
   left to the auditors (question 1).
10. **Acceptance 9, «Prosegur Cash's 468.2 added on top of its equity: refused»**: no option takes a ready sum,
    so there is nothing to refuse. The engine takes off the goodwill the subsidiary has (467.8) and adds only the
    difference; Task 7 tests that figure and the untagged case.
11. **A sentence of `fix/unread-borrowings` stops being true.** The reason of `lease_liabilities_not_tagged`
    ends «con lo que hay hoy ese importe no se puede anotar a mano, así que el hueco se queda», and Task 1 lets
    it be recorded. The sentence is in the frozen reports (Diageo, Unilever) and pinned by
    `tests/test_unread_borrowings.py::test_the_lease_reason_is_plain_spanish`: rewriting it moves reports of
    companies with no records, which this plan may not. Proposal: cut that last clause in
    `fix/unread-borrowings` before it is merged; if it is already merged, the owner of the spec accepts the new
    text «... quedan sin calcular mientras no se anote el importe que dé el informe», and the golden file is
    generated again in a commit of its own.
