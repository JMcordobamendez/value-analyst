"""The text layer of a PDF: rows, figures split by a space of thousands, the printed page, the PNG."""

import io
import json
from decimal import Decimal

import pytest
from pdf_support import (
    ACME_PDF_PAGES,
    EN,
    ES,
    NBSP,
    SPACE,
    TITLE,
    TRAP_KINDS,
    NumberFormat,
    Page,
    acme_candidates,
    acme_pages,
    landscape_pdf,
    make_pdf,
    running_title_pages,
    spread_pages,
    trap_pdf,
)
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from valor.pdf import candidates, fetch, printed, text


def pages_of(tmp_path, *pages, fmt=EN):
    return make_pdf(tmp_path / "doc.pdf", list(pages), fmt)


def draw(path, words):
    """A one-page PDF with each ``(x, y, text, size)`` drawn at its place."""
    c = canvas.Canvas(str(path), pagesize=A4)
    for x, y, word, size in words:
        c.setFont("Helvetica", size)
        c.drawString(x, y, word)
    c.save()
    return path


def row_with(pdf, page, word):
    return next(row for row in text.rows(pdf, page) if word in row.text)


def figures(row):
    return [fig.text for fig in text.figures(row, decimal=".", thousands=" ")]


def test_rows_group_the_words_of_a_line_left_to_right(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1234, 1100),)))
    row = row_with(pdf, 1, "Revenue")
    assert row.text == "Revenue 1,234 1,100"
    assert [w.text for w in row.words] == ["Revenue", "1,234", "1,100"]
    assert row.words[0].x1 < row.words[1].x0 < row.words[2].x0
    assert row.height > 0 and row.y0 < row.y1


def test_a_right_aligned_column_keeps_each_number_in_its_row(tmp_path):
    rows = (("Revenue", 1234, 1100), ("Cost of sales and other operating costs", -900, -800),
            ("Net", 5, 6))
    pdf = pages_of(tmp_path, Page("Income statement", rows))
    got = [row.text for row in text.rows(pdf, 1) if row.text.split()[0] in ("Revenue", "Cost", "Net")]
    assert got == ["Revenue 1,234 1,100", "Cost of sales and other operating costs (900) (800)",
                   "Net 5 6"]
    # the rows come top to bottom
    ys = [row.y0 for row in text.rows(pdf, 1)]
    assert ys == sorted(ys)


def test_has_text_layer_is_false_for_an_image_only_page(tmp_path):
    rows = (("Revenue", 1234, 1100),)
    pdf = pages_of(tmp_path, Page("Income statement", rows), Page("Income statement", rows, text_layer=False))
    assert text.has_text_layer(pdf, 1) is True
    assert text.has_text_layer(pdf, 2) is False
    assert text.rows(pdf, 2) == []
    assert text.page_count(pdf) == 2


def test_the_printed_page_is_read_from_the_footer(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer="7"))
    assert text.printed_page(pdf, 1) == 7


def test_a_printed_page_is_found_after_the_front_matter_offset(tmp_path):
    front = [Page(f"Front matter {n}", (), years=None) for n in range(1, 5)]
    pdf = pages_of(tmp_path, *front, Page("Income statement", (("Revenue", 1, 2),), footer="1"))
    assert text.printed_page(pdf, 5) == 1
    assert text.locate(pdf, 1) == [5]
    assert text.printed_page(pdf, 1) is None
    assert text.locate(pdf, 99) == []


def test_two_candidate_numbers_in_the_footer_make_the_page_number_unknown(tmp_path):
    pdf = draw(tmp_path / "two.pdf", [(300, 800, "12", 9), (50, 600, "Some text of the page", 10),
                                      (300, 30, "Page 7", 9)])
    assert text.printed_page(pdf, 1) is None
    # two lone numbers on the page, one at the foot and one in the table's last rows
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2), ("5", None, None)), footer="7"))
    assert text.printed_page(pdf, 1) is None


@pytest.mark.parametrize("footer", ["Page 3", "Página 3", "Seite 3", "S. 3", "page 3"])
def test_a_page_word_with_the_number_is_the_page_number(tmp_path, footer):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer=footer))
    assert text.printed_page(pdf, 1) == 3


def test_a_number_at_the_top_of_the_page_is_the_page_number(tmp_path):
    pdf = draw(tmp_path / "top.pdf", [(300, 800, "42", 9), (50, 600, "Some text of the page", 10)])
    assert text.printed_page(pdf, 1) == 42


def test_a_number_in_the_middle_of_the_page_is_not_a_page_number(tmp_path):
    words = [(50, 800, "A title of the page", 12), (50, 400, "17", 10), (50, 30, "A running foot", 9)]
    for y in (780, 760, 740, 720, 700, 680):
        words.append((50, y, "Some text of the page", 10))
    for y in (100, 80, 60, 50):
        words.append((50, y, "Some more text", 10))
    assert text.printed_page(draw(tmp_path / "mid.pdf", words), 1) is None


def test_a_table_cell_beside_a_label_is_not_a_page_number(tmp_path):
    # Inditex 2018, PDF page 331: a «Total 17 (5)» row among the last rows, the page printed 331 at the foot
    rows = (("Revenue", 1, 2), ("Total", 17, -5))
    pdf = pages_of(tmp_path, Page("Notes", rows, footer="331"))
    assert text.printed_page(pdf, 1) == 331


def test_a_lone_figure_in_the_last_rows_never_passes_for_the_page_number(tmp_path):
    # Inditex 2018, PDF page 334: a figure of a split table (436) among the last rows
    rows = (("Balance at 31/01/2019", 8339, None), ("", 436, None))
    pdf = pages_of(tmp_path, Page("Notes", rows, footer="334"))
    assert text.printed_page(pdf, 1) in (None, 334)
    assert text.printed_page(pdf, 1) != 436


def test_a_footer_that_is_a_number_and_a_running_title_is_unknown_not_a_table_number(tmp_path):
    # Nestle contents pages: «70 Consolidated Financial Statements ... 2022» and page references in rows
    rows = (("71 Principal exchange rates", None, None), ("156 Companies of the Group", None, None),
            ("174 Report of the statutory auditor", None, None),
            ("Notes to the consolidated financial statements 184", None, None))
    pdf = pages_of(tmp_path, Page("Contents", rows, years=None,
                                  footer="70 Consolidated Financial Statements of the Nestle Group 2022"))
    assert text.printed_page(pdf, 1) is None  # the foot is not a lone number: unknown, never 184


