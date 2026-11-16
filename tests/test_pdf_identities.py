"""Check 1 on a PDF candidate: the identities of the chart, tables that sum, cross-checks (Plan 6, Task 8)."""

import ast
import itertools
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pdf_support import acme_statements

from valor import derive
from valor.chart import load_ifrs
from valor.pdf import identities
from valor.pdf.candidates import Candidate
from valor.pdf.identities import PdfChecksError, Reading, covering, load_checks, verdicts

CHART, MAPPING = load_ifrs()
SIGNS = load_checks(CHART).signs
M, K, CENT = Decimal(10**6), Decimal(10**3), Decimal("0.01")
STATEMENT = {"is": "income", "bs": "balance", "cf": "cash_flow"}
DATES = {"current": (date(2024, 1, 1), date(2024, 12, 31)),
         "comparative": (date(2023, 1, 1), date(2023, 12, 31))}
_ids = itertools.count(1)


def mm(amount) -> Decimal:
    return Decimal(str(amount)) * M


def _text(value: Decimal, unit: Decimal) -> str:
    places = max(0, -unit.as_tuple().exponent) if unit < 1 else 0
    body = f"{abs(value) / unit:,.{places}f}" if unit >= 1 else f"{abs(value):,.{places}f}"
    return f"({body})" if value < 0 else body


def rd(line, value, *, unit=M, col="current", report="r1", table=None, role=None, in_total=1,
       printed=None, statement=None, derived=False, dates=None, cid=None) -> Reading:
    """A reading of ``line``; ``value`` is absolute (use ``mm``) and ``unit`` the last printed digit."""
    value = Decimal(value)
    chart_line = CHART.line(line)
    start, end = dates or DATES[col]
    cid = cid or f"c{next(_ids)}"
    year = end.year
    cand = Candidate(cid, statement or STATEMENT[chart_line.statement], line,
                     printed or _text(value, unit), col, year, 1, "millions", "EUR", table, role,
                     in_total, None, derived)
    return Reading(cand, line, value, unit, year, start if chart_line.kind == "flow" else None, end,
                   col, report)


def run(readings, **kw):
    return covering(readings, CHART, MAPPING, **kw)


# ---------------------------------------------------------------------------------------------------
# Acme, the company that balances

ACME_LINE = {
    "Revenue": "revenue", "Cost of sales": "cost_of_sales", "Operating expenses": "sga",
    "Operating profit": "ebit", "Finance costs": "interest_expense_debt",
    "Profit before tax": "pretax_profit", "Income tax": "income_tax", "Net profit": "net_profit",
    "Cash and cash equivalents": "cash", "Trade receivables": "trade_receivables",
    "Inventories": "inventories", "Property, plant and equipment": "ppe_net",
    "Total assets": "total_assets", "Trade payables": "trade_payables", "Borrowings": "lt_debt",
    "Total liabilities": "total_liabilities", "Total equity": "total_equity",
    "Total equity and liabilities": "total_liabilities_and_equity",
    "Net cash from operating activities": "cfo", "Net cash from investing activities": "cfi",
    "Net cash from financing activities": "cff", "Net change in cash": "net_change_cash",
    "Cash at end of the year": "cash_cf",
}


def acme(year=2024, report="r1", tweak=None) -> list[Reading]:
    """Acme's readings; ``tweak(line, column, value)`` may change a value."""
    out = []
    for lines in acme_statements(year).values():
        for ln in lines:
            line = ACME_LINE.get(ln.label)
            if line is None:
                continue
            for col, value in (("current", ln.current), ("comparative", ln.comparative)):
                value = mm(value) if tweak is None else tweak(line, col, mm(value))
                stored = abs(value) if SIGNS.get(line) == 1 else value  # the plan's sign, not the page's
                out.append(rd(line, stored, col=col, report=report, table=ln.table, role=ln.role,
                              in_total=ln.in_total, printed=_text(value, M)))
    return out


def by_line(readings, line, col="current") -> Reading:
    return next(r for r in readings if r.line_item == line and r.column == col)


def ok(verdict_map, reading) -> bool:
    return verdict_map[reading.candidate.id].ok


# ---------------------------------------------------------------------------------------------------


def test_a_balanced_statement_covers_its_lines():
    readings = acme()
    cov = run(readings)
    assert cov.failed == [] and cov.flags == []
    for line in ("total_assets", "total_liabilities_and_equity", "total_liabilities", "total_equity",
                 "cfo", "cfi", "cff", "net_change_cash", "ebit", "revenue", "cost_of_sales", "sga"):
        assert cov.covered[line], line
    assert "bs_balance" in cov.covered["total_assets"]
    assert "table:ebit" in cov.covered["ebit"]
    # a line no identity names stays out, however well it reads
    for line in ("cash", "trade_receivables", "inventories", "ppe_net", "net_profit", "cash_cf"):
        assert line not in cov.covered, line
    v = verdicts(readings, cov)
    assert ok(v, by_line(readings, "total_assets"))
    assert ok(v, by_line(readings, "total_assets", "comparative"))
    assert v[by_line(readings, "cash").candidate.id] == identities.Verdict(False, "1", "no_check", {})


