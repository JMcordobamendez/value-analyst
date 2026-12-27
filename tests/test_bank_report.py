"""A bank from its stored figures to the tables of the report: the first page, the series, what is not shown
by rule, the fixed sentences and Graham."""

from __future__ import annotations

import re
from datetime import date

import pytest
from bank_support import BANK, YEARS, lines, qualifiers_of, record, records, tagged
from metric_support import facts_of
from realestate_support import printed

from valor import report
from valor.analysis import analyse
from valor.banktags import HELD_FOR_SALE
from valor.fx import FxBook
from valor.metrics import bank
from valor.metrics.graham import graham
from valor.references import build_references
from valor.store import Company

TODAY = date(2026, 12, 27)


def company(entries=None, raw=None):
    kept = records() if entries is None else entries
    detail = {"kind": BANK.as_dict(), "printed_measures": printed(*kept),
              "bank": tagged() if raw is None else raw}
    return Company("lei:BANK", "Banco de prueba", currency="EUR", accounting_standard="ifrs-full",
                   detail=detail)


def answers(firm, chart_lines=None, years=YEARS):
    facts = facts_of(chart_lines or lines(), years=years)
    return (analyse(firm, facts, None, FxBook({}), today=TODAY),
            graham(firm, facts, None, FxBook({}), today=TODAY))


ACCOUNTS = {"currency": "EUR", "fiscal_years": YEARS, "lines": []}


