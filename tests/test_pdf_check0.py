"""Checks 0b and 0: the figure comes from consolidated statements and is in the text layer."""

import dataclasses
import json

import pytest
from pdf_support import (
    EN,
    SPACE,
    TRAP_KINDS,
    Page,
    _draw_text,
    _Item,
    acme_candidates,
    acme_pages,
    make_pdf,
    trap_pdf,
)
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from valor.pdf import checks
from valor.pdf.candidates import load


def loaded(tmp_path, doc):
    path = tmp_path / "cand.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    got = load(path)
    return got.report, got.candidates


def build(tmp_path, pages, fmt=EN, year=2024, **overrides):
    pdf = make_pdf(tmp_path / "r.pdf", pages, fmt)
    header, candidates = loaded(tmp_path, acme_candidates(pdf, year, fmt, **overrides))
    return pdf, header, candidates


def pick(candidates, label, column="current", statement=None):
    return next(c for c in candidates
                if c.label == label and c.column == column and statement in (None, c.statement))


def retitled(pages, index, title):
    out = list(pages)
    out[index] = dataclasses.replace(out[index], title=title)
    return out


# ---------------------------------------------------------------------------- check 0b


def test_a_page_titled_consolidated_passes_0b(tmp_path):
    pdf, header, cands = build(tmp_path, acme_pages(2024))
    verdict = checks.consolidated(pdf, header, pick(cands, "Revenue"))
    assert (verdict.ok, verdict.check, verdict.why) == (True, "0b", None)


def test_a_page_of_the_parent_statements_is_not_consolidated(tmp_path):
    pages = retitled(acme_pages(2024), 1, "Statutory / parent company balance sheet (EUR million)")
    pdf, header, cands = build(tmp_path, pages)
    verdict = checks.consolidated(pdf, header, pick(cands, "Revenue"))
    assert (verdict.ok, verdict.check, verdict.why) == (False, "0b", "not_consolidated")


def _notes(*titles):
    cover = Page("Acme annual report", (), years=None, note="Annual report.")
    return [cover] + [Page(t, (("Revenue", 1200, 1150),), years=(2024, 2023)) for t in titles]


def test_a_deep_notes_page_inherits_the_heading_of_its_statement(tmp_path):
    pages = _notes("Consolidated income statement", "Note 4 Segments", "Note 5 Revenue by region")
    pdf, header, cands = build(tmp_path, pages)
    deep = dataclasses.replace(pick(cands, "Revenue"), page=4)
    verdict = checks.consolidated(pdf, header, deep)
    assert verdict.ok, verdict
    assert verdict.detail["inherited_from"] == 2


def test_a_statement_with_no_marker_at_all_fails_0b(tmp_path):
    pages = _notes("Income statement (EUR million)", "Note 4 Segments")
    pdf, header, cands = build(tmp_path, pages)
    base = pick(cands, "Revenue")
    assert not checks.consolidated(pdf, header, base).ok
    deep = dataclasses.replace(base, page=3)
    verdict = checks.consolidated(pdf, header, deep)
    assert (verdict.ok, verdict.why) == (False, "not_consolidated")


def test_a_parent_marker_between_the_statement_and_the_cited_page_fails(tmp_path):
    pages = _notes("Consolidated income statement", "Notes to the parent company accounts", "Note 9 Leases")
    pdf, header, cands = build(tmp_path, pages)
    deep = dataclasses.replace(pick(cands, "Revenue"), page=4)
    verdict = checks.consolidated(pdf, header, deep)
    assert (verdict.ok, verdict.why) == (False, "not_consolidated")


def test_only_the_heading_of_a_page_counts_for_a_marker(tmp_path):
    filler = tuple((f"Line {i}", i, i) for i in range(1, 15))
    pages = _notes("Consolidated income statement")
    pages.append(Page("Note 3 Leases", filler + (("Parent company guarantees", 1, 2),),
                      years=(2024, 2023)))
    pdf, header, cands = build(tmp_path, pages)
    deep = dataclasses.replace(pick(cands, "Revenue"), page=3)
    assert checks.consolidated(pdf, header, deep).ok


