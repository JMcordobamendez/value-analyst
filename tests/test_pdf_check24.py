"""Checks 2 and 4 on PDF figures: the comparative column and the continuity of scale and currency
(Plan 6, Task 9). Pure functions over readings the earlier tasks produce."""

import itertools
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import acme_statements
from test_pdf_identities import ACME_LINE, CHART, MAPPING, SIGNS, mm, rd

from valor.model import Flag
from valor.pdf import checks, identities
from valor.pdf.candidates import Candidate, ReportHeader
from valor.pdf.checks import Verdict
from valor.pdf.identities import Reading

M = Decimal(10**6)
_ids = itertools.count(1)

ANNUAL_24, ANNUAL_25, ANNUAL_26 = date(2024, 12, 31), date(2025, 12, 31), date(2026, 12, 31)
H1_24, H1_25 = date(2024, 6, 30), date(2025, 6, 30)


def _start(end: date, months: int) -> date:
    """The first day of a period of ``months`` months that ends on the last day of a month."""
    index = end.year * 12 + end.month - months
    return date(index // 12, index % 12 + 1, 1)


def _shift(end: date, years: int) -> date:
    return date(end.year + years, end.month, end.day)


def header(report: str, end: date, *, months: int = 12, kind: str = "annual",
           scale_note_page: int | None = None, currency_change_page: int | None = None) -> ReportHeader:
    """A report that closes on ``end`` (the last day of a month); its comparative is the year before."""
    before = _shift(end, -1)
    return ReportHeader(
        file=f"{report}.pdf", sha256=report, url=None, kind=kind, fiscal_year=end.year,
        period_start=_start(end, months), period_end=end, months=months,
        comparative_start=_start(before, months), comparative_end=before,
        balance_comparative_end=None, net_change_includes_fx=False, language="en", decimal=".",
        thousands=",", negative="parentheses", carve_out=False, published=end, statements={},
        scale_note_page=scale_note_page, currency_change_page=currency_change_page)


def reading(line, value, h: ReportHeader, col="current", *, currency="EUR", restatement_page=None,
            unit=M) -> Reading:
    """A reading of ``line`` in a column of the report ``h``; ``value`` is absolute."""
    start, end = ((h.period_start, h.period_end) if col == "current"
                  else (h.comparative_start, h.comparative_end))
    chart_line = CHART.line(line)
    value = Decimal(value)
    statement = {"is": "income", "bs": "balance", "cf": "cash_flow"}[chart_line.statement]
    cand = Candidate(f"c{next(_ids)}", statement, line, f"{value / unit:,.0f}", col, end.year, 1, "millions",
                     currency, None, None, 1, restatement_page, False)
    return Reading(cand, line, value, unit, end.year, start if chart_line.kind == "flow" else None, end,
                   col, h.sha256)


def run(readings, reports):
    return checks.comparative(readings, reports, CHART, MAPPING)


def key(line, end, months=12):
    return (line, end, months)


def comparative_pair(first, second, *, line="revenue", cited=None, unit=M, currency="EUR"):
    """The reports N and N+1 of one line: ``first`` read in N, ``second`` as N's comparative in N+1."""
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading(line, first, a, unit=unit),
            reading(line, second, b, "comparative", restatement_page=cited, unit=unit, currency=currency)]
    return rows, [a, b]


# ---------------------------------------------------------------------------------------------------
# Check 2, annual reports


def test_year_n_in_report_n_and_as_comparative_in_n_plus_1_passes_check_2():
    rows, reports = comparative_pair(mm(1000), mm(1000))
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert verdict.ok and verdict.check == "2" and verdict.why is None
    assert verdict.detail["restated"] is False and verdict.detail["original"] is None
    assert verdict.detail["used"] == "first"
    assert sorted(verdict.detail["readings"]) == sorted((r.report_id, r.candidate.id) for r in rows)


