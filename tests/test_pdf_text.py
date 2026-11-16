"""The text layer of a PDF: rows, figures split by a space of thousands, the printed page, the PNG."""

import io
from decimal import Decimal

import pytest
from pdf_support import (
    ACME_PDF_PAGES,
    EN,
    NBSP,
    SPACE,
    TITLE,
    TRAP_KINDS,
    Page,
    acme_candidates,
    acme_pages,
    make_pdf,
    running_title_pages,
    spread_pages,
    trap_pdf,
)
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from valor.pdf import fetch, printed, text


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
    for cand in doc["candidates"][:6]:
        assert any(cand["printed"] in row.text or cand["printed"].split(" ")[0] in row.text
                   for row in text.rows(pdf, cand["page"]))
