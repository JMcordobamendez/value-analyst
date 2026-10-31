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
# A quotation that fails leaves its two figures to be cited: the 1.2 and, since round 3 (a year is told
# by what follows it, and «on» is not on the list), the 2024
TWO_UNCITED = [(6, "uncited_number", 1)] * 2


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
    assert codes(note, run) == [(3, "citation_quote_elsewhere", 3)] + [(6, "uncited_number", 3)] * 2


def test_a_quotation_with_a_changed_figure_fails_even_if_the_citation_is_right(tmp_path):
    run = run_with(tmp_path)
    altered = QUOTE.replace("$1.2 billion", "$1.5 billion")
    assert codes(f"«{altered}» [cita: {DOC}, Item 1A]\n", run) == [
        (3, "citation_quote_not_found", 1)] + TWO_UNCITED


def test_a_citation_of_a_document_the_run_does_not_have_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: 0000000000-00-000000, Item 1A]\n", run) == [
        (3, "citation_unknown_document", 1)] + TWO_UNCITED
    assert codes(f"«{QUOTE}» [cita: , Item 1A]\n", run) == [
        (3, "citation_unknown_document", 1)] + TWO_UNCITED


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
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A]\n", run) == [
        (3, "citation_text_changed", 1)] + TWO_UNCITED


def test_a_snapshot_is_cited_by_its_id(tmp_path):
    run = run_with(tmp_path)
    run["snapshots"] = [{"id": "web-0123456789ab", "text_path": run["documents"][0]["text_path"],
                         "text_sha256": run["documents"][0]["text_sha256"]}]
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab]\n", run) == []
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab, web-0123456789ab]\n", run) == []


def test_a_quotation_that_is_too_short_proves_nothing_and_exempts_no_number(tmp_path):
    run = run_with(tmp_path)
    for quote in ("45 days of inventory", "1.2 billion", "45"):
        result = check_note(f"La deuda fue «{quote}» [cita: {DOC}, Item 1A].\n", run)
        assert [(f.code, f.token) for f in result.findings if f.rule == 3] == [
            ("citation_quote_too_short", f"[cita: {DOC}, Item 1A]")], quote
        assert result.counts["citations"] == 1 and result.counts["citations_verified"] == 0
        assert result.counts["uncited"] >= 1, quote


def test_a_quotation_that_fails_leaves_its_numbers_to_be_cited_and_is_not_reported_twice(tmp_path):
    run = run_with(tmp_path)
    result = check_note(f"«{QUOTE.replace('Company', 'Firm')}» [cita: {DOC}, Item 1A]\n", run)
    assert [(f.code, f.token) for f in result.findings] == [
        ("citation_quote_not_found", f"[cita: {DOC}, Item 1A]"), ("uncited_number", "1.2"),
        ("uncited_number", "2024")]


def test_a_comment_hides_a_quotation_and_a_citation_even_when_it_is_written_as_code(tmp_path):
    run = run_with(tmp_path)
    for hidden in (f"<!-- «{QUOTE}» [cita: 0000000000-00-000000, Item 1A] -->", "<!-- [cita: x, y] -->",
                   "<!-- [cita: x, y -->", f"<!-- «{QUOTE}» sin cita -->"):
        result = check_note(f"{hidden}\nTexto.\n", run)
        assert result.ok and result.counts["citations"] == 0, hidden
    after = check_note(f"<!-- nota -->«{QUOTE}» [cita: {DOC}, Item 1A]\n", run)
    assert after.counts["citations_verified"] == 1
    # the printer drops the comments of the whole note before the Markdown (strip_comments), so a
    # comment between backticks prints nothing either: what it holds is not judged (m5)
    shown = f"`<!-- «{QUOTE}» [cita: {DOC}, Item 1A] -->`\n"
    result = check_note(shown, run)
    assert result.ok and result.counts["citations"] == 0
    wrong = shown.replace("Company", "Firm").replace("[cita: ", "[cita: nada, ")
    assert check_note(wrong, run).ok
    assert [f.code for f in check_note(f"`<!-- x --> «{QUOTE}»`\n", run).findings] == [
        "quote_without_citation", "uncited_number", "uncited_number"]


def test_a_quotation_does_not_go_across_a_blank_line(tmp_path):
    run = run_with(tmp_path)
    note = f"Intro.\n\n«The Company expects to spend\n\non new facilities» [cita: {DOC}, Item 1A]\n"
    assert codes(note, run) == [(3, "citation_without_quote", 5)]


def test_a_dot_a_comma_or_a_semicolon_may_come_between_a_quotation_and_its_citation(tmp_path):
    run = run_with(tmp_path)
    for mark in (",", ".", ";", " .", ""):
        assert codes(f"«{QUOTE}»{mark} [cita: {DOC}, Item 1A]\n", run) == [], mark


def test_a_document_without_a_kind_is_a_filing_and_is_cited_with_a_place(tmp_path):
    run = run_with(tmp_path)
    del run["documents"][0]["kind"]
    assert codes(f"«{QUOTE}» [cita: {DOC}]\n", run) == [
        (3, "citation_malformed", 1)] + TWO_UNCITED
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A]\n", run) == []


def test_an_external_marker_is_registered_by_any_of_the_addresses_of_a_snapshot(tmp_path):
    run = run_with(tmp_path)
    run["snapshots"] = [{"id": "web-0123456789ab", "url": "https://a.example/x",
                         "urls": ["https://a.example/x", "https://b.example/y"]},
                        {"id": "web-0123456789ac", "url": "https://c.example/z", "urls": "https://d.example/q"}]
    result = check_note("Uno [externa, no verificada: https://b.example/y]. "
                        "Dos [externa, no verificada: https://a.example/x]. "
                        "Tres [externa, no verificada: https://c.example/z]. "
                        "Cuatro [externa, no verificada: https://d.example/q].\n", run)
    assert result.ok and result.unregistered_urls == ["https://d.example/q"]


def test_a_run_with_only_references_tables_and_order_is_checked_not_a_crash():
    run = {"references": {}, "tables": {}, "order": []}
    result = check_note("Texto sin cifras.\n", run)
    assert result.ok and result.engine == "" and result.as_of == ""


def test_a_note_with_many_quotations_reads_each_stored_text_once(tmp_path, monkeypatch):
    import valor.citations as citations
    run = run_with(tmp_path)
    reads = []
    real = citations.load_text
    monkeypatch.setattr(citations, "load_text", lambda source: reads.append(source.id) or real(source))
    note = "".join(f"Cita {name}: «{QUOTE}» [cita: {DOC}, Item 1A].\n\n" for name in "abcd")
    result = check_note(note, run)
    assert result.ok and result.counts["citations_verified"] == 4
    assert reads == [DOC]


def test_a_magnitude_in_words_inside_a_cited_quotation_is_sourced(tmp_path):
    """Final review I-2: a figure in words is free where a figure in digits is: inside its quotation."""
    text = TEXT.replace("None.", "Sales grew cuarenta por ciento in the period.")
    run = run_with(tmp_path, text)
    quoted = "«Sales grew cuarenta por ciento in the period» [cita: " + DOC + ", Item 1B].\n"
    assert codes(quoted, run) == []
    assert codes("Sales grew cuarenta por ciento in the period.\n", run) == [(6, "number_in_words", 1)]
