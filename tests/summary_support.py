"""The key figures print no mark in a cell: these put each one back from the closing line, so a test can
still say which mark a figure carries."""

from __future__ import annotations

import re

from valor.marks import QUALITY_LINE

# the short labels of the eight rows of a general company, in the order of its rows
GENERAL_SHORT = ("ROCE", "ROIC", "FCF sobre VE ajustado", "FCF sobre VE conservador", "Deuda neta / EBIT",
                 "Cobertura de intereses", "Crecimiento de ventas", "Crecimiento del BPA")


def quality_marks(block: str) -> dict[str, str]:
    """Short label of a row -> the mark the closing line gives it."""
    found = {}
    for line in block.splitlines():
        if line.startswith(f"- {QUALITY_LINE}"):
            for group in line[len(QUALITY_LINE) + 2:].split("; "):
                labels, mark = group.rsplit(", ", 1)
                found |= {label: mark for label in labels.split(", ")}
    return found


def with_marks(block: str) -> dict[str, str]:
    """Label -> cell of a general company's key figures, each figure with its mark after it, where the
    table used to print it."""
    rows = [[part.strip() for part in line.strip("|").split(" | ")] for line in block.splitlines()
            if line.startswith("| ") and not line.startswith("| Cifra |")]
    assert len(rows) == len(GENERAL_SHORT), rows
    marks, shown = quality_marks(block), {}
    for short, (label, value) in zip(GENERAL_SHORT, rows, strict=True):
        if mark := marks.get(short):
            figure = re.split(r"(?= \[| \(entre )", value, maxsplit=1)[0]
            value = f"{figure} {mark}{value[len(figure):]}"
        shown[label] = value
    return shown
