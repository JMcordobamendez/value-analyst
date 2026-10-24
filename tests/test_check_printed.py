"""Round 3: ``check-note`` reads the note as the printer prints it, with the printer's own Markdown.

The uncited scan and ``printed_numbers`` are computed from the token stream of the ``MarkdownIt`` that
``pdfreport`` prints with, not from a model of it: links, link definitions, entities, autolinks, code
spans and ordered lists are what that parser says they are. The reproductions are the re-review's
(N-1 to N-7, m-1), and the last tests compare ``printed_numbers`` with the numbers of a real PDF.
"""

import re
import time
from collections import Counter

import pytest
from test_notecheck import anchored, run

from valor.notecheck import check_note, printed_numbers
from valor.tokens import numeric_tokens


def flagged(text, the_run=None):
    return [f.token for f in check_note(text, the_run or run()).findings if f.code == "uncited_number"]


def found(text, the_run=None):
    return [(f.code, f.line, f.token) for f in check_note(text, the_run or run()).findings]


# ---- N-1: a year is told by what follows it -----------------------------------------------------


@pytest.mark.parametrize("text", [
    "Deuda 2050\rM€.", "Deuda 2050\x0cM€.", "Deuda 2050\x0bM€.", "Deuda 2050\x85M€.", "Deuda 2050 M€.",
    "Deuda 2050 M€.", "En 2050 pesos.", "En 2050 reales.", "En 2050 francos.", "En 2050 rublos.",
    "En 2050 coronas.", "En 2050 won.", "Tiene 2050 filiales.", "Abrió 2050 sucursales.", "Deuda –2050.",
    "Deuda —2050.",
])
def test_a_four_digit_amount_is_not_a_year_whatever_parts_it_from_its_unit(text):
    assert flagged(text + "\n") != []


def test_the_message_of_a_number_that_could_be_a_year_says_what_a_year_needs():
    (finding,) = check_note("En 2050 pesos.\n", run()).findings
    assert "year" in finding.message and "«de»" in finding.message


# ---- N-2: the names, footnotes and pages look at what follows them ------------------------------


@pytest.mark.parametrize("text, token", [("FY 45 %.", "45"), ("Margen T3%.", "3"),
                                         ("Margen[45] %.\n\n[45] Informe anual\n", "45"),
                                         ("Ver p. 12 filiales.", "12")])
def test_a_name_a_footnote_or_a_page_followed_by_a_unit_or_a_noun_is_a_number(text, token):
    assert flagged(text + "\n") == [token]


# ---- N-3 and bidi: what is not drawn glues, and a bidi control is a finding -------------------------


@pytest.mark.parametrize("ignorable", ["͏", "︀", "᠋", "឴", "\U000e0100"])
def test_an_ignorable_character_between_two_years_glues_them(ignorable):
    assert flagged(f"Ventas 2000{ignorable}2000 hoy.\n") == ["20002000"]


@pytest.mark.parametrize("control", ["‮", "‪", "⁦", "⁩", "‎", "‏", "؜"])
def test_a_bidi_control_is_a_finding(control):
    codes = [code for code, _, _ in found(f"Hola.\nLas ventas de 2023{control} fueron buenas.\n")]
    assert codes == ["bidi_control"]
    assert [line for code, line, _ in found(f"Hola.\nAlgo {control}x.\n")] == [2]


def test_a_bidi_control_inside_a_comment_is_not_printed_and_not_a_finding():
    assert check_note("Hola <!-- ‮ -->.\n", run()).ok


# ---- N-4: links are what the printer's Markdown says they are ------------------------------------


@pytest.mark.parametrize("text", ["Ventas 2000[](u 'x')2000 hoy.", "Ventas 2000[](u (x))2000 hoy.",
                                  "Ventas 2000[](<a b>)2000 hoy.", 'Ventas 2000[](u "x")2000 hoy.',
                                  "Ventas 2000[](u)2000 hoy."])
def test_an_empty_link_of_any_form_glues_the_digits_around_it(text):
    assert flagged(text + "\n") == ["20002000"]
    assert printed_numbers(text + "\n") == {"20002000": 1}


def test_a_link_definition_inside_a_list_is_a_definition():
    text = "- [1]: u\n\nVentas 2000[1]2000 hoy.\n"
    assert "200012000" in flagged(text)
    assert printed_numbers(text) == {"200012000": 1}  # the item holds the definition: the PDF prints none


def test_a_reference_link_with_digits_in_its_label_cannot_be_placed_and_says_so():
    text = "Ventas " + anchored("line.revenue", "2023", "120,0 M USD ✓") + " [1].\n\n[1]: https://a.example/x\n"
    codes = [code for code, _, _ in found(text)]
    assert "markup_unplaced" in codes  # the two readings disagree: nothing on that line is anyone's


# ---- N-5: an entity is printed as it is typed ----------------------------------------------------


@pytest.mark.parametrize("text, digits", [
    ("Ventas &blk14; hoy.", {"14": 1}), ("Margen &there4; hoy.", {"4": 1}),
    ("Ventas &#52; hoy.", {"52": 1}), ("Ventas &#x34; hoy.", {"34": 1})])
