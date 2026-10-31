"""``check-note``: what the engine gave, what is sourced, what needs no source, and the rest."""

import copy

import pytest
from test_references import stubs

from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.references import build_references

TABLE = ("<!-- valor-table:summary_figures -->\n**Cifras**\n\n| Ventas | 120,0 |\n| EBIT | 30,0 |\n"
         "<!-- /valor-table:summary_figures -->")


def run():
    refs = build_references(*stubs())
    ebit = copy.deepcopy(refs["line.revenue"])  # another line in the same unit: 25 and 30
    ebit["label"] = "EBIT"
    for year, value in (("2022", "25000000"), ("2023", "30000000")):
        ebit["values"][year] = {"value": value, "mark": "✓", "text": f"{int(value) // 10**6},0 M USD ✓",
                                "caveats": [], "reason": None}
    refs["line.ebit"] = ebit
    return {"references": dict(sorted(refs.items())), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"], "engine": "valor test", "as_of": "2026-10-22"}


def anchored(ref_id, year, text):
    where = f"{ref_id}@{year}" if year else ref_id
    return f"<!--valor:{where}-->{text}<!--/valor-->"


def codes(text):
    return [(f.code, f.line, f.token) for f in check_note(text, run()).findings]


def test_a_note_made_of_references_and_words_passes_and_says_what_it_counted():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} y el PER "
              "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
    text = render_note(source, run()).text
    result = check_note(text, run())
    assert result.ok and result.findings == []
    assert result.tables_matched == ["summary_figures"] and result.tables_missing == []
    assert result.counts["anchors"] == 2 and result.counts["tables"] == 1
    assert result.counts["years"] == 1 and result.counts["uncited"] == 0
    assert result.as_dict()["format"] == CHECK_FORMAT and result.as_dict()["ok"] is True
    assert result.note_sha256 == note_hash(text)


def test_an_invented_number_fails_with_its_line():
    assert codes("Hola.\n\nLa empresa gana 4,2 M USD al año.\n") == [("uncited_number", 3, "4,2")]


def test_an_engine_figure_typed_by_hand_fails_even_when_it_is_right():
    assert codes("Las ventas fueron 120,0 M USD en 2023.") == [("uncited_number", 1, "120,0")]


def test_the_right_number_of_another_year_is_named_as_such():
    text = "Ventas: " + anchored("line.revenue", "2023", "100,0 M USD ✓")  # 100,0 is 2022
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_year")
    assert "line.revenue in 2022" in found.message


def test_the_right_number_of_another_line_is_named_as_such():
    text = "EBIT: " + anchored("line.ebit", "2023", "120,0 M USD ✓")  # 120,0 is revenue 2023
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_line")
    assert "line.revenue" in found.message


def test_a_transposed_digit_is_a_wrong_value():
    text = "Ventas: " + anchored("line.revenue", "2023", "210,0 M USD ✓")
    (found,) = check_note(text, run()).findings
    assert found.code == "anchor_value" and "120,0 M USD ✓" in found.message


def test_the_digits_shown_may_be_fewer_but_must_round_to_the_engine():
    ok = "Ventas: " + anchored("line.revenue", "2023", "120 M USD ✓")
    off = "Ventas: " + anchored("line.revenue", "2023", "121 M USD ✓")
    assert check_note(ok, run()).ok
    assert [f.code for f in check_note(off, run()).findings] == ["anchor_value"]


@pytest.mark.parametrize("shown", ["120,0 M USD", "120,0 M EUR ✓", "120,0 ✓", "unas 120,0 M USD ✓"])
def test_the_unit_and_the_mark_of_the_engine_are_part_of_the_figure(shown):
    (found,) = check_note("V " + anchored("line.revenue", "2023", shown), run()).findings
    assert found.code == "anchor_shape"


def test_an_anchor_for_a_figure_the_run_does_not_have_fails():
    for ref, year in (("line.nothing", "2023"), ("line.revenue", "1999"), ("line.eps_diluted", "2023"),
                      ("market.per", "2023"), ("line.revenue", None)):
        found = check_note("x " + anchored(ref, year, "1,0"), run()).findings
        assert [f.code for f in found] == ["anchor_unknown"], (ref, year)


def test_a_figure_too_small_for_its_digits_is_checked_against_its_bound():
    refs = run()
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.0004", text="<0,1 % ✓")
    assert check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.04", text="4,0 % ✓")
    assert not check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok


