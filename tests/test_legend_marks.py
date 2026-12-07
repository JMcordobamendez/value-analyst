"""The legend of the marks a run prints (Plan 8, C5): only the marks of the tables, in the order of the
fixed legend, with the Spanish text; the version-2 text of P½; and the run that carries it."""

import json

import pytest
from run_support import World

from valor.marks import LEGEND_ES, LEGEND_ES_V2, legend_entries, marks_in_table, split_mark
from valor.runfile import RunFileError, build_run, load_run

TABLE = "\n".join([
    "<!-- valor-table:t -->", "**Cuentas**", "",
    "| Línea | 2022 | 2023 |", "|---|---:|---:|",
    "| Ventas | 383.285,0 M USD ✓ | 394.328,0 M USD ✓R |",
    "| Margen | 12,3 % QP½JE [1] | — [2] |",
    "| Cobertura C | 1,83x ✓! | 5 |",
    "", "- [1] una nota con P, Q y E sueltas", "<!-- /valor-table:t -->"])


def test_the_marks_of_a_table_are_the_whole_words_that_are_marks():
    assert marks_in_table(TABLE) == {"✓", "R", "Q", "P½", "J", "E", "✓!", "—"}


def test_a_lone_letter_the_header_the_unit_and_the_footnotes_are_no_marks():
    assert marks_in_table("| Cobertura C | M | 4 |\n|---|---|---|\n- [1] P Q E") == set()
    assert marks_in_table("") == set()


def test_the_label_of_a_row_is_no_mark_even_when_it_reads_like_one():
    table = "| Ratio | Valor |\n|---|---|\n| PER (BPA 2024) | 20,1x ✓ |\n| PEG | 1,2x |"
    assert marks_in_table(table) == {"✓"}  # PER would be P, E and R, and PEG P, E and G


def test_a_quote_on_a_statement_that_fails_an_identity_explains_both_marks():
    assert [e["mark"] for e in legend_entries(["| Precio | 5 Q! |"])] == ["✓!", "Q"]


def test_the_entries_come_in_the_order_of_the_fixed_legend_with_their_spanish_text():
    entries = legend_entries([TABLE, "| x | 1 P¹ |"])
    assert [e["mark"] for e in entries] == ["✓", "✓!", "Q", "P½", "P¹", "E", "J", "R", "—"]
    assert [e["mark"] for e in entries] == [k for k in LEGEND_ES if k in {e["mark"] for e in entries}]
    assert entries[0] == {"mark": "✓", "text": "XBRL oficial"}
    assert legend_entries(["sin tablas"]) == [] and legend_entries([]) == []


def test_version_2_adds_the_hand_given_figure_to_the_text_of_p_half_and_nothing_else():
    assert list(LEGEND_ES_V2) == list(LEGEND_ES)
    assert "cifra dada a mano" not in LEGEND_ES["P½"]
    assert LEGEND_ES_V2["P½"] == (LEGEND_ES["P½"]
                                  + ", o cifra dada a mano, citada a una página y comprobada literalmente")
    assert {k: v for k, v in LEGEND_ES_V2.items() if k != "P½"} == {
        k: v for k, v in LEGEND_ES.items() if k != "P½"}
    (entry,) = [e for e in legend_entries(["| x | 1 P½ |"])]
    assert entry["text"] == LEGEND_ES_V2["P½"]


def test_a_cell_that_prints_the_inconsistent_mark_with_j_explains_those_and_no_p_half():
    """An OFFICIAL_INCONSISTENT cell prints ``✓!J`` and loses the P½ mark: the legend must not list it."""
    entries = legend_entries(["| Caja propia | 5,0 M USD ✓!J |"])
    assert [e["mark"] for e in entries] == ["✓!", "J"]
    assert "P½" not in {e["mark"] for e in entries}


def test_build_run_writes_the_legend_of_its_tables():
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-12-05", params={},
                      order=["t"], tables={"t": TABLE}, references={}, documents=[], snapshots=[],
                      engine="test")
    assert [e["mark"] for e in built["legend"]][:2] == ["✓", "✓!"] and built["legend"][-1]["mark"] == "—"


def test_apple_run_legend_lists_the_marks_of_its_tables_and_covers_those_of_its_references(
        aapl_world: World):
    run = aapl_world.run
    marks = {e["mark"] for e in run["legend"]}
    assert "✓" in marks and marks <= set(LEGEND_ES)
    in_tables = set().union(*(marks_in_table(t) for t in run["tables"].values()))
    assert marks >= in_tables and (marks - in_tables) <= {"Q", "✓!"}
    assert [e["text"] for e in run["legend"] if e["mark"] == "✓"] == ["XBRL oficial"]
    quoted = {part for ref in run["references"].values() for cell in ref["values"].values()
              for part in split_mark(cell["mark"] or "")}
    assert quoted <= marks, "a figure the note can quote carries a mark no table prints"


@pytest.mark.parametrize("legend", ["x", [1], [{"mark": "✓"}], [{"mark": "✓", "text": 3}], {"mark": "✓"}])
def test_a_run_with_a_damaged_legend_is_a_run_file_error(aapl_world, tmp_path, legend):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["legend"] = legend
    run.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(RunFileError, match="legend"):
        load_run(run)


def test_a_run_without_a_legend_is_still_a_run(aapl_world, tmp_path):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    del saved["legend"]
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert "legend" not in load_run(run)
