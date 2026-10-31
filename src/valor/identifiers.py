"""The identifiers a company is found by outside the SEC: the LEI (ISO 17442) and the ISIN (ISO 6166),
each with its check digits, so that a mistyped one is refused instead of looked up."""

from __future__ import annotations

import re

_LEI = re.compile(r"[A-Z0-9]{18}[0-9]{2}")
_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def _digits(text: str) -> str:
    return "".join(str(int(c, 36)) for c in text)


def is_lei(text: str) -> bool:
    """Twenty characters whose number (A = 10 ... Z = 35) is 1 modulo 97 (ISO 7064 MOD 97-10)."""
    return bool(_LEI.fullmatch(text)) and int(_digits(text)) % 97 == 1


def is_isin(text: str) -> bool:
    """Two letters of a country, nine characters and a Luhn check digit over the letters as numbers."""
    if not _ISIN.fullmatch(text):
        return False
    total = 0
    for i, ch in enumerate(reversed(_digits(text[:-1]))):
        n = int(ch) * (2 if i % 2 == 0 else 1)
        total += n // 10 + n % 10
    return (10 - total % 10) % 10 == int(text[-1])