def test_net_cash_is_shown_without_sign_and_with_its_prefix():
    refs = run()
    cash = {"label": "Caja neta", "kind": "net_millions", "unit": "M USD", "scale": "1000000",
            "series": False, "values": {"current": {"value": "-12000000", "mark": "✓", "reason": None,
                                                     "text": "Caja neta 12,0 M USD ✓", "caveats": []}}}
    refs["references"]["market.net_cash"] = cash
    def check(shown):
        return [f.code for f in check_note("x " + anchored("market.net_cash", None, shown), refs).findings]

    assert check("Caja neta 12,0 M USD ✓") == []
    assert check("Caja neta 12,5 M USD ✓") == ["anchor_value"]
    assert check("12,0 M USD ✓") == ["anchor_shape"]


def test_an_anchor_that_is_not_closed_on_its_line_is_malformed():
    text = "a <!--valor:line.revenue@2023-->120,0 M USD ✓\n<!--/valor--> b"
    # its figure is then nobody's: it is reported as uncited too
    assert [f.code for f in check_note(text, run()).findings] == [
        "anchor_malformed", "uncited_number", "anchor_malformed"]


def test_a_reference_that_was_not_rendered_fails():
    assert codes("Ventas {{valor:line.revenue:2023}}.\nOtra {{valor-table:summary_figures}}") == [
        ("unrendered_reference", 1, "{{valor:line.revenue:2023}}"),
        ("unrendered_reference", 2, "{{valor-table:summary_figures}}")]


def test_a_table_pasted_with_one_changed_character_fails_on_its_line():
    changed = TABLE.replace("| Ventas | 120,0 |", "| Ventas | 120,5 |")
    (found,) = check_note("# Nota\n\n" + changed + "\n", run()).findings
    assert (found.rule, found.code, found.line) == (1, "table_changed", 6)
    assert "| Ventas | 120,0 |" in found.message and found.token == "| Ventas | 120,5 |"


def test_a_table_with_an_extra_or_a_missing_line_fails():
    more = TABLE.replace("| EBIT | 30,0 |\n", "| EBIT | 30,0 |\n| Otra | 1 |\n")
    fewer = TABLE.replace("| EBIT | 30,0 |\n", "")
    assert [f.code for f in check_note(more, run()).findings] == ["table_changed"]
    assert [f.code for f in check_note(fewer, run()).findings] == ["table_changed"]


def test_a_table_that_is_never_closed_fails_and_hides_nothing_after_it():
    text = "<!-- valor-table:summary_figures -->\n**Cifras**\n\nAdemás ganó 99,9 M USD."
    assert [f.code for f in check_note(text, run()).findings] == ["table_unterminated", "uncited_number"]


def test_a_table_opened_again_before_it_is_closed_fails_on_the_first_opening():
    text = "<!-- valor-table:summary_figures -->\nIntro\n" + TABLE
    assert [(f.code, f.line) for f in check_note(text, run()).findings] == [("table_unterminated", 1)]


def test_a_table_closed_but_never_opened_and_a_table_the_run_does_not_have_fail():
    assert [f.code for f in check_note("x\n<!-- /valor-table:summary_figures -->", run()).findings] \
        == ["table_unterminated"]
    other = "<!-- valor-table:nothing -->\n| 1 |\n<!-- /valor-table:nothing -->"
    assert [f.code for f in check_note(other, run()).findings] == ["table_unknown"]


def test_the_tables_of_the_run_that_the_note_does_not_have_are_listed_not_failed():
    result = check_note("Una nota corta.\n", run())
    assert result.ok and result.tables_missing == ["summary_figures"] and result.tables_matched == []


def test_a_table_the_run_requires_cannot_be_left_out_of_the_note():
    required = {**run(), "required": ["summary_figures"]}
    result = check_note("Una nota corta.\n", required)
    assert [(f.code, f.token) for f in result.findings] == [("table_required", "summary_figures")]
    assert check_note(TABLE + "\n", required).ok
    # a table that is there but altered is the changed-table finding, not also a missing one
    changed = TABLE.replace("120,0", "121,0")
    assert [f.code for f in check_note(changed, required).findings] == ["table_changed"]


