"""The ways the first review got an invented figure past ``check-note``, each one closed (fix round 1).

The barrier is default-deny: the note is read as the printer shows it (comments removed, no invisible
characters, superscripts and circled digits as digits, Markdown escapes and entities undone), every run
of digits in it is a number, and only narrow, exact patterns free one.
"""

import time

import pytest
from test_notecheck import anchored, codes, run

from valor.notecheck import check_note


def flagged(text, the_run=None):
    """The tokens of ``text`` that fail as numbers without a source."""
    return [f.token for f in check_note(text, the_run or run()).findings if f.code == "uncited_number"]


# ---- C-1, I-1, I-2: nothing next to the digits hides them ----------------------------------------


@pytest.mark.parametrize("text, token", [
    ("El ROCE fue _45 %_ ahora.", "45"), ("El ROCE fue __45 %__ ahora.", "45"), ("Es (_45_).", "45"),
    ("El ROCE_45 es alto.", "45"),
    ("El margen es .5 % ahora.", "5"), ("Total.450 M€ ahora.", "450"), ("Total,450 millones ahora.", "450"),
    ("El margen es ,5 %", "5"),
    ("Cotiza a x25 beneficios.", "25"), ("Pagó USD450 en total.", "450"), ("Pagó EUR450.", "450"),
    ("ROCE45 en total.", "45"), ("El ROCE-45 % es alto.", "45"),
    ("Deuda de 450-M€.", "450"), ("Deuda de 450-MM.", "450"), ("Deuda de 45-B USD.", "45"),
    ("Ventas 450-K.", "450"),
])
def test_a_figure_touching_an_underscore_a_dot_or_a_letter_is_still_checked(text, token):
    assert flagged(text) == [token]


@pytest.mark.parametrize("text", ["Según el 10-K de 2023 y la 20-F, en el Q3 y tras la COVID-19."])
def test_the_names_of_forms_quarters_and_the_pandemic_still_pass(text):
    assert check_note(text, run()).ok


# ---- I-3: a year has no unit, no currency and no magnitude on either side ------------------------


@pytest.mark.parametrize("text", [
    "Deuda de 2050 M€.", "Deuda de 2050 M€.", "Deuda de 2050  M€.", "Deuda de 2050\nM€.",
    "Deuda de 2050 **M€**.", "Deuda de **2050** M€.", "Deuda de 2050 m€.", "Deuda de 2050 MM.",
    "Deuda de 2050 Mn.", "Deuda de 2050 million.", "Deuda de 2050 millón.", "Deuda de 2050 Millones.",
    "Deuda de 2050 billones.", "Deuda de 2050 euros.", "Deuda de 2050 dólares.", "Subió 2050 por ciento.",
    "Subió 2050 pb.", "Deuda de 2050 BN.", "Deuda de 2000K.", "Deuda de 2000B.", "Deuda de 2000MM.",
    "Subió 2000bps.", "Cotiza a 2000×.", "Pagó $2000.", "Pagó €2050.", "Pagó EUR 2000.", "Pagó USD2000.",
    "Tiene 2050 empleados.", "Compró 2000 acciones.", "Subió 2000 puntos.",
])
def test_an_amount_between_1990_and_2100_is_not_a_year(text):
    assert len(flagged(text)) == 1


def test_a_year_in_prose_still_needs_no_source():
    assert check_note("En 2023, entre 2022 y 2023 (2024), del 2022-2023 al 2025.\n", run()).ok


# ---- I-4, I-5: the external marker -----------------------------------------------------------------


def test_an_external_marker_inside_a_comment_covers_nothing():
    text = "Ganó 4,2 M€ <!-- [externa, no verificada: https://example.com/x] -->\n"
    result = check_note(text, run())
    assert [(f.code, f.token) for f in result.findings] == [("uncited_number", "4,2")]
    assert result.counts["external_markers"] == 0 and result.unregistered_urls == []


def test_a_misspelt_external_marker_inside_a_comment_is_not_a_finding():
    assert check_note("Hola <!-- [externa: x] -->.\n", run()).ok