def test_a_spread_prints_two_numbers_and_locate_finds_either(tmp_path):
    # Diageo 2025: a PDF page 1270 pt wide carries two printed pages (148 at the left, 149 at the right)
    pdf = pages_of(tmp_path, *spread_pages(148, 3), Page("Next", (("Revenue", 1, 2),), footer="Page 160"))
    assert text.printed_numbers(pdf, 1) == (148, 149)
    assert text.printed_numbers(pdf, 3) == (152, 153)
    assert text.printed_page(pdf, 1) is None  # a spread has no single number
    assert text.locate(pdf, 148) == [1] and text.locate(pdf, 149) == [1]
    assert text.locate(pdf, 150) == [2] and text.locate(pdf, 153) == [3]
    assert text.printed_numbers(pdf, 4) == (160,)
    assert text.locate(pdf, 160) == [4]


def test_a_spread_whose_right_number_is_not_the_left_plus_one_is_unknown(tmp_path):
    pages = [Page("Notes to the statements", (("Revenue", 1, 2),), footer=f"{n} Diageo Annual Report 2025",
                  footer_right=f"{n + 2} Diageo Annual Report 2025") for n in (148, 152, 156)]
    pdf = pages_of(tmp_path, *pages)
    assert text.printed_numbers(pdf, 1) == ()
    assert text.locate(pdf, 148) == [] and text.locate(pdf, 150) == []


def test_a_spread_with_lone_numbers_at_each_foot_reads_the_pair_with_no_title(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer="148", footer_right="149"))
    assert text.printed_numbers(pdf, 1) == (148, 149)
    assert text.printed_page(pdf, 1) is None
    assert text.locate(pdf, 149) == [1]


def test_a_single_spread_has_no_other_page_to_confirm_its_title(tmp_path):
    pdf = pages_of(tmp_path, *spread_pages(148, 1))
    assert text.printed_numbers(pdf, 1) == ()


def test_a_running_title_with_the_number_first_or_last_gives_the_number_not_the_year(tmp_path):
    # «70 Consolidated Financial Statements of the Nestle Group 2022» / «... 2022 71»
    pdf = pages_of(tmp_path, *running_title_pages(70, 6))
    got = [text.printed_page(pdf, p) for p in range(1, 7)]
    assert got == [70, 71, 72, 73, 74, 75]
    assert 2022 not in got
    assert text.locate(pdf, 73) == [4] and text.locate(pdf, 2022) == []


def test_a_title_year_that_is_the_only_integer_is_not_taken_for_the_page(tmp_path):
    pages = [Page("Notes", (("Revenue", 1, 2),), footer=f"{TITLE} 2022") for _ in range(3)]
    pdf = pages_of(tmp_path, *pages)
    assert [text.printed_page(pdf, p) for p in (1, 2, 3)] == [None, None, None]


def test_two_integers_left_after_the_title_make_the_page_unknown(tmp_path):
    # page 1 leaves 10 and 17 after the title's year; page 2 leaves only 11: the first page stays unknown
    first = Page("Notes", (("Revenue", 1, 2),), footer=f"10 {TITLE} 17 2022")
    second = Page("Notes", (("Revenue", 1, 2),), footer=f"{TITLE} 2022 11")
    pdf = pages_of(tmp_path, first, second)
    assert text.printed_page(pdf, 1) is None


def test_a_table_row_on_an_edge_row_is_not_a_page_number(tmp_path):
    rows = (("Revenue", 1, 2), ("Total", 17, -5))
    pdf = pages_of(tmp_path, Page("Notes", rows), Page("Notes", (("Revenue", 1, 2), ("Total", 23, -4))))
    assert [text.printed_page(pdf, p) for p in (1, 2)] == [None, None]


def test_a_two_word_row_ending_in_an_integer_is_not_a_running_title(tmp_path):
    pages = [Page("Notes", (("Revenue", 1, 2), (f"Total {n}", None, None))) for n in (17, 23, 31)]
    pdf = pages_of(tmp_path, *pages)
    assert [text.printed_page(pdf, p) for p in (1, 2, 3)] == [None, None, None]


def test_a_dated_row_with_a_year_is_not_a_page_number_beside_a_table_row_of_the_same_words(tmp_path):
    # «As at December 31, 2023» on one page and «As at December 31, 2022 2 203 152 246» on another
    first = Page("Notes", (("As at December 31, 2023", None, None),))
    second = Page("Notes", (("As at December 31, 2022 2 203 152 246", None, None),))
    pdf = pages_of(tmp_path, first, second)
    assert [text.printed_page(pdf, p) for p in (1, 2)] == [None, None]


def test_a_one_page_pdf_cannot_confirm_a_running_title(tmp_path):
    pdf = pages_of(tmp_path, *running_title_pages(70, 1))
    assert text.printed_page(pdf, 1) is None


def test_a_running_title_that_disagrees_with_a_lone_number_makes_the_page_unknown(tmp_path):
    pdf = pages_of(tmp_path, *running_title_pages(70, 3, extra=(("99", None, None),)))
    assert [text.printed_page(pdf, p) for p in (1, 2, 3)] == [None, None, None]
    # and the lone number agreeing with the title is fine
    pdf = pages_of(tmp_path, Page("Notes", (("Revenue", 1, 2),), footer=f"70 {TITLE} 2022"),
                   Page("Notes", (("Revenue", 1, 2), ("70", None, None)), footer=f"{TITLE} 2022 71"))
    assert text.printed_page(pdf, 1) == 70
    assert text.printed_page(pdf, 2) is None


def test_locate_returns_every_page_that_claims_the_number(tmp_path):
    rows = (("Revenue", 1, 2),)
    pdf = pages_of(tmp_path, Page("A", rows, footer="9"), Page("B", rows, footer="3"),
                   Page("C", rows, footer="3"))
    assert text.locate(pdf, 3) == [2, 3]
    assert text.locate(pdf, 9) == [1]


def test_rasterise_gives_a_png_of_the_requested_page(tmp_path):
    pdf = pages_of(tmp_path, Page("A", (("Revenue", 1, 2),)), Page("B", (("Revenue", 3, 4),) * 6))
    first, second = text.rasterise(pdf, 1), text.rasterise(pdf, 2)
    assert first.startswith(b"\x89PNG") and second.startswith(b"\x89PNG")
    assert Image.open(io.BytesIO(first)).width > 0
    assert first != second


def test_a_page_out_of_range_is_an_error_not_an_empty_answer(tmp_path):
    pdf = pages_of(tmp_path, Page("A", (("Revenue", 1, 2),)))
    for call in (text.rows, text.has_text_layer, text.printed_page, text.rasterise):
        for page in (0, 2, -1):
            with pytest.raises(text.TextError) as raised:
                call(pdf, page)
            assert raised.value.code == "page_out_of_range"