def test_dates_pages_years_and_the_template_need_no_source():
    text = ("## 2. Foso\n\nEn 2023, el 22 de octubre de 2026 (2026-10-22), según el 10-K, p. 45.\n"
            "Se mide cada uno de 7 criterios del Graham y las 5 fuentes del foso.\n")
    result = check_note(text, run())
    assert result.ok and result.counts["years"] == 2


@pytest.mark.parametrize("text, token", [
    ("Apple cumple los 7 criterios defensivos de Graham.", "7"),  # I2: the count is graham.passed
    ("Apple supera 7 pruebas de Graham.", "7"),
    ("Una deuda de 12B USD.", "12"), ("Subió 30bps.", "30"), ("Subió 15pp.", "15"),
    ("Vendió por 250MM.", "250"), ("Pagó $12K.", "12"),
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", "394.328"),
    ("El ROCE medio es de 7 %.", "7"), ("El margen subió 15 puntos.", "15"),
    ("Ingresos [4500] M€.", "4500"), ("El ROCE fue [42].", "42"),
])
def test_a_figure_cannot_get_past_the_check_by_touching_a_letter_or_borrowing_a_pattern(text, token):
    assert token in [t for _, _, t in codes(text)]


def test_a_picture_and_a_numeric_entity_are_findings_but_not_inside_a_comment():
    assert [c for c, _, _ in codes("![gráfico](http://127.0.0.1:8765/chart.png)\n")] == ["image_not_allowed"]
    assert [c for c, _, _ in codes("![gráfico][ref]\n\n[ref]: http://x.org/c.png\n")] == ["image_not_allowed"]
    found = codes("El ROCE medio fue &#x34;&#x32;,7 % y &#52;&#50;.\n")
    # and the ",7" the PDF prints after the first two is a visible digit that nobody owns
    assert [(c, t) for c, _, t in found] == [
        ("entity_not_allowed", "&#x34;"), ("entity_not_allowed", "&#x32;"), ("entity_not_allowed", "&#52;"),
        ("entity_not_allowed", "&#50;"), ("uncited_number", "7")]
    assert codes("<!-- ![x](y) &#52; -->\nUn [enlace](http://x.org) y AT&T.\n") == []


def test_2050_is_a_year_but_2_050_m_euros_is_an_amount():
    assert check_note("En 2050 se verá.", run()).ok  # round 3: a year needs what may follow one
    assert codes("Deuda de 2.050 M€.") == [("uncited_number", 1, "2.050")]
    assert codes("Compró 1.998 acciones.") == [("uncited_number", 1, "1.998")]


def test_numbers_hidden_in_comments_and_urls_do_not_count_but_do_not_hide_others():
    text = "<!-- borrador 4,2 -->\nVer https://example.com/a/12345 y 7,7 M USD.\n"
    assert codes(text) == [("uncited_number", 2, "7,7")]


def test_an_external_figure_with_its_url_covers_its_own_sentence_only():
    text = ("La cuota es del 31 % según el mercado [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas más.\n")
    result = check_note(text, run())
    assert [(f.code, f.token) for f in result.findings] == [("uncited_number", "12")]
    assert result.counts["external_markers"] == 1 and result.counts["numbers_in_external"] == 1


def test_an_external_url_that_no_snapshot_holds_is_listed_for_the_skill_not_failed():
    text = ("La cuota es del 31 % [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas [externa, no verificada: https://stored.example/y]. "
            "Y 9 más [externa, no verificada: https://example.com/x].\n")
    held = {**run(), "snapshots": [{"id": "web-000000000001", "url": "https://stored.example/y"}]}
    result = check_note(text, held)
    assert result.ok and result.unregistered_urls == ["https://example.com/x"]  # once, in order
    assert result.as_dict()["external_unregistered"] == ["https://example.com/x"]
    assert check_note(text, run()).unregistered_urls == ["https://example.com/x", "https://stored.example/y"]


def test_an_external_marker_covers_the_sentence_it_ends_not_the_one_before_it():
    text = "Tenía 12 tiendas. La cuota es del 31 % [externa, no verificada: https://example.com/x].\n"
    assert [(f.code, f.token) for f in check_note(text, run()).findings] == [("uncited_number", "12")]


