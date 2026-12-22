"""The engine on frozen real ESEF data (spec, «Testing»: «Raw SEC and ESEF responses for 4-5 known
companies ... normalised lines asserted against their published statements, checked by hand once and
recorded in the test»). Inditex (Spain, ESEF, year to 31 January, language twins), Diageo (UK, UKSEF,
year to 30 June, reports in USD, a 20-F at the SEC) and Unilever (UK and Netherlands, jurisdiction
twins, an API period end that is a filing date, a 20-F at the SEC whose restated 2018 is the first year
stored on the IFRS 16 basis).

The fixtures are captured once with the network (Plan 5, Task 21, `tools/capture_esef.py` and
`tools/capture_golden.py`); without them every test here is skipped, and with
``VALOR_REQUIRE_ESEF_GOLDEN=1`` a missing fixture fails. What is asserted: what decision 0002 saw live
(the years, the true period ends, the currency, four revenues) and what must hold for any company (one
report a year, the balance identity, the anchors of the extensions, no comparison across currencies);
the hand-checked figures of ``tests/golden/esef/SOURCES.md``.
"""

from __future__ import annotations

import os
import re
import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from valor.analysis import YEARLY, analyse
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.esef.client import EsefClient
from valor.esef.pipeline import fetch_esef
from valor.fx import FxBook
from valor.http import CachedFetcher
from valor.metrics.capex import fcf_simple, lease_principal
from valor.model import Flag, Source, Status
from valor.pipeline import fetch_sec
from valor.precedence import merge
from valor.sec.client import SecClient
from valor.store import Store

GOLDEN = Path(__file__).parent / "golden"
SOURCES = GOLDEN / "esef" / "SOURCES.md"
M = Decimal(10**6)
MIN_CHECKED = 8  # hand-checked figures per company once the fixtures are there
# What decision 0002 observed on filings.xbrl.org (2026-10-21): fiscal year -> true period end, and
# the revenue the reports tag (millions).
COMPANIES = {
    "INDITEX": {"lei": "549300TTCXZOGZM2EY83", "currency": "EUR", "sec": None,
                "ends": {y: f"{y + 1}-01-31" for y in range(2020, 2026)},
                "revenue": {2024: "38632", 2025: "39864"}},
    "DIAGEO": {"lei": "213800ZVIELEA55JMJ32", "currency": "USD", "sec": "DEO",
               "ends": {y: f"{y}-06-30" for y in range(2022, 2027)}, "revenue": {2026: "27762"}},
    "UNILEVER": {"lei": "549300MKFYEKVRWML317", "currency": "EUR", "sec": "UL",
                 "ends": {y: f"{y}-12-31" for y in range(2021, 2026)},
                 "revenue": {2024: "52479", 2025: "50503"}},
    "PLUXEE": {"lei": "213800RQNIQT48SEEO85", "currency": "EUR", "sec": None,
               "ends": {y: f"{y}-08-31" for y in range(2024, 2027)},
               "revenue": {2024: "1210", 2025: "1287", 2026: "1302"}},
}


def _cache(name: str) -> Path:
    cache = GOLDEN / "esef" / name / "cache"
    if not cache.is_dir():
        message = f"no frozen ESEF fixture for {name}: Plan 5, Task 21 (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def _sec_cache(ticker: str) -> Path:
    """A 20-F fixture; a missing one fails under the gate (Task 21 decision 1: never lowered)."""
    cache = GOLDEN / ticker / "cache"
    if not cache.is_dir():
        message = f"no frozen SEC fixture for {ticker}: Plan 5, Task 21 (tools/capture_golden.py {ticker})"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


class World:
    def __init__(self, name: str, root: Path):
        self.spec = COMPANIES[name]
        shutil.copytree(_cache(name), root / "cache")
        if self.spec["sec"] and (GOLDEN / self.spec["sec"] / "cache").is_dir():
            shutil.copytree(GOLDEN / self.spec["sec"] / "cache", root / "cache", dirs_exist_ok=True)
        self.fetcher = CachedFetcher(root / "cache", offline=True)
        self.store = Store(root / "valor.sqlite")
        self.chart, self.ifrs = load_ifrs()
        self.report = fetch_esef(self.store, EsefClient(self.fetcher), self.fetcher, root / "docs",
                                 self.chart, self.ifrs, self.spec["lei"], name=name,
                                 fetched_on=date(2026, 10, 31))
        self.company = self.store.company(self.spec["lei"])
        self.facts = {(f.line_item, f.fiscal_year): f for f in self.store.facts(self.company.company_id)}