def test_two_values_that_differ_by_rounding_alone_are_the_same():
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", Decimal("1234000000"), a),  # printed in millions
            reading("revenue", Decimal("1234400000"), b, "comparative", unit=Decimal(1000))]  # in thousands
    assert run(rows, [a, b])[key("revenue", ANNUAL_24)].ok


def test_two_values_are_equal_within_half_the_coarser_unit_not_by_a_guess_from_trailing_zeros():
    k = Decimal(1000)  # both printed in thousands: 1,000 against 1,004 are four units apart
    rows, reports = comparative_pair(Decimal(1000000), Decimal(1004000), unit=k)
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")
    rows, reports = comparative_pair(Decimal(1000000), Decimal(1000400), unit=k)  # 0.4 of a unit
    assert run(rows, reports)[key("revenue", ANNUAL_24)].ok


def test_the_half_unit_boundary_agrees_and_a_whole_unit_does_not():
    one = Decimal(1)
    rows, reports = comparative_pair(Decimal("1234.5"), Decimal("1234"), unit=one)
    assert run(rows, reports)[key("revenue", ANNUAL_24)].ok
    rows, reports = comparative_pair(Decimal("1235"), Decimal("1234"), unit=one)
    assert run(rows, reports)[key("revenue", ANNUAL_24)].why == "comparative"


def test_a_change_of_currency_fails_check_2_and_is_never_converted():
    rows, reports = comparative_pair(mm(1000), mm(1000), currency="USD")  # the same number, another money
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert (verdict.ok, verdict.check, verdict.why) == (False, "2", "comparative")
    assert verdict.detail["currencies"] == ["EUR", "USD"]
    assert verdict.detail["restated"] is False and [r.value for r in rows] == [mm(1000)] * 2


def test_two_currencies_inside_one_column_fail_check_2():
    rows, reports = comparative_pair(mm(1000), mm(1000))
    rows.append(reading("revenue", mm(1000), reports[1], "comparative", currency="USD"))
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")
    assert verdict.detail["currencies"] == ["EUR", "USD"]


def test_a_mismatch_without_a_cited_page_fails_comparative():
    rows, reports = comparative_pair(mm(1000), mm(1100))
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert (verdict.ok, verdict.check, verdict.why) == (False, "2", "comparative")
    assert verdict.detail["restated"] is False and verdict.detail["original"] is None
    assert verdict.detail["first"] == mm(1000) and verdict.detail["second"] == mm(1100)
    # both readings are named, so that the caller can quarantine both
    assert sorted(verdict.detail["readings"]) == sorted((r.report_id, r.candidate.id) for r in rows)


def test_the_year_n_plus_1_current_figure_is_not_vouched_by_the_pairing_of_annual_reports():
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000), b, "comparative"),
            reading("revenue", mm(1100), b)]
    assert key("revenue", ANNUAL_25) not in run(rows, [a, b])


def statements(year: int, report: str, *, restate=None):
    """Acme's readings of the report of ``year`` (both columns); ``restate(line, value)`` changes a
    comparative figure and returns the new one."""
    h = header(report, date(year, 12, 31))
    out = []
    for lines in acme_statements(year).values():
        for ln in lines:
            line = ACME_LINE.get(ln.label)
            if line is None:
                continue
            for col, value in (("current", ln.current), ("comparative", ln.comparative)):
                value = mm(value)
                if col == "comparative" and restate is not None:
                    value = restate(line, value)
                stored = abs(value) if SIGNS.get(line) == 1 else value
                start, end = ((h.period_start, h.period_end) if col == "current"
                              else (h.comparative_start, h.comparative_end))
                out.append(rd(line, stored, col=col, report=report, table=ln.table, role=ln.role,
                              in_total=ln.in_total, dates=(start, end),
                              printed=f"({abs(value) / M:,.0f})" if value < 0 else f"{value / M:,.0f}"))
    return out, h


def cite(readings, line, page=7):
    """The comparative reading of ``line`` cites a restatement note on ``page``."""
    return [replace(r, candidate=replace(r.candidate, restatement_page=page))
            if (r.line_item, r.column) == (line, "comparative") else r for r in readings]