@pytest.mark.parametrize("language, title, ok", [
    ("es", "Balance CONSOLIDADO (millones)", True),
    ("fr", "Bilan consolidé (en millions)", True),
    ("de", "Konzernbilanz (in Mio.)", True),
    ("it", "Stato patrimoniale consolidato", True),
    ("es", "Balance individual de la sociedad dominante", False),
    ("fr", "Bilan de la société mère", False),
    ("de", "Einzelabschluss der Muttergesellschaft", False),
    ("it", "Bilancio separato della capogruppo", False),
])
def test_each_language_has_its_marker(tmp_path, language, title, ok):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title), language=language)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).ok is ok


# ---------------------------------------------------------------------------- check 0


def lookup(tmp_path, pages, column="current", fmt=EN, **changes):
    pdf, header, cands = build(tmp_path, pages, fmt)
    cand = dataclasses.replace(pick(cands, "Revenue", column), **changes)
    return checks.text_lookup(pdf, header, cand)


def test_the_value_on_the_row_and_in_the_column_passes(tmp_path):
    for column in ("current", "comparative"):
        verdict = lookup(tmp_path, acme_pages(2024), column=column)
        assert (verdict.ok, verdict.check, verdict.why) == (True, "0", None), verdict
    assert "Revenue" in verdict.detail["row"]


def test_a_value_on_the_page_but_in_another_row_fails_text_lookup(tmp_path):
    # Cost of sales prints (720) in its own row; cited on the Revenue row it is on the page, not on the row
    verdict = lookup(tmp_path, acme_pages(2024), printed="(720)")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_not_in_row")


def test_a_value_in_the_comparative_column_cited_as_current_fails(tmp_path):
    verdict = lookup(tmp_path, acme_pages(2024), printed="1,150")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_in_other_column")
    verdict = lookup(tmp_path, acme_pages(2024), column="comparative", year=2023, printed="1,200")
    assert verdict.why == "text_lookup:value_in_other_column"


def test_two_lines_swapped_within_one_subtotal_are_caught_by_the_row_rule(tmp_path):
    pages = acme_pages(2024)
    rows = list(pages[1].rows)
    rows[1], rows[2] = (rows[1][0], *rows[2][1:]), (rows[2][0], *rows[1][1:])  # costs and opex swap values
    pages[1] = dataclasses.replace(pages[1], rows=tuple(rows))
    # 720 still prints on the page (now on the Operating expenses row), so only the row rule can refuse it
    pdf, header, cands = build(tmp_path, pages)
    cost = pick(cands, "Cost of sales")
    assert cost.printed == "(720)"
    verdict = checks.text_lookup(pdf, header, cost)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_not_in_row")


def test_a_wrapped_label_takes_its_figures_from_the_second_row(tmp_path):
    rows = (("Net cash from operating", None, None), ("activities", 60, 55))
    pages = [Page("Consolidated cash flow statement", rows, years=(2024, 2023))]
    label = "Net cash from operating activities"
    pdf = make_pdf(tmp_path / "w.pdf", pages)
    doc = acme_candidates(pdf, 2024)
    header, cands = loaded(tmp_path, doc)
    wrapped = dataclasses.replace(pick(cands, "Net cash from operating activities"), label=label, page=1)
    assert checks.text_lookup(pdf, header, wrapped).ok
    # a first row with figures of its own is a line of its own, not half a label
    rows = (("Net cash from operating", 1, 2), ("activities", 60, 55))
    pdf = make_pdf(tmp_path / "w2.pdf", [Page("Consolidated cash flow statement", rows, years=(2024, 2023))])
    verdict = checks.text_lookup(pdf, header, wrapped)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_not_on_page")


def test_a_scanned_page_cannot_pass_the_text_lookup(tmp_path):
    pages = acme_pages(2024)
    pages[1] = dataclasses.replace(pages[1], text_layer=False)
    verdict = lookup(tmp_path, pages)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:no_text_layer")


def test_a_label_not_on_the_page_fails_with_its_reason(tmp_path):
    verdict = lookup(tmp_path, acme_pages(2024), label="Goodwill")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_not_on_page")


def test_1234_and_1_234_are_not_the_same_printed_value(tmp_path):
    rows = (("Revenue", "1.234", "1.100"),)
    pages = [Page("Consolidated income statement", rows, years=(2024, 2023))]
    pdf = make_pdf(tmp_path / "d.pdf", pages)
    header, cands = loaded(tmp_path, acme_candidates(pdf, 2024))
    base = dataclasses.replace(pick(cands, "Revenue"), page=1)
    assert checks.text_lookup(pdf, header, dataclasses.replace(base, printed="1.234")).ok
    verdict = checks.text_lookup(pdf, header, dataclasses.replace(base, printed="1,234"))
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_not_in_row")


