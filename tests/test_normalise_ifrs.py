"""Normalising IFRS facts: ESEF reports are annual reports, a line the report gives only in a note is
`note_only` (never a zero), and a year presented in another currency says so."""

from datetime import date
from decimal import Decimal

import pytest

from valor.chart import load_ifrs, note_only_lines
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, NOTE_ONLY, Flag, Source, Status
from valor.normalise import normalise
from valor.periods import ESEF_FORM, build_year_labels, is_annual_form
from valor.sec.facts import RawFact

CHART, MAPPING = load_ifrs()
NOTE_ONLY_LINES = note_only_lines(MAPPING, CHART)


def fact(concept, value, end, *, start=None, unit="EUR", report="R2025", fy=2025, filed=None):
    """One fact of an ESEF report: ``report`` is its filing id, ranked by its fiscal end."""
    return RawFact(concept=f"ifrs-full:{concept}", unit=unit, start=start, end=end,
                   value=Decimal(value), accession=report, form=ESEF_FORM,
                   filed=filed or date(fy, 12, 31), fy=fy, fp="FY")


Y25, Y24 = (date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))


def flow(concept, value, period, **kw):
    return fact(concept, value, period[1], start=period[0], **kw)


def two_reports():
    """The 2025 report (with 2024 as comparative) and the 2024 report."""
    return [
        flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
        flow("ProfitLossFromOperatingActivities", "120", Y25),
        fact("Assets", "5000", Y25[1]), fact("Assets", "4800", Y24[1]),
        flow("DepreciationRightofuseAssets", "30", Y25),
        flow("Revenue", "880", Y24, report="R2024", fy=2024),
        fact("Assets", "4800", Y24[1], report="R2024", fy=2024),
    ]


def by_line(result, year):
    return {f.line_item: f for f in result.facts if f.fiscal_year == year}


def test_an_esef_report_is_an_annual_report_and_labels_its_own_year():
    assert is_annual_form(ESEF_FORM) and not is_annual_form("ESEF-1")
    labels = build_year_labels(two_reports())
    assert labels.own == {date(2025, 12, 31): 2025, date(2024, 12, 31): 2024}


def test_ifrs_facts_normalise_onto_the_chart_with_the_esef_source():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert result.currency == "EUR"
    assert (y25["revenue"].value, y25["revenue"].concept) == (Decimal("1000"), "ifrs-full:Revenue")
    assert y25["revenue"].source == Source.ESEF_XBRL and y25["revenue"].document == "R2025"
    assert y25["ebit"].value == Decimal("120") and y25["total_assets"].status == Status.OFFICIAL


def test_a_comparative_the_later_report_changed_is_restated_with_both_reports():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    revenue = by_line(result, 2024)["revenue"]
    assert revenue.value == Decimal("900") and Flag.RESTATED in revenue.flags
    assert (revenue.detail["original_document"], revenue.detail["restated_in"]) == ("R2024", "R2025")


def test_a_note_only_line_the_report_does_not_tag_is_note_only_never_not_tagged():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert (y25["lease_interest"].status, y25["lease_interest"].reason) == (Status.MISSING, NOTE_ONLY)
    assert y25["dep_rou"].value == Decimal("30")  # a note-only line the report does tag is a figure
    assert y25["cash"].reason == NOT_TAGGED  # a face line stays "not tagged"


def test_without_the_note_only_list_an_untagged_line_is_not_tagged():
    """A 20-F at the SEC tags its notes in detail: the list is passed only for ESEF reports."""
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.SEC_XBRL)
    assert by_line(result, 2025)["lease_interest"].reason == NOT_TAGGED