def reclassify(shift):
    """A restatement that moves ``shift`` million from operating expenses to cost of sales: the table of
    the operating profit still adds up."""
    def restate(line, value):
        # printed with a minus: a bigger cost is a more negative figure
        return {"cost_of_sales": value - mm(shift), "sga": value + mm(shift)}.get(line, value)
    return restate


def acme_pair(restate=None, cited=("cost_of_sales",)):
    old, a = statements(2024, "a24")
    new, b = statements(2025, "a25", restate=restate)
    for line in cited:
        new = cite(new, line)
    return old + new, [a, b]


def test_acme_unrestated_passes_check_2_for_every_line():
    rows, reports = acme_pair()
    out = run(rows, reports)
    assert out and all(v.ok and not v.detail["restated"] for v in out.values())
    assert {k[0] for k in out} >= {"revenue", "total_assets", "net_profit", "cfo"}
    assert {k[1:] for k in out} == {(ANNUAL_24, 12)}  # only the year N has a report N+1


def gross_pair(*, cost=630, gross=370, cited=True, currency="EUR", more=lambda b: []):
    """Reports N and N+1: revenue, cost of sales and the gross profit they give. N+1 restates the cost of
    N (600) to ``cost`` and cites page 7 for it; ``more(b)`` adds readings to N+1's comparative column."""
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("cost_of_sales", mm(600), a),
            reading("gross_profit", mm(400), a),
            reading("revenue", mm(1000), b, "comparative", currency=currency),
            reading("cost_of_sales", mm(cost), b, "comparative", currency=currency,
                    restatement_page=7 if cited else None),
            reading("gross_profit", mm(gross), b, "comparative", currency=currency), *more(b)]
    return rows, [a, b]


def test_a_mismatch_with_a_cited_page_and_a_balanced_restated_statement_is_restated():
    rows, reports = gross_pair()
    verdict = run(rows, reports)[key("cost_of_sales", ANNUAL_24)]
    assert verdict.ok and verdict.check == "2" and verdict.why is None
    assert verdict.detail["restated"] is True
    assert verdict.detail["flag"] == Flag.RESTATED
    assert verdict.detail["used"] == "second"
    assert verdict.detail["original"] == mm(600)
    assert verdict.detail["original_report"] == "a24"
    assert verdict.detail["second"] == mm(630)  # the figure of the new report is the one used
    assert verdict.detail["second_report"] == "a25"
    # the lines the restatement leaves alone are plain passes
    assert run(rows, reports)[key("revenue", ANNUAL_24)].detail["restated"] is False


