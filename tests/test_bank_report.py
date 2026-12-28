"""A bank from its stored figures to the tables of the report: the first page, the series, what is not shown
by rule, the fixed sentences and Graham."""

from __future__ import annotations

import re
from datetime import date

import insurer_support
import pytest
from bank_support import BANK, YEARS, lines, qualifiers_of, record, records, tagged
from metric_support import facts_of
from realestate_support import printed

from valor import report
from valor.analysis import analyse
from valor.banktags import HELD_FOR_SALE, TAGS
from valor.fx import FxBook
from valor.metrics import bank
from valor.metrics.graham import graham
from valor.realestate import Kind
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


def tables(firm, **series):
    analysis, checked = answers(firm, **series)
    return report.report_tables(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"}, None)


def yearly(block):
    """The table «El banco, año a año», whole: a long table comes in parts."""
    return "\n".join(text for name, text in sorted(block.items()) if name.startswith("metrics_bank"))


def rows(block):
    return [line.split(" | ")[0].strip("| ") for line in block.splitlines()
            if line.startswith("| ") and not line.startswith("| Cifra |")]


def test_the_first_page_has_its_thirteen_rows_whatever_is_missing():
    full = tables(company())["summary_figures"]
    empty = tables(company(entries=[], raw={}))["summary_figures"]
    assert len(rows(full)) == 13 == len(rows(empty)), (full, empty)
    assert rows(full)[0].startswith("Precio / valor contable tangible")
    assert rows(full)[-1] == "Pagado en el año / beneficio"
    assert report.BANK_YEAR_END_SHARES in full and report.BANK_YEAR_END_SHARES in empty


def test_what_a_bank_is_not_shown_is_named_and_says_it_is_a_bank():
    everything = "\n".join(tables(company()).values())
    assert "en un banco:" in everything and "inmobiliaria" not in everything
    assert report.BANK_RULED_WHY in everything
    assert "No se muestran, por regla, en un banco:" in everything  # named under its table, not dashed


def test_the_graham_table_says_what_does_not_apply():
    _, checked = answers(company())
    assert "no aplicables 2" in report.graham_table(checked)


@pytest.mark.parametrize("sentence, entries, said", [
    (report.BANK_TRANSITIONAL, "transitional", True), (report.BANK_TRANSITIONAL, "full", False),
    (report.BANK_CLOSING_LCR, "closing", True), (report.BANK_CLOSING_LCR, "twelve_months", False)])
def test_a_fixed_sentence_is_printed_if_and_only_if_it_is_true(sentence, entries, said):
    capital = {"cet1_ratio_printed": {"percent": "12.72"}, "cet1_capital": {"thousands": 5_000_000},
               "risk_weighted_assets": {"thousands": 39_000_000}}
    measures = capital if entries in ("transitional", "full") else {"lcr": {"percent": "181.2"}}
    key = "rules" if measures is capital else "average"
    kept = records(without={(measure, 2025) for measure in measures})
    new = [record(measure, 2025, **figure, **{**qualifiers_of(measure, 2025), key: entries})
           for measure, figure in measures.items()]
    block = tables(company(entries=[*kept, *new]))
    assert (sentence in block["summary_figures"]) is said


def test_the_printed_rote_is_told_only_when_it_differs():
    near = tables(company(entries=[*records(), record("rote_printed", 2025, percent="18.1")]))
    far = tables(company(entries=[*records(), record("rote_printed", 2025, percent="19.6")]))
    assert "El banco publica un ROTE" not in near["summary_figures"]
    assert "El banco publica un ROTE del 19,6 %" in far["summary_figures"]


def test_the_held_for_sale_sentence_follows_the_one_per_cent():
    over = tagged()
    over["2025"][HELD_FOR_SALE] = "2000000000000"
    assert "negocio en venta" in tables(company(raw=over))["summary_figures"]
    assert "negocio en venta" not in tables(company())["summary_figures"]


def test_the_cycle_sentence_goes_with_a_series_that_starts_after_2015():
    assert report.BANK_NO_CYCLE in tables(company())["summary_figures"]


def test_no_sentence_compares_two_years_across_a_merger():
    hedged = company(entries=[*records(), record("bond_hedges", 2025, thousands=100_000)])
    plain = tables(hedged)["summary_figures"]
    assert "Sin tasas ni aportaciones" in plain and "coberturas" in plain
    hedged.detail["basis_events"] = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True,
                                      "every_total": True, "evidence": "basis reading 1"}]
    merged = tables(hedged)["summary_figures"]
    assert "Sin tasas ni aportaciones" not in merged and "coberturas" not in merged


