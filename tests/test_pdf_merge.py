"""The PDF inside the analysis (Plan 6, Task 12): which figures of a company's PDF reports reach the
series next to those of its primary source (ESEF or the SEC), and how they read downstream.

An official figure is never replaced; the PDF gives the years the primary does not have (whole, never
line by line), the ``note_only`` gaps of a year the primary reports, and the lines a comparative-only
year does not tag."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

import valor.pdf.merge as merge_module
from valor.calc import Grid, calc, from_fact
from valor.chart import load_ifrs, note_only_lines
from valor.cli import _facts, _identity, _own_facts, build_context
from valor.config import Config
from valor.fx import FxBook
from valor.latest import latest
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, NOTE_ONLY, Fact, Flag, Source, Status
from valor.normalise import normalise
from valor.pdf.merge import merge_pdf
from valor.periods import ESEF_FORM
from valor.sec.facts import RawFact
from valor.store import Company

CHART, MAPPING = load_ifrs()
NOTE_ONLY_LINES = note_only_lines(MAPPING, CHART)
D = Decimal


def esef_raw(concept, value, end, *, start=None, unit="EUR"):
    return RawFact(concept=f"ifrs-full:{concept}", unit=unit, start=start, end=end, value=D(value),
                   accession="R2020", form=ESEF_FORM, filed=date(2021, 3, 1), fy=2020, fp="FY")


Y20, Y19 = (date(2020, 1, 1), date(2020, 12, 31)), (date(2019, 1, 1), date(2019, 12, 31))


def esef_primary():
    """One ESEF report, the FY2020 one: 2020 is its own year; 2019 is a comparative that tags revenue and
    the balance, not the EBIT; 2018 has no report. Built with ``normalise``, as the fetch does."""
    raw = [esef_raw("Revenue", "1000", Y20[1], start=Y20[0]),
           esef_raw("Revenue", "900", Y19[1], start=Y19[0]),
           esef_raw("ProfitLossFromOperatingActivities", "120", Y20[1], start=Y20[0]),
           esef_raw("Assets", "5000", Y20[1]), esef_raw("Assets", "4800", Y19[1])]
    return normalise("lei:X", raw, CHART, MAPPING, years=3, source=Source.ESEF_XBRL,
                     note_only=NOTE_ONLY_LINES).facts


def pdf(line, year, value, status=Status.PDF_CHECKED_PARTIAL, *, currency="EUR", end=None, **detail):
    end = end or f"{year}-12-31"
    if value is None:
        return Fact("lei:X", line, year, end, Source.PDF, Status.UNVERIFIED, unit=currency,
                    currency=currency, document="REP", reason="pdf_check_failed:esef_overlap",
                    detail={"check_failed": "esef_overlap", **detail})
    return Fact("lei:X", line, year, end, Source.PDF, status, value=D(value), unit=currency,
                currency=currency, document="REP", page=3, label=line,
                detail={"esef_overlap": "not_compared", **detail})


def at(facts, line, year):
    [found] = [f for f in facts if f.line_item == line and f.fiscal_year == year]
    return found


def merged(pdf_facts, *, own_years=(2020,), currency="EUR", primary=None):
    return merge_pdf(esef_primary() if primary is None else primary, pdf_facts, own_years, currency)


def test_the_primary_built_by_normalise_has_the_shape_the_rules_name():
    primary = esef_primary()
    assert at(primary, "revenue", 2018).reason == NO_FILING_FOR_YEAR
    assert at(primary, "revenue", 2019).value == D(900)  # a comparative: its figure
    assert at(primary, "ebit", 2019).reason == NO_FILING_FOR_YEAR  # a comparative does not tag it
    assert at(primary, "ebit", 2020).value == D(120)
    assert at(primary, "cash", 2020).reason == NOT_TAGGED  # an own year that does not tag it
    assert at(primary, "lease_interest", 2020).reason == NOTE_ONLY


# ---- (a) a year the primary does not have -------------------------------------------------------


def test_a_year_the_primary_does_not_have_is_taken_whole_from_the_pdf():
    figures = [pdf("revenue", 2018, "800", Status.PDF_CHECKED), pdf("ebit", 2018, "80"),
               pdf("total_assets", 2018, "4000", Status.PDF_SINGLE),
               pdf("cash", 2018, None)]  # a quarantined figure is a gap that names its reason
    out, summary = merged(figures)
    year = [f for f in out if f.fiscal_year == 2018]
    assert {f.line_item for f in year} == {"revenue", "ebit", "total_assets", "cash"}
    assert {f.source for f in year} == {Source.PDF}  # none of the primary's placeholders is left
    assert at(out, "revenue", 2018).status == Status.PDF_CHECKED
    assert at(out, "cash", 2018).reason == "pdf_check_failed:esef_overlap"
    assert summary["pdf_years"] == [2018] and summary["left_out"] == []
    Grid(out, chart=CHART)  # one figure per line and year: the grid refuses two


def test_the_years_of_the_primary_are_left_as_they_are_when_the_pdf_adds_a_year():
    primary = esef_primary()
    out, _ = merged([pdf("revenue", 2018, "800")])
    assert [f for f in out if f.fiscal_year in (2019, 2020)] == [
        f for f in primary if f.fiscal_year in (2019, 2020)]


def test_a_year_the_primary_does_not_have_is_never_half_from_each_source():
    out, summary = merged([pdf("revenue", 2018, "800")])  # the PDF reads one line of the year only
    assert {f.source for f in out if f.fiscal_year == 2018} == {Source.PDF}
    assert at(out, "revenue", 2018).value == D(800)
    assert not [f for f in out if f.fiscal_year == 2018 and f.line_item == "ebit"]  # not a half-year
    assert summary["pdf_years"] == [2018]


def test_a_year_without_any_figure_with_a_value_in_the_pdf_stays_as_it_is_and_is_said():
    primary = esef_primary()
    out, summary = merged([pdf("revenue", 2018, None), pdf("ebit", 2018, None)])
    assert [f for f in out if f.fiscal_year == 2018] == [f for f in primary if f.fiscal_year == 2018]
    assert summary["pdf_years"] == []
    assert [e["fiscal_year"] for e in summary["left_out"]] == [2018]
    assert "no figure with a value" in summary["left_out"][0]["why"]


def test_a_pdf_year_in_another_currency_is_left_out_and_said_never_converted():
    primary = esef_primary()
    out, summary = merged([pdf("revenue", 2018, "800", currency="GBP"),
                           pdf("ebit", 2018, "80", currency="GBP")])
    assert [f for f in out if f.fiscal_year == 2018] == [f for f in primary if f.fiscal_year == 2018]
    assert summary["pdf_years"] == []
    assert summary["left_out"] == [{"fiscal_year": 2018, "why": "another currency: GBP, not EUR; "
                                                               "never converted"}]
    # the year of a currency the primary has is taken, in the same call
    out, summary = merged([pdf("revenue", 2018, "800", currency="GBP"), pdf("revenue", 2017, "700")])
    assert at(out, "revenue", 2017).value == D(700) and summary["pdf_years"] == [2017]


def test_a_year_before_every_row_of_the_primary_is_still_the_pdfs():
    out, summary = merged([pdf("revenue", 2016, "700", Status.PDF_SINGLE), pdf("ebit", 2016, "70")])
    assert {f.source for f in out if f.fiscal_year == 2016} == {Source.PDF}
    assert summary["pdf_years"] == [2016]


def test_a_short_period_year_never_enters_the_series_and_is_said():
    short = {"months": 7, "short_period": True}
    out, summary = merged([pdf("revenue", 2018, "400", **short), pdf("ebit", 2018, "40", **short),
                           pdf("revenue", 2017, "700")])
    assert not [f for f in out if f.source == Source.PDF and f.fiscal_year == 2018]
    assert at(out, "revenue", 2018).reason == NO_FILING_FOR_YEAR  # as the primary has it
    assert {"fiscal_year": 2018, "why": "short_period", "months": 7} in summary["left_out"]
    assert summary["short_periods"] == [{"fiscal_year": 2018, "months": 7}]
    assert summary["pdf_years"] == [2017]


# ---- (b) a year the primary reports: only its note_only gaps -----------------------------------


def test_a_note_only_gap_is_filled_by_a_checked_pdf_figure_and_says_so():
    primary = esef_primary()
    out, summary = merged([pdf("lease_interest", 2020, "7", Status.PDF_CHECKED_PARTIAL,
                               esef_overlap="esef_year")])
    filled = at(out, "lease_interest", 2020)
    assert (filled.value, filled.source, filled.status) == (D(7), Source.PDF, Status.PDF_CHECKED_PARTIAL)
    assert filled.detail["filled_from"] == "pdf" and filled.detail["esef_overlap"] == "esef_year"
    assert summary["note_only_filled"] == [{"line_item": "lease_interest", "fiscal_year": 2020}]
    assert [f for f in out if f.line_item != "lease_interest"] == [
        f for f in primary if f.line_item != "lease_interest"]
    Grid(out, chart=CHART)


def test_a_note_only_gap_stays_a_gap_when_the_pdf_figure_is_unverified():
    primary = esef_primary()
    out, summary = merged([pdf("lease_interest", 2020, None)])
    assert out == primary and summary["note_only_filled"] == []


def test_turning_the_ruling_off_leaves_every_note_only_gap_alone(monkeypatch):
    monkeypatch.setattr(merge_module, "NOTE_ONLY_FROM_PDF", False)
    primary = esef_primary()
    out, summary = merged([pdf("lease_interest", 2020, "7")])
    assert out == primary and summary["note_only_filled"] == []
    assert merge_module.NOTE_ONLY_FROM_PDF is False


def test_the_ruling_is_on_by_default():
    assert merge_module.NOTE_ONLY_FROM_PDF is True


def test_an_own_year_does_not_get_its_not_tagged_gaps_filled_from_the_pdf():
    primary = esef_primary()
    out, summary = merged([pdf("cash", 2020, "55"), pdf("lease_interest", 2020, "7")])
    assert at(out, "cash", 2020) == at(primary, "cash", 2020)  # not_tagged stays a gap
    assert at(out, "lease_interest", 2020).value == D(7)  # only the note_only one enters
    assert summary["note_only_filled"] == [{"line_item": "lease_interest", "fiscal_year": 2020}]


def test_a_note_only_gap_is_not_filled_by_a_figure_of_another_currency_or_period():
    primary = esef_primary()
    for bad in (pdf("lease_interest", 2020, "7", currency="GBP"),
                pdf("lease_interest", 2020, "7", end="2020-06-30")):
        out, summary = merged([bad])
        assert out == primary and summary["note_only_filled"] == []


# ---- an official figure is never replaced ------------------------------------------------------


@pytest.mark.parametrize("own_years", [(2020,), None])
def test_a_pdf_figure_never_replaces_an_official_esef_one(own_years):
    primary = esef_primary()
    contradicting = [pdf(line, year, "1") for line in ("revenue", "ebit", "total_assets")
                     for year in (2019, 2020)]
    out, _ = merged(contradicting, own_years=own_years)
    for line, year in (("revenue", 2019), ("revenue", 2020), ("ebit", 2020), ("total_assets", 2019),
                       ("total_assets", 2020)):
        assert at(out, line, year) == at(primary, line, year)
        assert at(out, line, year).source == Source.ESEF_XBRL


# ---- (c) a year the primary has only as a comparative ----------------------------------------


def test_a_comparative_only_esef_year_keeps_its_esef_figures_even_when_check_3_failed_on_that_line():
    primary = esef_primary()
    # check 3 failed on revenue: the PDF figure is unverified; and a PDF revenue that differs is no better
    for figure in (pdf("revenue", 2019, None), pdf("revenue", 2019, "905")):
        out, _ = merged([figure, pdf("total_assets", 2019, "4790")])
        assert at(out, "revenue", 2019) == at(primary, "revenue", 2019)
        assert at(out, "revenue", 2019).source == Source.ESEF_XBRL
        assert at(out, "total_assets", 2019) == at(primary, "total_assets", 2019)


def test_a_comparative_only_year_is_not_taken_whole_though_it_counts_as_reported():
    out, summary = merged([pdf("revenue", 2019, "905"), pdf("ebit", 2019, "110")])
    assert summary["pdf_years"] == []  # 2019 is the primary's (reported), not a PDF year
    assert at(out, "revenue", 2019).source == Source.ESEF_XBRL


def test_a_comparative_only_esef_year_takes_from_the_pdf_only_the_lines_it_lacks():
    primary = esef_primary()
    out, summary = merged([pdf("ebit", 2019, "110", Status.PDF_CHECKED_PARTIAL),
                           pdf("revenue", 2019, "905"),
                           pdf("cash", 2019, "50", Status.PDF_SINGLE, esef_overlap=None)])
    ebit = at(out, "ebit", 2019)  # the placeholder is gone: one figure for the line and the year
    assert (ebit.value, ebit.source, ebit.status) == (D(110), Source.PDF, Status.PDF_CHECKED_PARTIAL)
    assert ebit.detail["esef_overlap"] == "not_compared" and ebit.detail["filled_from"] == "pdf"
    assert at(out, "cash", 2019).status == Status.PDF_SINGLE  # each with its own state
    assert at(out, "revenue", 2019) == at(primary, "revenue", 2019)
    assert summary["comparative_filled"] == [{"line_item": "cash", "fiscal_year": 2019},
                                             {"line_item": "ebit", "fiscal_year": 2019}]
    assert len([f for f in out if f.line_item == "ebit" and f.fiscal_year == 2019]) == 1
    Grid(out, chart=CHART)  # and the grid sees one figure per line and year


def test_a_comparative_only_year_fills_a_line_with_no_row_at_all():
    primary = [f for f in esef_primary() if not (f.line_item == "ebit" and f.fiscal_year == 2019)]
    out, _ = merged([pdf("ebit", 2019, "110")], primary=primary)
    assert at(out, "ebit", 2019).value == D(110)


def test_a_comparative_only_year_line_the_pdf_has_unverified_stays_a_gap():
    primary = esef_primary()
    out, summary = merged([pdf("ebit", 2019, None)])
    assert at(out, "ebit", 2019) == at(primary, "ebit", 2019)
    assert at(out, "ebit", 2019).reason == NO_FILING_FOR_YEAR and summary["comparative_filled"] == []


def test_a_comparative_only_year_never_fills_a_conflict_or_an_unmapped_gap():
    primary = esef_primary()
    conflict = replace(at(primary, "ebit", 2019), status=Status.CONFLICT, reason="conflict:twins")
    primary = [conflict if f is at(primary, "ebit", 2019) else f for f in primary]
    out, _ = merged([pdf("ebit", 2019, "110"), pdf("cash", 2019, "50")], primary=primary)
    assert at(out, "ebit", 2019) == conflict
    assert at(out, "cash", 2019).value == D(50)  # a plain no_filing_for_year row is the gap to fill


# ---- the year of a company only in PDF ------------------------------------------------------------


def test_the_state_marks_follow_the_figures_into_the_series():
    out, _ = merged([pdf("revenue", 2018, "800", Status.PDF_CHECKED),
                     pdf("total_assets", 2018, "4000", Status.PDF_SINGLE)])
    assert from_fact(at(out, "revenue", 2018)).mark == "P"
    assert from_fact(at(out, "total_assets", 2018)).mark == "P¹"


def test_the_metrics_of_a_pdf_year_carry_the_weakest_status():
    out, _ = merged([pdf("revenue", 2018, "800", Status.PDF_CHECKED_PARTIAL),
                     pdf("ebit", 2018, "80", Status.PDF_CHECKED)])
    g = Grid(out, chart=CHART)
    margin = calc("m", lambda a, b: a / b, g.v("ebit", 2018), g.v("revenue", 2018))
    assert margin.status == Status.PDF_CHECKED_PARTIAL and margin.mark == "P½"
    official = calc("m", lambda a, b: a / b, g.v("ebit", 2020), g.v("revenue", 2020))
    assert official.mark == "✓"
    mixed = calc("m", lambda a, b: a + b, g.v("revenue", 2018), g.v("revenue", 2020))
    assert mixed.mark == "P½"  # ✓ and P½: the weakest


def test_a_year_taken_from_the_pdf_brings_its_derived_lines_and_none_of_the_primarys_placeholders():
    # 6840d26: the derived figure replaces the placeholder of its line and year; the grid sees one
    derived = pdf("gross_profit", 2018, "300", Status.PDF_CHECKED_PARTIAL,
                  derived="accounting identity: gross profit = revenue - cost of sales")
    out, _ = merged([pdf("revenue", 2018, "800"), pdf("cost_of_sales", 2018, "500"), derived])
    assert at(out, "gross_profit", 2018).detail["derived"].startswith("accounting identity")
    assert at(out, "gross_profit", 2018).source == Source.PDF
    assert not [f for f in out if f.fiscal_year == 2018 and f.source == Source.ESEF_XBRL]
    Grid(out, chart=CHART)  # raises on two figures of a line and a year


def test_the_placeholder_of_the_primary_does_not_stay_next_to_the_derived_line_of_the_pdf():
    figures = [pdf("revenue", 2018, "800"),
               pdf("gross_profit", 2018, "300", derived="accounting identity: gross profit")]
    out, _ = merged(figures)
    assert len([f for f in out if f.line_item == "gross_profit" and f.fiscal_year == 2018]) == 1


def test_the_interim_pdf_figures_are_never_part_of_the_annual_merge():
    interim = replace(pdf("revenue", 2018, "400"), flags=(Flag.INTERIM,), period_start="2018-01-01",
                      detail={"months": 6, "form": "pdf-interim"})
    out, summary = merged([interim])
    assert out == esef_primary() and summary["pdf_years"] == []


# ---- the command layer: a company only in PDF, and the interims -------------------------------------


def ctx_of(tmp_path):
    return build_context(Config(tmp_path / "data", sec_user_agent="valor tests@example.com",
                                offline=True))


def store_company(ctx, company, **by_source):
    ctx.store.upsert_company(company)
    for source, facts in by_source.items():
        ctx.store.replace_facts(company.company_id, Source(source), facts)


def only_pdf_company():
    return Company("pdf:CH0000000001", "Alpina", isin="CH0000000001", accounting_standard="ifrs-full",
                   currency="CHF", fetched_on="2026-11-17", detail={"source": "pdf"})


def test_a_company_only_in_pdf_reads_its_pdf_figures_without_a_merge(tmp_path):
    ctx = ctx_of(tmp_path)
    company = only_pdf_company()
    figures = [replace(pdf("revenue", y, "800", currency="CHF"), company_id=company.company_id)
               for y in (2021, 2022)]
    store_company(ctx, company, pdf=figures)
    facts = _facts(ctx, company)
    assert sorted((f.fiscal_year, f.source, f.value) for f in facts) == [
        (2021, Source.PDF, D(800)), (2022, Source.PDF, D(800))]
    assert _own_facts(ctx, company) == facts


def test_a_company_only_in_pdf_never_reads_a_short_period_year_into_the_series(tmp_path):
    ctx = ctx_of(tmp_path)
    company = only_pdf_company()
    figures = [replace(pdf("revenue", 2021, "800", currency="CHF"), company_id=company.company_id),
               replace(pdf("revenue", 2022, "300", currency="CHF", months=5, short_period=True),
                       company_id=company.company_id)]
    store_company(ctx, company, pdf=figures)
    assert [f.fiscal_year for f in _facts(ctx, company)] == [2021]
    identity = _identity(ctx, company, [2021, 2022])
    assert identity["pdf"]["short_periods"] == [{"fiscal_year": 2022, "months": 5}]
    assert identity["years"] == {"pdf": [2021]}


def esef_company():
    return Company("lei:X", "Ejemplo", lei="X", accounting_standard="ifrs-full", currency="EUR",
                   fetched_on="2026-11-17", detail={"source": "esef_xbrl", "esef": {"reports": {"2020": {}}}})


def test_the_facts_of_an_esef_company_merge_its_pdf_years_under_its_own_company_id(tmp_path):
    ctx = ctx_of(tmp_path)
    company = esef_company()
    store_company(ctx, company, esef_xbrl=esef_primary(),
                  pdf=[pdf("revenue", 2018, "800"), pdf("ebit", 2019, "110"), pdf("revenue", 2019, "1")])
    facts = _facts(ctx, company)
    assert at(facts, "revenue", 2018).source == Source.PDF
    assert at(facts, "ebit", 2019).source == Source.PDF  # the line its comparative lacks
    kept = at(facts, "revenue", 2019)
    assert kept.source == Source.ESEF_XBRL and kept.value == D(900)
    identity = _identity(ctx, company, [2018, 2019, 2020])
    assert identity["years"]["pdf"] == [2018, 2019]
    assert identity["pdf"]["years"] == {"pdf_checked": [], "pdf_checked_partial": [2018, 2019],
                                        "pdf_single": []}


def test_a_company_without_pdf_figures_reads_exactly_what_it_read_before(tmp_path):
    ctx = ctx_of(tmp_path)
    company = esef_company()
    store_company(ctx, company, esef_xbrl=esef_primary())
    assert _facts(ctx, company) == ctx.store.facts(company.company_id, source=Source.ESEF_XBRL)
    assert "pdf" not in _identity(ctx, company, [2019, 2020])


def interim_fact(source, line, period, value, status, *, concept=None, months=None, currency="EUR"):
    start, end = {"H": ("2021-01-01", "2021-06-30"), "PH": ("2020-01-01", "2020-06-30")}[period]
    months = months or 6
    return Fact("lei:X", line, 2021, end, source, status, period_start=start, value=D(value),
                unit=currency, currency=currency, document="HALF", concept=concept,
                flags=(Flag.INTERIM,), detail={"months": months, "form": "pdf-interim" if source == Source.PDF
                                               else "10-Q", "filed": "2021-08-01", "fiscal_year": 2021})


def test_the_interim_pdf_figures_reach_latest(tmp_path):
    ctx = ctx_of(tmp_path)
    company = esef_company()
    own_annual = esef_primary()
    halves = [interim_fact(Source.PDF, "revenue", "H", "500", Status.PDF_CHECKED_PARTIAL),
              interim_fact(Source.PDF, "revenue", "PH", "450", Status.PDF_CHECKED_PARTIAL)]
    store_company(ctx, company, esef_xbrl=own_annual)
    ctx.store.replace_facts(company.company_id, Source.PDF, halves)
    interim = _facts(ctx, company, interim=True)
    assert sorted(f.period_end for f in interim) == ["2020-06-30", "2021-06-30"]
    assert _facts(ctx, company) == ctx.store.facts(company.company_id, source=Source.ESEF_XBRL)  # annual only
    out = latest(company, _facts(ctx, company), interim, None, FxBook({}), CHART, MAPPING,
                 today=date(2021, 9, 1))
    assert out["available"] is True and out["report"]["document"] == "HALF"
    assert out["report"]["fiscal_year"] == 2021 and out["report"]["form"] == "pdf-interim"
    revenue = out["year_to_date"]["lines"]["revenue"]
    assert (revenue["current"]["value"], revenue["prior"]["value"]) == (D(500), D(450))
    assert revenue["current"]["mark"] == "P½"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(1000) + D(500) - D(450)  # fy + ytd - prior ytd
    assert out["ltm"]["lines"]["revenue"]["notes"] == ["ltm:fy+ytd-prior_ytd", "ltm:mixed_sources"]


def test_an_interim_of_the_primary_wins_over_the_same_period_in_pdf(tmp_path):
    ctx = ctx_of(tmp_path)
    company = esef_company()
    own = interim_fact(Source.ESEF_XBRL, "revenue", "H", "501", Status.OFFICIAL, concept="ifrs-full:Revenue")
    store_company(ctx, company, esef_xbrl=[*esef_primary(), own])
    ctx.store.replace_facts(company.company_id, Source.PDF, [
        interim_fact(Source.PDF, "revenue", "H", "500", Status.PDF_CHECKED_PARTIAL),
        interim_fact(Source.PDF, "revenue", "PH", "450", Status.PDF_CHECKED_PARTIAL)])
    interim = _facts(ctx, company, interim=True)
    assert [(f.source, f.value) for f in interim if f.period_end == "2021-06-30"] == [
        (Source.ESEF_XBRL, D(501))]
    assert [(f.source, f.value) for f in interim if f.period_end == "2020-06-30"] == [
        (Source.PDF, D(450))]


# ---- fix round 1 ---------------------------------------------------------------------------------


def test_a_ratio_on_a_derived_pdf_line_carries_the_derived_note_and_the_pdf_mark():
    from valor.marks import mark_of
    from valor.metrics.returns import gross_margin

    derived = pdf("gross_profit", 2018, "300", Status.PDF_CHECKED_PARTIAL,
                  derived="accounting identity: gross profit = revenue - cost of sales")
    out, _ = merged([pdf("revenue", 2018, "800", Status.PDF_CHECKED), derived])
    margin = gross_margin(Grid(out, chart=CHART), 2018)
    assert margin.value == D(300) / D(800)
    assert "derived:identity" in margin.notes  # the footnote of a computed figure survives the ratio
    assert margin.status == Status.PDF_CHECKED_PARTIAL
    assert mark_of(margin.value, margin.status, margin.flags) == "P½"


def two_currency_primary():
    """A primary that changed its presentation currency: EUR in 2019, USD in 2020."""
    return [replace(f, currency="USD", unit="USD") if f.fiscal_year == 2020 and f.value is not None else f
            for f in esef_primary()]


def test_a_primary_in_two_currencies_takes_a_pdf_figure_only_in_the_currency_of_its_own_year():
    primary = two_currency_primary()
    own = merge_module.facts_currency(primary)
    assert own is None  # the company has no one currency
    out, summary = merge_pdf(primary, [pdf("ebit", 2019, "77", currency="GBP")], (2020,), own)
    assert at(out, "ebit", 2019).reason == NO_FILING_FOR_YEAR and summary["comparative_filled"] == []
    assert "another currency: GBP, not EUR" in summary["left_out"][0]["why"]  # 2019 is EUR
    out, summary = merge_pdf(primary, [pdf("ebit", 2019, "77", currency="EUR")], (2020,), own)
    assert at(out, "ebit", 2019).value == D(77) and summary["comparative_filled"] == [
        {"line_item": "ebit", "fiscal_year": 2019}]  # the year's own currency is the one that counts


def test_a_year_of_two_currencies_in_the_primary_takes_no_pdf_figure_and_says_so():
    primary = [replace(f, currency="USD", unit="USD") if f.line_item == "revenue" and f.value is not None
               else f for f in esef_primary()]  # 2019 and 2020: revenue in USD, assets in EUR
    out, summary = merge_pdf(primary, [pdf("ebit", 2019, "77", currency="EUR")], (2020,), None)
    assert at(out, "ebit", 2019).reason == NO_FILING_FOR_YEAR
    assert "is not one: EUR, USD" in summary["left_out"][0]["why"]


def test_a_whole_year_is_refused_when_the_primary_has_no_one_currency():
    out, summary = merge_pdf(two_currency_primary(), [pdf("revenue", 2018, "800")], (2020,), None)
    assert summary["pdf_years"] == [] and "currency is not one" in summary["left_out"][0]["why"]
    assert at(out, "revenue", 2018).reason == NO_FILING_FOR_YEAR


def test_an_assumed_zero_of_a_year_only_the_pdf_reports_takes_the_weakest_pdf_status():
    from valor.calc import ASSUMED_ZERO
    from valor.marks import mark_of
    from valor.metrics.blocks import financial_debt

    out, _ = merged([pdf("revenue", 2018, "800", Status.PDF_CHECKED),
                     pdf("total_assets", 2018, "4000", Status.PDF_SINGLE)])
    debt = financial_debt(Grid(out, chart=CHART), 2018)  # no debt line read: assumed zero
    assert debt.value == D(0) and debt.status == Status.PDF_SINGLE
    assert any(n.startswith(ASSUMED_ZERO) for n in debt.notes)  # the «tratada como 0» footnote stays
    assert mark_of(debt.value, debt.status, debt.flags).startswith("P¹")
    official = financial_debt(Grid(out, chart=CHART), 2020)  # an ESEF year: an official zero, as before
    assert official.status != Status.PDF_SINGLE and not mark_of(
        official.value, official.status, official.flags).startswith("P")


def test_an_assumed_zero_is_official_again_in_a_year_with_a_figure_of_another_source():
    from valor.calc import assumed_zero

    out, _ = merged([pdf("lease_interest", 2020, "5", Status.PDF_SINGLE)])  # a note_only fill of an own year
    zero = Grid(out, chart=CHART).opt("st_debt", 2020)
    assert zero.value == D(0) and zero.status == Status.OFFICIAL  # the year has ESEF figures
    assert assumed_zero("x", "y").status == Status.OFFICIAL  # the default stays


def test_a_line_a_pdf_year_did_not_give_is_a_gap_where_its_statement_printed_a_row_nobody_read():
    from valor.pdf.merge import NOT_READ_IN_PDF, unmapped_periods, with_unread_gaps

    out, _ = merged([pdf("revenue", 2018, "800"), pdf("total_assets", 2018, "4000"),
                     pdf("cash", 2018, "30")])
    facts = with_unread_gaps(out, {("bs", 2018)}, CHART)
    g = Grid(facts, chart=CHART)
    gap = g.opt("st_debt", 2018)
    assert gap.value is None and gap.reason == NOT_READ_IN_PDF  # never an assumed zero
    assert g.opt("lt_debt", 2018).value is None
    assert g.v("revenue", 2018).value == D(800) and g.v("cash", 2018).value == D(30)  # what was read stays
    income_line = g.opt("dep_rou", 2018)  # the income statement printed nothing nobody read: still a zero
    assert income_line.value == D(0) and income_line.status == Status.PDF_CHECKED_PARTIAL
    assert [f for f in facts if f.fiscal_year == 2020] == [f for f in out if f.fiscal_year == 2020]
    assert not [f for f in facts if f.fiscal_year == 2019 and f.reason == NOT_READ_IN_PDF]  # not PDF's
    def row(report, check, statement, year, line=None):
        return {"report_id": report, "check_failed": check, "line_item": line,
                "body": {"statement": statement, "year": year}}
    rows = [row("r1", "label_not_mapped", "balance", 2018), row("r2", "label_not_mapped", "balance", 2017),
            row("r1", "sign", "income", 2018, "revenue"), row("r1", "label_not_mapped", "notes", 2018)]
    assert unmapped_periods(rows) == {("bs", 2018), ("bs", 2017)}  # a note has no statement; a row with a
    # line was read (and failed a check): it is no row nobody read
    assert unmapped_periods(rows, interim_reports=["r2"]) == {("bs", 2018)}  # an interim is no annual year


def test_a_company_only_in_pdf_reads_an_absent_line_as_a_gap_when_its_statement_has_an_unmapped_row(
        tmp_path):
    ctx = ctx_of(tmp_path)
    company = only_pdf_company()
    figures = [replace(pdf(line, 2022, v, currency="CHF"), company_id=company.company_id)
               for line, v in (("revenue", "800"), ("total_assets", "4000"))]
    store_company(ctx, company, pdf=figures)
    assert not [f for f in _facts(ctx, company) if f.reason == "not_read_in_pdf"]
    ctx.store.replace_pdf_quarantine(company.company_id, [
        {"report_id": "r1", "cid": "c1", "check_failed": "label_not_mapped", "why": "no line for the label",
         "body": {"statement": "balance", "year": 2022, "label": "Bank borrowings"}}])
    facts = _facts(ctx, company)
    gaps = {f.line_item for f in facts if f.reason == "not_read_in_pdf"}
    assert {"st_debt", "lt_debt"} <= gaps and "revenue" not in gaps and "dep_rou" not in gaps
    assert all(f.fiscal_year == 2022 for f in facts)


def test_a_row_refused_before_any_line_is_known_also_counts_as_a_row_nobody_read():
    from valor.pdf.merge import unmapped_periods

    rows = [{"report_id": "r1", "check_failed": code, "line_item": None,
             "body": {"statement": "balance", "year": 2018, "label": "Bank borrowings"}}
            for code in ("label_override_conflict", "candidates_shape", "candidates_duplicate_id")]
    assert unmapped_periods(rows) == {("bs", 2018)}
    assert unmapped_periods([{**rows[0], "line_item": "st_debt"}]) == set()


def test_a_row_whose_page_is_not_its_statements_counts_as_unread_in_every_statement_of_its_year():
    # the statement it claims is not the one it is printed in, so it may be a row of any of them
    from valor.pdf.merge import unmapped_periods

    row = {"report_id": "r1", "check_failed": "outside_statement", "line_item": None,
           "body": {"statement": "income", "year": 2018, "label": "Non-controlling interests"}}
    assert unmapped_periods([row]) == {("is", 2018), ("bs", 2018), ("cf", 2018)}
    note = {**row, "body": {**row["body"], "statement": "notes"}}  # a note row on a statement's page too
    assert unmapped_periods([note]) == {("is", 2018), ("bs", 2018), ("cf", 2018)}
    assert unmapped_periods([row], interim_reports=["r1"]) == set()
    # a row whose page does not prove its statement may be any statement's too (fix round 2)
    unproven = {**row, "check_failed": "statement_unproven"}
    assert unmapped_periods([unproven]) == {("is", 2018), ("bs", 2018), ("cf", 2018)}


def test_a_company_only_in_pdf_does_not_assume_a_zero_where_a_row_was_refused_by_an_override_conflict(
        tmp_path):
    ctx = ctx_of(tmp_path)
    company = only_pdf_company()
    figures = [replace(pdf(line, 2022, v, currency="CHF"), company_id=company.company_id)
               for line, v in (("revenue", "800"), ("total_assets", "4000"))]
    store_company(ctx, company, pdf=figures)
    ctx.store.replace_pdf_quarantine(company.company_id, [
        {"report_id": "r1", "cid": "c1", "check_failed": "label_override_conflict", "why": "two overrides",
         "body": {"statement": "balance", "year": 2022, "label": "Bank borrowings"}}])
    facts = _facts(ctx, company)
    gaps = {f.line_item for f in facts if f.reason == "not_read_in_pdf"}
    assert {"st_debt", "lt_debt"} <= gaps and "revenue" not in gaps
    assert Grid(facts, chart=ctx.chart).opt("st_debt", 2022).value is None  # never an assumed zero


def test_a_pdf_interim_never_shadows_an_own_one_whose_end_is_a_day_further():
    own = replace(pdf("revenue", 2021, "500", Status.OFFICIAL), source=Source.ESEF_XBRL,
                  flags=(Flag.INTERIM,), period_start="2021-01-01", period_end="2021-06-30",
                  detail={"months": 6})
    near = replace(pdf("revenue", 2021, "499", Status.PDF_CHECKED_PARTIAL), flags=(Flag.INTERIM,),
                   period_start="2021-01-01", period_end="2021-06-29", detail={"months": 6})
    far = replace(near, period_start="2021-04-01", period_end="2021-09-30", detail={"months": 6})
    other_line = replace(near, line_item="ebit", value=D(50))
    short = replace(near, period_start="2021-04-01", detail={"months": 3})
    kept = merge_module.with_interims([own], [near, far, other_line, short])
    assert [(f.line_item, f.period_end, f.detail["months"]) for f in kept] == [
        ("revenue", "2021-06-30", 6), ("revenue", "2021-09-30", 6), ("ebit", "2021-06-29", 6),
        ("revenue", "2021-06-29", 3)]  # only the PDF six months within a week of the own ones go
    out = merge_module.with_interims([replace(own, value=None, status=Status.MISSING, reason="not_tagged")],
                                     [near])
    assert near in out  # an own gap holds no figure: the PDF one stays


# ---- the label of a PDF year (final review, finding 1) ------------------------------------------


def march_primary():
    """A March filer in ESEF: the year that ends on 31 March 2022 is 2021 (decision 0002), its
    comparative, which ends on 31 March 2021, is 2020."""
    def esef(year, end, value):
        return Fact("lei:X", "revenue", year, end, Source.ESEF_XBRL, Status.OFFICIAL, value=D(value),
                    unit="GBP", currency="GBP")
    return [esef(2021, "2022-03-31", 130), esef(2020, "2021-03-31", 120)]


def test_a_march_year_end_in_pdf_continues_the_esef_series_under_the_engines_labels():
    """The PDF years that end on 31 March 2020 and 2019 are 2019 and 2018: the series runs 2018 to 2021
    with no year lost and none twice."""
    stored = [pdf("revenue", 2019, "110", currency="GBP", end="2020-03-31"),
              pdf("revenue", 2018, "100", currency="GBP", end="2019-03-31")]
    out, summary = merged(stored, own_years=(2021,), currency="GBP", primary=march_primary())
    assert sorted((f.fiscal_year, f.period_end, f.value) for f in out) == [
        (2018, "2019-03-31", D(100)), (2019, "2020-03-31", D(110)),
        (2020, "2021-03-31", D(120)), (2021, "2022-03-31", D(130))]
    assert summary["pdf_years"] == [2018, 2019] and summary["left_out"] == []


def test_a_pdf_year_labelled_as_printed_rather_than_by_its_end_is_left_out_never_merged():
    """A year stored under the label the page prints (2020 for the year to 31 March 2020) would take the
    place of another year's figures: it is left out and said, whatever stored it."""
    stored = [pdf("revenue", 2020, "110", currency="GBP", end="2020-03-31"),
              pdf("revenue", 2019, "100", currency="GBP", end="2019-03-31")]
    out, summary = merged(stored, own_years=(2021,), currency="GBP", primary=march_primary())
    assert at(out, "revenue", 2020).value == D(120)  # the ESEF comparative stands
    assert {f.source for f in out} == {Source.ESEF_XBRL}
    assert summary["pdf_years"] == []
    assert [(x["fiscal_year"], x["why"].split(":")[0]) for x in summary["left_out"]] == [
        (2019, "mislabelled"), (2020, "mislabelled")]