def test_a_mismatch_with_a_cited_page_but_an_unbalanced_restated_statement_fails():
    rows, reports = gross_pair(gross=400)  # the cost moved and the gross profit did not
    verdict = run(rows, reports)[key("cost_of_sales", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")
    assert verdict.detail["restated"] is False and verdict.detail["original"] is None


def test_a_balanced_restatement_the_report_does_not_cite_fails():
    rows, reports = gross_pair(cited=False)
    verdict = run(rows, reports)[key("cost_of_sales", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")


def test_a_restated_figure_that_check_1_cannot_cover_fails():
    # a line no identity or table names cannot be vouched by the restated statement
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("cash", mm(200), a), reading("cash", mm(230), b, "comparative", restatement_page=7)]
    assert run(rows, [a, b])[key("cash", ANNUAL_24)].why == "comparative"


def test_a_restated_statement_with_a_failing_identity_elsewhere_fails():
    def unbalanced(b):  # the restated balance sheet does not balance
        return [reading("total_assets", mm(100), b, "comparative"),
                reading("total_liabilities_and_equity", mm(105), b, "comparative")]
    rows, reports = gross_pair(more=unbalanced)
    assert run(rows, reports)[key("cost_of_sales", ANNUAL_24)].why == "comparative"


def test_a_restated_statement_with_a_figure_nothing_ties_fails():
    # the cited line is covered, but the income statement also prints a figure no check covers
    rows, reports = gross_pair(more=lambda b: [reading("net_profit", mm(5), b, "comparative")])
    assert run(rows, reports)[key("cost_of_sales", ANNUAL_24)].why == "comparative"


def test_an_uncovered_figure_of_another_statement_does_not_stop_a_restatement():
    rows, reports = gross_pair(more=lambda b: [reading("cash", mm(5), b, "comparative")])
    assert run(rows, reports)[key("cost_of_sales", ANNUAL_24)].ok


def test_a_restated_statement_with_a_check_that_could_not_run_fails():
    # the thin statement of the reviewer: only the table of the operating profit was read, it covers the
    # restated cost, and the gross profit that would tie it is missing (check 1 says not_checked)
    rows, reports = acme_pair(reclassify(30))
    thin = [r for r in rows if not (r.report_id == "a25" and r.column == "comparative")
            or r.candidate.table == "ebit"]
    own = [r for r in thin if r.report_id == "a25" and r.column == "comparative"]
    coverage = identities.covering(own, CHART, MAPPING)
    assert not coverage.failed and ("a25", "comparative", "is_gross_profit") in coverage.not_checked
    assert identities.verdicts(own, coverage)[next(r.candidate.id for r in own
                                                   if r.line_item == "cost_of_sales")].ok
    assert run(thin, reports)[key("cost_of_sales", ANNUAL_24)].why == "comparative"


def test_a_restatement_in_another_currency_is_not_a_restatement():
    rows, reports = gross_pair(currency="USD")  # cited, balanced and in dollars: a conversion in disguise
    verdict = run(rows, reports)[key("cost_of_sales", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")
    assert verdict.detail["currencies"] == ["EUR", "USD"] and verdict.detail["restated"] is False


def test_every_reading_of_the_comparative_must_cite_the_restatement():
    rows, reports = gross_pair()
    uncited = reading("cost_of_sales", mm(630), reports[1], "comparative")  # read twice, one uncited
    verdict = run([*rows, uncited], reports)[key("cost_of_sales", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")


def test_a_line_the_next_report_does_not_repeat_has_no_check_2():
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("cfo", mm(60), a),
            reading("revenue", mm(1000), b, "comparative")]
    out = run(rows, [a, b])
    gone = out[key("cfo", ANNUAL_24)]
    assert (gone.ok, gone.check, gone.why) == (False, "2", "line_not_in_next_report")
    assert gone.detail["line_not_in_next_report"] is True
    assert out[key("revenue", ANNUAL_24)].ok


def test_the_last_year_without_report_n_plus_1_has_no_check_2():
    a = header("a24", ANNUAL_24)
    assert run([reading("revenue", mm(1000), a), reading("revenue", mm(900), a, "comparative")], [a]) == {}


def test_a_report_that_is_not_the_following_year_does_not_pair():
    a, c = header("a24", ANNUAL_24), header("a26", ANNUAL_26)  # the report of 2025 is missing
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000), c, "comparative")]
    assert run(rows, [a, c]) == {}


def test_a_short_year_is_never_paired_with_a_full_year():
    short, nxt = header("a24", ANNUAL_24, months=6), header("a25", ANNUAL_25)  # a transition year of 6 months
    rows = [reading("revenue", mm(500), short), reading("revenue", mm(1000), nxt, "comparative")]
    assert run(rows, [short, nxt]) == {}


def test_a_transition_year_pairs_with_the_comparative_of_the_same_length():
    short, nxt = header("a24", ANNUAL_24, months=6), header("a25", ANNUAL_25, months=6)
    rows = [reading("revenue", mm(500), short), reading("revenue", mm(500), nxt, "comparative")]
    assert run(rows, [short, nxt])[key("revenue", ANNUAL_24, 6)].ok


def test_a_prospectus_pairs_with_the_annual_that_follows_it():
    a, b = header("p24", ANNUAL_24, kind="prospectus"), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000), b, "comparative")]
    assert run(rows, [a, b])[key("revenue", ANNUAL_24)].ok


