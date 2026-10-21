"""Decimal helpers: rounding units and tolerance between two reported values."""

from __future__ import annotations

from decimal import Decimal

# Reported statements round to thousands or millions; beyond 1e6 we stop counting zeros
# because a value like 3,000,000,000,000 is still "rounded to the million" at best.
_MAX_UNIT_EXPONENT = 6
# An INTEGER is assumed to carry at least this many significant digits, in BOTH directions:
# 1,000,000 is read as rounded to the ten-thousand at most, never to the million, and a short round
# number is not coarser than its third digit either (2 is 2.00, unit 0.01; 20 is 20.0, unit 0.1;
# 200 has unit 1), so 2 and 2.40 are not "the same". A DECIMAL keeps its printed exponent (6.16 is
# +-0.005, 2.5 is +-0.05: 2.54 is consistent with 2.5): known limit, since the source JSON drops
# trailing zeros. A zero has no scale of its own: the other operand's unit decides.
_MIN_SIGNIFICANT_DIGITS = 3


def unit_of(value: Decimal) -> Decimal:
    """Size of the last reported digit: 1 for 365817, 1e6 for 365817000000, 0.01 for 6.16."""
    if value == 0:
        return Decimal(1)
    normalised = value.normalize()
    exponent = normalised.as_tuple().exponent
    if not isinstance(exponent, int):  # NaN / Infinity
        raise ValueError(f"cannot take the unit of a non-finite value: {value}")
    if exponent < 0:
        return Decimal(1).scaleb(exponent)
    digits = len(normalised.as_tuple().digits) + exponent
    cap = digits - _MIN_SIGNIFICANT_DIGITS  # may be negative: 2 is 2.00, not "2 +- 0.5"
    return Decimal(1).scaleb(min(exponent, _MAX_UNIT_EXPONENT, cap))


def tolerance(a: Decimal, b: Decimal) -> Decimal:
    """Rounding tolerance when comparing two values reported at possibly different scales."""
    if a == 0 and b != 0:  # a zero has no scale of its own: the other value's unit decides
        return unit_of(b) / 2
    if b == 0 and a != 0:
        return unit_of(a) / 2
    return max(unit_of(a), unit_of(b)) / 2


def same_value(a: Decimal, b: Decimal) -> bool:
    """True when ``a`` and ``b`` differ by no more than rounding."""
    return abs(a - b) <= tolerance(a, b)