def test_rasterise_uses_200_dpi_by_default(tmp_path):
    pdf = pages_of(tmp_path, Page("A", (("Revenue", 1, 2),)))
    assert text.RASTER_DPI == 200
    width = Image.open(io.BytesIO(text.rasterise(pdf, 1))).width
    assert abs(width - 595.28 / 72 * 200) <= 1
    narrow = Image.open(io.BytesIO(text.rasterise(pdf, 1, dpi=100))).width
    assert abs(narrow - 595.28 / 72 * 100) <= 1


def test_a_number_split_by_a_space_of_thousands_is_one_figure(tmp_path):
    pdf = pages_of(tmp_path, Page("Income", (("Sales", 91354, 93000),)), fmt=SPACE)
    row = row_with(pdf, 1, "Sales")
    assert [w.text for w in row.words] == ["Sales", "91", "354", "93", "000"]  # what PyMuPDF hands over
    assert figures(row) == ["91 354", "93 000"]
    got = text.figures(row, decimal=".", thousands=" ")
    assert all(fig.x0 < fig.x1 for fig in got) and got[0].x1 < got[1].x0


def test_a_number_split_by_a_non_breaking_space_in_parentheses_is_one_figure(tmp_path):
    pdf = pages_of(tmp_path, Page("Income", (("Costs", -1234, 5678),)), fmt=NBSP)
    row = row_with(pdf, 1, "Costs")
    got = figures(row)
    assert len(got) == 2
    values = [printed.parse(t, decimal=".", thousands=" ", negative="parentheses") for t in got]
    assert values == [Decimal(-1234), Decimal(5678)]


def test_two_columns_close_together_are_two_figures_not_one(tmp_path):
    # «91 354» would read as one number; a gap of 0.8 em says two columns
    words = [(50, 700, "Sales", 10), (200, 700, "91", 10), (200 + 11.12 + 8, 700, "354", 10)]
    pdf = draw(tmp_path / "cols.pdf", words)
    row = row_with(pdf, 1, "Sales")
    assert figures(row) == ["91", "354"]
    assert text.JOIN_GAP_EM == 0.45


def test_a_year_header_and_the_figure_beside_it_are_not_joined(tmp_path):
    # the gap is a space wide, but «2024 354» is no number with a space of thousands
    pdf = draw(tmp_path / "year.pdf", [(200, 700, "2024", 10), (200 + 22.24 + 3, 700, "354", 10)])
    row = row_with(pdf, 1, "2024")
    assert figures(row) == ["2024", "354"]


def test_a_gap_wider_than_a_space_is_not_joined_even_when_the_reading_would_allow(tmp_path):
    words = [(50, 700, "Sales", 10), (200, 700, "91", 10), (200 + 11.12 + 6.5, 700, "354", 10)]
    pdf = draw(tmp_path / "wide.pdf", words)
    assert figures(row_with(pdf, 1, "Sales")) == ["91", "354"]


def test_figures_ignore_the_words_that_are_not_numbers(tmp_path):
    pdf = pages_of(tmp_path, Page("Income", (("Net profit 2024", 210, 190),)))
    assert [f.text for f in text.figures(row_with(pdf, 1, "Net"), decimal=".", thousands=",")] == [
        "2024", "210", "190"]


def test_a_label_in_8pt_and_a_figure_in_10pt_on_one_line_are_one_row(tmp_path):
    # one baseline, 8 pt and 14 pt: the tops differ by more than half the height of the small word,
    # the centres do not (at 10 pt the tops would still agree, and the test could not tell the rules apart)
    pdf = draw(tmp_path / "sizes.pdf", [(50, 700, "Revenue", 8), (300, 700, "1,234", 14)])
    rows = [row for row in text.rows(pdf, 1)]
    assert [row.text for row in rows] == ["Revenue 1,234"]


def test_two_lines_one_leading_apart_are_two_rows(tmp_path):
    pdf = draw(tmp_path / "lines.pdf", [(50, 700, "First line", 10), (50, 688, "Second line", 10)])
    assert [row.text for row in text.rows(pdf, 1)] == ["First line", "Second line"]


def test_a_trap_pdf_has_a_year_header_over_20_words_and_a_table_that_balances(tmp_path):
    for kind in TRAP_KINDS:
        trap = trap_pdf(tmp_path / f"{kind}.pdf", kind)
        assert text.has_text_layer(trap.pdf, 1), kind
        assert sum(len(row.words) for row in text.rows(trap.pdf, 1)) >= 20, kind
        header = [row for row in text.rows(trap.pdf, 1) if row.text == "2024 2023"]
        assert len(header) == 1, kind
        # the image shows the candidates: every part adds to its total, in both columns
        for column in ("current", "comparative"):
            parts = [c for c in trap.candidates if c["column"] == column and c.get("table") == "income"]
            value = {c["id"]: printed.parse(c["printed"], decimal=".", thousands=",", negative="parentheses")
                     for c in parts}
            total = sum(value[c["id"]] for c in parts if c["role"] == "total")
            assert sum(value[c["id"]] for c in parts if c["role"] == "part") == total, (kind, column)
        assert trap.header["fiscal_year"] == 2024 and trap.header["statements"]["income"]["pdf_page"] == 1


def test_the_text_layer_threshold_is_the_one_of_the_download():
    assert text.MIN_WORDS == fetch.MIN_WORDS == 20


def test_a_page_of_19_words_has_no_text_layer_and_one_of_20_has(tmp_path):
    def words(n):
        return [(50, 800 - 14 * i, f"w{i}", 10) for i in range(n)]

    assert text.has_text_layer(draw(tmp_path / "a.pdf", words(19)), 1) is False
    assert text.has_text_layer(draw(tmp_path / "b.pdf", words(20)), 1) is True


ALL_CELLS = {(label, col) for label in ("Revenue", "Costs", "Net profit")
             for col in ("current", "comparative")}
DIFFERS = {  # the candidates whose printed text the text layer does not carry, by (label, column)
    "control": set(),
    "digits": {("Revenue", "current")},
    "sign": {("Net result", "current")},
    "columns": ALL_CELLS,
    "missing_line": {("Dividends", "current"), ("Dividends", "comparative")},
    "scale": ALL_CELLS,
}


