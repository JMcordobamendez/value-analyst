import decimal
from decimal import Decimal

import pytest
from metric_support import C, facts_of, grid

from valor.calc import (
    ASSUMED_ZERO,
    DERIVED_IDENTITY,
    DERIVED_SUM,
    LABEL_COLLISION,
    MARKET,
    Grid,
    NotMeaningful,
    Val,
    assumed_zero,
    calc,
    derived_note,
    div,
    from_fact,
    missing,
    weakest,
)
from valor.model import NO_FILING_FOR_YEAR, Fact, Flag, Source, Status

D = Decimal


def make(name, value, **kw):
    return Val(name, D(value), Status.OFFICIAL, **kw)


def test_a_value_taken_from_a_fact_keeps_its_status_flags_and_names_itself_as_its_input():
    [fact] = facts_of({"ebit": {2023: C(50, Status.OFFICIAL_INCONSISTENT, (Flag.JUDGEMENT,))}})
    v = from_fact(fact)
    assert (v.name, v.value, v.status) == ("ebit@2023", D(50), Status.OFFICIAL_INCONSISTENT)
    assert v.flags == {Flag.JUDGEMENT} and v.inputs == ("ebit@2023",)


def test_a_result_is_as_weak_as_its_weakest_input_and_carries_all_the_flags():
    a = make("a", 10, flags=frozenset({Flag.ESTIMATE}), inputs=("a",))
    b = Val("b", D(4), Status.OFFICIAL_INCONSISTENT, flags=frozenset({MARKET}), inputs=("b",))
    out = calc("a_over_b", lambda x, y: x / y, a, b)
    assert out.value == D("2.5") and out.status == Status.OFFICIAL_INCONSISTENT
    assert out.flags == {Flag.ESTIMATE, MARKET} and out.inputs == ("a", "b")


def test_the_first_null_input_is_named_in_the_reason_and_nothing_is_computed():
    called = []
    out = calc("ratio", lambda x, y: called.append(1) or x / y, make("a", 1),
               missing("b@2023", "not_tagged"), missing("c@2023", "conflict:concepts"))
    assert (out.value, out.status) == (None, Status.MISSING)
    assert out.reason == "missing_input:b@2023(not_tagged)" and not called


def test_a_year_before_the_first_report_is_a_short_history_not_a_plain_gap():
    out = calc("roce@2020", lambda x: x, missing("total_assets@2019", "no_filing_for_year"))
    assert out.reason == "insufficient_history:total_assets@2019"
    again = calc("outer", lambda x: x, out)  # the root cause travels up untouched
    assert again.reason == "insufficient_history:total_assets@2019"


def test_a_year_displaced_by_a_label_collision_is_a_gap_of_its_own_not_a_short_history():
    facts = facts_of({"total_assets": [100, 110, 120]}, years=[2021, 2022, 2023])
    note = {"ends": ["2022-12-30", "2022-12-31"], "displaced_by": 2023}
    facts[1] = Fact("t", "total_assets", 2022, "2022-12-31", Source.SEC_XBRL, Status.MISSING,
                    reason=NO_FILING_FOR_YEAR, detail={"label_collision": note})
    g = Grid(facts)
    assert g.years == [2021, 2022, 2023]  # the displaced year still is a year with a report
    gap = g.v("total_assets", 2022)
    assert gap.reason == LABEL_COLLISION and gap.detail["label_collision"] == note
    out = calc("roce@2023", lambda a, b: a + b, g.v("total_assets", 2023), gap)
    assert out.reason == "label_collision:total_assets@2022"
    assert calc("outer", lambda x: x, out).reason == out.reason  # the root cause travels up
    before_first = grid({"total_assets": [1, 2, 3]}, years=[2020, 2021, 2022], first=2021)
    assert before_first.v("total_assets", 2020).reason == "no_filing_for_year"  # a true short history


def test_a_missing_input_reason_is_not_wrapped_again_by_the_next_metric():
    inner = calc("inner", lambda x: x, missing("ebit@2023", "not_tagged"))
    outer = calc("outer", lambda x: x, inner)
    assert outer.reason == "missing_input:ebit@2023(not_tagged)"


