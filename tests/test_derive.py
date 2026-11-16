from dataclasses import replace
from decimal import Decimal

import pytest
from rawfacts import CHART, MAPPING, run
from rawfacts import flow as rawflow
from rawfacts import inst as rawinst

from valor.calc import DERIVED_IDENTITY, STRENGTH, Grid
from valor.derive import USABLE, derive
from valor.integrity import check_integrity
from valor.model import Fact, Flag, Source, Status

M = Decimal(10**6)


def bs(line, millions, *, end="2023-09-30", year=2023, status=Status.OFFICIAL, flags=(),
       document="A1", reason="not_tagged"):
    """A balance-sheet figure in millions, or a line the filer does not tag (``millions=None``)."""
    if millions is None:
        return Fact("c", line, year, end, Source.SEC_XBRL, Status.MISSING, reason=reason,
                    flags=tuple(f for f in flags if f == Flag.INTERIM))
    return Fact("c", line, year, end, Source.SEC_XBRL, status, value=Decimal(millions) * M,
                unit="USD", currency="USD", document=document, concept=f"us-gaap:{line}",
                flags=tuple(flags))


def get(facts, line, end="2023-09-30", interim=False):
    [found] = [f for f in facts if f.line_item == line and f.period_end == end
               and (Flag.INTERIM in f.flags) == interim]
    return found


def debt_lines(**given):
    names = ("st_debt", "st_borrowings_total", "st_borrowings_other", "commercial_paper",
             "lt_debt_current")
    return [bs(name, given.get(name)) for name in names]


def test_current_debt_is_commercial_paper_plus_the_current_maturities_when_nothing_totals_it():
    out = derive(debt_lines(commercial_paper=8_000, lt_debt_current=12_000))
    debt = get(out, "st_debt")
    assert (debt.status, debt.value, debt.concept) == (Status.OFFICIAL, 20_000 * M, None)
    assert debt.detail["components"] == {"commercial_paper": "8000000000",
                                          "lt_debt_current": "12000000000"}
    assert "sum" in debt.detail["derived"]
    assert (debt.fiscal_year, debt.period_end, debt.unit, debt.currency) == (
        2023, "2023-09-30", "USD", "USD")


def test_a_borrowings_total_already_contains_the_commercial_paper_so_it_is_added_only_once():
    out = derive(debt_lines(st_borrowings_total=2_373, commercial_paper=2_146,
                            st_borrowings_other=227, lt_debt_current=399))
    debt = get(out, "st_debt")
    assert debt.value == (2_373 + 399) * M  # not 2,373 + 2,146 + 227 + 399
    assert set(debt.detail["components"]) == {"st_borrowings_total", "lt_debt_current"}


def test_without_the_total_the_commercial_paper_and_the_other_borrowings_add_up():
    out = derive(debt_lines(commercial_paper=4_209, st_borrowings_other=348, lt_debt_current=1_960))
    assert get(out, "st_debt").value == (4_209 + 348 + 1_960) * M


def test_a_single_tagged_component_is_enough_and_the_record_says_which():
    debt = get(derive(debt_lines(lt_debt_current=1_960)), "st_debt")
    assert debt.value == 1_960 * M and list(debt.detail["components"]) == ["lt_debt_current"]


def test_a_derived_figure_that_inherits_the_n_flag_brings_the_evidence_valor_gaps_reads():
    """`valor gaps` lists every figure with the N flag and reads `detail.latest_presentation` and
    `detail.filed` without a default: a derived figure with the flag and no evidence broke it."""
    moved = replace(bs("commercial_paper", 8_000, flags=(Flag.NOT_IN_LATEST_PRESENTATION,)),
                    detail={"latest_presentation": "A2", "filed": "2024-11-01"})
    lines = [f for f in debt_lines(lt_debt_current=12_000) if f.line_item != "commercial_paper"]
    debt = get(derive([*lines, moved]), "st_debt")
    assert Flag.NOT_IN_LATEST_PRESENTATION in debt.flags
    assert (debt.detail["latest_presentation"], debt.detail["filed"]) == ("A2", "2024-11-01")
    plain = get(derive(debt_lines(lt_debt_current=1_960)), "st_debt")
    assert "latest_presentation" not in plain.detail and "filed" not in plain.detail


def test_a_total_the_filer_tags_is_never_replaced():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[0] = bs("st_debt", 5_000)
    debt = get(derive(lines), "st_debt")
    assert debt.value == 5_000 * M and "derived" not in debt.detail


def test_with_nothing_to_derive_from_the_line_stays_missing_not_tagged():
    debt = get(derive(debt_lines()), "st_debt")
    assert (debt.status, debt.value, debt.reason) == (Status.MISSING, None, "not_tagged")


def test_a_line_left_unmapped_by_a_removed_override_is_not_a_gap_to_fill():
    lines = debt_lines(commercial_paper=8_000)
    lines[0] = bs("st_debt", None, reason="no_mapping")
    assert get(derive(lines), "st_debt").reason == "no_mapping"