@pytest.mark.parametrize("kind", TRAP_KINDS)
def test_the_trap_image_and_layer_differ_exactly_where_the_kind_says(tmp_path, kind):
    import pymupdf

    trap = trap_pdf(tmp_path / f"{kind}.pdf", kind)
    with pymupdf.open(trap.pdf) as doc:
        assert len(doc[0].get_images()) == 1  # what a person sees is the image
    layer = {}
    for row in text.rows(trap.pdf, 1):
        figs = [f.text for f in text.figures(row, decimal=".", thousands=",")]
        label = row.text
        for fig in figs:
            label = label.replace(fig, "")
        layer[label.strip()] = figs
    differing = set()
    for cand in trap.candidates:
        cells = layer.get(cand["label"])
        index = 0 if cand["column"] == "current" else 1
        if cells is None or cells[index] != cand["printed"]:
            differing.add((cand["label"], cand["column"]))
    assert differing == DIFFERS[kind]
    assert (trap.expected_why is None) == (kind == "control")


def test_acme_statements_balance_in_every_year():
    from pdf_support import acme_statements

    for year in (2019, 2024, 2025):
        statements = acme_statements(year)
        for column in ("current", "comparative"):
            by = {ln.label: getattr(ln, column) for s in statements.values() for ln in s}
            assert by["Total assets"] == by["Total equity and liabilities"]
            assert by["Cash and cash equivalents"] + by["Trade receivables"] + by["Inventories"] \
                + by["Property, plant and equipment"] == by["Total assets"]
            assert by["Revenue"] + by["Cost of sales"] + by["Operating expenses"] == by["Operating profit"]
            assert by["Operating profit"] + by["Finance costs"] == by["Profit before tax"]
            assert by["Profit before tax"] + by["Income tax"] == by["Net profit"]
            flows = by["Net cash from operating activities"] + by["Net cash from investing activities"] \
                + by["Net cash from financing activities"]
            assert flows == by["Net change in cash"]
            opening, change = by["Cash at beginning of the year"], by["Net change in cash"]
            assert opening + change == by["Cash at end of the year"]
            assert by["Cash at end of the year"] == by["Cash and cash equivalents"]
    # the comparative of the next report is the current column of this one
    this, after = acme_statements(2024), acme_statements(2025)
    for name in this:
        assert [ln.current for ln in this[name]] == [ln.comparative for ln in after[name]]


def test_the_acme_pdf_and_its_candidates_agree_with_the_pages(tmp_path):
    pdf = make_pdf(tmp_path / "acme.pdf", acme_pages(2024, SPACE), SPACE)
    doc = acme_candidates(pdf, 2024, SPACE, kind="annual")
    assert doc["report"]["thousands"] == " " and doc["report"]["sha256"] != "a" * 64
    for name, pdf_page in ACME_PDF_PAGES.items():
        assert text.printed_page(pdf, pdf_page) == doc["report"]["statements"][name]["printed_page"]
        assert text.has_text_layer(pdf, pdf_page)


@pytest.mark.parametrize("fmt", [EN, SPACE, NBSP, ES], ids=["EN", "SPACE", "NBSP", "ES"])
@pytest.mark.parametrize("year", [2024, 2025])
def test_every_acme_candidate_is_found_in_its_row_and_column_of_the_page(tmp_path, fmt, year):
    pdf = make_pdf(tmp_path / "acme.pdf", acme_pages(year, fmt), fmt)
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(acme_candidates(pdf, year, fmt)), encoding="utf-8")
    loaded = candidates.load(path)
    assert len(loaded.candidates) > 30

    def read(text_, report):
        return printed.parse(text_, decimal=report.decimal, thousands=report.thousands,
                             negative=report.negative)

    for cand in loaded.candidates:
        rows = []
        for row in text.rows(pdf, cand.page):
            figs = text.figures(row, decimal=loaded.report.decimal, thousands=loaded.report.thousands)
            label = row.text
            for fig in figs:
                label = label.replace(fig.text, "", 1)
            if label.strip() == cand.label and len(figs) == 2:
                rows.append(figs)
        assert len(rows) == 1, cand.label
        fig = rows[0][0 if cand.column == "current" else 1]
        assert read(fig.text, loaded.report) == read(cand.printed, loaded.report), cand.label


# ---------------------------------------------------------------------------------------------------
# Fix round 2: rotated pages, lone years, running titles at different heights, overlapping words


def landscape_words(footer=None, extra=()):
    words = [(50, 540, "Notes to the statements", 12), (50, 500, "Revenue", 10), (300, 500, "1,234", 10),
             *extra]
    # enough rows that only the first and the last three are edge rows
    words += [(50, 460 - 20 * i, f"Some line of the page {i}", 10) for i in range(10)]
    # and a margin of notes either side of the footer's place, so the footer is neither first nor last
    # whichever way the sheet is turned
    words += [(x, 300, "note", 10) for x in range(500, 800, 50)]
    words += [(x, 300, "note", 10) for x in range(220, 400, 40)]
    if footer is not None:
        words.append((400, 30, footer, 9))
    return words


@pytest.mark.parametrize("rotate", [90, 270])
def test_a_rotated_page_reads_its_footer_where_the_reader_sees_it(tmp_path, rotate):
    pages = [landscape_words(footer) for footer in ("30", "31", "32")]
    pdf = landscape_pdf(tmp_path / "turned.pdf", pages, rotate)
    assert [text.printed_page(pdf, p) for p in (1, 2, 3)] == [30, 31, 32]
    assert text.locate(pdf, 31) == [2]
    bare = landscape_pdf(tmp_path / "bare.pdf", [landscape_words()] * 3, rotate)
    assert [text.printed_numbers(bare, p) for p in (1, 2, 3)] == [(), (), ()]


@pytest.mark.parametrize("rotate", [90, 270])
def test_a_rotated_page_gives_the_same_rows_as_the_unrotated_page(tmp_path, rotate):
    words = landscape_words("31", extra=[(50, 480, "Costs", 10), (300, 480, "(900)", 10)])
    plain = landscape_pdf(tmp_path / "plain.pdf", [words])
    turned = landscape_pdf(tmp_path / "turned.pdf", [words], rotate)

    def shape(pdf):
        return [(row.text, [round(w.x0) for w in row.words], round(row.y0)) for row in text.rows(pdf, 1)]

    assert shape(turned) == shape(plain)
    assert [row.text for row in text.rows(turned, 1)][-1] == "31"


def test_a_lone_year_on_a_cover_is_not_a_page_number(tmp_path):
    pdf = pages_of(tmp_path, Page("2024", (), years=None, note=None), Page("Notes", (("Revenue", 1, 2),)))
    assert text.printed_numbers(pdf, 1) == ()
    assert text.locate(pdf, 2024) == []


def test_two_years_on_a_landscape_row_are_not_a_pair_of_pages(tmp_path):
    pdf = pages_of(tmp_path, Page("Notes", (("Revenue", 1, 2),), footer="2023", footer_right="2024"))
    assert text.printed_numbers(pdf, 1) == ()
    assert text.locate(pdf, 2023) == [] and text.locate(pdf, 2024) == []


