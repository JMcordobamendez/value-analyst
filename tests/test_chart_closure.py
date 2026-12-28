"""The final list of lines of the chart and the checks that apply to each.

``ROLES`` is written by hand: the role of a line (who reads it) and the accounting identities
that run on it. The tests read the engine and fail when the table is out of date, so a new
consumer of a line cannot appear without this table saying so.

How the roles are found: every ``.py`` under ``src/valor`` is parsed and the string constants
(not docstrings, not comments) that are a line id, or start ``"line@"``, are collected. A
module outside READERS and SUPPORTERS that names a line fails the test: say which group it
belongs to. Reads the scan cannot see are written in ``DYNAMIC``, and an f-string that starts
with the start of a line id (``f"shares_{k}"``) fails unless that exact prefix is in
``DYNAMIC_PREFIXES`` (an exact match: ``f"liquid_{k}"`` does not pass because the lines of the
liquid flag are listed).

Known limits: a line id built some other way (a ``.format``, a concatenation, an f-string that
starts with its variable, a loop over the chart's lines by statement) is not seen; a string that
names a line without reading it (a label) is excluded only as the last argument of ``div(...)``;
a bare label elsewhere, left over after the read is gone, still counts as a read.
"""

import ast
from pathlib import Path

import valor
from valor.chart import load_ifrs, load_us_gaap
from valor.integrity import identities
from valor.metrics.blocks import _liquid_lines

# role: "metric" = read by the metrics, compare, latest or the report; "support" = read only by
# derive, the accounting basis, the identities or the ingestion anchors (normalise, interim);
# "display" = stored and shown in `accounts`, read by nothing else (the agent reads it later).
# Then the identities that run on the line.
ROLES = {
    "revenue": ("metric", ("is_gross_profit",)),
    "cost_of_sales": ("support", ("is_gross_profit",)),
    "gross_profit": ("metric", ("is_gross_profit",)),
    "sga": ("display", ()),
    "rnd": ("support", ()),  # the note allowlist of pdf/assemble.py names it (NOTE_LINES)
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
    "associates_share": ("metric", ()),
    "pretax_profit": ("metric", ()),
    "income_tax": ("metric", ()),
    # read by discontinued.py, a reader: the warning on a year that mixes continuing and
    # discontinued operations (Plan 6); it computes no figure from it
    "discontinued_ops": ("metric", ()),
    "net_profit": ("metric", ()),
    "minorities_pl": ("metric", ()),  # the sum of the parts: whether there are minorities at all
    "net_profit_attrib": ("metric", ()),
    "eps_basic": ("support", ()),  # sharecount.py: the cross-check of a recorded share count
    "eps_diluted": ("metric", ()),
    "shares_basic": ("metric", ()),  # blocks.py, sharecount.py: the cross-checks of a recorded share count
    "shares_diluted": ("metric", ()),
    "dps": ("metric", ()),
    "cash": ("metric", ()),
    "liquid_investments": ("metric", ()),
    "marketable_current": ("metric", ()),
    "marketable_noncurrent": ("metric", ()),
    "other_current_financial_assets": ("metric", ()),
    "restricted_cash": ("support", ()),  # stakes.py: the holding test of a PDF (NOT_STAKES)
    "client_funds_assets": ("metric", ()),
    "trade_receivables": ("support", ()),  # the IFRS 9 event of readings.py names it
    "inventories": ("metric", ()),  # metrics/ffo.py; also the holding test of a PDF (NOT_STAKES, stakes.py)
    "other_current_assets": ("display", ()),
    "total_current_assets": ("metric", ()),
    "ppe_net": ("metric", ()),
    "ppe_gross": ("support", ()),  # the note allowlist of pdf/assemble.py names it (NOTE_LINES)
    # read by `unread_leases` of metrics/blocks.py: the evidence that there are leases nobody tagged, and the
    # size under which it is silent; no figure is computed from it
    "rou_assets": ("metric", ()),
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
    "shares_issued": ("support", ()),  # the note allowlist of pdf/assemble.py names it (NOTE_LINES)
    "treasury_shares": ("support", ()),  # the note allowlist of pdf/assemble.py names it (NOTE_LINES)
    "cfo": ("metric", ("cf_net_change",)),
    "cfo_before_wc": ("metric", ()),
    "wc_change_tagged": ("metric", ()),
    "sbc": ("metric", ()),
    "impairments": ("metric", ()),
    "impairment_goodwill": ("metric", ()),
    "impairment_intangibles": ("metric", ()),
    "disposal_gains_assets": ("metric", ()),
    "disposal_gains_investments": ("metric", ()),
    "associates_dividends": ("metric", ()),
    "associates_undistributed": ("metric", ()),
    "capex_ppe": ("metric", ()),
    "capex_intangibles": ("metric", ()),
    "acquisitions": ("display", ()),
    "disposals": ("display", ()),
    "other_investing": ("display", ()),
    "cfi": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
    "dividends_paid": ("metric", ()),
    "buybacks": ("metric", ()),  # blocks.py: the scale of a recorded repurchase
    "share_issuance": ("display", ()),
    "debt_issued": ("metric", ()),
    "debt_repaid": ("metric", ()),
    "lease_principal_paid": ("metric", ()),
    "interest_paid": ("metric", ()),
    "cff": ("metric", ("cf_net_change",)),  # the report cuts the cash flow after it
    "fx_effect": ("support", ("cf_net_change",)),
    "net_change_cash": ("support", ("cf_cash_roll", "cf_net_change")),
    "cash_cf": ("support", ("cf_cash_roll",)),
    "cash_disposal_group": ("support", ("cf_cash_roll",)),
}