def test_an_unbalanced_balance_sheet_fails_every_line_that_names_it():
    readings = acme(tweak=lambda line, col, v: v + mm(1000) if (line, col) == ("total_assets", "current")
                    else v)
    cov = run(readings)
    assert [f.check_id for f in cov.failed] == ["bs_balance"]
    assert set(cov.failed[0].lines) == {"total_assets", "total_liabilities_and_equity"}
    v = verdicts(readings, cov)
    for line in ("total_assets", "total_liabilities_and_equity"):
        verdict = v[by_line(readings, line).candidate.id]
        assert (verdict.ok, verdict.check, verdict.why) == (False, "1", "identity")
    # the comparative column balances, and the lines no failing identity names keep their cover
    assert ok(v, by_line(readings, "total_assets", "comparative"))
    assert ok(v, by_line(readings, "total_liabilities")) and ok(v, by_line(readings, "total_equity"))


def table(parts, total, *, name="t", unit=M, in_totals=(), printed=None, **kw):
    """Parts and total (absolute values) of one table of lines in the income statement."""
    lines = ["revenue", "cost_of_sales", "sga", "other_operating", "rnd"]
    rows = [rd(lines[i], v, unit=unit, table=name, role="part",
               in_total=in_totals[i] if i < len(in_totals) else 1, **kw)
            for i, v in enumerate(parts)]
    rows.append(rd("ebit", total, unit=unit, table=name, role="total", **kw))
    return rows


def test_the_tolerance_is_one_unit_of_the_last_printed_digit_per_summed_line():
    # three summed lines, so three units of 1: 1 + 1 + 1 passes, a fourth does not
    assert run(table([mm(100), mm(50)], mm(153))).failed == []
    cov = run(table([mm(100), mm(50)], mm(154)))
    assert [f.check_id for f in cov.failed] == ["table:t"]


def test_an_identity_tolerates_one_unit_per_line_it_sums():
    # total assets less total liabilities and equity: two lines, two units
    def balance(assets):
        return [rd("total_assets", mm(assets)), rd("total_liabilities_and_equity", mm(100))]

    assert run(balance(102)).failed == []
    assert [f.check_id for f in run(balance(103)).failed] == ["bs_balance"]


def test_the_tolerance_comes_from_the_declared_scale_and_the_printed_decimals_not_from_trailing_zeros():
    # «1,000» and «500» in thousands: a unit is 10^3, however many zeros the number carries
    parts = [Decimal(1_000_000), Decimal(500_000)]
    assert run(table(parts, Decimal(1_502_000), unit=K)).failed == []
    assert run(table(parts, Decimal(1_504_000), unit=K)).failed != []
    # «12» and «7» in millions: a unit is 10^6
    assert run(table([mm(12), mm(7)], mm(22))).failed == []
    assert run(table([mm(12), mm(7)], mm(23))).failed != []
    # «6.16» and «3.00» in units: a unit is 0.01
    parts = [Decimal("6.16"), Decimal("3.00")]
    assert run(table(parts, Decimal("9.17"), unit=CENT)).failed == []
    assert run(table(parts, Decimal("9.20"), unit=CENT)).failed != []


def test_thousands_vs_millions_in_one_line_breaks_the_identity():
    # one line read in thousands (1/1000 of its value, a unit of 10^3) among lines in millions
    readings = acme(tweak=lambda line, col, v: v / 1000 if line == "total_liabilities_and_equity" else v)
    readings = [r if r.line_item != "total_liabilities_and_equity" else
                Reading(r.candidate, r.line_item, r.value, K, r.fiscal_year, r.period_start,
                        r.period_end, r.column, r.report_id) for r in readings]
    assert "bs_balance" in {f.check_id for f in run(readings).failed}


def test_a_table_that_sums_to_its_printed_total_covers_its_parts():
    cov = run(acme())
    for line in ("revenue", "cost_of_sales", "sga", "ebit"):
        assert "table:ebit" in cov.covered[line]


def test_a_table_that_does_not_sum_fails_its_parts():
    readings = acme(tweak=lambda line, col, v: v + mm(10) if (line, col) == ("ebit", "current") else v)
    cov = run(readings)
    assert [f.check_id for f in cov.failed] == ["table:ebit"]
    v = verdicts(readings, cov)
    for line in ("revenue", "cost_of_sales", "sga", "ebit"):
        verdict = v[by_line(readings, line).candidate.id]
        assert (verdict.ok, verdict.why) == (False, "identity")
        assert ok(v, by_line(readings, line, "comparative"))


def test_a_table_sums_the_printed_value_with_its_sign_not_the_plan_sign():
    # the plan stores a cost positive, the page prints it in brackets: the table adds what is printed
    rows = table([mm(1000), mm(600)], mm(400), printed=None)
    rows[1] = rd("cost_of_sales", mm(600), table="t", role="part", printed="(600)")
    assert run(rows).failed == []
    assert run(rows).covered["cost_of_sales"] == ["table:t"]


def test_in_total_minus_one_subtracts_a_part():
    rows = table([mm(100), mm(30)], mm(70), in_totals=(1, -1))
    cov = run(rows)
    assert cov.failed == [] and cov.covered["ebit"] == ["table:t"]
    wrong = table([mm(100), mm(30)], mm(70))
    assert run(wrong).failed != []


def test_a_table_without_a_total_or_with_two_is_a_candidate_error():
    for rows in (table([mm(100), mm(50)], mm(150))[:-1],
                 table([mm(100), mm(50)], mm(150)) + [rd("ebit", mm(150), table="t", role="total")]):
        cov = run(rows)
        assert [(f.check_id, f.why) for f in cov.failed] == [("table_shape", "table_shape")]
        assert "ebit" not in cov.covered and "revenue" not in cov.covered
        verdict = verdicts(rows, cov)[rows[0].candidate.id]
        assert (verdict.ok, verdict.why) == (False, "table_shape")


