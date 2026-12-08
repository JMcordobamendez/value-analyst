"""The bridge of the annex: from the profit to the normalised FCF, year by year."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from metric_support import facts_of
from test_analysis import company

from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import (
    BRIDGE_TEXT,
    BRIDGE_ZEROS_NOTE,
    NOT_TAGGED_TEXT,
    TABLE_ORDER,
    bridge_tables,
    table_base,
)

D = Decimal
M = 1_000_000
YEARS = list(range(2014, 2024))
ROOT = Path(__file__).parent.parent
SPEC = ROOT / "docs/superpowers/specs/2026-12-06-value-analyst-plan9-normalised-fcf-design.md"
TEMPLATE = ROOT / "plugin/skills/value-analyst/templates/note.md"


def world():
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10}
    facts = facts_of({k: [v * M for v in vs] for k, vs in lines.items()}, years=YEARS)
    return analyse(company(), facts, None, FxBook({}), today=date(2024, 4, 5))


def row(table, label):
    line = next(x for x in table.splitlines() if x.startswith(f"| {label} |"))
    return [cell.strip() for cell in line.split("|")[2:-1]]


def cell(value, mark="✓", notes=(), which=None):
    out = {"value": D(value) * M, "status": "official", "mark": mark}
    if notes:
        out["notes"] = list(notes)
    if which:
        out["detail"] = {"which": which}
    return out


def by_hand(**rows):
    names = ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops", "associates",
             "lease_principal", "capex", "result")
    return {"fiscal_years": [2023], "currency": "USD",
            "series": {"fcf_bridge": {n: {"2023": rows.get(n, cell(0))} for n in names}}}


def test_the_table_follows_the_figure_from_the_profit_in_the_order_of_the_formula():
    table = bridge_tables(world())["fcf_bridge"]
    assert "**Del beneficio al FCF normalizado" in table
    labels = [x.split("|")[1].strip() for x in table.splitlines() if x.startswith("| ")][1:]
    assert labels == ["Beneficio neto consolidado", "Amortizaciones y depreciaciones", "Deterioros",
                      "Plusvalías por ventas", "Operaciones interrumpidas", "Asociadas",
                      "Principal de arrendamientos", "Capex", "FCF normalizado"]
    assert row(table, "Beneficio neto consolidado")[-1].startswith("190,0")
    assert row(table, "Amortizaciones y depreciaciones")[-1].startswith("50,0")
    assert row(table, "Principal de arrendamientos")[-1].startswith("-12,0")
    assert row(table, "Capex")[-1].startswith("-30,0")
    assert row(table, "FCF normalizado")[-1].startswith("198,0")


def test_the_bridge_prints_not_tagged_for_an_assumed_zero():
    table = bridge_tables(world())["fcf_bridge"]
    for label in ("Deterioros", "Plusvalías por ventas", "Operaciones interrumpidas", "Asociadas"):
        assert row(table, label)[-1] == NOT_TAGGED_TEXT, label  # the filer tags none of them


def test_an_assumed_zero_that_is_not_the_whole_term_is_printed_as_a_number():
    data = by_hand(impairments=cell(5, notes=["assumed_zero:impairment_intangibles@2023"]),
                   associates=cell(0, notes=["assumed_zero:associates_dividends@2023"]),
                   disposal_gains=cell(0))  # a zero the engine computed, not one it put in
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Deterioros")[-1].startswith("5,0")
    assert row(table, "Asociadas")[-1] == NOT_TAGGED_TEXT
    assert row(table, "Plusvalías por ventas")[-1].startswith("0,0")


def test_the_result_says_which_of_the_four_figures_it_is_when_it_is_not_the_first():
    first = bridge_tables(by_hand(result=cell(100, which="fcf_normalised")))["fcf_bridge"]
    other = bridge_tables(by_hand(result=cell(100, which="fcf_normalised_total_capex")))["fcf_bridge"]
    assert "FCF normalizado con todo el capex" not in first
    assert "«FCF normalizado con todo el capex»" in other
    assert row(other, "FCF normalizado")[-1].endswith("[1]")
    assert ("- [1] este año la cifra es «FCF normalizado con todo el capex»: "
            "las anteriores de la lista no tienen cifra") in other


def test_the_fixed_text_is_the_one_of_the_spec_word_for_word_and_closes_the_table():
    table = bridge_tables(world())["fcf_bridge"]
    assert f"- {BRIDGE_TEXT}" in table
    spec = " ".join(SPEC.read_text(encoding="utf-8").split())
    assert " ".join(BRIDGE_TEXT.split()) in spec


def test_the_table_is_in_the_run_order_before_the_unknowns():
    assert TABLE_ORDER.index("fcf_bridge") == TABLE_ORDER.index("unknowns") - 1


def test_an_analysis_without_the_group_has_no_bridge():
    assert bridge_tables({"fiscal_years": [2023], "currency": "USD", "series": {}}) == {}


# ---- what the brief's tests leave open ----------------------------------------------------------------

def test_the_set_of_tables_is_the_bridge_alone_and_the_caption_names_the_unit():
    out = bridge_tables(world())
    assert list(out) == ["fcf_bridge"]
    assert "**Del beneficio al FCF normalizado (millones de USD)**" in out["fcf_bridge"]


def test_the_name_the_cash_table_points_to_is_the_caption_of_the_bridge():
    pointer = ("ajustes que la empresa no etiqueta, tomados como 0: la tabla «Del beneficio al FCF "
               "normalizado» del anexo dice cuáles, año a año")
    assert BRIDGE_ZEROS_NOTE == pointer
    assert "**Del beneficio al FCF normalizado (" in bridge_tables(world())["fcf_bridge"]


def test_the_sentences_and_labels_are_plain_spanish_with_no_engine_code():
    table = bridge_tables(by_hand(result=cell(100, which="fcf_normalised_total_capex")))["fcf_bridge"]
    assert "_" not in table.replace("<!--", "").replace("-->", "").replace("fcf_bridge", "")
    assert "@" not in table
    assert "us-gaap:" not in table and "ifrs-full:" not in table
    assert NOT_TAGGED_TEXT == "no etiquetado"


def test_a_negative_figure_keeps_its_sign_in_every_row():
    data = by_hand(net_profit=cell(-40), capex=cell(-30), lease_principal=cell(-12), result=cell(-7))
    table = bridge_tables(data)["fcf_bridge"]
    assert [row(table, label)[-1].split()[0] for label in
            ("Beneficio neto consolidado", "Capex", "Principal de arrendamientos", "FCF normalizado")] == [
        "-40,0", "-30,0", "-12,0", "-7,0"]


def test_a_tagged_zero_an_assumed_zero_and_a_gap_are_three_different_cells():
    gap = {"value": None, "status": "not_computed", "reason": "missing_input:net_profit@2023"}
    data = by_hand(impairments=cell(0), associates=cell(0, notes=["assumed_zero:associates_dividends@2023"]),
                   disposal_gains=gap)
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Deterioros")[-1] == "0,0 ✓"
    assert row(table, "Asociadas")[-1] == "no etiquetado"
    gone = row(table, "Plusvalías por ventas")[-1]
    assert gone == "— [1]" and "- [1] falta «Beneficio neto consolidado» de 2023" in table


def test_a_figure_with_an_assumed_zero_among_its_parts_says_so_in_a_footnote():
    data = by_hand(impairments=cell(5, notes=["assumed_zero:impairment_intangibles@2023"]))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Deterioros")[-1].startswith("5,0 ✓ [1]")
    assert "- [1] tratada como 0: " in table


def test_marks_and_footnotes_are_those_of_any_other_table():
    data = by_hand(capex=cell(-30, mark="✓E"), da=cell(50, mark="Q"))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Capex")[-1] == "-30,0 ✓E"
    assert row(table, "Amortizaciones y depreciaciones")[-1] == "50,0 Q"
    assert table.startswith("<!-- ") or "fcf_bridge" in table.splitlines()[0]
    assert table_base("fcf_bridge_1") == "fcf_bridge"


def test_the_years_are_the_columns_in_order():
    table = bridge_tables(world())["fcf_bridge"]
    header = next(x for x in table.splitlines() if x.startswith("| Término |"))
    assert header.split("|")[2].strip() == "2014" and header.split("|")[-2].strip() == "2023"
    profit = row(table, "Beneficio neto consolidado")
    assert profit[0].startswith("100,0") and profit[-1].startswith("190,0") and len(profit) == 10


def test_the_template_carries_the_anchor_on_its_own_line_right_before_the_unknowns():
    lines = TEMPLATE.read_text(encoding="utf-8").splitlines()
    assert "{{valor-table:fcf_bridge}}" in lines
    at = lines.index("{{valor-table:fcf_bridge}}")
    assert lines[at + 1] == "" and lines[at + 2] == "{{valor-table:unknowns}}"


def test_the_production_run_prints_the_bridge_before_the_unknowns(aapl_world):
    tables = list(aapl_world.run["tables"])
    names = [table_base(n) for n in tables]
    assert "fcf_bridge" in names
    assert names.index("fcf_bridge") == names.index("unknowns") - 1
    text = "\n".join(t for n, t in aapl_world.run["tables"].items() if table_base(n) == "fcf_bridge")
    assert "Del beneficio al FCF normalizado" in text and "Beneficio neto consolidado" in text
