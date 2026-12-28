"""The latest period of an insurer, with made-up interim figures: what its rule refuses is not shown, is named
under the table and cannot be quoted."""

from __future__ import annotations

import pytest
from insurer_support import YEARS, analysis, company, facts
from test_latest import BALANCE, CHART, MAPPING, TODAY, annual, instant, interim

from valor.fx import FxBook
from valor.latest import latest
from valor.metrics.graham import graham
from valor.references import build_references
from valor.report import report_tables

RULE = "insurer_kind_rule"
LINES = ("revenue", "gross_profit", "ebit", "cfo", "capex", "fcf_before_split")
MARGINS = ("gross_profit_margin", "ebit_margin", "net_profit_attrib_margin")
BALANCE_RULED = ("liquid", "net_debt", "current_ratio")
NAMED = ("Ventas", "Beneficio bruto", "EBIT", "Caja operativa", "Margen bruto", "Margen neto", "Liquidez",
         "Ratio corriente")


def half_year():
    figures = interim() + [instant(line, value) for line, value in BALANCE.items()]
    return latest(company(), annual(), figures, None, FxBook({}), CHART, MAPPING, today=TODAY)


def built():
    checked = graham(company(), facts(), None, FxBook({}), today=TODAY)
    accounts = {"currency": "EUR", "fiscal_years": YEARS, "lines": []}
    found, figures = analysis(), half_year()
    return (report_tables(found, accounts, checked, figures, None),
            build_references(found, accounts, checked, figures))


def test_the_operating_cash_flow_is_not_shown_it_is_mostly_money_of_the_insured():
    found = half_year()
    for section in ("quarter", "year_to_date"):
        cells = found[section]["lines"]["cfo"].values()
        assert cells and all(c["value"] is None and c["reason"] == RULE for c in cells), section
    assert found["ltm"]["lines"]["cfo"]["reason"] == RULE


@pytest.mark.parametrize("label", NAMED)
def test_what_is_refused_is_named_under_the_table_of_an_insurer(label):
    tables, _ = built()
    said = "\n".join(text for name, text in tables.items()
                     if name.startswith("latest_") and name != "latest_market")
    assert f"| {label} |" not in said
    ruled = [line for line in said.splitlines() if "No se muestran, por regla, en una aseguradora: " in line]
    assert any(label in line for line in ruled) and "inmobiliaria" not in said and "banco" not in said


def test_what_is_shown():
    tables, _ = built()
    for name in ("latest_quarter", "latest_ytd", "latest_ltm"):
        assert "| Beneficio atribuible |" in tables[name], name
    assert "| Activo total |" in tables["latest_balance"]


def test_none_of_what_is_refused_can_be_quoted():
    _, refs = built()
    quoted = [r for r in refs if r.startswith(("latest.quarter.", "latest.ytd.", "latest.ltm.",
                                               "latest.balance."))]
    ruled = {*LINES, *MARGINS, *BALANCE_RULED}
    assert not [r for r in quoted if r.split(".")[2] in ruled]
    assert {"latest.quarter.net_profit_attrib.current", "latest.ltm.net_profit_attrib",
            "latest.balance.total_assets"} <= set(quoted)


def test_no_ratio_over_an_ev_can_be_quoted_and_the_price_ratios_can():
    _, refs = built()
    quoted = {r.split(".")[2] for r in refs if r.startswith("latest.market.")}
    assert not quoted & {"adjusted_ev", "ev_ebit_ltm", "ev_with_leases", "fcf_yield_ltm"}
    assert {"shares", "market_cap", "per_cap_ltm"} <= quoted