def test_a_year_row_beside_a_real_footer_leaves_the_footer(tmp_path):
    pdf = pages_of(tmp_path, Page("2024", (("Revenue", 1, 2),), footer="17", years=None))
    assert text.printed_numbers(pdf, 1) == (17,)


def title_row_pages(tmp_path, first, second, *, gap=1):
    """Two pages, each with a row of text; the second has ``gap`` more rows above it (lower on the page)."""
    one = Page("Notes", (("Revenue", 1, 2), (first, None, None)), years=None)
    two = Page("Notes", (("Revenue", 1, 2),) + (("Other", 3, 4),) * gap + ((second, None, None),),
               years=None)
    return pages_of(tmp_path, one, two)


@pytest.mark.parametrize("first, second", [
    ("Total equity and liabilities 482", "Total equity and liabilities 391"),
    ("12 Trade and other receivables", "8 Trade and other receivables"),
    ("As at December 31, 2023", "As at December 31, 2022"),
    ("Consolidated Financial Statements 2022", "Consolidated Financial Statements 2021"),
])
def test_a_row_with_the_same_words_at_another_height_is_not_a_running_title(tmp_path, first, second):
    pdf = title_row_pages(tmp_path, first, second)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]


def test_a_running_title_at_the_same_height_on_both_pages_still_reads(tmp_path):
    one = Page("Notes", (("Revenue", 1, 2),), footer="12 Trade and other receivables")
    two = Page("Notes", (("Revenue", 1, 2),), footer="8 Trade and other receivables")
    pdf = pages_of(tmp_path, one, two)
    assert [text.printed_page(pdf, p) for p in (1, 2)] == [12, 8]


def test_words_drawn_twice_in_the_same_place_are_one_figure(tmp_path):
    # a fake bold: the same «354» printed twice a hair apart; the thousands separator is a space, so
    # «354 354» would read as 354354
    pdf = draw(tmp_path / "bold.pdf", [(50, 700, "Sales", 10), (200, 700, "354", 10),
                                       (200.3, 700, "354", 10)])
    assert figures(row_with(pdf, 1, "Sales")) == ["354"]


def test_two_overlapping_words_are_never_joined_into_one_number(tmp_path):
    # drawn right to left, so PyMuPDF keeps them two words that overlap by 6 pt
    pdf = draw(tmp_path / "over.pdf", [(50, 700, "Sales", 10), (205, 700, "354", 10), (200, 700, "91", 10)])
    assert figures(row_with(pdf, 1, "Sales")) == ["91", "354"]


@pytest.mark.parametrize("call", [text.printed_numbers, text.printed_page, text.locate])
def test_a_missing_file_is_an_unreadable_pdf_not_an_oserror(tmp_path, call):
    with pytest.raises(text.TextError) as raised:
        call(tmp_path / "missing.pdf", 1)
    assert raised.value.code == "pdf_unreadable"


def test_a_spread_with_only_one_half_read_is_not_trusted_alone(tmp_path):
    # the left half's foot is 148; the right half has two lone numbers among its first rows, so it is
    # ambiguous and so is the whole page: a half that reads next to one that does not is no answer (it
    # could be a table cell: a column that ends in «482» on a landscape page is not page 482)
    right = [(600, 560, "12", 9), (600, 540, "13", 9)]
    words = [(50, 540, "Notes to the statements", 12), *right, (50, 500, "Revenue", 10),
             (100, 30, "148", 9)]
    words += [(50, 460 - 20 * i, f"Some line of the page {i}", 10) for i in range(10)]
    pdf = landscape_pdf(tmp_path / "half.pdf", [words])
    assert text.printed_numbers(pdf, 1) == ()
    assert text.printed_page(pdf, 1) is None
    assert text.locate(pdf, 148) == []


# ---------------------------------------------------------------------------------------------------
# The edge of the rules: each of these tests fails when its rule is moved a notch


def twelve_rows(tmp_path, at, number="42"):
    """Twelve rows of text, one top to bottom; the ``at``-th (0-based) is the lone ``number``."""
    words = [(50, 800 - 20 * k, number if k == at else f"Some line of the page {k}", 10) for k in range(12)]
    return draw(tmp_path / f"row{at}.pdf", words)


@pytest.mark.parametrize("at, expected", [(2, 42), (3, None), (9, 42), (8, None)])
def test_only_the_first_and_the_last_three_rows_can_hold_the_page_number(tmp_path, at, expected):
    assert text.printed_page(twelve_rows(tmp_path, at), 1) == expected


def test_a_lone_number_of_five_digits_is_not_a_page_number(tmp_path):
    assert text.printed_numbers(twelve_rows(tmp_path, 11, "12345"), 1) == ()
    assert text.printed_numbers(twelve_rows(tmp_path, 11, "1234"), 1) == (1234,)


def test_two_other_pages_that_leave_different_numbers_make_the_page_unknown(tmp_path):
    first = Page("Notes", (("Revenue", 1, 2),), footer=f"10 {TITLE} 2022")
    second = Page("Notes", (("Revenue", 1, 2),), footer=f"{TITLE} 2022 11")
    third = Page("Notes", (("Revenue", 1, 2),), footer=f"{TITLE} 12")
    assert text.printed_page(pages_of(tmp_path, first, second), 1) == 10
    # the third page leaves 12 where the first has 10 and its year: two readings of the first page
    assert text.printed_page(pages_of(tmp_path, first, second, third), 1) is None


def test_a_running_title_in_another_case_is_the_same_title(tmp_path):
    first = Page("Notes", (("Revenue", 1, 2),), footer=f"10 {TITLE} 2022")
    second = Page("Notes", (("Revenue", 1, 2),), footer=f"{TITLE.upper()} 2022 11")
    pdf = pages_of(tmp_path, first, second)
    assert [text.printed_page(pdf, p) for p in (1, 2)] == [10, 11]


def test_a_spread_is_split_at_its_middle(tmp_path):
    # 148 sits at 45 % of the width (left half), 149 at 71 % (right): a split at a third would give
    # the right half both numbers
    words = [(50, 540, "Notes to the statements", 12), (380, 30, "148", 9), (600, 30, "149", 9)]
    words += [(50, 500 - 20 * i, f"Some line of the page {i}", 10) for i in range(10)]
    pdf = landscape_pdf(tmp_path / "split.pdf", [words])
    assert text.printed_numbers(pdf, 1) == (148, 149)


