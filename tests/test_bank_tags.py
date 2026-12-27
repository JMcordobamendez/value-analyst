"""The tagged figures of a bank kept by the fetch (``valor.banktags``)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, filing_item, page, statements, xbrl_json
from esef_support import fact as tag
from test_realestate import END, REGISTER, URL_FILINGS, detail, fetch, seed_cache

from valor import banktags, cli, kinds
from valor.http import CachedFetcher
from valor.sec.facts import RawFact
from valor.store import Company


def fact(concept, year, value, *, start=True, unit="EUR"):
    return RawFact(f"ifrs-full:{concept}", unit, date(year, 1, 1) if start else None, date(year, 12, 31),
                   Decimal(value), "a", "esef", date(year + 1, 3, 1), year, "FY")


DECEMBERS = {date(y, 12, 31): y for y in range(2020, 2027)}


def read(reports, closes=DECEMBERS, twins=None):
    return banktags.tagged(reports, "EUR", closes, twins)


def test_the_newest_filing_wins_and_a_zero_alone_is_kept():
    old = [fact("GrossProfit", 2024, 1), fact("ProfitLossFromDiscontinuedOperations", 2024, 7)]
    new = [fact("GrossProfit", 2024, 2), fact("ProfitLossFromDiscontinuedOperations", 2024, 0)]
    assert read([old, new])[0] == {
        "2024": {"GrossProfit": "2", "ProfitLossFromDiscontinuedOperations": "7"}}
    assert read([new])[0] == {"2024": {"GrossProfit": "2", "ProfitLossFromDiscontinuedOperations": "0"}}


def test_two_values_of_one_filing_are_a_conflict_not_a_choice():
    facts = [fact("GrossProfit", 2025, 1), fact("GrossProfit", 2025, 2)]
    assert read([facts])[0] == {"2025": {"GrossProfit": banktags.CONFLICT}}


def test_only_the_closed_list_of_ifrs_concepts_in_the_currency_of_the_accounts():
    other = replace(fact("GrossProfit", 2025, 9), concept="bank:GrossProfit")
    facts = [fact("OperatingExpense", 2025, 9), fact("Revenue", 2025, 9), other,
             fact("GrossProfit", 2025, 9, unit="USD")]
    assert read([facts])[0] == {}


def test_a_balance_is_read_at_its_close_and_a_half_year_is_not_a_year():
    half = replace(fact("GrossProfit", 2025, 1), end=date(2025, 6, 30), fp="H1")
    facts = [half, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert read([facts])[0] == {"2025": {"DepositsFromCustomers": "5"}}


def test_of_two_closes_of_one_year_the_latest_is_read():
    june = replace(fact("DepositsFromCustomers", 2025, 9, start=False), end=date(2025, 6, 30))
    facts = [june, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert read([facts])[0] == {"2025": {"DepositsFromCustomers": "5"}}


def test_a_figure_a_twin_disputes_counts_as_none():
    facts = [fact("GrossProfit", 2025, 2), fact("DepositsFromCustomers", 2025, 5, start=False)]
    twin = {"a": [[fact("GrossProfit", 2025, 3)]]}
    assert read([facts], twins=twin)[0] == {
        "2025": {"DepositsFromCustomers": "5", "GrossProfit": banktags.CONFLICT}}
    # a later filing that gives the year again, and nobody disputes, is read
    newer = [replace(fact("GrossProfit", 2025, 3), accession="b")]
    assert read([facts, newer], twins=twin)[0]["2025"]["GrossProfit"] == "3"


LOANS, AT_COST = "LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost"
IMPAIRED = "ImpairmentLossOnFinancialAssets"


def balance(concept, on, value, report="a"):
    return replace(fact(concept, on.year, value, start=False), end=on, accession=report)


def test_a_newer_report_that_gives_a_figure_drops_the_other_tags_of_it_and_says_who_gave_each():
    old = [fact(LOANS, 2024, 500, start=False), fact(IMPAIRED, 2024, 10), fact("GrossProfit", 2024, 7)]
    new = [replace(f, accession="b") for f in (fact(AT_COST, 2024, 450, start=False),
           fact("AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets",
                2024, 12))]
    figures, reports = read([old, new])
    cash_flow = "AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLoss"
    assert figures["2024"] == {AT_COST: "450", "GrossProfit": "7", cash_flow + "FinancialAssets": "12"}
    assert reports["2024"] == {c: "a" if c == "GrossProfit" else "b" for c in figures["2024"]}


def test_two_tags_of_one_figure_in_one_report_are_both_kept():
    facts = [fact(LOANS, 2025, 5, start=False), fact(AT_COST, 2025, 4, start=False)]
    assert read([facts])[0] == {"2025": {LOANS: "5", AT_COST: "4"}}


def test_within_one_report_only_the_tags_at_its_latest_date_count():
    facts = [balance(LOANS, date(2025, 12, 31), 5), balance(AT_COST, date(2025, 9, 30), 4)]
    assert read([facts])[0] == {"2025": {LOANS: "5"}}


@pytest.mark.parametrize("concept", [LOANS, AT_COST])
def test_a_later_report_replaces_a_close_only_with_that_date_or_a_later_one(concept):
    close = [balance(LOANS, date(2023, 12, 31), 500)]
    for on, value, by in ((date(2023, 9, 30), "500", "a"), (date(2023, 12, 31), "50", "b")):
        figures, reports = read([close, [balance(concept, on, 50, "b")]])
        kept = LOANS if by == "a" else concept
        assert (figures["2023"], reports["2023"]) == ({kept: value}, {kept: by})
    mid = [balance(LOANS, date(2023, 9, 30), 50)]
    assert read([mid, [balance(concept, date(2023, 12, 31), 500, "b")]])[0] == {
        "2023": {concept: "500"}}


@pytest.mark.parametrize(("values", "kept"), [
    ((500_000_000, 500_400_000), "500400000"), ((500_400_000, 500_000_000), "500400000"),
    ((500_000_000, 501_000_000), banktags.CONFLICT), ((500_400_000, 500_300_000), banktags.CONFLICT),
    ((500_000_000, 500_400_000, 501_000_000), banktags.CONFLICT)])
def test_a_rounding_of_one_figure_is_not_two_figures_and_the_finest_stays(values, kept):
    facts = [fact("GrossProfit", 2025, v) for v in values]
    assert read([facts])[0] == {"2025": {"GrossProfit": kept}}


def test_amortisation_alone_is_no_depreciation():
    assert read([[fact("AmortisationExpense", 2025, 5)]]) == ({}, {})


def test_the_assets_held_for_sale_are_kept():
    facts = [balance(banktags.HELD_FOR_SALE, date(2025, 12, 31), 3)]
    assert read([facts])[0] == {"2025": {banktags.HELD_FOR_SALE: "3"}}


def test_a_balance_a_twin_disputes_counts_as_none():
    facts = [balance("DepositsFromCustomers", date(2025, 12, 31), 5)]
    twin = {"a": [[balance("DepositsFromCustomers", date(2025, 12, 31), 6)]]}
    assert read([facts], twins=twin)[0] == {"2025": {"DepositsFromCustomers": banktags.CONFLICT}}


@pytest.mark.parametrize(("mine", "theirs"), [(500_000_000, 500_400_000), (500_400_000, 500_000_000)])
def test_twins_that_differ_by_rounding_give_the_finest(mine, theirs):
    on = date(2025, 12, 31)
    twin = {"a": [[balance(LOANS, on, theirs)]]}
    assert read([[balance(LOANS, on, mine)]], twins=twin)[0] == {"2025": {LOANS: "500400000"}}


def test_twins_that_give_one_figure_under_two_tags_are_compared_by_figure():
    on = date(2025, 12, 31)
    for mine, theirs in ((LOANS, AT_COST), (AT_COST, LOANS)):
        twin = {"a": [[balance(theirs, on, 400)]]}
        assert read([[balance(mine, on, 500)]], twins=twin)[0] == {"2025": {mine: banktags.CONFLICT}}
    same = {"a": [[balance(AT_COST, on, 500)]]}
    assert read([[balance(LOANS, on, 500)]], twins=same)[0] == {"2025": {LOANS: "500"}}
    # a tag both give agrees: the part that only one gives says nothing against it
    both = {"a": [[balance(LOANS, on, 500), balance(AT_COST, on, 400)]]}
    assert read([[balance(LOANS, on, 500)]], twins=both)[0] == {"2025": {LOANS: "500"}}


@pytest.mark.parametrize(("extra", "close"), [
    (date(2024, 1, 1), date(2023, 12, 31)), (date(2025, 1, 31), date(2024, 12, 31)),
    (date(2023, 12, 31), date(2023, 6, 30)), (date(2023, 9, 30), date(2023, 12, 31))])
def test_only_the_balance_of_the_day_of_the_close_is_read(extra, close):
    facts = [balance(LOANS, close, 500), balance(LOANS, extra, 430)]
    assert read([facts], {close: 2023})[0] == {"2023": {LOANS: "500"}}


def test_a_balance_with_no_close_that_day_is_a_gap():
    assert read([[balance(LOANS, date(2023, 6, 30), 300)]]) == ({}, {})


def test_the_year_of_a_close_is_the_one_of_the_accounts():
    end = date(2025, 3, 31)
    flow = replace(fact("GrossProfit", 2025, 7), start=date(2024, 4, 1), end=end)
    found = read([[flow, balance(LOANS, end, 5)]], {end: 2024})
    assert found[0] == {"2024": {"GrossProfit": "7", LOANS: "5"}}


def test_a_flow_that_closes_another_day_than_the_balance_is_a_gap_with_its_reason():
    june = replace(fact("GrossProfit", 2024, 7), start=date(2023, 7, 1), end=date(2024, 6, 30))
    facts = [june, balance(LOANS, date(2024, 12, 31), 5)]
    found = read([facts])
    assert found[0] == {"2024": {LOANS: "5"}}
    assert found.notes == {"2024": {"gross_income": {"reason": "bank_tag_other_close", "end": "2024-06-30"}}}
    # a year of January to March is the one before
    march = replace(fact("GrossProfit", 2025, 7), start=date(2024, 3, 1), end=date(2025, 2, 28))
    assert list(read([[march]], {date(2025, 3, 31): 2024}).notes) == ["2024"]
    # once a later filing gives the figure at the close, nothing is left to say
    newer = [replace(fact("GrossProfit", 2024, 8), accession="b")]
    assert read([facts, newer]).notes == {}


def test_a_tagged_zero_never_takes_the_place_of_a_figure():
    def said(value, report):
        return [replace(fact("GrossProfit", 2025, value), accession=report)]
    assert read([said(5, "a"), said(0, "b")]) == ({"2025": {"GrossProfit": "5"}},
                                                   {"2025": {"GrossProfit": "a"}})
    assert read([said(0, "a"), said(0, "b")])[1] == {"2025": {"GrossProfit": "b"}}
    assert read([said(5, "a"), said(0, "b"), said(7, "c")])[0] == {"2025": {"GrossProfit": "7"}}
    disputed = said(5, "a") + said(6, "a")
    assert read([disputed, said(0, "b")])[0] == {"2025": {"GrossProfit": "0"}}


def test_a_part_that_replaces_the_whole_says_so_with_both_amounts():
    on = date(2024, 12, 31)
    whole, part = [balance(LOANS, on, 600)], [balance(AT_COST, on, 450, "b")]
    found = read([whole, part, [replace(part[0], accession="c")]])
    assert found[0] == {"2024": {AT_COST: "450"}}
    assert found.notes == {"2024": {"loans": {
        "reason": "bank_tag_part_only", "read": "450", "total": "600", "report": "a"}}}
    assert read([whole, [balance(AT_COST, on, 600, "b")]]).notes == {}
    assert read([whole, part, [balance(LOANS, on, 610, "c")]]).notes == {}


def twins(tmp_path, *gross_profits, deposits=None):
    """A register with one report of 2025 per value, each a twin of the others; the last one wins."""
    cache, items = tmp_path / "cache", []
    for variant, value in enumerate(gross_profits):
        start = date(2025, 1, 1)
        held = 500 if deposits is None else deposits[variant]
        extra = [tag("ifrs-full:DepositsFromCustomers", round(held * 10**6), END),
                 tag("ifrs-full:GrossProfit", value * 10**6, END, start=start)]
        item = filing_item(END, variant=variant)
        seed_cache(cache, REGISTER + item["attributes"]["json_url"],
                   xbrl_json(statements(2025, revenue=100, assets=1000, extra=extra)), "2026-10-31")
        items.append(item)
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    return CachedFetcher(cache, offline=True)


def test_the_fetch_of_a_named_bank_keeps_its_tags_and_what_its_twins_dispute(tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    store, report = fetch(twins(tmp_path, 40, 41), tmp_path, kind="bank", kind_reason="p. 12")
    assert report.reports["2025"]["disagreements"] == 1
    assert detail(store)["bank"] == {
        "2025": {"DepositsFromCustomers": "500000000", "GrossProfit": banktags.CONFLICT}}
    filing = report.reports["2025"]["filing"]
    assert detail(store)["bank_reports"] == {
        "2025": {"DepositsFromCustomers": filing, "GrossProfit": filing}}


def test_the_fetch_keeps_a_balance_the_twins_dispute_as_a_conflict(tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    store, _ = fetch(twins(tmp_path, 40, 40, deposits=(500, 600)), tmp_path, kind="bank", kind_reason="p. 12")
    assert detail(store)["bank"]["2025"]["DepositsFromCustomers"] == banktags.CONFLICT


@pytest.mark.parametrize("deposits", [(500, 500.4), (500.4, 500)])
def test_the_fetch_keeps_the_finest_of_twins_that_differ_by_rounding(tmp_path, monkeypatch, deposits):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    cache = twins(tmp_path, 40, 40, deposits=deposits)
    store, report = fetch(cache, tmp_path, kind="bank", kind_reason="p. 1")
    assert detail(store)["bank"]["2025"]["DepositsFromCustomers"] == "500400000"
    assert not [n for n in report.notes if "conflicts" in n]


def bank_register(tmp_path, *reports):
    """A register with one report per ``(year, month, day, comparative, facts)``."""
    cache, items = tmp_path / "cache", []
    for fy, month, day, comparative, extra in reports:
        item = filing_item(date(fy, month, day))
        body = xbrl_json(statements(fy, month=month, day=day, revenue=100, assets=1000,
                                    comparative=comparative, extra=extra))
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], body, "2026-10-31")
        items.append(item)
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    return CachedFetcher(cache, offline=True)


def deposits_on(value, on):
    return tag("ifrs-full:DepositsFromCustomers", value * 10**6, on)


def gross_profit(value, start, end):
    return tag("ifrs-full:GrossProfit", value * 10**6, end, start=start)


def bank_of(tmp_path, monkeypatch, *reports):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    store, _ = fetch(bank_register(tmp_path, *reports), tmp_path, kind="bank", kind_reason="p. 1")
    return detail(store)


def test_the_fetch_reads_the_balances_of_the_close_of_the_accounts(tmp_path, monkeypatch):
    extra = [deposits_on(600, date(2025, 12, 31)), deposits_on(500, date(2024, 12, 31)),
             deposits_on(430, date(2025, 1, 1))]
    found = bank_of(tmp_path, monkeypatch, (2025, 12, 31, {"revenue": 90, "assets": 900}, extra))
    assert {y: v["DepositsFromCustomers"] for y, v in found["bank"].items()} == {
        "2024": "500000000", "2025": "600000000"}


def test_the_fetch_of_a_june_year_reads_june(tmp_path, monkeypatch):
    extra = [deposits_on(600, date(2025, 6, 30)), deposits_on(650, date(2025, 12, 31))]
    found = bank_of(tmp_path, monkeypatch, (2025, 6, 30, None, extra))
    assert found["bank"] == {"2025": {"DepositsFromCustomers": "600000000"}}


def test_a_change_of_fiscal_year_keeps_both_reports_and_no_flow_of_the_old_close(tmp_path, monkeypatch):
    june = [deposits_on(500, date(2024, 6, 30)), gross_profit(40, date(2023, 7, 1), date(2024, 6, 30))]
    december = [deposits_on(520, date(2024, 12, 31))]
    found = bank_of(tmp_path, monkeypatch, (2024, 6, 30, None, june), (2024, 12, 31, None, december))
    assert found["bank"] == {"2024": {"DepositsFromCustomers": "520000000"}}
    assert found["bank_notes"]["2024"]["gross_income"]["reason"] == "bank_tag_other_close"
    reports = found["esef"]["reports"]
    assert sorted(r["period_end"] for r in reports.values()) == ["2024-06-30", "2024-12-31"]
    assert reports["2024"]["period_end"] == "2024-12-31"
    company = Company("lei:X", "X", detail={"esef": {"reports": reports}, "source": "esef_xbrl"})
    assert cli._pdf_own_years(company) == [2024]
