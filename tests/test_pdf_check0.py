"""Checks 0b and 0: the figure comes from consolidated statements and is in the text layer."""

import dataclasses
import json

import pytest
from pdf_support import (
    EN,
    SPACE,
    TRAP_KINDS,
    Page,
    acme_candidates,
    acme_pages,
    make_pdf,
    trap_pdf,
)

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