def test_a_spread_that_reads_as_a_pair_and_as_one_number_is_unknown(tmp_path):
    # the foot of the left half (148) is the fourth row from the bottom of the whole sheet, because the
    # right half has two more rows below it: the sheet reads 149, the halves 148 and 149; no answer
    words = [(50, 540, "Notes to the statements", 12), (100, 100, "148", 9), (600, 30, "149", 9),
             (600, 50, "right note", 9), (600, 70, "another note", 9)]
    words += [(50, 460 - 20 * i, f"Some line of the page {i}", 10) for i in range(10)]
    pdf = landscape_pdf(tmp_path / "both.pdf", [words])
    assert text.printed_numbers(pdf, 1) == ()


def test_a_negative_with_a_minus_sign_and_a_space_of_thousands_is_one_figure(tmp_path):
    fmt = NumberFormat(".", " ", "minus")
    pdf = pages_of(tmp_path, Page("Income", (("Costs", -91354, -93000),)), fmt=fmt)
    assert figures(row_with(pdf, 1, "Costs")) == ["-91 354", "-93 000"]


def test_a_row_of_the_same_words_with_many_integers_at_the_same_height_confirms_nothing(tmp_path):
    first = Page("Total of all items 17", (("Revenue", 1, 2),), years=None)
    second = Page("Total of all items 23 4 5 6", (("Revenue", 1, 2),), years=None)
    pdf = pages_of(tmp_path, first, second)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]


# ---------------------------------------------------------------------------------------------------
# Fix round 3: a table cell is not a page, sideways text is no candidate, a pair needs the margin


def region_table(tag, last, foot=None):
    """A landscape table: a label column, a figure column and a right column whose last cell is ``last``."""
    words = [(50, 560, f"Segment results {tag}", 12), (300, 535, "Revenue", 9), (650, 535, "Margin", 9)]
    for i in range(12):
        words += [(50, 510 - 16 * i, f"Region {tag} line number {i}", 10),
                  (300, 510 - 16 * i, f"{1234 + i * 111:,}", 10),
                  (650, 510 - 16 * i, "n/a" if i != 11 else str(last), 10)]
    if foot:
        words.append((300, 20, foot, 9))
    return words


@pytest.mark.parametrize("rotate", [0, 90, 270])
@pytest.mark.parametrize("foot", ["Group Annual Report", None])
def test_a_column_that_ends_in_a_number_is_not_the_page_number_of_a_landscape_page(tmp_path, rotate, foot):
    # the same label on both pages and only the last cell differs: a table row, not a running title
    pages = [region_table("north", 482, foot), region_table("north", 391, foot)]
    pdf = landscape_pdf(tmp_path / "table.pdf", pages, rotate)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]
    assert text.locate(pdf, 482) == [] and text.locate(pdf, 391) == []


def test_a_lone_footer_still_reads_beside_a_table_whose_last_cell_is_a_number(tmp_path):
    pages = [region_table("north", 482, "31"), region_table("north", 391, "32")]
    pdf = landscape_pdf(tmp_path / "table.pdf", pages)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(31,), (32,)]


def test_two_cells_in_one_row_of_a_landscape_table_are_not_a_pair_of_pages(tmp_path):
    def page(tag, a, b):
        words = [(50, 560, f"Key figures {tag}", 12)]
        for i in range(10):
            words += [(50, 520 - 16 * i, f"Indicator {tag} number {i}", 10), (600, 520 - 16 * i, "n/a", 10)]
        words += [(60, 330, str(a), 10), (650, 330, str(b), 10), (300, 20, "Group Annual Report", 9)]
        return words

    for rotate in (0, 90, 270):
        pdf = landscape_pdf(tmp_path / f"pair{rotate}.pdf", [page("north", 14, 15), page("south", 22, 23)],
                            rotate)
        assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]
        assert text.locate(pdf, 15) == []


def sideways_statement(n):
    """A landscape statement whose cells are lone numbers, with NO page number printed anywhere."""
    import random

    rnd = random.Random(n)
    words = [(50, 540, "Consolidated segment note", 12)]
    for i in range(14):
        words.append((50, 490 - 16 * i, f"Segment item {i + 1}", 10))
        words += [(x, 490 - 16 * i, str(rnd.randint(1, 999)), 10) for x in (600, 700, 800)]
    return words


def test_sideways_text_without_a_rotate_never_gives_a_page_number(tmp_path):
    pages = [sideways_statement(n) for n in (30, 31, 32)]
    pdf = landscape_pdf(tmp_path / "sideways.pdf", pages, 90, marked=False)
    assert [text.printed_numbers(pdf, p) for p in (1, 2, 3)] == [(), (), ()]
    # the same pages turned with /Rotate read upright: the cells are no page numbers there either
    pdf = landscape_pdf(tmp_path / "marked.pdf", pages, 90)
    assert [text.printed_numbers(pdf, p) for p in (1, 2, 3)] == [(), (), ()]


def test_a_running_title_row_may_differ_in_height_by_less_than_two_points(tmp_path):
    def pdf_with(delta):
        one = draw(tmp_path / f"one{delta}.pdf", [(50, 30, "Group Annual Report 2022 10", 9)])
        two = draw(tmp_path / f"two{delta}.pdf", [(50, 30 + delta, "Group Annual Report 2022 11", 9)])
        return pages_of_files(tmp_path, one, two, name=f"joined{delta}.pdf")

    near, far = pdf_with(1.9), pdf_with(2.1)
    assert [text.printed_numbers(near, p) for p in (1, 2)] == [(10,), (11,)]
    assert [text.printed_numbers(far, p) for p in (1, 2)] == [(), ()]


def pages_of_files(tmp_path, *parts, name="joined.pdf"):
    """The first page of each of the PDFs ``parts``, in one PDF."""
    import pymupdf

    out = pymupdf.open()
    for part in parts:
        with pymupdf.open(part) as doc:
            out.insert_pdf(doc)
    path = tmp_path / name
    out.save(path)
    out.close()
    return path


@pytest.mark.parametrize("number, expected",
                         [("1899", (1899,)), ("1900", ()), ("2100", ()), ("2101", (2101,))])
def test_the_years_1900_to_2100_are_never_page_numbers(tmp_path, number, expected):
    assert text.printed_numbers(twelve_rows(tmp_path, 11, number), 1) == expected


def test_a_pair_in_reverse_order_is_not_a_pair(tmp_path):
    pdf = pages_of(tmp_path, Page("Notes", (("Revenue", 1, 2),), footer="149", footer_right="148"))
    assert text.printed_numbers(pdf, 1) == ()


def test_a_spread_whose_halves_print_the_same_number_gives_that_number(tmp_path):
    words = [(50, 540, "Notes to the statements", 12), (100, 30, "17", 9), (600, 45, "17", 9)]
    words += [(50, 500 - 20 * i, f"Some line of the page {i}", 10) for i in range(10)]
    pdf = landscape_pdf(tmp_path / "same.pdf", [words])
    assert text.printed_numbers(pdf, 1) == (17,)