@pytest.mark.parametrize("body", [
    "https://example.com/x ventas 4500 M€ y ROCE 45 %", "https://example.com/x 45", "45 https://example.com/x",
    "http://x", "http://a", "https://", "https://example.com/x https://example.com/y",
])
def test_the_body_of_an_external_marker_is_one_url_and_nothing_else(body):
    text = f"La cuota es del 31 % [externa, no verificada: {body}].\n"
    result = check_note(text, run())
    assert "external_malformed" in [f.code for f in result.findings]
    assert "31" in flagged(text)  # a malformed marker covers nothing
    assert result.counts["numbers_in_external"] == 0


def test_an_external_url_with_parentheses_is_read_whole():
    url = "https://es.wikipedia.org/wiki/X_(y)"
    held = {**run(), "snapshots": [{"id": "web-000000000001", "url": url}]}
    result = check_note(f"La cuota es del 31 % [externa, no verificada: {url}].\n", held)
    assert result.ok and result.unregistered_urls == []
    assert check_note(f"Cuota 31 % [externa, no verificada: {url}].\n", run()).unregistered_urls == [url]


def test_an_external_marker_covers_its_own_line_only():
    text = "Tenía 12 tiendas\ny la cuota es del 31 % [externa, no verificada: https://example.com/x].\n"
    assert flagged(text) == ["12"]


def test_a_thousands_dot_does_not_end_the_sentence_an_external_marker_covers():
    text = "Las ventas fueron 4.500 M€ [externa, no verificada: https://example.com/x].\n"
    result = check_note(text, run())
    assert result.ok and result.counts["numbers_in_external"] == 1


# ---- I-6: the "<0,1" bound ------------------------------------------------------------------------


def tiny(value):
    the_run = run()
    the_run["references"]["avg.roce.last5"]["values"]["current"].update(
        value=value, text=("-" if value.startswith("-") else "") + "<0,1 % ✓")
    return the_run


@pytest.mark.parametrize("shown", ["<9,9 % ✓", "<0,5 % ✓", "<0,9 % ✓", "<9 % ✓", "<5 % ✓", "<0,0 % ✓",
                                   "<1 % ✓", "<0,10 % ✓", "-<0,1 % ✓", "−<0,1 % ✓", "0,0 % ✓", "0 % ✓"])
def test_a_bound_is_the_one_the_engine_wrote_and_keeps_its_sign(shown):
    (found,) = check_note("x " + anchored("avg.roce.last5", None, shown), tiny("0.0004")).findings
    assert found.code in {"anchor_value", "anchor_wrong_line", "anchor_wrong_year"}


def test_a_negative_figure_below_its_digits_is_minus_its_bound():
    negative = tiny("-0.0004")
    assert check_note("x " + anchored("avg.roce.last5", None, "−<0,1 % ✓"), negative).ok  # not the text
    assert check_note("x " + anchored("avg.roce.last5", None, "- < 0,1 % ✓"), negative).ok
    assert [f.code for f in check_note("x " + anchored("avg.roce.last5", None, "< 0,1 % ✓"),
                                       negative).findings] == ["anchor_value"]


def test_a_run_whose_bound_does_not_fit_its_value_is_not_trusted():
    for value in ("0.04", "0"):  # the text says "<0,1 %", the value says 4 % or nothing
        assert not check_note("x " + anchored("avg.roce.last5", None, "< 0,1 % ✓"), tiny(value)).ok


def test_an_anchored_number_written_no_known_way_is_a_shape_error():
    (found,) = check_note("x " + anchored("line.revenue", "2023", "1.2,0 M USD ✓"), run()).findings
    assert found.code == "anchor_shape"


def test_the_engine_bound_still_passes():
    # written with a space, so it is read and compared rather than taken as the engine's text
    assert check_note("x " + anchored("avg.roce.last5", None, "< 0,1 % ✓"), tiny("0.0004")).ok
    assert check_note("x " + anchored("avg.roce.last5", None, "0,04 % ✓"), tiny("0.0004")).ok


# ---- I-7, I-8: digits the printer shows that the old reading did not -------------------------------


