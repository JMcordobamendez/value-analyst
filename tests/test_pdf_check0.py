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
    unicode_font,
)
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from valor.pdf import checks
from valor.pdf.candidates import StatementPages, load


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


# ---------------------------------------------------------------- the pages of a statement (Task 18a)


def spanned(tmp_path, **starts):
    """Acme's header with the statements starting on the PDF pages ``starts`` gives, and a candidate."""
    _, header, cands = build(tmp_path, acme_pages(2024))
    pages = {name: StatementPages(page, page) for name, page in starts.items()}
    return dataclasses.replace(header, statements=pages), cands[0]


# income 10-11, balance 12-13, cash flow 14-15, notes from 16 to the end of the report
LAYOUT = dict(income=10, balance=12, cash_flow=14, notes=16)


@pytest.mark.parametrize("statement, page, ok", [
    ("income", 10, True), ("income", 11, True), ("income", 12, False), ("income", 9, False),
    ("balance", 12, True), ("balance", 13, True), ("balance", 11, False), ("balance", 14, False),
    ("cash_flow", 15, True), ("cash_flow", 16, False),
    ("notes", 16, True), ("notes", 240, True), ("notes", 15, False), ("notes", 10, False),
])
def test_a_candidate_is_on_the_pages_of_its_statement_from_its_start_to_the_next_start(
        tmp_path, statement, page, ok):
    header, cand = spanned(tmp_path, **LAYOUT)
    verdict = checks.statement_pages(header, dataclasses.replace(cand, statement=statement, page=page))
    assert verdict.ok is ok, verdict
    assert verdict.why == (None if ok else "outside_statement")
    last = {"income": 11, "balance": 13, "cash_flow": 15, "notes": None}[statement]
    assert (verdict.detail["first"], verdict.detail["last"]) == (LAYOUT[statement], last)


def test_the_pages_of_a_statement_follow_the_pdf_pages_not_the_order_of_the_names(tmp_path):
    # the balance sheet printed first; two statements on one page share it, and neither bounds the other
    header, cand = spanned(tmp_path, balance=5, income=7, cash_flow=7)
    assert checks.statement_pages(header, dataclasses.replace(cand, statement="balance", page=6)).ok
    assert not checks.statement_pages(header, dataclasses.replace(cand, statement="income", page=6)).ok
    for statement in ("income", "cash_flow"):
        verdict = checks.statement_pages(header, dataclasses.replace(cand, statement=statement, page=7))
        assert verdict.ok and verdict.detail["last"] is None  # the last statement runs to the end
    refused = checks.statement_pages(header, dataclasses.replace(cand, statement="balance", page=7))
    assert refused.why == "outside_statement" and "5 to 6" in refused.detail["reason"]


# the statement a candidate names is proven by its page only on the page where that statement alone starts,
# with a later statement starting after it (Task 18a, fix round 2)
@pytest.mark.parametrize("name, starts, statement, page, proven", [
    ("a closed span: the balance sheet's own page", LAYOUT, "balance", 12, True),
    ("a closed span: the income statement's own page", LAYOUT, "income", 10, True),
    ("a spread: income and balance start on one page", dict(income=2, balance=2, cash_flow=3, notes=4),
     "income", 2, False),
    ("the same spread, declared balance", dict(income=2, balance=2, cash_flow=3, notes=4), "balance", 2,
     False),
    ("an undeclared changes-in-equity page after the balance sheet", dict(income=2, balance=3, cash_flow=5,
                                                                         notes=7), "balance", 4, False),
    ("an undeclared changes-in-equity page after the cash flow", dict(income=2, balance=3, cash_flow=5,
                                                                     notes=7), "cash_flow", 6, False),
    ("the cash flow's own page, before it", dict(income=2, balance=3, cash_flow=5, notes=7), "cash_flow", 5,
     True),
    ("no notes declared: a note page counts as the cash flow's", dict(income=2, balance=3, cash_flow=5),
     "cash_flow", 40, False),
    ("no notes declared: the cash flow's own page runs open", dict(income=2, balance=3, cash_flow=5),
     "cash_flow", 5, False),
    ("the notes run open to the end", LAYOUT, "notes", 16, False),
])
def test_only_the_page_where_a_statement_alone_starts_with_a_next_start_proves_the_statement(
        tmp_path, name, starts, statement, page, proven):
    header, cand = spanned(tmp_path, **starts)
    verdict = checks.statement_proven(header, dataclasses.replace(cand, statement=statement, page=page))
    assert verdict.ok is proven, (name, verdict)
    assert verdict.why == (None if proven else "statement_unproven"), name
    if not proven:
        assert verdict.detail["reason"], name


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
    """A page drawn item by item: ``heads`` over the columns at ``xs``, ``rows`` of (label, cells). The
    note is at the foot: a line of prose under the heading that runs into a column ends the walk up."""
    items = [_Item(50, 800, title, 12, "l", True), _Item(50, 100, NOTE, 8, "l")]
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
    # «2024» is a year of the current period and of the comparative one: with three columns, each of the
    # two cited columns has two headings that could be it, so neither is read
    for cell, column in (("1,150", "comparative"), ("1,200", "current")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cell, column=column, **ov)
        assert verdict.why == "text_lookup:column_unknown", cell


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


@pytest.mark.parametrize("cell, column, why", [
    ("12", "current", None), ("11", "comparative", None),
    # the oldest column is away from both: 22 pt right of the comparative heading, but on its own
    ("10", "comparative", "text_lookup:value_in_other_column"),
    ("10", "current", "text_lookup:value_in_other_column"),
    ("11", "current", "text_lookup:value_in_other_column"),
    ("12", "comparative", "text_lookup:value_in_other_column"),
])
def test_a_third_year_that_is_not_the_reports_is_a_column_away_from_both(tmp_path, cell, column, why):
    pdf = drawn(tmp_path, "Consolidated income statement", ["2024", "2023", "2022"], (400, 422, 444),
                [("Revenue", ["12", "11", "10"])], size=7)
    verdict = on_drawn(tmp_path, pdf, "Revenue", cell, column=column)
    assert (verdict.ok, verdict.why) == (why is None, why)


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