def test_a_solo_record_is_listed_as_a_gap_and_not_read():
    solo = [e for e in records() if e["measure"] != "customer_loans"]
    solo.append(record("customer_loans", 2025, thousands=1, group=False))
    analysis, _ = answers(company(entries=solo))
    assert analysis["recorded"]["customer_loans"]["2025"]["value"] is None
    assert analysis["bank"]["series"]["cost_of_risk"]["2025"]["value"] is None


def test_the_figures_of_a_bank_are_quoted_apart_from_the_general_ones():
    analysis, checked = answers(company())
    refs = build_references(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"})
    assert {"metric.bank_rote", "metric.bank_payout", "metric.payout"} <= set(refs)


def row_of(block, label):
    return next(line for line in block.splitlines() if line.startswith(f"| {label}"))


def test_no_efficiency_sentence_when_the_levies_change_nothing():
    kept = records(without=("regulatory_charges",))
    none = [record("regulatory_charges", year, absent=True) for year in (2024, 2025)]
    assert "Sin tasas ni aportaciones" not in tables(company(entries=[*kept, *none]))["summary_figures"]


def test_hedges_are_not_mentioned_when_the_latent_loss_grew():
    kept = records(without={("bonds_fair_value", 2025)})
    entries = [*kept, record("bonds_fair_value", 2025, thousands=14_000_000),
               record("bond_hedges", 2025, thousands=100_000)]
    assert "coberturas" not in tables(company(entries=entries))["summary_figures"]


def test_hedges_are_not_mentioned_when_there_was_no_latent_loss():
    kept = records(without={("bonds_fair_value", 2024), ("bonds_fair_value", 2025)})
    gains = [record("bonds_fair_value", 2024, thousands=15_000_000),  # both years above the book value
             record("bonds_fair_value", 2025, thousands=16_000_000)]
    entries = [*kept, *gains, record("bond_hedges", 2025, thousands=100_000)]
    assert "coberturas" not in tables(company(entries=entries))["summary_figures"]


@pytest.mark.parametrize(("tag", "said"), [
    ("12000000", "un beneficio de 12,0 M EUR"), ("-12000000", "una pérdida de 12,0 M EUR")])
def test_what_was_sold_is_told_as_a_profit_or_a_loss(tag, said):
    raw = tagged()
    raw["2025"][TAGS["discontinued"][0]] = tag
    assert f"El ROTE incluye {said} de negocios" in tables(company(raw=raw))["summary_figures"]


def test_a_business_held_for_sale_keeps_the_sign_of_its_result():
    raw = tagged()
    raw["2025"] |= {HELD_FOR_SALE: "2000000000000", TAGS["discontinued"][0]: "-12000000"}
    assert "negocio en venta (-12,0 M EUR)" in tables(company(raw=raw))["summary_figures"]


def test_the_bond_row_says_which_sign_is_a_loss():
    everything = tables(company())
    for block in (everything["summary_figures"], yearly(everything)):
        assert "Ganancia (+) o pérdida (−) latente en bonos / CET1" in block


def test_the_table_of_the_years_keeps_the_notes_of_the_figures():
    assert "al menos: hay un cargo sin importe" in yearly(tables(company()))


@pytest.mark.parametrize(("years", "said"), [
    ((), "BANK_COVERAGE_OURS"), ((2024, 2025), "BANK_COVERAGE_PUBLISHED"), ((2025,), "BANK_COVERAGE_BOTH")])
def test_the_coverage_row_says_whose_the_figure_is(years, said):
    agreeing = {2024: "68.8", 2025: "67.9"}  # what the two amounts give
    printed = [record("coverage_printed", y, percent=agreeing[y], **qualifiers_of("coverage_printed", y))
               for y in years]
    block = yearly(tables(company(entries=[*records(), *printed])))
    labels = [label for label in rows(block) if label.startswith("Cobertura")]
    assert labels == [getattr(report, said)]


def test_no_cycle_sentence_when_the_series_starts_before_2015():
    longer = {name: [values[0], *values] for name, values in lines().items()}
    block = tables(company(), chart_lines=longer, years=[2012, *YEARS])
    assert report.BANK_NO_CYCLE not in block["summary_figures"]


def test_the_first_page_says_at_least_and_names_the_worst_year():
    first = tables(company())["summary_figures"]
    assert "al menos: hay un cargo sin importe" in first  # the footnote of the efficiency row
    assert "(peor de 2 años de la serie: 2024, 0,47 %) | 0,40 % |" in row_of(first, "Coste del riesgo")


def footnotes_of(block, label):
    """The sentences under ``block`` that the cells of the row ``label`` point at."""
    # a long table comes in parts, each with its own numbers: read the part that holds the row
    block = next(part for part in block.split("<!-- valor-table:") if f"\n| {label}" in part)
    notes = dict(line[2:].split("] ", 1) for line in block.splitlines() if line.startswith("- ["))
    return " ".join(notes[f"[{n}"] for n in re.findall(r"\[(\d+)\]", row_of(block, label)))


def test_a_bank_has_the_table_of_what_was_copied_from_the_report():
    assert "Cifras copiadas del informe anual" in "\n".join(tables(company()).values())


def test_the_market_table_of_a_bank_names_its_two_ratios():
    everything = "\n".join(tables(company()).values())
    assert "PER (beneficio tras el cupón, 2025)" in everything
    assert "Precio / valor contable tangible (2025)" in everything
    assert "Precio / valor contable |" not in everything


def with_tag(concept, year, thousands):
    out = tagged()
    out[str(year)][concept] = str(thousands * 1000) if isinstance(thousands, int) else thousands
    return out


def test_that_it_cannot_be_told_what_is_held_for_sale_is_said():
    unknown = tables(company(raw=with_tag(HELD_FOR_SALE, 2025, "conflict")))["summary_figures"]
    assert "No se sabe si hay un negocio en venta de más del 1 % del activo" in unknown
    assert "No se sabe si hay un negocio en venta" not in tables(company())["summary_figures"]


def test_a_year_with_a_bound_says_it_of_itself():
    kept = records(without={("regulatory_charges", 2024)})
    entries = [*kept, record("regulatory_charges", 2024, parts=[("95,001", "in_income")])]
    said = tables(company(entries=entries))["summary_figures"]
    assert re.search(r"con ellas, del [\d,]+ % al [\d,]+ % \(al menos\)", said), said


def test_the_rules_of_each_year_are_said_when_they_change():
    other = [{**e, "qualifiers": {**e["qualifiers"], "rules": "transitional"}}
             for e in records() if e["measure"] in bank.CAPITAL and e["fiscal_year"] == 2024]
    kept = records(without={(m, 2024) for m in bank.CAPITAL})
    table = yearly(tables(company(entries=[*kept, *other])))
    assert "Reglas del CET1: 2024, reglas transitorias; 2025, reglas completas" in table


def test_the_charges_booked_in_equity_are_told():
    kept = records(without={("regulatory_charges", 2025)})
    parts = [("4,335", "in_income"), ("5,000", "in_equity")]
    entries = [*kept, record("regulatory_charges", 2025, parts=parts)]
    assert "Además, 5,0 M EUR se cargaron directamente" in tables(company(entries=entries))["summary_figures"]
    assert "directamente al patrimonio" not in tables(company())["summary_figures"]


def test_a_payout_of_dividends_only_says_so_on_the_first_page():
    first = tables(company(entries=records(without=("share_repurchases",))))["summary_figures"]
    assert "solo dividendos" in footnotes_of(first, "Pagado en el año / beneficio")


def test_the_table_of_the_years_says_what_the_engine_noted_on_a_figure():
    table = yearly(tables(company()))
    assert "al menos: hay un cargo sin importe" in footnotes_of(table, "Eficiencia, con tasas")
    assert "la calculamos con las provisiones" in footnotes_of(table, "Cobertura")
    assert "dos cifras" not in footnotes_of(table, "ROTE")
    assert "solvencia" in footnotes_of(table, "Activos ponderados por riesgo")


def test_the_base_of_each_year_is_said_when_it_changes():
    kept = records(without={("bad_loan_ratio", 2024), ("bad_loans", 2024), ("bad_loan_base", 2024),
                            ("credit_provisions", 2024)})
    other = [record("bad_loan_ratio", 2024, percent="2.11", base="loans")]
    table = yearly(tables(company(entries=[*kept, *other])))
    assert ("Base de la morosidad: 2024, sobre los préstamos; 2025, sobre préstamos y garantías") in table


def test_what_is_unknown_of_the_price_of_a_bank_is_named_tangible():
    everything = "\n".join(text for name, text in tables(company()).items() if name.startswith("unknowns"))
    assert "Precio / valor contable tangible" in everything
    assert "| Precio / valor contable |" not in everything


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


def merged(firm):
    firm.detail["basis_events"] = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True,
                                    "every_total": True, "evidence": "basis reading 1"}]
    return firm