@pytest.mark.parametrize("text, token", [
    ("Vendió ⁴⁵ unidades.", "45"), ("Hay ④⑤ casos.", "45"), ("Hay ❶ caso.", "1"),
    ("Vendió 2000<!-- -->2000 unidades.", "20002000"), ("Vendió 2000​2000 unidades.", "20002000"),
    ("Vendió 2000⁠ 2000.", "2000"), ("Vendió 2000\\,2000.", "2000,2000"),
    ("Vendió 2000[2000](https://example.com) unidades.", "20002000"),
    ("Vendió 2000[2000][r] unidades.\n\n[r]: https://example.com\n", "20002000"),
    ("Vendió 2000[2000] unidades.\n\n[2000]: https://example.com\n", "20002000"),
    ("Vendió 2000**2000** unidades.", "20002000"), ("Vendió 2000`2000` unidades.", "20002000"),
])
def test_what_the_printer_joins_or_shows_is_read_as_it_prints(text, token):
    # round 3: a word joiner is dropped, so "2000 2000." is read, and a year needs what may follow one
    assert token in flagged(text)


# Round 3: the printer does not decode an entity (``entity`` is off in ``pdfreport._md``): the PDF shows
# "2000&comma;2000", not "2000,2000". The entity is a finding of its own, whatever it spells.
@pytest.mark.parametrize("text, entity", [("Vendió 2000&comma;2000.", "&comma;"),
                                          ("Vendió 2000&period;5.", "&period;"),
                                          ("Cayó &frac12; del total.", "&frac12;")])
def test_an_entity_is_a_finding_and_is_not_read_as_what_it_spells(text, entity):
    result = check_note(text, run())
    assert not result.ok and ("entity_not_allowed", entity) in [(f.code, f.token) for f in result.findings]


def test_a_vulgar_fraction_is_a_number():
    assert flagged("Cayó ¾ del total.") == ["3", "4"]


def test_a_year_glued_to_the_figure_of_an_anchor_is_a_number_nobody_checked():
    text = "Vendió 2000" + anchored("line.revenue", "2023", "120,0 M USD ✓") + " ahora.\n"
    (found,) = check_note(text, run()).findings
    assert (found.code, found.token, found.line) == ("uncited_number", "2000120,0", 1)
    assert "joined" in found.message
    after = anchored("line.ebit", "2023", "30,0 M USD ✓") + anchored("line.ebit", "2022", "25,0 M USD ✓")
    assert check_note("Dos anclas seguidas " + after + ".\n", run()).ok  # the unit and the mark part them
    glued = anchored("graham.passed", None, "3") + anchored("graham.of", None, "7")
    assert flagged("Pasa " + glued + " pruebas.\n") == ["37"]


def test_a_figure_inside_an_anchor_is_still_its_own():
    assert check_note("Las ventas " + anchored("line.revenue", "2023", "120,0 M USD ✓") + ".", run()).ok


# ---- I-9: each pattern frees only a plausible value -------------------------------------------------


@pytest.mark.parametrize("text, token", [
    ("Vendió p. 450 unidades.", "450"), ("Una parte 45 % más.", "45"), ("La nota 45 % más.", "45"),
    ("Subió 30º grados.", "30"), ("Subió 45er.", "45"), ("Ganó 99/99/9999.", "9999"),
    ("Ganó 4500-12-34.", "4500"),
    ("El 99 de marzo.", "99"),
])
def test_a_pattern_does_not_free_a_value_it_could_not_be(text, token):
    assert token in flagged(text)


# Round 3: "42." and "99)" open an ordered list, and the PDF numbers it from 1: it is not a figure but
# a numbering the page does not show (``test_check_printed``).
@pytest.mark.parametrize("text, token", [("42. Vendió algo.", "42"), ("99) Vendió algo.", "99")])
def test_a_list_that_does_not_start_at_one_is_a_finding(text, token):
    assert [(f.code, f.token) for f in check_note(text, run()).findings] == [("list_numbering", token)]


