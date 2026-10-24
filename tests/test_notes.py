"""``render-note``: references in, anchors and tables out."""

import pytest
from test_references import stubs

from valor.notes import ANCHOR, RenderError, render_note
from valor.references import build_references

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
            "cinco {{valor-table:nope}}\n"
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
