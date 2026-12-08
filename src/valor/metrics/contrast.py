"""The contrast between the cash FCF and the normalised FCF over several years.

In one year the working capital alone separates the two figures, so they are compared as sums over
exactly the years in which both have a value, and over two windows, because five years can hide a recent
break. Pure: it reads series of ``Val`` and gives the block ``fcf_contrast`` of the analysis."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from valor.calc import Val, calc, div

PAIR_MIN = 3  # years of the last five with both figures that a pair needs to be compared
LAST3_MIN = 2  # years of the last three with both figures that the short window needs
RATIO_LOW = Decimal("0.80")
RATIO_HIGH = Decimal("1.25")


def _has(val: Val | None) -> bool:
    return val is not None and val.value is not None


def _years(stored: Sequence[int], cash: Mapping[int, Val], normalised: Mapping[int, Val],
           size: int) -> list[int]:
    return [y for y in stored[-size:] if _has(cash.get(y)) and _has(normalised.get(y))]


def _window(label: str, years: list[int], cash: Mapping[int, Val],
            normalised: Mapping[int, Val]) -> dict[str, Any]:
    def summed(series: Mapping[int, Val], name: str) -> Val:
        return calc(f"{name}_{label}", lambda *values: sum(values, Decimal(0)), *(series[y] for y in years))

    cash_sum = summed(cash, "fcf_contrast_cash")
    normalised_sum = summed(normalised, "fcf_contrast_normalised")
    ratio = calc("fcf_contrast_ratio", lambda c, n: div(c, n, "fcf_normalised"),
                 cash_sum, normalised_sum)
    apart = ratio.value is None or not RATIO_LOW <= ratio.value <= RATIO_HIGH
    return {"years": years, "cash": cash_sum.as_dict(), "normalised": normalised_sum.as_dict(),
            "ratio": ratio.as_dict(), "apart": apart}


def fcf_contrast(stored: Sequence[int],
                 pairs: Sequence[tuple[str, Mapping[int, Val], Mapping[int, Val]]]) -> dict[str, Any] | None:
    """The first pair (name, cash figure by year, normalised figure by year) that has both in at least
    ``PAIR_MIN`` of the last five stored years, compared over the last five and the last three. ``None``
    when no pair has them. ``shown`` is the window the reports print: the short one only when it alone is
    apart."""
    chosen = next((p for p in pairs if len(_years(stored, p[1], p[2], 5)) >= PAIR_MIN), None)
    if chosen is None:
        return None
    name, cash, normalised = chosen
    last5 = _window("last5", _years(stored, cash, normalised, 5), cash, normalised)
    short = _years(stored, cash, normalised, 3)
    last3 = _window("last3", short, cash, normalised) if len(short) >= LAST3_MIN else None
    only_short = last3 is not None and last3["apart"] and not last5["apart"]
    return {"pair": name, "last5": last5, "last3": last3,
            "apart": last5["apart"] or bool(last3 and last3["apart"]),
            "shown": "last3" if only_short else "last5"}
