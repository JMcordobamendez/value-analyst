"""The printed measures of an insurer and their qualifiers (spec of insurers, B)."""

from __future__ import annotations

import re
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from metric_support import facts_of
from pdf_support import NOTE, Page, make_pdf

from valor import breaks, printed, reasons, report
from valor.calc import Grid
from valor.ffochecks import entry_warnings
from valor.printed import catalogue
from valor.store import Company, Store

INSURER_MEASURES = {
    "underwriting": ["insurance_service_expenses", "insurance_service_result", "reinsurance_result",
                     "reinsurance_assets", "insurance_assets", "reinsurance_liabilities", "paa_liabilities",
                     "non_attributable_expenses", "insurance_finance_result", "combined_ratio",
                     "reinsurance_expense", "combined_ratio_base", "loss_ratio", "expense_ratio",
                     "gross_written_premiums"],
    "reserves": ["past_claims_estimate", "risk_adjustment_confidence", "risk_adjustment_service_change"],
    "capital": ["invested_assets", "investment_result", "solvency_ratio", "own_funds", "solvency_requirement",
                "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment", "valuation_adjustments"]}
MINE = [m for ids in INSURER_MEASURES.values() for m in ids]
# named in Spanish wherever a gap names them: these and the six a bank records too
NAMED = [*MINE, "insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding",
         "dividends_paid", "share_repurchases"]
ABSENT = {"reinsurance_result", "reinsurance_assets", "insurance_assets", "reinsurance_liabilities",
          "non_attributable_expenses", "reinsurance_expense", "past_claims_estimate",
          "risk_adjustment_service_change", "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment"}
SIGNED_PARTS = {"insurance_finance_result", "reinsurance_result", "past_claims_estimate",
                "risk_adjustment_service_change"}
SNAKE = re.compile(r"[a-z]+(?:_[a-z0-9]+)+")


@pytest.mark.parametrize("group", INSURER_MEASURES)
def test_each_group_of_an_insurer(group):
    assert [m for m, d in catalogue().items() if d.group == group] == INSURER_MEASURES[group]


def test_which_may_be_absent_and_which_take_parts_of_both_signs():
    mine = {m: catalogue()[m] for m in MINE}
    assert {m for m, d in mine.items() if d.absent} == ABSENT
    assert {m for m, d in mine.items() if d.signed_parts} == SIGNED_PARTS


def test_the_sign_of_the_reinsurance_is_read_on_the_page():
    assert catalogue()["reinsurance_result"].negative
    assert not catalogue()["reinsurance_expense"].negative  # premiums ceded: never typed below zero


def test_no_break_still_calls_a_measure_of_the_catalogue_planned():
    assert not set(breaks.PLANNED) & set(catalogue())


SOLVENCY = {"perimeter": "solo", "model": "standard", "as_of": "2025-12-31"}
COMBINED = {"reinsurance": "net", "discounted": "no", "accounts": "ifrs17", "denominator": "accounts",
            "other_expenses": "out"}


def qualified(measure, given, kind="insurer", **options):
    return printed._qualified(catalogue()[measure], kind, given, **options)


@pytest.mark.parametrize("measure, given", [("combined_ratio", COMBINED), ("solvency_ratio", SOLVENCY),
                                            ("own_funds", SOLVENCY), ("solvency_requirement", SOLVENCY),
                                            ("insurance_finance_result", {"rates": "excluded"})])
def test_every_qualifier_of_a_figure_is_compulsory(measure, given):
    assert qualified(measure, given) == given
    for name in given:
        with pytest.raises(printed.PrintedMeasureError) as error:
            qualified(measure, {k: v for k, v in given.items() if k != name})
        assert error.value.code == "printed_measure_no_qualifier", name


def test_gross_past_claims_say_why_the_reinsurers_part_is_left_out():
    measure = "past_claims_estimate"
    gross = {"reinsurance": "gross", "reinsurers_part": "not_given"}
    assert qualified(measure, gross) == gross
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified(measure, {"reinsurance": "gross"})
    assert error.value.code == "printed_measure_no_qualifier"
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified(measure, {"reinsurance": "net", "reinsurers_part": "not_given"})
    assert error.value.code == "usage"
    with pytest.raises(printed.PrintedMeasureError) as error:  # of this measure, net or gross only
        qualified(measure, {"reinsurance": "costs"})
    assert error.value.code == "usage"


