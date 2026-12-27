"""Graham's criteria for an insurer (spec of insurers, E)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal as D

from insurer_support import company, facts, grid, record, records
from metric_support import facts_of
from test_references import stubs

from valor import report
from valor.fx import FxBook
from valor.interrogation import GRAHAM_COUNTS
from valor.metrics import insurer
from valor.metrics import market as mk
from valor.metrics.graham import graham
from valor.references import build_references
from valor.store import QuoteRow

TODAY = date(2026, 12, 27)


def answer(quote=None, **given):
    found = graham(company(**given), facts(), quote, FxBook({}), today=TODAY, min_revenue_eur=D("0.001"))
    return found, {c["id"]: c for c in found["criteria"]}


def test_financial_strength_is_not_applicable_and_is_not_a_fail():
    found, criteria = answer()
    assert criteria["liquidity"]["verdict"] == "not_applicable"
    assert criteria["liquidity"]["why"] == "insurer_kind_rule" and criteria["liquidity"]["figures"] == {}
    assert found["not_applicable"] == 1
    assert found["passed"] + found["covered"] + found["failed"] + found["unknown"] + 1 == found["of"]
    text = report.graham_table(found)
    assert "No aplicable" in text and "no aplicables 1" in text
    assert "no se muestra, por regla, en una aseguradora" in text and "Ratio corriente " not in text


def test_the_size_is_the_revenue_of_the_insurance_contracts():
    _, criteria = answer()
    assert D(criteria["size"]["figures"]["insurance_revenue_eur"]["value"]) == 1300
    assert criteria["size"]["label"].startswith("Tamaño: ingresos por seguro")
    table = report.graham_table(answer()[0])
    assert "Ingresos por seguro (M EUR)" in table and "Ventas" not in table


def test_the_price_to_book_is_the_one_of_the_insurer():
    """Without the hybrid capital: the equity of the owners' shares, not the total."""
    hybrid = [record("hybrid_capital", 2025, 100)]
    kept = records(without=[("hybrid_capital", 2025)], extra=hybrid)
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", D("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    mine = company(entries=kept)
    mine.detail["share_count_check"] = "ok"
    found = graham(mine, facts(), quote, FxBook({}), today=TODAY)
    criteria = {c["id"]: c for c in found["criteria"]}
    market = mk.build_market(mine, quote, FxBook({}), TODAY)
    expected = insurer.price_book(grid(entries=kept), 2025, market)
    assert expected.value != mk.price_book(grid(entries=kept), 2025, market).value
    assert criteria["price_book"]["figures"]["price_book"]["value"] == expected.as_dict()["value"]


def test_growth_over_ten_years_is_unknown():
    _, criteria = answer()
    assert criteria["eps_growth"]["verdict"] == "unknown"


def test_growth_over_ten_years_is_unknown_because_of_the_change_of_standard():
    years = list(range(2014, 2026))
    lines = {"eps_diluted": [D(n) / 10 for n in range(10, 22)], "net_profit": [50] * 12,
             "total_equity": [400] * 12}
    # each figure read in a report of its own year; 2022 comes restated, in the report of 2023
    given = [replace(f, document=f"report{2023 if f.fiscal_year == 2022 else f.fiscal_year}")
             for f in facts_of(lines, years=years)]
    filer = company()
    filer.detail["filings"] = {f"report{y}": f"{y}-12-31" for y in years}
    found = graham(filer, given, None, FxBook({}), today=TODAY)
    criterion = {c["id"]: c for c in found["criteria"]}["eps_growth"]
    assert criterion["verdict"] == "unknown" and len(criterion["years"]) == 12
    assert criterion["why"].startswith("accounting_break_") and criterion["why"].endswith(":2022")


def test_the_note_can_quote_the_count_of_what_does_not_apply():
    analysis, accounts, _, latest = stubs()
    refs = build_references(analysis, accounts, answer()[0], latest)
    assert refs["graham.not_applicable"]["values"]["current"]["value"] == "1"
    assert GRAHAM_COUNTS["not_applicable"] == "Criterios de Graham no aplicables"
    assert "graham.not_applicable" not in build_references(*stubs())