def test_the_worst_year_is_not_looked_for_across_a_cut():
    across = tables(merged(company()))["summary_figures"]  # 2024 is on the other side of the merger of 2025
    assert "comparable" not in row_of(across, "Coste del riesgo")
    firm = merged(company())  # a merger of 2023 leaves 2023 and 2024 comparable with no later year
    firm.detail["basis_events"][0]["first_fiscal_year"] = 2023
    since = tables(firm)["summary_figures"]
    assert "(un solo año comparable desde 2025: 2025, 0,40 %)" in row_of(since, "Coste del riesgo")


def test_the_uncovered_bad_loans_say_that_they_add_the_foreclosed_assets():
    label = "Dudosos menos todas las provisiones, más adjudicados / patrimonio tangible"
    entries = [*records(), record("foreclosed_net", 2025, thousands=200_000)]
    assert label in yearly(tables(company(entries=entries)))


@pytest.mark.parametrize("line", ["Base de la morosidad: sobre préstamos y garantías",
                                  "Base de la cobertura: sobre préstamos y garantías",
                                  "Reglas del CET1: reglas completas", "Tipo de LCR: al cierre"])
def test_the_table_of_the_years_says_the_basis_even_when_it_does_not_change(line):
    assert f"- {line}\n" in yearly(tables(company()))


