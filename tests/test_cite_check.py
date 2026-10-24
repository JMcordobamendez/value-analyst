"""Rule 3 of ``check-note``: a quotation is where its citation says it is."""

import hashlib

from test_notecheck import run as engine_run

from valor.notecheck import check_note

DOC = "0000320193-23-000106"
TEXT = """Item 1. Business
The Company designs smartphones.
Item 1A. Risk Factors
The Company expects to spend $1.2 billion in 2024 on new facilities, and 45 days of inventory.
Item 1B. Unresolved Staff Comments
None.
"""


def run_with(tmp_path, text=TEXT):
    path = tmp_path / "doc.txt"
    path.write_text(text, encoding="utf-8")
    run = engine_run()
    run["documents"] = [{"id": DOC, "kind": "sec_filing", "url": "https://x", "filed": "2023-11-03",
                         "text_path": str(path), "text_sha256": hashlib.sha256(text.encode()).hexdigest()}]
    run["snapshots"] = []
    return run


def codes(note, run):
    return [(f.rule, f.code, f.line) for f in check_note(note, run).findings]


QUOTE = "The Company expects to spend $1.2 billion in 2024 on new facilities"


def test_a_quotation_in_its_section_passes_and_its_numbers_need_no_other_source(tmp_path):
    run = run_with(tmp_path)
    result = check_note(f"Dice la empresa: «{QUOTE}» [cita: {DOC}, Item 1A].\n", run)
    assert result.ok and result.counts["citations"] == 1 and result.counts["citations_verified"] == 1
    assert result.counts["uncited"] == 0


def test_the_three_kinds_of_quotation_marks_are_quotations(tmp_path):
    run = run_with(tmp_path)
    for left, right in (("«", "»"), ("“", "”"), ('"', '"')):
        note = f"{left}{QUOTE}{right} [cita: {DOC}, Item 1A]\n"
        assert codes(note, run) == [], left


def test_a_quotation_that_is_not_in_the_cited_section_fails_on_its_line(tmp_path):
    run = run_with(tmp_path)
    note = f"Intro.\n\n«{QUOTE}» [cita: {DOC}, Item 1]\n"
    assert codes(note, run) == [(3, "citation_quote_elsewhere", 3)]


def test_a_quotation_with_a_changed_figure_fails_even_if_the_citation_is_right(tmp_path):
    run = run_with(tmp_path)
    altered = QUOTE.replace("$1.2 billion", "$1.5 billion")
    assert codes(f"«{altered}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_quote_not_found", 1)]


def test_a_citation_of_a_document_the_run_does_not_have_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: 0000000000-00-000000, Item 1A]\n", run) == [
        (3, "citation_unknown_document", 1)]
    assert codes(f"«{QUOTE}» [cita: , Item 1A]\n", run) == [(3, "citation_unknown_document", 1)]


def test_a_citation_without_its_quotation_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"Cierto [cita: {DOC}, Item 1A].\n", run) == [(3, "citation_without_quote", 1)]


def test_a_citation_that_is_not_closed_is_malformed(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A\n", run)[0][1] == "citation_malformed"


def test_a_long_quotation_without_citation_fails_and_a_short_one_does_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Su «ventaja competitiva» es amplia.\n", run) == []
    assert codes("Dijo «la empresa gasta mucho en nuevas fábricas».\n", run) == [
        (3, "quote_without_citation", 1)]


def test_five_words_is_a_quotation_that_needs_its_citation_and_four_is_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Es «una empresa muy bien gestionada».\n", run) == [(3, "quote_without_citation", 1)]
    assert codes("Es «una empresa bien gestionada».\n", run) == []


def test_a_quotation_with_a_number_and_no_citation_fails_twice(tmp_path):
    run = run_with(tmp_path)
    found = codes("Dijo «gastará 1,2 mil millones en nuevas instalaciones».\n", run)
    assert sorted(f[1] for f in found) == ["quote_without_citation", "uncited_number"]


def test_a_quotation_inside_a_comment_is_not_read(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"<!-- «{QUOTE}» sin cita -->\nTexto.\n", run) == []


def test_the_text_the_run_recorded_must_still_be_the_stored_one(tmp_path):
    run = run_with(tmp_path)
    (tmp_path / "doc.txt").write_text(TEXT + "Item 2.\n", encoding="utf-8")
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_text_changed", 1)]


def test_a_snapshot_is_cited_by_its_id(tmp_path):
    run = run_with(tmp_path)
    run["snapshots"] = [{"id": "web-0123456789ab", "text_path": run["documents"][0]["text_path"],
                         "text_sha256": run["documents"][0]["text_sha256"]}]
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab]\n", run) == []
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab, web-0123456789ab]\n", run) == []