def test_an_absent_record_asks_for_no_qualifier():
    assert qualified("past_claims_estimate", {}, absent=True) == {}
    assert qualified("solvency_ratio_unadjusted", {}, absent=True) == {}
    # a bank that says of which perimeter there is none is not refused
    assert qualified("hybrid_capital", {}, "bank", absent=True) == {}
    given = {"perimeter": "group"}
    assert qualified("hybrid_capital", given, "bank", absent=True) == given


def test_a_solvency_figure_is_that_of_the_close_of_the_year_and_of_no_other_date():
    """Mapfre prints a ratio of September beside the one of December: only the close is taken."""
    assert {m for m, d in catalogue().items() if d.as_of_close} == {
        "solvency_ratio", "own_funds", "solvency_requirement", "solvency_ratio_unadjusted"}


# ---- recorded from the page: the quotation and the typed sign are the proof of the sign ----------------

CEDED_RESULT = "Resultado del reaseguro (1.234) miles"
CEDED_PREMIUMS = "Primas cedidas al reaseguro (5.678) miles"
NONE = "No hay contratos de reaseguro en el ejercicio 2025"


@pytest.fixture
def add(tmp_path):
    rows = tuple((line, None, None) for line in (CEDED_RESULT, CEDED_PREMIUMS, NONE))
    pdf = make_pdf(tmp_path / "informe.pdf", [Page(title="Cifras", years=None, note=NOTE, rows=rows)])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))

    def run(measure, *quotes, **given):
        return printed.add_printed_measure(
            store, company_id="lei:X", measure=measure, fiscal_year=2025, pdf=pdf, quotes=quotes,
            reason="read on the page", facts=facts_of({"revenue": [1]}, years=[2025]),
            today=date(2026, 12, 27), reporting_currency="EUR", kind="insurer", **given)

    yield run
    store.close()


def test_the_reinsurance_result_is_typed_with_its_sign_and_its_quotation(add):
    given = {"value": "1234", "scale": "thousands", "page": 1}
    with pytest.raises(printed.PrintedMeasureError) as error:  # printed in brackets: the sign is said
        add("reinsurance_result", CEDED_RESULT, **given)
    assert error.value.code == "printed_measure_negative"
    made = add("reinsurance_result", CEDED_RESULT, negative=True, **given)
    assert made.value == Decimal(-1_234_000) and list(made.quotes) == [CEDED_RESULT]


def test_ceded_premiums_given_below_zero_are_typed_as_a_positive_figure(add):
    given = {"value": "5678", "scale": "thousands", "page": 1}
    with pytest.raises(printed.PrintedMeasureError) as error:
        add("reinsurance_expense", CEDED_PREMIUMS, negative=True, **given)
    assert error.value.code == "usage"
    assert add("reinsurance_expense", CEDED_PREMIUMS, **given).value == Decimal(5_678_000)


def test_no_reinsurance_is_recorded_as_absent_with_no_qualifier(add):
    made = add("past_claims_estimate", NONE, absent=True, page=1)
    assert (made.value, made.effect, made.qualifiers) == (None, "absent", None)


# ---- in Spanish wherever it is printed ------------------------------------------------------------


def said_of(entry, value):
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR",
                "recorded": {entry["measure"]: {"2025": {"entry": entry, "value": value, "mark": "[c]",
                                                         "checks": []}}},
                "latest_balance": {"fiscal_year": 2025}, "fiscal_years": [2025]}
    return re.sub(r"<!--.*?-->", "", "\n".join(report.printed_tables(analysis).values()))