@pytest.mark.parametrize("filler", [23, 24, 40])
def test_the_year_heading_is_looked_for_anywhere_above_on_the_page(tmp_path, filler):
    # a full statement page puts its heading 26 to 47 rows above its last lines (Inditex, Nestle)
    rows = tuple((f"Line {i}", i, i) for i in range(1, filler + 1)) + (("Revenue", 1200, 1150),)
    pdf = make_pdf(tmp_path / "f.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))])
    verdict = on_drawn(tmp_path, pdf, "Revenue", "1,200")
    assert (verdict.ok, verdict.why) == (True, None), verdict
    assert on_drawn(tmp_path, pdf, "Revenue", "1,150").why == "text_lookup:value_in_other_column"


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


# ---------------------------------------------------------------------------- Task Y1: real layouts


def placed(tmp_path, heads, rows, title="Consolidated income statement", font=None):
    """A page with ``heads`` as (x, text) right-aligned over the columns and ``rows`` of
    (label, ((x, text), ...)), each cell right-aligned at its own x and drawn in ``font``. The note sits
    above the heading: a line under it that crosses a column would end the walk up."""
    items = [_Item(50, 800, title, 12, "l", True), _Item(50, 785, NOTE, 8, "l")]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in heads]
    for n, (label, cells) in enumerate(rows):
        y = 725 - 16 * n
        items.append(_Item(50, y, label, 10, "l"))
        # a cell is (x, text), right-aligned at x, or (x, text, align), or (x, text, align, "bold")
        items += [_Item(x, y, c, 10, (*more, "r")[0], "bold" in more, font=font) for x, c, *more in cells]
    return render(tmp_path, items)


FILLER = tuple((f"Line {i}", i, i) for i in range(1, 31))


@pytest.mark.parametrize("cited", ["1,200", "700"])
def test_a_second_table_lower_on_the_page_with_the_same_label_makes_it_ambiguous(tmp_path, cited):
    # H's twin: with no heading of its own, the second table is read under the first one's, and the label
    # then has two rows with two figures in the cited column; neither may pass as the other's, so both are
    # refused as ambiguous (the way out is the reader naming the section, not a guess)
    rows = (("Revenue", 1200, 1150),) + FILLER + (("Revenue", 700, 650),)
    pdf = make_pdf(tmp_path / "t.pdf", [Page("Consolidated income statement", rows, years=(2024, 2023))])
    verdict = on_drawn(tmp_path, pdf, "Revenue", cited)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_ambiguous")


