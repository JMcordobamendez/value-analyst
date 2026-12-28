"""An insurer's PER is over the profit after the coupon of its hybrids, and says so; Graham takes the same."""

from __future__ import annotations

from datetime import date
from decimal import Decimal as D

from insurer_support import analysis, company, facts, record, records

from valor import keyfigures, report
from valor.fx import FxBook
from valor.metrics.graham import graham
from valor.store import QuoteRow

YEARS = (2023, 2024, 2025)


def coupons():
    return records(without=[("hybrid_coupon", y) for y in YEARS],
                   extra=[record("hybrid_coupon", y, 15, effect="raises") for y in YEARS])


def test_the_table_and_the_first_page_say_the_per_is_after_the_coupon():
    found = analysis(entries=coupons(), price="9")
    page = {c.short: c.label for c in keyfigures.key_rows(found)}
    assert page["PER"] == "PER, con el beneficio tras el cupón"
    market = "\n".join(report.market_tables(found).values())
    assert "PER (beneficio tras el cupón, 2025)" in market and "PER (BPA" not in market


def test_graham_takes_the_coupon_off_the_profit_of_its_per():
    mine = company(entries=coupons())
    mine.detail["share_count_check"] = "ok"
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", D("9"), "EUR", "2026-12-21", None,
                     {"reason": None})
    # a tagged EPS far from the profit: read, it would give a PER of 1
    found = graham(mine, facts({"eps_diluted": [9, 9, 9, 9]}), quote, FxBook({}), today=date(2026, 12, 27))
    per3 = {c["id"]: c for c in found["criteria"]}["per"]["figures"]["per3"]
    mean = (D(-10 - 15) / 100 + D(80 - 15) / 100 + D(90 - 15) / 101) / 3
    assert per3["value"] is not None and abs(D(per3["value"]) - 9 / mean) < D("0.000001")