def test_a_line_read_twice_with_two_values_in_one_column_fails_check_2():
    rows, reports = comparative_pair(mm(1000), mm(1000))
    a = reports[0]
    rows.append(reading("revenue", mm(1200), a))  # the report says two things about the line
    verdict = run(rows, reports)[key("revenue", ANNUAL_24)]
    assert (verdict.ok, verdict.why) == (False, "comparative")
    assert verdict.detail["conflict"] is True


def test_a_derived_reading_never_vouches():
    rows, reports = comparative_pair(mm(1000), mm(1000))
    rows[1] = replace(rows[1], candidate=replace(rows[1].candidate, derived=True))
    # the next report prints no such figure
    assert run(rows, reports)[key("revenue", ANNUAL_24)].why == "line_not_in_next_report"
    rows, reports = comparative_pair(mm(1000), mm(1000))
    rows[0] = replace(rows[0], candidate=replace(rows[0].candidate, derived=True))
    assert run(rows, reports) == {}


def test_two_reports_that_follow_the_same_year_must_agree():
    a, b, p = header("a24", ANNUAL_24), header("a25", ANNUAL_25), header("p25", ANNUAL_25, kind="prospectus")
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000), b, "comparative"),
            reading("revenue", mm(1000), p, "comparative")]
    assert run(rows, [a, b, p])[key("revenue", ANNUAL_24)].ok
    rows[2] = reading("revenue", mm(900), p, "comparative")
    assert run(rows, [a, b, p])[key("revenue", ANNUAL_24)].why == "comparative"


def test_a_reading_of_a_report_nobody_declared_is_a_bug_of_the_caller():
    rows, reports = comparative_pair(mm(1000), mm(1000))
    with pytest.raises(ValueError, match="a24"):
        run(rows, reports[1:])


# ---------------------------------------------------------------------------------------------------
# Check 2, interim reports


def interim(report, end, months=6):
    return header(report, end, months=months, kind="interim")


def test_an_interim_report_pairs_its_comparative_with_the_same_period_of_the_previous_year():
    a, b = interim("i24", H1_24), interim("i25", H1_25)
    rows = [reading("revenue", mm(500), a), reading("revenue", mm(500), b, "comparative"),
            reading("revenue", mm(560), b)]
    out = run(rows, [a, b])
    # a pair that matches gives the check to the current readings of both reports
    assert set(out) == {key("revenue", H1_24, 6), key("revenue", H1_25, 6)}
    assert out[key("revenue", H1_24, 6)].ok and out[key("revenue", H1_25, 6)].ok


def test_an_interim_pair_that_does_not_match_fails_both_reports():
    a, b = interim("i24", H1_24), interim("i25", H1_25)
    rows = [reading("revenue", mm(500), a), reading("revenue", mm(450), b, "comparative"),
            reading("revenue", mm(560), b)]
    out = run(rows, [a, b])
    assert out[key("revenue", H1_24, 6)].why == "comparative"
    assert out[key("revenue", H1_25, 6)].why == "comparative"


def test_an_interim_with_no_report_of_the_previous_year_has_no_check_2():
    b = interim("i25", H1_25)
    assert run([reading("revenue", mm(500), b, "comparative"), reading("revenue", mm(560), b)], [b]) == {}


def test_an_interim_is_not_paired_with_an_annual_nor_with_another_length():
    year, h1 = header("a24", date(2024, 6, 30)), interim("i25", H1_25)
    q1 = interim("q24", date(2024, 3, 31), 3)
    rows = [reading("revenue", mm(500), year), reading("revenue", mm(250), q1),
            reading("revenue", mm(500), h1, "comparative")]
    assert run(rows, [year, q1, h1]) == {}


def test_an_annual_report_of_six_months_is_not_paired_with_an_interim_of_the_same_length():
    short, h1 = header("a24", H1_24, months=6), interim("i25", H1_25)  # a transition year, then a half-year
    rows = [reading("revenue", mm(500), short), reading("revenue", mm(500), h1, "comparative")]
    assert run(rows, [short, h1]) == {}


