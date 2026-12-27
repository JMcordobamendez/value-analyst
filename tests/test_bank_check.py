"""The check of a candidate bank: what is missing is named, the limits refuse, nothing is taken as zero."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import YEARS, bank_grid, lines, record, records, tagged
from metric_support import C

from valor import bank


def test_the_four_inputs_make_a_bank():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    assert bank.check(bank_grid(entries=entries)) == []


@pytest.mark.parametrize(("without", "phrase"), [
    (("customer_loans", 2024), "los préstamos a clientes netos y sin bonos de 2024"),
    ("insurance_liabilities", "los pasivos por seguros de 2025")])
def test_a_missing_input_is_named(without, phrase):
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    g = bank_grid(entries=[e for e in entries
                           if without not in (e["measure"], (e["measure"], e["fiscal_year"]))])
    missing = bank.check(g)
    assert len(missing) == 1 and missing[0].startswith(phrase), missing


def test_an_insurance_tag_answers_and_the_larger_of_two_counts():
    raw = tagged(InsuranceContractsThatAreLiabilities=(None, None, 100),
                 InsuranceContractsIssuedThatAreLiabilities=(None, None, 7_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(raw=raw))
    assert refused.value.code == "kind_not_ready" and "5,3 %" in str(refused.value)


@pytest.mark.parametrize(("thousands", "code"), [(3_900_000, None), (4_000_000, "kind_not_ready"),
                                                 (20_000_000, "bank_with_insurer")])
def test_the_insurance_limits(thousands, code):
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=thousands)])
    if code is None:
        assert bank.check(g) == []
        return
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == code


def test_a_lender_with_few_loans_is_not_answered():
    entries = [*records(without=("customer_loans",)), record("insurance_liabilities", 2025, absent=True),
               record("customer_loans", 2024, thousands=20_000_000),
               record("customer_loans", 2025, thousands=20_000_000)]
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries))
    assert refused.value.code == "kind_not_ready" and "15,3 %" in str(refused.value)


def test_a_bank_that_lives_on_fees_is_not_answered():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    raw = tagged(InterestRevenueExpense=(None, 1_000_000, 1_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries, raw=raw))
    assert refused.value.code == "kind_not_ready"


def test_the_interest_share_is_the_mean_of_the_two_years():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(InterestRevenueExpense=(None, 2_278_408, 300_000)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "44,2 %" in str(refused.value)


def test_a_total_of_assets_that_is_not_there_is_named():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  chart_lines=lines(total_assets=[D(113_011_600_000), D(121_971_823_000), C(None)]))
    missing = bank.check(g)
    assert len(missing) == 1 and missing[0].startswith("el activo total de 2025"), missing


def test_one_year_of_accounts_is_not_enough():
    short = {name: values[-1:] for name, values in lines().items()}
    from metric_support import facts_of

    from valor.calc import Grid

    missing = bank.check(Grid(facts_of(short, years=YEARS[-1:])))
    assert len(missing) == 1 and missing[0].startswith("dos ejercicios de cuentas"), missing


def test_a_gross_income_that_is_not_positive_is_refused_not_divided():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(GrossProfit=(None, -1, 3_046_869)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "no es positivo" in str(refused.value)


# ---- what a person is told: what to record next, and from where ----------------------------------------

ANSWERED = record("insurance_liabilities", 2025, absent=True)


@pytest.mark.parametrize(("without", "measure", "where"), [
    (("customer_loans", 2024), "customer_loans", "balance consolidado"),
    ("insurance_liabilities", "insurance_liabilities", "--absent")])
def test_a_missing_figure_says_how_to_record_it_and_from_where(without, measure, where):
    entries = [e for e in [*records(), ANSWERED]
               if without not in (e["measure"], (e["measure"], e["fiscal_year"]))]
    (said,) = bank.check(bank_grid(entries=entries))
    assert f"printed-measure, medida {measure}, --perimeter group" in said and where in said, said


@pytest.mark.parametrize("measure", ["net_interest_income", "gross_income"])
def test_a_figure_no_tag_gives_is_asked_from_the_income_statement(measure):
    concept = {"net_interest_income": "InterestRevenueExpense", "gross_income": "GrossProfit"}[measure]
    untagged = tagged(**{concept: (None, None, None)})
    missing = bank.check(bank_grid(entries=[*records(), ANSWERED], raw=untagged))
    assert len(missing) == 2, missing
    for said in missing:
        assert f"medida {measure}" in said and "cuenta de pérdidas y ganancias consolidada" in said, said
        assert "no vale" not in said  # nothing was there to refuse


def test_a_record_that_does_not_count_says_why_it_does_not():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True, group=False)]
    (said,) = bank.check(bank_grid(entries=entries))
    assert "registrada sin decir su perímetro" in said, said


def test_two_tagged_figures_that_disagree_are_said_so():
    from valor import banktags

    raw = tagged(GrossProfit=(None, 2_901_478, 3_046_869))
    raw["2025"]["GrossProfit"] = banktags.CONFLICT
    (said,) = bank.check(bank_grid(entries=[*records(), ANSWERED], raw=raw))
    assert said.startswith("el margen bruto de 2025") and "dos cifras distintas" in said, said