def test_an_external_marker_that_is_never_closed_covers_nothing_and_is_a_finding():
    text = ("Ver [externa, no verificada: https://example.com/a\n\nEl ROCE fue 42,7 % y el margen "
            "99,9 %.\n\nfin] ok.\n")
    assert codes(text) == [("external_malformed", 1, "[externa, no verificada: https://example.com/a"),
                           ("uncited_number", 3, "42,7"), ("uncited_number", 3, "99,9")]
    assert codes("Cuota 31 % [externa: https://example.com/a].") == [
        ("external_malformed", 1, "[externa: https://example.com/a]"), ("uncited_number", 1, "31")]


def test_an_external_marker_without_a_url_fails_and_covers_nothing_extra():
    (found,) = [f for f in check_note("Cuota 31 % [externa, no verificada: web].", run()).findings
                if f.rule == 4]
    assert found.code == "external_without_url"


def test_findings_come_in_the_order_of_the_note():
    text = "a 1,5 b\n" + anchored("line.revenue", "2023", "210,0 M USD ✓") + "\nc 2,5\n"
    assert [(f.line, f.code) for f in check_note(text, run()).findings] == [
        (1, "uncited_number"), (2, "anchor_value"), (3, "uncited_number")]


def test_the_hash_is_of_the_text_and_changes_with_a_character():
    assert note_hash("a\n") == note_hash("a\n") != note_hash("b\n")
    assert len(note_hash("a")) == 64
    assert check_note("a", run()).note_sha256 == note_hash("a")


def test_a_figure_inside_an_anchor_is_not_counted_again_as_uncited():
    text = "V " + anchored("line.revenue", "2023", "120,0 M USD ✓")
    result = check_note(text, run())
    assert result.ok and result.counts["uncited"] == 0 and result.counts["anchors"] == 1


def test_a_run_with_a_gap_year_cannot_be_anchored():
    # eps_diluted has no value in 2023 in this run: an anchor to it is unknown, not a crash
    refs = run()
    refs["references"]["line.eps_diluted"]["values"]["2023"] = {
        "value": None, "mark": "—", "text": None, "caveats": [], "reason": "not_tagged"}
    (found,) = check_note("x " + anchored("line.eps_diluted", "2023", "1,6 USD"), refs).findings
    assert found.code == "anchor_unknown" and "not_tagged" in found.message


# ---- 85ab361: nested comments and the numbers the PDF prints ---------------------------------------


def test_a_comment_that_swallows_a_reference_is_a_finding():
    text = render_note("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", run()).text
    # 85ab361 expects only comment_nested and printed == {}. Round 1 reads the note the way the printer
    # pairs comments: the comment ends at the anchor's first -->, so the anchor is claimed and the
    # 87,3 after the anchor's closing tag is printed and has no source. printed says what the PDF prints.
    assert [c for c, _, _ in codes(text)] == ["comment_nested", "uncited_number"]
    assert codes(text)[1][2] == "87,3"
    assert check_note(text, run()).printed == {"120,0": 1, "87,3": 1}


def test_a_comment_that_swallows_a_table_is_a_finding():
    text = f"<!-- borrador\n\n{TABLE}\n\ncon un ROCE del 87,3 % -->\n"
    # 85ab361 expects comment_nested alone; round 1 also flags the 87,3 the printer shows
    found = [(c, t) for c, _, t in codes(text)]
    assert found[0] == ("comment_nested", "<!-- borrador\n\n<!-- valor-table:summary_")
    assert ("uncited_number", "87,3") in found
    assert [c for c, _, _ in codes("<!-- a <!-- b -->\n")] == ["comment_nested"]
    assert codes("<!-- a -->\nTexto <!-- b -->\n") == []


def test_a_marker_inside_a_comment_covers_nothing():
    text = "Margen operativo 45 % <!-- [externa, no verificada: https://example.com/x] -->\n"
    assert codes(text) == [("uncited_number", 1, "45")]
    assert check_note(text, run()).counts["external_markers"] == 0


def test_the_result_counts_the_numbers_the_pdf_prints_and_not_those_of_tags_and_comments():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} (p. 7).\n\n"
              "<!-- nota 99 -->\n\n{{valor-table:summary_figures}}\n")
    result = check_note(render_note(source, run()).text, run())
    assert result.ok
    # 2023 once: the anchor's @2023 is a tag; 120,0 twice (the anchor and the table), 99 not at all
    assert result.printed == {"120,0": 2, "2023": 1, "30,0": 1, "7": 1}
    assert result.as_dict()["printed_numbers"] == result.printed


