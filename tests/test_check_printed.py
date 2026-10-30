"""Round 3: ``check-note`` reads the note as the printer prints it, with the printer's own Markdown.

The uncited scan and ``printed_numbers`` are computed from the token stream of the ``MarkdownIt`` that
``pdfreport`` prints with, not from a model of it: links, link definitions, entities, autolinks, code
spans and ordered lists are what that parser says they are. The reproductions are the re-review's
(N-1 to N-7, m-1); ``test_check_oracle`` compares ``printed_numbers`` with the numbers of a real PDF.
"""


import unicodedata

import pytest
from test_notecheck import TABLE, anchored, run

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


def test_the_code_spans_a_citation_is_read_in_are_found_in_one_pass_as_the_old_pattern_found_them():
    # Task 13's INLINE_CODE, read in one pass: a run of backticks no span closes made it quadratic
    import random

    from valor.notecheck import INLINE_CODE, inline_code_spans
    rng = random.Random(11)
    for _ in range(4000):
        text = "".join(rng.choice("``a \n") for _ in range(rng.randrange(0, 24)))
        assert inline_code_spans(text) == [m.span() for m in INLINE_CODE.finditer(text)], repr(text)


# ---- m-4: one test per branch the reviewer's mutants found unguarded -------------------------------


@pytest.mark.parametrize("text", ["Pagó USD–2000.", "Pagó USD—2000.", "Pagó USD-2000."])
def test_letters_and_a_dash_of_any_length_before_four_digits_keep_them_from_being_a_year(text):
    assert not numeric_tokens(text)[0].is_year


def test_a_page_range_must_go_up():
    assert "45" in flagged("Ver págs. 45-45 del informe.")
    assert flagged("Ver págs. 45-46 del informe.") == []


def test_a_date_before_1900_is_not_a_date():
    assert flagged("El 1850-03-31 cerró.") != []
    assert flagged("El 1900-03-31 cerró.") == []


def test_a_figure_exactly_half_a_unit_of_its_last_digit_away_is_the_engine_s():
    held = run()
    # the engine's text is another, so the figure is read and compared, not taken as the engine's own
    held["references"]["line.ebit"]["values"]["2023"].update(value="30050000", text="30,05 M USD ✓")
    assert check_note("x " + anchored("line.ebit", "2023", "30,1 M USD ✓") + ".\n", held).ok
    assert not check_note("x " + anchored("line.ebit", "2023", "30,2 M USD ✓") + ".\n", held).ok


def test_a_bound_holds_only_a_value_below_it():
    held = run()
    held["references"]["avg.roce.last5"]["values"]["current"].update(value="0.001", text="<0,1 % ✓")
    # written with a space, so it is read and compared rather than taken as the engine's own text
    assert not check_note("x " + anchored("avg.roce.last5", None, "< 0,1 % ✓") + "\n", held).ok
    held["references"]["avg.roce.last5"]["values"]["current"]["value"] = "0.000999"
    assert check_note("x " + anchored("avg.roce.last5", None, "< 0,1 % ✓") + "\n", held).ok


def test_a_comment_that_opens_right_after_another_is_nested():
    assert [f.code for f in check_note("<!--<!-- 4 -->\n", run()).findings][:1] == ["comment_nested"]


# ---- N-6 in small: the names of the run's own tables and references -------------------------------


def named(*names):
    held = run()
    held["order"] = [*held["order"], *names]
    return held


def test_the_name_of_a_table_of_the_run_is_a_word_and_any_other_is_a_number():
    held = named("accounts_bs_1", "restatements_2")
    assert check_note("### accounts_bs_1\n\nY restatements_2.\n", held).ok
    assert flagged("### accounts_bs_3\n", held) == ["3"]
    assert flagged("### accounts_bs_1\n", run()) == ["1"]  # a name of another run


@pytest.mark.parametrize("text", ["### xaccounts_bs_1\n", "### accounts_bs_12\n", "### v.accounts_bs_1\n",
                                  "### accounts_bs_1.5\n", "### accounts_bs_1a\n"])
def test_a_name_of_the_run_inside_a_longer_word_or_number_frees_nothing(text):
    assert flagged(text, named("accounts_bs_1")) != []