def test_the_patterns_still_free_what_they_name():
    text = ("## 2. Foso\n\n1. Primero, p. 45 y págs. 3-4, el 31 de marzo (2023-03-31, 31/03/2023).\n"
            "2. Item 1A, Nota 12, el 1.º y el 3.er año.\n")
    result = check_note(text, run())
    # 15: the "1." and "2." of the list are the printer's numbering, not figures (round 3)
    assert result.ok and result.counts["numbers_allowed_by_pattern"] == 15


# ---- M-2: names with digits that are not on the list stay numbers --------------------------------


@pytest.mark.parametrize("text, token", [("El S&P 500 subió.", "500"), ("La empresa 3M gana.", "3"),
                                         ("Cotiza como 7203.T en Tokio.", "7203"), ("El iPhone 15.", "15")])
def test_a_name_with_digits_off_the_list_is_flagged_and_can_be_marked_external(text, token):
    assert flagged(text) == [token]
    marked = text.rstrip(".") + " [externa, no verificada: https://example.com/x].\n"
    assert check_note(marked, run()).ok


# ---- M-6 and the unclosed comment ------------------------------------------------------------------


def test_an_unclosed_comment_is_a_finding_and_hides_nothing():
    text = "Hola.\n<!-- borrador\nLas ventas fueron 4,2 M€.\n"
    assert codes(text) == [("comment_unterminated", 2, "<!--"), ("uncited_number", 3, "4,2")]


def test_a_comment_closed_after_an_unclosed_one_is_paired_as_the_printer_pairs_it():
    assert codes("a <!-- x <!-- 4,2 --> b 7,7 <!-- c\n") == [
        ("comment_unterminated", 1, "<!--"), ("comment_nested", 1, "<!-- x <!-- 4,2 -->"),
        ("uncited_number", 1, "7,7")]


def test_the_live_text_has_no_unclosed_comment_left_for_a_later_pass_to_scan():
    # Task 13 pairs comments on the live text with COMMENT: with no unclosed opener left there, that
    # costs what the note's length costs. Told by what is left, not by a clock: every opener after the
    # first unclosed one is blanked, so only the closed comment's opener remains
    from valor.notecheck import COMMENT, _Text
    live = _Text("a <!-- b --> c <!-- d <!-- e\n" + "<!-- x\n" * 10000)
    assert live.live().count("<!--") == 1
    assert [m[0] for m in COMMENT.finditer(live.live())] == ["<!-- b -->"]


def test_many_unclosed_comments_take_linear_time():
    text = "<!-- x\n" * 10000
    started = time.perf_counter()
    result = check_note(text, run())
    assert time.perf_counter() - started < 30  # quadratic: minutes; linear: about two seconds
    assert [f.code for f in result.findings] == ["comment_unterminated"]


# ---- M-1: the details the first suite did not pin ---------------------------------------------------


def test_net_cash_with_fewer_digits_is_compared_without_its_sign():
    refs = run()
    refs["references"]["market.net_cash"] = {
        "label": "Caja neta", "kind": "net_millions", "unit": "M USD", "scale": "1000000", "series": False,
        "values": {"current": {"value": "-12000000", "mark": "✓", "reason": None,
                               "text": "Caja neta 12,0 M USD ✓", "caveats": []}}}
    assert check_note("x " + anchored("market.net_cash", None, "Caja neta 12 M USD ✓"), refs).ok


def test_a_unicode_minus_is_a_sign_in_an_anchor():
    refs = run()
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="-0.125", text="-12,5 % ✓")
    assert check_note("x " + anchored("avg.roce.last5", None, "−12,5 % ✓"), refs).ok
    assert not check_note("x " + anchored("avg.roce.last5", None, "12,5 % ✓"), refs).ok


def test_the_counts_and_the_run_it_was_checked_against_are_in_the_result():
    result = check_note("## 2. Foso\nEn 2023 y el 31 de marzo.\n", run())
    assert result.counts["numbers_allowed_by_pattern"] == 2 and result.counts["years"] == 1
    saved = result.as_dict()
    assert saved["engine"] == "valor test" and saved["run_as_of"] == "2026-10-22"