def test_a_header_without_the_years_leaves_the_column_unknown(tmp_path):
    pages = acme_pages(2024)
    pages[1] = dataclasses.replace(pages[1], years=None)
    verdict = lookup(tmp_path, pages)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown")


def _single_row(tmp_path, cell_current, cell_comparative, fmt=SPACE, **changes):
    rows = (("Revenue", cell_current, cell_comparative),)
    pdf = make_pdf(tmp_path / "s.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))], fmt)
    header, cands = loaded(tmp_path, acme_candidates(pdf, 2024, fmt))
    cand = dataclasses.replace(pick(cands, "Revenue"), page=1, **changes)
    return checks.text_lookup(pdf, header, cand)


def test_a_figure_printed_with_a_space_of_thousands_is_found(tmp_path):
    verdict = _single_row(tmp_path, 91354, 93000, printed="91 354")
    assert verdict.ok, verdict


def test_a_figure_printed_with_a_non_breaking_space_in_parentheses_is_found(tmp_path):
    verdict = _single_row(tmp_path, "(91 354)", "(93 000)", printed="(91 354)")
    assert verdict.ok, verdict
    verdict = _single_row(tmp_path, "(91 354)", "(93 000)", printed="(91 354)")
    assert verdict.ok, verdict


def test_a_figure_of_the_next_column_is_not_taken_for_one_split_by_a_space(tmp_path):
    verdict = _single_row(tmp_path, 123, 456, printed="123 456")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_not_in_row")


def test_a_january_close_with_dated_column_headings_is_located(tmp_path):
    pages = acme_pages(2024)
    pages[1] = dataclasses.replace(pages[1], years=("31/01/2025", "31/01/2024"))
    overrides = dict(period_start="2024-02-01", period_end="2025-01-31",
                     comparative={"period_start": "2023-02-01", "period_end": "2024-01-31"})
    pdf, header, cands = build(tmp_path, pages, **overrides)
    assert checks.text_lookup(pdf, header, pick(cands, "Revenue")).ok
    swapped = checks.text_lookup(pdf, header, dataclasses.replace(pick(cands, "Revenue"), printed="1,150"))
    assert swapped.why == "text_lookup:value_in_other_column"


@pytest.mark.parametrize("kind", TRAP_KINDS)
def test_each_seeded_trap_is_refused_for_the_reason_it_seeds(tmp_path, kind):
    trap = trap_pdf(tmp_path / f"{kind}.pdf", kind)
    doc = acme_candidates(trap.pdf, 2024)
    doc["report"], doc["candidates"] = trap.header, trap.candidates
    header, cands = loaded(tmp_path, doc)
    whys = {checks.text_lookup(trap.pdf, header, c).why for c in cands}
    if trap.expected_why is None:
        assert whys == {None}
    else:
        assert f"text_lookup:{trap.expected_why}" in whys


# ---------------------------------------------------------------------------- fix round 1

NOTE = "Amounts in EUR million unless otherwise stated. The notes form part of these statements."
INTERIM = dict(kind="interim", months=6, period_start="2025-01-01", period_end="2025-06-30",
               comparative={"period_start": "2024-01-01", "period_end": "2024-06-30"})


def render(tmp_path, items):
    path = tmp_path / "drawn.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    _draw_text(c, items, invisible=False)
    c.showPage()
    c.save()
    return path


def drawn(tmp_path, title, heads, xs, rows, size=10):
    """A page drawn item by item: ``heads`` over the columns at ``xs``, ``rows`` of (label, cells)."""
    items = [_Item(50, 800, title, 12, "l", True), _Item(50, 752, NOTE, 8, "l")]
    items += [_Item(x, 770, h, size, "r", True) for h, x in zip(heads, xs, strict=True)]
    for n, (label, cells) in enumerate(rows):
        y = 725 - 16 * n
        items.append(_Item(50, y, label, 10, "l"))
        items += [_Item(x, y, c, size, "r") for c, x in zip(cells, xs, strict=True)]
    return render(tmp_path, items)


def on_drawn(tmp_path, pdf, label, printed_text, column="current", statement="income", fiscal=2024,
             **report):
    header, cands = loaded(tmp_path, acme_candidates(pdf, fiscal, **report))
    base = dataclasses.replace(pick(cands, "Revenue", column), label=label, printed=printed_text,
                               statement=statement, page=1)
    return checks.text_lookup(pdf, header, base)


QUARTERS = [("Revenue", ["600", "560", "1,150", "1,080"]),
            ("Cost of sales", ["(360)", "(336)", "(690)", "(648)"])]


@pytest.mark.parametrize("heads", [["Q2 2025", "Q2 2024", "H1 2025", "H1 2024"],
                                   ["H1 2025", "H1 2024", "Q2 2025", "Q2 2024"]])
def test_a_quarter_beside_a_half_year_leaves_the_column_unknown(tmp_path, heads):
    pdf = drawn(tmp_path, "Consolidated income statement", heads, (300, 370, 450, 530), QUARTERS)
    cells = QUARTERS[0][1] if heads[0] == "Q2 2025" else QUARTERS[0][1][2:] + QUARTERS[0][1][:2]
    for cell in cells:
        verdict = on_drawn(tmp_path, pdf, "Revenue", cell, fiscal=2025, **INTERIM)
        assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), cell


