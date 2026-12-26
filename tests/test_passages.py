"""The marker ``[dato: <document>, <place>; «<passage>»; <printed>; <scale>]``: a figure of the prose that a
passage of a source prints. Each test is a way a number the source does not print could get to the page."""

import hashlib
import re

import pytest
from test_notecheck import anchored, run

from valor.notecheck import check_note, printed_numbers
from valor.passages import inline

DOC = "0000320193-23-000106"
WEB = "web-d00000000001"
PAGES = (
    "Portada del informe anual de la sociedad.",
    """Segment information (thousands of euros)
Net income 289,972 126,592 82,697 37,977 162 1,563 538,963 Other operating income
Net loss from disposals (1,234) 5,678 and financial result - 4,321 of the year
Occupancy rate of offices 94.5% at closing
Net debt to value 9.8x and a spread of 25 bps
Rental income of €290.0 million for the year
Installed capacity of 60 MW in operation
Revenue of the year 2025 and staff of 289 972 people
Provisions 4,500 5,100 and (7,000 of which) reversed 800) later""",
    "Superficie total arrendable 1.234 m² y una ocupación del sesenta por ciento.",
)


@pytest.fixture
def world(tmp_path):
    path = tmp_path / "doc.txt"
    data = "\f".join(PAGES).encode("utf-8")
    path.write_bytes(data)
    stored = {"text_path": str(path), "text_sha256": hashlib.sha256(data).hexdigest()}
    return {**run(), "documents": [{"id": DOC, "kind": "pdf_report", **stored}],
            "snapshots": [{"id": WEB, "tier": "D", "url": "https://forum.example.com/x", "stale": False,
                           **stored}],
            "source_names": {DOC: "Cuentas 2025"}}


def mark(passage, printed=None, scale=None, place="p. 2", doc=DOC):
    tail = "" if printed is None else f"; {printed}; {scale}"
    return f"[dato: {doc}, {place}; «{passage}»{tail}]"


ROW = "Net income 289,972 126,592"


def income(figure="290,0 M EUR", printed="289,972", scale="miles", passage=ROW):
    return f"Las oficinas ingresaron {figure} {mark(passage, printed, scale)}."


def codes(world, text):
    return [f.code for f in check_note(text, world).findings]


def test_a_figure_with_its_passage_passes_and_is_counted(world):
    result = check_note(income(), world)
    assert result.findings == []
    assert result.counts["passages"] == 1 and result.counts["passages_verified"] == 1


@pytest.mark.parametrize("figure", ["290 M EUR", "289,972 M EUR", "289.972 miles de euros",
                                    "289,97 millones de euros", "0,29 mil M EUR", "0,290 miles de millones €",
                                    "**290,0 M EUR**", "(290,0 M€"])
def test_the_same_figure_may_be_written_in_other_units_and_with_fewer_digits(world, figure):
    text = income(figure) + (")" if figure.startswith("(") else "")
    text = text.replace("].)", "]).")
    assert codes(world, text) == []


@pytest.mark.parametrize("figure,code", [
    ("291,0 M EUR", "passage_value"), ("290,0 mil M EUR", "passage_value"), ("290,0 EUR", "passage_value"),
    ("0 M EUR", "passage_value"), ("0,0 mil M EUR", "passage_value"),
    ("289,9720 M EUR", "passage_precision"), ("289.972.000 EUR", "passage_precision"),
    ("-290,0 M EUR", "passage_sign"), ("290,0 %", "passage_unit"), ("290,0x", "passage_unit"),
    ("290,0 MW", "passage_unit"), ("290,0 pb", "passage_unit")])
def test_a_figure_that_is_not_the_one_printed_is_refused(world, figure, code):
    assert code in codes(world, income(figure))


@pytest.mark.parametrize("printed", ["89,972", "289", "972", "89", "9,972 126", "289,9"])
def test_the_printed_number_is_never_a_piece_of_a_longer_one(world, printed):
    assert "passage_number_missing" in codes(world, income(printed=printed))


def test_a_passage_cut_inside_a_number_is_not_in_the_source(world):
    assert "citation_quote_not_found" in codes(world, income(printed="289", passage="Net income 289"))