# Lines without a US GAAP candidate, and what fills each one. (The totals of interest and of finance
# costs are candidates of ``interest_expense_debt`` in both tables, never of ``other_finance_costs``.)
NO_US_CANDIDATE = {
    "amort_other": "ifrs: AmortisationExpense (J), mapping_ifrs.toml",
    "other_finance_costs": "no element in either standard",
    "provisions": "ifrs: Provisions, mapping_ifrs.toml",
    "other_current_financial_assets": "ifrs: OtherCurrentFinancialAssets, mapping_ifrs.toml",
    "cfo_before_wc": "ifrs: CashFlowsFromUsedInOperationsBeforeChangesInWorkingCapital, mapping_ifrs.toml",
    "wc_change_tagged": "ifrs: IncreaseDecreaseInWorkingCapital, mapping_ifrs.toml",
    "client_funds_obligations": "an extension in both standards: an override (plan 7)",
}

SRC = Path(valor.__file__).parent
READERS = ("analysis.py", "compare.py", "latest.py", "report.py", "discontinued.py", "bank.py",
           "metrics/*.py")
# normalise.py and interim.py name the anchor lines of the ingestion (a statement is judged by
# them); they do not compute anything from a line, so they count as support. capexzero.py judges a
# stored capex of 0 by the investing flow and the revenue of its period and computes nothing either.
# pdf/assemble.py brings a PDF's net change of cash into the form of the mapping (printed plus the
# exchange-rate effect): ingestion, as normalise.py is. pdf/labels.py names the lines of the profit for the
# year only to refuse a continuing-only profit label mapped to them (Task 18a): a guard of the ingestion.
# sharecount.py compares a recorded share count with the weighted shares, or the profit over the basic EPS,
# of the last fiscal year to refuse it (Plan 7, Task 6): it computes the reference it records with the count,
# and no metric reads it.
# keyfigures.py (Plan 8, Task 5) picks among growth figures analysis.py already computed, by the id of
# the line they are about (``growth("revenue", …)``): it names lines and computes nothing from them.
# reasons.py (Plan 10, part C) names the tagged change of working capital in UNPRINTED_LINES, to hide its
# row from the report and to word the gap that names it: it computes nothing.
# debtsigns.py looks beside the debt lines, at ingestion, for debt no line reads; cli.py (``gaps``) picks the
# long-term debt of each balance sheet to list those concepts. Neither computes a figure of the report.
# stakes.py (sum of the parts) takes the lines that are not stakes from the total assets of a PDF's balance
# sheet, to ask at the import whether the company is a holding: no figure of the report comes from it.
# parts.py names the lines that can or cannot hold a part of a group, only to refuse a recorded part larger
# than them: it computes no metric.
# printed.py (banks, phase 1) compares recorded dividends with the tagged line, only to note that they
# differ.
# breaks.py names the lines each accounting standard moves, only to cut a series there.
# banktags.py takes the day each year closes from the total assets, at the fetch, to read the tags of a
# bank: no figure of the report comes from it.
# kinds.py names lines only to rule their rows out for a kind.
SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py",
              "capexzero.py", "pdf/assemble.py", "pdf/labels.py", "sharecount.py", "keyfigures.py",
              "reasons.py", "debtsigns.py", "cli.py", "stakes.py", "parts.py", "breaks.py", "printed.py",
              "banktags.py", "kinds.py",
              "banknote.py")  # banknote.py names the lines a ratio is built on, only to cut it with them