def test_the_roe_beside_the_rote_says_what_it_is_before_and_what_it_holds():
    with_roe = {**lines(), "equity_attrib": lines()["total_equity"]}
    assert report.BANK_ROE in yearly(tables(company(), chart_lines=with_roe))
    assert report.BANK_ROE in yearly(tables(company()))  # total equity alone gives the ROE too
    bare = {line: values for line, values in lines().items() if line != "total_equity"}
    assert report.BANK_ROE not in yearly(tables(company(), chart_lines=bare))  # no ROE, nothing to say


def test_the_growth_with_dividends_of_a_merger_year_says_it_is_not_comparable():
    built = tables(merged(company()))
    for block in (built["summary_figures"], yearly(built)):
        assert "no es comparable" in footnotes_of(block, "Valor contable tangible por acción más dividendos")
    assert "no es comparable" not in "\n".join(tables(company()).values())


def test_the_headlines_of_a_bank_are_figures_and_the_words_are_in_their_names():
    first = tables(company())["summary_figures"]
    values = [row.split(" | ")[1] for row in first.splitlines() if row.startswith("| ")]
    assert not [v for v in values if "peor año" in v or "créditos / depósitos" in v]
    assert " y " in row_of(first, "Liquidez").split(" | ")[1]


@pytest.mark.parametrize("kind", ["bank", "insurer"])
def test_an_empty_column_of_definitions_is_not_printed(kind):
    header = next(line for line in recorded_table(kind, defined=False).splitlines()
                  if line.startswith("| Cifra"))
    assert header == "| Cifra | Año | Valor | En el informe | Página |"


def test_a_definition_that_is_there_keeps_its_column():
    defined = [{**e, "definition": "Según el banco"} if e["measure"] == "lcr" else e for e in records()]
    table = "\n".join(t for n, t in tables(company(entries=defined)).items() if n.startswith("printed"))
    assert "| Definición |" in table and "Según el banco" in table


def recorded_table(kind, *, defined=True):
    if kind == "bank":
        bare = None if defined else [{**e, "definition": None} for e in records()]
        built = tables(company() if defined else company(entries=bare))
    else:
        answer = insurer_support.analysis()
        built = report.printed_tables(answer)
    return "\n".join(text for name, text in built.items() if name.startswith("printed_measures"))


def test_the_ficha_of_a_bank_takes_nothing_from_an_enterprise_value_it_does_not_have():
    identity = {"ev_cash": {"year": 2025}, "concept_changes": {}, "also_reported": {}}
    for kind in (BANK, Kind("insurer", None, None, {}, None)):
        assert "ev_cash" not in report.without_tagged_identity(identity, kind), kind.kind
    assert "ev_cash" in report.without_tagged_identity(identity, Kind("general", None, None, {}, None))


def test_a_bank_that_tags_its_revenue_shows_no_growth_of_sales():
    firm, facts = company(), lines(revenue=(900_000, 1_000_000, 1_100_000))
    analysis, checked = answers(firm, chart_lines=facts)
    growth = analysis["series"]["growth"]
    for name in ("revenue_yoy", "revenue_cagr3", "revenue_cagr5", "revenue_cagr10"):
        assert {cell["reason"] for cell in growth[name].values()} == {"bank_rule"}, name
    table = report.report_tables(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"},
                                 None)["metrics_growth"]
    assert not [row for row in rows(table) if row.startswith("Ventas")], table
    assert "Ventas, variación anual" in table  # named among what does not apply to a bank
