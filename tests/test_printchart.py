"""The charts of the printed report: their bars and their words are the tables' own."""

import re

import pytest

from valor import printchart
from valor.printchart import chart_text, charts, charts_html


def table(rows, years=range(2019, 2026), title="Cuenta de resultados (millones de EUR, salvo por acción)"):
    head = "| Línea | " + " | ".join(map(str, years)) + " |"
    return "\n".join([title, "", head, "|---" * (len(years) + 1) + "|",
                      *("| " + " | ".join(r) + " |" for r in rows)])


def run(*cells, label="Ingresos", years=range(2019, 2026), **kwargs):
    return {"tables": {"accounts_is": table([[label, *cells]], years, **kwargs)}}


SEVEN = ("1.200,5 ✓", "— [1]", "-30,0 ✓R", "<0,1 ✓", "40 ✓", "50,0 P½J [2]", "45,2 ✓")


def test_the_bars_are_the_figures_of_the_table_and_a_year_without_one_has_no_bar():
    (chart,) = charts(run(*SEVEN))
    assert [b and (b.year, b.value, b.text) for b in chart.bars] == [
        ("2019", 1200.5, "1.200,5"), None, ("2021", -30.0, "-30,0"), ("2022", 0.1, "<0,1"),
        ("2023", 40.0, "40"), ("2024", 50.0, "50,0"), ("2025", 45.2, "45,2")]
    assert chart.unit == "millones de EUR" and [b.restated for b in chart.bars if b][1] is True


def test_only_the_highest_the_lowest_and_the_last_carry_their_figure():
    words = chart_text(run(*SEVEN)).splitlines()
    assert words[:2] == ["Ingresos", "millones de EUR"]
    assert words[2:5] == ["1.200,5", "-30,0", "45,2"] and words[5:] == [str(y) for y in range(2019, 2026)]


def test_every_word_of_the_html_is_in_the_text_that_check_pdf_allows():
    from valor.tokens import numeric_tokens
    made = re.sub(r"<[^>]*>", "\n", charts_html(run(*SEVEN)).replace("&lt;", "<\u200b"))
    allowed = [t.text for t in numeric_tokens(chart_text(run(*SEVEN)))]
    assert sorted(t.text for t in numeric_tokens(made)) == sorted(allowed)


def test_ten_years_name_only_the_first_and_the_last():
    words = chart_text(run(*["5,0 ✓"] * 10, years=range(2016, 2026))).splitlines()
    assert [w for w in words if w.startswith("20")] == ["2016", "2025"]


@pytest.mark.parametrize("cells, kwargs", [
    (["5,0 ✓", "6,0 ✓"] + ["—"] * 5, {}),  # two years are not a history
    (["5,0 ✓"] * 7, {"title": "Sin unidad"}),
    (["5,0 ✓"] * 7, {"label": "Ingresos por alquiler"}),  # another line that begins alike
    (["5,0 ✓"] * 6, {}),  # a row of another width
])
def test_what_cannot_be_drawn_is_left_out(cells, kwargs):
    assert charts(run(*cells, **kwargs)) == [] and charts_html(run(*cells, **kwargs)) == ""


def drawn(*cells):
    """The bars as they are drawn: ``(class, left, top, bottom)``, in points down the page, and the zero."""
    made = charts_html(run(*cells))
    bars = re.findall(r'<div class="(bar[^"]*)" style="left:([\d.]+)%;width:[\d.]+%;top:([\d.-]+)pt;'
                      r'height:([\d.]+)pt"', made)
    zero = float(re.search(r'class="zero" style="top:([\d.]+)pt"', made)[1])
    return [(kind, float(left), float(top), float(top) + float(size)) for kind, left, top, size in bars], zero


def test_each_bar_is_drawn_at_its_year_with_its_size_its_side_of_the_zero_and_its_tone():
    bars, zero = drawn("10,0 ✓", "20,0 ✓R", "-10,0 ✓", "— [1]", "40,0 ✓", "-20,0 ✓R", "30,0 ✓")
    kinds = [kind.removeprefix("bar ") for kind, *_ in bars]
    assert kinds == ["up", "up old", "down", "up", "down old", "up"]
    step = 100 / 7
    assert [round((left - .16 * step) / step) for _, left, _, _ in bars] == [0, 1, 2, 4, 5, 6]
    unit = bars[0][3] - bars[0][2]
    for (kind, _, top, bottom), value in zip(bars, (1, 2, -1, 4, -2, 3), strict=True):
        assert bottom - top == pytest.approx(abs(value) * unit, abs=.2)
        assert (bottom if value > 0 else top) == pytest.approx(zero, abs=.2), kind


def test_a_run_without_tables_has_no_charts():
    assert charts_html({}) == "" and chart_text({}) == ""


def test_the_note_says_restated_only_when_a_bar_is():
    assert "reexpresados" in charts_html(run(*SEVEN))
    assert "reexpresados" not in charts_html(run(*["5,0 ✓"] * 7))


LONG = ("229.234,0 ✓", "265.595,0 ✓", "260.174,0 ✓", "274.515,0 ✓", "365.817,0 ✓", "394.328,0 ✓",
        "383.285,0 ✓", "391.035,0 ✓", "386.161,0 ✓")


def boxes(chart, width):
    return [(left, left + len(chart.bars[i].text) * printchart.CHAR_PT, top)
            for i, (left, top) in printchart._labels(chart, width).items()]


@pytest.mark.parametrize("cells", [LONG, LONG[::-1], tuple("-" + c for c in LONG), SEVEN,
                                   ("90,0 ✓", "-1.234.567,0 ✓", "1.234.567,0 ✓", "-5,0 ✓")])
def test_no_figure_leaves_the_chart_or_touches_another(cells):
    (chart,) = charts(run(*cells, years=range(2017, 2017 + len(cells))))
    width = printchart._width(4)
    found = boxes(chart, width)
    assert found and all(left >= 0 and right <= width for left, right, _ in found)
    for i, (left, right, top) in enumerate(found):
        assert all(right <= x or left >= y or abs(top - t) >= printchart.LINE_PT for x, y, t in found[i + 1:])


def test_a_long_figure_is_printed_above_the_taller_bar_beside_its_own():
    (chart,) = charts(run(*LONG, years=range(2017, 2026)))
    scale, zero = printchart._scale(chart)
    _, top = printchart._labels(chart, printchart._width(4))[0]
    assert top == pytest.approx(zero - 265595 * scale + 1.5)


def test_a_figure_that_would_be_far_from_its_bar_is_left_to_the_table():
    (chart,) = charts(run("95.000,0 ✓", "10.000,0 ✓", "90.000,0 ✓", "80.000,0 ✓", "85.000,0 ✓", "70.000,0 ✓",
                          "90.000,0 ✓"))
    assert set(printchart._labels(chart, printchart._width(4))) == {0, 6}  # the lowest is between tall ones
    assert set(printchart._labels(chart, 2000)) == {0, 1, 6}  # with room, it is there


def test_a_figure_raised_over_its_neighbours_is_left_out_even_when_it_touches_no_other():
    cells = ("95.000,0 ✓", *["50.000,0 ✓"] * 3, "10.000,0 ✓", *["50.000,0 ✓"] * 3, "80.000,0 ✓")
    (chart,) = charts(run(*cells, years=range(2017, 2026)))
    assert set(printchart._labels(chart, printchart._width(4))) == {0, 8}