def test_a_table_with_an_unmapped_row_is_not_checked_and_covers_nothing():
    # the unmapped row (a debt row printed «0») is not a reading: without it the table sums
    rows = [rd("revenue", mm(100), table="t", role="part"), rd("ebit", mm(100), table="t", role="total")]
    assert run(rows).covered["ebit"] == ["table:t"]
    cov = run(rows, unmapped_tables={("r1", "t")})
    assert cov.covered == {} and cov.failed == [] and ("r1", "current", "table:t") in cov.not_checked
    assert verdicts(rows, cov)[rows[0].candidate.id].why == "no_check"
    # another report's table of the same name is not the unmapped one
    assert run(rows, unmapped_tables={("r2", "t")}).covered["ebit"] == ["table:t"]


def test_a_line_in_no_identity_nor_table_cannot_be_covered():
    readings = acme()
    cov = run(readings)
    verdict = verdicts(readings, cov)[by_line(readings, "trade_receivables").candidate.id]
    assert (verdict.ok, verdict.check, verdict.why) == (False, "1", "no_check")


def test_a_zero_tied_to_no_identity_cannot_be_pdf_checked():
    rows = [rd("capex_ppe", Decimal(0), printed="0")]
    cov = run(rows)
    assert cov.covered == {}
    assert verdicts(rows, cov)[rows[0].candidate.id].why == "no_check"


def test_a_derived_other_line_cannot_make_a_subtotal_close():
    rows = table([mm(100), mm(50)], mm(175))
    rows.append(rd("other_operating", mm(25), table="t", role="part", derived=True))
    cov = run(rows)
    assert [f.check_id for f in cov.failed] == ["table:t"]
    derived = next(r for r in rows if r.candidate.derived)
    assert verdicts(rows, cov)[derived.candidate.id].why == "no_check"


def test_an_identity_with_a_missing_entry_is_not_checked_and_covers_nothing():
    rows = [rd("net_change_cash", mm(20)), rd("cfo", mm(50)), rd("cfi", mm(-30))]  # no cff
    cov = run(rows)
    assert ("r1", "current", "cf_net_change") in cov.not_checked
    assert cov.covered == {} and cov.failed == []


def test_the_evaluator_has_none_of_the_xbrl_leniencies():
    # gross profit is 50 off, and another printed figure of 50 would bridge it in XBRL: it fails here
    rows = [rd("gross_profit", mm(450)), rd("revenue", mm(1000)), rd("cost_of_sales", mm(600)),
            rd("other_operating", mm(50))]
    assert [f.check_id for f in run(rows).failed] == ["is_gross_profit"]


def cash(*, net_change, fx=None, opening=100, closing, cfo=50, cfi=-20, cff=-10, dates=None,
         flow_dates=None):
    rows = [rd("cfo", mm(cfo)), rd("cfi", mm(cfi)), rd("cff", mm(cff)),
            rd("net_change_cash", mm(net_change), dates=flow_dates),
            rd("cash_cf", mm(closing)), rd("cash_cf", mm(opening), col="comparative", dates=dates)]
    if fx is not None:
        rows.append(rd("fx_effect", mm(fx)))
    return rows


def test_the_cash_identity_closes_with_the_comparative_balance_as_opening_cash():
    rows = cash(net_change=20, fx=30, closing=150)  # opening + net change + fx = closing
    cov = run(rows)
    assert cov.failed == []
    for line in ("cash_cf", "net_change_cash", "fx_effect", "cfo"):
        assert cov.covered[line], line
    assert "cf_cash_roll" in cov.covered["cash_cf"]


def test_a_report_that_declares_the_net_change_after_fx_closes_without_adding_fx():
    rows = cash(net_change=50, fx=30, closing=150)  # the net change already holds the fx effect
    cov = run(rows, layouts={"r1": True})
    assert cov.failed == []
    for line in ("cash_cf", "net_change_cash", "fx_effect"):
        assert cov.covered[line], line


def test_a_wrong_declaration_of_the_cash_layout_fails_the_cash_identities_and_never_tries_the_other():
    for rows, declared in ((cash(net_change=20, fx=30, closing=150), True),
                           (cash(net_change=50, fx=30, closing=150), False)):
        cov = run(rows, layouts={"r1": declared})
        assert {f.check_id for f in cov.failed} == {"cf_net_change", "cf_cash_roll"}
        assert "cash_cf" not in cov.covered and "net_change_cash" not in cov.covered
        verdict = verdicts(rows, cov)[rows[3].candidate.id]
        assert (verdict.ok, verdict.why) == (False, "identity")


def test_the_cash_identity_pairs_a_52_week_year_by_date_not_by_twelve_months():
    year = (date(2023, 12, 31), date(2024, 12, 28))  # a 52-week year: the previous one ended 2023-12-28
    rows = cash(net_change=20, fx=30, closing=150, flow_dates=year,
                dates=(date(2022, 12, 31), date(2023, 12, 28)))
    assert run(rows).covered["cash_cf"] == ["cf_cash_roll"]
    # a previous period that ended three weeks before this one starts is a change of fiscal year
    far = cash(net_change=20, fx=30, closing=150, flow_dates=year,
               dates=(date(2022, 12, 31), date(2023, 12, 10)))
    cov = run(far)
    assert "cash_cf" not in cov.covered and ("r1", "current", "cf_cash_roll") in cov.not_checked


def test_a_report_without_an_fx_row_covers_cash_cf_through_the_cash_roll():
    rows = cash(net_change=20, closing=120)
    cov = run(rows, layouts={"r1": True})
    assert cov.failed == [] and cov.covered["cash_cf"] == ["cf_cash_roll"]
    v = verdicts(rows, cov)
    assert v[rows[4].candidate.id].ok
    # the missing row counts as zero and the verdict says so
    assert v[rows[3].candidate.id].ok and "fx_effect" in v[rows[3].candidate.id].detail["assumed_absent"]


