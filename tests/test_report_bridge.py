"""The bridge of the annex: from the profit to the normalised FCF, year by year."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from metric_support import facts_of
from test_analysis import company

from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import (
    BLOCK_BUDGET,
    BRIDGE_TEXT,
    BRIDGE_ZEROS_NOTE,
    NOT_TAGGED_TEXT,
    OPERATING_LEASES_TEXT,
    TABLE_ORDER,
    block_lines,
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
                      "Principal de arrendamientos", "Capex de mantenimiento", "FCF normalizado"]
    assert row(table, "Beneficio neto consolidado")[-1].startswith("190,0")
    assert row(table, "Amortizaciones y depreciaciones")[-1].startswith("50,0")
    assert row(table, "Principal de arrendamientos")[-1].startswith("-12,0")
    assert row(table, "Capex de mantenimiento")[-1].startswith("-30,0")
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
    assert row(other, "FCF normalizado")[-1].endswith("[2]")  # the capex of that year is [1]
    assert ("- [2] este año la cifra es «FCF normalizado con todo el capex»: "
            "las anteriores de la lista no tienen cifra") in other


def test_the_fixed_text_is_the_one_of_the_spec_word_for_word_and_closes_the_table():
    table = bridge_tables(world())["fcf_bridge"]
    assert f"- {BRIDGE_TEXT}" in table
    spec = " ".join(SPEC.read_text(encoding="utf-8").split())
    assert " ".join(BRIDGE_TEXT.split()) in spec


def test_the_fixed_text_is_exactly_the_short_one_of_the_ruling():
    assert BRIDGE_TEXT == (
        "El FCF normalizado parte del beneficio contable y se fía de él: no corrige provisiones, cambios "
        "de valor razonable, reestructuraciones ni rebajas de existencias o de clientes, ni el efecto "
        "fiscal de lo que quita (un deterioro deducible deja su ahorro fiscal en la cifra). Solo quita lo"
        " que la empresa etiqueta con un concepto estándar: una plusvalía sin esa etiqueta se queda "
        "dentro. Va después de intereses y se compara con un valor de empresa neto de deuda y de caja: "
        "con deuda la rentabilidad sale algo más baja que sin ella, y con caja neta algo más alta, porque"
        " cuenta intereses de una caja ya descontada. El capex de mantenimiento es una estimación. El "
        "contraste es el FCF de caja, del estado de flujos de efectivo. Cada fila lleva el signo con el "
        "que entra en la suma: una plusvalía resta y una pérdida por una venta suma.")
    assert len(BRIDGE_TEXT) == 829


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
            ("Beneficio neto consolidado", "Capex de mantenimiento", "Principal de arrendamientos",
             "FCF normalizado")] == [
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
    assert row(table, "Capex de mantenimiento")[-1] == "-30,0 ✓E"
    assert row(table, "Amortizaciones y depreciaciones")[-1] == "50,0 Q"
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


# ---- the fix round of the review of Task 12 ---------------------------------------------------------

NINE = ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops", "associates",
        "lease_principal", "capex", "result")
EIGHT_LINES = ("impairments", "impairment_goodwill", "impairment_intangibles", "disposal_gains_assets",
               "disposal_gains_investments", "discontinued_ops", "associates_share", "associates_dividends")


def ten_years_with_other_zeros_each_year():
    years = [str(y) for y in range(2014, 2024)]
    group = {n: {y: cell(1) for y in years} for n in NINE}
    for i, year in enumerate(years):  # the result of year i says a different subset of the lines
        notes = [f"assumed_zero:{EIGHT_LINES[(i + k) % 8]}@{year}" for k in range(4 + i % 4)]
        group["result"][year] = cell(100, notes=notes)
    return {"fiscal_years": [int(y) for y in years], "currency": "USD", "series": {"fcf_bridge": group}}


def test_the_bridge_of_ten_years_with_other_zeros_each_year_is_one_table_that_fits_a_page():
    out = bridge_tables(ten_years_with_other_zeros_each_year())
    assert list(out) == ["fcf_bridge"]
    assert block_lines(out["fcf_bridge"]) <= BLOCK_BUDGET <= 40


def test_the_result_row_does_not_repeat_the_untagged_terms_the_rows_above_already_say():
    notes = ["assumed_zero:impairments@2023", "assumed_zero:associates_dividends@2023"]
    data = by_hand(impairments=cell(0, notes=notes[:1]), associates=cell(0, notes=notes[1:]),
                   result=cell(100, notes=[*notes, "assumed_zero:capex_intangibles@2023",
                                           "assumed_zero:lease_principal_paid@2023"]))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "FCF normalizado")[-1] == "100,0 ✓"
    assert "tratada como 0" not in table


def test_the_result_row_keeps_the_year_note_and_the_lease_warning():
    data = by_hand(result=cell(100, notes=["assumed_zero:impairments@2023", "lease_principal_not_tagged"]))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "FCF normalizado")[-1] == "100,0 ✓ [1]"
    assert ("- [1] principal de arrendamientos financieros sin etiquetar: el balance tiene "
            "arrendamientos financieros y se toma como 0") in table


def test_the_lease_cell_that_prints_not_tagged_carries_the_warning_of_the_note():
    data = by_hand(lease_principal=cell(0, notes=["assumed_zero:lease_principal_paid@2023",
                                                   "lease_principal_not_tagged"]))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Principal de arrendamientos")[-1] == "no etiquetado [1]"
    assert ("- [1] principal de arrendamientos financieros sin etiquetar: el balance tiene "
            "arrendamientos financieros y se toma como 0") in table


def test_a_result_of_exactly_zero_with_assumed_zeros_prints_its_figure_not_not_tagged():
    data = by_hand(result=cell(0, notes=["assumed_zero:impairments@2023"]))
    assert row(bridge_tables(data)["fcf_bridge"], "FCF normalizado")[-1] == "0,0 ✓"


def test_a_row_with_one_line_tagged_and_the_others_not_still_prints_not_tagged_as_said():
    data = by_hand(impairments=cell(0, notes=["assumed_zero:impairment_goodwill@2023"]))
    assert row(bridge_tables(data)["fcf_bridge"], "Deterioros")[-1] == "no etiquetado"


def test_a_zero_the_engine_computed_is_a_figure_that_says_the_note_it_carries():
    data = by_hand(impairments=cell(0, notes=["impairments_inside_da"]),
                   lease_principal=cell(0, mark="✓J", notes=["leases_inside_debt"]))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Deterioros")[-1] == "0,0 ✓ [1]"
    assert row(table, "Principal de arrendamientos")[-1] == "0,0 ✓J [2]"
    assert "- [1] la amortización que se suma ya incluye los deterioros: no se suman otra vez" in table
    assert "- [2] los arrendamientos van dentro de la deuda de la empresa" in table


@pytest.mark.parametrize("which, name", [
    ("fcf_normalised_before_leases", "FCF normalizado antes de arrendamientos"),
    ("fcf_normalised_total_capex", "FCF normalizado con todo el capex"),
    ("fcf_normalised_total_capex_before_leases",
     "FCF normalizado con todo el capex, antes de arrendamientos")])
def test_the_result_names_each_of_the_other_three_figures(which, name):
    table = bridge_tables(by_hand(result=cell(100, which=which)))["fcf_bridge"]
    n = 2 if "total_capex" in which else 1  # the capex of a whole-capex year carries the first note
    assert row(table, "FCF normalizado")[-1] == f"100,0 ✓ [{n}]"
    assert f"- [{n}] este año la cifra es «{name}»: las anteriores de la lista no tienen cifra" in table


@pytest.mark.parametrize("which", ["fcf_normalised_total_capex", "fcf_normalised_total_capex_before_leases"])
def test_the_capex_of_a_year_whose_figure_has_the_whole_capex_says_it_is_all_of_it(which):
    data = by_hand(capex=cell(-30, mark="✓"), result=cell(100, which=which))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Capex de mantenimiento")[-1] == "-30,0 ✓ [1]"
    assert "- [1] este año, todo el capex" in table
    assert row(table, "Principal de arrendamientos")[-1] == "0,0 ✓"  # only the capex row says it


@pytest.mark.parametrize("which", [None, "fcf_normalised", "fcf_normalised_before_leases"])
def test_the_capex_of_a_year_with_the_maintenance_estimate_carries_no_such_note(which):
    data = by_hand(capex=cell(-30, mark="✓E"), result=cell(100, which=which))
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Capex de mantenimiento")[-1] == "-30,0 ✓E"
    assert "este año, todo el capex" not in table


def test_the_bridge_in_a_euro_company_says_euros():
    data = {**by_hand(), "currency": "EUR"}
    assert "**Del beneficio al FCF normalizado (millones de EUR)**" in bridge_tables(data)["fcf_bridge"]


def test_a_year_before_the_first_stored_one_says_there_are_no_accounts_for_it():
    gap = {"value": None, "status": "not_computed", "reason": "insufficient_history:net_profit@2022"}
    data = by_hand(net_profit=cell(100))
    data["fiscal_years"], data["history"] = [2022, 2023], {"first_year": 2023}
    data["series"]["fcf_bridge"]["net_profit"]["2022"] = gap
    table = bridge_tables(data)["fcf_bridge"]
    assert "- [1] no hay cuentas de 2022: la historia guardada es más corta" in table


def number(text):
    return D(text.split()[0].replace(".", "").replace(",", "."))


def test_the_result_row_is_the_cash_table_row_of_the_same_year(aapl_world):
    def figures(table, label):
        line = next(x for x in table.splitlines() if x.startswith(f"| {label} |"))
        return [c.strip().split(" ")[0] for c in line.split("|")[2:-1]]
    tables = aapl_world.run["tables"]
    bridge = figures(tables["fcf_bridge"], "FCF normalizado")
    cash = figures(tables["metrics_cash"], "FCF normalizado")
    compared = [(b, c) for b, c in zip(bridge, cash, strict=True) if c != "—"]
    assert len(compared) >= 5 and all(b == c for b, c in compared)


def test_the_rows_of_every_year_add_up_to_the_result_on_the_production_run(aapl_world):
    table = aapl_world.run["tables"]["fcf_bridge"]
    labels = ["Beneficio neto consolidado", "Amortizaciones y depreciaciones", "Deterioros",
              "Plusvalías por ventas", "Operaciones interrumpidas", "Asociadas",
              "Principal de arrendamientos", "Capex de mantenimiento"]
    checked = 0
    for *terms, result in zip(*[row(table, x) for x in labels], row(table, "FCF normalizado"), strict=True):
        if not result.startswith("—"):
            assert sum(number(t) for t in terms if not t.startswith("no etiquetado")) == number(result)
            checked += 1
    assert checked >= 5


def test_every_row_says_it_enters_the_sum_with_the_sign_it_shows():
    assert BRIDGE_TEXT.endswith(" Cada fila lleva el signo con el que entra en la suma: una plusvalía "
                                "resta y una pérdida por una venta suma.")


# ---- the US operating-lease filer: its «no etiquetado» is not a missing tag (Plan 9, M3) -------------------

US_LEASES_SENTENCE = ("arrendamientos operativos (US GAAP): su coste ya resta en el beneficio y no hay "
                      "principal que quitar")
ZERO_PRINCIPAL = ["assumed_zero:lease_principal_paid@2023"]


def lease_cell_of(standard, notes=ZERO_PRINCIPAL, basis=True):
    data = by_hand(lease_principal=cell(0, notes=notes))
    if basis:
        data["basis"] = {"standard": standard} if standard is not None else {}
    table = bridge_tables(data)["fcf_bridge"]
    return row(table, "Principal de arrendamientos")[-1], table


def test_the_sentence_of_the_us_operating_leases_is_the_one_of_the_brief_word_for_word():
    assert OPERATING_LEASES_TEXT == US_LEASES_SENTENCE


def test_a_us_gaap_filer_with_an_assumed_zero_principal_and_no_finance_lease_note_says_why_it_is_zero():
    shown, table = lease_cell_of("us-gaap")
    assert shown == "no etiquetado [1]"
    assert f"- [1] {US_LEASES_SENTENCE}" in table


def test_a_us_gaap_filer_whose_cell_says_the_finance_leases_are_untagged_keeps_that_warning_alone():
    shown, table = lease_cell_of("us-gaap", notes=[*ZERO_PRINCIPAL, "lease_principal_not_tagged"])
    assert shown == "no etiquetado [1]"
    assert "- [1] principal de arrendamientos financieros sin etiquetar" in table
    assert US_LEASES_SENTENCE not in table


def test_an_ifrs_filer_with_an_assumed_zero_principal_gets_no_us_operating_lease_sentence():
    shown, table = lease_cell_of("ifrs-full")
    assert shown == "no etiquetado"
    assert US_LEASES_SENTENCE not in table


def test_an_analysis_without_basis_gets_no_us_operating_lease_sentence():
    shown, table = lease_cell_of(None, basis=False)
    assert shown == "no etiquetado" and US_LEASES_SENTENCE not in table


def test_an_analysis_whose_basis_names_no_standard_gets_no_us_operating_lease_sentence():
    shown, table = lease_cell_of(None)
    assert shown == "no etiquetado" and US_LEASES_SENTENCE not in table


def test_the_us_operating_lease_sentence_is_for_the_lease_principal_row_alone():
    data = by_hand(associates=cell(0, notes=["assumed_zero:associates_share@2023"]))
    data["basis"] = {"standard": "us-gaap"}
    table = bridge_tables(data)["fcf_bridge"]
    assert row(table, "Asociadas")[-1] == "no etiquetado"
    assert US_LEASES_SENTENCE not in table