def test_two_figures_before_the_marker_leave_the_first_without_a_source(world):
    found = check_note(income("290,0 y 126,6 M EUR", "126,592"), world).findings
    assert [(f.code, f.token) for f in found] == [("uncited_number", "290,0")]


@pytest.mark.parametrize("between", ["\n", ". ", "; ", "] ", " » ", ", ", ": ", " de media "])
def test_the_figure_is_right_before_the_marker_on_its_line(world, between):
    text = f"Ingresaron 290,0 M EUR{between}{mark(ROW, '289,972', 'miles')}."
    assert "passage_no_figure" in codes(world, text)


@pytest.mark.parametrize("before", [
    "1 ", "1\u00a0", "1\u202f", "1\n", "**1** ", "² ", "1,", "1'", "x", "mil ", "cuatro mil ",
    "un millón ", "menos ", "EUR ", "€", "$ ", "USD ", "+", "-\u00a0", "\u2013", "\u2014 ", "~", "<", 
    "12\u200b",
    "1\u200b ", "1 \u2060"])
def test_nothing_before_the_figure_may_change_what_it_reads_as(world, before):
    text = f"Ingresaron {before}290,0 M EUR {mark(ROW, '289,972', 'miles')}."
    assert "passage_no_figure" in codes(world, text), before


def test_digits_glued_to_the_figure_are_one_number_with_it(world):
    assert "passage_value" in codes(world, f"Ingresaron 1.290,0 M EUR {mark(ROW, '289,972', 'miles')}.")


@pytest.mark.parametrize("before", ["al menos ", "hasta (", "En 2025, ", "cerca de ", ""])
def test_ordinary_words_before_the_figure_are_fine(world, before):
    tail = ")" if "(" in before else ""
    assert codes(world, f"{before}290,0 M EUR {mark(ROW, '289,972', 'miles')}{tail}.") == []


@pytest.mark.parametrize("figure", ["290.0 M EUR", "veinte millones", "290,0 millones y medio",
                                    "290,0 M EUR ✓",
                                    "290,0 M EUR)", "290,0\u200b M EUR", "289 972 M EUR"])
def test_what_is_no_figure_the_note_way_is_refused(world, figure):
    assert "passage_no_figure" in codes(world, income(figure))


def test_an_engine_figure_needs_no_passage(world):
    text = f"Ventas: {anchored('line.revenue', '2023', '120,0 M USD ✓')} {mark(ROW, '289,972', 'miles')}."
    assert codes(world, text) == ["passage_no_figure"]


@pytest.mark.parametrize("after", [
    " millones de euros", " miles", " M EUR", "** millones**", ") millones", "\nmillones", " %",
    " por ciento",
    " €", " x", " veces", " MW", " y medio",
    " bps", " pp", " K€", " coronas", " yuanes", " SEK", " US$", " trillones",
    " [cita] mil", " de euros", " USD"])
def test_no_unit_or_scale_may_follow_the_marker(world, after):
    text = f"Son 289.972 {mark(ROW, '289,972', 'unidades')}{after} en total."
    assert "passage_unit_after" in codes(world, text), after


def test_a_counting_noun_may_follow_and_a_new_sentence_is_not_a_unit(world):
    assert codes(world, f"Son 289.972 {mark(ROW, '289,972', 'unidades')} empleados. Millones no.") == []


@pytest.mark.parametrize("glued", ["000", "(a)", "[1]", "millones"])
def test_nothing_is_glued_to_the_marker(world, glued):
    assert codes(world, f"Son 289.972 {mark(ROW, '289,972', 'unidades')}{glued}") != []


@pytest.mark.parametrize("figure,printed,scale,passage", [
    ("94,5 %", "94.5", "%", "Occupancy rate of offices 94.5%"),
    ("9,8x", "9.8", "veces", "Net debt to value 9.8x"),
    ("9,8 veces", "9.8", "veces", "Net debt to value 9.8x"),
    ("25 pb", "25", "puntos básicos", "a spread of 25 bps"),
    ("25 puntos básicos", "25", "puntos básicos", "a spread of 25 bps"),
    ("290,0 M EUR", "290.0", "millones", "Rental income of €290.0 million"),
    ("60 MW", "60", "unidades", "Installed capacity of 60 MW"),
    ("-1,23 M EUR", "1,234", "miles", "Net loss from disposals (1,234)"),
    ("-1,23 M EUR", "(1,234)", "miles", "Net loss from disposals (1,234)"),
])
def test_each_scale_has_its_units(world, figure, printed, scale, passage):
    assert codes(world, income(figure, printed, scale, passage)) == []