def test_an_interim_and_the_annual_of_the_same_close_do_not_share_a_verdict():
    year_24, year_25 = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    second_half_24, second_half_25 = interim("h24", ANNUAL_24), interim("h25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), year_24), reading("revenue", mm(1000), year_25, "comparative"),
            reading("revenue", mm(480), second_half_24),
            reading("revenue", mm(470), second_half_25, "comparative")]
    out = run(rows, [year_24, year_25, second_half_24, second_half_25])
    assert set(out) == {key("revenue", ANNUAL_24, 12), key("revenue", ANNUAL_24, 6)}
    assert out[key("revenue", ANNUAL_24, 12)].ok
    assert out[key("revenue", ANNUAL_24, 6)].why == "comparative"


# ---------------------------------------------------------------------------------------------------
# Check 4


def years(first, second, *, line="revenue", first_currency="EUR", second_currency="EUR", **notes):
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25, **notes)
    rows = [reading(line, first, a, currency=first_currency),
            reading(line, second, b, currency=second_currency)]
    return rows, [a, b]


def test_a_sudden_x1000_between_consecutive_years_fails_check_4():
    rows, reports = years(mm(1000), mm(1000) * 1000)
    out = checks.continuity(rows, reports)
    for end in (ANNUAL_24, ANNUAL_25):  # nobody can say which of the two is wrong
        verdict = out[key("revenue", end)]
        assert (verdict.ok, verdict.check, verdict.why) == (False, "4", "scale")
    assert sorted(out[key("revenue", ANNUAL_25)].detail["readings"]) == sorted(
        (r.report_id, r.candidate.id) for r in rows)


@pytest.mark.parametrize("jump", [1000, 1000000, Decimal("0.001"), Decimal("0.000001"),
                                  10 ** 9, Decimal("1E-9")])  # thousands against billions (final review, A6)
def test_the_six_jumps_are_scale_errors(jump):
    rows, reports = years(mm(1000), mm(1000) * jump)
    assert checks.continuity(rows, reports)[key("revenue", ANNUAL_25)].why == "scale"


@pytest.mark.parametrize("ratio, fails", [("1400", True), ("1401", False), ("600", True), ("599", False),
                                          ("1", False), ("100", False)])
def test_the_band_of_a_scale_error_is_forty_percent_of_the_power_of_ten(ratio, fails):
    rows, reports = years(mm(1000), mm(1000) * Decimal(ratio))
    assert (checks.continuity(rows, reports)[key("revenue", ANNUAL_25)].why == "scale") is fails


def test_a_scale_note_does_not_excuse_a_jump_it_is_recorded_for_the_reader():
    # readings are already in absolute units: a jump that remains is a misread, whatever the report notes
    rows, reports = years(mm(1000), mm(1000) * 1000, scale_note_page=12)
    out = checks.continuity(rows, reports)
    for end in (ANNUAL_24, ANNUAL_25):
        assert (out[key("revenue", end)].ok, out[key("revenue", end)].why) == (False, "scale")
    assert out[key("revenue", ANNUAL_25)].detail["scale_note_page"] == 12


def test_a_scale_note_does_not_explain_a_currency_change():
    rows, reports = years(mm(1000), mm(1100), second_currency="USD", scale_note_page=12)
    assert checks.continuity(rows, reports)[key("revenue", ANNUAL_25)].why == "currency"


def test_a_currency_change_without_a_cited_page_fails_and_is_never_converted():
    rows, reports = years(mm(1000), mm(1100), second_currency="USD")
    out = checks.continuity(rows, reports)
    assert set(out) == {key("revenue", ANNUAL_24), key("revenue", ANNUAL_25)}
    verdict = out[key("revenue", ANNUAL_25)]
    assert (verdict.ok, verdict.check, verdict.why) == (False, "4", "currency")
    assert verdict.detail["currencies"] == ["EUR", "USD"]
    assert not out[key("revenue", ANNUAL_24)].ok
    assert [r.value for r in rows] == [mm(1000), mm(1100)]  # nothing is converted


