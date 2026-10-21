import pytest

pytest.importorskip("weasyprint")
pytest.importorskip("pymupdf")

from weasy_probe import read, render, split_tables, summary, summary_fits, table  # noqa: E402


def test_the_break_inside_avoid_rule_is_what_keeps_a_straddling_table_whole():
    # 29 filler lines put the start of a 25-row table near the bottom of page 1
    body = "".join(f"<p>Filler {i}</p>" for i in range(29)) + table("straddler", 25)
    control = read(render(body, keep_tables_whole=False))
    assert split_tables(control) == ["straddler"]  # without the rule the table DOES split
    page_map = read(render(body))
    assert split_tables(page_map) == []
    assert page_map.anchors[("T", "straddler", "start")] == 2 and page_map.pages == 2


def test_a_table_taller_than_a_page_is_reported_as_split_not_hidden():
    page_map = read(render(table("huge", 120)))
    assert split_tables(page_map) == ["huge"]  # the checker must catch what CSS cannot fix


def test_a_wide_table_gets_a_landscape_page_of_its_own():
    page_map = read(render("<p>portrait text</p>" + table("ten_years", 6, cols=10, wide=True)))
    assert page_map.anchors[("T", "ten_years", "start")] in page_map.landscape_pages
    assert 1 not in page_map.landscape_pages


def test_summary_of_one_and_two_pages_fits_and_three_pages_does_not():
    report = table("first_table", 5)
    one = read(render(summary(15) + report))
    two = read(render(summary(40) + report))
    three = read(render(summary(80) + report))
    assert summary_fits(one) and one.anchors[("T", "first_table", "start")] == 2
    assert summary_fits(two) and two.anchors[("T", "first_table", "start")] == 3
    assert not summary_fits(three)


def test_fonts_are_embedded_and_two_renders_give_the_same_page_map():
    body = summary(20) + table("t", 10)
    first, second = read(render(body)), read(render(body))
    assert first.fonts_all_embedded
    assert first == second


def test_a_pdf_with_non_embedded_fonts_is_reported_as_such():
    import io

    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.setFont("Helvetica", 12)  # one of the 14 standard fonts: referenced, never embedded
    pdf.drawString(72, 720, "no embedded font here")
    pdf.save()
    assert not read(buffer.getvalue()).fonts_all_embedded
