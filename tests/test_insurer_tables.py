"""The tables of an insurer's report (spec of insurers, D and F)."""

from __future__ import annotations

import re
from decimal import Decimal as D

import pytest
from esef_support import LEI
from insurer_support import INSURER, SOLO, YEARS, analysis, record, records
from metric_support import facts_of
from realestate_support import printed
from test_insurer_fetch import fetch, filing
from test_kind_cli import run

from valor import cli, kinds, reasons, report
from valor import insurer as filed
from valor.calc import Grid
from valor.metrics import insurer
from valor.printed import catalogue
from valor.realestate import Kind


def tables(**given):
    found = analysis(**given)
    out = {**report.metrics_tables(found), **report.old_standard_tables(found),
           **report.market_tables(found), **report.printed_tables(found)}
    out["metrics_insurer"] = whole(out)
    return out


def whole(found: dict[str, str]) -> str:
    """The table of the insurer, all its parts together."""
    return "\n".join(text for name, text in found.items() if name.startswith("metrics_insurer"))


def test_the_table_of_the_insurer_has_a_column_for_each_comparable_year():
    text = tables()["metrics_insurer"]
    assert "| Métrica | 2022 | 2023 | 2024 | 2025 |" in text
    for label in ("Margen técnico", "Coste de ese dinero", "Dinero de los asegurados", "Ratio de solvencia"):
        assert f"| {label} |" in text, label


def test_a_general_company_has_no_table_of_insurer():
    found = tables()
    assert "old_standard" not in found
    assert any(name.startswith("printed_measures") for name in found)


def test_an_insurer_is_named_where_a_row_is_left_out_by_rule():
    """The rule table of an insurer is another task's: the line it will need is put in its own words here."""
    line = {"market": report.BY_RULE_LINE.format(rows="PER; VE / EBIT")}
    assert report.named_by_kind(line, analysis()) == {
        "market": "No se muestran, por regla, en una aseguradora: PER; VE / EBIT"}
    assert report.named_by_kind(line, {}) is line


def test_under_the_table_what_the_arithmetic_says_of_the_ratios():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance="net", discounted="yes",
                    accounts="ifrs17", denominator="accounts", other_expenses="out"),
             record("own_funds", 2025, 303, figure="303", **own),
             record("solvency_requirement", 2025, 150, figure="150", **own)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "Ratio combinado 2025: la cifra sale con: reaseguro solo en los costes (sin probar: " in text
    # one formula could not be tried, so none is proven, whatever the tried ones give
    assert "La aritmética no demuestra qué definición usa la empresa (2025)." in text
    said = "no sale de los fondos propios entre el capital obligatorio: impreso 200 %, calculado "
    assert said + "202 %" in text
    extra[1] = record("own_funds", 2025, 301, figure="301", **own)  # 301 / 150 is within the rounding
    assert said not in tables(entries=records(extra=extra))["metrics_insurer"]


def test_a_record_that_replaces_a_tag_is_said_with_both_figures():
    extra = [record("insurance_service_expenses", 2025, 1_200_000_000)]
    text = tables(entries=records(extra=extra), changed={filed.EXPENSES: {2025: 1_160_000_000}})
    assert ("Gastos del servicio de seguro 2025: cuenta la cifra anotada, 1.200,0 millones de EUR; la "
            "etiqueta del informe dice 1.160,0.") in text["metrics_insurer"]


def test_a_ratio_over_a_base_nobody_recorded_is_said_to_be_unproved():
    ratio = record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance="net", discounted="yes",
                   accounts="ifrs17", denominator="own", other_expenses="out")  # its own base, not recorded
    text = tables(entries=records(extra=[ratio]))["metrics_insurer"]
    assert "La aritmética no demuestra qué definición usa la empresa (2025)." in text


def combined(year: int, reinsurance: str = "net"):
    return record("combined_ratio", year, D("0.908"), figure="90.8", reinsurance=reinsurance, discounted="no",
                  accounts="ifrs17", denominator="accounts", other_expenses="out")


def test_a_row_says_its_basis_once_and_a_change_of_basis_year_by_year():
    constant = tables(entries=records(extra=[combined(y) for y in YEARS]))["metrics_insurer"]
    assert "Ratio combinado, 2022-2025: neto de reaseguro en los dos lados; sin descuento" in constant
    assert "Siniestros de años anteriores, 2022-2025: antes de reaseguro" in constant
    assert "Ratio de solvencia, 2022-2025: " in constant  # its date moves each year, its basis does not
    changed = tables(entries=records(extra=[combined(2022, "gross"), combined(2025)]))["metrics_insurer"]
    assert ("Ratio combinado cambia de base y las cifras de bases distintas no se comparan. 2022: bruto de "
            "reaseguro") in changed
    assert ". 2025: neto de reaseguro en los dos lados" in changed