def test_two_columns_of_one_year_leave_the_column_unknown(tmp_path):
    pdf = drawn(tmp_path, "Consolidated income statement", ["Q2 2025", "H1 2025"], (430, 530),
                [("Revenue", ["600", "1,150"])])
    verdict = on_drawn(tmp_path, pdf, "Revenue", "600", fiscal=2025, **INTERIM)
    assert verdict.why == "text_lookup:column_unknown"


def test_a_balance_with_three_dates_leaves_the_column_unknown(tmp_path):
    pdf = drawn(tmp_path, "Consolidated balance sheet", ["30 June 2025", "30 June 2024", "31 December 2024"],
                (330, 430, 530), [("Cash and cash equivalents", ["210", "190", "205"])])
    for cell, column in (("190", "comparative"), ("205", "comparative"), ("210", "current")):
        verdict = on_drawn(tmp_path, pdf, "Cash and cash equivalents", cell, column=column,
                           statement="balance", fiscal=2025,
                           balance_comparative_end="2024-12-31", **INTERIM)
        assert verdict.why == "text_lookup:column_unknown", cell


def test_a_three_year_table_of_a_january_close_leaves_the_column_unknown(tmp_path):
    heads = ["31/01/2025", "31/01/2024", "2023"]
    pdf = drawn(tmp_path, "Consolidated income statement", heads, (330, 430, 530),
                [("Revenue", ["1,200", "1,150", "1,100"])])
    ov = dict(period_start="2024-02-01", period_end="2025-01-31",
              comparative={"period_start": "2023-02-01", "period_end": "2024-01-31"})
    verdict = on_drawn(tmp_path, pdf, "Revenue", "1,150", column="comparative", **ov)
    assert verdict.why == "text_lookup:column_unknown"


@pytest.mark.parametrize("row, label, cited", [
    ((("Revenue from related parties", 30, 20), ("Other income", 5, 4)), "Revenue", "30"),
    ((("Trade payables and other current liabilities", 100, 90),), "Trade payables", "100"),
    ((("Cash flow hedges reserve", 12, 10),), "Cash", "12"),
])
def test_a_label_that_is_only_the_start_of_a_row_label_is_not_on_the_page(tmp_path, row, label, cited):
    pdf = make_pdf(tmp_path / "p.pdf", [Page("Consolidated income statement", row, years=(2024, 2023))])
    verdict = on_drawn(tmp_path, pdf, label, cited)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_not_on_page")


