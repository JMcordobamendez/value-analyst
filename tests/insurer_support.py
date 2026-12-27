"""An invented insurer of four years, in plain units: every expected figure is computed by hand beside the
test that asks for it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Any

from metric_support import facts_of
from realestate_support import entry, printed

from valor import insurer as filed
from valor.analysis import analyse
from valor.calc import Grid
from valor.fx import FxBook
from valor.realestate import Kind
from valor.store import Company, QuoteRow

INSURER = Kind("insurer", None, None, {}, None)
YEARS = [2022, 2023, 2024, 2025]
LINES = {"total_equity": [400, 450, 500, 550], "minorities_bs": [0, 0, 0, 0],
         "total_liabilities": [600, 700, 800, 900], "net_profit": [60, -10, 80, 90],
         "net_profit_attrib": [60, -10, 80, 90], "minorities_pl": [0, 0, 0, 0],
         "discontinued_ops": [0, 0, 0, 0]}
# revenue - expenses = result, so the result is before reinsurance: T = result - 20 = 80, -70, 100, 120
TAGS = {filed.REVENUE: [1000, 1100, 1200, 1300], filed.EXPENSES: [900, 1150, 1080, 1160],
        filed.RESULT: [80, -70, 100, 120], filed.REINSURANCE: [-20, -20, -20, -20],
        filed.LIABILITIES: [500, 600, 700, 800]}
CEDED = [50, 60, 70, 80]  # reinsurance assets, so the float is 450, 540, 630, 720
INTEREST = [-5, -5, -5, -5]
PAST = [(10, "raises"), (20, "lowers"), (30, "raises"), (40, "raises")]
SOLO = {"perimeter": "solo", "model": "standard"}


def record(measure: str, year: int, value: Any = None, *, effect: str | None = None,
           figure: str | None = None, **qualifiers: str) -> dict[str, Any]:
    out = entry(measure, year, value=value, effect=effect)
    if figure is not None:
        out["printed"] = [{"figure": figure, "page": 1, "scale": None}]
    if qualifiers:
        out["qualifiers"] = qualifiers
    return out


def records(*, without: Sequence[tuple[str, int]] = (), extra: Sequence[dict[str, Any]] = ()) -> list[dict]:
    out = []
    for i, y in enumerate(YEARS):
        solvency = {**SOLO, "as_of": f"{y}-12-31"}
        out += [record("reinsurance_assets", y, CEDED[i]),
                record("insurance_assets", y, effect="absent"),
                record("reinsurance_liabilities", y, effect="absent"),
                record("insurance_finance_result", y, INTEREST[i], rates="excluded"),
                record("past_claims_estimate", y, PAST[i][0], effect=PAST[i][1], reinsurance="gross",
                       reinsurers_part="not_given"),
                record("non_attributable_expenses", y, effect="absent"),
                record("hybrid_capital", y, effect="absent"), record("hybrid_coupon", y, effect="absent"),
                record("shares_outstanding", y, 101 if y == 2025 else 100),
                record("dividends_paid", y, [30, 0, 40, 45][i]),
                record("share_repurchases", y, effect="absent"),
                record("invested_assets", y, [1000, 1100, 1200, 1300][i]),
                record("investment_result", y, [30, 33, 36, 39][i]),
                record("solvency_ratio", y, Decimal("2"), figure="200", **solvency)]
    dropped = set(without)
    kept = {(e["measure"], e["fiscal_year"]): e for e in out
            if (e["measure"], e["fiscal_year"]) not in dropped}
    kept.update({(e["measure"], e["fiscal_year"]): e for e in extra})
    return list(kept.values())


def tags(changed: Mapping[str, Mapping[int, Any]] | None = None) -> dict[str, dict[str, str | None]]:
    """``detail.insurance``; ``changed``: concept -> {year: figure, None for two that differ, or "drop"}."""
    out = {str(y): {concept: str(series[i]) for concept, series in TAGS.items()} for i, y in enumerate(YEARS)}
    for concept, by_year in (changed or {}).items():
        for y, value in by_year.items():
            if value == "drop":
                out[str(y)].pop(concept, None)
            else:
                out[str(y)][concept] = None if value is None else str(value)
    return out


def facts(lines: Mapping[str, Any] | None = None):
    return facts_of({**LINES, **(lines or {})}, years=YEARS)


def grid(*, lines=None, entries=None, changed=None, events=()) -> Grid:
    return Grid(facts(lines), events, printed=printed(*(records() if entries is None else entries)),
                kind=INSURER, insurance=tags(changed))


def company(*, entries=None, changed=None) -> Company:
    detail = {"kind": asdict(INSURER), "insurance": tags(changed),
              "printed_measures": printed(*(records() if entries is None else entries))}
    return Company("t", "Aseguradora Ejemplo", ticker="EJE", currency="EUR", fetched_on="2026-12-22",
                   detail=detail)


def analysis(*, lines=None, entries=None, changed=None, price: str | None = None) -> dict[str, Any]:
    quote = None if price is None else QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal(price), "EUR",
                                                "2026-12-21", None, {"reason": None})
    return analyse(company(entries=entries, changed=changed), facts(lines), quote, FxBook({}),
                   today=date(2026, 12, 27))
