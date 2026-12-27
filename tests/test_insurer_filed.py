"""What an insurer needs from its filings (spec of insurers, B and F), on hand-made facts and figures."""

from __future__ import annotations

from dataclasses import replace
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


def report(fiscal_year, *facts, end=None):
    end = end or date(fiscal_year, 12, 31)
    return EsefReport(filing_id="f", lei="L", fiscal_end=end, fiscal_year=fiscal_year,
                      kind="consolidated", facts=list(facts))


def test_nothing_an_old_filing_says_of_2022_stays_but_dividends():
    old = report(2022, flow(filed.REVENUE, 1, 2022), flow("ifrs-full:DividendsPaid", 2, 2022),
                 flow("ifrs-full:NetEarnedPremium", 3, 2021))
    new = report(2023, flow(filed.REVENUE, 4, 2022), fact("ifrs-full:Equity", 5, date(2021, 12, 31)))
    assert sorted(f.value for f in filed.clean([old, new])) == [2, 3, 4]


def test_a_year_that_began_before_2023_is_ifrs4_wherever_it_closes():
    june = date(2023, 6, 30)
    old = report(2023, fact(filed.REVENUE, 1, june, start=date(2022, 7, 1)),
                 fact("ifrs-full:DividendsPaid", 2, june, start=date(2022, 7, 1)), end=june)
    silent = report(2023, fact(filed.LIABILITIES, 3, june), end=june)  # no flow says when its year began
    close = date(2024, 6, 30)
    new = report(2024, fact(filed.REVENUE, 4, close, start=date(2023, 7, 1)), end=close)
    assert sorted(f.value for f in filed.clean([old, silent, new])) == [2, 4]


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
    # the newest balance, and the account of the only report that gives one, in conflict within it
    assert filed.tagged(facts, "EUR") == {"2025": {filed.REVENUE: None, filed.LIABILITIES: "8"}}
    assert filed.tagged(facts[:3], "EUR") == {"2025": {filed.REVENUE: None, filed.LIABILITIES: "7"}}


def test_a_year_is_read_from_one_report_and_what_it_does_not_give_is_a_gap():
    """The -20 of the older report would give 60 beside the restated 700, 620 and 80: it looks right."""
    later = {"accession": "b", "filed_on": date(2026, 3, 1)}
    old = [flow(concept, value, 2024, filed_on=date(2025, 3, 1)) for concept, value in (
        (filed.REVENUE, 690), (filed.EXPENSES, 610), (filed.RESULT, 80), (filed.REINSURANCE, -20))]
    new = [flow(concept, value, 2024, **later) for concept, value in (
        (filed.REVENUE, 700), (filed.EXPENSES, 620), (filed.RESULT, 80))]
    assert filed.tagged(old + new, "EUR") == {
        "2024": {filed.REVENUE: "700", filed.EXPENSES: "620", filed.RESULT: "80"}}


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


@pytest.mark.parametrize("result, proof, expected", [
    (100, -20, (80, True)),      # revenue - expenses: before reinsurance, the loss of it is added
    (100, None, (None, True)),   # no identity has the reinsurance in it: nothing says its sign
    (100, 20, (120, True)),      # the record says the opposite sign to the tag: the record wins
    (100, -30, (70, True)),      # or another size
    (80, 20, None),              # by the record no identity holds, whatever the tag says
    (80, None, (80, False)),     # revenue - expenses + reinsurance: it is in already, and its sign proved
    (103, -20, (83, True)),      # within one unit of rounding per term
    (90, -20, None)])
def test_the_identity_says_whether_the_result_is_before_reinsurance(result, proof, expected):
    found = filed.underwriting(D(1000) * M, D(900) * M, D(result) * M, D(-20) * M,
                               None if proof is None else D(proof) * M)
    if expected is None:
        assert found is None
    else:
        assert found == (None if expected[0] is None else D(expected[0]) * M, expected[1])


def test_a_record_of_no_reinsurance_wins_over_the_tag():
    assert filed.underwriting(D(1000) * M, D(900) * M, D(100) * M, D(-20) * M, D(0)) == (D(100) * M, True)


def test_with_no_reinsurance_there_is_no_sign_to_prove():
    assert filed.underwriting(D(1000), D(900), D(100), D(0)) == (100, True)


def test_negative_premiums_ceded_give_no_net_ratio():
    assert set(filed.combined_formulas(D(1), D(10), D(-2), D(-1))) == {filed.COSTS, filed.GROSS}