def test_a_note_reference_after_the_label_is_not_part_of_it(tmp_path):
    rows = (("Revenue 5", 1200, 1150), ("Trade payables (note 12)", 100, 90))
    pdf = make_pdf(tmp_path / "n.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))])
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok
    assert on_drawn(tmp_path, pdf, "Trade payables", "100").ok


@pytest.mark.parametrize("language, title", [
    ("en", "Non-consolidated balance sheet (EUR million)"),
    ("en", "Non consolidated income statement"),
    ("en", "Parent company (not consolidated) income statement"),
    ("en", "Unconsolidated balance sheet"),
    ("es", "Balance no consolidado"),
    ("fr", "Bilan non consolidé"),
    ("de", "Bilanz nicht konsolidiert"),
    ("it", "Stato patrimoniale non consolidato"),
    ("en", "Company balance sheet"),
    ("en", "Company statement of financial position of Acme Group plc"),
    ("en", "Company statement of cash flows"),
    ("en", "Company financial statements"),
    ("en", "Company income statement"),
])
def test_a_negation_or_a_company_only_title_is_not_consolidated(tmp_path, language, title):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title), language=language)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


def test_a_company_name_with_group_on_a_company_balance_sheet_is_not_consolidated(tmp_path):
    pages = acme_pages(2024)
    pages[1] = dataclasses.replace(pages[1], title="Company balance sheet", note="Acme Group plc")
    pdf, header, cands = build(tmp_path, pages)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


def test_group_undertakings_in_a_note_is_no_consolidated_marker(tmp_path):
    pages = _notes("Income statement", "Note 4 Investments in Group undertakings")
    pdf, header, cands = build(tmp_path, pages)
    deep = dataclasses.replace(pick(cands, "Revenue"), page=3)
    assert checks.consolidated(pdf, header, deep).why == "not_consolidated"


@pytest.mark.parametrize("title", ["Group income statement", "Group balance sheet (EUR million)",
                                   "Group statement of cash flows", "Group financial statements"])
def test_a_group_statement_phrase_is_a_consolidated_marker(tmp_path, title):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title))
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).ok


def test_the_group_alone_is_no_consolidated_marker(tmp_path):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, "Acme Group plc income statement"))
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


BORROWINGS = (("Borrowings", 300, 280), ("Other liabilities", 20, 10), ("Borrowings", 120, 100))