def test_a_denominator_at_or_below_zero_is_not_meaningful_never_a_number():
    for bad in (0, -5):
        out = calc("m@2023", lambda a, b: div(a, b, "base"), make("a", 1), make("b", bad))
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL,
                                                         "denominator<=0:base")


def test_a_not_meaningful_input_makes_the_next_metric_not_meaningful_naming_why():
    tax = calc("tax_rate@2023", lambda: (_ for _ in ()).throw(NotMeaningful("tax_rate_outside_0_1")))
    roic = calc("roic@2023", lambda t: t, tax)
    assert roic.status == Status.NOT_MEANINGFUL
    assert roic.reason == "input_not_meaningful:tax_rate@2023(tax_rate_outside_0_1)"
    deeper = calc("deeper", lambda t: t, roic)
    assert deeper.reason == roic.reason  # the root cause, not a chain


def test_a_zero_that_was_assumed_says_so_and_a_real_gap_is_never_turned_into_one():
    g = Grid(facts_of({"lease_current": {2022: None, 2023: 7},
                       "minorities_bs": {2022: C(None, Status.CONFLICT, reason="conflict:concepts"),
                                         2023: 1}}, years=[2021, 2022, 2023], first=2022))
    zero = g.opt("lease_current", 2022)
    assert zero.value == 0 and zero.notes == ("assumed_zero:lease_current@2022",)
    assert g.opt("lease_current", 2023).value == 7 and not g.opt("lease_current", 2023).notes
    assert g.opt("minorities_bs", 2022).value is None  # in conflict: not zero
    assert g.opt("lease_current", 2021).reason == "no_filing_for_year"  # before the first report
    with pytest.raises(KeyError, match="lease_curent"):  # a typo is not a line the filer leaves out
        g.opt("lease_curent", 2023)


def test_a_strict_lookup_of_a_line_the_filer_does_not_tag_is_a_named_gap():
    g = grid({"revenue": {2022: 10, 2023: None}})
    assert g.v("revenue", 2023).reason == "not_tagged"
    assert g.v("revenue", 2022).value == 10 and g.v("revenue", 2022).inputs == ("revenue@2022",)
    assert g.v("revenue", 2030).reason == "no_filing_for_year"
    assert not g.tagged("revenue", 2023) and g.tagged("revenue", 2022)


def test_the_years_with_a_report_start_at_the_first_year_the_filer_has_data():
    g = grid({"revenue": [1, 2, 3, 4]}, years=[2020, 2021, 2022, 2023], first=2021)
    assert g.years == [2021, 2022, 2023] and g.first_year == 2021


def test_interim_figures_never_enter_the_annual_grid():
    facts = facts_of({"revenue": {2023: 10}})
    from dataclasses import replace
    interim = replace(facts[0], value=D(99), flags=(Flag.INTERIM,))
    assert Grid([*facts, interim]).v("revenue", 2023).value == 10


def test_the_average_of_two_balances_and_the_year_it_cannot_be_taken():
    g = grid({"total_assets": [100, 120, 140]}, years=[2021, 2022, 2023], first=2021)
    avg = g.average("avg_assets@2023", 2023, lambda y: g.v("total_assets", y), ["total_assets"])
    assert avg.value == 130 and avg.inputs == ("total_assets@2022", "total_assets@2023")
    first = g.average("avg_assets@2021", 2021, lambda y: g.v("total_assets", y), ["total_assets"])
    assert first.reason == "insufficient_history:total_assets@2020"


