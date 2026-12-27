"""The legend of the marks a run prints (Plan 8, C5): only the marks of the tables, in the order of the
fixed legend, with the Spanish text; the version-2 text of P½; and the run that carries it."""

import json

import pytest
from run_support import World, report_tables

from valor.marks import LEGEND_ES, LEGEND_ES_V2, legend_entries, marks_in_table, split_mark
from valor.runfile import RunFileError, build_run, load_run

# What Apple's tables print, read in them: ✓ (XBRL figures), Q (a quoted price in the price figures), E (an
# estimate in the FCF yield), J (a judged mapping, ROIC), R (a restated year), N (a line a later filing no
# longer reports), M (a ROCE average across a change of basis) and — (a gap). No PDF figure: no P. The old
# rule added P, from the word PER in the Graham table.
PINNED_APPLE = ["✓", "Q", "E", "J", "R", "N", "M", "—"]

TABLE = "\n".join([
    "<!-- valor-table:t -->", "**Cuentas**", "",
    "| Línea | 2022 | 2023 |", "|---|---:|---:|",
    "| Ventas (M USD) | 383.285,0 ✓ | 394.328,0 ✓R |",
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


def test_version_2_adds_the_hand_given_figure_to_p_half_says_j_in_words_and_nothing_else():
    assert list(LEGEND_ES_V2) == list(LEGEND_ES)
    assert LEGEND_ES["J"] == "juicio (override o mapeo por criterio)"  # the printed runs keep it
    assert LEGEND_ES_V2["J"] == ("juicio (una partida clasificada a mano o un criterio aplicado por el motor "
                                 "o por el analista)")
    assert "cifra dada a mano" not in LEGEND_ES["P½"]
    assert LEGEND_ES_V2["P½"] == (LEGEND_ES["P½"]
                                  + ", o cifra dada a mano, citada a una página y comprobada literalmente")
    assert {k: v for k, v in LEGEND_ES_V2.items() if k not in ("P½", "J")} == {
        k: v for k, v in LEGEND_ES.items() if k not in ("P½", "J")}
    (entry,) = [e for e in legend_entries(["| x | 1 P½ |"])]
    assert entry["text"] == LEGEND_ES_V2["P½"]


def test_a_cell_that_prints_the_inconsistent_mark_with_j_explains_those_and_no_p_half():
    """An OFFICIAL_INCONSISTENT cell prints ``✓!J`` and loses the P½ mark: the legend must not list it."""
    entries = legend_entries(["| Caja propia | 5,0 ✓!J |"])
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
    del saved["legend"], saved["template_version"]
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert "legend" not in load_run(run)


def cell(text: str) -> str:
    return f"| Línea | Valor |\n|---|---|\n| Fila | {text} |"


@pytest.mark.parametrize("text, expected", [
    ("PER sobre el BPA medio de 3 años 38,1x Q", {"Q"}),
    ("PER por precio / valor contable: 1.886,8", set()),
    ("Graham: PER no superior a 15", set()),
    ("Ratio 0,9x ✓N; Deuda 78,0 ✓", {"✓", "N"}),
    ("1,0 ✓ / 2,0 Q", {"✓", "Q"}),
    ("-5,0 ✓ [1]", {"✓"}),
    ("5,0 [1] ✓", {"✓"}),
    ("1,0 [12] ✓", {"✓"}),
    ("sin cifra [12] ✓", set()),
    ("1,0 QP¹", {"Q", "P¹"}),
    ("5,0 M USD ✓", set()),
    ("sin cifra [1] ✓", set()),
    ("1,0 C", set()),
    ("2,4 % ✓", {"✓"}),
    ("7,6 % ✓J [2]", {"✓", "J"}),
    ("—", {"—"}),
    ("— (sin juez: retirada)", {"—"}),
    ("12 Precio", set()),
    ("3 Q1", set()),
    ("1,0 ✓G", {"✓", "G"}),
    ("1,0 ✓S", {"✓", "S"}),
    ("1,0 ✓C", {"✓", "C"}),
    ("sin cifra ✓", set()),
])
def test_a_mark_is_read_only_beside_a_figure_or_as_the_dash(text, expected):
    assert marks_in_table(cell(text)) == expected


def test_the_label_of_a_row_is_never_read_for_marks_even_beside_a_digit():
    table = "| Línea | Valor |\n|---|---|\n| Ventas 2024 Q | 1,0 ✓ |"
    assert marks_in_table(table) == {"✓"}


def test_the_apple_legend_is_the_marks_its_tables_print_and_no_pdf_mark(aapl_world: World):
    marks = [e["mark"] for e in aapl_world.run["legend"]]
    assert not {"P", "P½", "P¹"} & set(marks)
    assert marks == PINNED_APPLE


@pytest.mark.parametrize("legend", [[{"text": "x"}], [{"mark": 3, "text": "x"}],
                                    [{"mark": None, "text": "x"}]])
def test_a_legend_entry_without_a_text_mark_is_a_run_file_error(aapl_world, tmp_path, legend):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["legend"] = legend
    run.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(RunFileError, match="legend"):
        load_run(run)


def test_a_version_2_run_without_a_legend_is_refused_and_a_version_1_run_loads(aapl_world, tmp_path):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    del saved["legend"]
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert saved["template_version"] == 2
    with pytest.raises(RunFileError, match="legend.*report-tables"):
        load_run(run)
    for version in (1, None):
        if version is None:
            del saved["template_version"]
        else:
            saved["template_version"] = version
        run.write_text(json.dumps(saved), encoding="utf-8")
        assert "legend" not in load_run(run)


def test_report_tables_answers_the_legend_of_its_run_with_and_without_a_run_file(aapl_world: World):
    assert aapl_world.answer["legend"] == aapl_world.run["legend"] and aapl_world.run["legend"]
    assert report_tables(aapl_world.data_dir)["legend"] == aapl_world.run["legend"]