def tables_of(analysis, checked):
    return report.report_tables(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"}, None)


def tables(firm, **series):
    return tables_of(*answers(firm, **series))


def rows(block):
    return [line.split(" | ")[0].strip("| ") for line in block.splitlines()
            if line.startswith("| ") and not line.startswith("| Cifra |")]


def row_of(block, label):
    return next(line for line in block.splitlines() if line.startswith(f"| {label}"))


def bank_table(built):
    return "\n".join(text for name, text in built.items() if name.startswith("metrics_bank"))


def footnotes_of(block, label):
    """The sentences under ``block`` that the cells of the row ``label`` point at."""
    notes = dict(line[2:].split("] ", 1) for line in block.splitlines() if line.startswith("- ["))
    return " ".join(notes[f"[{n}"] for n in re.findall(r"\[(\d+)\]", row_of(block, label)))


def test_the_first_page_has_its_thirteen_rows_whatever_is_missing():
    full = tables(company())["summary_figures"]
    empty = tables(company(entries=[], raw={}))["summary_figures"]
    assert len(rows(full)) == 13 == len(rows(empty)), (full, empty)
    assert rows(full)[0].startswith("Precio / valor contable tangible")
    assert rows(full)[-1] == "Pagado en el año / beneficio"
    assert report.BANK_YEAR_END_SHARES in full and report.BANK_YEAR_END_SHARES in empty


def test_the_bank_table_gives_the_years_and_its_figures_are_quoted_apart():
    analysis, checked = answers(company())
    table = bank_table(tables_of(analysis, checked))
    assert "El banco, año a año" in table and row_of(table, "ROTE, tras el cupón de los AT1")
    refs = build_references(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"})
    assert {"metric.bank_rote", "metric.bank_payout", "metric.payout"} <= set(refs)


def test_a_bank_has_the_table_of_what_was_copied_from_the_report():
    assert "Cifras copiadas del informe anual" in "\n".join(tables(company()).values())


def test_a_row_ruled_out_for_a_bank_says_it_is_a_bank():
    analysis, checked = answers(company())
    for cell in analysis["series"]["solidity"]["net_debt"].values():
        cell.update(value=None, reason="bank_rule")
    everything = "\n".join(tables_of(analysis, checked).values())
    assert "No se muestran, por regla, en un banco:" in everything and "inmobiliaria" not in everything
    assert report.BANK_RULED_WHY in everything


def test_the_market_table_of_a_bank_names_its_two_ratios():
    everything = "\n".join(tables(company()).values())
    assert "PER (beneficio tras el cupón, 2025)" in everything
    assert "Precio / valor contable tangible (2025)" in everything
    assert "Precio / valor contable |" not in everything


def test_the_graham_table_says_what_does_not_apply():
    _, checked = answers(company())
    checked["not_applicable"] = 2
    checked["criteria"][0]["verdict"] = "not_applicable"
    text = report.graham_table(checked)
    assert "no aplicables 2" in text and "No aplicable" in text


@pytest.mark.parametrize("sentence, entries, said", [
    (report.BANK_TRANSITIONAL, "transitional", True), (report.BANK_TRANSITIONAL, "full", False),
    (report.BANK_CLOSING_LCR, "closing", True), (report.BANK_CLOSING_LCR, "twelve_months", False)])
def test_a_fixed_sentence_is_printed_if_and_only_if_it_is_true(sentence, entries, said):
    measure, percent, key = (("cet1_ratio_printed", "12.72", "rules") if entries in ("transitional", "full")
                             else ("lcr", "181.2", "average"))
    # the three figures of the capital say the same rules, or none is said
    said_by = bank.CAPITAL if key == "rules" else (measure,)
    kept = records(without={(m, 2025) for m in said_by})
    other = [{**e, "qualifiers": {**e["qualifiers"], key: entries}}
             for e in records() if e["measure"] in said_by and e["fiscal_year"] == 2025]
    if not other:
        other = [record(measure, 2025, percent=percent, **{**qualifiers_of(measure, 2025), key: entries})]
    block = tables(company(entries=[*kept, *other]))
    assert (sentence in block["summary_figures"]) is said


def test_the_printed_rote_is_told_only_when_it_differs():
    near = tables(company(entries=[*records(), record("rote_printed", 2025, percent="18.1")]))
    far = tables(company(entries=[*records(), record("rote_printed", 2025, percent="19.6")]))
    assert "El banco publica un ROTE" not in near["summary_figures"]
    assert "El banco publica un ROTE del 19,6 %" in far["summary_figures"]


def with_tag(concept, year, thousands):
    out = tagged()
    out[str(year)][concept] = str(thousands * 1000) if isinstance(thousands, int) else thousands
    return out


def test_the_held_for_sale_sentence_follows_the_one_per_cent():
    over = company(raw=with_tag(HELD_FOR_SALE, 2025, 2_000_000_000))
    assert "negocio en venta" in tables(over)["summary_figures"]
    assert "negocio en venta" not in tables(company())["summary_figures"]


def test_a_discontinued_result_is_told_when_nothing_large_is_held():
    block = tables(company(raw=with_tag("ProfitLossFromDiscontinuedOperations", 2025, 357_000)))
    said = "El ROTE incluye un beneficio de 357,0 M EUR de negocios vendidos o en venta."
    assert said in block["summary_figures"]


def test_that_it_cannot_be_told_what_is_held_for_sale_is_said():
    unknown = tables(company(raw=with_tag(HELD_FOR_SALE, 2025, "conflict")))["summary_figures"]
    assert "No se sabe si hay un negocio en venta de más del 1 % del activo" in unknown
    assert "No se sabe si hay un negocio en venta" not in tables(company())["summary_figures"]


def test_the_cycle_sentence_goes_with_a_series_that_starts_after_2015():
    assert report.BANK_NO_CYCLE in tables(company())["summary_figures"]


def test_no_cycle_sentence_when_the_series_starts_before_2015():
    longer = {name: [values[0], *values] for name, values in lines().items()}
    block = tables(company(), chart_lines=longer, years=[2012, *YEARS])
    assert report.BANK_NO_CYCLE not in block["summary_figures"]


def merged(firm):
    firm.detail["basis_events"] = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True,
                                    "every_total": True, "evidence": "basis reading 1"}]
    return firm


def test_no_sentence_compares_two_years_across_a_merger():
    hedged = company(entries=[*records(), record("bond_hedges", 2025, thousands=100_000)])
    plain = tables(hedged)["summary_figures"]
    assert "Sin tasas ni aportaciones" in plain and "coberturas" in plain
    across = tables(merged(hedged))["summary_figures"]
    assert "Sin tasas ni aportaciones" not in across and "coberturas" not in across


