"""The changes that leave two years of a series on two bases, by kind of company (spec of banks, G, and of
insurers, F): no mean, growth or percentile is computed across one.

A change of the accounts cuts the lines it moves. A ``perimeter`` event (a merger, a purchase, a sale: a
reading a person records) cuts every total and no figure per share, on both sides of its year: a merger of
July leaves in its year five months of the other company, comparable with neither the year before nor the
year after. A general or a property company has none
here: its changes are those of ``basis`` and ``readings``, which flag and do not cut.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Any

from valor.kinds import BANK, DEVELOPER, GENERAL, INSURER, PROPERTY_OWNER
from valor.model import Fact

PERIMETER = "perimeter"
# what a merger or a sale does not cut: a figure per share, and a number of shares
PER_SHARE_LINES = frozenset({"eps_basic", "eps_diluted", "dps", "shares_basic", "shares_diluted",
                             "shares_issued", "treasury_shares", "shares_outstanding", "tbv_per_share",
                             "book_per_share"})


@dataclass(frozen=True)
class Break:
    id: str
    first_fiscal_year: int  # the first year on the new basis, comparable with the later ones
    adopted_year: int  # the first annual report on it: before that the stored series is all on the old one
    lines: tuple[str, ...]
    condition: str | None = None  # a fact about the company without which it does not move

    @property
    def restates(self) -> bool:
        """The first report on it prints an earlier year again on the new basis."""
        return self.first_fiscal_year < self.adopted_year


# what rests on the equity: the formulas of ``metrics/equity.py`` and the figures per share
_ON_EQUITY = ("owners_equity", "tangible_equity", "tbv_per_share", "book_per_share", "price_tbv")
_ON_PROFIT = ("owners_profit", "owners_profit_after_coupon", "per", "payout", "eps_basic",
              "eps_after_coupon")
# IFRS 17 measures again what is owed to the insured, so the profit and every part of the equity with it
_MINORITIES = ("minorities_bs", "minorities_pl")
# the totals of the balance sheet and the result they are set against, which the insurance contracts move
_TOTALS = ("total_assets", "total_liabilities", "ebit", "pretax_profit", "income_tax")
INSIDE = "insurer_inside"  # the condition of a company that is no insurer and holds one
INSURANCE_RECORD = "insurance_liabilities"  # the printed measure that shows one
# A company has an insurer inside when its insurance liabilities are over this share of its total assets, the
# limit of the design of banks. The one number for the engine and for ``check-note``.
INSURER_INSIDE_SHARE = Decimal("0.03")

_IFRS17_INSURER = (
    "insurance_revenue", "insurance_service_expenses", "insurance_service_result", "reinsurance_result",
    "insurance_liabilities", "insurance_assets", "reinsurance_assets", "reinsurance_liabilities", "float",
    "combined_ratio", "loss_ratio", "expense_ratio", "past_claims_estimate", "underwriting_margin", "revenue",
    "net_profit", "net_profit_attrib", "eps_diluted", "equity_attrib", "total_equity", "roe", "float_cost",
    "investment_yield", *_ON_EQUITY, *_ON_PROFIT, *_MINORITIES, *_TOTALS)

# what it moves in a company with an insurer inside, a bank or any other
_IFRS17_INSIDE = ("revenue", "gross_income", "operating_costs", "efficiency", "equity_attrib", "total_equity",
                  "net_profit", "net_profit_attrib", "eps_diluted", *_ON_EQUITY, *_ON_PROFIT, *_MINORITIES,
                  *_TOTALS)

BREAKS: dict[str, tuple[Break, ...]] = {
    BANK: (
        Break("ifrs9", 2018, 2018, ("loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio",
                                    "coverage_printed", "cost_of_risk")),
        Break("ifrs17", 2022, 2023, _IFRS17_INSIDE, condition=INSIDE),
        Break("crr3", 2025, 2025, ("risk_weighted_assets", "cet1_ratio_printed", "cet1_ratio", "rwa_density",
                                   "cet1_headroom")),
        Break("ifrs18", 2026, 2027, ("net_interest_income", "gross_income", "operating_costs",
                                     "efficiency")),
    ),
    INSURER: (
        Break("ifrs17", 2022, 2023, _IFRS17_INSURER),
        Break("ifrs18", 2026, 2027, ("investment_result", "insurance_finance_result", "investment_yield")),
        Break("solvency2_review", 2027, 2027, ("solvency_ratio", "solvency_ratio_unadjusted",
                                               "solvency_requirement", "own_funds")),
    ),
    **{kind: (Break("ifrs17", 2022, 2023, _IFRS17_INSIDE, condition=INSIDE),)
       for kind in (GENERAL, PROPERTY_OWNER, DEVELOPER)},
}
# Names above that are neither a chart line nor a printed measure: the name of a metric, or a figure that the
# plan of a kind adds (that plan takes it out of here when it enters the chart or the catalogue).
PLANNED = frozenset({
    "cost_of_risk", "efficiency", "cet1_ratio", "rwa_density", "cet1_headroom", "insurance_revenue",
    "insurance_service_expenses", "insurance_service_result", "reinsurance_result", "insurance_assets",
    "reinsurance_assets", "reinsurance_liabilities", "float", "combined_ratio", "loss_ratio",
    "expense_ratio", "past_claims_estimate", "underwriting_margin", "roe", "float_cost", "investment_yield",
    "investment_result", "insurance_finance_result", "solvency_ratio", "solvency_ratio_unadjusted",
    "solvency_requirement", "own_funds",
    *_ON_EQUITY, *(line for line in _ON_PROFIT if line != "eps_basic")})
# every name a cut may be asked about besides the chart lines and the printed measures
NAMED = PER_SHARE_LINES | {line for table in BREAKS.values() for b in table for line in b.lines}


# a ratio the bank prints is its own: no change cuts it, and its row says which one it may cross
PRINTED_BY_BANK = {"rote_printed": ("ifrs17",), "efficiency_printed": ("ifrs17", "ifrs18")}


def crossed_by(measure: str, years: Collection[int]) -> dict[int, list[Break]]:
    """Year -> the changes a figure of that year of ``measure`` may cross: a year on the new basis whose
    previous one in ``years`` is older than the adoption. Which report a recorded figure was read in is not
    known, so both years a comparative may or may not have restated are told."""
    out: dict[int, list[Break]] = {}
    for b in BREAKS[BANK]:
        if b.id not in PRINTED_BY_BANK.get(measure, ()):
            continue
        for before, year in pairwise(sorted(years)):
            if year >= b.first_fiscal_year and before < b.adopted_year:
                out.setdefault(year, []).append(b)
    return out


def report_years(detail: Mapping[str, Any] | None) -> dict[str, int]:
    """Report -> the year in which the fiscal year it reports on began: its standard is the one in force
    then. An ESEF filing and one of the SEC by its closing day; a PDF report, by the last year it gives
    figures of; the document of a recorded figure, by what ``record_reports`` found."""
    out: dict[str, int] = {}
    for filing, end in ((detail or {}).get("filings") or {}).items():
        out[filing] = began(end)
    for year, entry in (((detail or {}).get("esef") or {}).get("reports") or {}).items():
        end = entry.get("period_end")
        if end is None:
            out[entry["filing"]] = int(year)
        else:
            out[entry["filing"]] = began(end)
    for year, entry in (((detail or {}).get("pdf") or {}).get("years") or {}).items():
        for report in entry.get("reports", ()):
            out[report] = max(out.get(report, 0), int(year))
    for report, begun in ((detail or {}).get("record_reports") or {}).items():
        out.setdefault(report, begun)
    return out


def began(end: str) -> int:
    """The year in which the fiscal year that closed on ``end`` began, twelve months before."""
    return (date.fromisoformat(end) + timedelta(days=1)).year - 1


# an annual report is out within six months of its close, and a report on the next half year cannot be
_ANNUAL_REPORT_DAYS = 183


def published_years(published: Mapping[str, str | None], closes: Collection[str]) -> dict[str, int]:
    """Document -> the year its report began in, where its publication date says it is an annual report: that
    of the last close before it, no more than six months before. ``closes``: the closing days of the stored
    years."""
    out = {}
    for document, day in published.items():
        before = [end for end in closes if day and end < day]
        if before and (date.fromisoformat(day) - date.fromisoformat(max(before))).days <= _ANNUAL_REPORT_DAYS:
            out[document] = began(max(before))
    return out


# the first fiscal year whose balances IFRS 17 opens with: an insurer gone before it cuts nothing
_FIRST_YEAR_COUNTED = 2021


def conditions(detail: Mapping[str, Any] | None, facts: Iterable[Fact]) -> frozenset[str]:
    """What of a company its changes of standard need: whether at some closing its insurance liabilities,
    tagged (``insurance_tags``) or recorded, are over ``INSURER_INSIDE_SHARE`` of its total assets.
    A tag with no total assets of its own day is set against those stored of the fiscal year the day falls
    in; liabilities with no total assets at all count as over. The closings are those of the years
    begun from 2021: the last one before the comparative year of IFRS 17 and those after."""
    facts = list(facts)
    assets = {str(f.fiscal_year): f.value for f in facts
              if f.line_item == "total_assets" and f.value is not None}
    closes = {str(f.fiscal_year): f.period_end for f in facts}
    found = [(tag["liabilities"], tag.get("assets") or _assets_of_the_year_of(facts, end))
             for end, tag in ((detail or {}).get("insurance_tags") or {}).items()
             if began(end) >= _FIRST_YEAR_COUNTED]
    for year, entries in ((detail or {}).get("printed_measures") or {}).items():
        begun = began(closes[year]) if year in closes else int(year)
        entry = entries.get(INSURANCE_RECORD)
        if begun >= _FIRST_YEAR_COUNTED and entry and entry.get("effect") != "absent":
            found.append((entry.get("value"), assets.get(year)))
    for liabilities, total in found:
        held = Decimal(liabilities or 0)
        if held > 0 and (total is None or held > Decimal(total) * INSURER_INSIDE_SHARE):
            return frozenset([INSIDE])
    return frozenset()


def _assets_of_the_year_of(facts: Iterable[Fact], day: str) -> Any:
    """The total assets stored of the fiscal year ``day`` falls in; ``None`` when that year is not stored."""
    on = date.fromisoformat(day)
    closes = sorted((date.fromisoformat(f.period_end), f.value) for f in facts
                    if f.line_item == "total_assets" and f.value is not None and f.period_end)
    return next((value for close, value in closes if 0 <= (close - on).days < 365), None)


def cut_by_kind(kind: str) -> bool:
    """IFRS 17 cuts a company of ``kind`` whatever it holds: no figure of insurance changes that."""
    return any(b.id == "ifrs17" and b.condition is None for b in BREAKS.get(kind, ()))


def grid_inputs(detail: Mapping[str, Any] | None, facts: Iterable[Fact]) -> dict[str, Any]:
    """What a ``Grid`` of an annual analysis is given of the company for its changes of standard."""
    return {"reports": report_years(detail), "conditions": conditions(detail, facts)}


def on_new_basis(b: Break, fiscal_year: int, begun: int | None, reaches: int | None = None,
                 opened: int | None = None) -> bool | None:
    """Is a figure of ``fiscal_year`` on the standard of ``b``, read in a report whose year began in
    ``begun``? A report on the new standard prints its earlier years restated on it. A change that restates no
    earlier year goes by the year of the figure. Of a report nobody knows (``begun`` is ``None``),
    ``reaches`` is the year in which the last one it gives figures of began, and ``opened`` that of the
    figure (by default its label, as in a calendar year); ``None`` when the figure may be on either."""
    if not b.restates:
        return fiscal_year >= b.first_fiscal_year
    if begun is not None:
        return begun >= b.adopted_year
    opened = fiscal_year if opened is None else opened
    if max(opened if reaches is None else reaches, opened) >= b.adopted_year:
        return True
    return False if opened < b.first_fiscal_year - 1 else None


def events_for(kind: str, latest_year: int, conditions: Collection[str] = ()) -> list[dict[str, Any]]:
    """The changes of ``kind`` as basis events that cut, once a stored year is reported on the new basis.
    Where each stored figure falls is asked of the figure (``on_new_basis``), not of its year."""
    return [{"id": b.id, "first_fiscal_year": b.first_fiscal_year, "lines": list(b.lines), "cut": True,
             "standard": b}
            for b in BREAKS.get(kind, ())
            if latest_year >= b.adopted_year and (b.condition is None or b.condition in conditions)]


def between(event: Mapping[str, Any], start: int, end: int) -> bool:
    """Does the change leave the figures of two years on two bases? One of the accounts, when it falls after
    ``start`` and not after ``end``; one of the perimeter, also when its own year is ``start``."""
    first = event["first_fiscal_year"]
    return start < first <= end or (event["id"] == PERIMETER and start == first < end)