def test_an_entity_is_printed_as_typed_and_its_digits_count(text, digits):
    result = check_note(text + "\n", run())
    assert result.printed == digits
    assert "entity_not_allowed" in [f.code for f in result.findings]
    assert printed_numbers(text + "\n") == digits


def test_two_years_parted_by_an_entity_are_three_numbers_on_the_page():
    text = "Ventas 2000&emsp13;2000 hoy.\n"
    assert printed_numbers(text) == {"13": 1, "2000": 2}
    assert not check_note(text, run()).ok


# ---- N-7: the printer numbers each ordered list from 1 -------------------------------------------


@pytest.mark.parametrize("text, printed", [("1. a\n1. b\n1. c\n", {"1": 1, "2": 1, "3": 1}),
                                           ("5. a\n5. b\n", {"1": 1, "2": 1}),
                                           ("3. a\n7. b\n", {"1": 1, "2": 1}),
                                           ("1. a\n2. b\n\nx\n\n1. c\n", {"1": 2, "2": 1}),
                                           ("- a\n- b\n", {})])
def test_the_markers_of_an_ordered_list_are_counted_as_the_printer_numbers_them(text, printed):
    assert printed_numbers(text) == printed


@pytest.mark.parametrize("text", ["1. a\n1. b\n1. c\n", "1. a\n2. b\n3. c\n", "1) a\n2) b\n"])
def test_a_list_numbered_from_one_needs_no_source(text):
    assert check_note(text, run()).ok


@pytest.mark.parametrize("text, line", [
    ("42. Vendió algo.\n", 1), ("1. a\n3. b\n", 2), ("Hola.\n\n5. a\n5. b\n", 3)])
def test_a_list_whose_numbers_the_printer_does_not_print_is_a_finding(text, line):
    assert [(code, at) for code, at, _ in found(text)][0] == ("list_numbering", line)


# ---- m-1: what the printer does not print is not counted -----------------------------------------


def test_a_link_definition_is_not_printed():
    assert printed_numbers("Hola.\n\n[7]: http://a.example/2\n") == {}


def test_an_autolink_is_printed_and_glues_what_follows_it():
    text = "Ver 2000<https://a.example/x1>2000 hoy.\n"
    assert printed_numbers(text) == {"12000": 1, "2000": 1}
    assert flagged(text) == ["2000", "12000"]


def test_the_digits_of_a_link_destination_are_not_printed_and_need_no_source():
    assert check_note("Ver [la web](https://a.example/4500) hoy.\n", run()).ok
    assert printed_numbers("Ver [la web](https://a.example/4500) hoy.\n") == {}


def test_a_plain_url_is_still_claimed_on_the_page():
    assert check_note("Ver https://a.example/4500 hoy.\n", run()).ok


# ---- comments, code spans and the claims, read through the printer's Markdown --------------------


def test_a_comment_inside_a_code_span_is_dropped_as_the_printer_drops_it():
    # the printer takes the comments out before Markdown, code spans included: nothing of it is printed
    assert printed_numbers("Ventas `<!-- 2000 -->` hoy.\n") == {}
    assert check_note("Ventas `<!-- 45 % -->` hoy.\n", run()).ok


def test_an_anchor_inside_emphasis_or_a_link_text_is_still_the_engines():
    for text in ("Ventas **" + anchored("line.revenue", "2023", "120,0 M USD ✓") + "**.\n",
                 "Ventas [" + anchored("line.revenue", "2023", "120,0 M USD ✓") + "](https://a.example).\n",
                 "| Ventas | " + anchored("line.revenue", "2023", "120,0 M USD ✓") + " |\n|---|---|\n"):
        assert check_note(text, run()).ok, text


def test_an_anchor_inside_a_link_destination_is_not_printed_and_covers_nothing_printed():
    text = "Ventas [x](<u" + anchored("line.revenue", "2023", "120,0 M USD ✓") + ">)120,0.\n"
    assert flagged(text) == ["120,0"]


def test_an_external_marker_that_the_page_does_not_print_covers_nothing():
    text = 'Las ventas fueron 4,2 M€ [a](u "[externa, no verificada: https://a.example/x]").\n'
    codes = [code for code, _, _ in found(text)]
    assert "external_not_printed" in codes and "uncited_number" in codes


def test_a_figure_glued_to_an_anchor_through_markup_is_joined():
    text = "Vendió 2000**" + anchored("line.revenue", "2023", "120,0 M USD ✓") + "**.\n"
    (finding,) = check_note(text, run()).findings
    assert finding.token == "2000120,0" and "joined" in finding.message


def test_the_line_of_a_finding_is_the_line_of_the_note():
    text = "# A\n\n<!-- una\nnota\nlarga -->\n\nTexto\ncon 45 % en la segunda línea.\n"
    assert found(text) == [("uncited_number", 8, "45")]


# ---- M-3 residue: a run without its parts does not crash the check -------------------------------


