"""``valor pdf-import`` on the frozen real extracts (Plan 6, Task 18): Inditex (Spain, ESEF from 2020, year
to 31 January), Nestlé (Switzerland, no ESEF: a company in PDF alone) and Diageo (UK, ESEF from 2022, year to
30 June), each from the candidates files a reader of the page images wrote
(``tests/golden/pdf/<NAME>/candidates``, committed) and the company labels of ``data/labels_pdf.toml``;
Unilever has no PDF yet (its discontinued operations come from the ESEF data alone).

The extracts are git-ignored (``tests/golden/pdf/SOURCES.toml`` says where each comes from): without them
every test here is skipped, and with ``VALOR_REQUIRE_PDF_GOLDEN=1`` a missing one fails. What is asserted:
the years the PDF adds and the checks they pass, the ``note_only`` lines it fills, what it leaves unknown
and why (docs/decisions/0011-pdf-import.md, «Measured»), and the figures of ``tests/golden/pdf/SOURCES.md``.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
from contextlib import redirect_stdout
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_esef_golden import ROW, World, measured
from test_pluxee_golden import ISIN as PLUXEE_ISIN

from valor import cli, discontinued
from valor.analysis import YEARLY
from valor.calc import Grid
from valor.config import load_config
from valor.model import Source, Status

GOLDEN = Path(__file__).parent / "golden"
PDF = GOLDEN / "pdf"
SOURCES = PDF / "SOURCES.md"
M = Decimal(10**6)
MIN_CHECKED = 8  # hand-checked figures per company
# rows of SOURCES.md compared against a figure whose source is the PDF, per company: what the frozen data
# give today (2026-11-18), so that a PDF figure that disappears fails the test even where the ESEF figure of
# the same line and year still agrees. Diageo's PDF fills nothing and most of its readings are refused (Y2).
# Since the final review (finding 6) a figure no check of check 1 covers is quarantined, never stored: the
# rows compared fell from 5, 59 and 42 (decision 0011, «A figure no check covers»).
# Pluxee's is 0 (measured 2026-11-21, Plan 7 Task 10): its labels are not in labels_pdf.toml, so the 2024
# report reads none of its lines: three (cash, goodwill, total_assets) map, but no check covers them
# (no_check, quarantined), and the ESEF figures stand alone; the prospectus is a scan, quarantined whole.
# The SOURCES.md rows of Pluxee are still compared with the ESEF figures the analysis holds.
MIN_PDF_COMPARED = {"DIAGEO": 4, "INDITEX": 32, "NESTLE": 18, "PLUXEE": 0}
# Reports whose statements are printed on image pages: no text layer to find their page on (decision 14 of
# Plan 7), so every statement of them is unverified and every candidate quarantined.
SCANNED = {"PLUXEE": ("2023-prospectus",)}
# The hand-checked lines whose rows the readers did not group as a table or tie on these pages: no check of
# check 1 covers them, so every reading of them is quarantined as no_check (final review, finding 6).
UNCOVERED = {"INDITEX": ("ebit", "net_profit_attrib", "capex_ppe"),
             "NESTLE": ("revenue", "ebit", "net_profit_attrib", "capex_ppe")}
COMPANIES = {
    "INDITEX": {"id": "lei:549300TTCXZOGZM2EY83", "fetch": ["549300TTCXZOGZM2EY83", "--isin", "ES0148396007"],
                "reports": ["2018-annual", "2019-annual", "2024-annual", "2025-annual"]},
    "NESTLE": {"id": "pdf:CH0038863350", "fetch": None, "isin": "CH0038863350",
               "reports": ["2022-consolidated-fs", "2023-consolidated-fs", "2024-consolidated-fs"]},
    "DIAGEO": {"id": "lei:213800ZVIELEA55JMJ32", "fetch": ["213800ZVIELEA55JMJ32", "--isin", "GB0002374006"],
               "reports": ["2025-financial-statements", "2026-financial-statements"]},
    "PLUXEE": {"id": "lei:213800RQNIQT48SEEO85",
               "fetch": ["213800RQNIQT48SEEO85", "--isin", PLUXEE_ISIN, "--ticker", "PLX"],
               "reports": ["2023-prospectus", "2024-annual"]},
}
# The lines decision 0010 measures (and Task 18 checks by hand) of every company.
HAND_CHECKED = ("revenue", "ebit", "net_profit_attrib", "total_assets", "total_equity", "cfo", "capex_ppe")


def _extracts(name: str) -> list[Path]:
    """The frozen PDF of each report of ``name``; a missing one skips, or fails under the gate."""
    spec = COMPANIES[name]
    missing = [s for s in spec["reports"] if not (PDF / name / f"{s}.pdf").is_file()]
    if missing:
        message = (f"no frozen PDF extract for {name}: {', '.join(missing)} "
                   "(Plan 6, Task 2: tools/fetch_pdfs.py; "
                   "tests/golden/pdf/SOURCES.toml says where each comes from)")
        if os.environ.get("VALOR_REQUIRE_PDF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return [PDF / name / "candidates" / f"{s}.json" for s in spec["reports"]]


def _main(env: dict[str, str], *argv: str) -> tuple[int, dict]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli.main(list(argv), env=env)
    return code, json.loads(buf.getvalue())


class PdfWorld:
    """A data folder of its own: the company's ESEF fetch from the golden cache (none for Nestlé), what the
    analysis read before any PDF (``before``), then ``pdf-import`` of every report in order (``imports``)."""

    def __init__(self, name: str, root: Path):
        self.name, self.spec = name, COMPANIES[name]
        candidates = _extracts(name)
        self.env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_SEC_USER_AGENT": "Golden golden@example.com",
                    "VALOR_OFFLINE": "1"}
        self.before: list = []
        if self.spec["fetch"]:
            cache = GOLDEN / "esef" / name / "cache"
            if not cache.is_dir():
                pytest.skip(f"no frozen ESEF fixture for {name}: Plan 5, Task 21")
            shutil.copytree(cache, root / "data" / "cache")
            code, out = _main(self.env, "fetch", *self.spec["fetch"])
            assert code == 0, out
            self.before = self._read()[0]
        self.imports = {}
        target = self.spec["id"] if self.spec["fetch"] else self.spec["isin"]
        for path in candidates:
            code, out = _main(self.env, "pdf-import", target, str(path))
            assert code == 0, (path.name, out)
            self.imports[path.stem] = out
        self.facts, self.summary = self._read()
        self.merged = {(f.line_item, f.fiscal_year): f for f in self.facts}
        ctx = cli.build_context(load_config(self.env))
        self.pdf = {(f.line_item, f.fiscal_year): f
                    for f in ctx.store.facts(self.spec["id"], source=Source.PDF)}
        self.company = ctx.store.company(self.spec["id"])

    def _read(self):
        ctx = cli.build_context(load_config(self.env))
        return cli._facts_and_pdf(ctx, ctx.store.company(self.spec["id"]))

    def quarantine(self, report: str, line: str) -> set[tuple[str, str]]:
        return {(q["check"], q["why"]) for q in self.imports[report]["quarantine"] if q["line_item"] == line}


@pytest.fixture(scope="module")
def worlds(tmp_path_factory):
    made: dict[str, PdfWorld] = {}

    def get(name: str) -> PdfWorld:
        if name not in made:
            made[name] = PdfWorld(name, tmp_path_factory.mktemp(name.lower()))
        return made[name]
    return get


# ---- every report: the printed page of each statement is found past the extract's offset -------------------

@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_every_statement_is_found_on_its_pdf_page_past_the_printed_page_offset(name):
    from valor.pdf.candidates import load
    from valor.pdf.importer import page_mismatches
    for path in _extracts(name):
        header = load(path).report
        if path.stem in SCANNED.get(name, ()):
            assert set(page_mismatches(PDF / name / f"{path.stem}.pdf", header)) == set(header.statements)
            continue
        assert all(p.printed_page != p.pdf_page for p in header.statements.values())  # an offset to apply
        assert page_mismatches(PDF / name / f"{path.stem}.pdf", header) == {}, path.name
        # two pages on: past both numbers a spread prints
        moved = {s: replace(p, printed_page=p.printed_page + 2) for s, p in header.statements.items()
                 if isinstance(p.printed_page, int)}
        if len(moved) != len(header.statements):  # an F-numbered report (a prospectus): its page is a label
            moved = {s: replace(p, printed_page="F-999") for s, p in header.statements.items()}
        wrong = page_mismatches(PDF / name / f"{path.stem}.pdf", replace(header, statements=moved))
        assert set(wrong) == set(header.statements), path.name


# ---- Inditex: the years before ESEF, and the note-only lines of its ESEF years -----------------------------

def test_inditex_pre_esef_years_read_from_the_pdf_and_overlap_the_first_esef_comparative(worlds):
    w = worlds("INDITEX")
    check3 = w.imports["2019-annual"]["check3"]
    # the 2019 report overlaps the first ESEF report's comparative (2019): check 3 compares them line by line
    assert (check3["first_esef_year"], check3["year"]) == (2020, 2019)
    assert "fail" not in set(check3["lines"].values()), check3["lines"]
    covered = [line for line in HAND_CHECKED if line not in UNCOVERED["INDITEX"]]
    assert all(check3["lines"][line] == "pass" for line in covered), check3["lines"]
    # the years before it come from the PDF: 2018 confirmed by the 2019 report (check 2) and by check 3
    assert w.summary["pdf_years"] == [2017, 2018]
    for line in covered:
        assert w.merged[(line, 2018)].source == Source.PDF
        assert w.merged[(line, 2017)].status == Status.PDF_SINGLE  # only the 2018 report prints 2017
    assert {w.merged[(line, 2018)].status for line in covered} <= {Status.PDF_CHECKED,
                                                                    Status.PDF_CHECKED_PARTIAL}
    # the EBIT, the profit attributable and the capex: no check of check 1 covers their rows, so they are
    # quarantined as no_check (final review, finding 6), and the PDF years have no figure of them; check 3
    # still compares them, so a failure would spread (final re-review, I-1), but its pass brings none back
    for line in UNCOVERED["INDITEX"]:
        assert check3["lines"][line] == "pass", line
        for year in (2017, 2018, 2019):
            assert (w.pdf[(line, year)].value, w.pdf[(line, year)].reason) == (
                None, "pdf_check_failed:no_check"), (line, year)
        assert w.merged[(line, 2018)].value is None
    assert (w.merged[("revenue", 2018)].status, w.merged[("revenue", 2018)].value) == (
        Status.PDF_CHECKED, 26145 * M)
    # 2019 stays the ESEF comparative; the PDF only fills the lines that comparative does not give, which are
    # the lines check 3 could not compare and some check of check 1 covers
    assert (w.merged[("revenue", 2019)].source, w.merged[("revenue", 2019)].value) == (
        Source.ESEF_XBRL, 28286 * M)
    # the uncovered ones it could not compare stay no_check (final review, finding 6)
    filled = {e["line_item"] for e in w.summary["comparative_filled"] if e["fiscal_year"] == 2019}
    not_compared = {line for line, verdict in check3["lines"].items() if verdict == "not_compared"}
    assert filled and filled < not_compared
    assert {w.pdf[(line, 2019)].reason for line in not_compared - filled} == {"pdf_check_failed:no_check"}
    assert all(w.pdf[(line, 2019)].value is not None for line in filled)
    assert {e["fiscal_year"] for e in w.summary["comparative_filled"]} == {2019}


def test_inditex_note_only_lines_are_filled_from_the_pdf_with_their_checks(worlds):
    w = worlds("INDITEX")
    # the 2024 report's financial-results note prints the lease finance costs of 2024 and 2023, (223) and
    # (196), and checks 0b and 0 pass them; but no identity covers a note row (check 1 no_check) and check 2
    # has nothing to pair (2023 is only the 2024 report's comparative, and the 2025 report does not repeat
    # 2024's line). Only check 0 vouches for them, so since the final review (finding 6) they are quarantined
    # as no_check and fill nothing: until Task 18 measured it the other way, they were pdf_single figures.
    # The 2025 candidates file gives none from the notes (its reader cited no page past 9).
    assert w.summary["note_only_filled"] == []
    rows = {(q["check"], q["why"]) for q in w.imports["2024-annual"]["quarantine"]
            if q["line_item"] == "lease_interest"}
    assert rows and {check for check, _ in rows} == {"no_check"}
    for year in (2023, 2024):
        fact = w.pdf[("lease_interest", year)]
        assert (fact.value, fact.reason) == (None, "pdf_check_failed:no_check"), year
        assert w.merged[("lease_interest", year)].reason == "note_only", year
    assert w.merged[("lease_interest", 2025)].reason == "note_only"
    # the readers wrote no row of the PP&E roll-forward or of note 16's lease table: those stay note_only
    for line in ("dep_ppe", "dep_rou"):
        assert {w.merged[(line, y)].reason for y in range(2020, 2026)} == {"note_only"}


def test_inditex_2019_dep_rou_is_refused_where_the_notes_print_two_columns_of_text(worlds):
    # The plan asked for dep_ppe; the readers wrote no dep_ppe row, and the 2019 notes are set in two
    # columns of text with the lease table inside one of them: the text layer mixes both columns in a row
    # (Y2, postponed).
    # The PDF figure is refused, never taken, and the ESEF 2019 of the same report stays as it was.
    w = worlds("INDITEX")
    assert w.quarantine("2019-annual", "dep_rou") == {("text_lookup", "column_unknown")}
    assert w.quarantine("2019-annual", "lease_interest") == {("text_lookup", "label_not_on_page")}
    for line in ("dep_rou", "lease_interest"):
        fact = w.pdf[(line, 2019)]
        assert (fact.value, fact.reason) == (None, "pdf_check_failed:text_lookup")
        assert w.merged[(line, 2019)].value is None
    assert w.merged[("revenue", 2019)].value == 28286 * M


# ---- Diageo: the open question of its revenue basis --------------------------------------------------------

def _margins(facts, company):
    g = Grid(facts, company.detail.get("basis_events", ()))
    return {y: YEARLY["returns"]["ebit_margin"](g, y).value for y in g.years}


def test_diageo_note_only_lines_stay_unknown_and_its_margins_basis_is_unchanged(worlds):
    w = worlds("DIAGEO")
    # its note_only lines in the extracts are in roll-forward tables of several columns (Y2) or on two-page
    # spreads (2025): every reading is refused, none fills a gap; the PP&E charge is left unmapped (0011)
    assert w.summary["note_only_filled"] == [] and w.summary["pdf_years"] == []
    assert w.quarantine("2026-financial-statements", "dep_rou") == {("text_lookup", "column_unknown")}
    assert {w.merged[("dep_rou", y)].reason for y in range(2022, 2027)} == {"note_only"}
    # «Sales» is revenue (its ESEF tags it so): the PDF's strict gross-profit identity then fails, the open
    # question of Josemi (net of excise duties or not); the margins the analysis reads do not change
    assert ("identity", ) == tuple({c for c, _ in w.quarantine("2026-financial-statements", "revenue")})
    assert _margins(w.facts, w.company) == _margins(w.before, w.company)
    assert _margins(w.facts, w.company)[2025] == Decimal(4335) / Decimal(27964)
    # the lease balances it prints in note 12 are not note_only lines: an untagged ESEF line is never filled.
    # Its 118 is read, but no check of check 1 covers it, so it is quarantined (final review, finding 6)
    assert w.pdf[("lease_current", 2026)].reason == "pdf_check_failed:no_check"
    assert w.pdf[("lease_current", 2026)].value is None
    assert w.merged[("lease_current", 2026)].reason == "not_tagged"
    # the 2025 extract is two-page spreads: the balance sheet's right half names the parent company's own
    assert {c for c, _ in w.quarantine("2025-financial-statements", "total_assets")} == {"not_consolidated"}


# ---- Pluxee: a scanned prospectus, a first annual report that only fills gaps, the 2026 count -------------

PLUXEE_2026 = PDF / "PLUXEE" / "2026-annual.pdf"
OWNERSHIP_ROW = "Treasury shares(2) 3,691,345 2.61 % 1,566,385 1.06 % Ordinary Shares issued 141,331,634"
DECLINED_2026 = PDF / "PLUXEE" / "NO_2026_ANNUAL.txt"  # Josemi said no to a local copy (Task 9, step 0)


def _count(w: PdfWorld, *changes: str) -> tuple[int, dict]:
    if not PLUXEE_2026.is_file():
        if DECLINED_2026.is_file():
            pytest.skip(f"no local copy of Pluxee's 2026 annual report: {DECLINED_2026.read_text().strip()}")
        message = "no extract of Pluxee's 2026 annual report (Plan 7, Task 9, step 1: tools/fetch_pdfs.py)"
        if os.environ.get("VALOR_REQUIRE_PDF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    argv = ["share-count", "PLX", "--pdf", str(PLUXEE_2026), "--page", "4", "--ordinary", "141331634",
            "--treasury", "3691345", "--as-of", "2026-08-31", "--quote", OWNERSHIP_ROW,
            "--reason", "Evolution of stock ownership, as at 31 August 2026, by trade date"]
    for change in changes:  # "--flag=value" replaces the value given after --flag
        flag, value = change.split("=", 1)
        argv[argv.index(flag) + 1] = value
    return _main(w.env, *argv)


# Its candidates file (2023-prospectus.json) carries "published": "2024-01-01", a placeholder: the
# investor-relations page shows only "01/2024" and no kept page prints a day. PENDING JOSEMI (decision 0011).
def test_the_pluxee_prospectus_years_are_quarantined_where_its_statements_are_scanned(worlds):
    w = worlds("PLUXEE")
    quarantine = w.imports["2023-prospectus"]["quarantine"]
    assert quarantine and {q["check"] for q in quarantine} == {"page"}
    assert all("no text layer" in q["why"] for q in quarantine)
    assert not any(f.fiscal_year in (2021, 2022) and f.value is not None for f in w.facts)


def test_pluxee_2024_annual_report_fills_nothing_until_its_labels_exist(worlds):
    # Fires on the first Pluxee label (labels_pdf.toml) that gives a check-3 comparison, even while `read` is
    # still 0. It does not make the test below guard anything: that one guards only once a PDF figure is read
    # (read > 0). Until then it is empty: nothing is read, so nothing is merged.
    w = worlds("PLUXEE")
    imp = w.imports["2024-annual"]
    assert imp["read"] == 0
    assert imp["check3"]["lines"] == {"cash": "pass", "goodwill": "pass", "total_assets": "pass"}
    assert {q["check"] for q in imp["quarantine"]} == {"label_not_mapped", "no_check"}
    assert w.summary == {"pdf_years": [], "note_only_filled": [], "comparative_filled": [], "left_out": [],
                         "short_periods": []}


def test_pluxee_2024_annual_report_never_replaces_an_esef_figure(worlds):
    w = worlds("PLUXEE")
    before = {(f.line_item, f.fiscal_year): f for f in w.before if f.value is not None}
    assert before
    for key, f in before.items():
        assert (w.merged[key].source, w.merged[key].value) == (f.source, f.value), key


def test_pluxee_official_share_count_from_the_2026_annual_report(worlds):
    w = worlds("PLUXEE")
    code, out = _count(w)
    try:
        assert code == 0, out
        assert out["outstanding"] == 137_640_289
        assert out["cross_check"]["basis"] == "net_profit_attrib/eps_basic"
        assert out["cross_check"]["ratio"] == "0.980"
    finally:
        if code == 0:
            assert _main(w.env, "share-count", "remove", str(out["id"]))[0] == 0  # world unchanged


def test_the_2025_column_of_the_same_table_is_refused_by_its_date(worlds):
    code, out = _count(worlds("PLUXEE"), "--ordinary=147174692", "--treasury=1566385", "--as-of=2025-08-31")
    assert code == 1 and out["error"] == "share_count_older_than_annual"


# ---- Unilever: discontinued operations from the ESEF data alone (no PDF yet) -------------------------------

def test_unilever_2025_warns_about_discontinued_operations(tmp_path):
    world = World("UNILEVER", tmp_path)
    years = discontinued.years(world.facts.values())
    assert years[2025] == 3798 * M and set(years) == {2023, 2024, 2025}
    assert any(w.startswith("2025: discontinued operations of 3798000000") for w in
               discontinued.warnings(world.facts.values()))


# ---- Nestlé: a company in PDF alone ------------------------------------------------------------------------

def test_nestle_years_are_pdf_checked_partial_and_the_latest_is_pdf_single(worlds):
    w = worlds("NESTLE")
    assert w.company.detail["source"] == Source.PDF.value
    for line in HAND_CHECKED:
        statuses = {y: w.merged[(line, y)].status for y in range(2021, 2025)}
        if line in UNCOVERED["NESTLE"]:
            # no check of check 1 covers its rows: quarantined in every year (final review, finding 6), even
            # where the next report prints the same figure (check 2 passed them before, as partial)
            assert statuses == dict.fromkeys(range(2021, 2025), Status.UNVERIFIED), (line, statuses)
            assert {w.merged[(line, y)].reason for y in range(2021, 2025)} == {"pdf_check_failed:no_check"}
            continue
        # no ESEF to overlap (check 3 not applicable): a year the next report confirms is partial at most
        assert statuses == {2021: Status.PDF_SINGLE, 2022: Status.PDF_CHECKED_PARTIAL,
                            2023: Status.PDF_CHECKED_PARTIAL, 2024: Status.PDF_SINGLE}, (line, statuses)
    assert {o["check3"]["mode"] for o in w.imports.values()} == {"not_applicable"}
    # its «Property, plant and equipment» holds the right-of-use assets: no company entry maps it to ppe_net
    # (Inditex's does, for Inditex's own page)
    assert {w.merged[("ppe_net", y)].value for y in range(2021, 2025)} == {None}
    # «Depreciation» is printed in note 8.2b's lease table (right-of-use) and very probably in note 8.1's
    # movements of the owned assets too (dep_ppe): one label for two lines in one section, so Nestlé's entry
    # is unmapped until the skill can tell the tables apart (0011). Its rows are read as no line at all.
    # (FINDING, 0011: check 0b refuses that page anyway, for «on an individual basis» in its first rows.)
    for report, path in zip(w.imports, _extracts("NESTLE"), strict=True):
        assert w.quarantine(report, "dep_rou") == set(), report
        cids = {c["id"] for c in json.loads(path.read_text(encoding="utf-8"))["candidates"]
                if c["label"] == "Depreciation"}
        assert cids, report
        assert cids <= {q["cid"] for q in w.imports[report]["quarantine"] if q["line_item"] is None}, report
    assert not any(line == "dep_rou" for line, _ in w.pdf)


def test_nestle_impairments_and_disposals_are_read_and_quarantined_never_a_silent_zero(worlds):
    """Plan 9: the cash flow statement of Nestlé prints «Impairment» and «Net result on disposal of
    businesses». Their labels are known, so the rows are read and refused by check 1 (no check covers a
    figure of that table: ``no_check``), and the line is a gap that says so. It is never an unrecognised
    label (``label_not_mapped``, ``not_read_in_pdf``) and never the assumed zero of a line nobody tags."""
    w = worlds("NESTLE")
    printed = {("impairments", 2024): "580", ("impairments", 2023): "647",
               ("disposal_gains_investments", 2024): "62", ("disposal_gains_investments", 2023): "221"}
    g = Grid(w.facts, w.company.detail.get("basis_events", ()))
    for (line, year), text in printed.items():
        fact = w.merged[(line, year)]
        assert (fact.value, fact.status) == (None, Status.UNVERIFIED), (line, year)
        assert fact.reason == "pdf_check_failed:no_check", (line, year)
        assert fact.detail["printed"] == text and fact.detail["statement"] == "cash_flow"
        assert g.opt(line, year).value is None, (line, year)  # a gap, never the zero of an untagged line
    for report in w.imports:
        assert {check for check, _ in w.quarantine(report, "impairments")} == {"no_check"}
        assert {check for check, _ in w.quarantine(report, "disposal_gains_investments")} == {"no_check"}
        unread = {entry["label"] for entry in w.imports[report]["label_not_mapped"]}
        assert not unread & {"Impairment", "Net result on disposal of businesses"}, report
    # the dividends of the associates carry the interest too: no label, so the row stays unread
    assert w.merged[("associates_dividends", 2024)].reason == "not_read_in_pdf"
    _no_assumed_zero_in_a_pdf_year(g, range(2021, 2025))


NEW_LINES = ("impairments", "impairment_goodwill", "impairment_intangibles", "disposal_gains_assets",
             "disposal_gains_investments", "associates_dividends", "associates_undistributed")


def _no_assumed_zero_in_a_pdf_year(g, years):
    """None of the seven lines of Plan 9 is the assumed zero of a line nobody tags in a year the PDF alone
    reads: each is a gap (the statement keeps a row nobody read, so every absent line is a gap)."""
    for year in years:
        for line in NEW_LINES:
            cell = g.opt(line, year)
            assert cell.value is None, (line, year)
            assert "assumed_zero" not in str(cell.notes), (line, year)


def test_inditex_equity_method_adjustment_is_read_as_its_own_line_and_the_income_row_is_unchanged(worlds):
    w = worlds("INDITEX")
    printed = {2017: "(42)", 2018: "(54)", 2019: "(61)", 2023: "(72)", 2024: "(99)", 2025: "(102)"}
    for year, text in printed.items():
        assert w.pdf[("associates_undistributed", year)].detail["printed"] == text, year
    assert {y for line, y in w.pdf if line == "associates_undistributed"} == set(printed)  # the four reports
    # the income statement row is the line it was
    assert {y for line, y in w.pdf if line == "associates_share"} == set(printed)
    # the PDF-only years: no check of check 1 covers the cash flow statement, so the figure is quarantined
    for year in (2017, 2018):
        fact = w.merged[("associates_undistributed", year)]
        assert (fact.value, fact.status) == (None, Status.UNVERIFIED), year
        assert fact.reason == "pdf_check_failed:no_check", year
    # the line the label table leaves out on purpose: its row holds provisions of inventories and receivables
    assert w.merged[("impairments", 2018)].reason == "not_read_in_pdf"
    g = Grid(w.facts, w.company.detail.get("basis_events", ()))
    _no_assumed_zero_in_a_pdf_year(g, (2017, 2018))


# ---- the measure of decision 0010, again with the PDF ------------------------------------------------------

def test_the_metrics_the_note_only_lines_left_unknown_are_measured_again(worlds, tmp_path):
    out = []
    for name in ("DIAGEO", "INDITEX"):
        w = worlds(name)
        g = Grid(w.facts, w.company.detail.get("basis_events", ()))
        out += [(name, *row) for row in measured(g, g.years[-2:])]
    world = World("UNILEVER", tmp_path)  # no PDF: the same as decision 0010
    g = Grid(world.facts.values(), world.company.detail.get("basis_events", ()))
    out += [("UNILEVER", *row) for row in measured(g, g.years[-2:])]
    print("\n".join(f"| {name} | {metric} | {y} | {text} |" for name, metric, y, text in out))  # for 0011
    assert "unknown: None" not in [text for *_, text in out]  # an unknown always says why
    rows = {(name, metric, y): text for name, metric, y, text in out}
    # Inditex's 2024 lease interest is printed in the PDF's notes, but only check 0 vouches for it: since
    # the final review (finding 6) it is quarantined, so the EBIT without leases is unknown again, and says
    # the line is note_only (it gave a value until then)
    for year in (2024, 2025):
        assert rows[("INDITEX", "ebit_without_leases", year)] == (
            f"unknown: missing_input:lease_interest@{year}(note_only)"), year


# ---- the hand-checked figures ------------------------------------------------------------------------------

CHECKED = re.compile(r"\| (?P<checked>ESEF hand-checked|pending Josemi) \|$")


def checked_rows(text: str | None = None) -> dict[str, list[tuple[str, int, Decimal, str]]]:
    """The rows of SOURCES.md by company: (line, year, value, checked). A row of a company that does not read,
    or that does not say whether it is checked, is an error, never skipped."""
    out: dict[str, list[tuple[str, int, Decimal, str]]] = {}
    for line in (SOURCES.read_text(encoding="utf-8") if text is None else text).splitlines():
        m, c = ROW.match(line), CHECKED.search(line)
        if m and c and m["company"] in COMPANIES:
            value = Decimal(m["value"].replace(",", ""))
            out.setdefault(m["company"], []).append((m["line"], int(m["fy"]), value, c["checked"]))
        elif any(line.startswith(f"| {name} |") for name in COMPANIES):
            raise ValueError(f"a row of SOURCES.md that does not read: {line!r}")
    return out


def test_the_sources_file_refuses_a_row_without_its_checked_column():
    good = "| NESTLE | revenue | 2024 | 91,354 | x | 2 (printed 80) | Sales | pending Josemi |\n"
    assert checked_rows(good) == {"NESTLE": [("revenue", 2024, Decimal("91354"), "pending Josemi")]}
    with pytest.raises(ValueError, match="does not read"):
        checked_rows("| NESTLE | revenue | 2024 | 91,354 | x | 2 (printed 80) | Sales |\n")
    with pytest.raises(ValueError, match="does not read"):
        checked_rows("| NESTLE | revenue | 2024 | 91 354 | x | 2 (printed 80) | Sales | pending Josemi |\n")


def test_nestle_a_company_of_pdf_alone_is_not_taken_for_a_holding(worlds):
    """Its property, intangibles and receivables have no line (decision 0011), and are still no stake."""
    world = worlds("NESTLE")
    assert "kind" not in world.company.detail
    assert _main(world.env, "report-tables", world.spec["id"])[1].get("error") != "kind_undecided"


@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_the_hand_checked_figures_are_the_engines(worlds, name):
    rows = checked_rows().get(name, [])
    assert len(rows) >= MIN_CHECKED, f"{name}: fill tests/golden/pdf/SOURCES.md (Plan 6, Task 18)"
    w = worlds(name)
    compared = from_pdf = 0
    for line, year, millions, _ in rows:
        engine = [f for f in (w.pdf.get((line, year)), w.merged.get((line, year)))
                  if f is not None and f.value is not None]
        for f in engine:  # every figure the engine holds of that line and year: the PDF's and the analysis'
            assert f.value == millions * M, (name, line, year, f.source, f.value, millions)
        compared += bool(engine)
        from_pdf += any(f.source == Source.PDF for f in engine)
    assert compared >= 5, f"{name}: only {compared} rows of SOURCES.md are figures of the engine"
    want = MIN_PDF_COMPARED[name]
    assert from_pdf >= want, f"{name}: only {from_pdf} rows of SOURCES.md are the PDF's figures (want {want})"