def test_the_derived_figure_inherits_the_weakest_status_and_the_flags_of_its_components():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[3] = bs("commercial_paper", 8_000, status=Status.OFFICIAL_INCONSISTENT)
    lines[4] = bs("lt_debt_current", 12_000, flags=(Flag.JUDGEMENT,))
    debt = get(derive(lines), "st_debt")
    assert debt.status == Status.OFFICIAL_INCONSISTENT and debt.flags == (Flag.JUDGEMENT,)


def test_a_component_in_conflict_is_never_counted_as_zero_the_sum_is_refused_instead():
    lines = debt_lines(lt_debt_current=12_000)
    lines[3] = Fact("c", "commercial_paper", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    debt = get(derive(lines), "st_debt")
    assert (debt.status, debt.value) == (Status.MISSING, None)
    assert debt.reason == "component_unusable:commercial_paper"


def liabilities_lines(**given):
    names = ("total_liabilities", "total_liabilities_and_equity", "total_equity", "equity_attrib",
             "minorities_bs", "temporary_equity")
    return [bs(name, given.get(name)) for name in names]


def test_total_liabilities_is_total_liabilities_and_equity_minus_total_equity():
    out = derive(liabilities_lines(total_liabilities_and_equity=104_816, total_equity=34_275))
    total = get(out, "total_liabilities")
    assert total.value == 70_541 * M and total.status == Status.OFFICIAL
    assert "identity" in total.detail["derived"]


def test_without_a_total_equity_line_the_attributable_equity_stands_in_when_there_are_no_minorities():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90))
    assert get(out, "total_liabilities").value == 10 * M


def test_with_minorities_tagged_they_are_part_of_the_equity_that_is_subtracted():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90,
                                   minorities_bs=4))
    assert get(out, "total_liabilities").value == 6 * M


def test_temporary_equity_is_not_a_liability_so_it_is_subtracted_with_the_equity():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, total_equity=30,
                                   temporary_equity=5))
    total = get(out, "total_liabilities")
    assert total.value == 65 * M
    assert total.detail["components"]["temporary_equity"] == "5000000"


def test_temporary_equity_is_subtracted_beside_the_minorities_when_the_total_equity_is_missing():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90,
                                   minorities_bs=4, temporary_equity=3))
    assert get(out, "total_liabilities").value == 3 * M


def test_an_untagged_temporary_equity_is_simply_not_part_of_the_sum():
    out = derive(liabilities_lines(total_liabilities_and_equity=100, total_equity=30))
    total = get(out, "total_liabilities")
    assert total.value == 70 * M and "temporary_equity" not in total.detail["components"]