@pytest.mark.parametrize("years", [("2019", "2018"), ("2019 2018", "2017")])
def test_a_table_headed_by_other_years_is_not_read_under_the_report_heading_above(tmp_path, years):
    # the rows under a heading of other years belong to that table: the walk up ends there, it never
    # reaches the report's own heading above and reads a 2019 figure as the 2024 one
    rows = (("Other income", 30, 20), ("Earlier years", *years), ("Revenue", 900, 850))
    pdf = make_pdf(tmp_path / "o.pdf", [Page("Consolidated notes", rows, years=(2024, 2023))])
    for cited, column in (("900", "current"), ("850", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), cited
    assert on_drawn(tmp_path, pdf, "Other income", "30").ok


def test_a_heading_repeating_a_year_far_above_still_ends_the_walk(tmp_path):
    items = [_Item(50, 800, "Consolidated income statement", 12, "l", True)]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2023"))]
    items += [_Item(x, 745, h, 10, "r", True) for x, h in ((430, "2024"), (530, "2024"))]
    items += [_Item(50, 725 - 16 * n, f"Line {n}", 10, "l") for n in range(1, 31)]
    items += [_Item(50, 205, "Revenue", 10, "l"), _Item(430, 205, "1,200", 10, "r"),
              _Item(530, 205, "1,150", 10, "r"), _Item(50, 100, NOTE, 8, "l")]
    verdict = on_drawn(tmp_path, render(tmp_path, items), "Revenue", "1,200")
    assert verdict.why == "text_lookup:column_unknown"


DIAGEO_HEADS = ((482, "30 June 2026"), (532, "30 June 2025"), (582, "30 June 2024"))
JUNE = dict(period_start="2025-07-01", period_end="2026-06-30",
            comparative={"period_start": "2024-07-01", "period_end": "2025-06-30"})


@pytest.mark.parametrize("cell, column, why", [
    ("9,100", "current", None), ("9,500", "comparative", None),
    ("9,800", "comparative", "text_lookup:value_in_other_column"),
    ("9,800", "current", "text_lookup:value_in_other_column"),
    ("9,100", "comparative", "text_lookup:value_in_other_column"),
    ("9,500", "current", "text_lookup:value_in_other_column"),
])
def test_three_year_columns_read_the_latest_two_and_keep_the_oldest_away(tmp_path, cell, column, why):
    # Diageo prints three years: the latest is the current column, the next the comparative
    rows = (("Net sales", ((432, "2"), (482, "9,100"), (532, "9,500"), (582, "9,800"))),)
    pdf = placed(tmp_path, DIAGEO_HEADS, rows)
    verdict = on_drawn(tmp_path, pdf, "Net sales", cell, column=column, fiscal=2026, **JUNE)
    assert (verdict.ok, verdict.why) == (why is None, why), verdict


@pytest.mark.parametrize("cell, column, why", [
    ("9,100", "current", None), ("9,500", "comparative", None),
    ("9,800", "comparative", "text_lookup:value_in_other_column"),
    ("9,800", "current", "text_lookup:value_in_other_column"),
])
def test_the_latest_year_is_the_current_column_wherever_it_is_printed(tmp_path, cell, column, why):
    heads = ((482, "30 June 2024"), (532, "30 June 2025"), (582, "30 June 2026"))  # oldest first
    rows = (("Net sales", ((482, "9,800"), (532, "9,500"), (582, "9,100"))),)
    verdict = on_drawn(tmp_path, placed(tmp_path, heads, rows), "Net sales", cell, column=column,
                       fiscal=2026, **JUNE)
    assert (verdict.ok, verdict.why) == (why is None, why), verdict


@pytest.mark.parametrize("at, column, why", [
    (463, "current", None), (563, "comparative", None),  # 33 pt right: a subtotal's sub-column (Diageo)
    (464, "current", None),  # 34 pt
    (470, "current", "text_lookup:value_in_other_column"),  # 40 pt right is no longer the column
    (400, "current", "text_lookup:value_in_other_column"),  # 30 pt left is not either
])
def test_a_subtotal_ending_right_of_its_heading_is_in_the_column(tmp_path, at, column, why):
    other = 530 if column == "current" else 430
    rows = (("Gross profit", ((at, "1,234"), (other, "999"))),)
    pdf = placed(tmp_path, ((430, "2024"), (530, "2023")), rows)
    verdict = on_drawn(tmp_path, pdf, "Gross profit", "1,234", column=column)
    assert (verdict.ok, verdict.why) == (why is None, why), verdict


def test_a_figure_36_pt_right_but_nearer_the_next_heading_is_in_that_column(tmp_path):
    # B's twin: the wider right side never beats the nearest heading (36 pt from one, 22 from the other)
    rows = (("Gross profit", ((466, "1,234"),)),)
    pdf = placed(tmp_path, ((430, "2024"), (488, "2023")), rows)
    verdict = on_drawn(tmp_path, pdf, "Gross profit", "1,234")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_in_other_column")
    assert on_drawn(tmp_path, pdf, "Gross profit", "1,234", column="comparative").ok


def test_a_note_reference_with_a_slash_is_not_part_of_the_label(tmp_path):
    rows = (("Cash and cash equivalents 12/16", 5556, 4816), ("Trade and other receivables 7/12", 11, 10))
    pdf = make_pdf(tmp_path / "s.pdf", [Page("Consolidated balance sheet", rows, years=(2024, 2023))])
    assert on_drawn(tmp_path, pdf, "Cash and cash equivalents", "5,556", statement="balance").ok
    assert on_drawn(tmp_path, pdf, "Trade and other receivables", "11", statement="balance").ok


@pytest.mark.parametrize("cited, ok", [
    ("Lease liabilities IFRS 16", True),  # the note reference goes, the standard's number stays
    ("Lease liabilities IFRS", False),
    ("Lease liabilities", False),
])
def test_a_label_whose_last_word_is_a_number_keeps_it_when_its_note_reference_goes(tmp_path, cited, ok):
    # F's twin: only the trailing group of note numbers is stripped, «16» of «IFRS 16» is the label's
    rows = (("Lease liabilities IFRS 16 12/16", 120, 100),)
    pdf = make_pdf(tmp_path / "i.pdf", [Page("Consolidated balance sheet", rows, years=(2024, 2023))])
    verdict = on_drawn(tmp_path, pdf, cited, "120", statement="balance")
    assert (verdict.ok, verdict.why) == (ok, None if ok else "text_lookup:label_not_on_page")


def test_a_non_breaking_hyphen_is_a_nil_dash_after_the_label(tmp_path):
    # Inditex 2018 prints its nil cells as U+2011
    rows = (("Payments relating to acquisitions of treasury shares", ((430, "\u2011"), (530, "(12)"))),)
    pdf = placed(tmp_path, ((430, "2024"), (530, "2023")), rows, font=unicode_font())
    verdict = on_drawn(tmp_path, pdf, "Payments relating to acquisitions of treasury shares", "(12)",
                       column="comparative", statement="cash_flow")
    assert verdict.ok, verdict


def test_a_non_breaking_hyphen_before_digits_is_not_a_nil_dash(tmp_path):
    # U+2011's twin: a dash is a whole cell (printed.py's rule), so U+2011 before digits is no nil dash;
    # the row is not one of «Other items» with a nil, and it is refused rather than read
    rows = (("Other items", ((430, "\u201112"), (530, "(10)"))),)
    pdf = placed(tmp_path, ((430, "2024"), (530, "2023")), rows, font=unicode_font())
    verdict = on_drawn(tmp_path, pdf, "Other items", "(10)", column="comparative")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_not_on_page")


# ---------------------------------------------------------------------------- Task Y1, fix round 1

TWO = ((430, "2024"), (530, "2023"))
REVENUE = ("Revenue", ((430, "1,200"), (530, "1,150")))
# a second table under the report's heading, with headings of its own that are no years of the report
OWN_HEADINGS = {
    "carrying amount | fair value": (("Bonds at amortised cost", ()),
                                     ("", ((430, "Carrying"), (530, "Fair"))),
                                     ("", ((430, "amount"), (530, "value")))),
    "group | company": (("", ((430, "Group"), (530, "Company"))),),
    "a year alone": (("", ((430, "2019"),)),),
}


@pytest.mark.parametrize("filler", [0, 30])  # 0: inside the 25 rows of the base code, which let it through
@pytest.mark.parametrize("table", list(OWN_HEADINGS))
def test_a_table_with_headings_of_its_own_is_not_read_under_the_years_above(tmp_path, table, filler):
    # the walk up ends at a row with no figure and a word in a column: a text heading of the table
    # below; the bonds' fair value is no 2023 figure, the company's is no group figure
    lines = tuple((f"Line {i}", ((430, str(i)), (530, str(i)))) for i in range(filler))
    rows = (REVENUE, *lines, *OWN_HEADINGS[table], ("Senior bonds", ((430, "500"), (530, "520"))))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    for cited, column in (("500", "current"), ("520", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Senior bonds", cited, column=column)
        assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), (cited, verdict)
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


QUIET = {  # rows between a heading and its figures that head no table (Diageo, Inditex)
    "units": ("", ((430, "$ million"), (530, "$ million"))),
    "dashes": ("", ((430, "-"), (530, "-"))),
    "percentages": ("Gross margin", ((430, "56.7%"), (530, "56.3%"))),
}


@pytest.mark.parametrize("between", list(QUIET))
def test_a_row_of_units_dashes_percentages_or_prose_does_not_end_the_walk(tmp_path, between):
    pdf = placed(tmp_path, TWO, (QUIET[between], REVENUE), title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


@pytest.mark.parametrize("cited", ["800", "19,643"])
def test_two_figures_of_one_row_in_the_cited_column_make_it_ambiguous(tmp_path, cited):
    # a line item 20 pt left of the heading and a subtotal 34 pt right of it (Diageo's sub-columns): both
    # are in the window of 2024, and the check cannot tell which is the reader's line
    rows = (("Net sales", ((410, "800"), (464, "19,643"), (560, "20,245"))),)
    pdf = placed(tmp_path, ((430, "2024"), (560, "2023")), rows)
    verdict = on_drawn(tmp_path, pdf, "Net sales", cited)
    assert (verdict.ok, verdict.why) == (False, "text_lookup:label_ambiguous"), verdict
    assert on_drawn(tmp_path, pdf, "Net sales", "20,245", column="comparative").ok


@pytest.mark.parametrize("away", ["%", "Change"])
def test_a_column_headed_by_a_word_right_of_the_comparative_is_a_column_away(tmp_path, away):
    # «5» ends 32 pt right of 2023 and 18 left of «%»: it is the change, never the comparative (a dash)
    rows = (("Other income", ((430, "12"), (530, "-"), (562, "5"))),)
    pdf = placed(tmp_path, (*TWO, (580, away)), rows)
    verdict = on_drawn(tmp_path, pdf, "Other income", "5", column="comparative")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:value_in_other_column"), verdict
    assert on_drawn(tmp_path, pdf, "Other income", "12").ok


def test_the_date_words_of_a_heading_are_no_column_of_their_own(tmp_path):
    # the minor fix's twin: «31 December» belongs to its year; a figure 20 pt left of the year, a few
    # points right of «December», is still the year's
    rows = (("Revenue", ((410, "1,200"), (510, "1,150"))),)
    pdf = placed(tmp_path, ((430, "31 December 2024"), (530, "31 December 2023")), rows)
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


def test_a_word_of_the_heading_row_left_of_the_figures_is_no_column_away(tmp_path):
    # only the figures zone holds columns away: «Notes» ends 30 pt left of 2024, its column is the notes'
    rows = (("Revenue", ((360, "5"), (410, "1,200"), (530, "1,150"))),)
    pdf = placed(tmp_path, ((400, "Notes"), *TWO), rows)
    verdict = on_drawn(tmp_path, pdf, "Revenue", "1,200")
    assert verdict.ok, verdict


def test_a_heading_whose_latest_year_is_after_the_report_gives_no_column(tmp_path):
    # «2025 | 2024 | 2023» on a 2024 report: its latest year is no year of the report, so its latest two
    # are not the current and comparative columns; the third year counts even when no column takes it
    rows = (("Revenue", ((330, "1,300"), (430, "1,200"), (530, "1,150"))),)
    pdf = placed(tmp_path, ((330, "2025"), *TWO), rows)
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), (cited, verdict)


# ---------------------------------------------------------------------------- Task Y1, fix round 2
# the walk up goes on only through plain data rows: every group of words a space apart is a figure, a dash,
# a percentage or a unit, or runs on past the columns (prose of the next text column); anything else is a
# table's own heading (round 4 reads the whole figures band, not the two column windows)


def _under_a_second_heading(tmp_path, cells):
    rows = (REVENUE, ("", cells), ("Financial assets", ((430, "40"), (530, "75"))))
    return placed(tmp_path, TWO, rows, title="Consolidated notes")


def _refused_both(tmp_path, pdf, label="Financial assets", cells=(("40", "current"), ("75", "comparative"))):
    for cited, column in cells:
        verdict = on_drawn(tmp_path, pdf, label, cited, column=column)
        assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), (cited, verdict)


@pytest.mark.parametrize("left, right", [
    ("Level 1", "Level 2"),  # the fair-value hierarchy
    ("Stage 1", "Stage 2"),  # IFRS 9 stages
    ("Within 1 year", "1-5 years"),  # maturities
    ("Note 12", "Note 13"),
])
def test_a_heading_that_carries_a_number_ends_the_walk(tmp_path, left, right):
    pdf = _under_a_second_heading(tmp_path, ((430, left), (530, right)))
    _refused_both(tmp_path, pdf)
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


@pytest.mark.parametrize("left, right", [
    ("EUR m", "USD m"), ("€m", "$m"), ("USD", "EUR"), ("Euros", "Dollars"), ("thousand", "million"),
])
def test_units_that_differ_between_the_columns_end_the_walk(tmp_path, left, right):
    # a table per currency or per scale is not the statement's: its figures are no 2024 and 2023 ones
    pdf = _under_a_second_heading(tmp_path, ((430, left), (530, right)))
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("shift", [30, 36])
@pytest.mark.parametrize("left, right, align", [("Bank", "Group", "r"), ("Group", "Company", "c")])
def test_a_heading_that_starts_right_of_the_edge_ends_the_walk(tmp_path, left, right, align, shift):
    # the second table's columns sit right of the first one's; centred headings sit over their figures
    at = (430 + shift - 12, 530 + shift - 12) if align == "c" else (430 + shift, 530 + shift)
    rows = (REVENUE, ("", ((at[0], left, align), (at[1], right, align))),
            ("Loans", ((430 + shift, "40"), (530 + shift, "75"))))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf, "Loans")