def test_a_december_pdf_year_one_year_off_is_left_out():
    out, summary = merged([pdf("revenue", 2017, "800", end="2018-12-31")])
    assert at(out, "revenue", 2018).reason == NO_FILING_FOR_YEAR
    assert not [f for f in out if f.source == Source.PDF]
    assert summary["left_out"][0]["fiscal_year"] == 2017 and "2018" in summary["left_out"][0]["why"]


# ---- final review, finding 4: an interim's unread row is no assumed zero ----------------------------


def h1_report(tmp_path, company_id):
    from test_pdf_assemble import interim as acme_interim

    report, bodies = acme_interim(tmp_path / "acme", 2025)
    return replace(report, company_id=company_id), bodies


def h1(line, value, *, start="2025-01-01", end="2025-06-30", company_id="pdf:CH0000000001"):
    instant = CHART.line(line).kind == "instant"
    return Fact(company_id, line, 2025, end, Source.PDF, Status.PDF_CHECKED_PARTIAL,
                period_start=None if instant else start, value=D(value), unit="CHF", currency="CHF",
                document="H1", flags=(Flag.INTERIM,),
                detail={"months": 6, "filed": "2025-07-28", "form": "pdf-interim", "fiscal_year": 2025})


def unread_row(report_id, statement="balance", column="current", year=2025, check="label_not_mapped"):
    return {"report_id": report_id, "cid": "c99", "check_failed": check, "why": "no line for the label",
            "line_item": None,
            "body": {"statement": statement, "year": year, "column": column, "label": "Bank borrowings"}}