def test_two_overlapping_words_overlapping_by_two_points_are_not_joined(tmp_path):
    pdf = draw(tmp_path / "two.pdf", [(50, 700, "Sales", 10), (209.12, 700, "354", 10), (200, 700, "91", 10)])
    assert figures(row_with(pdf, 1, "Sales")) == ["91", "354"]


def test_the_printed_numbers_of_all_pages_come_from_one_open_of_the_file(tmp_path, monkeypatch):
    import pymupdf

    pdf = pages_of(tmp_path, *running_title_pages(1, 6))
    real, calls = pymupdf.open, []

    def spy(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(pymupdf, "open", spy)
    read, worked = [], text._page_numbers

    def count(*args):
        read.append(args)
        return worked(*args)

    monkeypatch.setattr(text, "_page_numbers", count)
    assert [text.printed_page(pdf, p) for p in range(1, 7)] == [1, 2, 3, 4, 5, 6]
    assert len(calls) == 1
    assert text.locate(pdf, 3) == [3] and text.printed_numbers(pdf, 2) == (2,)
    assert len(calls) == 1  # the second call opens nothing
    assert len(read) == 6  # and each page is worked out once, not once per call


def test_a_title_row_in_the_margin_of_one_page_and_mid_page_on_the_other_confirms_nothing(tmp_path):
    # the same words at the same distance from the top, on a sheet of 842 pt and on one of 2000 pt: the
    # row is in the bottom margin of the first and in the middle of the second, whichever page asks
    path = tmp_path / "sizes.pdf"
    c = canvas.Canvas(str(path), pagesize=(595, 842))
    c.setFont("Helvetica", 9)
    c.drawString(50, 30, "Group Annual Report 2022 10")
    c.showPage()
    c.setPageSize((595, 2000))
    c.setFont("Helvetica", 9)
    c.drawString(50, 2000 - (842 - 30), "Group Annual Report 2022 11")
    c.showPage()
    c.save()
    assert [text.printed_numbers(path, p) for p in (1, 2)] == [(), ()]


# ---------------------------------------------------------------------------------------------------
# Fix round 4: an image before the text must not shift which line a word's direction is read from


def without_rotate(path):
    """``path`` with the ``/Rotate`` key taken out of every page (reportlab always writes one)."""
    import pymupdf

    out = path.with_name(f"bare-{path.name}")
    with pymupdf.open(path) as doc:
        for page in doc:
            doc.xref_set_key(page.xref, "Rotate", "null")
        doc.save(out)
    return out


@pytest.mark.parametrize("bare", [False, True])
def test_sideways_text_after_a_logo_never_gives_a_page_number(tmp_path, bare):
    # a sideways «37» is the first text after the logo and the top row of the sheet: with the logo the
    # numbering of the text blocks moves by one, and the word must not borrow the next line's direction
    pages = [[(820, 300, "37", 10), *sideways_statement(n)] for n in (30, 31)]
    pdf = landscape_pdf(tmp_path / "logo.pdf", pages, 90, marked=False, logo=True)
    if bare:
        pdf = without_rotate(pdf)
    import pymupdf

    with pymupdf.open(pdf) as doc:
        assert doc[0].rotation == 0 and doc[0].get_images()
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]
    assert not any(w.upright for w in text._words(pdf, 1))
    assert text.locate(pdf, 37) == []


@pytest.mark.parametrize("rotate", [0, 90, 270])
def test_an_upright_page_with_a_logo_still_reads_its_footer(tmp_path, rotate):
    pages = [landscape_words(footer) for footer in ("30", "31", "32")]
    pdf = landscape_pdf(tmp_path / "logo.pdf", pages, rotate, logo=True)
    assert [text.printed_page(pdf, p) for p in (1, 2, 3)] == [30, 31, 32]
    assert all(w.upright for w in text._words(pdf, 2))


class FakePage:
    """What ``text._shown`` asks of a PyMuPDF page: its words, its lines and its rotation."""

    def __init__(self, words, blocks):
        import pymupdf

        self.rotation_matrix = pymupdf.Identity
        self._words, self._blocks = words, blocks

    def get_text(self, kind, **_):
        return self._words if kind == "words" else {"blocks": self._blocks}


def fake_line(bbox, direction=(1.0, 0.0)):
    return {"bbox": bbox, "dir": direction}


WORD_37 = (100.0, 700.0, 112.0, 710.0, "37", 0, 0, 0)


def test_a_word_upright_in_its_own_line_is_upright():
    page = FakePage([WORD_37], [{"number": 0, "lines": [fake_line((90.0, 699.0, 200.0, 711.0))]}])
    assert [w.upright for w in text._shown(page)] == [True]


def test_a_word_whose_line_is_missing_is_not_upright():
    # no block 0 among the lines: the direction is unknown, and unknown is never upright
    page = FakePage([WORD_37], [{"number": 1, "lines": [fake_line((90.0, 699.0, 200.0, 711.0))]}])
    assert [w.upright for w in text._shown(page)] == [False]


def test_a_word_outside_the_box_of_its_line_is_not_upright():
    # the key finds a horizontal line, but somewhere else on the page: it is another word's line
    page = FakePage([WORD_37], [{"number": 0, "lines": [fake_line((90.0, 300.0, 200.0, 311.0))]}])
    assert [w.upright for w in text._shown(page)] == [False]


@pytest.mark.parametrize("bbox, upright", [((100.9, 699.1, 111.1, 710.9), True),
                                           ((101.5, 700.0, 112.0, 710.0), False)])
def test_a_word_may_stick_out_of_its_line_by_less_than_the_tolerance(bbox, upright):
    page = FakePage([WORD_37], [{"number": 0, "lines": [fake_line(bbox)]}])
    assert [w.upright for w in text._shown(page)] == [upright]


def test_a_file_rewritten_in_place_with_the_same_size_and_mtime_is_read_again(tmp_path):
    """The page cache is keyed by the file's identity and change time, not only size and mtime."""
    import os

    def page(value):
        return [Page("Consolidated income statement", (("Revenue", Decimal(value), Decimal(1100)),))]

    first = make_pdf(tmp_path / "first.pdf", page(1200)).read_bytes()
    other = make_pdf(tmp_path / "other.pdf", page(1201)).read_bytes()
    size = max(len(first), len(other))  # the same size (a PDF reader ignores what follows %%EOF)
    first, other = first.ljust(size, b"\n"), other.ljust(size, b"\n")
    path = tmp_path / "r.pdf"
    path.write_bytes(first)
    before = path.stat()
    assert "1,200" in [w.text for row in text.rows(path, 1) for w in row.words]
    with open(path, "r+b") as handle:  # in place: the same inode
        handle.write(other)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_mtime_ns == before.st_mtime_ns and path.stat().st_size == before.st_size
    assert "1,201" in [w.text for row in text.rows(path, 1) for w in row.words]