def test_a_temporary_equity_in_conflict_refuses_the_derived_total():
    lines = liabilities_lines(total_liabilities_and_equity=100, total_equity=30)
    lines[5] = Fact("c", "temporary_equity", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    assert get(derive(lines), "total_liabilities").status == Status.MISSING


def test_total_liabilities_is_left_alone_when_tagged_or_when_an_input_is_missing():
    tagged = derive(liabilities_lines(total_liabilities=70, total_liabilities_and_equity=100,
                                      total_equity=30))
    assert get(tagged, "total_liabilities").value == 70 * M
    assert "derived" not in get(tagged, "total_liabilities").detail
    no_equity = derive(liabilities_lines(total_liabilities_and_equity=100))
    assert get(no_equity, "total_liabilities").status == Status.MISSING
    no_total = derive(liabilities_lines(total_equity=30))
    assert get(no_total, "total_liabilities").status == Status.MISSING


def test_interim_balances_are_derived_on_their_own_and_stay_flagged_interim():
    annual = [*debt_lines(commercial_paper=8_000), *liabilities_lines(
        total_liabilities_and_equity=100, total_equity=30)]
    interim_end = "2024-03-30"
    interim = [bs("commercial_paper", 9_000, end=interim_end, flags=(Flag.INTERIM,)),
               bs("lt_debt_current", 1_000, end=interim_end, flags=(Flag.INTERIM,)),
               bs("total_liabilities_and_equity", 120, end=interim_end, flags=(Flag.INTERIM,)),
               bs("total_equity", 35, end=interim_end, flags=(Flag.INTERIM,))]
    out = derive([*annual, *interim])
    assert get(out, "st_debt").value == 8_000 * M
    assert get(out, "total_liabilities").value == 70 * M
    quarter_debt = get(out, "st_debt", end=interim_end, interim=True)
    assert quarter_debt.value == 10_000 * M and Flag.INTERIM in quarter_debt.flags
    assert get(out, "total_liabilities", end=interim_end, interim=True).value == 85 * M
    assert len(out) == len(annual) + len(interim) + 2  # one added per derived interim line


def flow(line, millions, *, start="2022-10-01", end="2023-09-30", year=2023,
         status=Status.OFFICIAL, flags=(), reason="not_tagged"):
    """An income-statement figure in millions over a period, or a line the filer does not tag."""
    if millions is None:
        return Fact("c", line, year, end, Source.SEC_XBRL, Status.MISSING, period_start=start,
                    reason=reason, flags=tuple(f for f in flags if f == Flag.INTERIM))
    return Fact("c", line, year, end, Source.SEC_XBRL, status, period_start=start,
                value=Decimal(millions) * M, unit="USD", currency="USD", document="A1",
                concept=f"us-gaap:{line}", flags=tuple(flags))


def profit_lines(**given):
    return [flow(name, given.get(name)) for name in ("net_profit", "net_profit_attrib",
                                                      "minorities_pl")]


def test_net_profit_is_the_attributable_profit_plus_the_minorities_share_when_no_total_is_tagged():
    out = derive(profit_lines(net_profit_attrib=8_000, minorities_pl=500))
    profit = get(out, "net_profit")
    assert (profit.status, profit.value, profit.concept) == (Status.OFFICIAL, 8_500 * M, None)
    assert profit.period_start == "2022-10-01" and profit.period_end == "2023-09-30"
    assert profit.detail["components"] == {"net_profit_attrib": "8000000000",
                                           "minorities_pl": "500000000"}
    assert "identity" in profit.detail["derived"]


def test_a_loss_of_the_minorities_is_subtracted():
    out = derive(profit_lines(net_profit_attrib=8_000, minorities_pl=-300))
    assert get(out, "net_profit").value == 7_700 * M


def test_a_net_profit_the_filer_tags_is_never_replaced():
    out = derive(profit_lines(net_profit=9_000, net_profit_attrib=8_000, minorities_pl=500))
    profit = get(out, "net_profit")
    assert profit.value == 9_000 * M and "derived" not in profit.detail


def test_net_profit_is_not_derived_without_both_parts():
    for given in ({"net_profit_attrib": 8_000}, {"minorities_pl": 500}, {}):
        profit = get(derive(profit_lines(**given)), "net_profit")
        assert (profit.status, profit.value, profit.reason) == (Status.MISSING, None, "not_tagged")


def test_a_part_in_conflict_refuses_the_derived_net_profit_instead_of_ignoring_it():
    lines = profit_lines(net_profit_attrib=8_000)
    lines[2] = Fact("c", "minorities_pl", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2022-10-01", reason="conflict:concepts")
    profit = get(derive(lines), "net_profit")
    assert (profit.status, profit.value) == (Status.MISSING, None)
    assert profit.reason == "component_unusable:minorities_pl"


def test_a_quarter_and_the_year_that_ends_on_the_same_day_are_derived_apart():
    year = profit_lines(net_profit_attrib=8_000, minorities_pl=500)
    quarter = [flow("net_profit_attrib", 2_000, start="2023-07-02", flags=(Flag.INTERIM,)),
               flow("minorities_pl", 100, start="2023-07-02", flags=(Flag.INTERIM,))]
    out = derive([*year, *quarter])
    assert get(out, "net_profit").value == 8_500 * M
    [q3] = [f for f in out if f.line_item == "net_profit" and Flag.INTERIM in f.flags]
    assert q3.value == 2_100 * M and q3.period_start == "2023-07-02"


def test_a_total_equity_in_conflict_refuses_the_liabilities_instead_of_assuming_no_minorities():
    for broken in (Fact("c", "total_equity", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                        reason="conflict:concepts"),
                   Fact("c", "total_equity", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING,
                        reason="no_mapping")):
        lines = liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90)
        lines[2] = broken
        total = get(derive(lines), "total_liabilities")
        assert (total.status, total.value) == (Status.MISSING, None)
        assert total.reason == "component_unusable:total_equity"


def test_a_minorities_line_in_conflict_refuses_the_liabilities_when_there_is_no_total_equity():
    lines = liabilities_lines(total_liabilities_and_equity=100, equity_attrib=90)
    lines[4] = Fact("c", "minorities_bs", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    reason="conflict:concepts")
    total = get(derive(lines), "total_liabilities")
    assert (total.status, total.value) == (Status.MISSING, None)
    assert total.reason == "component_unusable:minorities_bs"


def test_a_temporary_equity_in_conflict_says_why_it_refuses():
    lines = liabilities_lines(total_liabilities_and_equity=100, total_equity=30)
    lines[5] = Fact("c", "temporary_equity", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    assert get(derive(lines), "total_liabilities").reason == "component_unusable:temporary_equity"


def test_a_negative_derived_total_liabilities_is_contradictory_so_it_gets_no_value():
    total = get(derive(liabilities_lines(total_liabilities_and_equity=100, total_equity=130)),
                "total_liabilities")
    assert (total.status, total.value) == (Status.MISSING, None)
    assert total.reason == "contradiction:negative_total_liabilities"


def test_a_borrowings_total_in_conflict_refuses_the_debt_instead_of_adding_the_rest():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[1] = Fact("c", "st_borrowings_total", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    debt = get(derive(lines), "st_debt")
    assert (debt.status, debt.value) == (Status.MISSING, None)
    assert debt.reason == "component_unusable:st_borrowings_total"


def test_a_borrowings_total_below_its_own_commercial_paper_is_contradictory():
    debt = get(derive(debt_lines(st_borrowings_total=30, commercial_paper=50,
                                 lt_debt_current=10)), "st_debt")
    assert (debt.status, debt.value) == (Status.MISSING, None)
    assert debt.reason == "contradiction:st_borrowings_total_below_commercial_paper"


def test_a_component_tagged_in_other_periods_but_absent_here_makes_the_sum_a_judgement():
    prior = debt_lines(commercial_paper=8_000, lt_debt_current=1_000)
    prior = [replace(f, period_end="2022-09-30", fiscal_year=2022) for f in prior]
    now = debt_lines(lt_debt_current=500)
    debt = get(derive([*prior, *now]), "st_debt")
    assert debt.value == 500 * M and Flag.JUDGEMENT in debt.flags
    assert debt.detail["absent"] == ["short_term_borrowings"]  # the family, not each member


def test_a_component_the_filer_never_tags_counts_as_zero_without_a_judgement():
    debt = get(derive(debt_lines(lt_debt_current=500)), "st_debt")
    assert debt.value == 500 * M and Flag.JUDGEMENT not in debt.flags
    assert "absent" not in debt.detail


def test_a_component_tagged_only_in_the_interim_data_still_counts_as_tagged():
    quarter = bs("commercial_paper", 9_000, end="2024-03-30", flags=(Flag.INTERIM,))
    debt = get(derive([*debt_lines(lt_debt_current=500), quarter]), "st_debt")
    assert Flag.JUDGEMENT in debt.flags and debt.detail["absent"] == ["short_term_borrowings"]


def test_the_tagging_habit_of_the_other_list_is_given_to_derive_apart():
    annual = [bs("st_borrowings_other", 348, end="2023-12-31", year=2023),
              bs("commercial_paper", 4_209, end="2023-12-31", year=2023)]
    quarter = [bs("commercial_paper", 250, end="2024-03-30", flags=(Flag.INTERIM,)),
               bs("lt_debt_current", 4_493, end="2024-03-30", flags=(Flag.INTERIM,))]
    alone = get(derive(quarter), "st_debt", end="2024-03-30", interim=True)
    assert "absent" not in alone.detail
    told = get(derive(quarter, elsewhere=annual), "st_debt", end="2024-03-30", interim=True)
    assert told.detail["absent"] == ["st_borrowings_other"] and Flag.JUDGEMENT in told.flags


def test_a_filer_moving_from_the_borrowings_total_to_its_parts_is_not_missing_anything():
    before = [replace(f, period_end="2022-09-30", fiscal_year=2022)
              for f in debt_lines(st_borrowings_total=3_000, lt_debt_current=500)]
    now = debt_lines(commercial_paper=2_000, st_borrowings_other=100, lt_debt_current=500)
    debt = get(derive([*before, *now]), "st_debt")
    assert debt.value == 2_600 * M and Flag.JUDGEMENT not in debt.flags
    assert "absent" not in debt.detail
    old = get(derive([*before, *now]), "st_debt", end="2022-09-30")  # the total-only period
    assert old.value == 3_500 * M and Flag.JUDGEMENT not in old.flags
    assert "absent" not in old.detail


def test_the_other_borrowings_alone_tagged_before_are_the_family_missing_now():
    before = [replace(f, period_end="2022-09-30", fiscal_year=2022)
              for f in debt_lines(st_borrowings_other=100)]
    debt = get(derive([*before, *debt_lines(lt_debt_current=500)]), "st_debt")
    assert Flag.JUDGEMENT in debt.flags and debt.detail["absent"] == ["short_term_borrowings"]


def test_a_borrowings_total_tagged_before_and_nothing_of_the_family_now_is_a_judgement():
    before = [replace(f, period_end="2022-09-30", fiscal_year=2022)
              for f in debt_lines(st_borrowings_total=3_000)]
    debt = get(derive([*before, *debt_lines(lt_debt_current=500)]), "st_debt")
    assert debt.value == 500 * M and Flag.JUDGEMENT in debt.flags
    assert debt.detail["absent"] == ["short_term_borrowings"]


def test_a_conflicting_component_in_another_period_still_counts_as_tagged():
    before = [replace(f, period_end="2022-09-30", fiscal_year=2022) for f in debt_lines()]
    before[3] = Fact("c", "commercial_paper", 2022, "2022-09-30", Source.SEC_XBRL, Status.CONFLICT,
                     reason="conflict:concepts")
    debt = get(derive([*before, *debt_lines(lt_debt_current=500)]), "st_debt")
    assert Flag.JUDGEMENT in debt.flags


def test_an_unusable_total_liabilities_and_equity_refuses_the_liabilities_with_its_reason():
    lines = liabilities_lines(total_equity=30)
    lines[1] = Fact("c", "total_liabilities_and_equity", 2023, "2023-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    total = get(derive(lines), "total_liabilities")
    assert (total.status, total.reason) == (
        Status.MISSING, "component_unusable:total_liabilities_and_equity")


def test_an_unusable_attributable_equity_refuses_the_liabilities_with_its_reason():
    lines = liabilities_lines(total_liabilities_and_equity=100)
    lines[3] = Fact("c", "equity_attrib", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    reason="conflict:concepts")
    total = get(derive(lines), "total_liabilities")
    assert (total.status, total.reason) == (Status.MISSING, "component_unusable:equity_attrib")


def test_a_derived_figure_of_a_statement_that_fails_an_identity_carries_which_ones():
    lines = debt_lines(commercial_paper=8_000, lt_debt_current=12_000)
    lines[3] = replace(lines[3], status=Status.OFFICIAL_INCONSISTENT,
                       detail={"failed_identities": ["bs_balance"]})
    lines[4] = replace(lines[4], status=Status.OFFICIAL_INCONSISTENT,
                       detail={"failed_identities": ["bs_balance"]})
    debt = get(derive(lines), "st_debt")
    assert debt.status == Status.OFFICIAL_INCONSISTENT
    assert debt.detail["failed_identities"] == ["bs_balance"]


def test_a_year_before_the_first_filing_is_not_a_tag_so_it_does_not_make_a_judgement():
    early = [replace(f, period_end="2019-09-30", fiscal_year=2019, reason="no_filing_for_year")
             for f in debt_lines()]
    debt = get(derive([*early, *debt_lines(lt_debt_current=500)]), "st_debt")
    assert debt.value == 500 * M and Flag.JUDGEMENT not in debt.flags


def gross_lines(**given):
    return [flow(name, given.get(name)) for name in ("gross_profit", "revenue", "cost_of_sales")]


def test_gross_profit_is_revenue_less_cost_of_sales_when_the_filer_tags_no_gross_profit():
    gross = get(derive(gross_lines(revenue=567_762, cost_of_sales=429_000)), "gross_profit")
    assert (gross.status, gross.value, gross.concept) == (Status.OFFICIAL, 138_762 * M, None)
    assert gross.detail["components"] == {"revenue": "567762000000", "cost_of_sales": "429000000000"}
    assert "gross profit = revenue - cost of sales" in gross.detail["derived"]
    assert (gross.period_start, gross.period_end) == ("2022-10-01", "2023-09-30")


def test_a_gross_profit_the_filer_tags_is_never_replaced_or_derived_without_both_parts():
    tagged = get(derive(gross_lines(gross_profit=9_000, revenue=567_762, cost_of_sales=429_000)),
                 "gross_profit")
    assert tagged.value == 9_000 * M and "derived" not in tagged.detail
    for given in ({"revenue": 100}, {"cost_of_sales": 60}, {}):
        gross = get(derive(gross_lines(**given)), "gross_profit")
        assert (gross.status, gross.value, gross.reason) == (Status.MISSING, None, "not_tagged")


def test_a_part_in_conflict_refuses_the_derived_gross_profit():
    lines = gross_lines(revenue=100)
    lines[2] = Fact("c", "cost_of_sales", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2022-10-01", reason="conflict:concepts")
    gross = get(derive(lines), "gross_profit")
    assert (gross.status, gross.value) == (Status.MISSING, None)
    assert gross.reason == "component_unusable:cost_of_sales"


def test_a_derived_flow_replaces_the_untagged_gap_instead_of_sitting_beside_it():
    # the real gap carries no start date (nothing was read), the derived figure has its period
    gap = flow("gross_profit", None, start=None)
    out = derive([gap, flow("revenue", 100), flow("cost_of_sales", 60)])
    rows = [f for f in out if f.line_item == "gross_profit"]
    assert len(rows) == 1 and rows[0].value == 40 * M
    # an untouched gap stays: nothing to derive from, nothing replaced
    alone = [f for f in derive([gap, flow("revenue", 100)]) if f.line_item == "gross_profit"]
    assert len(alone) == 1 and alone[0].reason == "not_tagged"


def test_a_derived_interim_flow_keeps_the_months_of_its_period_which_valor_latest_reads():
    def quarter(line, millions):
        fact = flow(line, millions, start="2023-07-01", end="2023-09-30", flags=(Flag.INTERIM,))
        return replace(fact, detail={"months": 3})

    out = derive([quarter("gross_profit", None), quarter("revenue", 300), quarter("cost_of_sales", 200)])
    [gross] = [f for f in out if f.line_item == "gross_profit"]
    assert gross.value == 100 * M and Flag.INTERIM in gross.flags
    assert gross.detail["months"] == 3 and gross.detail["derived"]
    # the same for the net profit derived from its two shares
    parts = [quarter("net_profit_attrib", 90), quarter("minorities_pl", 10), quarter("net_profit", None)]
    [profit] = [f for f in derive(parts) if f.line_item == "net_profit"]
    assert profit.value == 100 * M and profit.detail["months"] == 3
    # an annual figure has no months and gets none
    [annual] = [f for f in derive(gross_lines(revenue=300, cost_of_sales=200))
                if f.line_item == "gross_profit"]
    assert "months" not in annual.detail


def test_a_tagged_figure_of_another_period_with_the_same_end_survives_a_derived_gap_replacement():
    # a quarter with no gross profit tagged (revenue 300, cost 200) next to a six-month figure the
    # filer does tag (500), both closing the same day: only the untagged gap is replaced
    quarter = dict(start="2023-07-01", end="2023-09-30", flags=(Flag.INTERIM,))
    half = flow("gross_profit", 500, start="2023-04-01", end="2023-09-30", flags=(Flag.INTERIM,))
    out = derive([half, flow("gross_profit", None, **quarter),
                  flow("revenue", 300, **quarter), flow("cost_of_sales", 200, **quarter)])
    values = sorted(f.value for f in out if f.line_item == "gross_profit")
    assert values == [100 * M, 500 * M]


def test_a_derived_interim_flow_keeps_a_six_month_length_not_a_quarter():
    half = dict(start="2023-04-01", end="2023-09-30", flags=(Flag.INTERIM,))

    def six(line, millions):
        return replace(flow(line, millions, **half), detail={"months": 6})

    [gross] = [f for f in derive([six("gross_profit", None), six("revenue", 500), six("cost_of_sales", 300)])
               if f.line_item == "gross_profit"]
    assert gross.value == 200 * M and gross.detail["months"] == 6


def test_a_refused_derivation_of_an_interim_flow_still_carries_its_months():
    quarter = dict(start="2023-07-01", end="2023-09-30", flags=(Flag.INTERIM,))

    def part(line, millions):
        return replace(flow(line, millions, **quarter), detail={"months": 3})

    conflict = replace(part("cost_of_sales", None), status=Status.CONFLICT, reason="conflict:concepts")
    out = derive([part("gross_profit", None), part("revenue", 300), conflict])
    [gross] = [f for f in out if f.line_item == "gross_profit"]
    assert (gross.status, gross.reason) == (Status.MISSING, "component_unusable:cost_of_sales")
    assert gross.detail == {"months": 3}
    six = dict(start="2023-04-01", end="2023-09-30", flags=(Flag.INTERIM,))
    # only the length travels: whatever else the template carried (a gate, other values) stays behind
    template = replace(flow("revenue", 1, **six),
                       detail={"months": 6, "gate_unchecked": ["x"], "shadowed": [{"why": "y"}]})
    refused = _refused_for_test(template)
    assert refused.detail == {"months": 6}
    plain = _refused_for_test(flow("revenue", 1))  # an annual flow has no months to copy
    assert plain.detail == {}


def _refused_for_test(template):
    from valor.derive import _refused

    return _refused("gross_profit", template, "component_unusable:x")


PERIOD = {"months": 6, "cumulative": True, "form": "10-Q", "filing_fp": "Q2",
          "filed": "2026-08-28"}


def six_months(line, millions, **kw):
    """A figure of a 10-Q for the six months to 31 July, with the period card the store gives it."""
    return replace(flow(line, millions, start="2026-02-01", end="2026-07-31", year=2027,
                        flags=(Flag.INTERIM,), **kw), detail=dict(PERIOD))


def test_a_figure_derived_for_an_interim_period_keeps_the_period_card_of_its_parts():
    rows = [six_months("gross_profit", None), six_months("revenue", 361_784),
            six_months("cost_of_sales", 271_862)]
    gross = get(derive(rows), "gross_profit", end="2026-07-31", interim=True)
    assert gross.value == 89_922 * M and gross.flags == (Flag.INTERIM,)
    assert {key: gross.detail.get(key) for key in PERIOD} == PERIOD  # `latest` picks the period by it
    assert gross.detail["derived"].startswith("accounting identity")
    # an annual derivation has no card to carry, even if its parts say when they were filed
    filed = {"form": "10-K", "filed": "2023-11-01"}
    parts = [replace(f, detail=dict(filed)) for f in gross_lines(revenue=100, cost_of_sales=60)]
    annual = get(derive(parts), "gross_profit")
    assert "months" not in annual.detail and "form" not in annual.detail
    assert "filed" not in annual.detail


def test_a_refused_interim_figure_keeps_the_period_card_too():
    conflict = Fact("c", "cost_of_sales", 2027, "2026-07-31", Source.SEC_XBRL, Status.CONFLICT,
                    period_start="2026-02-01", reason="conflict:concepts", flags=(Flag.INTERIM,),
                    detail=dict(PERIOD))
    rows = [six_months("gross_profit", None), six_months("revenue", 361_784), conflict]
    gross = get(derive(rows), "gross_profit", end="2026-07-31", interim=True)
    assert (gross.status, gross.value) == (Status.MISSING, None)
    assert gross.reason == "component_unusable:cost_of_sales"
    assert {key: gross.detail.get(key) for key in PERIOD} == PERIOD


def test_a_derived_figure_records_the_concept_each_component_was_read_from():
    debt = get(derive(debt_lines(commercial_paper=8_000, lt_debt_current=12_000)), "st_debt")
    assert debt.detail["component_concepts"] == {"commercial_paper": "us-gaap:commercial_paper",
                                                 "lt_debt_current": "us-gaap:lt_debt_current"}
    assert list(debt.detail["component_concepts"]) == list(debt.detail["components"])


def test_a_year_before_the_first_filing_does_not_keep_its_gap_beside_the_derived_figure():
    # the later 10-K's comparatives give 2017 a revenue and a cost of sales, so gross profit is
    # derived; the placeholder normalise made for the same year (no start date) must not stay
    start, end = "2017-01-01", "2017-12-31"
    gap = Fact("c", "gross_profit", 2017, end, Source.SEC_XBRL, Status.MISSING,
               reason="no_filing_for_year")
    lines = [gap, flow("revenue", 6_000, start=start, end=end, year=2017),
             flow("cost_of_sales", 2_600, start=start, end=end, year=2017)]
    out = derive(lines)
    assert [f.period_start for f in out if f.line_item == "gross_profit"] == [start]
    assert get(out, "gross_profit", end=end).value == 3_400 * M
    Grid(out)  # the pair used to make the grid refuse the company


def test_the_gap_of_another_year_stays_when_a_neighbour_year_is_derived():
    start, end = "2017-01-01", "2017-12-31"
    other = Fact("c", "gross_profit", 2016, "2016-12-31", Source.SEC_XBRL, Status.MISSING,
                 reason="no_filing_for_year")
    lines = [other, flow("revenue", 6_000, start=start, end=end, year=2017),
             flow("cost_of_sales", 2_600, start=start, end=end, year=2017)]
    assert get(derive(lines), "gross_profit", end="2016-12-31").reason == "no_filing_for_year"


def _gap_beside_components(gap):
    start, end = "2017-01-01", "2017-12-31"
    return [gap, flow("revenue", 6_000, start=start, end=end, year=2017),
            flow("cost_of_sales", 2_600, start=start, end=end, year=2017)]


def test_a_gap_the_engine_never_fills_stays_alone_with_no_figure_derived_beside_it():
    gaps = [Fact("c", "gross_profit", 2017, "2017-12-31", Source.SEC_XBRL, Status.MISSING,
                 reason="no_mapping"),
            Fact("c", "gross_profit", 2017, "2017-12-31", Source.SEC_XBRL, Status.CONFLICT,
                 reason="conflict:concepts")]
    for gap in gaps:
        out = derive(_gap_beside_components(gap))
        [kept] = [f for f in out if f.line_item == "gross_profit"]
        assert (kept.status, kept.reason, kept.period_start) == (gap.status, gap.reason, None)
        Grid(out)


def test_a_ten_k_with_only_comparatives_for_the_early_years_still_makes_a_grid():
    raw = []
    for year, revenue, cost in ((2019, 100, 60), (2018, 90, 50), (2017, 80, 45)):
        for concept, value in (("Revenues", revenue), ("CostOfRevenue", cost)):
            raw.append(rawflow(concept, year, value, accn="A2019", fy=2019, filed="2019-11-01"))
    for year, assets in ((2019, 500), (2018, 450)):
        raw.append(rawinst("Assets", year, assets, accn="A2019", fy=2019, filed="2019-11-01"))
    result = run(raw, years=5)
    facts, _ = check_integrity(result.facts, CHART, MAPPING, raw, frozenset())
    grid = Grid(derive(facts, elsewhere=result.interim))
    assert [grid.v("gross_profit", y).value for y in (2017, 2018, 2019)] == [
        Decimal(35), Decimal(40), Decimal(40)]


def pdf(fact, status=Status.PDF_CHECKED):
    """The same figure as read from a PDF, with the status the reconciliation gave it."""
    if fact.status == Status.MISSING:  # a line the PDF never gave keeps its placeholder status
        return replace(fact, source=Source.PDF)
    return replace(fact, source=Source.PDF, status=status)


def pdf_gross(revenue_status=Status.PDF_CHECKED, cost_status=Status.PDF_CHECKED, **kept):
    return [pdf(flow("gross_profit", None)),
            pdf(flow("revenue", 300, **kept), revenue_status),
            pdf(flow("cost_of_sales", 200, **kept), cost_status)]


def test_gross_profit_derived_from_two_pdf_checked_inputs_is_pdf_checked():
    gross = get(derive(pdf_gross()), "gross_profit")
    assert (gross.status, gross.source, gross.value) == (Status.PDF_CHECKED, Source.PDF, 100 * M)
    assert "gross profit = revenue - cost of sales" in gross.detail["derived"]
    assert gross.detail["components"] == {"revenue": "300000000", "cost_of_sales": "200000000"}


def test_a_line_derived_with_one_pdf_checked_partial_input_is_partial():
    gross = get(derive(pdf_gross(cost_status=Status.PDF_CHECKED_PARTIAL)), "gross_profit")
    assert (gross.status, gross.value) == (Status.PDF_CHECKED_PARTIAL, 100 * M)


def test_a_line_derived_with_one_pdf_single_input_is_single():
    gross = get(derive(pdf_gross(revenue_status=Status.PDF_SINGLE)), "gross_profit")
    assert (gross.status, gross.value) == (Status.PDF_SINGLE, 100 * M)


@pytest.mark.parametrize("revenue, cost", [(Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE),
                                            (Status.PDF_SINGLE, Status.PDF_CHECKED_PARTIAL)])
def test_the_weakest_status_wins_whatever_the_order_of_the_inputs(revenue, cost):
    gross = get(derive(pdf_gross(revenue_status=revenue, cost_status=cost)), "gross_profit")
    assert gross.status == Status.PDF_SINGLE


def test_the_weakest_status_counts_every_input_not_only_the_first_two():
    lines = [pdf(f) for f in liabilities_lines(total_liabilities_and_equity=100, total_equity=40,
                                               temporary_equity=10)]
    lines[-1] = replace(lines[-1], status=Status.PDF_SINGLE)  # the third part of the sum
    liabilities = get(derive(lines), "total_liabilities")
    assert (liabilities.value, liabilities.status) == (50 * M, Status.PDF_SINGLE)


def test_every_usable_status_has_a_place_in_the_strength_order_weakest_reads():
    assert set(USABLE) <= set(STRENGTH)


def test_a_derived_pdf_figure_keeps_the_carve_out_interim_and_judgement_flags():
    lines = [replace(f, flags=(Flag.INTERIM,)) for f in pdf_gross()]  # one period: all interim
    lines[1] = replace(lines[1], flags=(Flag.CARVE_OUT, Flag.INTERIM))
    lines[2] = replace(lines[2], flags=(Flag.JUDGEMENT, Flag.INTERIM))
    gross = get(derive(lines), "gross_profit", interim=True)
    assert set(gross.flags) == {Flag.CARVE_OUT, Flag.INTERIM, Flag.JUDGEMENT}


def test_a_derived_pdf_interim_flow_keeps_its_months_filed_and_form():
    quarter = dict(start="2023-07-01", end="2023-09-30", flags=(Flag.INTERIM,))

    def part(line, millions, status=Status.PDF_CHECKED):
        fact = flow(line, millions, **quarter)
        return pdf(replace(fact, detail={"months": 3, "form": "10-Q", "filed": "2023-11-01"}),
                   status)

    out = derive([part("gross_profit", None), part("revenue", 300), part("cost_of_sales", 200)])
    [gross] = [f for f in out if f.line_item == "gross_profit"]
    assert gross.value == 100 * M and gross.status == Status.PDF_CHECKED
    assert (gross.detail["months"], gross.detail["form"], gross.detail["filed"]) == (
        3, "10-Q", "2023-11-01")


def test_a_quarantined_pdf_input_refuses_the_derivation_instead_of_counting_as_zero():
    lines = pdf_gross()
    lines[2] = replace(lines[2], status=Status.UNVERIFIED, value=None, reason="unverified")
    gross = get(derive(lines), "gross_profit")
    assert (gross.status, gross.value) == (Status.MISSING, None)
    assert gross.reason == "component_unusable:cost_of_sales"


def test_a_quarantined_pdf_line_is_never_filled_by_a_derivation():
    lines = pdf_gross()
    lines[0] = replace(lines[0], status=Status.UNVERIFIED, value=None, reason="unverified")
    [kept] = [f for f in derive(lines) if f.line_item == "gross_profit"]
    assert (kept.status, kept.value, kept.reason) == (Status.UNVERIFIED, None, "unverified")


def test_a_pdf_line_never_read_is_derived_and_leaves_one_row_for_the_period():
    gap = pdf(flow("gross_profit", None, start=None))
    out = derive([gap, *pdf_gross()[1:]])
    rows = [f for f in out if f.line_item == "gross_profit"]
    assert len(rows) == 1 and rows[0].value == 100 * M and rows[0].status == Status.PDF_CHECKED
    Grid(out)


def test_a_derived_pdf_figure_reads_in_calc_with_its_pdf_status_and_the_derived_note():
    out = derive(pdf_gross(cost_status=Status.PDF_CHECKED_PARTIAL))
    seen = Grid(out).v("gross_profit", 2023)
    assert seen.status == Status.PDF_CHECKED_PARTIAL
    assert seen.notes == (DERIVED_IDENTITY,)


def test_the_derived_status_of_official_facts_is_unchanged():
    plain = get(derive(gross_lines(revenue=300, cost_of_sales=200)), "gross_profit")
    assert plain.status == Status.OFFICIAL
    lines = gross_lines(revenue=300, cost_of_sales=200)
    lines[1] = flow("revenue", 300, status=Status.OFFICIAL_INCONSISTENT)
    assert get(derive(lines), "gross_profit").status == Status.OFFICIAL_INCONSISTENT
