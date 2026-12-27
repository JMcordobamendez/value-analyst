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


@pytest.mark.parametrize("first, second, expected", [
    (1_234_567_000, 1_235_000_000, "1234567000"),  # the same figure, in thousands and in millions
    (1_235_000_000, 1_234_567_000, "1234567000"),  # in either order, the finer one is read
    (1_234_567_000, 1_234_000_000, None),  # more than the rounding of the coarser one
    ("1.2", "1.20", "1.2"),
    (0, 400_000, None),  # a zero says nothing about its rounding
    (10, 11, None),  # below thousands nothing is taken for a rounding
    (7, 8, None)])
def test_two_values_inside_one_report_must_agree_within_their_rounding(first, second, expected):
    facts = [fact(filed.LIABILITIES, first), fact(filed.LIABILITIES, second)]
    assert filed.tagged(facts, "EUR") == {"2025": {filed.LIABILITIES: expected}}


def test_a_conflict_in_the_newest_report_is_not_filled_from_an_older_one():
    facts = [fact(filed.LIABILITIES, 6), fact(filed.LIABILITIES, 7, accession="b", filed_on=date(2026, 4, 1)),
             fact(filed.LIABILITIES, 8, accession="b", filed_on=date(2026, 4, 1))]
    assert filed.tagged(facts, "EUR") == {"2025": {filed.LIABILITIES: None}}


def test_the_ifrs17_restatement_of_2022_stands_alone():
    close = date(2022, 12, 31)
    old = report(2022, flow(filed.OLD_PREMIUMS, 50, 2022), fact(filed.LIABILITIES, 900, close),
                 fact(filed.REINSURANCE_ASSETS, 5, close))
    later = {"accession": "b", "filed_on": date(2024, 3, 1)}
    new = report(2023, flow(filed.REVENUE, 60, 2022, **later), fact(filed.LIABILITIES, 800, close, **later))
    assert filed.tagged(filed.clean([old, new]), "EUR") == {
        "2022": {filed.LIABILITIES: "800", filed.REVENUE: "60"}}


def test_the_latest_close_of_the_year_is_the_one_read():
    facts = [fact(filed.LIABILITIES, 6, date(2025, 6, 30)), fact(filed.LIABILITIES, 7)]
    assert filed.tagged(facts, "EUR") == {"2025": {filed.LIABILITIES: "7"}}


@pytest.mark.parametrize("result, expected", [
    (D(100), (D(80), True)),      # revenue - expenses: before reinsurance, the loss of it is added
    (D(80), (D(80), False)),      # revenue - expenses + reinsurance: it is in already
    (D(103), (D(83), True)),      # within one unit of rounding per term
    (D(90), None)])
def test_the_identity_says_whether_the_result_is_before_reinsurance(result, expected):
    found = filed.underwriting(D(1000) * M, D(900) * M, result * M, D(-20) * M)
    assert found == (None if expected is None else (expected[0] * M, expected[1]))


def test_liabilities_said_twice_within_their_rounding_are_one_figure():
    facts = balance(4_469 * M) + [fact("ifrs-full:Liabilities", 4_469 * M + 1000)]
    assert [f.concept for f in filed.fit_liabilities(facts)] == [
        "ifrs-full:EquityAndLiabilities", "ifrs-full:Equity"]


@pytest.mark.parametrize("values", [(4_469, 22_000), (22_000, 4_469)])
def test_a_total_of_liabilities_in_conflict_stays_in_conflict(values):
    """Neither value is dropped, whatever their order: the normaliser sees the two and takes none."""
    facts = balance(values[0] * M) + [fact("ifrs-full:Liabilities", values[1] * M)]
    assert filed.fit_liabilities(facts) == facts


def test_the_three_definitions_and_which_of_them_the_printed_figure_fits():
    formulas = filed.combined_formulas(D(7945), D(40356), D(1230), D(-775))
    assert filed.reproduces(D("0.803"), "80,3", formulas) == [filed.COSTS]
    assert filed.reproduces(D("0.797"), "79.7 %", formulas) == [filed.NET]
    assert filed.reproduces(D("0.95"), "95", formulas) == []
    assert set(filed.combined_formulas(D(1), D(10), None, None)) == {filed.COSTS}


@pytest.mark.parametrize("base, expense, expected", [
    (0, 5, set()), (-10, -20, set()),
    (10, 10, {filed.COSTS, filed.GROSS}), (10, 12, {filed.COSTS, filed.GROSS})])
def test_a_denominator_of_zero_or_less_gives_no_figure(base, expense, expected):
    assert set(filed.combined_formulas(D(1), D(base), D(expense), D(-1))) == expected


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
