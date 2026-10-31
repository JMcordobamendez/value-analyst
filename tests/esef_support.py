"""Hand-made ESEF data in the published formats, for the offline tests of Plan 5.

``xbrl_json`` writes an xBRL-JSON report (OIM, the form filings.xbrl.org serves at ``json_url``):
``documentInfo`` with its namespaces and ``facts`` keyed by id, each with ``value``, ``decimals`` and
``dimensions`` (``concept``, ``entity``, ``period`` with an exclusive end, ``unit``). Nothing here comes
from a real filing: the company is invented, with a valid LEI of its own.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

LEI = "529900EJEMPLOIND0044"  # an invented LEI with a valid check (ISO 17442)
IFRS_NS = "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
NAMESPACES = {
    "ifrs-full": IFRS_NS,
    "iso4217": "http://www.xbrl.org/2003/iso4217",
    "xbrli": "http://www.xbrl.org/2003/instance",
    "lei": "http://standards.iso.org/iso/17442",
    "ejm": "http://www.ejemplo-industrial.example/xbrl/2025-12-31",
}


def _end(day: date) -> str:
    return f"{(day + timedelta(days=1)).isoformat()}T00:00:00"


def period(start: date | None, end: date) -> str:
    """The OIM period of an inclusive last day: ``start/end`` or an instant, the end exclusive."""
    return _end(end) if start is None else f"{start.isoformat()}T00:00:00/{_end(end)}"


def fact(concept: str, value, end: date, *, start: date | None = None, unit: str | None = "iso4217:EUR",
         decimals: int | None = -6, lei: str = LEI, **dims) -> dict:
    dimensions = {"concept": concept, "entity": f"lei:{lei}", "period": period(start, end)}
    if unit is not None:
        dimensions["unit"] = unit
    dimensions.update(dims)
    out = {"value": None if value is None else str(value), "dimensions": dimensions}
    if decimals is not None:
        out["decimals"] = decimals
    return out


def year(y: int, month: int = 12, day: int = 31) -> tuple[date, date]:
    """(start, end) of a fiscal year ending on ``y``-``month``-``day``."""
    end = date(y, month, day)
    return date(y - 1, month, day) + timedelta(days=1), end


def xbrl_json(facts: list[dict], namespaces: dict[str, str] | None = None) -> bytes:
    return json.dumps({
        "documentInfo": {"documentType": "https://xbrl.org/2021/xbrl-json",
                         "namespaces": namespaces or NAMESPACES},
        "facts": {f"f-{i}": f for i, f in enumerate(facts, start=1)}}).encode()


def statements(fy: int, *, revenue: int, assets: int, month: int = 12, day: int = 31,
               comparative: dict | None = None, extra: list[dict] | None = None) -> list[dict]:
    """A small consolidated report for fiscal year ``fy`` (millions), with one comparative year: the
    face lines an ESEF report always tags, and the balance identity holding."""
    out: list[dict] = []
    for y, figures in ((fy, {"revenue": revenue, "assets": assets}), (fy - 1, comparative)):
        if figures is None:
            continue
        start, end = year(y, month, day)
        rev, total = figures["revenue"] * 10**6, figures["assets"] * 10**6
        out += [
            fact("ifrs-full:Revenue", rev, end, start=start),
            fact("ifrs-full:ProfitLossFromOperatingActivities", rev // 10, end, start=start),
            fact("ifrs-full:ProfitLoss", rev // 20, end, start=start),
            fact("ifrs-full:ProfitLossAttributableToOwnersOfParent", rev // 20, end, start=start),
            fact("ifrs-full:CashFlowsFromUsedInOperatingActivities", rev // 8, end, start=start),
            fact("ifrs-full:Assets", total, end),
            fact("ifrs-full:EquityAndLiabilities", total, end),
            fact("ifrs-full:Equity", total // 2, end),
            fact("ifrs-full:EquityAttributableToOwnersOfParent", total // 2, end),
            fact("ifrs-full:Liabilities", total - total // 2, end),
            fact("ifrs-full:CashAndCashEquivalents", total // 10, end),
        ]
    return out + (extra or [])