def test_the_tags_of_a_table_are_not_printed_but_its_rows_are():
    block = "<!-- valor-table:fy_2023 -->\n**Cifras**\n\n| Ventas | 120,0 |\n<!-- /valor-table:fy_2023 -->"
    held = {**run(), "tables": {"fy_2023": block}, "order": ["fy_2023"]}
    assert check_note(block + "\n", held).printed == {"120,0": 1}


def test_printed_numbers_pairs_comments_as_the_printer_does_and_undoes_the_escapes():
    assert printed_numbers("a 1,5 <!-- 2,5 --> b 3\\.5\n") == {"1,5": 1, "3.5": 1}
    # from each <!-- to the first -->: what is left of this one is " 5 -->", and the 5 is printed
    assert printed_numbers("<!-- a <!-- 4 --> 5 -->") == {"5": 1}
    assert printed_numbers("margen -45 % y 45 y +7") == {"45": 2, "7": 1}  # by the digits alone


def test_printed_numbers_reads_what_the_printer_joins_and_drops_what_it_does_not_print():
    # a removed comment joins the digits around it, an escape is undone, a link prints its text and not
    # its destination; an unclosed <!-- is printed, and so is what follows. An entity is printed as it
    # is written (round 3: ``entity`` is off in the printer's parser)
    assert printed_numbers("Vendió 2000<!-- -->2000.") == {"20002000": 1}
    assert printed_numbers("2000\\,2000 y 3&comma;5 y [45 %](https://x.org/a12)") == {
        "2000,2000": 1, "3": 1, "5": 1, "45": 1}
    assert printed_numbers("a <!-- 7") == {"7": 1}
    assert printed_numbers("Son &#52;5.") == {"52": 1, "5": 1}  # check-note flags the entity
    assert printed_numbers("a 1 <!-- 2 -->", unprinted=[]) == {"1": 1, "2": 1}


# ---- one reading of comments: the printer's ------------------------------------------------------


def test_a_comment_cut_short_by_a_url_does_not_hide_what_the_printer_shows():
    text = "<!-- oculto [externa, no verificada: https://x.com/a-->b] 55,5 M USD -->\n"
    result = check_note(text, run())
    assert ("uncited_number", "55,5") in [(f.code, f.token) for f in result.findings]
    assert result.printed == {"55,5": 1}


def test_an_empty_comment_between_two_years_does_not_part_them():
    result = check_note("Entre 2023<!-- -->2024 fin.\n", run())
    assert "uncited_number" in [f.code for f in result.findings]
    assert result.printed == {"20232024": 1}


def test_check_note_refuses_what_the_printer_refuses():
    text = "Antes.\n\n<!-- nota privada\n\n" + TABLE + "\n\nfin -->\n\nDespues.\n"
    assert ("table_in_comment", 3, "<!--") in codes(text)  # on the line of the comment


def test_a_never_closed_comment_is_reported_once():
    found = [code for code, _, _ in codes("Hola <!-- sin cierre\n")]
    assert found.count("comment_unterminated") == 1 and "unclosed_comment" not in found


def test_a_comment_opening_that_only_appears_once_a_comment_is_gone_is_refused():
    assert "unclosed_comment" in [code for code, _, _ in codes("Hola <!<!-- c -->-- fin\n")]


SIGNED = anchored("line.revenue", "2023", "120,0 M USD ✓")


@pytest.mark.parametrize("before", ["-", "\u2212", "+", "\u2013", "\u2014", "\\-", "-**", "+_", "-`",
                                    "fue de -", "(-", "«+"])
def test_a_sign_typed_against_an_anchor_is_a_finding(before):
    """The engine writes the sign of its figure: one typed before the anchor changes it on the page,
    and ``check-pdf`` compares digits alone, so this is the only place that sees it (I1)."""
    text = f"El beneficio de 2023 fue {before}{SIGNED}."
    found = [(f.rule, f.code, f.line) for f in check_note(text, run()).findings]
    assert found == [(2, "anchor_signed", 1)]
    (finding,) = check_note(text, run()).findings
    assert finding.token == before.rstrip("*_`")[-1] + "120,0 M USD ✓"


@pytest.mark.parametrize("before", ["2020-", "a-", "x\u2212", "\u2122-", "_-", "", " - ", "- ",
                                    "Ventas: "])