def test_a_solvency_figure_of_another_perimeter_stays_in_the_table_with_its_own():
    header = {**SOLO, "as_of": "2025-12-31"}
    group = {**header, "perimeter": "group"}
    extra = [record("solvency_ratio", 2025, D(2), figure="200", **header),
             record("solvency_ratio_unadjusted", 2025, D("1.5"), **group),
             record("own_funds", 2025, 300, **group), record("solvency_requirement", 2025, 150, **group),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    table = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "150,0 %" in table and "166,7 %" in table
    assert "Solvencia sin medidas transitorias ni de ajuste, 2025: perímetro del grupo" in table
    assert "Solvencia sin el ajuste por impuestos diferidos, 2025: perímetro del grupo" in table


def test_the_unrealised_gains_have_their_row():
    extra = [record("valuation_adjustments", 2025, -40_000_000)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "| Plusvalías y minusvalías no llevadas a resultados dentro del patrimonio |" in text
    assert "-40,0" in text


def test_no_solvency_figure_stands_beside_another_with_no_basis_said():
    """The one without the adjustment is of the group, the printed one of the parent company."""
    group = {**SOLO, "perimeter": "group", "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, **group), record("solvency_requirement", 2025, 150, **group),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "Ratio de solvencia, 2022-2025: perímetro individual, de Aseguradora Ejemplo" in text
    assert "Solvencia sin el ajuste por impuestos diferidos, 2025: perímetro del grupo" in text


def test_under_the_table_the_signs_and_what_2022_is():
    text = tables()["metrics_insurer"]
    assert f"Siniestros de años anteriores, {report.PAST_CLAIMS_SIGN}." in text
    assert report.FIRST_YEAR_NOTE in text
    assert report.RISK_ADJUSTMENT_SIGN not in text  # nobody recorded it
    adjusted = records(extra=[record("risk_adjustment_service_change", 2025, 5, effect="raises")])
    assert report.RISK_ADJUSTMENT_SIGN in tables(entries=adjusted)["metrics_insurer"]


@pytest.mark.parametrize(("expense", "said"), [("21.0", False), ("21.2", True)])
def test_the_two_parts_that_do_not_add_to_the_combined_ratio_are_said(expense, said):
    parts = [record("combined_ratio", 2025, D("0.926"), figure="92.6", reinsurance="net", discounted="no",
                    accounts="ifrs17", denominator="accounts", other_expenses="out"),
             record("loss_ratio", 2025, D("0.716"), figure="71.6"),
             record("expense_ratio", 2025, D(expense) / 100, figure=expense)]
    text = tables(entries=records(extra=parts))["metrics_insurer"]
    assert ("La siniestralidad y los gastos de 2025 suman" in text) is said
    if said:
        assert "suman 92,8 % y el ratio combinado impreso es 92,6 %: no cuadran." in text


def test_a_part_on_another_basis_is_not_added_up():
    parts = [combined(2025), record("loss_ratio", 2025, D("0.5"), figure="50.0", reinsurance="gross"),
             record("expense_ratio", 2025, D("0.2"), figure="20.0")]
    assert "no cuadran" not in tables(entries=records(extra=parts))["metrics_insurer"]


def test_the_loss_and_the_expense_ratios_say_their_base_beside_the_combined():
    parts = [combined(2025), record("loss_ratio", 2025, D("0.55"), figure="55.0", reinsurance="gross"),
             record("expense_ratio", 2025, D("0.22"), figure="22.0", reinsurance="gross")]
    text = tables(entries=records(extra=parts))["metrics_insurer"]
    assert "Siniestralidad, según la empresa, 2025: " in text
    assert "Gastos, según la empresa, 2025: " in text
    said = [line for line in text.splitlines() if line.startswith("- Siniestralidad, según la empresa")]
    assert "bruto" in said[0]


def test_a_date_that_is_not_the_close_of_the_year_is_said():
    other = {**SOLO, "as_of": "2025-06-30"}
    extra = [record("solvency_ratio_unadjusted", 2025, D("1.5"), figure="150", **other)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    lines = {line.split(",")[0]: line for line in text.splitlines() if line.startswith("- Solvencia")
             or line.startswith("- Ratio de solvencia")}
    assert "2025-06-30" in lines["- Solvencia sin medidas transitorias ni de ajuste"]
    assert "-12-31" not in lines["- Ratio de solvencia"]  # the close of each year: the column says it


def test_no_note_is_said_under_both_parts_but_the_one_on_a_column():
    parts = [combined(2025)]
    found = report.metrics_tables(analysis(entries=records(extra=parts)))
    pages = [text for name, text in found.items() if name.startswith("metrics_insurer")]
    assert len(pages) == 2
    first, second = ({line for line in text.splitlines() if line.startswith("- ")
                      and not line.startswith("- [")} for text in pages)
    assert first & second == {f"- {report.FIRST_YEAR_NOTE}"}
    for text in pages:  # and each row keeps its own lines in its part
        for row, line in (("| Ratio combinado", "- Ratio combinado 2025: la cifra"),
                          ("| Siniestros de años anteriores", "- Siniestros de años anteriores, positivo"),
                          ("| Ratio de solvencia |", "- Ratio de solvencia, 2022-2025")):
            assert (row in text) is (line in text), (row, line)


def test_no_screen_of_an_insurer_prints_the_id_of_a_measure():
    gone = ("investment_result", "invested_assets", "insurance_finance_result", "past_claims_estimate",
            "insurance_assets", "hybrid_capital", "non_attributable_expenses", "shares_outstanding",
            "solvency_ratio", "dividends_paid", "reinsurance_assets")
    found = tables(entries=records(without=[(m, y) for m in gone for y in YEARS]))
    text = "\n".join(found.values())
    assert not re.findall(r"«[a-z0-9]+(?:_[a-z0-9]+)+»", text)
    assert "«Resultado de las inversiones»" in text


def test_an_insurer_has_no_sales_rows_and_each_table_says_where_its_revenue_is():
    lines = [{"line_item": item, "statement": "is", "label": label, "unit": "currency", "values": {}}
             for item, label in (("revenue", "Ingresos"), ("ebit", "EBIT"), ("pretax_income", "Antes"))]
    accounts = {"lines": lines, "fiscal_years": YEARS, "currency": "EUR"}
    shown = report.accounts_tables(report.without_sales_lines(accounts, INSURER))["accounts_is"]
    assert "Ingresos;" not in shown and "EBIT" not in shown and report.NO_SALES_NOTE in shown
    assert report.without_sales_lines(accounts, Kind("general", None, None, {}, None)) is accounts
    found = report.metrics_tables(analysis())
    for name in ("metrics_returns", "metrics_growth"):
        assert report.NO_SALES_NOTE in found[name], name
    assert report.NO_SALES_NOTE in report.stability_table(analysis())


def test_the_identity_of_an_insurer_takes_nothing_from_an_enterprise_value():
    identity = {"ev_cash": {"year": 2025, "lines": []}, "concept_changes": {}}
    assert "ev_cash" not in report.without_tagged_identity(identity, INSURER)
    assert "ev_cash" in report.without_tagged_identity(identity, Kind("general", None, None, {}, None))


def old_year(**figures):
    found = {"status": "official", "reason": None, "flags": [], "notes": []}
    gap = {**found, "value": None, "status": "missing", "reason": "not_tagged"}
    return {name: {**found, "value": figures[name]} if name in figures else gap
            for name, *_ in report.OLD_STANDARD_ROWS}


def test_the_years_of_the_old_standard_have_a_table_of_their_own():
    found = analysis()
    found["insurer"]["old_standard"] = {"2021": old_year(earned_premiums="900000000", equity="300000000")}
    text = report.old_standard_tables(found)["old_standard"]
    assert "| Cifra | 2021 |" in text and "| Primas imputadas netas de reaseguro | 900,0" in text
    assert report.OLD_STANDARD_NOTE in text
    assert report.old_standard_tables(analysis()) == {}
    assert report.old_standard_tables({}) == {}


def test_report_tables_of_an_insurer_prints_no_line_of_sales(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setitem(cli.KIND_CHECKS, kinds.INSURER, lambda ctx, company: [])
    # a line of a rule, as a table of the latest period would carry it: it names the insurer too
    monkeypatch.setattr(report, "latest_tables",
                        lambda latest: {"latest_quarter": report.BY_RULE_LINE.format(rows="PER")})
    root = filing(tmp_path)
    assert fetch(capsys, root, "insurer")[0] == 0
    code, out = run(capsys, root, "report-tables", LEI)
    assert code == 0, out
    assert report.NO_SALES_NOTE in out["tables"]["accounts_is"]
    assert any(name.startswith("metrics_insurer") for name in out["tables"])
    assert out["tables"]["latest_quarter"] == "No se muestran, por regla, en una aseguradora: PER"


def test_under_the_old_table_the_combined_ratio_says_its_basis_and_its_page():
    ratio = {**record("combined_ratio", 2021, D("0.95"), figure="95.0", accounts="ifrs4", reinsurance="net"),
             "definition": "gastos y siniestros netos entre primas imputadas", "definition_page": 7}
    ratio["printed"][0]["page"] = 12
    g = Grid(facts_of({"total_equity": [350, 400, 450, 500, 550]}, years=[2021, *YEARS]), (),
             printed=printed(ratio), kind=INSURER, insurance={})
    found = analysis()
    found["insurer"]["old_standard"] = insurer._old_standard(g)
    text = report.old_standard_tables(found)["old_standard"]
    said = [line for line in text.splitlines() if line.startswith("- Ratio combinado 2021")]
    assert said, text
    for part in ("neto", "«gastos y siniestros netos entre primas imputadas» (página 7)", "página 12"):
        assert part in said[0], (part, said[0])


def parts_of_the_ratio(*extra):
    return tables(entries=records(extra=[record("loss_ratio", 2025, D("0.55"), figure="55.0"),
                                         record("expense_ratio", 2025, D("0.22"), figure="22.0"),
                                         *extra]))["metrics_insurer"]


def test_parts_recorded_with_no_basis_carry_that_of_the_combined_ratio():
    text = parts_of_the_ratio(combined(2025))
    assert "- Siniestralidad y gastos, 2025: son partes del ratio combinado y llevan su base." in text
    assert "sin base anotada" not in text


def test_with_no_combined_ratio_of_the_year_the_parts_have_no_basis():
    text = parts_of_the_ratio(combined(2024))
    assert "- Siniestralidad y gastos, 2025: sin base anotada." in text
    assert "son partes del ratio combinado" not in text


@pytest.mark.parametrize(("rows", "line"), [
    (("| Siniestros de años anteriores: cambio", "| Cambio de siniestros anteriores, en puntos"),
     ("- Siniestros de años anteriores, 2022-2025: ",
      f"- Siniestros de años anteriores, {report.PAST_CLAIMS_SIGN}")),
    (("| Siniestralidad, según", "| Gastos, según"), ("- Siniestralidad y gastos, 2025: ",))])
def test_no_cut_of_the_table_parts_a_row_from_its_basis(monkeypatch, rows, line):
    real = report.paged
    found = analysis(entries=records(extra=[combined(2025),
                                            record("loss_ratio", 2025, D("0.55"), figure="55.0"),
                                            record("expense_ratio", 2025, D("0.22"), figure="22.0")]))

    def pages(budget):  # from 16 lines up the two rows fit one page with their notes
        monkeypatch.setattr(report, "paged", lambda *a, **k: real(*a, budget=budget, **k))
        out = report.metrics_tables(found)
        return [text for name, text in out.items() if name.startswith("metrics_insurer")]

    for budget in range(16, 60):
        for text in pages(budget):
            if any(row in text for row in rows):
                assert all(row in text for row in rows), budget
                for said in line:
                    assert text.count(said) == 1, (budget, said)
    monkeypatch.setattr(report, "KEPT_TOGETHER", ())  # and a cut does fall between them if let
    assert any(not any(all(row in text for row in rows) for text in pages(budget))
               for budget in range(16, 60))


def test_figures_of_another_date_are_of_another_basis_not_of_another_perimeter():
    other = {**SOLO, "as_of": "2025-06-30"}
    extra = [record("own_funds", 2025, 300, **SOLO), record("solvency_requirement", 2025, 150, **other),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    text = tables(entries=records(extra=extra))["metrics_insurer"]
    assert "bases distintas" in text and "perímetros distintos" not in text


def test_under_the_old_table_a_ratio_of_the_local_rules_is_shown_and_says_so():
    ratio = record("combined_ratio", 2021, D("0.95"), figure="95.0", accounts="local")
    g = Grid(facts_of({"total_equity": [350, 400, 450, 500, 550]}, years=[2021, *YEARS]), (),
             printed=printed(ratio), kind=INSURER, insurance={})
    found = analysis()
    found["insurer"]["old_standard"] = insurer._old_standard(g)
    text = report.old_standard_tables(found)["old_standard"]
    assert "95,0 %" in text and "- Ratio combinado 2021: norma local" in text


def test_the_hybrid_capital_has_one_name_for_a_bank_and_for_an_insurer():
    assert reasons.name_es("hybrid_capital") == catalogue()["hybrid_capital"].label_es