@pytest.fixture(scope="module", params=sorted(COMPANIES))
def world(request, tmp_path_factory):
    return World(request.param, tmp_path_factory.mktemp(request.param.lower()))


def test_the_years_are_labelled_from_the_true_period_end(world):
    for year, end in world.spec["ends"].items():
        assert world.report.reports[str(year)]["period_end"] == end, (year, world.report.reports)


def test_the_reporting_currency_is_read_from_the_facts(world):
    assert world.company.currency == world.spec["currency"]


def test_the_revenue_decision_0002_saw_is_the_engines(world):
    for year, millions in world.spec["revenue"].items():
        revenue = world.facts[("revenue", year)]
        assert (revenue.status, revenue.value) == (Status.OFFICIAL, Decimal(millions) * M), (year, revenue)
        assert revenue.source == Source.ESEF_XBRL and revenue.concept == "ifrs-full:Revenue"


def test_every_year_has_its_revenue_and_assets_or_says_why(world):
    for year in world.spec["ends"]:
        for line in ("revenue", "total_assets"):
            f = world.facts[(line, year)]
            assert f.value is not None or (f.reason or "").startswith("other_currency:"), (line, year, f)


def test_the_balance_identity_holds_in_every_year_with_a_balance_sheet(world):
    passed = set(world.company.detail["integrity_passed"].get("bs_balance", []))
    with_balance = {y for y in world.spec["ends"] if world.facts[("total_assets", y)].value is not None}
    assert with_balance, "no year has a balance sheet: the identity would pass vacuously"
    failed = [r for r in world.company.detail["integrity"] if r["identity"] == "bs_balance"]
    assert with_balance <= passed, failed


def twins_are_consistent(facts, reports) -> None:
    """A conflict:twins figure implies a disagreement; not the converse: a disagreement on a concept
    the chart does not map (or on a comparative year) leaves no conflict in the store."""
    conflicts = sum(1 for f in facts.values() if f.reason == "conflict:twins")
    disagreements = sum(r["disagreements"] for r in reports.values())
    assert conflicts == 0 or disagreements > 0, (conflicts, disagreements)


def test_one_report_a_year_and_the_twins_agree_or_are_conflicts(world):
    twins_are_consistent(world.facts, world.report.reports)
    assert all(not i["why"].startswith("other_entity") for i in world.report.ignored)


def test_every_unmapped_extension_carries_its_evidence_and_the_anchors_are_read(world):
    gaps = world.store.gaps(world.company.company_id)
    assert gaps and all(set(g["detail"]) == {"label", "definition", "anchors"} for g in gaps)
    packages = {k: v for k, v in world.report.extension_scan.items() if k.endswith(":package")}
    if any(v == "ok" for v in packages.values()):  # a register without packages says so, per report
        assert any(g["detail"]["anchors"] for g in gaps)
        # ESEF obliges a standard label per extension: a gap with none means the reader lost it (Plan 7,
        # Task 9: Diageo, Unilever and Pluxee lost every label until the shared-xlink:label fix)
        unlabelled = [g["concept"] for g in gaps if not g["detail"]["label"]]
        assert not unlabelled, unlabelled
        assert all(a["concept"].startswith("ifrs-full:") for g in gaps for a in g["detail"]["anchors"])
    else:
        assert all(v.startswith("source_unavailable:") for v in packages.values())


def test_the_newest_report_is_stored_for_citations(world):
    docs = world.store.documents(world.company.company_id, kind="esef_report")
    newest = world.report.reports[str(max(world.spec["ends"]))]["filing"]
    assert newest in {d.accession for d in docs}