def test_a_private_use_character_in_the_note_is_never_read_as_a_place():
    # the tags of the second reading are private-use characters: one the note writes cannot pass for one
    for text in ("Ventas  hoy 5.\n", "Ventas 5.\n", " 45 %\n"):
        assert "markup_unplaced" in [f.code for f in check_note(text, run()).findings], repr(text)


def test_a_comment_across_the_end_of_the_summary_is_gone_as_the_printer_drops_it():
    result = check_note("## Resumen\n\nA <!-- 66,6\n\n## Informe\n\n77,7 --> c.\n", run())
    assert result.printed == {}  # and the comment took the report's heading: the printer refuses that
    assert [f.code for f in result.findings] == ["note_without_report"]
    result = check_note("## Resumen\n\nA <!-- 66,6\n\n## Informe\n\n77,7 --> c.\n\n## Informe\n\nB.\n", run())
    assert result.printed == {} and not result.findings


def test_the_digits_of_an_autolink_are_its_address_and_need_no_source():
    assert check_note("Ver <https://a.example/v1/2024/45> hoy.\n", run()).ok


@pytest.mark.parametrize("glue", ["\ufff9", "\u0600", "\U000110bd"])
def test_a_format_character_glues_the_digits_around_it_even_if_unicode_does_not_ignore_it(glue):
    assert [t.text for t in numeric_tokens(f"Ventas 2000{glue}2000 hoy.")] == ["20002000"]


# ---- round 4 (re-review round 3): N3-1 to N3-4, m-6, m-8 -------------------------------------------


@pytest.mark.parametrize("rtl", ["א", "ا", "ܐ", "ހ", "ߊ"])
@pytest.mark.parametrize("between", ["", "\n"])
def test_a_right_to_left_letter_between_two_numbers_is_a_finding(rtl, between):
    # the PDF's bidi algorithm prints the digits on either side of a strong RTL letter side by side
    codes = [code for code, _, _ in found(f"Ventas 2023-01-15{rtl}{between}2024-01-15 hoy.\n")]
    assert "bidi_control" in codes


def test_spanish_text_has_no_right_to_left_character():
    assert check_note("¿Ganó «más»? Sí: en 2023, año de cambios, la compañía ganó.\n", run()).ok


@pytest.mark.parametrize("text", ["Ventas <ab:4500M€> hoy.\n", "Ventas <ab:ROCE=45%> hoy.\n",
                                  "Ventas <ab:4.500M€> hoy.\n", "Ventas <tel:+4500> hoy.\n",
                                  "Ventas <ab:$4500M> hoy.\n"])
def test_an_autolink_of_a_scheme_other_than_http_frees_no_digit(text):
    assert "uncited_number" in [code for code, _, _ in found(text)]


def test_an_autolink_in_capitals_is_still_an_address():
    assert check_note("Ver <HTTPS://a.example/v1/2024/45> hoy.\n", run()).ok


@pytest.mark.parametrize("blank", ["⠀", "ㅤ", "ﾠ", "ᅟ"])
def test_a_plain_url_ends_at_a_character_the_pdf_draws_blank(blank):
    assert flagged(f"Ventas https://a.example/x{blank}4500 M€ en total.\n") == ["4500"]


# N4-1: an autolink claims only what a plain URL claims, so a blank inside it ends the address there
def test_an_autolink_with_a_no_break_space_frees_no_figure():
    assert flagged("Las ventas fueron <https://a.example/\u00a04500\u00a0M€> hoy.\n") == ["4500"]


@pytest.mark.parametrize("blank", ["\u00a0", "\u202f", "\u2003", "\u3000", "\u2800", "\u3164"])
def test_an_autolink_ends_at_a_character_the_pdf_draws_blank(blank):
    assert flagged(f"Ventas <https://a.example/x{blank}4500{blank}M€> en total.\n") == ["4500"]


def test_an_autolink_still_holds_its_ascii_digits():
    assert check_note("Ver <https://a.example/v1/2024/45?a=1&b=2#x-3> hoy.\n", run()).ok


def test_a_plain_url_still_holds_its_ascii_digits():
    assert check_note("Ver https://a.example/v1/2024/45?a=1&b=2#x-3 hoy.\n", run()).ok