@pytest.mark.parametrize("figure,printed,scale,passage,code", [
    # a percentage passed as an amount, also with the sign cut off the passage
    ("94,5 M EUR", "94.5", "millones", "Occupancy rate of offices 94.5%", "passage_source_unit"),
    ("94,5 M EUR", "94.5", "millones", "Occupancy rate of offices 94.5", "citation_quote_not_found"),
    ("9,8 %", "9.8", "%", "Net debt to value 9.8x", "passage_source_unit"),
    ("25 %", "25", "%", "a spread of 25 bps", "passage_source_unit"),
    ("290,0 miles de EUR", "290.0", "miles", "Rental income of €290.0 million", "passage_source_unit"),
    ("290,0 miles de EUR", "290.0", "miles", "Rental income of €290.0", "passage_source_unit"),
    ("290,0 %", "290.0", "%", "Rental income of €290.0 million", "passage_source_unit"),
    ("290,0 M USD", "290.0", "millones", "Rental income of €290.0 million", "passage_currency"),
    ("60 GW", "60", "unidades", "Installed capacity of 60 MW", "passage_unit"),
    ("60 m²", "60", "unidades", "Installed capacity of 60 MW", "passage_unit"),
])
def test_the_unit_the_source_prints_beside_the_number_holds(world, figure, printed, scale, passage, code):
    assert code in codes(world, income(figure, printed, scale, passage))


@pytest.mark.parametrize("figure,printed,passage", [
    ("1,2 M EUR", "1,234", "Net loss from disposals (1,234"),  # the closing bracket cut off
    ("1,2 M EUR", "1,234", "from disposals (1,234) 5,678"),
    ("-4,3 M EUR", "4,321", "and financial result - 4,321"),  # the dash of an empty cell: it has brackets
    ("-4,3 M EUR", "4,321", "4,321 of the year"),
    ("7,0 M EUR", "7,000", "7,000 of which"),  # a bracket that does not close at the number
    ("-290,0 M EUR", "289,972", ROW),
    ("290,0 M EUR", "(289,972)", ROW),  # the writer saw brackets the source does not have
])
def test_a_sign_is_never_lost_or_made_up(world, figure, printed, passage):
    assert "passage_sign" in codes(world, income(figure, printed, "miles", passage))


def test_the_reading_of_comma_and_point_is_the_one_the_source_shows(world):
    """The page shows 94.5: the comma of 289,972 parts thousands, so «289,972 miles» is a thousand short."""
    assert "passage_value" in codes(world, income("289,972 miles de euros"))


@pytest.mark.parametrize("figure,ok", [("1.234 m²", True), ("12,34 m²", False), ("123 m²", False)])
def test_a_number_that_reads_two_ways_must_match_the_one_of_its_document(tmp_path, figure, ok):
    text = f"Alquila {figure} {mark('Superficie total arrendable 1.234 m²', '1.234', 'unidades', 'p. 1')}."
    page = "Superficie total arrendable 1.234 m² y una ocupación del 94,5 % sobre 12.345.678 m²"
    assert (codes(only(tmp_path, page), text) == []) is ok


@pytest.mark.parametrize("scale", ["M", "thousands", "millón", "porcentaje", ""])
def test_the_scale_is_one_of_a_closed_list(world, scale):
    assert "passage_scale" in codes(world, income(scale=scale))


@pytest.mark.parametrize("printed", ["289,972 M", "x", "", "289 972", "289,972-126,592"])
def test_printed_is_one_number(world, printed):
    assert "passage_number_missing" in codes(world, income(printed=printed))


def test_a_year_is_not_a_figure(world):
    text = f"Son 2025 {mark('Revenue of the year 2025', '2025', 'unidades')}."
    assert "passage_year" in codes(world, text)
    text = f"Son 2025 M EUR {mark('Revenue of the year 2025', '2025', 'millones')}."
    assert "passage_year" in codes(world, text)


