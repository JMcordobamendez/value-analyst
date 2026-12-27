"""A company of the bank kind for the tests of what ``valor metrics`` and ``valor graham`` answer."""

from __future__ import annotations

from datetime import date

from bank_support import BANK, YEARS, lines, records, tagged
from metric_support import facts_of
from realestate_support import printed

from valor.analysis import analyse
from valor.fx import FxBook
from valor.metrics.graham import graham
from valor.store import Company

TODAY = date(2026, 12, 27)


def company(entries=None, raw=None):
    kept = records() if entries is None else entries
    detail = {"kind": BANK.as_dict(), "printed_measures": printed(*kept),
              "bank": tagged() if raw is None else raw}
    return Company("lei:BANK", "Banco de prueba", currency="EUR", accounting_standard="ifrs-full",
                   detail=detail)


def answers(firm, chart_lines=None):
    facts = facts_of(chart_lines or lines(), years=YEARS)
    return (analyse(firm, facts, None, FxBook({}), today=TODAY),
            graham(firm, facts, None, FxBook({}), today=TODAY))


ACCOUNTS = {"currency": "EUR", "fiscal_years": YEARS, "lines": []}
