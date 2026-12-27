"""What an insurer is not asked (spec of insurers, E)."""

from __future__ import annotations

from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal

from insurer_support import INSURER, analysis, company, facts
from test_latest import company as a_company
from test_latest import run

from valor import kinds, report
from valor.analysis import analyse
from valor.fx import FxBook
from valor.metrics.real_estate import rule_out_lines
from valor.reasons import explain
from valor.store import QuoteRow

RULE = "insurer_kind_rule"


def test_the_free_cash_flow_the_enterprise_value_and_net_debt_are_refused_by_rule():
    found = analysis(price="10")
    series = found["series"]
    for group, name in (("cash", "fcf"), ("cash", "accruals"), ("returns", "roce"), ("returns", "roe"),
                        ("returns", "ebit_margin"), ("solidity", "net_debt"), ("solidity", "current_ratio"),
                        ("per_share", "payout")):
        cells = series[group][name].values()
        assert cells and all(c["reason"] == RULE and c["value"] is None for c in cells), name
    market = found["market"]
    assert all(c["reason"] == RULE for c in market["ev"].values()) and market["ev"]
    assert market["ratios"]["ev_ebit"]["reason"] == RULE
    assert all(c["reason"] == RULE for c in market["yields"].values())
    assert found["fcf_contrast"] is None
    assert "no es falta de datos" in explain(RULE) and "aseguradora" in explain(RULE)
    assert "«Asegurar, reservas, inversiones y solvencia»" in explain(RULE)


def test_every_kind_with_a_rule_table_has_a_reason_the_report_reads():
    ruled = [s for s in kinds.SPECS.values() if s.rule_out is not None]
    assert kinds.SPECS["insurer"] in ruled
    assert all(explain(s.rule_out.reason) != s.rule_out.reason for s in ruled)


def test_an_insurer_has_no_sales_to_grow_or_to_keep_stable():
    found = analysis()
    series = found["series"]
    for group, name in (("returns", "net_margin"), ("growth", "revenue_yoy"), ("growth", "revenue_cagr3")):
        assert all(c["reason"] == RULE for c in series[group][name].values()), name
    assert all(part["reason"] == RULE for part in found["stability"]["revenue_growth"].values())
    assert found["counts"]["falling_revenue_years"]["reason"] == RULE


def test_the_latest_period_of_an_insurer_has_no_sales_either():
    lines = {name: {"current": None, "prior": None} for name in ("revenue", "gross_profit", "net_profit")}
    rule_out_lines(lines, kinds.SPECS["insurer"].rule_out)
    assert all(lines[name][side]["reason"] == RULE
               for name in ("revenue", "gross_profit") for side in ("current", "prior"))
    assert lines["net_profit"]["current"] is None


def figures(node, path=()):
    """(name, figure) of every figure of an answer; the years of a series go under one name."""
    if isinstance(node, dict):
        if "value" in node and ("status" in node or "reason" in node):
            yield path, node
            return
        for key, inner in node.items():
            yield from figures(inner, path if str(key).isdigit() else (*path, key))


def named(answer):
    out: dict[str, list] = {}
    for path, figure in figures(answer):
        out.setdefault(".".join(path), []).append(figure)
    return out


def a_general_company():
    mine = company()
    return replace(mine, detail={k: v for k, v in mine.detail.items() if k != "kind"})


def of_an_insurer(mine):
    return replace(mine, detail={**(mine.detail or {}), "kind": asdict(INSURER)})


def left(general, insured):
    """The figures of ``general`` that ``insured`` still shows: neither ruled out nor anything in between."""
    assert general and general.keys() <= insured.keys(), general.keys() - insured.keys()
    shown = set()
    for name in general:
        ruled = [c.get("reason") == RULE for c in insured[name]]
        if not all(ruled):
            assert not any(ruled), f"{name} is ruled out in some years only"
            shown.add(name)
    return shown


# what an insurer is asked like any company: its dividends and shares, what it earns and keeps, and its price
SHOWN = {
    "series.returns.tax_rate",
    "series.solidity.financial_debt", "series.solidity.leases",
    "series.solidity.goodwill_equity", "series.solidity.goodwill_assets", "series.solidity.client_float",
    *(f"series.growth.{name}{how}" for name in ("eps_diluted",) for how in ("_yoy", "_cagr3", "_cagr5",
                                                                            "_cagr10")),
    "series.per_share.eps_diluted", "series.per_share.shares_diluted", "series.per_share.shares_change",
    "series.per_share.dps",
    "counts.falling_eps_years",
    "market.price", "market.shares", "market.market_cap", "market.ratios.per", "market.ratios.price_book",
}


def test_every_figure_of_a_company_is_for_an_insurer_shown_or_ruled_out():
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    general = analyse(a_general_company(), facts(), quote, FxBook({}), today=date(2026, 12, 27))
    insured = analysis(price="10")
    assert left(named(general), named(insured)) == SHOWN
    assert insured["fcf_contrast"] is None  # the one thing that is no figure


# of the last period: what is left of the flows and the balance sheet without sales, operating result,
# cash of an enterprise value and net debt
SHOWN_LATEST = {
    *(f"{block}.lines.{line}.{side}" for block in ("quarter", "year_to_date")
      for line in ("net_profit_attrib", "cfo") for side in ("current", "prior", "change")),
    "ltm.lines.net_profit_attrib", "ltm.lines.cfo",
    "balance_sheet.financial_debt", "balance_sheet.total_assets",
    "market.shares", "market.price", "market.market_cap", "market.per_cap_ltm",
}


def test_every_figure_of_a_last_period_is_for_an_insurer_shown_or_ruled_out():
    general, insured = run(comp=a_company()), run(comp=of_an_insurer(a_company()))
    assert general["available"] and insured["available"]
    assert left(named(general), named(insured)) == SHOWN_LATEST


def test_no_table_of_an_insurer_has_a_liquidity_row():
    """Neither the liquid assets nor the current ratio, as in a bank: its balance sheet is not split."""
    found = analysis(price="10")
    for name in ("liquid", "current_ratio"):
        assert {c.get("reason") for c in found["series"]["solidity"][name].values()} == {RULE}, name
    shown = "\n".join(report.metrics_tables(found).values())
    assert "Liquidez |" not in shown and "Ratio corriente |" not in shown
    last = run(comp=of_an_insurer(a_company()))
    balance = report.latest_balance_table(last)
    assert "Liquidez |" not in balance and "Ratio corriente |" not in balance and "Activo total |" in balance
    assert "No se muestran, por regla, en una aseguradora: Liquidez; " in report.named_by_kind(
        {"latest_balance": balance}, found)["latest_balance"]
    general = report.latest_balance_table(run(comp=a_company()))
    assert "Liquidez |" in general and "Ratio corriente |" in general