@pytest.mark.parametrize("missing", ["tables", "order", "references", "engine", "as_of"])
def test_check_note_on_a_run_without_one_of_its_parts_does_not_raise(missing):
    the_run = run()
    del the_run[missing]
    result = check_note("Hola " + anchored("line.revenue", "2023", "120,0 M USD ✓") + ".\n", the_run)
    assert result.ok is (missing not in ("references",))


# ---- the printer is the oracle -------------------------------------------------------------------


CORPUS = [
    "Ventas 2000[](u 'x')2000 hoy.", "Ventas &blk14; y &#52; y 2000&emsp13;2000.", "Ver [7].\n\n[7]: u/2",
    "1. a\n1. b\n1. c", "5. a\n5. b", "3. a\n7. b", "- [1]: u\n\nVentas 2000[1]2000 hoy.",
    "Ver 2000<https://a.example/x1>2000 hoy.", "Ventas `<!-- 2000 -->` y `12 %` y **3**4.",
    "| A | 2023 |\n|---|---|\n| B | 4,5 |", "## 2. Foso\n\nEn 2023, 7 % y 2050\\,2050.",
    "> cita 99\n\n```\n12 34\n```\n\n    56 78", "Ventas 2000\\\n2000 y 1\\. 2.",
    "Ventas *45* % y _3_,5 y [x](https://a.example/9 \"t 8\").", "1. uno\n   1. dentro\n   2. dentro\n2. dos",
]


def pdf_numbers(note):
    """The numbers of the page, read back from a real PDF of ``note``: without the footer, the legend
    and the invisible markers, which are not the note's."""
    pymupdf = pytest.importorskip("pymupdf")
    from valor.pdfreport import render_pdf
    pdf = render_pdf(note, {"company": "Acme", "as_of": "2026-10-22"})
    counts = Counter()
    with pymupdf.open(stream=pdf) as document:
        for page in document:
            text = page.get_text()
            text = re.sub(r"Marcas\..*?⟦S:summary:end⟧", "", text, flags=re.S)
            text = re.sub(r"Acme\ndatos a 2026-10-22\npág\. \d+ de \d+\n$", "", text)
            counts.update(t.text.lstrip("-−+–—") for t in numeric_tokens(text))
    return dict(sorted(counts.items()))


def test_printed_numbers_are_the_numbers_of_the_real_pdf():
    note = "# Acme\n\n## Resumen\n\nHola.\n\n## Informe\n\n" + "\n\n<p>\n\n".join(CORPUS) + "\n"
    assert printed_numbers(note) == pdf_numbers(note)


@pytest.mark.parametrize("snippet", CORPUS)
def test_printed_numbers_of_each_snippet_are_those_of_the_real_pdf(snippet):
    note = "# Acme\n\n## Resumen\n\nHola.\n\n## Informe\n\n" + snippet + "\n"
    assert printed_numbers(note) == pdf_numbers(note)


# ---- m-2: what a hostile note costs is what its length costs -------------------------------------

LINEAR = {  # each a note of n hostile parts
    "backticks": lambda n: "`" * n + "\n",  # a run no code span closes
    "unclosed externals": lambda n: "[externa, no verificada: " * n + "\n",
    "closed externals": lambda n: " ".join(["Dato [externa, no verificada: https://x.org/a]"] * n) + "\n",
    "list items": lambda n: "".join(f"{i}. a\n" for i in range(1, n + 1)),
    "findings": lambda n: " ".join(f"{i % 997 + 3},5" for i in range(n)) + "\n",
    "comments": lambda n: "<!-- " * n + "\n",
    "links": lambda n: "[a](" * n + "\n",
}


def overhead(text):
    """What ``check_note`` costs beyond the two readings of ``printview`` with the printer's own parser
    (the printer pays for that parser too, and its cost is not this module's)."""
    from valor.pdfreport import _md
    started = time.perf_counter()
    check_note(text, run())
    middle = time.perf_counter()
    _md().parse(text)
    return (middle - started) - 2 * (time.perf_counter() - middle)


@pytest.mark.parametrize("case", sorted(LINEAR))
def test_a_hostile_note_sixteen_times_longer_costs_about_sixteen_times_more(case):
    # a quadratic path costs 256 times more; the margin is for a loaded machine
    small, big = overhead(LINEAR[case](500)), overhead(LINEAR[case](8000))
    print(case, small, big)
    assert big < 40 * max(small, 0.01) + 0.3, (case, small, big)


def test_the_code_spans_a_citation_is_read_in_are_found_in_one_pass_as_the_old_pattern_found_them():
    # Task 13's INLINE_CODE, read in one pass: a run of backticks no span closes made it quadratic
    import random

    from valor.notecheck import INLINE_CODE, inline_code_spans
    rng = random.Random(11)
    for _ in range(4000):
        text = "".join(rng.choice("``a \n") for _ in range(rng.randrange(0, 24)))
        assert inline_code_spans(text) == [m.span() for m in INLINE_CODE.finditer(text)], repr(text)