@pytest.mark.parametrize("how", ["in_place", "replaced"])
def test_the_printed_numbers_of_a_file_rewritten_with_the_same_size_and_mtime_are_read_again(tmp_path, how):
    """The page-number caches (``_index``, ``_numbers``) are keyed as the page cache is: the file's inode
    and change time too (final review, A8)."""
    import os

    def pages(number):
        return [Page("Annual report", (), years=None, note="Contents.", footer="1"),
                Page("Consolidated income statement", (("Revenue", Decimal(1200), Decimal(1100)),),
                     footer=str(number))]

    first = make_pdf(tmp_path / "first.pdf", pages(7)).read_bytes()
    other = make_pdf(tmp_path / "other.pdf", pages(8)).read_bytes()
    size = max(len(first), len(other))
    first, other = first.ljust(size, b"\n"), other.ljust(size, b"\n")
    path = tmp_path / "r.pdf"
    path.write_bytes(first)
    before = path.stat()
    assert text.printed_numbers(path, 2) == (7,)
    if how == "in_place":
        with open(path, "r+b") as handle:
            handle.write(other)
    else:
        (tmp_path / "new.pdf").write_bytes(other)
        os.replace(tmp_path / "new.pdf", path)
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_mtime_ns == before.st_mtime_ns and path.stat().st_size == before.st_size
    assert text.printed_numbers(path, 2) == (8,)


# ---- a prospectus numbers its financial statements F-1, F-2, ... -----------------------------------------

RUNNING_F = "CONFIDENTIAL © Acme 2023 – All rights reserved"


def test_a_lone_f_number_in_the_footer_is_the_printed_page(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer="F-12"))
    assert text.printed_numbers(pdf, 1) == ("F-12",)
    assert text.locate(pdf, "F-12") == [1]


def test_a_running_footer_ending_in_an_f_number_gives_that_number(tmp_path):
    one = Page("Income statement", (("Revenue", 1, 2),), footer=f"{RUNNING_F} F-1")
    two = Page("Balance sheet", (("Cash", 1, 2),), footer=f"{RUNNING_F} F-2")
    pdf = pages_of(tmp_path, one, two)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [("F-1",), ("F-2",)]


def test_an_f_number_is_never_the_plain_page_of_the_same_digits(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer="F-12"))
    assert 12 not in text.printed_numbers(pdf, 1)
    assert text.locate(pdf, 12) == []


def test_a_plain_page_is_never_found_as_an_f_page(tmp_path):
    pdf = pages_of(tmp_path, Page("Income statement", (("Revenue", 1, 2),), footer="12"))
    assert text.printed_numbers(pdf, 1) == (12,)
    assert text.locate(pdf, "F-12") == []


def test_a_main_page_12_and_a_financial_page_f_12_are_told_apart(tmp_path):
    one = Page("Risk factors", (("Revenue", 1, 2),), footer="12")
    two = Page("Income statement", (("Revenue", 1, 2),), footer="F-12")
    pdf = pages_of(tmp_path, one, two)
    assert text.locate(pdf, 12) == [1] and text.locate(pdf, "F-12") == [2]


def test_the_hyphen_of_an_f_number_may_be_any_hyphen_and_reads_the_same():
    for hyphen in "-\u2010\u2011\u2012\u2013\u2212":
        assert text.page_label(f"F{hyphen}3") == "F-3"
    assert text.page_label("12") == 12
    for bad in ("f", "F-", "F3", "G-3", "F-3a", "F-12345", "-3", "F--3", "f-12", "F-0", "F-00"):
        assert text.page_label(bad) is None


def test_a_row_that_only_mentions_an_f_number_is_not_a_page_number(tmp_path):
    pdf = pages_of(tmp_path, Page("Notes", (("Revenue", 1, 2),),
                                  footer="See the statements on page F-12 of this document"))
    assert text.printed_numbers(pdf, 1) == ()


def test_an_f_number_and_a_plain_number_on_the_halves_of_a_spread_are_no_page(tmp_path):
    pdf = pages_of(tmp_path, Page("Notes", (("Revenue", 1, 2),), footer="F-3", footer_right="9"))
    assert text.printed_page(pdf, 1) is None


def test_an_f_number_and_a_plain_number_on_one_upright_page_leave_it_ambiguous(tmp_path):
    # a plain «9» in the top rows and «F-3» at the foot of a portrait page: neither is the page's number,
    # so a citation of page 9 can never pass on this F-page, and F-3 is not found either
    pdf = draw(tmp_path / "mixed.pdf", [(290, 800, "9", 10), (50, 600, "Revenue 1,234 1,100", 10),
                                        (280, 40, "F-3", 10)])
    assert text.printed_numbers(pdf, 1) == ()
    assert text.locate(pdf, 9) == [] and text.locate(pdf, "F-3") == []


@pytest.mark.parametrize("one, two", [
    ("F- 12", "F- 13"), ("F - 1", "F - 2"), ("F \u2013 12", "F \u2013 13"), ("F 12", "F 13")])
def test_an_f_split_from_its_number_in_a_running_footer_is_never_a_plain_page(tmp_path, one, two):
    first = Page("Income statement", (("Revenue", 1, 2),), footer=f"{RUNNING_F} {one}")
    second = Page("Balance sheet", (("Cash", 1, 2),), footer=f"{RUNNING_F} {two}")
    pdf = pages_of(tmp_path, first, second)
    assert [text.printed_numbers(pdf, p) for p in (1, 2)] == [(), ()]
    assert text.locate(pdf, 12) == [] and text.locate(pdf, 1) == []


def test_a_rejected_split_f_row_poisons_the_page_instead_of_vanishing(tmp_path):
    # the footer «... F- 12» is an F-page the text layer split: it is refused, but it must not hand the
    # page to the stray «9» at the top, which a citation of page 9 would then verify
    first = Page("9", (("Revenue", 1, 2),), footer=f"{RUNNING_F} F- 12", years=None)
    second = Page("Balance sheet", (("Cash", 1, 2),), footer=f"{RUNNING_F} F- 13", years=None)
    pdf = pages_of(tmp_path, first, second)
    assert text.printed_numbers(pdf, 1) == ()
    assert text.locate(pdf, 9) == [] and text.locate(pdf, 12) == []
