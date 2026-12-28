"""The latest period of a bank (spec of banks, F): what the rule of the kind refuses is not shown of the
interim figures either, is named under the table and cannot be quoted."""

from __future__ import annotations

from dataclasses import replace

import pytest
from bank_support import BANK
from test_bank_report import ACCOUNTS, answers, company
from test_latest import BALANCE, CHART, MAPPING, TODAY, annual, instant, interim

from valor import kinds
from valor.fx import FxBook
from valor.latest import latest
from valor.references import build_references
from valor.report import report_tables

RULE = "bank_rule"
LINES = ("gross_profit", "ebit", "cfo", "capex", "fcf_before_split")
MARGINS = ("gross_profit_margin", "ebit_margin")
BALANCE_RULED = ("financial_debt", "liquid", "net_debt", "current_ratio")
LABELS = ("Beneficio bruto", "EBIT", "Caja operativa", "Margen bruto", "Deuda financiera", "Liquidez",
          "Ratio corriente")


def half_year(kind=BANK, *, balance=True):
    """Interim figures of a kind, as a half-year imported by PDF leaves them."""
    firm = company()
    firm.detail["kind"] = kind.as_dict()
    facts = interim() + ([instant(line, value) for line, value in BALANCE.items()] if balance else [])
    return latest(firm, annual(), facts, None, FxBook({}), CHART, MAPPING, today=TODAY)


@pytest.mark.parametrize("section", ["quarter", "year_to_date"])
def test_no_general_line_or_margin_of_the_interim_figures(section):
    lines = half_year()[section]["lines"]
    for name in (*LINES, *MARGINS):
        cells = lines[name].values()
        assert cells and all(c["value"] is None and c["reason"] == RULE for c in cells), name
    assert lines["revenue"]["current"]["value"] and lines["net_profit_attrib"]["current"]["value"]


def test_nor_of_the_last_twelve_months():
    lines = half_year()["ltm"]["lines"]
    assert all(lines[name]["value"] is None and lines[name]["reason"] == RULE for name in LINES)
    assert lines["net_profit_attrib"]["value"]


@pytest.mark.parametrize("balance", [True, False])
def test_nor_of_the_interim_balance(balance):
    sheet = half_year(balance=balance)["balance_sheet"]
    assert all(sheet[name]["value"] is None and sheet[name]["reason"] == RULE for name in BALANCE_RULED)
    assert ("total_assets" in sheet) is balance


def built(found):
    analysis, checked = answers(company())
    return (report_tables(analysis, ACCOUNTS, checked, found, None),
            build_references(analysis, ACCOUNTS, checked, found))


def test_the_tables_name_them_under_the_table_as_not_shown_by_rule():
    tables, _ = built(half_year())
    said = "\n".join(text for name, text in tables.items()
                     if name.startswith("latest_") and name != "latest_market")
    for label in LABELS:
        assert f"| {label} |" not in said, label
    assert "No se muestran, por regla, en un banco: " in said and "inmobiliaria" not in said
    ruled = "\n".join(line for line in said.splitlines() if "No se muestran, por regla" in line)
    assert all(label in ruled for label in LABELS)


def test_none_of_them_can_be_quoted():
    _, refs = built(half_year())
    quoted = [r for r in refs if r.startswith(("latest.quarter.", "latest.ytd.", "latest.ltm.",
                                               "latest.balance."))]
    ruled = {*LINES, *MARGINS, *BALANCE_RULED}
    assert not [r for r in quoted if r.split(".")[2] in ruled]
    assert {"latest.quarter.revenue.current", "latest.ltm.net_profit_attrib",
            "latest.balance.total_assets"} <= set(quoted)


def test_the_same_rule_serves_an_insurer(monkeypatch):
    table = kinds.RuleOut(frozenset({"gross_profit", "gross_profit_margin", "financial_debt"}), RULE,
                          quoted=False)
    monkeypatch.setitem(kinds.SPECS, "insurer", replace(kinds.SPECS["insurer"], rule_out=table))
    found = half_year(replace(BANK, kind="insurer"))
    lines, sheet = found["quarter"]["lines"], found["balance_sheet"]
    assert {lines[name]["current"]["reason"] for name in ("gross_profit", "gross_profit_margin")} == {RULE}
    assert lines["ebit"]["current"]["value"] and sheet["financial_debt"]["reason"] == RULE
    assert sheet["liquid"]["value"]
