"""The final list of lines of the chart and the checks that apply to each.

``ROLES`` is written by hand: the role of a line (who reads it) and the accounting identities
that run on it. The tests read the engine and fail when the table is out of date, so a new
consumer of a line cannot appear without this table saying so.
"""

import re
from pathlib import Path

import valor
from valor.chart import load_us_gaap
from valor.integrity import identities

# role: "metric" = read by the metrics, compare, latest or the report; "support" = read only by
# derive, the accounting basis or the identities; "display" = stored and shown in `accounts`,
# read by nothing else (the agent reads it in plan 4). Then the identities that run on the line.
ROLES = {
    "revenue": ("metric", ("is_gross_profit",)),
    "cost_of_sales": ("support", ("is_gross_profit",)),
    "gross_profit": ("metric", ("is_gross_profit",)),
    "sga": ("display", ()),
    "rnd": ("display", ()),
    "dep_ppe": ("metric", ()),
    "dep_rou": ("metric", ()),
    "amort_acquired_intangibles": ("metric", ()),
    "amort_other": ("metric", ()),
    "da_total": ("metric", ()),
    "other_operating": ("display", ()),
    "ebit": ("metric", ()),
    "interest_expense_debt": ("metric", ()),
    "lease_interest": ("metric", ()),
    "other_finance_costs": ("display", ()),
    "finance_income": ("display", ()),
    "associates_share": ("display", ()),
    "pretax_profit": ("metric", ()),
    "income_tax": ("metric", ()),
    "discontinued_ops": ("display", ()),
    "net_profit": ("metric", ()),
    "minorities_pl": ("support", ()),
    "net_profit_attrib": ("metric", ()),
    "eps_basic": ("display", ()),
    "eps_diluted": ("metric", ()),
    "shares_basic": ("display", ()),
    "shares_diluted": ("metric", ()),
    "dps": ("metric", ()),
    "cash": ("metric", ()),
    "liquid_investments": ("metric", ()),
    "marketable_current": ("metric", ()),
    "marketable_noncurrent": ("metric", ()),
    "restricted_cash": ("display", ()),
    "client_funds_assets": ("metric", ()),
    "trade_receivables": ("display", ()),
    "inventories": ("display", ()),
    "other_current_assets": ("display", ()),
    "total_current_assets": ("metric", ()),
    "ppe_net": ("metric", ()),
    "ppe_gross": ("display", ()),
    "rou_assets": ("display", ()),
    "goodwill": ("metric", ()),
    "other_intangibles": ("metric", ()),
    "associates_investments": ("metric", ()),
    "other_noncurrent_assets": ("support", ()),
    "total_assets": ("metric", ("bs_balance",)),
    "trade_payables": ("display", ()),
    "st_debt": ("metric", ()),
    "commercial_paper": ("support", ()),
    "st_borrowings_total": ("support", ()),
    "st_borrowings_other": ("support", ()),
    "lt_debt_current": ("metric", ()),
    "lease_current": ("metric", ()),
    "other_current_liabilities": ("support", ()),
    "total_current_liabilities": ("metric", ()),
    "lt_debt": ("metric", ()),
    "lease_noncurrent": ("metric", ()),
    "pension_deficit": ("metric", ()),
    "provisions": ("display", ()),
    "other_noncurrent_liabilities": ("support", ()),
    "client_funds_obligations": ("metric", ()),
    "total_liabilities": ("metric", ("bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "temporary_equity": ("metric", ("bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "equity_attrib": ("metric", ("bs_equity_split", "bs_liabilities_equity_no_minorities")),
    "minorities_bs": ("metric", ("bs_equity_split",)),
    "total_equity": ("metric", ("bs_equity_split", "bs_liabilities_equity")),
    "total_liabilities_and_equity": (
        "support", ("bs_balance", "bs_liabilities_equity", "bs_liabilities_equity_no_minorities")),
    "shares_issued": ("display", ()),
    "treasury_shares": ("display", ()),
    "cfo": ("metric", ("cf_net_change",)),
    "sbc": ("metric", ()),
    "capex_ppe": ("metric", ()),
    "capex_intangibles": ("metric", ()),
    "acquisitions": ("display", ()),
    "disposals": ("display", ()),
    "other_investing": ("display", ()),
    "cfi": ("support", ("cf_net_change",)),
    "dividends_paid": ("metric", ()),
    "buybacks": ("display", ()),
    "share_issuance": ("display", ()),
    "debt_issued": ("display", ()),
    "debt_repaid": ("display", ()),
    "lease_principal_paid": ("metric", ()),
    "interest_paid": ("display", ()),
    "cff": ("support", ("cf_net_change",)),
    "fx_effect": ("support", ("cf_net_change",)),
    "net_change_cash": ("support", ("cf_cash_roll", "cf_net_change")),
    "cash_cf": ("support", ("cf_cash_roll",)),
    "cash_disposal_group": ("support", ("cf_cash_roll",)),
}

# Lines without a US GAAP candidate, and the plan that fills each one. (The US GAAP totals of
# interest are candidates of ``interest_expense_debt``, not of ``other_finance_costs``.)
NO_US_CANDIDATE = {
    "amort_other": "plan 5: IFRS mapping",
    "other_finance_costs": "plan 5: IFRS mapping (total finance costs)",
    "provisions": "plan 5: IFRS mapping",
    "client_funds_obligations": "plan 5: IFRS mapping, proved with Pluxee in plan 7",
}

SRC = Path(valor.__file__).parent
READERS = ("analysis.py", "compare.py", "latest.py", "report.py")
# normalise.py and interim.py name the anchor lines of the ingestion (a statement is judged by
# them); they do not compute anything from a line, so they count as support.
SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py")


def source_of(names):
    return {name: (SRC / name).read_text() for name in names}


def quoted(line_id: str, texts: dict[str, str]) -> bool:
    """The line is named between quotes (a key, or the start of ``"line@year"``) in some file."""
    pattern = re.compile(r"[\"']" + re.escape(line_id) + r"[\"'@]")
    return any(pattern.search(text) for text in texts.values())


def test_the_table_names_exactly_the_89_lines_of_the_chart():
    chart, _ = load_us_gaap()
    assert len(chart.lines) == 89
    assert set(ROLES) == {line.id for line in chart.lines}


def test_the_identities_of_each_line_are_the_ones_the_engine_runs():
    _, mapping = load_us_gaap()
    run: dict[str, set[str]] = {}
    for identity in identities(mapping):
        for _, line, _ in identity.terms:
            run.setdefault(line, set()).add(identity.id)
    assert {line: set(found) for line, (_, found) in ROLES.items() if found} == run


def test_the_role_of_each_line_matches_who_reads_it():
    readers = source_of([*READERS, *(f"metrics/{p.name}" for p in (SRC / "metrics").glob("*.py"))])
    supporters = source_of(SUPPORTERS)
    liquid = {line.id for line in load_us_gaap()[0].lines if line.liquid}  # read by `blocks.liquid`
    for line_id, (role, _) in ROLES.items():
        read = quoted(line_id, readers) or line_id in liquid
        supported = quoted(line_id, supporters)
        found = "metric" if read else "support" if supported else "display"
        assert found == role, (line_id, role, found)


def test_the_lines_without_a_us_gaap_candidate_are_four_and_each_has_an_owner():
    chart, mapping = load_us_gaap()
    empty = {line.id for line in chart.lines if not mapping.for_line(line.id)}
    assert empty == set(NO_US_CANDIDATE)
    assert all(owner.startswith("plan ") for owner in NO_US_CANDIDATE.values())