@pytest.mark.parametrize("measure", NAMED)
def test_no_name_of_the_code_reaches_the_table_of_a_recorded_figure(measure):
    """Every choice of every qualifier, rendered; and the record that says there is none."""
    definition, qualifiers = catalogue()[measure], printed.qualifier_defs()
    asked = [q for q in (*definition.qualifiers, *definition.optional_qualifiers, "perimeter")
             if qualifiers[q].kind == "choice"]
    choices = {q: list(definition.choices.get(q, qualifiers[q].choices)) for q in asked}
    for number in range(max((len(c) for c in choices.values()), default=1)):
        said = said_of({"measure": measure, "printed": [{"figure": "1", "page": 1, "scale": "thousands"}],
                        "effect": "raises" if definition.effect else None, "definition": None,
                        "definition_page": None, "basis": None, "appraiser": None, "holders": None,
                        "qualifiers": {q: c[number % len(c)] for q, c in choices.items()}}, "1000")
        assert definition.label_es[:12] in said and not SNAKE.findall(said), SNAKE.findall(said)
    if definition.absent:
        said = said_of({"measure": measure, "printed": [{"figure": None, "page": 1, "scale": None}],
                        "effect": "absent", "definition": None, "definition_page": None, "basis": None,
                        "appraiser": None, "holders": None}, None)
        assert not SNAKE.findall(said), SNAKE.findall(said)


@pytest.mark.parametrize("measure", NAMED)
def test_no_gap_of_a_table_names_a_measure_by_its_id(measure):
    notes = report.Notes()
    cells = [report.figure({"value": None, "reason": code}, "millions", notes)
             for code in (f"missing_input:{measure}@2024", f"component_unusable:{measure}",
                          f"denominator<=0:{measure}")]
    rendered = report.table("t", "Tabla", ["Cifra", "Valor"], [["Fila", c] for c in cells], notes)
    said = re.sub(r"<!--.*?-->", "", "\n".join(rendered.values()) if isinstance(rendered, dict)
                  else rendered)
    assert reasons.name_es(measure) != measure
    for text in (said, report._not_copied("x", measure, [measure]),
                 report._not_copied("x", measure, [measure, "own_funds"])):
        assert not SNAKE.findall(text), SNAKE.findall(text)


def test_the_measures_of_the_other_companies_keep_printing_as_they_did():
    assert [reasons.name_es(m) for m in ("ltv", "total_leases", "order_book")] == [
        "ltv", "total_leases", "order_book"]


def test_no_word_of_the_code_in_a_choice_of_a_qualifier():
    data = tomllib.loads(Path(printed.CATALOGUE).read_text(encoding="utf-8"))
    assert not [text for q in data["qualifier"] for text in q.get("choices", {}).values()
                if SNAKE.search(text)]


CHARGE = "Gasto financiero 5 miles frente a (5) miles"


def test_a_charge_is_typed_with_negative_and_one_printed_both_ways_is_warned(tmp_path):
    """The quotation that prints the figure only in brackets is refused as before; one that prints it both
    with and without them lets a positive figure in, and the answer says so."""
    assert "negative figure" in catalogue()["insurance_finance_result"].scope
    pdf = make_pdf(tmp_path / "informe.pdf", [Page(title="Cifras", years=None, note=NOTE, rows=(
        (CHARGE, None, None), ("Intereses del ejercicio (7) miles", None, None)))])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))
    facts = facts_of({"revenue": [1]}, years=[2025])

    def run(value, quote, **given):
        return printed.add_printed_measure(
            store, company_id="lei:X", measure="insurance_finance_result", fiscal_year=2025, pdf=pdf,
            quotes=[quote], value=value, scale="thousands", page=1, reason="read on the page", facts=facts,
            today=date(2026, 12, 27), reporting_currency="EUR", kind="insurer",
            qualifiers={"rates": "excluded"}, **given)

    with pytest.raises(printed.PrintedMeasureError) as refused:
        run("7", "Intereses del ejercicio (7) miles")
    assert refused.value.code == "printed_measure_negative"
    positive = run("5", CHARGE)
    [warning] = entry_warnings(positive, [positive], Grid(facts))
    assert "--negative" in warning and str(positive.id) in warning
    printed.remove_printed_measure(store, "lei:X", positive.id)
    negative = run("5", CHARGE, negative=True)
    assert entry_warnings(negative, [negative], Grid(facts)) == []
    store.close()