# Reads that name no line id: each entry says where, and the lines it reads.
DYNAMIC = {
    "the `liquid` flag of the chart, read by metrics/blocks.py `_liquid_lines`":
        frozenset({"liquid_investments", "marketable_current"}),
}
# The exact literal prefixes of f-strings that build a line id, each one for the entry of DYNAMIC
# that lists the lines it can read. None today.
DYNAMIC_PREFIXES: frozenset[str] = frozenset()


def modules_of(patterns):
    return {p for pattern in patterns for p in SRC.glob(pattern)}


def named_lines(path: Path, ids) -> list[tuple[str, int]]:
    """The lines a module names between quotes: string constants other than docstrings, equal to
    an id or starting ``"id@"``, and not the label (last argument) of a ``div(...)``."""
    tree = ast.parse(path.read_text())
    skip = set()
    for node in ast.walk(tree):
        if (isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                and node.body and isinstance(node.body[0], ast.Expr)):
            skip.add(id(node.body[0].value))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "div"
                and node.args):
            skip.add(id(node.args[-1]))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            head = node.value.split("@")[0]
            if head in ids:
                found.append((head, node.lineno))
    return found


def line_prefixes(path: Path, ids) -> list[tuple[str, int]]:
    """f-strings that start with literal text which begins some line id: ``f"shares_{k}"``."""
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.JoinedStr) and len(node.values) > 1:
            first = node.values[0]
            if (isinstance(first, ast.Constant) and first.value
                    and any(i.startswith(first.value) for i in ids)):
                found.append((first.value, node.lineno))
    return found


def test_the_table_names_exactly_the_99_lines_of_the_chart():
    chart, _ = load_us_gaap()
    assert len(chart.lines) == 99
    assert set(ROLES) == {line.id for line in chart.lines}


def test_the_identities_of_each_line_are_the_ones_the_engine_runs():
    _, mapping = load_us_gaap()
    run: dict[str, set[str]] = {}
    for identity in identities(mapping):
        for _, line, _ in identity.terms:
            run.setdefault(line, set()).add(identity.id)
    assert {line: set(found) for line, (_, found) in ROLES.items() if found} == run


def test_the_role_of_each_line_matches_who_reads_it():
    ids = set(ROLES)
    readers, supporters = modules_of(READERS), modules_of(SUPPORTERS)
    read, supported, stray = set(), set(), []
    for path in sorted(SRC.rglob("*.py")):
        for line_id, lineno in named_lines(path, ids):
            if path in readers:
                read.add(line_id)
            elif path in supporters:
                supported.add(line_id)
            else:
                stray.append(f"{path.relative_to(SRC)}:{lineno} names {line_id}")
    assert not stray, f"modules in neither READERS nor SUPPORTERS: {stray}"
    read |= set().union(*DYNAMIC.values())
    found = {line: "metric" if line in read else "support" if line in supported else "display"
             for line in ROLES}
    wrong = {line: (role, found[line]) for line, (role, _) in ROLES.items() if found[line] != role}
    assert not wrong, f"line: (table, code) {wrong}"


def test_no_f_string_builds_the_prefix_of_a_line_id():
    ids = set(ROLES)
    built = [f"{path.relative_to(SRC)}:{lineno} f\"{prefix}...\""
             for path in sorted(SRC.rglob("*.py"))
             for prefix, lineno in line_prefixes(path, ids)
             if prefix not in DYNAMIC_PREFIXES]
    assert not built, f"add the lines these read to DYNAMIC: {built}"


def test_the_dynamic_reads_are_lines_of_the_chart_and_the_liquid_flag_is_listed_whole():
    chart, _ = load_us_gaap()
    assert set().union(*DYNAMIC.values()) <= set(ROLES)
    liquid = {line.id for line in chart.lines if line.liquid}
    assert DYNAMIC["the `liquid` flag of the chart, read by metrics/blocks.py `_liquid_lines`"] == liquid
    assert set(_liquid_lines()) == liquid  # and the code reads exactly the flagged lines


def test_the_lines_without_a_us_gaap_candidate_are_seven_and_each_has_an_owner():
    chart, mapping = load_us_gaap()
    empty = {line.id for line in chart.lines if not mapping.for_line(line.id)}
    assert empty == set(NO_US_CANDIDATE)
    _, ifrs = load_ifrs()
    filled = {line for line, why in NO_US_CANDIDATE.items() if why.startswith("ifrs:")}
    assert filled == {line for line in NO_US_CANDIDATE if ifrs.for_line(line)}