def test_the_20f_cross_check_compares_only_in_one_currency(world, tmp_path):
    ticker = world.spec["sec"]
    if ticker is None:
        pytest.skip("this company files no 20-F")
    _sec_cache(ticker)
    chart, us = load_us_gaap()
    sec = fetch_sec(world.store, SecClient(world.fetcher), world.fetcher, tmp_path / "docs", chart, us,
                    _cik(world.fetcher, ticker), ifrs_mapping=world.ifrs)
    theirs = world.store.facts(sec.company_id, source=Source.SEC_XBRL)
    mine = world.store.facts(world.company.company_id, source=Source.ESEF_XBRL)
    _, summary = merge(mine, theirs)
    if summary["compared_years"]:
        assert [c for c in summary["conflicts"] if c["line_item"] in ("revenue", "total_assets")] == []
    else:
        assert any(e["why"] == "another currency" for e in summary["not_compared"])


def test_unilevers_20f_shows_the_ifrs_16_basis_from_the_restated_2018(tmp_path):
    # Unilever adopted IFRS 16 on 1 January 2019 but restated its comparatives (fully retrospective):
    # the 2019 20-F (0001193125-20-067343) gives 2018 with EUR 1,981M of lease liabilities and total
    # assets of 61,111M, against 59,456M in the 2018 20-F. The register's first_fiscal_year is the
    # first year whose STORED figures are on the new basis (valor.basis), not the adoption year: 2018.
    # 2017 stays on the old basis (nobody restated it), so the 2017-2018 average is what straddles.
    shutil.copytree(_sec_cache("UL"), tmp_path / "cache")
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    store = Store(tmp_path / "v.sqlite")
    chart, us = load_us_gaap()
    fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, us, _cik(fetcher, "UL"),
              ifrs_mapping=load_ifrs()[1])
    company = store.company("UL")
    assert company.accounting_standard == "ifrs-full"
    assert [(e["id"], e["first_fiscal_year"]) for e in company.detail["basis_events"]] == [("ifrs16", 2018)]
    assets = {f.fiscal_year: f for f in store.facts(company.company_id) if f.line_item == "total_assets"}
    assert Flag.RESTATED in assets[2018].flags and assets[2018].value == 61111 * M
    assert assets[2018].detail["original_value"] == str(59456 * M)
    assert assets[2017].value == 60285 * M and Flag.RESTATED not in assets[2017].flags


def _cik(fetcher: CachedFetcher, ticker: str) -> str:
    [match] = [c for c in SecClient(fetcher).candidates(ticker) if ticker in c.tickers]
    return match.cik


# A value as printed: digits, a point for decimals and, optionally, commas between thousands.
ROW = re.compile(r"^\| (?P<company>[A-Z]+) \| (?P<line>[a-z_]+) \| (?P<fy>\d{4}) \| "
                 r"(?P<value>-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?) \|")


def checked(text: str | None = None) -> dict[str, list[tuple[str, int, Decimal]]]:
    """The hand-checked rows; a row of a known company that does not read is an error, never skipped."""
    out: dict[str, list[tuple[str, int, Decimal]]] = {}
    for line in (SOURCES.read_text(encoding="utf-8") if text is None else text).splitlines():
        m = ROW.match(line)
        if m:
            value = Decimal(m["value"].replace(",", ""))
            out.setdefault(m["company"], []).append((m["line"], int(m["fy"]), value))
        elif any(line.startswith(f"| {name} |") for name in COMPANIES):
            raise ValueError(f"a row of SOURCES.md that does not read: {line!r}")
    return out


# The metrics a line given only in the notes (note_only) can leave unknown (Plan 5, Task 21 records
# what these measure in decision 0010; reading the notes is Plan 6).
MEASURED = [("cash", "maintenance_capex"), ("cash", "fcf"), ("solidity", "ebit_without_leases"),
            ("returns", "roic_with_leases"), ("solidity", "interest_cover")]


def measured(g: Grid, years: list[int]) -> list[tuple[str, int, str]]:
    """Each measured metric of each year: its value, or why it is unknown."""
    rows = []
    for group, name in MEASURED:
        for y in years:
            val = YEARLY[group][name](g, y)
            rows.append((name, y, str(val.value) if val.value is not None else f"unknown: {val.reason}"))
    return rows