def test_a_lone_year_right_of_the_edge_ends_the_walk(tmp_path):
    rows = (REVENUE, ("", ((460, "2019"),)), ("Dividends", ((460, "40"),)))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf, "Dividends", (("40", "current"),))


@pytest.mark.parametrize("cells", [
    ((430, "$ million"), (530, "million")),  # Diageo p2: the symbol over one column only
    ((430, "€m"), (530, "m")),
])
def test_a_unit_shared_by_both_columns_does_not_end_the_walk(tmp_path, cells):
    pdf = placed(tmp_path, TWO, (("", cells), REVENUE), title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


INDITEX_P9 = ((244, "2024"), (292, "2023"))  # Inditex 2024 p9: a table in the left text column
PROSE = "the currencies with which the Group operates"  # the right text column, from x=305 to the margin


@pytest.mark.parametrize("between", [
    ("", ((305, PROSE, "l"),)),  # a row of prose alone
    ("Finance income", ((244, "442"), (292, "380"), (305, PROSE, "l"))),  # prose beside a data row
])
def test_prose_of_the_next_text_column_does_not_end_the_walk(tmp_path, between):
    # the prose starts 13 pt right of the comparative heading, inside its window, and runs on to the margin
    rows = (between, ("Revenue", ((244, "1,200"), (292, "1,150"))))
    pdf = placed(tmp_path, INDITEX_P9, rows, title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


def test_a_short_line_of_prose_ending_by_a_column_ends_the_walk(tmp_path):
    # the twin: a group that ends within PROSE_PAST_PT of the edge may be a centred heading; refused
    rows = (("", ((305, "the Group", "l"),)), ("Revenue", ((244, "1,200"), (292, "1,150"))))
    pdf = placed(tmp_path, INDITEX_P9, rows, title="Consolidated notes")
    verdict = on_drawn(tmp_path, pdf, "Revenue", "1,150", column="comparative")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), verdict



# ---------------------------------------------------------------------------- Task Y1, fix round 3
# a heading spanning several columns is no prose (prose starts right of both headings), and close columns
# cannot share a change of currency or scale


def test_a_line_from_the_label_column_across_both_columns_ends_the_walk(tmp_path):
    # the INDITEX_P9 twin: a line that starts in the label column and crosses both windows is no prose of
    # the next text column, however far it runs
    line = "This heading includes the costs incurred in the year as well as the changes in the prices"
    rows = (("", ((50, line, "l"),)), ("Revenue", ((244, "1,200"), (292, "1,150"))))
    pdf = placed(tmp_path, INDITEX_P9, rows, title="Consolidated notes")
    verdict = on_drawn(tmp_path, pdf, "Revenue", "1,150", column="comparative")
    assert (verdict.ok, verdict.why) == (False, "text_lookup:column_unknown"), verdict


STATEMENT_330 = ((330, "2024"), (430, "2023"))
FOUR_COLUMNS = ("Lease liabilities", ((330, "40"), (430, "75"), (500, "90"), (560, "120")))


@pytest.mark.parametrize("heading", ["Maturity analysis of financial liabilities",
                                     "Contractual undiscounted cash flows", "Carrying amount and fair value"])
@pytest.mark.parametrize("units", [False, True])
def test_a_heading_spanning_the_columns_of_a_second_table_ends_the_walk(tmp_path, heading, units):
    # centred over a table of four columns, it starts over the statement's columns: it is no prose
    under = (("", ((330, "\u20acm"), (430, "\u20acm"), (500, "\u20acm"), (560, "\u20acm"))),) if units else ()
    rows = (("Revenue", ((330, "1,200"), (430, "1,150"))), ("", ((445, heading, "c"),)), *under, FOUR_COLUMNS)
    pdf = placed(tmp_path, STATEMENT_330, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf, "Lease liabilities")
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


def test_a_long_heading_centred_over_the_comparative_ends_the_walk(tmp_path):
    pdf = _under_a_second_heading(tmp_path, ((518, "Gross carrying amount before impairment", "c", "bold"),))
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("left, right, spacing", [
    ("EUR million", "USD million", 36), ("EUR million", "USD million", 40),
    ("CHF million", "EUR million", 36),
    ("EUR millions", "USD millions", 36), ("EUR millions", "USD millions", 40),
])
def test_a_change_of_currency_over_close_columns_ends_the_walk(tmp_path, left, right, spacing):
    # 36 to 44 pt apart, each centred unit reaches into both windows: still two currencies
    edge = 530 - spacing
    rows = (("Revenue", ((edge, "1,200"), (530, "1,150"))),
            ("", ((edge - 12, left, "c", "bold"), (518, right, "c", "bold"))),
            ("Financial assets", ((edge, "40"), (530, "75"))))
    pdf = placed(tmp_path, ((edge, "2024"), (530, "2023")), rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("merged", ["EUR m USD m", "Euros Dollars", "thousand million"])
@pytest.mark.parametrize("twins", [False, True])
def test_one_group_naming_two_currencies_or_two_scales_ends_the_walk(tmp_path, merged, twins):
    # two headings a space apart run into one group: two units are never one, centred over columns 36 pt
    # apart or printed over each of them alike (a table of four columns under the two of the statement)
    edge = 430 if twins else 494
    over = ((430, merged, "r", "bold"), (530, merged, "r", "bold")) if twins \
        else ((512, merged, "c", "bold"),)
    rows = (("Revenue", ((edge, "1,200"), (530, "1,150"))), ("", over),
            ("Financial assets", ((edge, "40"), (530, "75"))))
    pdf = placed(tmp_path, ((edge, "2024"), (530, "2023")), rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)


def test_a_unit_over_one_column_only_ends_the_walk(tmp_path):
    pdf = _under_a_second_heading(tmp_path, ((430, "\u20acm"),))
    _refused_both(tmp_path, pdf)


DIAGEO_P7 = ((541, "2026"), (585, "2025"))  # Diageo 2026 p7: columns 44 pt apart


def test_one_unit_over_close_columns_does_not_end_the_walk(tmp_path):
    # each «$ million» reaches into both columns' windows: one unit
    rows = (("", ((541, "$ million"), (585, "$ million"))),
            ("Lease liabilities", ((541, "(118)"), (585, "(112)"))))
    pdf = placed(tmp_path, DIAGEO_P7, rows, title="Consolidated notes")
    for cited, column in (("(118)", "current"), ("(112)", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Lease liabilities", cited, column=column, fiscal=2026, **JUNE)
        assert verdict.ok, (cited, verdict)


def test_a_unit_over_each_sub_column_of_one_year_does_not_end_the_walk(tmp_path):
    # a line item 20 pt left of 2024 and a subtotal 34 pt right of it, each under its «$ million»: the
    # band reads that unit three times, and it is one unit
    rows = (("", ((410, "$ million"), (464, "$ million"), (530, "$ million"))), REVENUE)
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


# ---------------------------------------------------------------------------- Task Y1, fix round 4
# one rule over the whole figures band, from 24 pt left of the leftmost heading to 36 pt right of the
# rightmost: every group of words a crossed row holds there is a figure, a dash, a percentage, a unit or
# prose of the next text column, and the units of all the crossed rows name one currency and one scale


@pytest.mark.parametrize("merged", ["€m USDm", "€m USD m", "$m EURm", "€ USD", "$ thousand EUR"])
def test_a_symbol_and_a_code_in_one_group_are_two_currencies(tmp_path, merged):
    pdf = _under_a_second_heading(tmp_path, ((430, merged, "r", "bold"), (530, merged, "r", "bold")))
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("left, right", [("$m", "USDm"), ("US$m", "$m"), ("€m", "EUR m")])
def test_a_currency_symbol_is_a_name_of_its_own(tmp_path, left, right):
    # «$» names several currencies (US$, A$, C$), so it is never taken for a code: two names, two units
    pdf = _under_a_second_heading(tmp_path, ((430, left, "r", "bold"), (530, right, "r", "bold")))
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("left, right", [("In", "Of"), ("in", "in"), ("US", "US"), ("US", "Of")])
def test_words_that_name_no_unit_end_the_walk(tmp_path, left, right):
    pdf = _under_a_second_heading(tmp_path, ((430, left, "r", "bold"), (530, right, "r", "bold")))
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("unit", ["(in millions of euros)", "(in millions of US dollars)"])
def test_words_that_name_no_unit_inside_a_unit_do_not_end_the_walk(tmp_path, unit):
    pdf = placed(tmp_path, TWO, (("", ((480, unit, "c"),)), REVENUE), title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


@pytest.mark.parametrize("x0", [432, 440, 450])
@pytest.mark.parametrize("heading", ["Fair value through other comprehensive income",
                                     "Amounts reclassified to profit or loss"])
@pytest.mark.parametrize("cells", [((330, "40"), (462, "75"), (540, "90")), ((462, "75"), (540, "90"))])
def test_a_long_heading_starting_left_of_the_cited_row_s_figure_ends_the_walk(tmp_path, heading, x0, cells):
    # it starts right of both headings, but over a figure of the row below: it heads that figure's column
    rows = (("Revenue", ((330, "1,200"), (430, "1,150"))), ("", ((x0, heading, "l"),)),
            ("Financial assets", cells))
    pdf = placed(tmp_path, STATEMENT_330, rows, title="Consolidated notes")
    cited = (("40", "current"), ("75", "comparative")) if len(cells) == 3 else (("75", "comparative"),)
    _refused_both(tmp_path, pdf, cells=cited)
    assert on_drawn(tmp_path, pdf, "Revenue", "1,150", column="comparative").ok


@pytest.mark.parametrize("spacing", [100, 130, 160])
@pytest.mark.parametrize("heading", ["Group", "Company", "Bank", "Stage 2", "IFRS 9"])
def test_a_heading_between_the_columns_ends_the_walk(tmp_path, heading, spacing):
    # centred halfway between columns far apart, it touches neither column's window: the band holds it
    edge = 530 - spacing
    rows = (("Revenue", ((edge, "1,200"), (530, "1,150"))), ("", (((edge + 530) / 2, heading, "c", "bold"),)),
            ("Financial assets", ((edge, "40"), (530, "75"))))
    pdf = placed(tmp_path, ((edge, "2024"), (530, "2023")), rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)


@pytest.mark.parametrize("units", [("EUR", "USD", "EUR", "USD"), ("m", "bn", "m", "bn")])
def test_units_alternating_over_sub_columns_end_the_walk(tmp_path, units):
    # each column window sees one unit alone; the band sees two currencies, or two scales
    xs = (400, 430, 500, 530)
    rows = (REVENUE, ("", tuple((x, u, "r", "bold") for x, u in zip(xs, units, strict=True))),
            ("Financial assets", tuple((x, str(10 + n)) for n, x in enumerate(xs))))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf, cells=(("11", "current"), ("13", "comparative")))


def test_the_units_of_all_the_crossed_rows_name_one_currency(tmp_path):
    # the statement's «€m» under its years, and a second table's «USD m» further down: one row alone
    # names one currency each, the walk up from the second table crosses both
    rows = (("", ((430, "€m"), (530, "€m"))), REVENUE, ("", ((430, "USD m"), (530, "USD m"))),
            ("Financial assets", ((430, "40"), (530, "75"))))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


@pytest.mark.parametrize("left, right", [("CHF 000", "CHF m"), ("000", "m")])
def test_a_scale_printed_as_000_is_a_scale_not_a_figure(tmp_path, left, right):
    # «000» alone is no figure of a data row (a nil is «-» or «0»): it is thousands, and «m» millions
    pdf = _under_a_second_heading(tmp_path, ((430, left, "r", "bold"), (530, right, "r", "bold")))
    _refused_both(tmp_path, pdf)


# ---------------------------------------------------------------------------- Task Y1, fix round 5
# a unit row heads every column of the band, or it heads a table of its own: a single-period table under
# one column; «(000)» is thousands; a unit printed right above the years is the statement's, and counts


def test_the_statement_s_own_unit_row_does_not_end_the_walk(tmp_path):
    rows = (("", ((430, "\u20acm"), (530, "\u20acm"))), REVENUE)
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


TAX = (("Profit before tax", ((530, "500"),)), ("Tax at the statutory rate of 25%", ((530, "125"),)))


@pytest.mark.parametrize("statement_unit", [True, False])
@pytest.mark.parametrize("title", ["", "Tax reconciliation for 2024"])
def test_a_one_column_table_under_its_own_unit_is_not_the_comparative(tmp_path, title, statement_unit):
    # a tax reconciliation of the current year printed under the comparative column, headed «€m» over
    # that column only: its 125 is a 2024 figure, never the 2023 comparative
    unit = (("", ((430, "\u20acm"), (530, "\u20acm"))),) if statement_unit else ()
    rows = (*unit, REVENUE, ("Cost of sales", ((430, "(700)"), (530, "(650)"))), (title, ()),
            ("", ((530, "\u20acm"),)), *TAX)
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf, "Tax at the statutory rate of 25%", (("125", "comparative"),))
    assert on_drawn(tmp_path, pdf, "Revenue", "1,150", column="comparative").ok


# «EUR million» centred between columns 100 pt apart reaches both windows: a unit over both (known limit)
@pytest.mark.parametrize("unit, spacing", [("\u20acm", 100), ("\u20acm", 130), ("\u20acm", 160),
                                           ("EUR million", 130), ("EUR million", 160)])
def test_a_unit_alone_between_the_columns_ends_the_walk(tmp_path, unit, spacing):
    edge = 530 - spacing
    rows = (("Revenue", ((edge, "1,200"), (530, "1,150"))), ("", (((edge + 530) / 2, unit, "c", "bold"),)),
            ("Financial assets", ((edge, "40"), (530, "75"))))
    pdf = placed(tmp_path, ((edge, "2024"), (530, "2023")), rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)


def test_a_scale_in_brackets_is_a_scale_not_a_figure(tmp_path):
    # «(000)» parses as a figure; under the statement's «€m» it is a second table in thousands
    rows = (("", ((430, "\u20acm"), (530, "\u20acm"))), REVENUE, ("", ((430, "(000)"), (530, "(000)"))),
            ("Financial assets", ((430, "40"), (530, "75"))))
    pdf = placed(tmp_path, TWO, rows, title="Consolidated notes")
    _refused_both(tmp_path, pdf)


def above(tmp_path, unit, rows):
    """A page with the statement's ``unit`` over both columns right above the year heading."""
    items = [_Item(50, 815, "Consolidated notes", 12, "l", True), _Item(50, 100, NOTE, 8, "l")]
    items += [_Item(x, 790, unit, 10, "r") for x in (430, 530)]
    items += [_Item(x, 770, h, 10, "r", True) for x, h in TWO]
    for n, (label, cells) in enumerate(rows):
        items.append(_Item(50, 725 - 16 * n, label, 10, "l"))
        items += [_Item(x, 725 - 16 * n, c, 10, "r") for x, c in cells]
    return render(tmp_path, items)


@pytest.mark.parametrize("other", ["$m", "\u00a3000", "USD m", "CHF m", "\u20ac000"])
def test_a_unit_right_above_the_years_counts_with_the_crossed_ones(tmp_path, other):
    rows = (REVENUE, ("", ((430, other), (530, other))), ("Financial assets", ((430, "40"), (530, "75"))))
    pdf = above(tmp_path, "\u20acm", rows)
    _refused_both(tmp_path, pdf)
    assert on_drawn(tmp_path, pdf, "Revenue", "1,200").ok


def test_the_same_unit_above_and_below_the_years_does_not_end_the_walk(tmp_path):
    # Diageo-shaped: «$ million» over the years and again under them is one unit
    pdf = above(tmp_path, "$ million", (("", ((430, "$ million"), (530, "million"))), REVENUE))
    for cited, column in (("1,200", "current"), ("1,150", "comparative")):
        verdict = on_drawn(tmp_path, pdf, "Revenue", cited, column=column)
        assert verdict.ok, (cited, verdict)


# ---------------------------------------------------------------------------- the printed unit (finding 2 b)


def units_of(tmp_path, pages, label="Revenue", column="current"):
    pdf, header, cands = build(tmp_path, pages)
    cand = pick(cands, label, column)
    assert checks.text_lookup(pdf, header, cand).ok
    return checks.printed_units(pdf, header, cand)


def test_the_unit_in_the_title_of_the_page_is_read(tmp_path):
    assert units_of(tmp_path, acme_pages(2024)) == ({"eur"}, {"million"})  # «(EUR million)»
    assert units_of(tmp_path, acme_pages(2024), "Total assets", "comparative") == ({"eur"}, {"million"})


def test_a_unit_row_over_the_figures_is_read_before_the_title(tmp_path):
    pages = acme_pages(2024)
    income = pages[1]
    pages[1] = dataclasses.replace(income, rows=(("", "$ million", "$ million"), *income.rows))
    assert units_of(tmp_path, pages) == ({"$"}, {"million"})


def test_the_unit_in_the_title_is_read_rows_above_the_year_heading(tmp_path):
    pages = acme_pages(2024)
    income = pages[1]
    pages[1] = dataclasses.replace(income, years=None, rows=(
        ("For the year ended 31 December", None, None), ("Continuing operations", None, None),
        ("", "2024", "2023"), *income.rows))
    assert units_of(tmp_path, pages) == ({"eur"}, {"million"})


def test_a_title_that_is_a_unit_phrase_is_read_and_one_with_other_words_is_not(tmp_path):
    assert units_of(tmp_path, retitled(acme_pages(2024), 1, "In millions of CHF")) == ({"chf"}, {"million"})
    for title in ("Consolidated income statement",
                  "Income statement (in millions of CHF, except per share data)"):
        assert units_of(tmp_path, retitled(acme_pages(2024), 1, title)) == (set(), set()), title


def test_a_unit_phrase_in_brackets_on_the_year_heading_is_read():
    row = dataclasses.make_dataclass("Row", ["text"])("(Amounts in millions of euros) (Notes) 2018 2017")
    assert checks._heading_units(row) == ({"eur"}, {"million"})
    assert checks._phrase_units("in millions of CHF".split()) == ({"chf"}, {"million"})
    assert checks._phrase_units("in millions of CHF, except per share data".split()) is None


def test_the_declared_unit_must_be_the_printed_one_where_the_page_prints_one():
    disagree = checks.unit_disagreement
    eur_m = ({"eur"}, {"million"})
    assert disagree(eur_m, "currency", "EUR", "millions") is None
    assert "thousands" in disagree(eur_m, "currency", "EUR", "thousands")
    assert "units" in disagree(eur_m, "currency", "EUR", "units")
    assert "USD" in disagree(eur_m, "currency", "USD", "millions")
    assert disagree(({"$"}, {"million"}), "currency", "AUD", "millions") is None  # «$» is any dollar
    assert disagree(({"$"}, {"million"}), "currency", "GBP", "millions") is not None
    # a per-share figure is held to the currency alone, a count of shares to nothing
    assert disagree(eur_m, "per_share", "EUR", "units") is None
    assert disagree(eur_m, "per_share", "CHF", "units") is not None
    assert disagree(eur_m, "shares", "CHF", "units") is None
    # nothing printed, or printed two ways: the page says nothing
    assert disagree((set(), set()), "currency", "USD", "thousands") is None
    assert disagree(({"eur", "$"}, {"million", "thousand"}), "currency", "GBP", "units") is None


def test_two_spellings_of_one_currency_are_that_currency():
    """Final re-review, M-2: «(€ million)» and «Amounts in millions of euros» on one page name one
    currency, EUR; the names that can be one currency are held together, never let through."""
    disagree = checks.unit_disagreement
    row = dataclasses.make_dataclass("Row", ["text"])("(€ million) (Amounts in millions of euros) 2024 2023")
    names = checks._heading_units(row)
    assert names == ({"\u20ac", "eur"}, {"million"})
    assert "USD" in (disagree(names, "currency", "USD", "millions") or "")
    assert disagree(names, "currency", "EUR", "millions") is None
    # «US$» and «$»: the US dollar
    assert "AUD" in (disagree(({"$", "usd"}, {"million"}), "currency", "AUD", "millions") or "")
    assert disagree(({"$", "usd"}, {"million"}), "currency", "USD", "millions") is None
    assert disagree(({"$", "dollar"}, {"million"}), "currency", "AUD", "millions") is None  # any dollar
    assert "EUR" in (disagree(({"$", "dollar"}, {"million"}), "currency", "EUR", "millions") or "")
    # two currencies that cannot be one say nothing, as before
    assert disagree(({"eur", "$"}, {"million"}), "currency", "GBP", "millions") is None


@pytest.mark.parametrize("title", ["Combined income statement", "Combined statement of financial position",
                                   "Combined cash flow statement", "Combined financial statements"])
def test_a_combined_statement_page_passes_0b_only_when_the_report_is_a_declared_carve_out(tmp_path, title):
    pages = retitled(acme_pages(2024), 1, title)
    pdf, header, cands = build(tmp_path, pages, carve_out=True, kind="prospectus")
    verdict = checks.consolidated(pdf, header, pick(cands, "Revenue"))
    assert (verdict.ok, verdict.why) == (True, None), verdict
    (tmp_path / "plain").mkdir()
    pdf, header, cands = build(tmp_path / "plain", pages, kind="prospectus")
    verdict = checks.consolidated(pdf, header, pick(cands, "Revenue"))
    assert (verdict.ok, verdict.why) == (False, "not_consolidated")


def test_a_combined_marker_never_passes_a_page_the_parent_alone_also_names(tmp_path):
    pages = retitled(acme_pages(2024), 1, "Combined statement of the parent company")
    pdf, header, cands = build(tmp_path, pages, carve_out=True, kind="prospectus")
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


def test_the_bare_word_combined_is_no_marker_even_for_a_carve_out(tmp_path):
    pages = retitled(acme_pages(2024), 1, "Combined notes and schedules")
    pdf, header, cands = build(tmp_path, pages, carve_out=True, kind="prospectus")
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"



@pytest.mark.parametrize("title", [
    "Pro forma combined income statement", "Pro forma combined statement of financial position",
    "Unaudited pro forma combined financial statements", "Pro-forma combined cash flow statement",
    "Proforma combined balance sheet", "Pro forma consolidated income statement",
    "Pro forma consolidated financial statements"])
@pytest.mark.parametrize("carve_out", [False, True])
def test_a_pro_forma_page_is_never_the_groups_whatever_the_flag(tmp_path, title, carve_out):
    pages = retitled(acme_pages(2024), 1, title)
    pdf, header, cands = build(tmp_path, pages, carve_out=carve_out, kind="prospectus")
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


@pytest.mark.parametrize("language,title", [
    ("es", "Estados financieros consolidados pro forma"), ("fr", "Comptes consolidés pro forma"),
    ("de", "Pro-forma Konzernabschluss"), ("it", "Bilancio consolidato pro forma")])
def test_a_pro_forma_page_is_refused_in_every_language(tmp_path, language, title):
    pdf, header, cands = build(tmp_path, retitled(acme_pages(2024), 1, title), language=language)
    assert checks.consolidated(pdf, header, pick(cands, "Revenue")).why == "not_consolidated"


def test_carve_out_is_refused_unless_the_report_is_a_prospectus(tmp_path):
    from valor.pdf.candidates import CandidateError

    pdf = make_pdf(tmp_path / "r.pdf", acme_pages(2024), EN)
    with pytest.raises(CandidateError) as err:
        loaded(tmp_path, acme_candidates(pdf, 2024, EN, kind="annual", carve_out=True))
    assert err.value.code == "candidates_invalid" and "carve_out" in str(err.value)
