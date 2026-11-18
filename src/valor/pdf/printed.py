"""The number as the page prints it (Plan 6, Task 4).

The report declares how it prints numbers (``decimal``, ``thousands``, ``negative``); nothing here guesses:
``1.234`` is 1234 in a Spanish report and 1.234 in an English one. A dash in a row is no figure
(``printed_dash``), never a zero (the capex-zero lesson of decision 0009). Values are ``Decimal`` built
from the printed text, never a ``float``.
"""

from __future__ import annotations

from decimal import Decimal

SCALES = {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}

# every character that stands for the declared thousands separator
_SPACES = "    "
_APOSTROPHES = "'’"
_MINUS = ("-", "−")
_DASHES = {"—", "–", "-", "−", "\u2011", "n/a", ""}  # U+2011, a non-breaking hyphen: Inditex 2018
_DIGITS = "0123456789"
_PUNCTUATION = ".,;:" + _SPACES + _APOSTROPHES


class PrintedError(Exception):
    """``code`` is ``printed_dash``, ``printed_unparseable`` or ``printed_separator``."""

    def __init__(self, code: str, text: str):
        super().__init__(f"{code}: {text!r}")
        self.code = code
        self.text = text


def _thousands_chars(thousands: str) -> str:
    if len(thousands) != 1:
        raise ValueError(f"thousands must be one character, not {thousands!r}")
    if thousands in tuple(_SPACES):
        return _SPACES
    if thousands in tuple(_APOSTROPHES):
        return _APOSTROPHES
    return thousands


def normalise(text: str, *, thousands: str) -> str:
    """The printed text in one canonical form: every space of thousands is a space, ``’`` is ``'``."""
    if thousands == " ":
        return "".join(" " if ch in _SPACES else ch for ch in text)
    if thousands == "'":
        return text.replace("’", "'")
    return text


def parse(text: str, *, decimal: str, thousands: str, negative: str) -> Decimal:
    """The value with the sign it is printed with; ``PrintedError`` when the page is not a figure."""
    body = text.strip()
    if body.lower() in _DASHES:
        raise PrintedError("printed_dash", text)
    sign = 1
    if negative == "parentheses" and body.startswith("(") and body.endswith(")"):
        sign, body = -1, body[1:-1].strip()
    elif negative == "minus" and body[0] in _MINUS:
        sign, body = -1, body[1:].strip()
    seps = _thousands_chars(thousands)
    integer, point, fraction = body.partition(decimal)
    if not integer or any(ch not in _DIGITS + seps for ch in integer):
        _refuse_symbols(body, text, decimal, seps)
    if any(ch in seps for ch in integer):
        groups = _split(integer, seps)
        if not (1 <= len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:])):
            raise PrintedError("printed_separator", text)
        if groups[0].startswith("0"):  # "0,123" is not a thousands group: it would read as 123
            raise PrintedError("printed_separator", text)
        integer = "".join(groups)
    if point and (not fraction or any(ch not in _DIGITS for ch in fraction)):
        if any(ch in _PUNCTUATION and ch != decimal for ch in fraction):
            raise PrintedError("printed_separator", text)
        raise PrintedError("printed_unparseable", text)
    value = Decimal(f"{integer}.{fraction}" if point else integer)
    return -value if sign < 0 else value


def _split(integer: str, seps: str) -> list[str]:
    groups, current = [], ""
    for ch in integer:
        if ch in seps:
            groups.append(current)
            current = ""
        else:
            current += ch
    groups.append(current)
    if not all(g and all(c in _DIGITS for c in g) for g in groups):
        raise PrintedError("printed_unparseable", integer)
    return groups


def _refuse_symbols(body: str, text: str, decimal: str, seps: str) -> None:
    """Something other than digits and the declared marks: an undeclared mark or not a number at all."""
    for ch in body:
        if ch in _PUNCTUATION and ch != decimal and ch not in seps:
            raise PrintedError("printed_separator", text)
    raise PrintedError("printed_unparseable", text)


def absolute(value: Decimal, scale: str) -> Decimal:
    """The value in currency units, exact."""
    if scale not in SCALES:
        raise ValueError(f"unknown scale {scale!r}")
    return value * SCALES[scale]