def test_the_same_report_declared_false_leaves_cash_cf_without_a_check():
    rows = cash(net_change=20, closing=120)
    cov = run(rows, layouts={"r1": False})
    assert "cash_cf" not in cov.covered and ("r1", "current", "cf_cash_roll") in cov.not_checked
    assert verdicts(rows, cov)[rows[4].candidate.id].why == "no_check"


def eps_rows(eps, *, profit=100, shares=100, unit=CENT, name="eps_basic", share_line="shares_basic"):
    return [rd("net_profit_attrib", mm(profit)), rd(share_line, mm(shares)),
            rd(name, Decimal(eps), unit=unit)]


def test_eps_is_cross_checked_against_profit_and_weighted_shares():
    cov = run(eps_rows("1.00"))
    assert cov.failed == [] and cov.flags == []
    for line in ("eps_basic", "net_profit_attrib", "shares_basic"):
        assert cov.covered[line] == ["eps_basic"]
    # a gap leaves the EPS uncovered and says so; it fails nothing
    bad = run(eps_rows("1.05"))
    assert bad.failed == [] and [f.check_id for f in bad.flags] == ["eps_basic"]
    assert bad.covered == {}
    # the diluted EPS uses the diluted shares
    assert run(eps_rows("0.80", shares=125, name="eps_diluted", share_line="shares_diluted")).covered
    assert not run(eps_rows("0.80", shares=100, name="eps_diluted", share_line="shares_diluted")).covered


def test_eps_tolerance_is_the_larger_of_one_percent_and_half_the_last_printed_digit():
    # 0.25: one percent is 0.0025, half a cent is 0.005
    assert "eps_basic" in run(eps_rows("0.25", profit="25.4")).covered       # 0.254, off by 0.004
    assert "eps_basic" not in run(eps_rows("0.25", profit="25.6")).covered   # 0.256, off by 0.006
    # 10.00: one percent is 0.10, half a cent 0.005
    assert "eps_basic" in run(eps_rows("10.00", profit=1009)).covered        # 10.09
    assert "eps_basic" not in run(eps_rows("10.00", profit=1011)).covered    # 10.11


def test_profit_and_shares_are_covered_by_the_eps_only_within_one_percent():
    cov = run(eps_rows("0.25", profit="25.4"))  # passes on the half digit, not within 1 %
    assert list(cov.covered) == ["eps_basic"]


def test_a_failing_eps_does_not_fail_a_profit_the_table_covers():
    # a hybrid coupon: the EPS is after it, the attributable profit before it
    rows = [rd("net_profit_attrib", mm(100), table="p", role="part"),
            rd("net_profit", mm(100), table="p", role="total"),
            rd("shares_basic", mm(100)), rd("eps_basic", Decimal("0.90"), unit=CENT)]
    cov = run(rows)
    assert cov.failed == [] and [f.check_id for f in cov.flags] == ["eps_basic"]
    v = verdicts(rows, cov)
    assert v[rows[0].candidate.id].ok and v[rows[1].candidate.id].ok
    assert v[rows[3].candidate.id].why == "no_check" and v[rows[2].candidate.id].why == "no_check"


def test_a_tiny_profit_over_many_shares_leaves_the_eps_uncovered_and_the_rest_alone():
    rows = [rd("net_profit_attrib", mm(5)), rd("shares_basic", mm(100)),
            rd("eps_basic", Decimal("0.055"), unit=Decimal("0.001"))]
    cov = run(rows)
    assert cov.failed == [] and cov.covered == {}
    assert [f.check_id for f in cov.flags] == ["eps_basic"]


def test_shares_printed_as_zero_are_not_checked_never_a_division_by_zero():
    cov = run(eps_rows("1.00", shares=0))
    assert ("r1", "current", "eps_basic") in cov.not_checked and cov.failed == [] and cov.covered == {}


def dividends(paid, *, dps="1.10", shares=100, financing=False):
    rows = [rd("dividends_paid", mm(-paid), printed=None), rd("shares_basic", mm(shares)),
            rd("dps", Decimal(dps), unit=CENT, col="comparative")]
    if financing:
        rows = [r if r.line_item != "dividends_paid" else
                rd("dividends_paid", mm(-paid), table="fin", role="part") for r in rows]
        rows += [rd("buybacks", mm(-40), table="fin", role="part"),
                 rd("cff", mm(-paid - 40), table="fin", role="total")]
    return rows


def test_dividends_paid_compare_with_the_dps_of_the_previous_year_and_a_failure_only_flags():
    rows = dividends(110)  # 1.10 x 100 million
    cov = run(rows)
    assert cov.failed == [] and cov.flags == []
    assert cov.covered["dps"] == ["dividends_paid"] and cov.covered["dividends_paid"] == ["dividends_paid"]
    assert run(dividends(114)).flags == []                    # inside 5 %
    bad = run(dividends(150))
    assert bad.failed == [] and [f.check_id for f in bad.flags] == ["dividends_paid"]
    assert set(bad.flags[0].lines) == {"dividends_paid", "dps"}
    # a failing cross-check leaves dps without a check
    assert "dps" not in bad.covered
    assert verdicts(rows, bad)[rows[2].candidate.id].why == "no_check"