def test_an_average_across_an_accounting_basis_break_is_flagged_and_still_computed():
    event = {"id": "asc842", "first_fiscal_year": 2020, "lines": ["total_assets"]}
    g = grid({"total_assets": [100, 150, 160, 170], "equity_attrib": [10, 11, 12, 13]},
             years=[2019, 2020, 2021, 2022], events=[event])
    over = g.average("a", 2020, lambda y: g.v("total_assets", y), ["total_assets"])
    assert over.value == 125 and Flag.BASIS_BREAK in over.flags
    assert over.notes == ("basis_break:asc842@2020",)
    after = g.average("a", 2021, lambda y: g.v("total_assets", y), ["total_assets"])
    assert Flag.BASIS_BREAK not in after.flags  # both balances are on the new basis
    other = g.average("e", 2020, lambda y: g.v("equity_attrib", y), ["equity_attrib"])
    assert Flag.BASIS_BREAK not in other.flags  # a line the event does not touch


def test_weakest_orders_the_statuses_by_how_much_trust_they_deserve():
    assert weakest([Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT]) == Status.OFFICIAL_INCONSISTENT
    assert weakest([Status.OFFICIAL, Status.PDF_SINGLE]) == Status.PDF_SINGLE
    assert weakest([Status.OFFICIAL]) == Status.OFFICIAL


def test_as_dict_leaves_out_what_is_empty_and_shows_the_mark():
    v = Val("x@2023", D("1.5"), Status.OFFICIAL, flags=frozenset({Flag.ESTIMATE}),
            notes=("n",), inputs=("a@2023",))
    assert v.as_dict() == {"value": D("1.5"), "status": "official", "mark": "✓E",
                           "flags": ["estimate"], "notes": ["n"], "inputs": ["a@2023"]}
    gap = missing("y@2023", "not_tagged")
    assert gap.as_dict() == {"value": None, "status": "missing", "mark": "—",
                             "reason": "not_tagged"}


def test_assumed_zero_is_a_plain_value_with_a_note_and_no_inputs():
    z = assumed_zero("lease_current@2023", "lease_current")
    assert (z.value, z.inputs, z.notes) == (0, (), ("assumed_zero:lease_current",))
    with pytest.raises(NotMeaningful):
        div(D(1), D(0), "x")


def test_the_notes_of_the_inputs_travel_to_the_metric_computed_from_them():
    g = Grid(facts_of({"ebit": {2022: 5, 2023: 5}, "lease_current": {2022: None, 2023: None}},
                      years=[2022, 2023]))
    out = calc("m@2022", lambda a, b: a + b, g.v("ebit", 2022), g.opt("lease_current", 2022),
               notes=["own"])
    assert out.value == 5 and out.notes == ("assumed_zero:lease_current@2022", "own")
    assert calc("outer", lambda x: x, out).notes == out.notes


