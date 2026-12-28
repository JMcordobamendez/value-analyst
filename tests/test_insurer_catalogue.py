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


def test_an_absent_record_takes_no_reinsurers_part_with_no_reinsurance():
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified("past_claims_estimate", {"reinsurers_part": "not_given"}, absent=True)
    assert error.value.code == "usage"


def test_an_absent_record_asks_for_no_qualifier_of_its_figure():
    assert qualified("past_claims_estimate", {}, absent=True) == {}
    assert qualified("solvency_ratio_unadjusted", {}, absent=True) == {}


@pytest.mark.parametrize("measure", ["hybrid_capital", "hybrid_coupon", "insurance_liabilities",
                                     "share_repurchases"])
def test_the_qualifiers_of_the_kind_are_asked_of_an_absent_record_too(measure):
    """A bank's record without its perimeter is not used, so it is not accepted either."""
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified(measure, {}, "bank", absent=True)
    assert error.value.code == "printed_measure_no_qualifier" and "--perimeter" in str(error.value)
    given = {"perimeter": "group"}
    assert qualified(measure, given, "bank", absent=True) == given


def test_an_absent_record_is_refused_with_qualifiers_that_contradict_each_other():
    given = {"reinsurance": "net", "reinsurers_part": "not_given"}
    with pytest.raises(printed.PrintedMeasureError) as error:
        qualified("past_claims_estimate", given, absent=True)
    assert error.value.code == "usage"
    gross = {"reinsurance": "gross", "reinsurers_part": "not_given"}
    assert qualified("past_claims_estimate", gross, absent=True) == gross


# id: (unit, negative, signed parts, effect, absent, maximum, solo, as of the close, asked, admitted)
COMBINED_SAYS = ("reinsurance", "discounted", "accounts", "denominator", "other_expenses")
SOLVENCY_SAYS = ("perimeter", "model", "as_of")
MONEY = ("money", False, False, False, False, 100, False, False, (), ())
NONE_THERE = ("money", False, False, False, True, 100, False, False, (), ())
LOSS = ("money", True, False, False, False, 100, False, False, (), ())
CAPITAL = ("money", False, False, False, False, 100, True, True, SOLVENCY_SAYS, ())
PART_OF_COMBINED = ("fraction", False, False, False, False, 100, False, False, (), COMBINED_SAYS)
TABLE = {
    "insurance_service_expenses": MONEY, "insurance_service_result": LOSS,
    "reinsurance_result": ("money", True, True, False, True, 100, False, False, (), ()),
    "reinsurance_assets": NONE_THERE, "insurance_assets": NONE_THERE, "reinsurance_liabilities": NONE_THERE,
    "paa_liabilities": MONEY, "non_attributable_expenses": NONE_THERE,
    "insurance_finance_result": ("money", True, True, False, False, 100, False, False, ("rates",), ()),
    "combined_ratio": ("fraction", False, False, False, False, 300, False, False, COMBINED_SAYS,
                       ("excludes",)),
    "reinsurance_expense": NONE_THERE, "combined_ratio_base": MONEY,
    "loss_ratio": ("fraction", False, False, False, False, 300, False, False, (), COMBINED_SAYS),
    "expense_ratio": PART_OF_COMBINED, "gross_written_premiums": MONEY,
    "past_claims_estimate": ("money", False, True, True, True, 100, False, False, ("reinsurance",),
                             ("reinsurers_part",)),
    "risk_adjustment_confidence": ("fraction", False, False, False, False, 100, False, False, (), ()),
    "risk_adjustment_service_change": ("money", False, True, True, True, 100, False, False, (), ()),
    "invested_assets": MONEY, "investment_result": LOSS,
    "solvency_ratio": ("fraction", False, False, False, False, 1000, True, True, SOLVENCY_SAYS, ()),
    "own_funds": CAPITAL, "solvency_requirement": CAPITAL,
    "solvency_ratio_unadjusted": ("fraction", False, False, False, True, 1000, True, True, SOLVENCY_SAYS, ()),
    "scr_deferred_tax_adjustment": ("money", False, False, False, True, 100, True, True, (), SOLVENCY_SAYS),
    "valuation_adjustments": LOSS}


def test_what_each_measure_of_an_insurer_takes():
    read = {m: (d.unit, d.negative, d.signed_parts, d.effect, d.absent, d.maximum, d.solo, d.as_of_close,
                d.qualifiers, d.optional_qualifiers) for m, d in catalogue().items() if m in MINE}
    assert read == TABLE