def test_premiums_ceded_recorded_from_the_page_are_their_own_proof():
    """The record wins over the other figure, negative or not."""
    formulas = filed.combined_formulas(D(1), D(10), D(2), D(-1), expense_proof=D(-2))
    assert formulas[filed.NET] == 1 - D(1) / D(12)
    assert filed.combined_formulas(D(1), D(10), D(-2), None, expense_proof=D(2))[filed.NET] == 1 - D(1) / D(8)
    assert filed.NET not in filed.combined_formulas(D(1), D(10), D(2), None, expense_proof=D(10))
    assert filed.NET in filed.combined_formulas(D(1), D(10), None, None, expense_proof=D(2))


@pytest.mark.parametrize("liabilities, kept", [(4_469, False), (22_000, True), (21_000, True)])
def test_an_equity_in_conflict_does_not_save_liabilities_that_agree_with_neither(liabilities, kept):
    facts = balance(liabilities * M) + [fact("ifrs-full:Equity", 5_000 * M)]
    assert any(f.concept == "ifrs-full:Liabilities" for f in filed.fit_liabilities(facts)) is kept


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
    assert f"{with_base[filed.GROSS]:.4f}" == "0.7839"
    assert filed.reproduces(printed, "80.3", with_base) == [filed.COSTS]
    without = filed.combined_formulas(underwriting, revenue, ceded, reinsurance)
    assert filed.reproduces(printed, "80.3", without) == [filed.NET]


def test_flows_and_balances_of_a_year_are_each_read_from_the_newest_report_that_brings_their_main_line():
    """The report of 2025 gives 2023 a balance alone: the account of 2023 is still read."""
    old = {"accession": "a", "filed_on": date(2024, 3, 1)}
    new = {"accession": "b", "filed_on": date(2026, 3, 1)}
    facts = [flow(filed.REVENUE, 60, 2023, **old), flow(filed.RESULT, 6, 2023, **old),
             fact(filed.LIABILITIES, 800, date(2023, 12, 31), **old),
             fact(filed.LIABILITIES, 810, date(2023, 12, 31), **new)]
    assert filed.tagged(facts, "EUR") == {
        "2023": {filed.REVENUE: "60", filed.RESULT: "6", filed.LIABILITIES: "810"}}


def test_a_report_without_the_main_line_does_not_take_a_year_from_one_with_it():
    old = {"accession": "a", "filed_on": date(2024, 3, 1)}
    new = {"accession": "b", "filed_on": date(2026, 3, 1)}
    close = date(2023, 12, 31)
    facts = [flow(filed.REVENUE, 60, 2023, **old), fact(filed.ISSUED_LIABILITIES, 800, close, **old),
             flow(filed.REINSURANCE, -5, 2023, **new), fact(filed.ASSETS, 3, close, **new)]
    assert filed.tagged(facts, "EUR") == {
        "2023": {filed.REVENUE: "60", filed.ISSUED_LIABILITIES: "800"}}
    # where no report brings the main line, what there is is still read
    assert filed.tagged(facts[2:], "EUR") == {"2023": {filed.REINSURANCE: "-5", filed.ASSETS: "3"}}


def test_one_stray_start_does_not_make_an_ifrs17_year_an_old_one():
    """One annual figure from 31 December 2022 beside the figures of the calendar year 2023."""
    close = date(2023, 12, 31)
    new = report(2023, flow(filed.REVENUE, 4, 2023), flow(filed.EXPENSES, 3, 2023),
                 fact("ifrs-full:DividendsPaid", 2, close, start=date(2022, 12, 31)))
    assert sorted(f.value for f in filed.clean([new])) == [2, 3, 4]


def test_between_two_starts_as_frequent_the_later_one_says_when_the_year_began():
    close = date(2023, 12, 31)
    new = report(2023, flow(filed.REVENUE, 4, 2023),
                 fact("ifrs-full:DividendsPaid", 2, close, start=date(2022, 12, 31)))
    assert sorted(f.value for f in filed.clean([new])) == [2, 4]


def test_a_report_that_loses_its_own_year_is_labelled_by_the_year_it_keeps():
    """The report of 2022 in IFRS 4 keeps 2021 alone: left as «2022», it would take the column of the
    2022 that IFRS 17 gives."""
    def of_2022(concept, value, y):  # a raw fact carries the year of its filing
        return replace(flow(concept, value, y), fy=2022)

    old = report(2022, of_2022(filed.OLD_PREMIUMS, 3, 2021), of_2022(filed.OLD_PREMIUMS, 4, 2022))
    assert [(f.value, f.fy) for f in filed.clean([old])] == [(3, 2021)]
    kept = report(2022, of_2022(filed.OLD_PREMIUMS, 3, 2021), of_2022("ifrs-full:DividendsPaid", 2, 2022))
    assert [f.fy for f in filed.clean([kept])] == [2022, 2022]  # its own year is still there
