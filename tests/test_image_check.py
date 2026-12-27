from datetime import date
from decimal import Decimal

import pytest

from valor.imagecheck import (
    Asked,
    Check,
    check_blocks,
    check_year,
    judge,
    parse_anchor,
    parse_cell_name,
    years_in,
)
from valor.imageread import parse_reading, table_marks
from valor.imagetable import ImageError

COLUMNS = ["Group as reported 2025", "Share of associates", "Non controlling interest", "Combined 2025"]
ROWS = [("Investment properties", ["11,392", "387", "(986)", "10,793"]),
        ("Cash", ["150", "12", "(8)", "154"]),
        ("Net debt", ["(4,000)", "(100)", "8", "(4,092)"])]
SUM = Check("row", "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025")
DATED = [*COLUMNS[:2], "Non controlling interest 2025", COLUMNS[3]]
SUM_DATED = Check("row", "Group as reported 2025; Share of associates; Non controlling interest 2025 = "
                  "Combined 2025")
CELL = ("Investment properties", "Non controlling interest")
ANCHOR = ("Cash", "Group as reported 2025", "cash")
TAGGED = {("cash", 2025): Decimal("150391000"), ("cash", 2024): Decimal("542717000")}
CLOSE = date(2025, 12, 31)
YIELDS = [("Net rents", ["377", "330"]), ("Property", ["10,056", "9,500"]), ("Yield", ["3.75%", "3.28%"])]
RATIO = Check("ratio", "Net rents / Property")


def reading(rows=ROWS, columns=COLUMNS, title="Balance sheet, December 2025", unit="In million euros"):
    return parse_reading({"title": title, "unit_text": unit, "columns": list(columns), "notes": [],
                          "rows": [{"label": label, "cells": cells} for label, cells in rows]})


def judged(table=None, cell=CELL, checks=(SUM,), anchor=ANCHOR, typed="986", scale=10**6, year=2025,
           tagged=TAGGED):
    table = table or reading()
    want = Asked(cell, tuple(checks), anchor)
    check_year((table, table), want, year, date(year, 12, 31))
    check_blocks((table, table), want)
    return judge(table, want, marks=table_marks(table), typed=Decimal(typed), scale=scale, fiscal_year=year,
                 tagged=lambda line, y: tagged.get((line, y)))


def code(**kwargs) -> str:
    with pytest.raises(ImageError) as refused:
        judged(**kwargs)
    return refused.value.code


def test_the_sum_holds_the_figure_and_says_what_else_it_would_let_through():
    found = judged()
    assert (found.low, found.high) == (Decimal(984), Decimal(988))
    assert found.equations == ("11.392 + 387 − 986 = 10.793",)
    assert found.anchor_value == Decimal("150391000") and found.left_out == ()


def test_a_column_sum_may_have_its_total_on_top_and_takes_no_sign_of_the_command():
    rows = [("Gross", ["11,945"]), ("Own use", ["11,392"]), ("Land", ["458"]), ("Works", ["89"]),
            ("Other", ["6"])]
    want = dict(table=reading(rows, ["2025"]), cell=("Own use", "2025"), typed="11392", anchor=None)
    found = judged(checks=[Check("column", "Own use; Land; Works; Other = Gross")], **want)
    assert found.equations == ("11.392 + 458 + 89 + 6 = 11.945",)
    chosen = Check("column", "Gross; -Land; -Works; -Other = Own use")
    assert code(checks=[chosen], **want) == "image_check_invalid"


@pytest.mark.parametrize("typed", ["896", "968", "966"])
def test_a_figure_that_is_not_the_cell_is_refused(typed):
    assert code(typed=typed) == "image_value_not_cell"


def test_numbers_that_do_not_add_up_are_refused():
    bad = [(ROWS[0][0], ["11,392", "387", "(986)", "10,800"]), *ROWS[1:]]
    assert code(table=reading(bad)) == "image_check_fails"


def test_rounding_of_the_printed_digits_is_the_only_slack():
    off = [(ROWS[0][0], ["11,392", "387", "(986)", "10,795"]), *ROWS[1:]]  # 2 units: (3 + 1) / 2
    assert judged(table=reading(off)).high == Decimal(986)  # still within, and bounds it from one side
    far = [(ROWS[0][0], ["11,392", "387", "(986)", "10,796"]), *ROWS[1:]]
    assert code(table=reading(far)) == "image_check_fails"


def test_a_check_that_lets_through_more_than_one_per_cent_is_too_weak():
    assert code(cell=("Net debt", "Non controlling interest"), typed="8") == "image_check_too_weak"