# m-11: the PDF prints 20 and 30 apart (a box, a line break, a blank), so «2030» is no year to free them
@pytest.mark.parametrize("parter", ["\x01", "\x0b", "\x0c", "\x1f", "\x7f", "\x85", "\x9f", "\u2028",
                                    "\u2029", "\u115f", "\u1160", "\u3164", "\uffa0"])
def test_a_character_the_pdf_draws_between_two_digits_leaves_two_numbers(parter):
    assert flagged(f"En 20{parter}30, la empresa ganó.\n") == ["20", "30"]


def test_an_invisible_character_still_glues_a_year():
    assert check_note("En 20\u200b30, la empresa ganó.\n", run()).ok


SYMBOL_DIGITS = [chr(c) for c in range(0x80, 0x110000)
                 if unicodedata.category(chr(c)) == "So"
                 and any(d.isdecimal() for d in unicodedata.normalize("NFKC", chr(c)))]


def test_eighty_symbols_hold_digits_in_their_nfkc():
    assert len(SYMBOL_DIGITS) == 80  # the re-review's fuzz: the whole set, from ㋀ to ㏾


@pytest.mark.parametrize("symbol", SYMBOL_DIGITS)
def test_a_symbol_whose_nfkc_holds_digits_is_a_number_and_never_a_crash(symbol):
    assert "uncited_number" in [code for code, _, _ in found(f"Ventas {symbol} hoy.\n")]


def test_a_symbol_with_digits_after_a_figure_is_two_numbers():
    assert len(flagged("Tiene 4500㎡ hoy.\n")) == 2


def test_a_symbol_with_digits_glued_to_an_anchor_is_a_number_nobody_checked():
    text = "Pasan " + anchored("graham.of", None, "7") + "㋀ hoy.\n"
    assert ("uncited_number", 1, "71") in found(text)


# m-6: one test per branch the reviewer's mutants found unguarded


@pytest.mark.parametrize("container", ["* ", "> ", "- ", "+ "])
def test_an_anchor_in_an_ordered_list_inside_a_container_is_placed(container):
    text = container + "1. Pasan " + anchored("graham.of", None, "7") + " hoy.\n"
    assert check_note(text, run()).ok


def test_an_anchor_in_a_list_numbered_with_a_parenthesis_is_placed():
    assert check_note("1) Pasan " + anchored("graham.of", None, "7") + " hoy.\n", run()).ok


def test_a_comment_at_the_very_end_of_the_note_is_not_printed():
    result = check_note("Hola.<!-- 45 -->", run())
    assert result.ok and result.printed == {}


def test_a_comment_after_a_table_is_not_printed():
    result = check_note(TABLE + "\n\nHola.<!-- 45 -->\n", run())
    assert result.ok and "45" not in result.printed


def test_an_autolink_of_another_scheme_frees_no_digits_even_with_an_address_in_capitals_inside():
    # <ab:HTTP://...> is text to the PDF, as HTTP://... in prose is: its digits are checked (N3-2)
    assert [f.code for f in check_note("Ver <ab:HTTP://a.example/4500> hoy.\n", run()).findings] == [
        "uncited_number"]


def test_a_url_in_a_heading_is_read_from_the_start_of_its_text():
    assert check_note("## Ver https://a.example/x/2024/10\n", run()).ok


def test_a_part_with_no_digit_that_cannot_be_placed_is_not_a_finding():
    # a private-use character breaks the second reading, but with no digit there is nothing to own
    assert check_note("Hola  mundo.\n", run()).ok


def test_an_ampersand_word_that_is_not_an_entity_is_not_one():
    # m-8: «S&P500;» has the shape of an entity, but &P500; names none: the PDF prints it, digits and all
    codes = [code for code, _, _ in found("El S&P500; sube.\n")]
    assert "entity_not_allowed" not in codes
    assert "uncited_number" in codes


@pytest.mark.parametrize("entity", ["&amp;", "&frac12;", "&blk14;", "&sup2;", "&#52;", "&#x34;"])
def test_a_real_entity_is_still_a_finding(entity):
    assert "entity_not_allowed" in [code for code, _, _ in found(f"Ventas {entity} hoy.\n")]