def test_a_currency_change_with_the_cited_page_is_excused_and_compares_nothing():
    rows, reports = years(mm(1000), mm(1100), second_currency="USD", currency_change_page=9)
    assert checks.continuity(rows, reports) == {}  # no failure, and no scale comparison was made either


def test_a_x1000_between_two_currencies_is_a_currency_change_not_a_scale_error():
    rows, reports = years(mm(1000), mm(1000) * 1000, second_currency="USD", currency_change_page=9)
    assert checks.continuity(rows, reports) == {}


def test_ordinary_growth_never_trips_check_4():
    rows, reports = years(mm(1000), mm(1800))  # +80 %
    out = checks.continuity(rows, reports)
    assert out[key("revenue", ANNUAL_24)] == Verdict(True, "4", None, {"compared": 1})
    assert out[key("revenue", ANNUAL_25)] == Verdict(True, "4", None, {"compared": 1})


def test_a_line_with_a_single_year_has_no_verdict():
    a = header("a24", ANNUAL_24)
    assert checks.continuity([reading("revenue", mm(1000), a)], [a]) == {}


def test_a_zero_is_never_compared():
    rows, reports = years(0, mm(1000) * 1000)
    assert checks.continuity(rows, reports) == {}
    rows, reports = years(mm(1000), 0)
    assert checks.continuity(rows, reports) == {}


def test_check_4_only_compares_periods_of_the_same_length():
    short, nxt = header("a24", ANNUAL_24, months=6), header("a25", ANNUAL_25)  # a transition year
    rows = [reading("revenue", mm(500), short), reading("revenue", mm(500) * 1000, nxt)]
    assert checks.continuity(rows, [short, nxt]) == {}


def test_check_4_only_compares_consecutive_years():
    a, c = header("a24", ANNUAL_24), header("a26", ANNUAL_26)  # 2025 is missing
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000) * 1000, c)]
    assert checks.continuity(rows, [a, c]) == {}


def test_a_52_or_53_week_year_is_still_the_next_year():
    a, b = header("a24", date(2024, 12, 28)), header("a25", date(2026, 1, 3))
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000) * 1000, b)]
    out = checks.continuity(rows, [a, b])
    assert set(out) == {key("revenue", date(2024, 12, 28)), key("revenue", date(2026, 1, 3))}
    assert out[key("revenue", date(2026, 1, 3))].why == "scale"


def test_the_comparative_column_takes_part_in_check_4():
    # the report of 2025 prints 2024 with another scale than the report of 2024 did
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000), b, "comparative"),
            reading("revenue", mm(1000) * 1000, b)]
    out = checks.continuity(rows, [a, b])
    assert out[key("revenue", ANNUAL_25)].why == "scale"


def test_an_interim_is_compared_with_the_same_period_of_the_previous_year():
    a, b = interim("i24", H1_24), interim("i25", H1_25)
    rows = [reading("revenue", mm(500), a), reading("revenue", mm(500) * 1000, b)]
    assert checks.continuity(rows, [a, b])[key("revenue", H1_25, 6)].why == "scale"


def test_each_line_is_judged_on_its_own():
    a, b = header("a24", ANNUAL_24), header("a25", ANNUAL_25)
    rows = [reading("revenue", mm(1000), a), reading("revenue", mm(1000) * 1000, b),
            reading("cfo", mm(60), a), reading("cfo", mm(66), b)]
    out = checks.continuity(rows, [a, b])
    assert out[key("revenue", ANNUAL_25)].why == "scale" and out[key("cfo", ANNUAL_25)].ok


def test_a_derived_reading_is_not_compared():
    rows, reports = years(mm(1000), mm(1000) * 1000)
    rows[1] = replace(rows[1], candidate=replace(rows[1].candidate, derived=True))
    assert checks.continuity(rows, reports) == {}
