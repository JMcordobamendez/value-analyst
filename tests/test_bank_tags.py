"""The tagged figures of a bank kept by the fetch (``valor.banktags``)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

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


def test_a_figure_a_twin_disputes_counts_as_none():
    """``disputed`` is what ``_twin_conflicts`` reads: filing, concept, start and end of the figure."""
    facts = [fact("GrossProfit", 2025, 2), fact("DepositsFromCustomers", 2025, 5, start=False)]
    disputed = {("a", "ifrs-full:GrossProfit", "2025-01-01", "2025-12-31")}
    assert banktags.tagged([facts], "EUR", disputed) == {
        "2025": {"DepositsFromCustomers": "5", "GrossProfit": banktags.CONFLICT}}
    # a later filing that gives the year again, and nobody disputes, is read
    newer = [replace(fact("GrossProfit", 2025, 3), accession="b")]
    assert banktags.tagged([facts, newer], "EUR", disputed)["2025"]["GrossProfit"] == "3"


def twins(tmp_path, *gross_profits):
    """A register with one report of 2025 per value, each a twin of the others; the last one wins."""
    cache, items = tmp_path / "cache", []
    for variant, value in enumerate(gross_profits):
        start = date(2025, 1, 1)
        extra = [tag("ifrs-full:DepositsFromCustomers", 500 * 10**6, END),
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
