"""The changes that leave two years of a series on two bases, by kind of company (spec of banks, G, and of
insurers, F): no mean, growth or percentile is computed across one.

A change of the accounts cuts the lines it moves. A ``perimeter`` event (a merger, a purchase, a sale: a
reading a person records) cuts every total and no figure per share. A general or a property company has none
here: its changes are those of ``basis`` and ``readings``, which flag and do not cut.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from typing import Any

from valor.kinds import BANK, INSURER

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
_ON_PROFIT = ("owners_profit", "owners_profit_after_coupon", "per", "payout", "eps_basic")
# IFRS 17 measures again what is owed to the insured, so the profit and every part of the equity with it
_MINORITIES = ("minorities_bs", "minorities_pl")

_IFRS17_INSURER = (
    "insurance_revenue", "insurance_service_expenses", "insurance_service_result", "reinsurance_result",
    "insurance_liabilities", "insurance_assets", "reinsurance_assets", "reinsurance_liabilities", "float",
    "combined_ratio", "loss_ratio", "expense_ratio", "past_claims_estimate", "underwriting_margin", "revenue",
    "net_profit", "net_profit_attrib", "eps_diluted", "equity_attrib", "total_equity", "roe", "float_cost",
    "investment_yield", *_ON_EQUITY, *_ON_PROFIT, *_MINORITIES)

BREAKS: dict[str, tuple[Break, ...]] = {
    BANK: (
        Break("ifrs9", 2018, 2018, ("loan_impairment", "credit_provisions", "bad_loans", "bad_loan_ratio",
                                    "coverage_printed", "cost_of_risk")),
        Break("ifrs17", 2022, 2023, ("gross_income", "operating_costs", "efficiency", "equity_attrib",
                                     "total_equity", "total_assets", "net_profit", "net_profit_attrib",
                                     "eps_diluted", *_ON_EQUITY, *_ON_PROFIT, *_MINORITIES),
              condition="insurer_inside"),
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
    then. An ESEF filing by its closing day; a PDF report, by the last year it gives figures of."""
    out: dict[str, int] = {}
    for year, entry in (((detail or {}).get("esef") or {}).get("reports") or {}).items():
        end = entry.get("period_end")
        if end is None:
            out[entry["filing"]] = int(year)
        else:
            closed = date.fromisoformat(end) + timedelta(days=1)  # the year began twelve months before
            out[entry["filing"]] = closed.year - 1
    for year, entry in (((detail or {}).get("pdf") or {}).get("years") or {}).items():
        for report in entry.get("reports", ()):
            out[report] = max(out.get(report, 0), int(year))
    return out


def on_new_basis(b: Break, fiscal_year: int, begun: int | None) -> bool:
    """A figure of ``fiscal_year`` read in a report whose year began in ``begun`` (``None``: not known) is on
    the standard of ``b``. A report on the new standard prints its earlier years restated on it. A change that
    restates no earlier year, or a report nobody knows, goes by the year of the figure."""
    if begun is None or not b.restates:
        return fiscal_year >= b.first_fiscal_year
    return begun >= b.adopted_year


def events_for(kind: str, latest_year: int, conditions: Collection[str] = ()) -> list[dict[str, Any]]:
    """The changes of ``kind`` as basis events that cut, once a stored year is reported on the new basis.
    Where each stored figure falls is asked of the figure (``on_new_basis``), not of its year."""
    return [{"id": b.id, "first_fiscal_year": b.first_fiscal_year, "lines": list(b.lines), "cut": True,
             "standard": b}
            for b in BREAKS.get(kind, ())
            if latest_year >= b.adopted_year and (b.condition is None or b.condition in conditions)]
