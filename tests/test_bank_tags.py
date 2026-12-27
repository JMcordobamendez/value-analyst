"""The tagged figures of a bank kept by the fetch (``valor.banktags``)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, filing_item, page, statements, xbrl_json
from esef_support import fact as tag
from test_realestate import END, REGISTER, URL_FILINGS, detail, fetch, seed_cache

from valor import banktags, kinds
from valor.http import CachedFetcher
from valor.sec.facts import RawFact


def fact(concept, year, value, *, start=True, unit="EUR"):
    return RawFact(f"ifrs-full:{concept}", unit, date(year, 1, 1) if start else None, date(year, 12, 31),
                   Decimal(value), "a", "esef", date(year + 1, 3, 1), year, "FY")


def test_the_newest_filing_wins_and_keeps_zeros():
    old = [fact("GrossProfit", 2024, 1), fact("ProfitLossFromDiscontinuedOperations", 2024, 7)]
    new = [fact("GrossProfit", 2024, 2), fact("ProfitLossFromDiscontinuedOperations", 2024, 0)]
    assert banktags.tagged([old, new], "EUR")[0] == {
        "2024": {"GrossProfit": "2", "ProfitLossFromDiscontinuedOperations": "0"}}


def test_two_values_of_one_filing_are_a_conflict_not_a_choice():
    facts = [fact("GrossProfit", 2025, 1), fact("GrossProfit", 2025, 2)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {"GrossProfit": banktags.CONFLICT}}


def test_only_the_closed_list_of_ifrs_concepts_in_the_currency_of_the_accounts():
    other = replace(fact("GrossProfit", 2025, 9), concept="bank:GrossProfit")
    facts = [fact("OperatingExpense", 2025, 9), fact("Revenue", 2025, 9), other,
             fact("GrossProfit", 2025, 9, unit="USD")]
    assert banktags.tagged([facts], "EUR")[0] == {}


def test_a_balance_is_read_at_its_close_and_a_half_year_is_not_a_year():
    half = replace(fact("GrossProfit", 2025, 1), end=date(2025, 6, 30), fp="H1")
    facts = [half, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {"DepositsFromCustomers": "5"}}


def test_of_two_closes_of_one_year_the_latest_is_read():
    june = replace(fact("DepositsFromCustomers", 2025, 9, start=False), end=date(2025, 6, 30))
    facts = [june, fact("DepositsFromCustomers", 2025, 5, start=False)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {"DepositsFromCustomers": "5"}}


def test_a_figure_a_twin_disputes_counts_as_none():
    """``disputed`` is what ``_twin_conflicts`` reads: filing, concept, start and end of the figure."""
    facts = [fact("GrossProfit", 2025, 2), fact("DepositsFromCustomers", 2025, 5, start=False)]
    disputed = {("a", "ifrs-full:GrossProfit", "2025-01-01", "2025-12-31")}
    assert banktags.tagged([facts], "EUR", disputed)[0] == {
        "2025": {"DepositsFromCustomers": "5", "GrossProfit": banktags.CONFLICT}}
    # a later filing that gives the year again, and nobody disputes, is read
    newer = [replace(fact("GrossProfit", 2025, 3), accession="b")]
    assert banktags.tagged([facts, newer], "EUR", disputed)[0]["2025"]["GrossProfit"] == "3"


LOANS, AT_COST = "LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost"
IMPAIRED = "ImpairmentLossOnFinancialAssets"


def balance(concept, on, value, report="a"):
    return replace(fact(concept, on.year, value, start=False), end=on, accession=report)


def test_a_newer_report_that_gives_a_figure_drops_the_other_tags_of_it_and_says_who_gave_each():
    old = [fact(LOANS, 2024, 500, start=False), fact(IMPAIRED, 2024, 10), fact("GrossProfit", 2024, 7)]
    new = [replace(f, accession="b") for f in (fact(AT_COST, 2024, 450, start=False),
           fact("AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets",
                2024, 12))]
    figures, reports = banktags.tagged([old, new], "EUR")
    cash_flow = "AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLoss"
    assert figures["2024"] == {AT_COST: "450", "GrossProfit": "7", cash_flow + "FinancialAssets": "12"}
    assert reports["2024"] == {c: "a" if c == "GrossProfit" else "b" for c in figures["2024"]}


def test_two_tags_of_one_figure_in_one_report_are_both_kept():
    facts = [fact(LOANS, 2025, 5, start=False), fact(AT_COST, 2025, 4, start=False)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {LOANS: "5", AT_COST: "4"}}


def test_within_one_report_only_the_tags_at_its_latest_date_count():
    facts = [balance(LOANS, date(2025, 12, 31), 5), balance(AT_COST, date(2025, 9, 30), 4)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {LOANS: "5"}}


@pytest.mark.parametrize("concept", [LOANS, AT_COST])
def test_a_later_report_replaces_a_close_only_with_that_date_or_a_later_one(concept):
    close = [balance(LOANS, date(2023, 12, 31), 500)]
    for on, value, by in ((date(2023, 9, 30), "500", "a"), (date(2023, 12, 31), "50", "b")):
        figures, reports = banktags.tagged([close, [balance(concept, on, 50, "b")]], "EUR")
        kept = LOANS if by == "a" else concept
        assert (figures["2023"], reports["2023"]) == ({kept: value}, {kept: by})
    mid = [balance(LOANS, date(2023, 9, 30), 50)]
    assert banktags.tagged([mid, [balance(concept, date(2023, 12, 31), 500, "b")]], "EUR")[0] == {
        "2023": {concept: "500"}}


@pytest.mark.parametrize(("values", "kept"), [
    ((500_000_000, 500_400_000), "500400000"), ((500_400_000, 500_000_000), "500400000"),
    ((500_000_000, 501_000_000), banktags.CONFLICT), ((500_400_000, 500_300_000), banktags.CONFLICT),
    ((500_000_000, 500_400_000, 501_000_000), banktags.CONFLICT)])
def test_a_rounding_of_one_figure_is_not_two_figures_and_the_finest_stays(values, kept):
    facts = [fact("GrossProfit", 2025, v) for v in values]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {"GrossProfit": kept}}


def test_amortisation_alone_is_no_depreciation():
    assert banktags.tagged([[fact("AmortisationExpense", 2025, 5)]], "EUR") == ({}, {})


def test_the_assets_held_for_sale_are_kept():
    facts = [balance(banktags.HELD_FOR_SALE, date(2025, 12, 31), 3)]
    assert banktags.tagged([facts], "EUR")[0] == {"2025": {banktags.HELD_FOR_SALE: "3"}}


def test_a_balance_a_twin_disputes_counts_as_none():
    disputed = {("a", "ifrs-full:DepositsFromCustomers", None, "2025-12-31")}
    facts = [balance("DepositsFromCustomers", date(2025, 12, 31), 5)]
    assert banktags.tagged([facts], "EUR", disputed)[0] == {
        "2025": {"DepositsFromCustomers": banktags.CONFLICT}}


def twins(tmp_path, *gross_profits, deposits=None):
    """A register with one report of 2025 per value, each a twin of the others; the last one wins."""
    cache, items = tmp_path / "cache", []
    for variant, value in enumerate(gross_profits):
        start = date(2025, 1, 1)
        held = 500 if deposits is None else deposits[variant]
        extra = [tag("ifrs-full:DepositsFromCustomers", held * 10**6, END),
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
