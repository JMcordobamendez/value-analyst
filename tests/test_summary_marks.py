"""The key figures print no quality mark beside a figure: one closing line keeps them all, by equal marks
(spec of 2026-12-26, A2)."""

from __future__ import annotations

import pytest
from realestate_support import MERLIN_PRINTED, MIXED
from test_basis_labels import summary_world
from test_keyfigures_real_estate import insur, insur_analysis, merlin_analysis, notes, rows  # noqa: F401
from test_report import analysis_stub, cell

from valor.keyfigures import key_rows
from valor.marks import CELL_MARK, QUALITY_LINE, legend_entries, marks_in_table
from valor.report import summary_figures


def quality(block):
    found = [line for line in notes(block) if line.startswith(QUALITY_LINE)]
    assert len(found) <= 1
    return found[0][len(QUALITY_LINE):] if found else None


def words_of_cells(block):
    return [word for value in rows(block).values() for word in value.split()]


def test_the_line_says_what_it_is():
    assert QUALITY_LINE == "Calidad de cada cifra (la leyenda explica las marcas): "


def test_no_cell_of_the_key_figures_of_a_property_company_has_a_mark():
    page = summary_figures(merlin_analysis())
    assert not [w for w in words_of_cells(page) if CELL_MARK.fullmatch(w) and w != "—"]
    assert rows(page)["Ocupación"] == "95,6 % [7]"


def test_the_closing_line_groups_the_rows_by_equal_marks_in_the_order_they_come():
    assert quality(summary_figures(merlin_analysis())) == (
        "Precio / valor neto, Rentabilidad sobre VE, QP½J; "
        "Deuda / inmuebles, Deuda / resultado operativo, Cobertura de intereses, Deuda a tres años, "
        "Coste de la deuda, Resultado / inmuebles, Ocupación, Acciones diluidas, "
        "Valor neto por acción, P½J")


def test_a_row_with_no_figure_is_not_in_the_line():
    page = summary_figures(merlin_analysis(without=[("occupancy", 2025), ("nav_per_share", 2025)]))
    said = quality(page)
    assert "Ocupación" not in said and "Valor neto por acción" not in said
    assert rows(page)["Ocupación"].startswith("— [")


def test_the_cells_of_a_general_company_have_no_mark_and_the_line_keeps_each_one():
    analysis = summary_world()
    page = summary_figures(analysis)
    assert not [w for w in words_of_cells(page) if CELL_MARK.fullmatch(w) and w != "—"]
    said = {label: group.rsplit(", ", 1)[1] for group in quality(page).split("; ")
            for label in group.rsplit(", ", 1)[0].split(", ")}
    chosen = {c.short: c.cell["mark"] for c in key_rows(analysis) if c.cell and c.cell["value"] is not None}
    assert said == chosen and len(said) > 4


def test_nothing_else_about_a_figure_is_lost():
    analysis = merlin_analysis()
    page = summary_figures(analysis)
    assert rows(page)["Coste medio de la deuda"] == "2,7 % [5]"
    assert "[5] según la empresa" in notes(page)


def test_with_no_figure_at_all_there_is_no_line():
    analysis = analysis_stub()
    analysis["series"], analysis["averages"], analysis["market"]["yields"] = {}, {}, {}
    assert quality(summary_figures(analysis)) is None


def short_labels(analysis):
    return [choice.short for choice in key_rows(analysis)]


@pytest.mark.parametrize("world", ["general", "own_cash", "owner"])
def test_every_row_has_a_short_label_of_its_own_that_the_line_can_list(world):
    analysis = {"general": summary_world, "own_cash": summary_world, "owner": merlin_analysis}[world]()
    if world == "own_cash":
        analysis["market"]["own_cash"] = {"yields": {}, "fiscal_year": 2023}
    found = short_labels(analysis)
    assert all(found) and len(set(found)) == len(found)
    assert not [s for s in found if "," in s or ";" in s]


def test_every_row_of_a_mixed_company_has_a_short_label_of_its_own(insur):  # noqa: F811
    found = short_labels(insur_analysis(insur, kind=MIXED))
    assert all(found) and len(set(found)) == len(found)
    assert not [s for s in found if "," in s or ";" in s]


# ---- the legend ------------------------------------------------------------------------------------

def test_the_legend_reads_the_marks_of_the_line():
    table = f"**T**\n\n| Cifra | Valor |\n|---|---:|\n| A | 1,0 |\n\n- {QUALITY_LINE}A, QP½J; B, C, ✓R"
    assert marks_in_table(table) == {"Q", "P½", "J", "✓", "R"}


def test_no_other_sentence_under_a_table_is_read_for_marks():
    assert marks_in_table("**T**\n\n- Precio: 1,00 EUR, P; PER, Q") == set()


def test_the_legend_of_a_run_is_the_same_with_the_marks_in_the_line():
    page = summary_figures(merlin_analysis(entries=MERLIN_PRINTED))
    # the two rows of the FFO are dashes here, since its terms are not copied
    assert [e["mark"] for e in legend_entries([page])] == ["Q", "P½", "J", "—"]


def test_a_stored_cell_with_its_mark_is_still_read():  # an older run keeps its table as written
    assert marks_in_table("| Cifra | Valor |\n|---|---:|\n| A | 1,0 % ✓J |") == {"✓", "J"}
    assert cell("1", "✓")["mark"] == "✓"