def test_the_hand_checked_figures_are_the_engines(world):
    name = next(k for k, v in COMPANIES.items() if v is world.spec)
    rows = checked().get(name, [])
    if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
        assert len(rows) >= MIN_CHECKED, f"{name}: fill tests/golden/esef/SOURCES.md (Plan 5, Task 21)"
    for line, year, millions in rows:
        f = world.facts.get((line, year))
        assert f is not None, f"{name}: SOURCES.md row ({line}, {year}) is not a line or year of the engine"
        assert f.value == millions * M, (line, year, f.value, f.reason)


def test_the_sources_file_reads_its_rows():
    text = "| INDITEX | revenue | 2025 | 39864 | x | 12 | Ventas |\n| a | b |\n"
    assert [ROW.match(t) is not None for t in text.splitlines()] == [True, False]


def test_the_sources_file_reads_thousands_and_refuses_a_row_it_cannot_read():
    text = ("| DIAGEO | revenue | 2026 | 27,762 | x | 3 | Net sales |\n"
            "| DIAGEO | cfo | 2026 | -1,234.5 | x | 9 | |\n")
    assert checked(text) == {"DIAGEO": [("revenue", 2026, Decimal("27762")),
                                        ("cfo", 2026, Decimal("-1234.5"))]}
    with pytest.raises(ValueError, match="does not read"):
        checked("| INDITEX | revenue | 2025 | 39.864,0 | x | 12 | Ventas |\n")


def test_the_measure_names_the_note_only_line_that_leaves_a_metric_unknown():
    from metric_support import C, grid
    g = grid({"revenue": [1000, 1000], "cfo": [400, 400], "capex_ppe": [-100, -100],
              "ppe_net": [500, 500], "dep_ppe": [C(None, reason="note_only")] * 2,
              "ebit": [100, 100], "interest_expense_debt": [C(None, reason="note_only")] * 2},
             years=[2024, 2025])
    rows = {(name, y): text for name, y, text in measured(g, [2024, 2025])}
    assert len(rows) == 2 * len(MEASURED)
    assert rows[("fcf", 2025)] == "unknown: missing_input:dep_ppe@2025(note_only)"
    assert rows[("interest_cover", 2025)] == "unknown: missing_input:interest_expense_debt@2025(note_only)"


def test_the_metrics_a_note_only_line_leaves_unknown_are_measured(world):
    g = Grid(world.facts.values(), world.company.detail.get("basis_events", ()))
    rows = measured(g, g.years[-2:])
    name = next(k for k, v in COMPANIES.items() if v is world.spec)
    print("\n".join(f"| {name} | {metric} | {y} | {text} |" for metric, y, text in rows))  # for 0010
    assert "unknown: None" not in [text for *_, text in rows]  # an unknown always says why


# Plan 9, Task 2: the years whose untagged lease principal was an assumed zero and is a gap now.
UNTAGGED_PRINCIPAL = {"UNILEVER": range(2021, 2026), "DIAGEO": range(2022, 2027)}


def test_an_ifrs_filer_that_does_not_tag_its_lease_principal_has_a_gap_not_a_zero(world):
    name = next(k for k, v in COMPANIES.items() if v is world.spec)
    g = Grid(world.facts.values(), world.company.detail.get("basis_events", ()),
             standard=world.company.accounting_standard)
    assert g.standard == "ifrs-full"
    for y in UNTAGGED_PRINCIPAL.get(name, ()):
        assert lease_principal(g, y).reason == (
            f"missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)"), (name, y)
    if name == "UNILEVER":
        assert all(fcf_simple(g, y).value is None for y in UNTAGGED_PRINCIPAL[name])
    if name == "PLUXEE":  # it tags its principal: nothing changes
        assert all(lease_principal(g, y).value is not None for y in g.years if g.period_end(y) >= "2024")


def test_unilevers_simple_fcf_is_a_gap_through_analyse(world):
    if world.spec["lei"] != COMPANIES["UNILEVER"]["lei"]:
        pytest.skip("Unilever only")
    out = analyse(world.company, list(world.facts.values()), None, FxBook({}), today=date(2026, 10, 31))
    cell = out["series"]["cash"]["fcf_simple"]["2021"]
    assert cell["value"] is None
    assert cell["reason"] == "missing_input:lease_principal_paid@2021(not_tagged_ifrs_filer)"