def test_a_failing_dividend_cross_check_does_not_quarantine_a_line_the_financing_table_covers():
    rows = dividends(110, dps="2.00", financing=True)
    cov = run(rows)
    assert cov.failed == [] and [f.check_id for f in cov.flags] == ["dividends_paid"]
    assert cov.covered["dividends_paid"] == ["table:fin"]
    assert verdicts(rows, cov)[rows[0].candidate.id].ok


def test_a_passing_dividend_cross_check_covers_dps_and_a_failing_one_leaves_dps_uncovered():
    good, bad = run(dividends(110)), run(dividends(300))
    assert "dps" in good.covered and "dps" not in bad.covered


def note_table(total=100, **kw):
    return [rd("dep_ppe", mm(60), table="da", role="part", statement="notes", **kw),
            rd("amort_other", mm(40), table="da", role="part", statement="notes", **kw),
            rd("da_total", mm(total), table="da", role="total", statement="notes", **kw)]


def test_a_note_table_ties_to_the_official_esef_total_when_given():
    year_end = date(2024, 12, 31)
    cov = run(note_table(), official={("da_total", year_end): mm(100)})
    assert cov.failed == [] and "tie_official:da_total" in cov.covered["da_total"]
    cov = run(note_table(), official={("da_total", year_end): mm(103)})
    assert [f.check_id for f in cov.failed] == ["tie_official:da_total"]
    # without an official figure the total ties to the face of the same report
    face = rd("da_total", mm(100), statement="cash_flow")
    cov = run(note_table() + [face])
    assert cov.failed == [] and "tie:da_total" in cov.covered["da_total"]
    assert "tie_official:da_total" not in cov.covered["da_total"]
    cov = run(note_table() + [rd("da_total", mm(90), statement="cash_flow")])
    assert "tie:da_total" in [f.check_id for f in cov.failed]


def test_a_swapped_pair_inside_a_subtotal_still_sums_and_is_left_to_check_0():
    rows = table([mm(60), mm(100)], mm(160))  # the two values sit on each other's label
    assert run(rows).failed == [] and run(rows).covered["ebit"] == ["table:t"]