def test_the_ratio_bounds_a_percentage():
    table = reading(YIELDS, ["2025", "2024"], "Yields", "")
    found = judged(table=table, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.75", scale=1)
    assert (found.low, found.high) == (Decimal("3.74"), Decimal("3.75"))
    assert found.equations == ("377 / 10.056 = 3,749 %",) and found.anchor_value is None
    assert code(table=table, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.94",
                scale=1) == "image_value_not_cell"
    wrong = reading([YIELDS[0], ("Property", ["9,000", "9,500"]), YIELDS[2]], ["2025", "2024"], "Yields", "")
    assert code(table=wrong, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.75",
                scale=1) == "image_check_fails"


def test_every_check_must_hold():
    two = [SUM_DATED, Check("column", "Investment properties; Cash = Net debt")]
    assert code(table=reading(columns=DATED), cell=("Investment properties", DATED[2]), checks=two) \
        == "image_check_fails"


@pytest.mark.parametrize("checks, found", [
    ((), "image_needs_check"),
    ((Check("row", "Non controlling interest = Combined 2025"),), "image_check_invalid"),
    ((Check("row", "Non controlling interest; Non controlling interest = Combined 2025"),),
     "image_check_invalid"),
    ((Check("row", "Share of associates; Non controlling interest = Non controlling interest"),),
     "image_check_invalid"),
    ((Check("row", "Group as reported 2025; Share of associates = Combined 2025"),),
     "image_check_invalid"),
    ((Check("column", "Cash; Net debt = Cash and more"),), "image_cell_not_found"),
    ((Check("ratio", "Cash / Cash"),), "image_check_invalid"),
])
def test_a_check_must_be_a_check_of_the_figure(checks, found):
    assert code(checks=checks) == found


def test_a_dash_is_no_term():
    rows = [(ROWS[0][0], ["11,392", "-", "(986)", "10,793"]), *ROWS[1:]]
    assert code(table=reading(rows)) == "image_check_term_blank"


def test_a_unit_or_a_mark_glued_to_the_number_never_gives_another_number():
    def nci(cell):
        return reading([(ROWS[0][0], ["11,392", "387", cell, "10,793"]), *ROWS[1:]])

    assert code(table=nci("(986) M€")) == "image_check_term_blank"  # no number: nothing is stripped out
    assert judged(table=nci("(986)²")).value == 986  # a raised mark is a mark, never a digit of 9 862


@pytest.mark.parametrize("change, found", [
    (dict(scale=1000), "image_anchor_differs"),
    (dict(anchor=(CELL[0], CELL[1], "cash")), "image_anchor_is_figure"),
    (dict(table=reading([*ROWS, ("Small", ["15", "1", "(2)", "14"])]),
          anchor=("Small", COLUMNS[0], "cash")), "image_anchor_too_short"),
    (dict(tagged={}), "image_anchor_not_tagged"),
    (dict(tagged={("cash", 2025): Decimal("150391000"), ("cash", 2024): Decimal("150000000")}),
     "image_anchor_ambiguous_year"),
])
def test_the_anchor_is_another_cell_that_is_this_year_of_the_accounts(change, found):
    assert code(**change) == found


@pytest.mark.parametrize("heading, title, found", [
    ("2025", "Yields", None), ("FY25", "Yields", None), ("Dec-25", "Yields", None),
    ("31/12/2025", "Yields", None), ("Amount", "Balance at December 2025", "image_year_not_named"),
    ("2024", "Yields 2025", "image_year_mismatch"), ("FY24", "Yields 2025", "image_year_mismatch"),
    ("Change 2025", "Yields", "image_column_is_change"), ("Amount", "Yields", "image_year_not_named"),
    ("Amount", "December 2025 and 2024", "image_year_not_named"),
    ("2025 vs 2024", "Yields", "image_year_mismatch"), ("31/12/24", "Yields 2025", "image_year_mismatch"),
])
def test_the_column_is_of_the_year(heading, title, found):
    table = reading([("Yield", ["3.75%"])], [heading], title, "")
    want = Asked(("Yield", heading), (), None)
    if found is None:
        check_year((table, table), want, 2025, CLOSE)
        return
    with pytest.raises(ImageError) as refused:
        check_year((table, table), want, 2025, CLOSE)
    assert refused.value.code == found


def test_a_sum_across_columns_of_another_year_is_refused():
    columns = ["Group 2024", "Share", "Non controlling interest", "Combined 2025"]
    want = dict(checks=[Check("row", "Group 2024; Share; Non controlling interest = Combined 2025")],
                anchor=None)
    assert code(table=reading(columns=columns), **want) == "image_year_mismatch"


def test_years_of_two_digits_are_years_and_days_are_not():
    assert years_in("H1 25") == {2025} and years_in("31.12.25") == {2025}
    assert years_in("December 31, 2025") == {2025} and years_in("10,056") == set()


def test_a_figure_with_two_meanings_needs_the_accounts():
    rows = [("Property", ["1,384"]), ("Land", ["1,000"]), ("Total", ["2,384"])]
    table = reading(rows, ["2025"])
    found = code(table=table, cell=("Property", "2025"), anchor=None, typed="1384",
                 checks=[Check("column", "Property; Land = Total")])
    assert found == "image_figure_two_ways"


def test_the_names_of_the_command_are_two_parts_and_a_line():
    assert parse_cell_name(" a | b ", "--cell") == ("a", "b")
    assert parse_anchor("a|b=cash") == ("a", "b", "cash")
    for text in ("a", "a|b|c", "|b"):
        with pytest.raises(ImageError):
            parse_cell_name(text, "--cell")
    with pytest.raises(ImageError):
        parse_anchor("a|b")


# The traps. The first is a limit the arithmetic has, pinned so that nobody takes one sum for more than it is.

def nci_table(share, nci, combined="10,793"):
    return reading([(ROWS[0][0], ["11,392", share, nci, combined]), *ROWS[1:]])


def test_two_errors_that_cancel_pass_one_sum_and_a_second_check_of_the_figure_sees_them():
    wrong = ("397", "(996)")  # 387 and 986 printed, both misread by the same ten
    assert judged(table=nci_table(*wrong), typed="996").value == 996  # one sum cannot see it
    rows = [(ROWS[0][0], ["11,392", *wrong, "10,793"]), ("Land", ["100", "1", "(14)", "87"]),
            ("Total", ["11,492", "398", "(1,000)", "10,880"]), ROWS[1]]
    down = Check("column", "Investment properties; Land = Total")
    assert code(table=reading(rows, DATED), cell=("Investment properties", DATED[2]),
                checks=[SUM_DATED, down], typed="996") == "image_check_fails"


def test_a_total_that_is_not_the_total_is_refused():
    middle = Check("row", "Group as reported 2025; Non controlling interest = Share of associates")
    assert code(checks=[middle]) == "image_check_invalid"  # a total is at one end of its terms
    subtotal = [("Rents", ["300"]), ("Fees", ["77"]), ("Costs", ["(27)"]), ("Subtotal", ["377"])]
    table = reading(subtotal, ["2025"])
    assert code(table=table, cell=("Rents", "2025"), typed="300", anchor=None,
                checks=[Check("column", "Rents; Fees; Costs = Subtotal")]) == "image_check_fails"


def test_no_term_of_a_sum_prints_zero():
    """``986 + 0 = 986`` is a copy of the figure, not a check of it."""
    dated = ("Cash", "Combined 2025", "cash")
    one = Check("row", "Share of associates; Non controlling interest = Combined 2025")
    assert code(table=nci_table("0", "(986)", "(986)"), checks=[one], anchor=dated) == "image_check_invalid"
    assert code(table=nci_table("0", "(986)", "10,406")) == "image_check_invalid"


def test_the_rounding_of_many_terms_never_holds_a_wrong_digit_of_more_than_one_per_cent():
    def column(figure_printed, total):
        rows = [("Figure", [figure_printed]), *((f"Line {n}", ["100"]) for n in range(9)), ("Total", [total])]
        check = Check("column", "Figure; " + "; ".join(f"Line {n}" for n in range(9)) + " = Total")
        return dict(table=reading(rows, ["2025"]), cell=("Figure", "2025"), checks=[check], anchor=None)

    assert code(**column("80", "980"), typed="80") == "image_check_too_weak"  # 5 units of 80 are 6 %
    assert code(**column("896", "1,886"), typed="896") == "image_check_fails"  # 90 away: no rounding
    held = judged(**column("985", "1,886"), typed="985")  # a last digit, 0.1 %: the known limit
    assert (held.low, held.high) == (Decimal(981), Decimal(991))


@pytest.mark.parametrize("printed, total, found", [("200", "300", None), ("199", "299", "too weak")])
def test_one_per_cent_is_the_limit_and_holds_to_the_unit(printed, total, found):
    rows = [("Figure", [printed]), ("A", ["40"]), ("B", ["30"]), ("C", ["30"]), ("Total", [total])]
    want = dict(table=reading(rows, ["2025"]), cell=("Figure", "2025"), typed=printed, anchor=None,
                checks=[Check("column", "Figure; A; B; C = Total")])
    if found is None:
        assert judged(**want).high - int(printed) == 2
    else:
        assert code(**want) == "image_check_too_weak"


def test_percentages_add_only_with_percentages():
    assert code(table=nci_table("3%", "(986)")) == "image_check_invalid"
    rows = [("Offices", ["60.0%"]), ("Retail", ["40.0%"]), ("Total", ["100.0%"])]
    found = judged(table=reading(rows, ["2025"]), cell=("Offices", "2025"), typed="60.0", anchor=None,
                   scale=1, checks=[Check("column", "Offices; Retail = Total")])
    assert found.value == Decimal("60.0")


def test_the_operands_of_a_ratio_are_two_amounts_and_neither_is_the_figure():
    def of(rows, check="Net rents / Property", unit=""):
        return dict(table=reading(rows, ["2025"], "Yields", unit), cell=("Yield", "2025"), anchor=None,
                    checks=[Check("ratio", check)], typed="3.75", scale=1)

    percents = [("Net rents", ["37.5%"]), ("Property", ["1,000%"]), ("Yield", ["3.75%"])]
    assert code(**of(percents)) == "image_check_invalid"
    own = [("Yield", ["3.75"]), ("Property", ["100.00"])]
    assert code(**of(own, "Yield / Property", "%")) == "image_check_not_about_figure"


@pytest.mark.parametrize("before", ["150000000", "150499999"])
def test_a_year_before_that_rounds_to_the_same_anchor_is_refused(before):
    tagged = {**TAGGED, ("cash", 2024): Decimal(before)}
    assert code(tagged=tagged) == "image_anchor_ambiguous_year"


def test_the_same_yield_in_both_years_is_told_apart_by_the_heading_alone():
    rows = [("Net rents", ["377", "377"]), ("Property", ["10,056", "10,056"]), ("Yield", ["3.75%", "3.75%"])]
    table = reading(rows, ["2025", "2024"], "Yields", "")
    want = dict(table=table, checks=[RATIO], anchor=None, typed="3.75", scale=1)
    assert judged(cell=("Yield", "2025"), **want).value == Decimal("3.75")
    assert code(cell=("Yield", "2024"), **want) == "image_year_mismatch"


@pytest.mark.parametrize("label", ["2024", "Yield 31/12/24"])
def test_a_row_of_another_year_is_refused_though_the_title_names_this_one(label):
    """A table with the years down its rows: the heading names no year and the title names the report's."""
    table = reading([(label, ["3.75%"])], ["Yield"], "Yields, December 2025", "")
    with pytest.raises(ImageError) as refused:
        check_year((table, table), Asked((label, "Yield"), (), None), 2025, CLOSE)
    assert refused.value.code == "image_year_mismatch"


def test_the_row_of_the_anchor_is_of_the_year_too():
    rows = [ROWS[0], ("Cash 2024", ["150", "12", "(8)", "154"])]
    assert code(table=reading(rows), anchor=("Cash 2024", ANCHOR[1], "cash")) == "image_year_mismatch"


@pytest.mark.parametrize("heading, found", [
    ("9M24", "image_year_mismatch"), ("12M 24", "image_year_mismatch"), ("2S24", "image_year_mismatch"),
    ("'24", "image_year_mismatch"), ("Dec 24", "image_year_not_named"), ("31 dic 24", "image_year_mismatch"),
    ("202?", "image_year_not_named"), ("Market value", None),
])
def test_a_heading_that_may_name_another_year_is_not_saved_by_the_title(heading, found):
    table = reading([("Yield", ["3.75%"])], [heading], "Yields, December 2025", "")
    want = Asked(("Yield", heading), (), ("Yield", heading, "cash"))
    if found is None:
        check_year((table, table), want, 2025, CLOSE)
        return
    with pytest.raises(ImageError) as refused:
        check_year((table, table), want, 2025, CLOSE)
    assert refused.value.code == found


# The review of the plan: ten made-up tables that must be refused, and three that must pass.

NII = [("Net rents", ["377", "330"]), ("Property", ["10,056", "10,060"]), ("Yield", ["3.75%", "3.28%"])]


def yields(heading="2025", title="Yields, December 2025", cell="3.75", rows=NII, checks=(RATIO,),
           columns=None, asked=None, **more):
    table = reading(rows, columns or [heading, "Other"], title, "")
    return dict(table=table, cell=("Yield", asked or heading), checks=list(checks), anchor=None, typed=cell,
                scale=1, **more)


@pytest.mark.parametrize("heading", ["Previous", "Prior year", "Comparative", "N-1", "Current", "Amount"])
def test_refused_1_a_yield_under_a_heading_that_gives_no_year(heading):
    wanted = yields(columns=["2025", heading], asked=heading, cell="3.28")
    assert code(**wanted) == ("image_year_not_named" if heading == "Amount" else "image_year_mismatch")


def test_refused_2_the_minorities_of_the_year_before_under_no_year():
    columns = ["Group", "Share", "Minorities N-1", "Combined"]
    rows = [("Property", ["10,000", "300", "(700)", "9,600"]), ROWS[1]]
    check = Check("row", "Group; Share; Minorities N-1 = Combined")
    assert code(table=reading(rows, columns), cell=("Property", "Minorities N-1"), checks=[check],
                anchor=("Cash", "Group", "cash"), typed="700") == "image_year_mismatch"
    plain = ["Group", "Share", "Minorities", "Combined"]
    assert code(table=reading(rows, plain), cell=("Property", "Minorities"), anchor=None, typed="700",
                checks=[Check("row", "Group; Share; Minorities = Combined")]) == "image_year_not_named"


@pytest.mark.parametrize("label", ["December 2024", "2024"])
def test_refused_3_a_table_with_the_years_down_its_rows(label):
    table = reading([(label, ["377", "10,056", "3.75%"])], ["Rents", "Property", "Yield"], "Yields 2025", "")
    want = Asked((label, "Yield"), (), None)
    with pytest.raises(ImageError) as refused:
        check_year((table, table), want, 2025, CLOSE)
    assert refused.value.code == "image_year_mismatch"


def test_refused_3b_a_row_of_a_check_or_the_heading_row_above_is_of_another_year():
    rows = [("Net rents 2024", ["377", "330"]), *NII[1:]]
    assert code(**yields(rows=rows, checks=[Check("ratio", "Net rents 2024 / Property")])) \
        == "image_year_mismatch"
    block = [("December 2024", ["", ""]), *NII]
    assert code(**yields(rows=block)) == "image_year_mismatch"


@pytest.mark.parametrize("heading", [
    "30/06/2025", "H1 2025", "1H25", "Jun-25", "Q3 2025", "Forecast 2025", "LTM 2025", "9M 2025", "2025E",
    "June 2025", "Budget 2025", "6 months 2025",
])
def test_refused_4_an_interim_or_a_forecast_is_no_annual_figure(heading):
    assert code(**yields(heading=heading)) == "image_year_mismatch"


@pytest.mark.parametrize("title", ["Yields, H1 2025", "Yields at 30 June 2025", "Forecast yields 2025"])
def test_refused_4b_the_title_of_an_interim_table(title):
    assert code(**yields(title=title)) == "image_year_mismatch"


def test_refused_5_a_quotient_through_the_row_of_the_figure_or_a_percentage():
    rows = [("Ownership (100%)", ["100"]), ("Yield", ["3.15"])]
    for check in ("Yield / Ownership (100%)", "Ownership (100%) / Yield"):
        assert code(**yields(rows=rows, checks=[Check("ratio", check)], columns=["2025"], cell="3.15")) \
            == "image_check_not_about_figure"
    named = [("Occupancy %", ["75%"]), ("Base", ["2,000"]), ("Yield", ["3.75%"])]
    assert code(**yields(rows=named, checks=[Check("ratio", "Occupancy % / Base")], columns=["2025"])) \
        == "image_check_invalid"


OFFICES = [("Offices Paris", ["4,000"]), ("Minorities", ["936"]), ("Offices Madrid", ["2,000"]),
           ("Offices Barcelona", ["1,000"]), ("Other", ["100"]), ("Total", ["7,836"])]


@pytest.mark.parametrize("spec", [
    "-Minorities; -Offices Madrid; -Offices Barcelona; Other; Total = Offices Paris",  # chosen signs
    "Offices Paris; Minorities; Offices Barcelona; Other = Total",  # a row left out
    "Offices Paris; Minorities; Offices Madrid; Offices Barcelona; Total = Other",  # the total inside
])
def test_refused_6_a_sum_the_session_builds_at_will(spec):
    assert code(table=reading(OFFICES, ["2025"]), cell=("Minorities", "2025"), anchor=None, typed="936",
                checks=[Check("column", spec)]) == "image_check_invalid"


def test_refused_7_a_row_left_out_that_one_reader_alone_dropped():
    whole = reading([("A", ["1,000"]), ("Extra", ["5"]), ("B", ["2,000"]), ("Total", ["3,000"])], ["2025"])
    short = reading([("A", ["1,000"]), ("B", ["2,000"]), ("Total", ["3,000"])], ["2025"])
    want = Asked(("A", "2025"), (Check("column", "A; B = Total"),), None)
    with pytest.raises(ImageError) as refused:
        check_blocks((short, whole), want)
    assert refused.value.code == "image_check_invalid"


@pytest.mark.parametrize("heading", [
    "∆ 2025", "YoY 2025", "Diff. 2025", "Delta 2025", "Evol. 2025", "Variación 2025", "Variacion 2025",
])
def test_refused_8_a_column_of_changes(heading):
    assert code(**yields(heading=heading)) == "image_column_is_change"


def test_refused_9_an_anchor_in_a_column_the_check_does_not_use():
    columns = [*COLUMNS, "Memo 2025"]
    rows = [(label, [*cells, "150"]) for label, cells in ROWS]
    assert code(table=reading(rows, columns), anchor=("Cash", "Memo 2025", "cash")) \
        == "image_check_not_about_figure"


def test_refused_10_a_year_the_reader_could_not_read():
    assert code(**yields(heading="202?")) == "image_year_not_named"


def test_passes_1_the_row_sum_of_the_minorities():
    rows = [("Investment properties", ["11,392", "387", "(986)", "10,793"]), ("Assets held", ["20", "1",
            "(2)", "19"]), ("Cash and cash equivalents", ["150", "12", "(8)", "154"])]
    columns = ["Group as reported 2025", "Share of material associates", "Non controlling interest",
               "Combined 2025"]
    check = Check("row", "Group as reported 2025; Share of material associates; Non controlling interest = "
                  "Combined 2025")
    found = judged(table=reading(rows, columns, "Balance sheet, 31 December 2025"), checks=[check],
                   anchor=("Cash and cash equivalents", "Group as reported 2025", "cash"))
    assert (found.value, found.low, found.high) == (986, 984, 988)


def test_passes_2_the_column_sum_with_its_total_first():
    rows = [("Total portfolio", ["11,945"]), ("Properties", ["11,392"]), ("Land", ["458"]),
            ("Works", ["89"]), ("Other", ["6"]), ("Cash", ["150"])]
    found = judged(table=reading(rows, ["December 2025"]), cell=("Properties", "December 2025"),
                   typed="11392", anchor=("Cash", "December 2025", "cash"),
                   checks=[Check("column", "Properties; Land; Works; Other = Total portfolio")])
    assert found.value == 11392 and found.low <= 11392 <= found.high


@pytest.mark.parametrize("heading", ["2025", "31/12/2025", "31 December 2025", "December 31, 2025",
                                     "12M 2025", "FY 2025", "Dec-25"])
def test_passes_3_the_ratio_of_the_yield(heading):
    assert judged(**yields(heading=heading)).value == Decimal("3.75")


def test_the_close_of_the_company_is_the_date_a_table_may_write():
    table = reading([("Yield", ["3.75%"])], ["31/01/2025"], "Yields, January 2025", "")
    want = Asked(("Yield", "31/01/2025"), (), None)
    check_year((table, table), want, 2025, date(2025, 1, 31))
    with pytest.raises(ImageError) as refused:
        check_year((table, table), want, 2025, CLOSE)
    assert refused.value.code == "image_year_mismatch"


def test_the_anchor_is_in_a_column_of_the_check_even_under_a_heading_that_names_the_year():
    rows = [("A", ["1,000", "150"]), ("B", ["2,000", "7"]), ("Total", ["3,000", "157"])]
    assert code(table=reading(rows, ["2025", "Memo 2025"]), cell=("A", "2025"), typed="1000",
                checks=[Check("column", "A; B = Total")], anchor=("A", "Memo 2025", "cash")) \
        == "image_check_not_about_figure"


@pytest.mark.parametrize("heading", ["Prior year", "Previous", "N-1", "Current"])
def test_a_column_of_another_year_is_refused_even_with_the_anchor_in_it(heading):
    rows = [("A", ["986"]), ("B", ["14"]), ("Total", ["1,000"]), ("Cash", ["150"])]
    assert code(table=reading(rows, [heading]), cell=("A", heading), anchor=("Cash", heading, "cash"),
                checks=[Check("column", "A; B = Total")]) == "image_year_mismatch"


# The real shape: a row sum whose figure stands in a column with no year, beside a printed dash.

SHAPE_COLUMNS = ["Group as reported 2025", "Share of joint venture", "Non controlling interest",
                 "Combined 2025"]
SHAPE_ROWS = [("Investment properties", ["11,779", "-", "(986)", "10,793"]),
              ("Cash", ["150", "12", "(8)", "154"])]
SHAPE_SUM = Check("row", "Group as reported 2025; Non controlling interest = Combined 2025")


def shape(columns=SHAPE_COLUMNS, rows=SHAPE_ROWS, title="December 2025", check=SHAPE_SUM, **more):
    anchor = ("Cash", columns[0], "cash")
    return dict(table=reading(rows, columns, title), cell=("Investment properties", columns[2]),
                checks=[check], anchor=anchor, **more)


def test_passes_4_the_real_shape_with_a_dash_in_the_run_and_no_year_over_the_figure():
    found = judged(**shape())
    assert found.value == 986 and found.equations == ("11.779 − 986 = 10.793",)


@pytest.mark.parametrize("empty", ["-", "na", "", "0", "0.0"])
def test_a_cell_with_no_number_or_a_zero_is_no_term_and_does_not_break_the_run(empty):
    rows = [(SHAPE_ROWS[0][0], ["11,779", empty, "(986)", "10,793"]), SHAPE_ROWS[1]]
    assert judged(**shape(rows=rows)).value == 986


@pytest.mark.parametrize("between", ["5", "?", "(986) M€", "see note"])
def test_refused_11_a_cell_with_something_in_it_left_out_of_the_run(between):
    rows = [(SHAPE_ROWS[0][0], ["11,779", between, "(986)", "10,793"]), SHAPE_ROWS[1]]
    assert code(**shape(rows=rows)) == "image_check_invalid"


def test_refused_12_the_real_shape_with_a_column_of_2024():
    columns = [SHAPE_COLUMNS[0], "Share of joint venture 2024", *SHAPE_COLUMNS[2:]]
    in_sum = Check("row", "Group as reported 2025; Share of joint venture 2024; Non controlling interest = "
                   "Combined 2025")
    rows = [(SHAPE_ROWS[0][0], ["11,392", "387", "(986)", "10,793"]), SHAPE_ROWS[1]]
    assert code(**shape(columns, rows, check=in_sum)) == "image_year_mismatch"
    old = ["Group as reported 2024", *SHAPE_COLUMNS[1:]]
    check = Check("row", "Group as reported 2024; Non controlling interest = Combined 2025")
    assert code(**shape(old, check=check)) == "image_year_mismatch"


def test_the_year_of_a_row_sum_is_that_of_its_total_or_else_of_the_title():
    undated = [*SHAPE_COLUMNS[:3], "Combined"]
    check = Check("row", "Group as reported 2025; Non controlling interest = Combined")
    assert judged(**shape(undated, check=check)).value == 986
    assert judged(**shape(title="Balance sheet")).value == 986  # the total says it
    assert code(**shape(undated, check=check, title="Balance sheet")) == "image_year_not_named"
    assert code(**shape(title="December 2024")) == "image_year_not_named"
    anchored_elsewhere = shape(undated, check=check)
    anchored_elsewhere["anchor"] = ("Cash", "Share of joint venture", "cash")
    assert code(**anchored_elsewhere) == "image_check_not_about_figure"
    assert code(**{**shape(), "anchor": None}) == "image_year_not_named"


def test_a_column_of_the_sum_under_a_refused_word_refuses_the_row_sum():
    columns = [SHAPE_COLUMNS[0], "Prior year", *SHAPE_COLUMNS[2:]]
    check = Check("row", "Group as reported 2025; Prior year; Non controlling interest = Combined 2025")
    rows = [(SHAPE_ROWS[0][0], ["11,392", "387", "(986)", "10,793"]), SHAPE_ROWS[1]]
    assert code(**shape(columns, rows, check=check)) == "image_year_mismatch"


def test_down_a_column_the_column_gives_the_year_itself():
    rows = [("Own use", ["986"]), ("Land", ["14"]), ("Total", ["1,000"]), ("Cash", ["150"])]
    want = dict(cell=("Own use", "Amount"), anchor=("Cash", "Amount", "cash"),
                checks=[Check("column", "Own use; Land = Total")])
    beside = [(label, [*cells, "1"]) for label, cells in rows]
    assert code(table=reading(beside, ["Amount", "2024"]), **want) == "image_year_not_named"


def test_a_dash_or_a_zero_between_the_rows_of_a_column_sum_is_no_term():
    rows = [("A", ["100"]), ("Joint venture", ["-"]), ("Held for sale", ["0"]), ("B", ["200"]),
            ("Total", ["300"])]
    want = dict(table=reading(rows, ["2025"]), cell=("A", "2025"), anchor=None, typed="100")
    assert judged(checks=[Check("column", "A; B = Total")], **want).value == 100


# The second review: figures of the year before that still got in, and good tables that were refused.

def refused(table, want, fiscal_year=2025):
    with pytest.raises(ImageError) as said:
        check_year((table, table), want, fiscal_year, CLOSE)
    return said.value.code


@pytest.mark.parametrize("date_", ["31 Dec 24", "Dec 24", "31 December 24", "12/24", "31.12.24",
                                   "At 31 de diciembre de 24", "12/2024"])
def test_a_year_of_two_digits_in_a_row_or_in_its_heading_is_read(date_):
    assert code(**yields(rows=[(f"Net rents {date_}", ["377", "330"]), *NII[1:]],
                         checks=[Check("ratio", f"Net rents {date_} / Property")])).startswith("image_year")
    block = [(date_, ["", ""]), *NII]
    assert code(**yields(rows=block)).startswith("image_year")


OPENING = ["Opening", "Opening balance", "At start of year", "LY", "Restated opening", "Beginning",
           "Apertura", "Saldo inicial", "Ouverture", "Anfang", "Anfangsbestand", "Brought forward"]


@pytest.mark.parametrize("word", OPENING)
def test_an_opening_balance_is_refused_in_a_column_and_in_a_row(word):
    columns = [word, "Additions", "Closing 2025"]
    rows = [("Property", ["986", "14", "1,000"]), ("Cash", ["150", "7", "157"])]
    check = Check("row", f"{word}; Additions = Closing 2025")
    assert code(table=reading(rows, columns), cell=("Property", word), checks=[check],
                anchor=("Cash", "Closing 2025", "cash")) == "image_year_mismatch"
    down = [(word, ["986"]), ("Additions", ["14"]), ("Closing", ["1,000"])]
    assert code(table=reading(down, ["2025"]), cell=(word, "2025"), anchor=None,
                checks=[Check("column", f"{word}; Additions = Closing")]) == "image_year_mismatch"


def test_the_initial_yield_is_no_opening_balance():
    rows = [NII[0], NII[1], ("Rentabilidad inicial neta", ["3.75%", "3.28%"])]
    table = reading(rows, ["2025", "Other"], "Yields", "")
    assert judged(table=table, cell=("Rentabilidad inicial neta", "2025"), checks=[RATIO], anchor=None,
                  typed="3.75", scale=1).value == Decimal("3.75")


def test_of_several_columns_the_one_with_no_year_holds_only_a_term_of_a_proven_sum():
    columns = ["Part 2025", "Rest 2025", "Start"]
    rows = [("Property", ["986", "14", "1,000"]), ("Cash", ["150", "7", "157"])]
    total = dict(cell=("Property", "Start"), anchor=("Cash", "Part 2025", "cash"), typed="1000",
                 checks=[Check("row", "Part 2025; Rest 2025 = Start")])
    assert code(table=reading(rows, columns), **total) == "image_year_not_named"
    by_city = reading([("Rents", ["377", "8"]), ("Value", ["10,056", "9"]), ("Yield", ["3.75%", "3.10%"])],
                      ["Paris", "Madrid"], "Yields, December 2025", "")
    assert code(table=by_city, cell=("Yield", "Paris"), checks=[Check("ratio", "Rents / Value")],
                anchor=None, typed="3.75", scale=1) == "image_year_not_named"


TOTALS = [("Paris", ["100"]), ("Madrid", ["5"]), ("Barcelona", ["200"]), ("Total (1)", ["305"]),
          ("Total (2)", ["300"])]


def test_a_typed_note_tells_two_totals_apart_and_the_sum_is_still_looked_at():
    table = reading(TOTALS, ["2025"])
    left_out = Check("column", "Paris; Barcelona = Total (1)")
    assert code(table=table, cell=("Paris", "2025"), checks=[left_out], anchor=None, typed="100") \
        == "image_check_invalid"
    assert code(table=table, cell=("Paris", "2025"), anchor=None, typed="100",
                checks=[Check("column", "Paris; Barcelona = Total")]) == "image_cell_ambiguous"


@pytest.mark.parametrize("asked", [
    Asked(("Nowhere", "2025"), (), None), Asked(("Paris", "Nowhere"), (), None),
    Asked(("Paris", "2025"), (Check("column", "Paris; Nowhere = Total (1)"),), None),
    Asked(("Paris", "2025"), (), ("Nowhere", "2025", "cash")),
])
def test_a_name_that_is_not_there_once_fails_and_is_never_passed_unchecked(asked):
    table = reading(TOTALS, ["2025"])
    with pytest.raises(ImageError) as said:
        check_year((table, table), asked, 2025, CLOSE)
        check_blocks((table, table), asked)
    assert said.value.code == "image_cell_not_found"


def test_the_heading_of_the_block_of_any_row_of_a_check_counts():
    rows = [("December 2025", [""]), ("Net rents", ["377"]), ("December 2024", [""]),
            ("Property", ["10,056"]),
            ("Yield", ["3.75%"])]
    table = reading(rows, ["Amount"], "Yields, December 2025", "")
    assert refused(table, Asked(("Yield", "Amount"), (RATIO,), None)) == "image_year_mismatch"


@pytest.mark.parametrize("between", [("-", ["-"]), ("Offices", [""])])
def test_dashes_or_a_sub_heading_do_not_replace_the_heading_of_the_year(between):
    rows = [("December 2024", [""]), between, ("Net rents", ["377"]), ("Property", ["10,056"]),
            ("Yield", ["3.75%"])]
    table = reading(rows, ["2025"], "Yields", "")
    assert refused(table, Asked(("Yield", "2025"), (RATIO,), None)) == "image_year_mismatch"
    later = [rows[0], ("Yield 2024 basis", [""]), ("December 2025", [""]), *rows[2:]]
    check_year((reading(later[2:], ["2025"], "Yields", ""),) * 2, Asked(("Yield", "2025"), (), None), 2025,
               CLOSE)


@pytest.mark.parametrize("unit", ["June 2025", "H1 2025", "At 31 December 2024", "€m, forecast"])
def test_the_unit_text_is_of_the_year_and_of_the_period(unit):
    table = reading([("Yield", ["3.75%"])], ["2025"], "Yields", unit)
    assert refused(table, Asked(("Yield", "2025"), (), None)) == "image_year_mismatch"


def test_passes_5_a_row_of_estimated_costs_and_a_table_with_a_change_and_a_basis_of_100_per_cent():
    rows = [("Net rents (100% basis)", ["377", "14.2%"]),
            ("Allowance for estimated purchasers' costs", ["56", "1.0%"]),
            ("Property", ["10,000", "0.6%"]), ("Property with costs", ["10,056", "0.6%"]),
            ("Yield", ["3.75%", "-"])]
    table = reading(rows, ["2025", "% change"], "Yields", "")
    want = dict(table=table, cell=("Yield", "2025"), anchor=None, typed="3.75", scale=1,
                checks=[Check("ratio", "Net rents (100% basis) / Property with costs")])
    assert judged(**want).value == Decimal("3.75")
    costs = [("Property", ["10,000"]), ("Allowance for estimated purchasers' costs", ["56"]),
             ("Total", ["10,056"])]
    check_year((reading(costs, ["2025"]),) * 2, Asked(
        ("Property", "2025"),
        (Check("column", "Property; Allowance for estimated purchasers' costs = Total"),), None), 2025, CLOSE)


def test_a_forecast_row_of_a_named_year_is_still_refused():
    assert code(**yields(rows=[("Net rents 2025E", ["377", "330"]), *NII[1:]],
                         checks=[Check("ratio", "Net rents 2025E / Property")])) == "image_year_mismatch"


@pytest.mark.parametrize("empty", ["n.d.", "n.s.", "x", "*", "-%", "– %"])
def test_more_ways_of_printing_no_number(empty):
    rows = [(SHAPE_ROWS[0][0], ["11,779", empty, "(986)", "10,793"]), SHAPE_ROWS[1]]
    assert judged(**shape(rows=rows)).value == 986


@pytest.mark.parametrize("title", [
    "Results at 31 December 2025 and outlook", "Yields 2025, published 19 February 2026",
    "Yields 2025 (published: February 19, 2026)", "Yields 2025, published 19/02/26",
])
def test_passes_6_a_title_with_an_outlook_or_the_day_it_was_published(title):
    assert judged(**yields(title=title)).value == Decimal("3.75")
    assert judged(**shape(title=title)).value == 986


@pytest.mark.parametrize("title, found", [
    ("Yields, December 2025", None), ("Yields", "image_year_not_named"),
    ("Yields 2025 and 2024", "image_year_not_named"),
])
def test_passes_7_down_a_column_the_year_of_the_title_when_no_column_has_one(title, found):
    rows = [("Paris", ["200"]), ("Madrid", ["100"]), ("Total", ["300"])]
    want = dict(table=reading(rows, ["Value"], title), cell=("Paris", "Value"), typed="200", anchor=None,
                checks=[Check("column", "Paris; Madrid = Total")])
    if found is None:
        assert judged(**want).value == 200
    else:
        assert code(**want) == found


def test_the_title_gives_no_year_to_a_column_beside_one_that_has_it():
    rows = [("Paris", ["200", "190"]), ("Madrid", ["100", "90"]), ("Total", ["300", "280"])]
    assert code(table=reading(rows, ["Value", "2024"], "Yields, December 2025"), cell=("Paris", "Value"),
                typed="200", anchor=None, checks=[Check("column", "Paris; Madrid = Total")]) \
        == "image_year_not_named"


@pytest.mark.parametrize("heading", ["Target 2025", "Objetivo 2025", "HY 2025", "06/2025"])
def test_the_words_and_dates_of_the_plan(heading):
    assert code(**yields(heading=heading)) == "image_year_mismatch"


def test_a_whole_block_that_does_not_hold_the_figure_checks_nothing_of_it():
    rows = [("Paris", ["200"]), ("Madrid", ["100"]), ("Total", ["300"]), ("Cash", ["150"])]
    assert code(table=reading(rows, ["2025"]), cell=("Cash", "2025"), anchor=None, typed="150",
                checks=[Check("column", "Paris; Madrid = Total")]) == "image_check_not_about_figure"