def test_diageos_20f_lease_principal_is_a_gap_from_the_ifrs_16_date(tmp_path):
    shutil.copytree(_sec_cache("DEO"), tmp_path / "cache")
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    store = Store(tmp_path / "v.sqlite")
    chart, us = load_us_gaap()
    fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, us, _cik(fetcher, "DEO"),
              ifrs_mapping=load_ifrs()[1])
    company = store.company("DEO")
    g = Grid(store.facts(company.company_id), company.detail.get("basis_events", ()),
             standard=company.accounting_standard)
    ends = {y: g.period_end(y) for y in g.years}
    got = {ends[y]: lease_principal(g, y) for y in g.years}
    for end in ("2024-06-30", "2025-06-30", "2026-06-30"):
        y = next(y for y in g.years if ends[y] == end)
        assert got[end].reason == f"missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)", end
    y19 = next(y for y in g.years if ends[y] == "2019-06-30")
    before = got["2019-06-30"]
    assert before.value == 0 and f"assumed_zero:lease_principal_paid@{y19}" in before.notes
    assert got["2020-06-30"].value == 74 * M


def test_a_twin_disagreement_on_an_unmapped_concept_is_not_a_failure(tmp_path):
    """Regression: the golden twin check once demanded a conflict for every disagreement."""
    from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year

    from valor.esef.client import BASE, URL_FILINGS
    from valor.http import seed_cache
    start, end = year(2025)
    items = []
    for variant, value in ((0, 1), (1, 2)):
        extra = [fact("ifrs-full:SomethingTheChartDoesNotMap", value * 10**6, end, start=start)]
        item = filing_item(date(2025, 12, 31), variant=variant, date_added=f"2026-03-1{variant} 09:00:00")
        items.append(item)
        a = item["attributes"]
        facts = statements(2025, revenue=1000, assets=5000, extra=extra)
        seed_cache(tmp_path / "cache", BASE + a["json_url"], xbrl_json(facts), "2026-10-31")
    seed_cache(tmp_path / "cache", URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    store = Store(tmp_path / "v.sqlite")
    chart, ifrs = load_ifrs()
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "docs", chart, ifrs, LEI,
                        name="X", fetched_on=date(2026, 10, 31))
    facts = {(f.line_item, f.fiscal_year): f for f in store.facts(f"lei:{LEI}")}
    assert report.reports["2025"]["disagreements"] == 1
    assert not [f for f in facts.values() if f.reason == "conflict:twins"]  # nothing mapped differs
    twins_are_consistent(facts, report.reports)


def test_a_report_that_only_mentions_combined_statements_in_passing_flags_no_year(world):
    # The newest Pluxee report says «combined financial statements» twice (the IFRS 1 transition of
    # «Fiscal 2021», and a presentation «consistent with the combined financial statements as included
    # in the listing prospectus»): history, not a year of this window. The frozen fixture holds no older
    # report text, so the FY2024 report that calls fiscal 2023 combined is tested on invented text
    # (test_esef_carve_out.py). None of the four companies has a year flagged by what is frozen.
    docs = world.store.documents(world.company.company_id, kind="esef_report")
    if world.spec is COMPANIES["PLUXEE"]:
        text = " ".join(open(docs[-1].text_path, encoding="utf-8").read().split())
        assert "combined financial statements as included in the listing prospectus" in text
    assert [k for k, f in world.facts.items() if Flag.CARVE_OUT in f.flags] == []


def scan_of(world) -> dict:
    assert "possible_adjustments" in world.company.detail  # a missing key is a failed assertion
    return world.company.detail["possible_adjustments"]


def test_a_fetch_stores_the_scan_of_the_possible_adjustments(world):
    stored = scan_of(world)
    assert isinstance(stored, dict)
    assert all(set(e) == {"concept", "term"} for entries in stored.values() for e in entries)