def test_findings_of_one_line_come_in_the_order_of_the_rules():
    required = {**run(), "required": ["summary_figures"]}
    found = check_note("{{valor:line.revenue:2023}}\n", required).findings
    assert [(f.line, f.rule, f.code) for f in found] == [
        (1, 1, "table_required"), (1, 2, "unrendered_reference")]


def test_a_table_pasted_twice_is_matched_once_and_is_a_finding():
    """``check-pdf`` finds a table by its anchor and sees only the first copy, so the second is the
    ``duplicate_table`` that ``render-note`` already refuses (m6)."""
    from test_notecheck import TABLE
    lines = len(TABLE.splitlines())
    result = check_note(TABLE + "\n\n" + TABLE + "\n", run())
    assert result.tables_matched == ["summary_figures"]
    assert [(f.rule, f.code, f.line, f.token) for f in result.findings] == [
        (1, "duplicate_table", lines + 2, "summary_figures")]
    changed = TABLE + "\n\n" + TABLE.replace("120,0", "121,0") + "\n"  # a second copy, altered
    assert {f.code for f in check_note(changed, run()).findings} == {"duplicate_table", "table_changed"}


# ---- M-3, M-4: the command ---------------------------------------------------------------------------


def run_check(note, run_path, tmp_path):
    from valor.cli import main
    return main(["check-note", str(note), str(run_path)], env={"VALOR_DATA_DIR": str(tmp_path / "no-store")})


@pytest.mark.parametrize("missing", ["engine", "as_of", "tables", "order", "references"])
def test_a_run_file_without_one_of_its_parts_is_a_run_file_error(missing, tmp_path, capsys):
    import json
    note = tmp_path / "n.md"
    note.write_text("Hola.\n", encoding="utf-8")
    whole = {"format": "valor-run/1", **{k: v for k, v in run().items()}}
    del whole[missing]
    run_path = tmp_path / "r.json"
    run_path.write_text(json.dumps(whole), encoding="utf-8")
    assert run_check(note, run_path, tmp_path) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["error"] == "run_file" and missing in out["message"]
    assert not (tmp_path / "r.check.json").exists()


def test_the_hash_saved_is_of_the_run_that_was_read(tmp_path, capsys, monkeypatch):
    import json

    import valor.cli
    note = tmp_path / "n.md"
    note.write_text("Hola.\n", encoding="utf-8")
    run_path = tmp_path / "r.json"
    run_path.write_text(json.dumps({"format": "valor-run/1", **run()}), encoding="utf-8")
    real = valor.cli.load_run

    def load_then_change(path):
        loaded = real(path)
        path.write_text(json.dumps({"format": "valor-run/1", **run(), "engine": "another"}), encoding="utf-8")
        return loaded

    monkeypatch.setattr(valor.cli, "load_run", load_then_change)
    assert run_check(note, run_path, tmp_path) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert not (tmp_path / "r.check.json").exists()


def test_a_comment_before_an_external_marker_does_not_hide_the_marker():
    note = "<!-- nota --> Ganó 4,2 M€ [externa, no verificada: https://example.com/a].\n"
    assert check_note(note, run()).ok


def test_the_definition_of_a_reference_link_is_not_printed():
    # the printer hides "[3]: url"; its [3] is the footnote line, the [3] of the text is a link to it
    assert flagged("Ver [3].\n\n[3]: https://example.com/a\n") == ["3"]


def test_what_one_claim_holds_is_reported_once():
    assert [c for c, _, _ in codes("Ver {{valor:x&#52;}}.")] == ["unrendered_reference"]


def test_a_long_line_of_unclosed_anchors_takes_linear_time():
    from valor.notes import ANCHOR
    line = "<!--valor:line.revenue-->x " * 8000
    started = time.perf_counter()
    assert list(ANCHOR.finditer(line)) == []
    assert time.perf_counter() - started < 10  # quadratic: minutes; linear: a hundredth of this


def test_an_anchor_ends_at_its_own_closing_tag_and_holds_no_comment():
    from valor.notes import ANCHOR
    text = "<!--valor:line.revenue-->a<!--valor:line.ebit-->120,0 M USD ✓<!--/valor-->"
    assert [m[1] for m in ANCHOR.finditer(text)] == ["line.ebit"]
