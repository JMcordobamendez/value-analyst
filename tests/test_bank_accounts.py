"""A bank's own rows outside its block: the ROE with total equity alone, and the names of its accounts."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D

from bank_support import lines
from test_bank_report import YEARS, answers, company

from valor import report

BANK_LINES = {"gross_profit": "Margen bruto (ingresos netos totales)",
              "interest_expense_debt": "Gasto por intereses (depósitos y demás)"}


def roe(firm, **changed):
    analysis, _ = answers(firm, chart_lines=lines(**changed))
    group = analysis["series"]["returns"]["roe"]
    return group.get("result", group)


def general():
    firm = company()
    return replace(firm, detail={k: v for k, v in firm.detail.items() if k != "kind"})


def test_the_roe_of_a_bank_with_total_equity_alone_is_computed_as_its_owners_equity():
    found = roe(company())["2025"]
    profit, old, new = 1_089_976, 5_877_665, 6_411_484
    assert D(found["value"]).quantize(D("0.0001")) == (D(profit) * 2 / (old + new)).quantize(D("0.0001"))
    assert roe(general())["2025"]["value"] is None  # another kind is left as it was


def test_the_roe_of_a_bank_keeps_the_tagged_figure_of_its_owners():
    with_attrib = roe(company(), equity_attrib=[D(5_000_000_000), D(5_500_000_000), D(6_000_000_000)])["2025"]
    expected = D(1_089_976) * 2 / 11_500_000  # not over the total
    assert D(with_attrib["value"]).quantize(D("0.0001")) == expected.quantize(D("0.0001"))


def accounts(years=YEARS):
    cell = {"value": "1000000", "status": "official", "mark": "✓"}
    named = [("gross_profit", "Beneficio bruto"),
             ("interest_expense_debt", "Gasto por intereses de la deuda financiera"),
             ("net_profit_attrib", "Beneficio neto atribuido")]
    return {"currency": "EUR", "fiscal_years": years,
            "lines": [{"line_item": item, "label": label, "statement": "is", "unit": "currency",
                       "values": {str(y): cell for y in years}} for item, label in named]}


def test_the_income_statement_of_a_bank_has_its_own_names_and_the_interest_margin():
    analysis, _ = answers(company())
    named = report.bank_accounts(accounts(), analysis)
    assert [line["label"] for line in named["lines"]] == [
        "Margen de intereses", *BANK_LINES.values(), "Beneficio neto atribuido"]
    margin = named["lines"][0]["values"]
    assert D(margin["2025"]["value"]) == 2_237_092_000 and margin["2023"]["value"] is None
    printed = "\n".join(report.accounts_tables(named).values())
    assert "| Margen de intereses |" in printed and "deuda financiera" not in printed


def test_the_accounts_of_another_kind_are_not_touched():
    analysis, _ = answers(general())
    given = accounts()
    assert report.bank_accounts(given, analysis) is given