def test_a_label_on_two_rows_with_different_figures_is_ambiguous(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", [Page("Consolidated balance sheet", BORROWINGS, years=(2024, 2023))])
    for cited in ("300", "120"):
        verdict = on_drawn(tmp_path, pdf, "Borrowings", cited, statement="balance")
        assert (verdict.ok, verdict.why) == (False, "text_lookup:label_ambiguous"), cited


def test_a_label_on_two_rows_with_the_same_figure_passes(tmp_path):
    rows = (("Other", 15, 14), ("Total current assets", 400, 380), ("Other", 15, 50))
    pdf = make_pdf(tmp_path / "o.pdf", [Page("Consolidated balance sheet", rows, years=(2024, 2023))])
    assert on_drawn(tmp_path, pdf, "Other", "15", statement="balance").ok


def test_a_figure_between_two_close_columns_belongs_to_the_nearer(tmp_path):
    pdf = drawn(tmp_path, "Consolidated income statement", ["2024", "2023"], (430, 452),
                [("Revenue", ["12", "34"])], size=7)
    assert on_drawn(tmp_path, pdf, "Revenue", "12").ok
    verdict = on_drawn(tmp_path, pdf, "Revenue", "34")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_in_other_column")
    verdict = on_drawn(tmp_path, pdf, "Revenue", "12", column="comparative")
    assert verdict.why == "text_lookup:value_in_other_column"


def _scanned_walk(tmp_path, cited_scanned):
    rows = (("Revenue", 1200, 1150),)
    pages = [Page("Acme annual report", (), years=None, note="Annual report."),
             Page("Consolidated income statement", rows, years=(2024, 2023)),
             Page("Note 3 Leases", rows, years=(2024, 2023), text_layer=not cited_scanned),
             Page("Note 4 Segments", rows, years=(2024, 2023))]
    return build(tmp_path, pages)


def test_a_scanned_page_between_the_statement_and_the_cited_page_stops_inheritance(tmp_path):
    pdf, header, cands = _scanned_walk(tmp_path, True)
    verdict = checks.consolidated(pdf, header, dataclasses.replace(pick(cands, "Revenue"), page=4))
    assert (verdict.ok, verdict.why) == (False, "no_text_layer")


def test_a_scanned_cited_page_has_no_consolidated_lookup(tmp_path):
    pdf, header, cands = _scanned_walk(tmp_path, True)
    verdict = checks.consolidated(pdf, header, dataclasses.replace(pick(cands, "Revenue"), page=3))
    assert (verdict.ok, verdict.why) == (False, "no_text_layer")


def test_a_page_out_of_range_is_a_failing_verdict_not_an_exception(tmp_path):
    pdf, header, cands = build(tmp_path, acme_pages(2024))
    far = dataclasses.replace(pick(cands, "Revenue"), page=99)
    assert (checks.consolidated(pdf, header, far).ok, checks.consolidated(pdf, header, far).why) == (
        False, "page_out_of_range")
    verdict = checks.text_lookup(pdf, header, far)
    assert (verdict.ok, verdict.check, verdict.why) == (False, "0", "page_out_of_range")


# ---------------------------------------------------------------------------- fix round 2


@pytest.mark.parametrize("row_label, cited", [
    ("Trade receivables 3 months overdue", "Trade receivables"),
    ("Revenue 2025 forecast", "Revenue"),
    ("Cash and cash equivalents 1 January 2024", "Cash and cash equivalents"),
])
def test_a_number_inside_a_row_label_does_not_cut_it_short(tmp_path, row_label, cited):
    pdf = make_pdf(tmp_path / "l.pdf", [Page("Consolidated notes", ((row_label, 100, 90),),
                                             years=(2024, 2023))])
    verdict = on_drawn(tmp_path, pdf, cited, "100")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_not_on_page")
    if not row_label[-1].isdigit():  # a label ending in a number reads as a figure: a known limit
        assert on_drawn(tmp_path, pdf, row_label, "100").ok


def test_a_note_column_before_the_figures_is_not_part_of_the_label(tmp_path):
    rows = (("Revenue 3", 1200, 1150),)
    pdf = make_pdf(tmp_path / "r.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))])
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


COMPANY_TITLES = [
    "Company balance sheet", "Company statement of financial position",
    "Notes to the Company financial statements", "Company income statement",
    "Statement of financial position of the Company", "Balance sheet of the Company",
    "Income statement of the company", "Statement of cash flows of the company",
]


@pytest.mark.parametrize("title", COMPANY_TITLES)
def test_a_company_title_between_the_statement_and_a_deep_note_stops_the_inheritance(tmp_path, title):
    pages = _notes("Consolidated income statement", title, "Note 3 Investments in subsidiaries")
    pdf, header, cands = build(tmp_path, pages)
    deep = dataclasses.replace(pick(cands, "Revenue"), page=4)
    verdict = checks.consolidated(pdf, header, deep)
    assert (verdict.ok, verdict.why) == (False, "not_consolidated")


@pytest.mark.parametrize("title, note", [
    ("Statement of financial position of the Company", "Group financial statements"),
    ("Balance sheet of the Company", "Acme Group plc"),
])
def test_a_title_of_the_company_beats_a_group_word_on_the_page(tmp_path, title, note):
    pages = acme_pages(2024)
    pages[1] = dataclasses.replace(pages[1], title=title, note=note)
    pdf, header, cands = build(tmp_path, pages)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


@pytest.mark.parametrize("language, title", [
    ("fr", "Bilan non-consolidé"), ("es", "Balance no-consolidado"), ("de", "Bilanz nicht-konsolidiert"),
    ("en", "Not-consolidated balance sheet"), ("en", "Non\u2014consolidated balance sheet"),
    ("en", "Non\u2013consolidated balance sheet"), ("en", "NON-CONSOLIDATED BALANCE SHEET"),
])
def test_a_hyphen_or_a_dash_inside_a_negation_is_a_space(tmp_path, language, title):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title), language=language)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


@pytest.mark.parametrize("language, title", [
    ("es", "Balance del Grupo Acme"), ("fr", "Bilan du groupe Acme"), ("it", "Bilancio del gruppo Acme"),
])
def test_a_bare_group_in_any_language_is_no_consolidated_marker(tmp_path, language, title):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title), language=language)
    verdict = checks.consolidated(pdf, header, pick(cands, "Revenue"))
    assert (verdict.ok, verdict.why, verdict.detail["marker"]) == (False, "not_consolidated", None)