@pytest.mark.parametrize("passage,code", [
    ("289,972 126,592", "passage_too_short"), ("M EUR 289,972 126,592", "passage_too_short"),
    ("Net income ... 126,592", "passage_ellipsis"), ("Net income [...] 126,592", "passage_malformed"),
    ("Net income 289,972 [1]", "passage_malformed"), ("Net income 289,972 «x»", "passage_malformed"),
    ("Net income 289,972; other» x", "passage_malformed"),
    ("Net\u200b income 289,972", "passage_characters"), ("Net \u05d0 income 289,972", "passage_characters"),
    ("Net income <!-- 289,972", "passage_characters"), 
    ("Net income 111,111 126,592", "citation_quote_not_found"),
])
def test_the_passage_is_a_plain_piece_of_the_source(world, passage, code):
    found = codes(world, income(passage=passage, printed="289,972"))
    assert code in found or code == "passage_characters" and "comment_unterminated" in found, found


def test_the_source_and_the_place_are_checked(world):
    unknown = mark(ROW, "289,972", "miles", doc="nada")
    assert "passage_unknown_document" in codes(world, f"290,0 M EUR {unknown}")
    assert "passage_opinion" in codes(world, f"290,0 M EUR {mark(ROW, '289,972', 'miles', doc=WEB)}")
    assert "citation_quote_elsewhere" in codes(world, f"290,0 M EUR {mark(ROW, '289,972', 'miles', 'p. 1')}")
    assert "citation_page_missing" in codes(world, f"290,0 M EUR {mark(ROW, '289,972', 'miles', 'p. 9')}")


@pytest.mark.parametrize("broken", [
    "[dato]", "[dato: x]", f"[dato: {DOC}, p. 2]", "[dato:]", f"[dato: {DOC}, p. 2; «Net income»; 1]",
    f"[dato: {DOC}, p. 2; «Net income»; 1; miles; más]", f"[dato: {DOC}, p. 2; Net income]",
    f"[Dato: {DOC}, p. 2; «Net income of the group this year»]", "[ dato 290", "[dato: x\ny]"])
def test_a_marker_that_is_not_one_is_a_finding(world, broken):
    assert "passage_malformed" in codes(world, f"Texto {broken} fin.")


@pytest.mark.parametrize("note", [
    "`290,0 M EUR {m}`", "```\n290,0 M EUR {m}\n```", "    290,0 M EUR {m}", "## Ventas 290,0 M EUR {m}",
    "Ventas 290,0 M EUR {m}\n===", "| a |\n|---|\n| 290,0 M EUR {m} |", "[son 290,0 M EUR {m}](https://a.example.com)",
    "[x](https://a.example.com \"290,0 M EUR {m}\")", "«Dice que son 290,0 M EUR {m}» y más.",
    "“Son 290,0 M EUR {m}”", '"Son 290,0 M EUR {m}"'])
def test_a_marker_stands_in_the_prose_of_the_note(world, note):
    assert "passage_misplaced" in codes(world, note.format(m=mark(ROW, "289,972", "miles")))


def test_a_link_whose_label_begins_with_the_word_is_no_marker(world):
    assert "passage_malformed" not in codes(world, "Lo dice un [dato clave](https://www.ine.es/x).")


def test_a_rule_of_underscores_parts_two_paragraphs(world):
    one = f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles')} dicho."
    text = f"{one}\n___\nComercial 126,6 M EUR {mark(ROW, '126,592', 'miles')}."
    assert inline(text).count(f"[dato: {DOC}, p. 2]") == 2


def test_a_marker_in_a_comment_covers_nothing(world):
    result = check_note(f"Son 290,0 M EUR <!-- {mark(ROW, '289,972', 'miles')} -->.", world)
    assert [f.code for f in result.findings] == ["uncited_number"] and result.counts["passages"] == 0


def test_a_marker_after_a_quotation_left_open_is_misplaced(world):
    for open_ in ("Dijo «que", "Dijo “que", 'Dijo "que'):
        text = f"{open_} las oficinas ingresaron 290,0 M EUR {mark(ROW, '289,972', 'miles')}."
        assert "passage_misplaced" in codes(world, text)


