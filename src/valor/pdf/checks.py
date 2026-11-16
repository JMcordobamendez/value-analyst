"""Checks 0b and 0 on a PDF candidate: consolidated statements and the text lookup (Plan 6, Task 7).

``Verdict`` is shared with the identity checks of Task 8, so it lands first; Task 7 adds the checks.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    ok: bool
    check: str
    why: str | None
    detail: dict  # compared like the other fields; a Verdict is therefore not hashable