def test_a_dash_after_a_word_or_a_figure_or_apart_is_not_a_sign(before):
    """The rule of ``numeric_tokens``: a sign stands after something that is not a letter, a digit or
    ``_`` (``2020-`` is a range; ``\u2122`` is the letters TM by NFKC), and glued to the figure."""
    assert check_note(f"Texto {before}{SIGNED}.", run()).ok


def test_a_signed_anchor_says_how_to_fix_it():
    (finding,) = check_note("de -" + SIGNED, run()).findings
    assert finding.token == "-120,0 M USD ✓" and "engine writes the sign" in finding.message


# ---- m8: what render-pdf refuses, check-note refuses with the same code and a line -------------------

def test_a_summary_heading_that_is_not_resumen_is_the_printers_refusal():
    text = "# Apple\n\n## Resumen ejecutivo\n\nTexto.\n\n## Informe\n\nMás texto.\n"
    found = [(f.rule, f.code, f.line) for f in check_note(text, run()).findings]
    assert found == [(6, "note_without_summary", 3)]
    assert check_note(text.replace("Resumen ejecutivo", "Resumen"), run()).ok


def test_the_brackets_of_the_pdf_marks_are_the_printers_refusal():
    text = "# Apple\n\n## Resumen\n\nUn ⟦corchete⟧.\n\n## Informe\n\nTexto.\n"
    found = [(f.rule, f.code, f.line) for f in check_note(text, run()).findings]
    assert found == [(6, "reserved_marker", 5)]


@pytest.mark.parametrize("sentence, token", [
    ("El margen bruto ronda el cuarenta y cuatro por ciento.", "cuarenta y cuatro por ciento"),
    ("La caja neta supera los cincuenta mil millones de dólares.", "cincuenta mil millones de dólares"),
    ("Las ventas crecen un doce % al año.", "doce %"),
    ("Cotiza a veinte veces sus beneficios.", "veinte veces"),
    ("Gana un millón de euros.", "un millón de euros"),
    ("Debe miles de millones.", "miles de millones"),
    ("Subió tres puntos porcentuales.", "tres puntos porcentuales"),
    ("Recompra doscientos millones de acciones.", "doscientos millones"),
    ("Un Margen De Treinta Por Ciento.", "Treinta Por Ciento"),
])
def test_a_magnitude_written_in_words_is_a_figure(sentence, token):
    """Final review I-2: a figure the engine gave, typed in words, is still typed."""
    assert codes(f"# Nota\n\n{sentence}\n") == [("number_in_words", 3, token)]


@pytest.mark.parametrize("sentence", [
    "Tres auditores leen la nota.", "Los quince puntos de Fisher.", "Hay dos clases de acciones.",
    "En cinco años cambió de director.", "Una de cada tres tiendas.", "Lo dijo en dos ocasiones.",
    "Punto uno.", "Vende millones de teléfonos.", "Un cliente fiel.",
])
def test_small_counting_words_stay_free(sentence):
    assert codes(f"# Nota\n\n{sentence}\n") == []


def test_a_magnitude_in_words_is_free_inside_a_quotation_or_an_external_marker():
    marked = ("La cuota es del treinta por ciento [externa, no verificada: https://example.com/cuota].")
    assert codes(f"# Nota\n\n{marked}\n") == []


def test_a_magnitude_in_words_inside_a_table_or_a_comment_is_not_typed():
    from valor.notecheck import NUMBER_WORDS, _magnitude

    assert _magnitude(NUMBER_WORDS.search("unos **cuarenta** por ciento"))
    table = TABLE.replace("| EBIT | 30,0 |", "| EBIT dos veces | 30,0 |")
    tabled = {**run(), "tables": {"summary_figures": table}}
    found = [f.code for f in check_note(f"# Nota\n\n{table}\n", tabled).findings]
    assert "number_in_words" not in found
    hidden = "# Nota\n\nTexto <!-- cuarenta por ciento --> sigue.\n"
    assert [f.code for f in check_note(hidden, run()).findings] == []


def test_the_scale_after_a_number_in_digits_is_that_number_s():
    assert codes("# Nota\n\nGastará 1,2 mil millones.\n") == [("uncited_number", 3, "1,2")]
    assert codes("# Nota\n\nGastará mil millones.\n") == [("number_in_words", 3, "mil millones")]