def test_a_year_presented_in_another_currency_says_so_instead_of_not_tagged():
    raw = [flow("Revenue", "1000", Y25, unit="USD"), fact("Assets", "5000", Y25[1], unit="USD"),
           flow("ProfitLossFromOperatingActivities", "100", Y25, unit="USD"),
           flow("Revenue", "800", Y24, unit="GBP", report="R2024", fy=2024),
           fact("Assets", "4000", Y24[1], unit="GBP", report="R2024", fy=2024),
           flow("BasicEarningsLossPerShare", "0.5", Y24, unit="GBP/shares", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y24 = by_line(result, 2024)
    assert result.currency == "USD"
    assert y24["revenue"].reason == "other_currency:GBP" and y24["revenue"].value is None
    assert y24["revenue"].detail == {"reporting_currency": "USD"}
    assert y24["eps_basic"].reason == "other_currency:GBP/shares"
    assert y24["cash"].reason == NOT_TAGGED  # not tagged in any currency


def test_an_unmapped_ifrs_exchange_rate_effect_is_named_on_the_missing_fx_line():
    raw = [*two_reports(), flow("EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad", "5", Y25)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    fx = by_line(result, 2025)["fx_effect"]
    assert fx.detail["unmapped_fx_concepts"] == [
        "ifrs-full:EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad"]


def test_a_year_without_its_own_report_is_no_filing_for_year_never_note_only_or_another_currency():
    """A line without a report is not a line of the notes: the year before the first report says it
    has none, even when a later report gives it as a comparative in another currency."""
    y23 = (date(2023, 1, 1), date(2023, 12, 31))
    raw = [*two_reports(), flow("Revenue", "700", y23, unit="GBP", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=3, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y23_lines = by_line(result, 2023)
    assert y23_lines["lease_interest"].reason == NO_FILING_FOR_YEAR
    assert y23_lines["revenue"].reason == NO_FILING_FOR_YEAR and y23_lines["revenue"].value is None


# ---- the cash-flow statement's own closing cash (the balance sheet may close net of overdrafts) ------

CLOSING = "CashAndCashEquivalentsIfDifferentFromStatementOfFinancialPosition"


def cash_facts(*, with_statement_concept=True):
    rows = [flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
            flow("Revenue", "900", Y24, report="R2024", fy=2024),  # 2024 has a report of its own
            fact("CashAndCashEquivalents", "1400", Y25[1]), fact("CashAndCashEquivalents", "1500", Y24[1])]
    if with_statement_concept:
        rows += [fact(CLOSING, "1301", Y25[1]), fact(CLOSING, "1415", Y24[1])]
    return rows


def test_cash_cf_takes_the_closing_concept_of_the_cash_flow_statement_over_the_balance_sheets():
    result = normalise("lei:X", cash_facts(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25, y24 = by_line(result, 2025), by_line(result, 2024)
    assert (y25["cash_cf"].value, y25["cash_cf"].concept) == (Decimal("1301"), f"ifrs-full:{CLOSING}")
    assert y24["cash_cf"].value == Decimal("1415")
    assert y25["cash"].value == Decimal("1400")  # the balance sheet keeps its own concept


def test_cash_cf_falls_back_to_the_balance_sheet_concept_when_the_statement_has_no_closing_concept():
    result = normalise("lei:X", cash_facts(with_statement_concept=False), CHART, MAPPING, years=2,
                       source=Source.ESEF_XBRL, note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert (y25["cash_cf"].value, y25["cash_cf"].concept) == (Decimal("1400"),
                                                              "ifrs-full:CashAndCashEquivalents")


def test_the_cash_roll_closes_on_the_statements_closing_cash_and_still_fails_on_a_real_mismatch():
    from valor.integrity import FAIL, PASS, check_integrity

    def roll(change):
        rows = cash_facts() + [flow("IncreaseDecreaseInCashAndCashEquivalents", change, Y25)]
        facts = normalise("lei:X", rows, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                          note_only=NOTE_ONLY_LINES).facts
        _, results = check_integrity(facts, CHART, MAPPING)
        return [r.outcome for r in results if r.identity == "cf_cash_roll" and r.fiscal_year == 2025]

    assert roll("-114") == [PASS]  # 1415 - 114 = 1301; the balance sheet's 1500 would not
    assert roll("-100") == [FAIL]


def one_year(*facts):
    base = [flow("Revenue", "1000", Y25), fact("Assets", "5000", Y25[1])]
    return by_line(normalise("lei:X", [*base, *facts], CHART, MAPPING, years=1, source=Source.ESEF_XBRL,
                             note_only=NOTE_ONLY_LINES), 2025)


def test_the_associates_are_read_from_the_taxonomys_singular_name():
    f = one_year(fact("InvestmentAccountedForUsingEquityMethod", "70", Y25[1]))["associates_investments"]
    assert (f.value, f.concept) == (Decimal("70"), "ifrs-full:InvestmentAccountedForUsingEquityMethod")
    assert Flag.JUDGEMENT not in f.flags


def test_the_inventories_total_is_read_and_the_plain_element_is_preferred():
    alone = one_year(fact("InventoriesTotal", "40", Y25[1]))["inventories"]
    assert (alone.value, alone.concept) == (Decimal("40"), "ifrs-full:InventoriesTotal")
    assert Flag.JUDGEMENT not in alone.flags
    both = one_year(fact("InventoriesTotal", "41", Y25[1]),
                    fact("Inventories", "40", Y25[1]))["inventories"]
    assert (both.value, both.concept) == (Decimal("40"), "ifrs-full:Inventories")


FLOWS = [("cfo", "Operating"), ("cfi", "Investing"), ("cff", "Financing")]


@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_stands_for_the_total_only_as_a_judgement(line, activity):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    alone = one_year(flow(f"{name}ContinuingOperations", "415", Y25))[line]
    assert (alone.value, alone.concept) == (Decimal("415"), f"ifrs-full:{name}ContinuingOperations")
    assert Flag.JUDGEMENT in alone.flags
    total = one_year(flow(f"{name}ContinuingOperations", "415", Y25), flow(name, "500", Y25))[line]
    assert (total.value, total.concept) == (Decimal("500"), f"ifrs-full:{name}")
    assert Flag.JUDGEMENT not in total.flags


@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_is_not_the_total_beside_a_discontinued_flow(line, activity):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    f = one_year(flow(f"{name}ContinuingOperations", "415", Y25),
                 flow(f"{name}DiscontinuedOperations", "85", Y25))[line]
    assert (f.status, f.value, f.reason) == (Status.MISSING, None, NOT_TAGGED)
    assert [e["why"] for e in f.detail["shadowed"]] == [f"gate:ifrs-full:{name}DiscontinuedOperations"]