def test_no_efficiency_sentence_when_the_levies_change_nothing():
    kept = records(without=("regulatory_charges",))
    none = [record("regulatory_charges", year, absent=True) for year in (2024, 2025)]
    assert "Sin tasas ni aportaciones" not in tables(company(entries=[*kept, *none]))["summary_figures"]


def test_the_efficiency_sentence_says_at_least():
    assert "con ellas, al menos del" in tables(company())["summary_figures"]


def test_a_year_with_a_bound_says_it_of_itself():
    kept = records(without={("regulatory_charges", 2024)})
    entries = [*kept, record("regulatory_charges", 2024, parts=[("95,001", "in_income")])]
    said = tables(company(entries=entries))["summary_figures"]
    assert re.search(r"con ellas, del [\d,]+ % al [\d,]+ % \(al menos\)", said), said


def test_the_rules_of_each_year_are_said_when_they_change():
    other = [{**e, "qualifiers": {**e["qualifiers"], "rules": "transitional"}}
             for e in records() if e["measure"] in bank.CAPITAL and e["fiscal_year"] == 2024]
    kept = records(without={(m, 2024) for m in bank.CAPITAL})
    table = bank_table(tables(company(entries=[*kept, *other])))
    assert "Reglas del CET1: 2024, reglas transitorias; 2025, reglas completas" in table


def test_hedges_are_not_mentioned_when_the_latent_loss_grew():
    kept = records(without={("bonds_fair_value", 2025)})
    entries = [*kept, record("bonds_fair_value", 2025, thousands=14_000_000),
               record("bond_hedges", 2025, thousands=100_000)]
    assert "coberturas" not in tables(company(entries=entries))["summary_figures"]


def test_the_charges_booked_in_equity_are_told():
    kept = records(without={("regulatory_charges", 2025)})
    parts = [("4,335", "in_income"), ("5,000", "in_equity")]
    entries = [*kept, record("regulatory_charges", 2025, parts=parts)]
    assert "Además, 5,0 M EUR se cargaron directamente" in tables(company(entries=entries))["summary_figures"]
    assert "directamente al patrimonio" not in tables(company())["summary_figures"]


def test_the_first_page_says_at_least_and_names_the_worst_year():
    first = tables(company())["summary_figures"]
    assert "al menos: hay un cargo sin importe" in footnotes_of(first, "Eficiencia")
    assert "peor año de la serie: 0,47 %" in row_of(first, "Coste del riesgo")
    assert "no hay recompra" not in first  # the repurchases are recorded as absent


def test_a_payout_of_dividends_only_says_so_on_the_first_page():
    first = tables(company(entries=records(without=("share_repurchases",))))["summary_figures"]
    assert "solo dividendos" in footnotes_of(first, "Pagado en el año / beneficio")


def test_the_table_of_the_years_says_what_the_engine_noted_on_a_figure():
    table = bank_table(tables(company()))
    assert "al menos: hay un cargo sin importe" in footnotes_of(table, "Eficiencia, con tasas")
    assert "la calculamos con las provisiones" in footnotes_of(table, "Cobertura")
    assert "dos cifras" not in footnotes_of(table, "ROTE")
    assert "solvencia" in footnotes_of(table, "Activos ponderados por riesgo")


def test_a_coverage_of_ours_is_not_called_the_banks():
    assert "Cobertura, según el banco" not in bank_table(tables(company()))
    printed_ones = [record("coverage_printed", y, percent="70.0", base="loans_and_guarantees")
                    for y in (2024, 2025)]
    kept = records(without=("credit_provisions",))
    assert "Cobertura, según el banco" in bank_table(tables(company(entries=[*kept, *printed_ones])))