def test_a_marker_inside_a_table_of_the_engine_is_text_of_the_table(world):
    from valor.passages import markers, read

    table = f"<!-- valor-table:x -->\n| a |\n|---|\n| {mark(ROW)} |\n<!-- /valor-table:x -->"
    text = f"Dicho {mark(ROW)}.\n\n{table}\n"
    assert [m.start for m in markers(text)] == [text.index("[dato")]
    tags = [(m.start(), m.end()) for m in re.finditer(r"<!--.*?-->", text)]
    assert len(read(text, tags)[1]) == 1  # its tags are no comments: without them the table would be prose


def test_the_annex_has_no_marker_that_the_page_does_not_print_as_prose(world):
    from valor.passages import annex_html, read

    text = f"Dicho {mark(ROW)}.\n\n`Código {mark('Net debt to value 9.8x')}`\n"
    page = annex_html(read(text, [])[1], {})
    assert ROW in page and "Net debt" not in page


def test_a_marker_in_a_list_or_a_quote_block_is_prose(world):
    assert codes(world, f"- {income()}\n\n> {income()}") == []


def test_a_passage_without_a_figure_supports_a_sentence(world):
    passage = "Net income 289,972 126,592 82,697 37,977 162 1,563 538,963 Other operating income"
    assert codes(world, f"Las oficinas son el mayor negocio. {mark(passage)}") == []
    assert "uncited_number" in codes(world, f"Las oficinas ingresan 290,0 M EUR. {mark(passage)}")
    assert "citation_quote_too_short" in codes(world, f"Son el mayor. {mark('Net income of offices')}")


def only(tmp_path, page):
    """A run whose one document says ``page`` on its page 1."""
    path = tmp_path / "one.txt"
    data = f"{page}\fend".encode()
    path.write_bytes(data)
    entry = {"id": DOC, "kind": "pdf_report", "text_path": str(path),
             "text_sha256": hashlib.sha256(data).hexdigest()}
    return {**run(), "documents": [entry]}


def one(tmp_path, page, figure, printed, scale):
    text = f"Son {figure} {mark(page, printed, scale, 'p. 1')}."
    return codes(only(tmp_path, page), text)


@pytest.mark.parametrize("tail", ["m", "mm", "mn", "mln", "mio", "mill.", " trillion", "tn",
                                  " M€", "M EUR", "MEUR", " MM$"])
def test_a_scale_written_short_beside_the_number_is_read(tmp_path, tail):
    alone = any(c in tail for c in "€$U")  # no currency before the number
    page = f"Rental income 290.0{tail}" if alone else f"Rental income €290.0{tail}"
    written = "290,0 mil USD" if "$" in tail else "290,0 mil EUR"
    assert "passage_source_unit" in one(tmp_path, page, written, "290.0", "miles")


def test_a_k_stuck_to_the_number_is_thousands(tmp_path):
    assert one(tmp_path, "Rental income €290.0k", "290,0 mil EUR", "290.0", "miles") == []
    assert "passage_source_unit" in one(tmp_path, "Rental income €290.0k", "290,0 M EUR", "290.0", "millones")


@pytest.mark.parametrize("page", ["Margin change of 1.5pp", "Margin change of 1.5 percentage points",
                                  "Variación de 1.5 puntos porcentuales"])
def test_percentage_points_are_no_scale_of_the_list(tmp_path, page):
    for figure, scale in (("1,5 %", "%"), ("1,5", "unidades")):
        assert "passage_source_unit" in one(tmp_path, page, figure, "1.5", scale)


@pytest.mark.parametrize("sign", ["<", ">", "~", "≤", "≥", "±"])
def test_a_bound_printed_by_the_source_is_not_lost(tmp_path, sign):
    assert "passage_sign" in one(tmp_path, f"Vacancy rate {sign}5% today", "5 %", "5", "%")


@pytest.mark.parametrize("figure,scale", [("162 %", "%"), ("162x", "veces"), ("162 pb", "puntos básicos")])
def test_a_bare_number_is_not_a_ratio_unless_the_passage_says_so(tmp_path, figure, scale):
    assert "passage_source_unit" in one(tmp_path, "Net income 82, 162, 563", figure, "162", scale)