def test_the_rows_nobody_read_in_an_interim_are_placed_at_the_period_of_their_column(tmp_path):
    from valor.pdf.merge import unmapped_interim_periods

    report, _ = h1_report(tmp_path, "c")
    rid = report.report_id
    rows = [unread_row(rid), unread_row(rid, "income", "comparative", 2024),
            unread_row(rid, "notes"), {**unread_row(rid, "cash_flow"), "line_item": "cfo"},
            unread_row(rid, "income", check="outside_statement")]
    assert unmapped_interim_periods(rows, [report]) == {
        ("bs", None, "2025-06-30"), ("is", "2024-01-01", "2024-06-30"),
        ("is", "2025-01-01", "2025-06-30"), ("cf", "2025-01-01", "2025-06-30")}
    annual = replace(report, kind="annual", report_id="other")
    assert unmapped_interim_periods([unread_row("other")], [annual]) == set()  # an annual's are not here
    # a row read into a line (that then failed a check) is not a row nobody read
    assert unmapped_interim_periods([{**unread_row(rid, "cash_flow"), "line_item": "cfo"}], [report]) == set()


def test_the_rows_nobody_read_in_an_annual_report_are_placed_in_no_interim_period(tmp_path):
    from test_pdf_assemble import build as acme_annual

    from valor.pdf.merge import unmapped_interim_periods

    annual, _ = acme_annual(tmp_path, 2024)  # a report of its own, whose header loads: the annual rule's
    rows = [unread_row(annual.report_id, year=2024), unread_row(annual.report_id, "income", year=2024)]
    assert unmapped_interim_periods(rows, [annual]) == set()