def test_the_base_of_each_year_is_said_when_it_changes():
    kept = records(without={("bad_loan_ratio", 2024), ("bad_loans", 2024), ("bad_loan_base", 2024),
                            ("credit_provisions", 2024)})
    other = [record("bad_loan_ratio", 2024, percent="2.11", base="loans")]
    table = bank_table(tables(company(entries=[*kept, *other])))
    assert ("Base de la morosidad: 2024, sobre los préstamos; 2025, sobre préstamos y garantías") in table
    assert "Base de la morosidad:" not in bank_table(tables(company()))


def test_what_is_unknown_of_the_price_of_a_bank_is_named_tangible():
    everything = "\n".join(text for name, text in tables(company()).items() if name.startswith("unknowns"))
    assert "Precio / valor contable tangible" in everything
    assert "| Precio / valor contable |" not in everything


def test_what_a_bank_is_not_shown_is_named_and_says_it_is_a_bank():
    everything = "\n".join(tables(company()).values())
    assert "en un banco:" in everything and "inmobiliaria" not in everything


def test_graham_does_not_ask_a_bank_its_size_nor_its_liquidity():
    _, checked = answers(company())
    assert "no aplicables 2" in report.graham_table(checked)


def test_a_solo_record_is_not_read():
    solo = [e for e in records() if e["measure"] != "customer_loans"]
    solo.append(record("customer_loans", 2025, thousands=1, group=False))
    analysis, _ = answers(company(entries=solo))
    listed = analysis["recorded"]["customer_loans"]["2025"]  # listed as «no se usa», never with a figure
    assert listed["value"] is None and listed["reason"] == "record_without_qualifier:perimeter"
    assert analysis["bank"]["series"]["cost_of_risk"]["2025"]["value"] is None
    table = "\n".join(tables(company(entries=solo)).values())
    assert re.search(r"Préstamos[^|]*\| 2025 \| no se usa", table)


@pytest.mark.parametrize("thousands, words", [(357_000, "un beneficio de 357,0 M EUR"),
                                              (-357_000, "una pérdida de 357,0 M EUR")])
def test_a_discontinued_result_says_whether_it_is_a_profit_or_a_loss(thousands, words):
    tagged_one = with_tag("ProfitLossFromDiscontinuedOperations", 2025, thousands)
    block = tables(company(raw=tagged_one))["summary_figures"]
    assert f"El ROTE incluye {words} de negocios vendidos o en venta." in block
    tagged_one["2025"][HELD_FOR_SALE] = "2000000000000"
    block = tables(company(raw=tagged_one))["summary_figures"]
    assert f"el resultado del negocio en venta ({words})" in block


def test_a_latent_gain_on_the_bonds_is_not_called_a_loss():
    kept = records(without={("bonds_fair_value", 2025)})
    gained = tables(company(entries=[*kept, record("bonds_fair_value", 2025, thousands=16_000_000)]))
    assert row_of(gained["summary_figures"], "Plusvalía latente en bonos / CET1")
    assert "Pérdida latente en bonos" not in gained["summary_figures"]
    assert row_of(bank_table(gained), "Valor razonable menos valor en libros de los bonos / CET1")
    lost = tables(company())
    assert row_of(lost["summary_figures"], "Pérdida latente en bonos / CET1")
    assert row_of(bank_table(lost), "Pérdida latente en bonos / CET1")


@pytest.mark.parametrize("before, now, said", [(13_941_980, 15_058_078, True),
                                               (14_300_000, 16_000_000, False),
                                               (14_226_418, 16_000_000, False)])
def test_hedges_are_mentioned_only_where_there_was_a_latent_loss_before(before, now, said):
    # the book value is 14,226,418 in 2024: above it there was a gain, at it no loss that could fall
    kept = records(without={("bonds_fair_value", 2024), ("bonds_fair_value", 2025)})
    entries = [*kept, record("bonds_fair_value", 2024, thousands=before),
               record("bonds_fair_value", 2025, thousands=now),
               record("bond_hedges", 2025, thousands=100_000)]
    assert ("coberturas" in tables(company(entries=entries))["summary_figures"]) is said