def test_the_identities_never_call_derive(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("derive was called")

    for name in dir(derive):
        if not name.startswith("__") and callable(getattr(derive, name)):
            monkeypatch.setattr(derive, name, boom)
    readings = acme()
    verdicts(readings, run(readings))
    tree = ast.parse(Path(identities.__file__).read_text(encoding="utf-8"))
    imported = [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                 for alias in node.names]
    imported += [alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                 for alias in node.names]
    assert not [name for name in imported if "derive" in name.split(".")]


def test_verdicts_refuse_ids_repeated_across_reports():
    readings = [rd("total_assets", mm(1), cid="c1"), rd("total_assets", mm(1), cid="c1", report="r2")]
    with pytest.raises(ValueError):
        verdicts(readings, run(readings))


# ---------------------------------------------------------------------------------------------------
# The sign the plan stores


def test_a_cost_printed_in_brackets_and_stored_negative_fails_with_sign():
    rows = [rd("revenue", mm(1000), table="t", role="part"),
            rd("cost_of_sales", mm(-600), table="t", role="part", printed="(600)"),
            rd("ebit", mm(400), table="t", role="total")]
    cov = run(rows)
    assert [(f.check_id, f.why) for f in cov.failed] == [("sign:cost_of_sales", "sign")]
    assert cov.covered == {}  # the table sums on the printed figures, and still covers nothing
    v = verdicts(rows, cov)
    assert (v[rows[1].candidate.id].ok, v[rows[1].candidate.id].why) == (False, "sign")
    assert v[rows[0].candidate.id].why == "no_check" and v[rows[2].candidate.id].why == "no_check"


def test_the_same_cost_stored_positive_is_covered():
    rows = [rd("revenue", mm(1000), table="t", role="part"),
            rd("cost_of_sales", mm(600), table="t", role="part", printed="(600)"),
            rd("ebit", mm(400), table="t", role="total")]
    cov = run(rows)
    assert cov.failed == [] and cov.covered["cost_of_sales"] == ["table:t"]


def test_a_capex_stored_positive_fails_with_sign_and_a_zero_never_does():
    rows = [rd("capex_ppe", mm(500))]
    cov = run(rows)
    assert [(f.check_id, f.why) for f in cov.failed] == [("sign:capex_ppe", "sign")]
    assert verdicts(rows, cov)[rows[0].candidate.id].why == "sign"
    zero = [rd("capex_ppe", Decimal(0), printed="0")]
    assert run(zero).failed == [] and verdicts(zero, run(zero))[zero[0].candidate.id].why == "no_check"
    assert run([rd("capex_ppe", mm(-500))]).failed == []


# ---------------------------------------------------------------------------------------------------
# Tolerance, repeated readings, fallbacks


def test_an_identity_takes_its_tolerance_from_the_printed_unit_not_from_the_zeros():
    # «1,000» and «1,004» in thousands: 4 thousand apart, two units of 10^3 allow 2 thousand
    rows = [rd("total_assets", Decimal(1_000_000), unit=K), rd("total_liabilities_and_equity",
                                                                Decimal(1_004_000), unit=K)]
    assert [f.check_id for f in run(rows).failed] == ["bs_balance"]
    rows[1] = rd("total_liabilities_and_equity", Decimal(1_002_000), unit=K)
    assert run(rows).failed == []


def test_an_absent_optional_line_adds_no_tolerance():
    # net change 24 against 50 - 20 - 10 = 20: four units pass, five do not (the absent fx adds none)
    assert run(cash(net_change=24, closing=124), layouts={"r1": True}).failed == []
    assert [f.check_id for f in run(cash(net_change=25, closing=125), layouts={"r1": True}).failed
            ] == ["cf_net_change"]


def test_a_line_read_twice_takes_the_finest_unit_in_either_order():
    big = Decimal(10**9)
    for first, second in ((M, K), (K, M)):
        rows = [rd("total_assets", big, unit=first), rd("total_assets", big, unit=second,
                                                         statement="notes"),
                rd("total_liabilities_and_equity", big + 3 * K, unit=K)]
        # the finest unit is 10^3: two of them do not cover a gap of three
        assert [f.check_id for f in run(rows).failed] == ["bs_balance"]


def test_two_different_readings_of_one_line_are_a_failure_and_close_nothing():
    rows = [rd("total_assets", mm(100)), rd("total_assets", mm(150), statement="notes"),
            rd("total_liabilities_and_equity", mm(100))]
    cov = run(rows)
    assert [f.check_id for f in cov.failed] == ["conflict:total_assets"]
    assert "bs_balance" not in cov.covered.get("total_liabilities_and_equity", [])
    v = verdicts(rows, cov)
    assert v[rows[0].candidate.id].why == "identity" and v[rows[1].candidate.id].why == "identity"


def test_a_minus_sign_of_unicode_counts_as_negative_in_a_table():
    rows = [rd("revenue", mm(1000), table="t", role="part"),
            rd("cost_of_sales", mm(600), table="t", role="part", printed="\u2212600"),
            rd("ebit", mm(400), table="t", role="total")]
    assert run(rows).failed == []


def test_the_balance_sheet_without_a_total_of_liabilities_and_equity_closes_on_its_parts():
    rows = [rd("total_assets", mm(100)), rd("total_liabilities", mm(60)), rd("total_equity", mm(40))]
    assert run(rows).covered.get("total_assets") == ["bs_balance"]
    rows[2] = rd("total_equity", mm(30))
    assert [f.check_id for f in run(rows).failed] == ["bs_balance"]


def test_the_dividend_cross_check_covers_neither_shares_nor_the_dps_of_the_current_year():
    rows = dividends(110) + [rd("dps", Decimal("5.00"), unit=CENT)]  # the DPS of N, declared later
    cov = run(rows)
    assert cov.flags == [] and "shares_basic" not in cov.covered
    assert set(cov.covered) == {"dps", "dividends_paid"}
    assert cov.covered_cids[(rows[2].report_id, rows[2].candidate.id)] == ["dividends_paid"]
    assert (rows[-1].report_id, rows[-1].candidate.id) not in cov.covered_cids


def test_an_official_figure_of_another_year_is_not_the_official_figure():
    cov = run(note_table(), official={("da_total", date(2023, 12, 31)): mm(300)})
    assert cov.failed == [] and "tie_official:da_total" not in cov.covered.get("da_total", [])
    assert ("r1", "current", "tie:da_total") in cov.not_checked


# ---------------------------------------------------------------------------------------------------
# The checks file


GOOD = """
version = "t"
[[eps]]
id = "e"
eps = "eps_basic"
profit = "net_profit_attrib"
shares = "shares_basic"
relative = "0.01"
why = "w"
[dividends]
id = "d"
paid = "dividends_paid"
per_share = "dps"
shares = "shares_basic"
relative = "0.05"
why = "w"
[[tie]]
line = "da_total"
why = "w"
[[sign]]
line = "revenue"
stored = "positive"
"""


def code_of(text) -> str:
    try:
        load_checks(CHART, text=text)
    except Exception as exc:  # anything but the coded error is an assertion failure
        assert isinstance(exc, PdfChecksError), repr(exc)
        return exc.code
    pytest.fail("the file was accepted")


def test_the_checks_file_loads_and_its_shipped_version_validates():
    assert load_checks(CHART, text=GOOD).signs == {"revenue": 1}
    assert load_checks(CHART).version


def test_the_checks_file_is_refused_with_a_code_for_each_fault():
    assert code_of(GOOD.replace('version = "t"\n', "")) == "pdf_checks_missing"
    assert code_of(GOOD.replace('why = "w"\n[dividends]', "[dividends]", 1)) == "pdf_checks_missing"
    extra = GOOD.replace('stored = "positive"', 'stored = "positive"\nextra = 1')
    assert code_of(extra) == "pdf_checks_unknown"
    assert code_of(GOOD + "[extra]\nx = 1\n") == "pdf_checks_unknown"
    assert code_of(GOOD.replace('"eps_basic"', '"no_such_line"')) == "pdf_checks_line"
    assert code_of(GOOD.replace('line = "revenue"', 'line = "nope"')) == "pdf_checks_line"
    assert code_of(GOOD.replace('"0.01"', '"abc"')) == "pdf_checks_number"
    assert code_of(GOOD.replace('"0.01"', "0.01")) == "pdf_checks_number"
    assert code_of(GOOD.replace('"0.05"', '"-1"')) == "pdf_checks_number"
    assert code_of(GOOD.replace('"positive"', '"up"')) == "pdf_checks_sign"
    assert code_of(GOOD + '[[sign]]\nline = "revenue"\nstored = "positive"\n') == "pdf_checks_duplicate"


# ---------------------------------------------------------------------------------------------------
# Fix round 2


def test_a_tax_credit_stored_negative_fails_with_sign_in_a_table_that_sums():
    rows = [rd("pretax_profit", mm(1000), table="np", role="part"),
            rd("income_tax", mm(-250), table="np", role="part", printed="(250)"),
            rd("net_profit", mm(750), table="np", role="total")]
    cov = run(rows)
    assert [(f.check_id, f.why) for f in cov.failed] == [("sign:income_tax", "sign")]
    assert cov.covered == {}
    assert verdicts(rows, cov)[rows[1].candidate.id].why == "sign"
    positive = rows[:1] + [rd("income_tax", mm(250), table="np", role="part", printed="(250)")] + rows[2:]
    assert run(positive).failed == []
    assert by_line(acme(), "income_tax").value == mm(55)  # the fixture stores the convention


def test_borrowings_stored_negative_in_a_balance_table_fail_with_sign():
    rows = [rd("trade_payables", mm(300), table="cl", role="part"),
            rd("st_borrowings_total", mm(-250), table="cl", role="part", printed="250"),
            rd("total_current_liabilities", mm(550), table="cl", role="total")]
    cov = run(rows)
    assert [(f.check_id, f.why) for f in cov.failed] == [("sign:st_borrowings_total", "sign")]
    assert cov.covered == {}


def test_the_sign_list_is_exactly_this_one():
    positive = set("""revenue cost_of_sales sga rnd dep_ppe dep_rou amort_acquired_intangibles amort_other
        da_total interest_expense_debt lease_interest shares_basic shares_diluted dps cash trade_receivables
        inventories total_current_assets ppe_net ppe_gross rou_assets goodwill other_intangibles total_assets
        trade_payables st_debt commercial_paper lt_debt_current lease_current total_current_liabilities
        lt_debt lease_noncurrent total_liabilities total_liabilities_and_equity sbc cash_cf shares_issued
        income_tax pension_deficit st_borrowings_total st_borrowings_other liquid_investments
        marketable_current marketable_noncurrent associates_investments restricted_cash
        client_funds_assets client_funds_obligations provisions temporary_equity
        treasury_shares""".split())
    negative = set("""capex_ppe capex_intangibles acquisitions dividends_paid buybacks debt_repaid
        lease_principal_paid interest_paid""".split())
    assert SIGNS == {**dict.fromkeys(positive, 1), **dict.fromkeys(negative, -1)}


def test_an_eps_with_a_wrongly_signed_share_count_covers_nothing():
    rows = [rd("net_profit_attrib", mm(100)), rd("shares_basic", mm(-100), printed="(100)"),
            rd("eps_basic", Decimal("-1.00"), unit=CENT, printed="(1.00)")]
    cov = run(rows)
    assert [f.check_id for f in cov.failed] == ["sign:shares_basic"]
    assert cov.covered == {}
    assert verdicts(rows, cov)[rows[2].candidate.id].why == "no_check"


def test_readings_within_half_a_unit_of_the_coarser_agree_and_the_finer_is_taken():
    # 100 million shares against 100,412 thousand
    rows = [rd("net_profit_attrib", mm(100)), rd("shares_basic", mm(100)),
            rd("shares_basic", Decimal(100_412_000), unit=K, statement="notes"),
            rd("eps_basic", Decimal("1.00"), unit=CENT)]
    cov = run(rows)
    assert cov.failed == [] and cov.covered["eps_basic"] == ["eps_basic"]
    # 1,234 against 1,234.4 (a unit of a tenth)
    rows = [rd("total_assets", mm(1234)),
            rd("total_assets", mm("1234.4"), unit=M / 10, statement="notes"),
            rd("total_liabilities_and_equity", mm(1234))]
    assert run(rows).failed == [] and run(rows).covered["total_assets"] == ["bs_balance"]
    # the finer reading is the one whose unit counts: a gap of 0.3 against two units of 0.1
    rows[2] = rd("total_liabilities_and_equity", mm("1234.7"), unit=M / 10)
    assert [f.check_id for f in run(rows).failed] == ["bs_balance"]


def test_readings_further_apart_than_half_a_unit_are_a_conflict():
    rows = [rd("total_assets", mm(1234)), rd("total_assets", mm(1236), statement="notes"),
            rd("total_liabilities_and_equity", mm(1234))]
    cov = run(rows)
    assert [f.check_id for f in cov.failed] == ["conflict:total_assets"]
    assert "total_assets" not in cov.covered


def test_a_note_total_against_a_face_that_disagrees_fails_whatever_the_official_figure_says():
    face = rd("da_total", mm(90), statement="cash_flow")
    cov = run(note_table() + [face], official={("da_total", date(2024, 12, 31)): mm(100)})
    assert {"conflict:da_total"} <= {f.check_id for f in cov.failed}
    total = next(r for r in note_table() if r.line_item == "da_total")
    bad = rd("da_total", mm(-100), statement="cash_flow", printed="(100)")
    cov = run(note_table() + [bad])
    assert "sign:da_total" in [f.check_id for f in cov.failed]
    assert "tie:da_total" not in cov.covered.get("da_total", []) and total


def test_the_checks_file_is_refused_when_empty_malformed_or_oddly_shaped():
    empty_eps = GOOD.replace('[[eps]]\nid = "e"\neps = "eps_basic"\nprofit = "net_profit_attrib"\n'
                             'shares = "shares_basic"\nrelative = "0.01"\nwhy = "w"\n', "eps = []\n")
    assert code_of(empty_eps) == "pdf_checks_missing"
    assert code_of(GOOD.replace('[[sign]]\nline = "revenue"\nstored = "positive"\n', "sign = []\n")
                   ) == "pdf_checks_missing"
    assert code_of(GOOD + "\n[[sign\n") == "pdf_checks_syntax"
    assert code_of(GOOD.replace("[[sign]]", "[sign]")) == "pdf_checks_missing"


# ---------------------------------------------------------------------------------------------------
# Fix round 3


def balance_face(note_first=False, note=("1233.6", M / 10)):
    cash = rd("cash", mm(700), table="ba", role="part")
    ppe = rd("ppe_net", mm(534), table="ba", role="part")
    face = rd("total_assets", mm(1234), table="ba", role="total")
    tle = rd("total_liabilities_and_equity", mm(1237))
    extra = rd("total_assets", mm(note[0]), unit=note[1], statement="notes")
    return ([cash, ppe, extra, face, tle] if note_first else [cash, ppe, face, extra, tle]), face, extra


def test_a_failing_identity_fails_every_reading_of_its_lines_not_only_the_one_it_took():
    for first in (False, True):
        rows, face, note = balance_face(first)
        cov = run(rows)
        assert [f.check_id for f in cov.failed] == ["bs_balance"]
        v = verdicts(rows, cov)
        assert v[face.candidate.id].why == "identity" and v[note.candidate.id].why == "identity"
    # without the note the face fails alone, as before
    rows = [r for r in rows if r is not note]
    assert verdicts(rows, run(rows))[face.candidate.id].why == "identity"


def test_two_equal_readings_fail_together_in_either_order():
    for first in (False, True):
        rows, face, note = balance_face(first, note=("1234", M))
        v = verdicts(rows, run(rows))
        assert v[face.candidate.id].why == v[note.candidate.id].why == "identity"


def test_a_failing_tie_fails_every_face_reading():
    # the gap that fails a tie also makes the readings of the line conflict, which fails them all (so the
    # tie needs no list of its own)
    faces = [rd("da_total", mm(90), statement="cash_flow"), rd("da_total", mm(90), statement="income")]
    rows = note_table() + faces
    v = verdicts(rows, run(rows))
    assert all(v[r.candidate.id].why == "identity" for r in faces)


def test_agreement_is_judged_between_every_two_readings_whatever_the_order():
    a, b = rd("total_assets", mm(1234)), rd("total_assets", mm(1235), statement="notes")
    between = rd("total_assets", mm("1234.5"), unit=M / 10, statement="notes")
    for rows in ([between, a, b], [a, between, b], [a, b, between]):
        assert not identities._agree(rows)


def test_one_reading_that_sits_between_two_that_disagree_does_not_make_them_agree():
    a, b = rd("total_assets", mm(1234)), rd("total_assets", mm(1235), statement="notes")
    between = rd("total_assets", mm("1234.5"), unit=M / 10, statement="notes")
    tle = rd("total_liabilities_and_equity", mm(1234))
    assert not identities._agree([a, b, between])
    cov = run([a, b, between, tle])
    assert [f.check_id for f in cov.failed] == ["conflict:total_assets"]
    assert [f.check_id for f in run([a, b, tle]).failed] == ["conflict:total_assets"]


def test_half_a_unit_of_the_coarser_reading_is_the_boundary_of_agreement():
    agree = identities._agree
    coarse = rd("revenue", mm(1234))
    assert agree([coarse, rd("revenue", mm("1234.5"), unit=M / 10)])        # on the boundary
    assert not agree([coarse, rd("revenue", mm("1234.7"), unit=M / 10)])    # a unit would let it in
    assert agree([rd("revenue", Decimal(10**9), unit=Decimal(10**9)), rd("revenue", mm(1500))])
    assert not agree([rd("revenue", Decimal(10**9), unit=Decimal(10**9)), rd("revenue", mm(1501))])
    assert not agree([rd("revenue", mm(1234)), rd("revenue", mm(1236))])
    rows = [rd("total_assets", mm(1234)), rd("total_assets", mm("1234.7"), unit=M / 10, statement="notes"),
            rd("total_liabilities_and_equity", mm(1234))]
    assert [f.check_id for f in run(rows).failed] == ["conflict:total_assets"]


def test_a_coarse_and_a_fine_reading_that_agree_take_the_fine_one():
    big = Decimal(10**9)
    rows = [rd("total_assets", big, unit=big), rd("total_assets", mm(1400), statement="notes"),
            rd("total_liabilities_and_equity", mm(1400))]
    assert run(rows).failed == [] and run(rows).covered["total_assets"] == ["bs_balance"]


def test_a_relative_gap_above_the_loosest_shipped_one_is_refused():
    for bad in ("0.06", "1", "50", "1e400"):
        assert code_of(GOOD.replace('"0.01"', f'"{bad}"')) == "pdf_checks_number", bad
        assert code_of(GOOD.replace('"0.05"', f'"{bad}"')) == "pdf_checks_number", bad
    assert load_checks(CHART, text=GOOD.replace('"0.01"', '"0.05"')).eps[0].relative == Decimal("0.05")


def test_the_check_ids_of_the_file_are_text_unique_and_nobodys_else():
    assert code_of(GOOD.replace('id = "d"', 'id = "e"')) == "pdf_checks_duplicate"
    for bad in ('id = 7', 'id = ""', 'id = "bs_balance"', 'id = "tie_official:da_total"',
                'id = "table:x"', 'id = "tie:x"', 'id = "sign:x"', 'id = "conflict:x"',
                'id = "table_shape"'):
        assert code_of(GOOD.replace('id = "e"', bad)) == "pdf_checks_id", bad
    assert code_of(GOOD.replace('id = "d"', 'id = "cf_cash_roll"')) == "pdf_checks_id"


def test_an_empty_tie_list_is_refused():
    text = GOOD.replace('[[tie]]\nline = "da_total"\nwhy = "w"\n', "").replace(
        'version = "t"\n', 'version = "t"\ntie = []\n')
    assert code_of(text) == "pdf_checks_missing"