def test_no_measure_of_an_insurer_takes_a_zero_a_ceiling_or_a_place():
    mine = {m: catalogue()[m] for m in MINE}
    assert not [m for m, d in mine.items() if d.zero or d.at_most or d.place_required or d.places]
    assert [m for m, d in mine.items() if d.sign_asked] == ["insurance_finance_result"]


@pytest.mark.parametrize("measure", MINE)
def test_a_figure_of_an_insurer_is_of_no_other_company(measure):
    """Refused before anything else is looked at, as a figure of a bank is."""
    for kind in ("general", "bank", "property_owner", "developer"):
        with pytest.raises(printed.PrintedMeasureError) as error:
            qualified(measure, {}, kind)
        assert error.value.code == "printed_measure_of_another_kind"
        assert f"{measure} is a figure of an insurer" in str(error.value)


@pytest.mark.parametrize("measure", ["insurance_liabilities", "hybrid_capital", "hybrid_coupon",
                                     "shares_outstanding", "dividends_paid", "share_repurchases"])
def test_a_figure_that_banks_and_insurers_share_is_of_any_company(measure):
    assert qualified(measure, {}, "general") == {}


def test_the_scope_of_the_finance_result_says_which_sign_is_which():
    assert "+ adds to the result, - takes from it" in catalogue()["insurance_finance_result"].scope


def test_a_solvency_figure_is_that_of_the_close_of_the_year_and_of_no_other_date():
    """Mapfre prints a ratio of September beside the one of December: only the close is taken."""
    assert {m for m, d in catalogue().items() if d.as_of_close and m in MINE} == {
        "solvency_ratio", "own_funds", "solvency_requirement", "solvency_ratio_unadjusted",
        "scr_deferred_tax_adjustment"}


# ---- recorded from the page: the quotation and the typed sign are the proof of the sign ----------------

CEDED_RESULT = "Resultado del reaseguro (1.234) miles"
CEDED_PREMIUMS = "Primas cedidas al reaseguro (5.678) miles"
NONE = "No hay contratos de reaseguro en el ejercicio 2025"
NET_COST = "Coste neto del reaseguro 500 miles"
FINANCE_COSTS = "Gastos financieros de los seguros 1016 miles"
FINANCE_INCOME = "Ingresos financieros de los seguros 42 miles"
PLUS = "Ajuste financiero de los seguros +7 miles"
BRACKETS = "Cargo financiero de los seguros (9) miles"
CAPITAL_LINE = "Capital de solvencia obligatorio 800 miles"
DEFERRED = "Impuestos diferidos que lo reducen 90 miles"
NO_DEFERRED = "No se ajusta por impuestos diferidos en 2025"
LINES = (CEDED_RESULT, CEDED_PREMIUMS, NONE, NET_COST, FINANCE_COSTS, FINANCE_INCOME, PLUS, BRACKETS,
         CAPITAL_LINE, DEFERRED, NO_DEFERRED)


@pytest.fixture
def add(tmp_path):
    rows = tuple((line, None, None) for line in LINES)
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


def finance(add, *parts, quotes=(FINANCE_COSTS, FINANCE_INCOME)):
    return add("insurance_finance_result", *quotes, scale="thousands", parts=list(parts),
               qualifiers={"rates": "excluded"})


def test_a_typed_sign_stands_over_a_figure_printed_with_none_and_is_shown(add):
    made = finance(add, "-1016@1", "+42@1")
    assert made.value == Decimal(-974_000)
    assert [(p.typed_sign, p.subtracted) for p in made.printed] == [("-", True), ("+", False)]
    assert report.typed_signs_es(made.as_entry()) == (
        "signo puesto a mano al registrar: −1.016 miles, +42 miles")


@pytest.mark.parametrize(("part", "quote"), [("-7@1", PLUS), ("+9@1", BRACKETS)])
def test_a_typed_sign_is_refused_against_a_printed_one(add, part, quote):
    with pytest.raises(printed.PrintedMeasureError, match="the other way") as error:
        finance(add, part, "+42@1", quotes=(quote, FINANCE_INCOME))
    assert error.value.code == "printed_measure_negative"


@pytest.mark.parametrize(("parts", "missing"), [
    (("1016@1", "42@1"), ["1016", "42"]), (("-1016@1", "42@1"), ["42"]), (("1016@1", "+42@1"), ["1016"])])
def test_parts_of_the_finance_result_with_no_printed_sign_are_all_typed(add, parts, missing):
    with pytest.raises(printed.PrintedMeasureError) as error:
        finance(add, *parts)
    said = str(error.value)
    assert error.value.code == "printed_measure_negative" and "+ adds to the result" in said
    for figure in ("1016", "42"):
        assert (f"--part=+{figure}@1" in said) == (figure in missing)


