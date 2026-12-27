"""``render-note``: references in, anchors and tables out."""

import pytest
from test_references import stubs

from valor.notes import ANCHOR, RenderError, render_note
from valor.references import build_references
from valor.report import sources_tables

TABLE = "<!-- valor-table:summary_figures -->\n**Cifras**\n\n| a | b |\n<!-- /valor-table:summary_figures -->"


def run():
    return {"references": build_references(*stubs()), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"]}


def test_a_reference_becomes_an_anchor_with_the_text_of_the_engine():
    out = render_note("Las ventas fueron {{valor:line.revenue:2023}} en 2023.", run())
    assert out.text == ("Las ventas fueron <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> "
                        "en 2023.")
    assert (out.references, out.refreshed, out.tables) == (1, 0, [])


def test_a_figure_of_today_has_no_year_in_its_anchor():
    out = render_note("PER {{valor:market.per}}.", run())
    assert out.text == "PER <!--valor:market.per-->30,0x Q<!--/valor-->."


def test_the_name_without_namespace_is_written_in_full_in_the_anchor():
    out = render_note("{{valor:revenue:2022}}", run())
    assert out.text == "<!--valor:line.revenue@2022-->100,0 M USD ✓<!--/valor-->"


def test_a_table_placeholder_is_the_table_of_the_run_to_the_letter():
    out = render_note("Antes\n\n{{valor-table:summary_figures}}\n\nDespués", run())
    assert out.text == f"Antes\n\n{TABLE}\n\nDespués" and out.tables == ["summary_figures"]


def test_rendering_a_rendered_note_changes_nothing():
    once = render_note("{{valor:line.revenue:2023}} y {{valor:market.per}}\n{{valor-table:summary_figures}}",
                       run())
    twice = render_note(once.text, run())
    assert twice.text == once.text and twice.references == 0 and twice.refreshed == 2


def test_an_anchor_that_went_stale_is_written_again_from_the_run():
    stale = "<!--valor:line.revenue@2023-->999,0 M USD ✓<!--/valor-->"
    out = render_note(stale, run())
    assert out.text == "<!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->" and out.refreshed == 1


def test_a_pasted_table_is_not_touched_even_if_it_is_not_the_one_of_the_run():
    pasted = TABLE.replace("| a | b |", "| a | c |")
    assert render_note(pasted, run()).text == pasted  # check-note is the one that compares it


def test_every_problem_is_reported_on_its_line_and_none_is_rendered():
    note = ("uno {{valor:line.revenue:2023}}\n"
            "dos {{valor:nothing:2023}}\n"
            "tres {{valor:line.revenue}}\n"
            "cuatro {{valor:line.eps_diluted:2023}}\n"
            "{{valor-table:nope}}\n"
            "seis {{valor:Revenue:2023}}\n"
            "siete {{ valor:line.revenue:2023 }}\n")
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    got = [(i.line, i.code) for i in err.value.issues]
    assert got == [(2, "unknown_reference"), (3, "year_required"), (4, "reference_without_value"),
                   (5, "unknown_table"), (6, "malformed_reference"), (7, "malformed_reference")]
    assert "line 2" in str(err.value)


def test_the_lines_reported_are_those_of_the_note_even_after_a_table_was_inserted():
    note = "{{valor-table:summary_figures}}\n{{valor:nothing:2023}}"
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    assert [i.line for i in err.value.issues] == [2]


def test_an_anchor_is_a_single_line_so_a_stray_close_cannot_swallow_a_paragraph():
    text = "<!--valor:line.revenue@2023-->\n120,0 M USD ✓<!--/valor-->"
    assert not ANCHOR.search(text)


# ---- round 1: near-misses, the shape of the ids, anchors without a close, table markers -------

def issues_of(text, the_run=None):
    with pytest.raises(RenderError) as err:
        render_note(text, the_run or run())
    return [(i.line, i.code) for i in err.value.issues]


@pytest.mark.parametrize("text", [
    "ventas {{valor:line.revenue:2023 fueron altas",  # no close at all, with prose after
    "{{valor:line.revenue:2023",  # no close, end of line
    "ventas {valor:line.revenue:2023} fueron",  # one brace to open
    "{{valor:line.revenue:2023}",  # one brace to close
    "{{Valor:line.revenue:2023}}",  # wrong case
    "{{VALOR:line.revenue:2023}}",
    "{{valor-table:summary_figures",  # the same for the tables
    "{valor-table:summary_figures}",
    "{{valor-table:summary_figures}",
    "{{Valor-table:summary_figures}}",
    "{{valor-table:Summary_Figures}}",
    "una llave doble {{ suelta sin nombre",
    "un cierre }} suelto",
    "ventas {{valor:line.revenue:2023}}} altas",  # a brace too many glued to a good reference
    "ventas {{{valor:line.revenue:2023}} altas",
    "ventas { valor:line.revenue:2023} fueron",  # one brace and a blank before the name (T10 N3)
    "ventas {valor:line.revenue:2023 fueron",  # one brace to open and none to close (T10 N3)
    "x <!--valor:line.revenue@2023 120",  # an anchor opening cut short, no --> on its line (T10 N3)
])
def test_a_near_miss_of_a_placeholder_is_an_error_never_left_in_the_note(text):
    assert issues_of("uno\n" + text + "\ntres\n") == [(2, "malformed_reference")]


def test_a_near_miss_is_not_counted_twice_when_the_reference_is_also_unknown():
    assert issues_of("{{valor:nothing:2023}}\n{valor:nothing:2023}") == [
        (1, "unknown_reference"), (2, "malformed_reference")]


def figure_of(refs, ref_id):
    entry = refs[ref_id]
    for key, cell in entry["values"].items():
        if cell["value"] is not None:
            return (None if not entry["series"] else key), cell
    return None, None  # a figure the stubs leave empty


def test_every_id_of_the_run_is_a_valid_placeholder_and_the_anchor_reads_back_with_the_same_id():
    the_run = run()
    refs = the_run["references"]
    clone = refs["line.revenue"]
    for odd in ("latest.quarter.revenue.current", "x2.y2.z2", "a1b2.c3d4.e5f6.g7"):
        refs[odd] = {**clone, "series": False, "values": {"current": clone["values"]["2023"]}}
    assert any(i.count(".") >= 3 for i in refs) and any(i.split(".")[-1][-1].isdigit() for i in refs)
    for ref_id in refs:
        year, cell = figure_of(refs, ref_id)
        if cell is None:
            continue
        placeholder = "{{valor:" + ref_id + (f":{year}" if year else "") + "}}"
        out = render_note(placeholder, the_run)
        found = ANCHOR.fullmatch(out.text)
        assert found and found[1] == ref_id and found[3] == cell["text"], ref_id


def test_a_year_is_exactly_four_digits():
    for year in ("202", "20233"):
        assert issues_of("{{valor:line.revenue:" + year + "}}") == [(1, "malformed_reference")]


def test_a_table_with_digits_in_its_name_is_inserted():
    the_run = run()
    the_run["tables"]["accounts_bs_2"] = (
        "<!-- valor-table:accounts_bs_2 -->\nx\n<!-- /valor-table:accounts_bs_2 -->")
    the_run["order"].append("accounts_bs_2")
    out = render_note("{{valor-table:accounts_bs_2}}", the_run)
    assert out.tables == ["accounts_bs_2"] and out.text == the_run["tables"]["accounts_bs_2"]


def test_an_anchor_open_without_its_close_is_an_error_and_swallows_nothing():
    note = ("<!--valor:line.revenue@2022-->abc y <!--valor:line.revenue@2023-->120,0 M USD ✓"
            "<!--/valor--> fin")
    assert issues_of(note) == [(1, "malformed_reference")]
    assert issues_of("uno\nhola <!--valor:line.revenue@2023-->120,0 M USD ✓ fin") == [
        (2, "malformed_reference")]


def test_a_close_without_its_open_is_an_error():
    assert issues_of("ventas 120,0 M USD ✓<!--/valor-->") == [(1, "malformed_reference")]


def test_an_anchor_that_cannot_be_refreshed_is_one_issue_not_two():
    assert issues_of("<!--valor:nothing@2023-->1<!--/valor-->") == [(1, "unknown_reference")]


def test_a_table_marker_twice_is_an_error():
    note = "{{valor-table:summary_figures}}\n\n{{valor-table:summary_figures}}\n"
    assert issues_of(note) == [(3, "duplicate_table")]


def test_a_marker_whose_table_is_already_in_the_note_is_an_error():
    assert issues_of(f"{TABLE}\n\n{{{{valor-table:summary_figures}}}}\n") == [
        (len(TABLE.splitlines()) + 2, "duplicate_table")]


def test_a_table_pasted_twice_is_an_error_even_without_a_marker():
    assert issues_of(f"{TABLE}\n\n{TABLE}\n") == [(len(TABLE.splitlines()) + 2, "duplicate_table")]


def test_a_table_marker_must_be_alone_on_its_line():
    assert issues_of("Texto {{valor-table:summary_figures}} más") == [(1, "table_not_alone")]
    assert issues_of("{{valor-table:summary_figures}} más") == [(1, "table_not_alone")]
    assert issues_of("antes {{valor-table:summary_figures}}") == [(1, "table_not_alone")]
    assert render_note("a\n{{valor-table:summary_figures}}\n", run()).tables == ["summary_figures"]
    assert render_note("{{valor-table:summary_figures}}", run()).tables == ["summary_figures"]


def test_the_table_not_alone_message_says_what_is_checked():
    """It checks the line, not blank lines around it: ``a\n{{...}}\nb`` renders (T10 N3)."""
    with pytest.raises(RenderError) as err:
        render_note("{{valor-table:summary_figures}}  \n", run())
    (issue,) = err.value.issues
    assert issue.code == "table_not_alone" and "blank lines" not in issue.message
    assert "nothing before or after it on that line" in issue.message and "trailing" in issue.message
    assert render_note("a\n{{valor-table:summary_figures}}\nb", run()).tables == ["summary_figures"]


def test_the_issue_of_a_near_miss_quotes_all_of_what_was_typed():
    def quoted(text):
        with pytest.raises(RenderError) as err:
            render_note(text, run())
        return [i.text for i in err.value.issues]

    assert quoted("a {valor:line.revenue:2023} b") == ["{valor:line.revenue:2023}"]
    assert quoted("a {{valor:line.revenue:2023} b") == ["{{valor:line.revenue:2023}"]
    assert quoted("a {{valor:line.revenue:2023 b") == ["{{valor:line.revenue:2023 b"]
    assert quoted("a <!--valor:line.revenue@2023-->120 b") == ["<!--valor:line.revenue@2023-->"]


def test_the_line_of_a_near_miss_is_counted_in_the_note_as_it_was_written_after_anchors():
    note = ("{{valor:line.revenue:2022}}\n{{valor:line.revenue:2023}}\n"
            "<!--valor:line.revenue@2022-->1<!--/valor-->\n{valor:line.revenue:2023}\n")
    assert issues_of(note) == [(4, "malformed_reference")]


# ---- the table of sources changes as sources are stored ------------------------------------------------


def cited(count):
    """The run with ``count`` snapshots, and its table of sources (in parts when it is long)."""
    snapshots = [{"id": f"web-{n:012x}", "tier": "C", "kind": "html", "url": f"https://example.com/{n}",
                  "published": "2026-01-01", "fetched_on": "2026-10-22"} for n in range(count)]
    made = run()
    parts = sources_tables([], snapshots)
    made["tables"] |= parts
    made["order"] += list(parts)
    return made, "\n\n".join(parts.values())


@pytest.mark.parametrize("before, after", [(1, 2), (1, 90), (90, 1)])
def test_a_pasted_table_of_sources_is_written_again_from_the_run(before, after):
    _, old = cited(before)
    made, new = cited(after)
    out = render_note(f"Antes\n\n{old}\n\n{TABLE}\n\nDespués {{{{valor:market.per}}}}\n", made)
    assert out.text == f"Antes\n\n{new}\n\n{TABLE}\n\nDespués <!--valor:market.per-->30,0x Q<!--/valor-->\n"
    assert out.tables == [n for n in made["order"] if n.startswith("sources")]
    again = render_note(out.text, made)
    assert again.text == out.text and again.tables == []


def test_parts_of_the_sources_with_text_between_them_are_left_for_check_note():
    _, old = cited(90)
    made, _ = cited(91)
    apart = old.replace("-->\n\n<!--", "-->\n\nUna frase.\n\n<!--", 1)
    assert apart != old
    assert render_note(apart, made).text == apart
