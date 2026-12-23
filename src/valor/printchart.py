"""The small charts of the printed report: one measure each, drawn from the tables of the run.

The bars and the numbers beside them are read from the text of the run's own tables, never from the
note, and drawn as boxes with text (no picture: ``check-pdf`` refuses one). ``chart_text`` is every word
they print, and ``check-pdf`` allows its numbers on the page as it does the marks legend: they are the
engine's, of a run whose hash it has verified. A year without a figure has no bar and no zero.
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

# (table, the first words of the row, title). The first four that have enough years are drawn.
CHARTS = (
    ("accounts_is", "Ingresos", "Ingresos"),
    ("accounts_is", "EBIT (resultado de explotación)", "Resultado de explotación"),
    ("accounts_is", "Beneficio neto atribuido", "Beneficio neto atribuido"),
    ("metrics_cash", "FCF simple", "Caja libre (FCF simple)"),
    ("accounts_bs", "Patrimonio neto total", "Patrimonio neto"),
)
ANCHOR = "accounts_is"  # the charts go before the first table of this name
MAX_CHARTS, MIN_YEARS, ALL_YEARS = 4, 3, 7  # with more years than ALL_YEARS only the first and last are named
PLOT_PT = 62  # the height of the bars
ROW_PT, GAP_PT = 504, 14  # the width of the row of charts and the space between two
CHAR_PT, LINE_PT = 3.7, 8.1  # a character of a printed figure at most, and its line
UNIT = re.compile(r"\(((?:miles de |millones de )?[^,;()]+)")
FIGURE = re.compile(r"(-?)(<?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))? (\S+)")


@dataclass(frozen=True)
class Bar:
    year: str
    text: str  # the figure as the table prints it, without its mark
    value: float
    restated: bool


@dataclass(frozen=True)
class Chart:
    title: str
    unit: str
    bars: tuple[Bar | None, ...]
    years: tuple[str, ...]


def _parts(tables: Mapping[str, str], base: str) -> list[str]:
    return [tables[name] for name in tables if name == base or re.fullmatch(rf"{base}_\d+", name)]


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _bar(year: str, cell: str) -> Bar | None:
    m = FIGURE.match(cell)
    if not m:
        return None
    value = float(m[3].replace(".", "") + "." + (m[4] or "0"))
    return Bar(year, cell[:m.start(5)].strip(), -value if m[1] else value, "R" in m[5])


def charts(run: Mapping[str, Any]) -> list[Chart]:
    out: list[Chart] = []
    for base, label, title in CHARTS:
        for block in _parts(run.get("tables", {}), base):
            rows = [_cells(line) for line in block.splitlines() if line.startswith("|")]
            row = next((r for r in rows if r[0] == label or r[0].startswith(label + " [")), None)
            if (row is None or len(row) != len(rows[0])
                    or not all(re.fullmatch(r"\d{4}", y) for y in rows[0][1:])):
                continue
            bars = tuple(_bar(y, c) for y, c in zip(rows[0][1:], row[1:], strict=True))
            unit = UNIT.search(block)
            if sum(b is not None for b in bars) >= MIN_YEARS and unit:
                out.append(Chart(title, unit[1], bars, tuple(rows[0][1:])))
            break
    return out[:MAX_CHARTS]


def _width(count: int) -> float:
    """The width of one of ``count`` charts in a row."""
    return (ROW_PT - GAP_PT * (count - 1)) / count


def _scale(chart: Chart) -> tuple[float, float]:
    """Points per unit, and how far down the plot its zero is."""
    values = [b.value for b in chart.bars if b]
    high, low = max(0.0, *values), min(0.0, *values)
    scale = PLOT_PT / ((high - low) or 1.0)
    return scale, high * scale


def _labels(chart: Chart, width: float) -> dict[int, tuple[float, float]]:
    """``bar -> (left, top)`` of the figures that are printed: the last there is, the highest and the lowest,
    in that order. A figure stays inside the plot and clear of the bars under it; one that would touch
    another figure, or end up far from its own bar, is left to the table."""
    scale, zero = _scale(chart)
    step = width / len(chart.bars)
    known = [(b.value, i) for i, b in enumerate(chart.bars) if b]
    out: dict[int, tuple[float, float]] = {}
    for i in dict.fromkeys((max(i for _, i in known), max(known)[1], min(known)[1])):
        bar = chart.bars[i]
        assert bar is not None
        wide = len(bar.text) * CHAR_PT
        left = min(max((i + .5) * step - wide / 2, 0.0), width - wide)
        over = [b for j, b in enumerate(chart.bars) if b and (j + 1) * step > left and j * step < left + wide]
        near = [b.value for b in over if (b.value < 0) == (bar.value < 0)]
        far = max(near, key=abs)
        top = zero - far * scale + (1.5 if bar.value >= 0 else 11.5)
        clear = all(abs(top - t) >= LINE_PT or left >= x + len(chart.bars[j].text) * CHAR_PT + 2
                    or left + wide + 2 <= x for j, (x, t) in out.items())
        if clear and abs(far - bar.value) * scale <= LINE_PT * 1.5:
            out[i] = (left, top)
    return out


def _years(chart: Chart) -> list[str]:
    last = len(chart.years) - 1
    return [y if last < ALL_YEARS or i in (0, last) else "" for i, y in enumerate(chart.years)]


def chart_text(run: Mapping[str, Any]) -> str:
    """Every word the charts print, a line for each."""
    lines, found = [], charts(run)
    for chart in found:
        named = [bar.text for i in sorted(_labels(chart, _width(len(found)))) if (bar := chart.bars[i])]
        lines += [chart.title, chart.unit, *named, *_years(chart)]
    return "\n".join(line for line in lines if line)


def _chart_html(chart: Chart, width: float, foot: float) -> str:
    """``foot``: the room under the bars, for the figures of the negative ones of the row."""
    scale, zero = _scale(chart)
    step, labels = 100 / len(chart.bars), _labels(chart, width)
    out = []
    for i, (bar, year) in enumerate(zip(chart.bars, _years(chart), strict=True)):
        if bar:
            size = max(abs(bar.value) * scale, 0.6)
            top = zero - size if bar.value >= 0 else zero
            side = "up" if bar.value >= 0 else "down"
            tone = " old" if bar.restated else ""
            out.append(f'<div class="bar {side}{tone}" style="left:{(i + .16) * step:.2f}%;'
                       f'width:{step * .68:.2f}%;top:{top + 11:.1f}pt;height:{size:.1f}pt"></div>')
            if i in labels:
                left, at = labels[i]
                out.append(f'<div class="val" style="left:{left:.1f}pt;width:{len(bar.text) * CHAR_PT:.1f}pt;'
                           f'top:{at:.1f}pt">{html.escape(bar.text)}</div>')
        if year:
            out.append(f'<div class="yr" style="left:{i * step:.2f}%;width:{step:.2f}%;'
                       f'top:{PLOT_PT + 11 + foot}pt">{year}</div>')
    return (f'<div class="chart"><div class="ct">{html.escape(chart.title)}</div>'
            f'<div class="cu">{html.escape(chart.unit)}</div>'
            f'<div class="plot" style="height:{PLOT_PT + 21 + foot}pt">'
            f'<div class="zero" style="top:{zero + 11:.1f}pt"></div>{"".join(out)}</div></div>')


NOTE = "Las mismas cifras de las tablas de esta sección y de la siguiente, con sus marcas y sus notas allí."
NOTE_RESTATED = " En claro, los años reexpresados por un informe posterior."


def charts_html(run: Mapping[str, Any]) -> str:
    """The row of charts, or nothing when the run has no measure with enough years."""
    found = charts(run)
    if not found:
        return ""
    restated = any(b and b.restated for c in found for b in c.bars)
    foot = 12 if any(b and b.value < 0 for c in found for b in c.bars) else 2
    drawn = "".join(_chart_html(c, _width(len(found)), foot) for c in found)
    return (f'<div class="charts"><div class="row">{drawn}</div>'
            f'<div class="cn">{NOTE}{NOTE_RESTATED if restated else ""}</div></div>')