@pytest.mark.parametrize(("part", "value"), [("+42@1", 42_000), ("-42@1", -42_000)])
def test_one_part_of_the_finance_result_is_typed_with_its_sign(add, part, value):
    with pytest.raises(printed.PrintedMeasureError, match="adds to the result"):
        finance(add, "42@1", quotes=(FINANCE_INCOME,))
    made = finance(add, part, quotes=(FINANCE_INCOME,))
    assert made.value == Decimal(value) and made.printed[0].typed_sign == part[0]


def test_the_finance_result_as_one_value_needs_its_sign_too(add):
    given = {"scale": "thousands", "page": 1, "qualifiers": {"rates": "excluded"}}
    with pytest.raises(printed.PrintedMeasureError) as error:
        add("insurance_finance_result", FINANCE_INCOME, value="42", **given)
    assert error.value.code == "printed_measure_negative" and "--part=+42@1" in str(error.value)
    made = add("insurance_finance_result", FINANCE_INCOME, value="42", negative=True, **given)
    assert made.value == Decimal(-42_000) and made.printed[0].typed_sign == "-"


@pytest.mark.parametrize(("quote", "figure", "value"), [(PLUS, "7", 7_000), (BRACKETS, "9", -9_000)])
def test_nothing_is_asked_where_the_page_prints_the_sign(add, quote, figure, value):
    made = finance(add, f"{figure}@1", quotes=(quote,))
    assert made.value == Decimal(value) and made.printed[0].typed_sign is None


def test_a_part_with_no_sign_beside_one_that_prints_it_is_added_as_before(add):
    made = finance(add, "9@1", "42@1", quotes=(BRACKETS, FINANCE_INCOME))
    assert made.value == Decimal(33_000)


def test_the_reinsurance_result_keeps_taking_two_parts_or_more(add):
    with pytest.raises(printed.PrintedMeasureError, match="from 2 to 8 parts"):
        add("reinsurance_result", NET_COST, scale="thousands", parts=["500@1"])


def test_a_loss_said_of_a_figure_printed_with_no_sign_is_shown_as_typed(add):
    given = {"scale": "thousands", "page": 1, "negative": True}
    made = add("reinsurance_result", NET_COST, value="500", **given)
    assert made.value == Decimal(-500_000) and made.printed[0].typed_sign == "-"
    assert report.typed_signs_es(made.as_entry()) == "signo puesto a mano al registrar: −500 miles"


def test_a_loss_the_page_prints_as_one_is_not_said_to_be_typed(add):
    made = add("reinsurance_result", CEDED_RESULT, value="1234", scale="thousands", page=1, negative=True)
    assert made.printed[0].typed_sign is None


def requirement(add, **given):
    qualifiers = {"perimeter": "group", "model": "standard", "as_of": "2025-12-31", **given}
    return add("solvency_requirement", CAPITAL_LINE, value="800", scale="thousands", page=1,
               qualifiers=qualifiers)


def adjustment(add, **qualifiers):
    return add("scr_deferred_tax_adjustment", DEFERRED, value="90", scale="thousands", page=1,
               qualifiers=qualifiers)


@pytest.mark.parametrize("other", [{"perimeter": "solo"}, {"model": "internal"}])
def test_the_deferred_taxes_are_of_the_capital_they_are_taken_from(add, other):
    requirement(add)
    with pytest.raises(printed.PrintedMeasureError) as error:
        adjustment(add, **other)
    assert error.value.code == "printed_measure_qualifiers_differ"
    assert adjustment(add, perimeter="group", model="standard", as_of="2025-12-31").qualifiers


@pytest.mark.parametrize("other", [{"perimeter": "solo"}, {"model": "internal"}])
def test_the_capital_is_not_recorded_against_what_its_deferred_taxes_say(add, other):
    adjustment(add, **other)
    with pytest.raises(printed.PrintedMeasureError) as error:
        requirement(add)
    assert error.value.code == "printed_measure_qualifiers_differ"
    assert requirement(add, **other).qualifiers


def test_an_absent_adjustment_is_held_to_the_capital_too(add):
    requirement(add)
    with pytest.raises(printed.PrintedMeasureError) as error:
        add("scr_deferred_tax_adjustment", NO_DEFERRED, absent=True, page=1,
            qualifiers={"model": "partial"})
    assert error.value.code == "printed_measure_qualifiers_differ"
    assert add("scr_deferred_tax_adjustment", NO_DEFERRED, absent=True, page=1).effect == "absent"


def test_the_date_of_the_deferred_taxes_is_the_close(add):
    with pytest.raises(printed.PrintedMeasureError) as error:
        adjustment(add, as_of="2025-09-30")
    assert error.value.code == "printed_measure_as_of_not_close"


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