def test_a_formula_must_give_a_finite_decimal_anything_else_is_a_programming_error():
    for bad in (1, 0.5, "1", None, Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises(TypeError, match="finite Decimal"):
            calc("m", lambda a, bad=bad: bad, make("a", 1))


def test_a_bare_division_by_zero_is_a_bug_that_raises_not_a_not_meaningful_figure():
    with pytest.raises(decimal.DivisionByZero):
        calc("m", lambda a, b: a / b, make("a", 1), make("b", 0))


def test_the_statuses_are_ordered_from_the_most_to_the_least_trusted():
    order = [Status.OFFICIAL, Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE,
             Status.OFFICIAL_INCONSISTENT]
    for i, strong in enumerate(order):
        for weak in order[i:]:
            assert weakest([strong, weak]) == weak == weakest([weak, strong])


def test_a_not_meaningful_result_keeps_the_flags_notes_and_inputs_of_what_it_was_computed_from():
    a = make("a", 1, flags=frozenset({Flag.ESTIMATE}), notes=("n",), inputs=("a@1",))
    out = calc("m", lambda x: div(x, D(0), "base"), a, flags=[MARKET], notes=["own"])
    assert out.status == Status.NOT_MEANINGFUL
    assert (out.flags, out.notes, out.inputs) == ({Flag.ESTIMATE, MARKET}, ("n", "own"), ("a@1",))


def test_the_detail_given_to_calc_is_kept_in_the_result():
    out = calc("m", lambda x: x, make("a", 1), detail={"window": [2020, 2023]})
    assert out.detail == {"window": [2020, 2023]}


def test_a_null_input_in_conflict_gives_a_missing_result_that_names_the_conflict():
    gap = missing("equity@2023", "conflict:concepts", Status.CONFLICT)
    out = calc("m", lambda x: x, gap)
    assert (out.status, out.reason) == (Status.MISSING, "missing_input:equity@2023(conflict:concepts)")


def test_two_figures_for_the_same_line_and_year_are_refused_not_silently_collapsed():
    [fact] = facts_of({"revenue": {2023: 10}})
    from dataclasses import replace
    with pytest.raises(ValueError, match="revenue.*2023"):
        Grid([fact, replace(fact, value=D(11))])


def test_the_chart_given_to_grid_is_the_one_that_says_which_lines_exist():
    from valor.chart import Chart, ChartLine
    small = Chart("t", (ChartLine("revenue", "is", "flow", "currency", "Revenue"),))
    g = Grid(facts_of({"revenue": {2023: None}}), chart=small)
    assert g.opt("revenue", 2023).value == 0
    with pytest.raises(KeyError, match="lease_current"):  # a real line, but not in this chart
        g.opt("lease_current", 2023)


def test_a_strict_lookup_or_a_tagged_check_of_a_misspelt_line_raises_too():
    g = grid({"revenue": {2022: 10}})
    with pytest.raises(KeyError, match="revenu"):
        g.v("revenu", 2022)
    with pytest.raises(KeyError, match="revenu"):
        g.tagged("revenu", 2022)


def test_the_grid_knows_the_period_end_of_each_fiscal_year_and_none_before_the_first_report():
    g = grid({"cash": [1, 2, 3]}, years=[2021, 2022, 2023], first=2022)
    assert g.period_end(2023) == "2023-12-31" and g.period_end(2022) == "2022-12-31"
    assert g.period_end(2021) is None  # a year with no filing has no balance sheet date
    assert g.period_end(2030) is None


def test_a_fiscal_year_takes_the_latest_date_among_its_figures():
    def fact(line, end):
        return Fact("t", line, 2023, end, Source.SEC_XBRL, Status.OFFICIAL, value=Decimal(1),
                    unit="USD", currency="USD")

    for ends in (("2023-09-30", "2023-10-01"), ("2023-10-01", "2023-09-30")):
        g = Grid([fact("cash", ends[0]), fact("revenue", ends[1])])
        assert g.period_end(2023) == "2023-10-01"


def test_the_grid_knows_the_real_start_of_a_fiscal_year_from_its_duration_facts():
    def fact(line, start, end):
        return Fact("t", line, 2023, end, Source.SEC_XBRL, Status.OFFICIAL, value=Decimal(1),
                    unit="USD", currency="USD", period_start=start)

    g = Grid([fact("revenue", "2023-07-01", "2023-12-31"), fact("cash", None, "2023-12-31"),
              fact("net_income", "2023-07-15", "2023-12-31")])
    assert g.period_start(2023) == "2023-07-01"  # the earliest; an instant has no start
    assert g.period_start(2022) is None and g.period_start(2030) is None
    assert Grid([fact("cash", None, "2023-12-31")]).period_start(2023) is None


def test_only_the_annual_duration_facts_of_a_year_give_its_start():
    def fact(year, start, end, *flags):
        return Fact("t", "revenue", year, end, Source.SEC_XBRL, Status.OFFICIAL, value=Decimal(1),
                    unit="USD", currency="USD", period_start=start, flags=flags)

    g = Grid([fact(2023, "2023-01-01", "2023-12-31"),
              Fact("t", "cash", 2023, "2023-06-30", Source.SEC_XBRL, Status.OFFICIAL,
                   value=Decimal(1), unit="USD", currency="USD", period_start="2023-04-01",
                   flags=(Flag.INTERIM,))])
    assert g.period_start(2023) == "2023-01-01"  # the quarter does not pull it back
    assert g.period_start(2024) is None  # the year after the only start has none
    assert g.period_start(2022) is None


def test_the_grid_says_which_concept_a_figure_was_read_from_and_none_when_there_is_no_figure():
    g = Grid(facts_of({"capex_ppe": {2022: None, 2023: -5}}))
    assert g.concept("capex_ppe", 2023) == "us-gaap:capex_ppe"
    assert g.concept("capex_ppe", 2022) is None  # a gap has no concept
    assert g.concept("cfo", 2023) is None  # a line the filer does not tag
    assert g.concept("capex_ppe", 1999) is None  # a year with no report


def test_the_concept_of_a_line_that_is_not_in_the_chart_raises_like_every_other_lookup():
    g = Grid(facts_of({"capex_ppe": {2023: -5}}))
    with pytest.raises(KeyError):
        g.concept("capex_pp", 2023)  # a typo must never read as "no concept"


IDENTITY = "accounting identity: gross profit = revenue - cost of sales"
SUM = "sum of the reported short-term debt rows of the balance sheet"


def test_a_figure_the_engine_derived_carries_its_kind_as_a_note_that_calc_passes_on():
    [by_identity] = facts_of({"gross_profit": {2023: C(60, detail={"derived": IDENTITY})}})
    [by_sum] = facts_of({"st_debt": {2023: C(5, detail={"derived": SUM})}})
    [filed] = facts_of({"revenue": {2023: C(100)}})
    assert from_fact(by_identity).notes == (DERIVED_IDENTITY,)
    assert from_fact(by_sum).notes == (DERIVED_SUM,)
    assert from_fact(filed).notes == ()
    margin = calc("margin", lambda a, b: a / b, from_fact(by_identity), from_fact(filed))
    assert margin.notes == (DERIVED_IDENTITY,)  # a metric built on it says so
    both = calc("both", lambda a, b: a + b, from_fact(by_identity), from_fact(by_sum))
    assert both.notes == (DERIVED_IDENTITY, DERIVED_SUM)


def test_a_derived_figure_the_engine_refused_has_no_value_and_so_no_derived_note():
    [refused] = facts_of({"st_debt": {2023: C(None, Status.MISSING, reason="component_unusable:x",
                                              detail={"derived": SUM})}})
    assert from_fact(refused).notes == () and from_fact(refused).value is None


def test_every_derivation_the_engine_has_is_classified_and_an_unknown_one_is_an_error():
    from valor import derive

    hows = {name: getattr(derive, name) for name in dir(derive) if name.endswith("_HOW")}
    assert len(hows) == 4
    kinds = {name: derived_note(how) for name, how in hows.items()}
    assert sorted(kinds.values()) == [DERIVED_IDENTITY] * 3 + [DERIVED_SUM]
    for name, how in hows.items():
        [fact] = facts_of({"st_debt": {2023: C(5, detail={"derived": how})}})
        assert from_fact(fact).notes == (kinds[name],)
    assert [kinds[n] for n in hows if "DEBT" in n] == [DERIVED_SUM]  # the sum of rows is the debt
    [odd] = facts_of({"st_debt": {2023: C(5, detail={"derived": "difference of two rows"})}})
    with pytest.raises(ValueError, match="unknown derivation"):
        from_fact(odd)  # a new derivation must say what it is, not be printed as a sum


def test_a_derived_figure_carries_no_assumed_zero_and_an_assumed_zero_no_derived_note():
    [fact] = facts_of({"st_debt": {2023: C(5, detail={"derived": SUM})}})
    assert not any(note.startswith(ASSUMED_ZERO) for note in from_fact(fact).notes)
    assert assumed_zero("x", "line@2023").notes == ("assumed_zero:line@2023",)


FILINGS = {"revenue": {2019: 10, 2020: 11, 2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13,
                       2023: 14}}


def test_a_year_with_no_filing_between_years_that_have_one_is_a_missing_filing_not_a_short_history():
    g = Grid(facts_of(FILINGS, years=[2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]  # 2021 is not a year with a report
    gap = g.v("revenue", 2021)
    assert (gap.value, gap.status, gap.reason) == (None, Status.MISSING, "filing_missing")
    out = calc("growth@2022", lambda before, now: now - before, gap, g.v("revenue", 2022))
    assert out.reason == "filing_missing:revenue@2021"
    assert calc("outer", lambda x: x, out).reason == out.reason  # the root cause travels up


def test_a_year_with_no_filing_before_the_first_or_after_the_last_is_still_a_short_history():
    lines = {"revenue": {2019: C(None, reason=NO_FILING_FOR_YEAR), 2020: 11, 2021: 12,
                         2022: C(None, reason=NO_FILING_FOR_YEAR)}}
    g = Grid(facts_of(lines, years=[2019, 2020, 2021, 2022]))
    assert g.years == [2020, 2021]
    assert g.v("revenue", 2019).reason == NO_FILING_FOR_YEAR
    assert g.v("revenue", 2022).reason == NO_FILING_FOR_YEAR
    assert calc("x", lambda a: a, g.v("revenue", 2019)).reason == "insufficient_history:revenue@2019"


def test_the_first_and_last_covered_years_of_a_line_with_no_filing_are_a_short_history():
    nf = C(None, reason=NO_FILING_FOR_YEAR)
    lines = {"revenue": {2019: nf, 2020: nf, 2021: 12, 2022: nf},
             "ebit": {2019: 1, 2020: 2, 2021: 3, 2022: 4}}  # this line covers the edge years
    g = Grid(facts_of(lines, years=[2019, 2020, 2021, 2022]))
    assert g.years == [2019, 2020, 2021, 2022]
    assert g.v("revenue", 2019).reason == NO_FILING_FOR_YEAR  # the first covered year
    assert g.v("revenue", 2020).reason == "filing_missing"  # in the middle
    assert g.v("revenue", 2022).reason == NO_FILING_FOR_YEAR  # the last covered year


def test_a_grid_with_no_covered_year_reads_every_year_as_a_short_history():
    nf = C(None, reason=NO_FILING_FOR_YEAR)
    g = Grid(facts_of({"revenue": {2019: nf, 2020: nf}}, years=[2019, 2020]))
    assert g.years == []
    assert g.v("revenue", 2020).reason == NO_FILING_FOR_YEAR


RESTATED_EVENT = [{"id": "restated_basis", "first_fiscal_year": 2024, "lines": ["ebit", "total_assets"]}]


@pytest.mark.parametrize(("start", "end", "lines", "crossed"), [
    (2023, 2024, ["ebit"], True),
    (2021, 2025, ["revenue", "total_assets"], True),
    (2024, 2025, ["ebit"], False),  # both restated
    (2022, 2023, ["ebit"], False),  # both as published
    (2023, 2024, ["revenue"], False),  # a line that did not change
])
def test_the_restated_basis_is_crossed_only_from_a_published_figure_to_a_restated_one(start, end, lines,
                                                                                       crossed):
    g = grid({"ebit": {2023: 1, 2024: 2}}, events=RESTATED_EVENT)
    assert g.crossed(start, end, lines) == ("restated_basis:2024" if crossed else None)


def test_another_event_marks_and_stops_nothing():
    g = grid({"total_assets": {2023: 1, 2024: 3}},
             events=[{"id": "ifrs16", "first_fiscal_year": 2024, "lines": ["total_assets"]}])
    assert g.crossed(2023, 2024, ["total_assets"]) is None
    mean = g.average("m", 2024, lambda y: g.v("total_assets", y), ["total_assets"])
    assert mean.value == 2 and Flag.BASIS_BREAK in mean.flags


def test_a_mean_across_a_restated_basis_is_a_gap_and_not_a_marked_figure():
    g = grid({"total_assets": {2023: 1, 2024: 3, 2025: 5}}, events=RESTATED_EVENT)

    def mean(y):
        return g.average("m", y, lambda year: g.v("total_assets", year), ["total_assets"])

    assert (mean(2024).value, mean(2024).reason) == (None, "restated_basis:2024")
    assert mean(2025).value == 4