def test_an_interim_flow_period_gets_no_gap_of_a_balance_line():
    from valor.pdf.merge import with_unread_interim_gaps

    facts = with_unread_interim_gaps([h1("cfo", "70")], {("cf", "2025-01-01", "2025-06-30")}, CHART)
    gaps = [f for f in facts if f.reason == "not_read_in_pdf"]
    assert gaps and {"cash_cf", "cash_disposal_group"}.isdisjoint(f.line_item for f in gaps)
    assert {f.period_start for f in gaps} == {"2025-01-01"}  # the cash at the end is a balance, not a flow


def test_an_interim_line_its_statement_printed_unread_is_a_gap_never_an_assumed_zero(tmp_path):
    ctx = ctx_of(tmp_path)
    company = only_pdf_company()
    cid = company.company_id
    annual = [replace(pdf(line, 2024, v, currency="CHF"), company_id=cid)
              for line, v in (("revenue", "800"), ("st_debt", "300"), ("lt_debt", "450"),
                              ("cash", "90"), ("total_assets", "1900"))]
    halves = [h1("revenue", "420", company_id=cid), h1("revenue", "400", start="2024-01-01",
                                                       end="2024-06-30", company_id=cid),
              h1("lt_debt", "500", company_id=cid), h1("cash", "100", company_id=cid),
              h1("total_assets", "2000", company_id=cid)]
    store_company(ctx, company, pdf=[*annual, *halves])
    report, bodies = h1_report(tmp_path, cid)
    ctx.store.put_pdf_report(report, bodies)

    def debt():
        interim = _facts(ctx, company, interim=True)
        out = latest(company, _facts(ctx, company), interim, None, FxBook({}), CHART, MAPPING,
                     today=date(2025, 9, 1))
        return interim, out["balance_sheet"]["financial_debt"]

    interim, before = debt()
    assert before["value"] == D(500)  # nothing unread: the short-term debt the half does not print is none
    ctx.store.replace_pdf_quarantine(cid, [unread_row(report.report_id)])
    interim, after = debt()
    assert after["value"] is None and "not_read_in_pdf" in str(after)  # «Bank borrowings» may be that debt
    gaps = {(f.line_item, f.period_start, f.period_end) for f in interim if f.reason == "not_read_in_pdf"}
    assert ("st_debt", None, "2025-06-30") in gaps and not {g for g in gaps if g[0] in ("lt_debt", "cash")}
    assert all(f.period_start is None for f in interim if f.reason == "not_read_in_pdf")  # the balance's only
    assert not [f for f in _facts(ctx, company) if f.reason == "not_read_in_pdf"]  # the annual years stay


def test_an_interim_period_another_source_gives_gets_no_pdf_gap(tmp_path):
    from valor.pdf.merge import with_unread_interim_gaps

    own = [replace(h1("total_assets", "2000"), source=Source.ESEF_XBRL, status=Status.OFFICIAL,
                   company_id="lei:X")]
    pdf_half = [replace(h1("cash", "100"), company_id="lei:X")]
    facts = with_unread_interim_gaps([*own, *pdf_half], {("bs", None, "2025-06-30")}, CHART)
    assert facts == [*own, *pdf_half]  # the period is not the PDF's alone: its absent lines are the filer's