def test_pluxees_66_millions_are_a_possible_adjustment_the_mapping_does_not_read(world):
    if world.spec["lei"] != COMPANIES["PLUXEE"]["lei"]:
        pytest.skip("only Pluxee tags the sale of a stake with this concept")
    entries = scan_of(world)["2024"]
    assert {"concept": "GainsLossesOnDisposalsOfInvestments", "term": "disposal_investments"} in entries
    fact = world.facts.get(("disposal_gains_investments", 2024))
    assert fact is None or fact.value is None  # the mapping does not read it


FX_RECYCLED = "ExchangeGainLossRecycledToTheIncomeStatementOnTranslationOfForeignOperationsInRespectOf"
UL_STANDING = [("disposal_investments",
                "AdjustmentsForLossesGainsOnPropertyPlantAndEquipmentDisposalAndBusinessDisposalAnchored")]
UL_DISCONTINUED = [("discontinued",
                    "ProfitLossFromDiscontinuedOperationsBeforeGainLossOnDisposalOfDiscontinuedOperations")]
SCANNED = {  # measured on the frozen fixtures, 2026-12-08 (extensions included): year -> (term, concept)
    "INDITEX": {},
    "DIAGEO": {"2020": [("disposal_assets", FX_RECYCLED + "StepAcquisitionsAndDisposals")],
               "2022": [("disposal_assets", FX_RECYCLED + "Disposals"),
                        ("disposal_assets", FX_RECYCLED + "StepAcquisitionsAndDisposals")],
               "2023": [("disposal_assets", FX_RECYCLED + "Disposals")],
               "2024": [("disposal_assets", FX_RECYCLED + "Disposals")],
               "2025": [("disposal_assets", FX_RECYCLED + "Disposals")]},
    "UNILEVER": {"2019": UL_STANDING, "2020": UL_STANDING, "2021": UL_STANDING,
                 "2022": [("disposal_assets", "ProfitLossOnDisposalOfEkaterra"),
                          ("disposal_assets", "ProfitLossOnDisposalOfGroupCompanies"), *UL_STANDING],
                 "2023": [*UL_DISCONTINUED, ("disposal_assets", "ProfitLossOnDisposalOfGroupCompanies"),
                          ("disposal_assets", "ProfitLossOnDisposalOfSuave"), *UL_STANDING],
                 "2024": [*UL_DISCONTINUED, ("disposal_assets", "ProfitLossOnDisposalOfGroupCompanies"),
                          *UL_STANDING],
                 "2025": [("discontinued", "GainOfDisposalOfDiscontinuedOperations"), *UL_DISCONTINUED,
                          ("disposal_assets", "ProfitLossOnDisposalOfGroupCompanies"), *UL_STANDING]},
    "PLUXEE": {"2024": [("disposal_investments", "GainsLossesOnDisposalsOfInvestments")]},
}


def test_the_scan_of_each_frozen_company_is_the_one_measured(world):
    name = next(k for k, v in COMPANIES.items() if v["lei"] == world.spec["lei"])
    stored = scan_of(world)
    assert {y: [(e["term"], e["concept"]) for e in entries] for y, entries in stored.items()} == SCANNED[name]


# The lines a misspelt or missing concept name left empty (plan 10, ifrs-1), in millions, each read in the
# printed balance sheet: the Inditex 2025 accounts, note 6 of Diageo's 2026 report, Pluxee's 2026 report.
PRINTED_BALANCES = {
    "INDITEX": ("inventories", {2024: "3321", 2025: "3249"}),
    "DIAGEO": ("associates_investments", {2025: "5334", 2026: "5284"}),
    "PLUXEE": ("associates_investments", {2025: "6", 2026: "6"}),
}


def test_the_balances_read_under_their_right_names_are_the_printed_ones(world):
    name = next(n for n, spec in COMPANIES.items() if spec is world.spec)
    if name not in PRINTED_BALANCES:
        pytest.skip("no line of this company was empty for its concept name")
    line, by_year = PRINTED_BALANCES[name]
    for year, millions in by_year.items():
        f = world.facts[(line, year)]
        assert (f.status, f.value) == (Status.OFFICIAL, Decimal(millions) * M), (year, f)
        assert (Flag.JUDGEMENT in f.flags) == (line == "inventories")  # the total element is judged