def test_a_ratio_of_a_column_the_passage_names_passes(tmp_path):
    assert one(tmp_path, "Occupancy (%) offices 94.5 retail", "94,5 %", "94.5", "%") == []


@pytest.mark.parametrize("noun", ["acciones", "empleados"])
def test_money_is_not_counted_as_things(tmp_path, noun):
    page = "Rental income of €290.0 million"
    assert "passage_unit" in one(tmp_path, page, f"290,0 millones de {noun}", "290.0", "millones")


def test_three_figures_of_one_row_print_one_label(world):
    note = (f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles')}, comercial 126,6 M EUR "
            f"{mark(ROW, '126,592', 'miles')} y otra 290 M EUR {mark(ROW, '289,972', 'miles')}.")
    assert codes(world, note) == []
    assert inline(note) == (f"Oficinas 290,0 M EUR [dato:], comercial 126,6 M EUR [dato:] y otra 290 M EUR "
                            f"[dato: {DOC}, p. 2].")


@pytest.mark.parametrize("between", ["\n\n", "\n- ", " [cita: x] ", " [juicio: foso=ninguno] ", "\n## T\n"])
def test_a_label_is_left_out_only_for_the_next_marker_of_the_same_paragraph(between):
    one = mark(ROW, "289,972", "miles")
    assert inline(f"a {one}{between}b {one}").count("[dato:]") == 0


def test_a_label_of_another_page_is_never_left_out():
    text = f"a {mark(ROW, '289,972', 'miles')} b {mark(ROW, '289,972', 'miles', 'p. 3')}"
    assert "[dato:]" not in inline(text)


def test_the_numbers_of_the_annex_are_counted_once_for_each_time_the_page_prints_them(world):
    one = mark(ROW, "289,972", "miles")
    note = f"Oficinas 290,0 M EUR {one}, lo dicho: 290,0 M EUR {one}."
    counted = printed_numbers(note)
    # inline: the two figures and one label; annex: the passage once, its figure once, one label
    assert counted["290,0"] == 3 and counted["289,972"] == 1 and counted["126,592"] == 1


# ---- the page ------------------------------------------------------------------------------------------

def test_the_page_prints_the_labels_and_the_annex_and_check_pdf_owns_every_number(world):
    from test_pdfreport import RUN, note

    from valor.pdfcheck import check_pdf
    from valor.pdfreport import build_html, note_hash, render_pdf

    body = (f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles')} y comercial 126,6 M EUR "
            f"{mark(ROW, '126,592', 'miles')}.\n\nOtra vez 290,0 M EUR {mark(ROW, '289,972', 'miles')}.")
    text = note(body)
    run_ = {**RUN, "documents": world["documents"], "source_names": {DOC: "Cuentas 2025"}}
    checked = check_note(text, run_)
    assert [f for f in checked.findings if f.code.startswith(("passage", "citation"))] == []
    page = build_html(text, run_)
    main = page[page.index("<main>"):]
    head, _, annex = main.partition("Pasajes de donde salen los datos del texto")
    assert "[dato" not in page and "Net income" not in head
    assert head.count("[Cuentas 2025, p. 2]") == 2  # one for each paragraph
    assert annex.count(f"«{ROW}»") == 1 and annex.count("[Cuentas 2025, p. 2]") == 1
    assert "En el texto: 290,0 M EUR (en miles); 126,6 M EUR (en miles)" in annex
    verdict = {"format": "valor-check/1", "ok": True, "note_sha256": note_hash(text), "run_sha256": "a" * 64,
               "printed_numbers": checked.printed, "findings": []}
    found = check_pdf(render_pdf(text, run_), verdict, run_, "a" * 64)
    assert [f for f in found.findings if f.code == "pdf_number_unowned"] == []