def test_a_heading_repeating_one_year_gives_no_column_even_with_a_good_heading_above(tmp_path):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True)]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2023"))]
    items += [_Item(x, 745, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2024"))]
    items += [_Item(50, 725, "Revenue", 10, "l"), _Item(430, 725, "1,200", 10, "r"),
              _Item(530, 725, "1,150", 10, "r"), _Item(50, 600, NOTE, 8, "l")]
    verdict = on_drawn(tmp_path, render(tmp_path, items), "Revenue", "1,200")
    assert verdict.why == "text_lookup:column_unknown"


def test_one_word_holding_both_years_gives_no_column(tmp_path):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True),
             _Item(430, 770, "2024/2023", 10, "r", True),
             _Item(50, 725, "Revenue", 10, "l"), _Item(430, 725, "1,200", 10, "r"),
             _Item(530, 725, "1,150", 10, "r"), _Item(50, 600, NOTE, 8, "l")]
    verdict = on_drawn(tmp_path, render(tmp_path, items), "Revenue", "1,200")
    assert verdict.why == "text_lookup:column_unknown"


def test_a_third_year_that_is_not_the_reports_still_makes_the_heading_ambiguous(tmp_path):
    pdf = drawn(tmp_path, "Consolidated income statement", ["2024", "2023", "2022"], (400, 422, 444),
                [("Revenue", ["12", "11", "10"])], size=7)
    for cell, column in (("10", "comparative"), ("11", "comparative"), ("12", "current")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cell, column=column)
        assert verdict.why == "text_lookup:column_unknown", cell


def _with_note_column(tmp_path, at, cell="3"):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True), _Item(50, 752, NOTE, 8, "l")]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2023"))]
    items += [_Item(50, 725, "Revenue", 10, "l"), _Item(at, 725, cell, 10, "r"),
              _Item(430, 725, "1,200", 10, "r"), _Item(530, 725, "1,150", 10, "r")]
    return render(tmp_path, items)


def test_a_note_reference_a_hundred_points_left_is_not_in_the_column(tmp_path):
    verdict = on_drawn(tmp_path, _with_note_column(tmp_path, 330), "Revenue", "3")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_in_other_column")


def test_a_figure_a_little_left_of_the_edge_is_still_in_the_column(tmp_path):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True), _Item(50, 752, NOTE, 8, "l")]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2023"))]
    items += [_Item(50, 725, "Revenue", 10, "l"), _Item(410, 725, "12", 10, "r")]
    assert on_drawn(tmp_path, render(tmp_path, items), "Revenue", "12").ok


@pytest.mark.parametrize("filler, why", [(23, None), (24, "text_lookup:column_unknown")])
def test_the_year_heading_is_looked_for_25_rows_up(tmp_path, filler, why):
    rows = tuple((f"Line {i}", i, i) for i in range(1, filler + 1)) + (("Revenue", 1200, 1150),)
    pdf = make_pdf(tmp_path / "f.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))])
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").why == why


def test_a_figure_halfway_between_two_columns_belongs_to_neither(tmp_path):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True), _Item(50, 752, NOTE, 8, "l")]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "2024"), (470, "2023"))]
    items += [_Item(50, 725, "Revenue", 10, "l"), _Item(450, 725, "12", 10, "r")]
    pdf = render(tmp_path, items)
    for column in ("current", "comparative"):
        verdict = on_drawn(tmp_path, pdf, "Revenue", "12", column=column)
        assert verdict.why == "text_lookup:value_in_other_column", column


def test_a_repeated_label_under_a_heading_of_unreadable_columns_is_ambiguous(tmp_path):
    ov = dict(period_start="2024-02-01", period_end="2025-01-31",
              comparative={"period_start": "2023-02-01", "period_end": "2024-01-31"})
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True), _Item(50, 752, NOTE, 8, "l")]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "31/01/2025"), (530, "31/01/2024"))]
    items += [_Item(50, 725, "Revenue", 10, "l"), _Item(430, 725, "1,200", 10, "r"),
              _Item(530, 725, "1,150", 10, "r")]
    items += [_Item(x, 600, h, 10, "r", True) for x, h in ((330, "31/01/2025"), (430, "31/01/2024"),
                                                          (530, "31/01/2023"))]
    items += [_Item(50, 584, "Revenue", 10, "l")]
    items += [_Item(x, 584, c, 10, "r") for x, c in ((330, "700"), (430, "650"), (530, "600"))]
    pdf = render(tmp_path, items)
    for cited in ("1,200", "700"):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, **ov)
        assert verdict.why == "text_lookup:label_ambiguous", cited