def test_the_annex_says_the_declared_scale_and_the_page_it_comes_from(world):
    text, verdict, run_ = printed(world, f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles, p.  2')} y "
                                         f"otra vez 290,0 M EUR {mark(ROW, '289,972', 'miles')}, con 85 % "
                                         f"{mark('La ocupación fue del 85 %', '85', '%')}.")
    from valor.pdfreport import build_html

    page = build_html(text, run_)
    assert "En el texto: 290,0 M EUR (en miles, según p. 2); 290,0 M EUR (en miles)<" in page
    assert "En el texto: 85 %<" in page  # a ratio has no scale
    assert "pdf_number_unowned" not in on_paper(
        world, f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles, p. 2')}.")


def printed(world, body):
    """The note of ``body``, its check and its run, as ``render-pdf`` and ``check-pdf`` take them."""
    from test_pdfreport import RUN, note

    from valor.pdfreport import note_hash

    text = note(body)
    run_ = {**RUN, "documents": world["documents"], "source_names": {DOC: "Cuentas 2025"}}
    checked = check_note(text, run_)
    verdict = {**checked.as_dict(), "ok": True, "findings": [], "note_sha256": note_hash(text),
               "run_sha256": "a" * 64}
    return text, verdict, run_


def on_paper(world, body):
    from valor.pdfcheck import check_pdf
    from valor.pdfreport import render_pdf

    text, verdict, run_ = printed(world, body)
    return [f.code for f in check_pdf(render_pdf(text, run_), verdict, run_, "a" * 64).findings]


@pytest.mark.parametrize("place", ["Item 7. Management's Discussion & Analysis", "Item 7. Sales < 5 and > 3",
                                   'Item 7. The "core" business'])
def test_a_place_with_a_sign_of_html_prints_its_label(world, place):
    from valor.pdfreport import build_html

    text, _, run_ = printed(world, f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles', place)}.")
    page = build_html(text, run_)
    main = page[page.index("<main>"):]
    assert "[dato" not in main and main.count("[Cuentas 2025, Item 7.") == 2  # the prose and the annex


@pytest.mark.parametrize("between", ["  \n", "\\\n", "\n", " "])
@pytest.mark.parametrize("wrap", ["{}", "**{}**"])
def test_equal_answers_are_merged_alike_by_the_check_and_the_page(world, between, wrap):
    one = f"[juicio: fisher.p01=no_lo_se; fuentes: {DOC}]"
    two = f"[juicio: fisher.p02=no_lo_se; fuentes: {DOC}]"
    assert "pdf_number_unowned" not in on_paper(world, f"Dicho.\n\n{one}{between}{wrap.format(two)}")


def test_the_annex_that_is_not_printed_is_a_finding(world, monkeypatch):
    body = f"Oficinas 290,0 M EUR {mark(ROW, '289,972', 'miles')}."
    assert "passages_annex_missing" not in on_paper(world, body)
    monkeypatch.setattr("valor.pdfreport.annex_html", lambda *a: "")
    assert "passages_annex_missing" in on_paper(world, body)
    assert "passages_annex_missing" not in on_paper(world, "Nada que citar.")


def test_a_note_without_passages_prints_no_annex_of_them():
    from test_pdfreport import RUN, note

    from valor.pdfreport import build_html

    assert "Pasajes de donde" not in build_html(note("Texto."), RUN)


def test_the_warning_of_a_quoted_row_is_not_a_failure(world):
    quote = "Net income 289,972 126,592 82,697 37,977 162 1,563 538,963 Other operating income"
    result = check_note(f"Dice «{quote}» [cita: {DOC}, p. 2].", world)
    assert result.ok and [(w.code, w.line) for w in result.warnings] == [("quotation_is_a_row", 1)]
    assert result.as_dict()["warnings"][0]["code"] == "quotation_is_a_row"
    fewer = "Provisions 4,500 5,100 and (7,000 of which) reversed"
    short = check_note(f"Dice «{fewer}» [cita: {DOC}, p. 2].", world)
    assert short.ok and [w.code for w in short.warnings] == ["quotation_not_in_spanish"]  # not a row


# ---- a quotation that is refused says where to look ------------------------------------------------------

def refused(world, quote, place="p. 2"):
    found = check_note(f"Dice «{quote}» [cita: {DOC}, {place}].", world).findings
    return next(f for f in found if f.code.startswith("citation_"))


def test_a_quotation_on_another_page_says_which(world):
    row = "Net income 289,972 126,592 82,697 37,977 162 1,563 538,963 Other operating income"
    found = refused(world, row, "p. 1")
    assert found.code == "citation_quote_elsewhere" and "p. 2" in found.message


def test_a_quotation_not_found_shows_how_far_it_was_and_what_follows(world):
    found = refused(world, "Occupancy rate of offices was 94.5% at closing")
    assert found.code == "citation_quote_not_found"
    assert "occupancy rate of offices" in found.message and "94.5% at closing" in found.message
    follows = found.message.split("there the text goes on: ")[1]
    assert len(follows.strip("«»")) <= 80


def test_a_quotation_with_no_word_in_the_place_says_just_that(world):
    found = refused(world, "zzz yyy xxx www vvv uuu")
    assert found.message == f"the quotation does not occur in {DOC}"


def test_a_refused_passage_says_it_too(world):
    found = check_note(f"290,0 M EUR {mark(ROW, '289,972', 'miles', 'p. 3')}", world).findings
    assert any("p. 2" in f.message and f.code == "citation_quote_elsewhere" for f in found)


def test_a_quotation_of_many_pages_names_five(tmp_path):
    path = tmp_path / "long.txt"
    data = "\f".join(["Portada", *["Net sales of the group"] * 40]).encode()
    path.write_bytes(data)
    world_ = {**run(), "documents": [{"id": DOC, "kind": "pdf_report", "text_path": str(path),
                                      "text_sha256": hashlib.sha256(data).hexdigest()}]}
    (found,) = check_note(f"Dicho {mark('Net sales of the group', place='p. 1')}.", world_).findings
    assert "(it is on p. 2, 3, 4, 5, 6 and 35 more)" in found.message


# ---- judgements in a row ---------------------------------------------------------------------------------

def said(text, labels=None):
    from valor.printrefs import Label, plain

    return plain(text, labels or {DOC: Label("Cuentas 2025")})


def judged(n, value="no_lo_se", tail=""):
    return f"[juicio: fisher.p{n:02d}={value}{tail}]"


def test_equal_answers_in_a_row_print_once_with_their_count_in_words():
    row = "\n".join(judged(n) for n in range(5, 14))
    assert said(row).strip() == "Respuesta: no lo sé (nueve puntos)"
    assert said(f"{judged(1)} {judged(2)}.").strip() == "(Respuesta: no lo sé (dos puntos))."


@pytest.mark.parametrize("between", ["\n\n", " pero ", " , "])
def test_answers_apart_are_not_counted_together(between):
    assert said(f"{judged(1)}{between}{judged(2)}").count("Respuesta: no lo sé") == 2


def test_answers_that_differ_or_other_judgements_are_all_printed():
    assert said(f"{judged(1)} {judged(2, 'si')}").count("Respuesta") == 2
    assert said(f"{judged(1, tail=f'; fuentes: {DOC}')} {judged(2)}").count("Respuesta") == 2
    assert said("[juicio: foso=ninguno] [juicio: foso=ninguno]").count("Foso: ninguno") == 2


# ---- a Fisher point answered may quote its passage with a [dato] ------------------------------------

POINT = f"[juicio: fisher.p02=si; fuentes: {DOC}]"
SAID = "La ocupación es alta " + mark("una ocupación del sesenta por ciento", place="p. 3") + "."


def test_a_verified_passage_in_its_paragraph_supports_a_fisher_point(world):
    assert codes(world, f"{SAID} {POINT}\n") == []
    assert codes(world, f"{POINT} {SAID}\n") == []  # the passage may follow the marker
    assert codes(world, income()[:-1] + f". {POINT}\n") == []  # a passage that prints a figure too


@pytest.mark.parametrize("text", [
    f"{SAID}\n\nLanza productos. {POINT}\n",  # another paragraph
    f"Lanza productos. {POINT}\n",
    f"Lanza <!-- {SAID} --> productos. {POINT}\n",  # the reader does not see it
    "La ocupación es alta " + mark("una ocupación que no está escrita allí", place="p. 3") + f". {POINT}\n",
], ids=["another paragraph", "none", "in a comment", "not in the document"])
def test_no_other_passage_supports_a_fisher_point(world, text):
    assert "fisher_uncited" in codes(world, text)


def test_the_finding_of_an_uncited_fisher_point_names_both_ways(world):
    (finding,) = check_note(f"Lanza productos. {POINT}\n", world).findings
    assert "[cita: ...]" in finding.message and "[dato: ...; «...»]" in finding.message
