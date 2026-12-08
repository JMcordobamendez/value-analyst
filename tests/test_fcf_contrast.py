"""The contrast of the cash FCF and the normalised FCF: sums over the years both have, in two windows."""

import json
from datetime import date
from decimal import Decimal

from metric_support import C, facts_of
from test_analysis import company, quote

from valor.analysis import analyse
from valor.calc import Val, calc, missing
from valor.compare import compare
from valor.fx import FxBook
from valor.metrics.contrast import LAST3_MIN, PAIR_MIN, RATIO_HIGH, RATIO_LOW, fcf_contrast
from valor.model import Status
from valor.reasons import name_es

D = Decimal
STORED = [2019, 2020, 2021, 2022, 2023]


def series(name, values):
    return {y: (calc(f"{name}@{y}", lambda v=v: D(v)) if v is not None
                else missing(f"{name}@{y}", "missing_input:net_profit"))
            for y, v in zip(STORED, values, strict=True)}


def contrast(cash, normalised, name="cash_vs_normalised"):
    return fcf_contrast(STORED, [(name, series("c", cash), series("n", normalised))])


def test_the_constants_are_the_ones_of_the_spec():
    assert (PAIR_MIN, LAST3_MIN, RATIO_LOW, RATIO_HIGH) == (3, 2, D("0.80"), D("1.25"))


def test_two_figures_that_agree_are_not_apart_in_either_window():
    out = contrast([100] * 5, [100] * 5)
    assert out["pair"] == "cash_vs_normalised"
    assert out["last5"]["years"] == STORED and out["last3"]["years"] == [2021, 2022, 2023]
    assert D(out["last5"]["cash"]["value"]) == 500 and D(out["last5"]["normalised"]["value"]) == 500
    assert D(out["last5"]["ratio"]["value"]) == 1
    assert (out["last5"]["apart"], out["last3"]["apart"], out["apart"], out["shown"]) == (
        False, False, False, "last5")


def test_a_break_in_the_last_three_years_is_apart_only_in_the_short_window_and_that_one_is_shown():
    out = contrast([130, 120, 100, 70, 60], [100] * 5)  # 480 / 500 = 0,96 and 230 / 300 = 0,7667
    assert D(out["last5"]["ratio"]["value"]) == D("0.96") and out["last5"]["apart"] is False
    assert abs(D(out["last3"]["ratio"]["value"]) - D(230) / D(300)) < D("1e-12")
    assert (out["last3"]["apart"], out["apart"], out["shown"]) == (True, True, "last3")


def test_a_pair_that_is_apart_in_both_windows_shows_the_long_one():
    out = contrast([133] * 5, [100] * 5)
    assert (out["last5"]["apart"], out["last3"]["apart"], out["shown"]) == (True, True, "last5")


def test_the_limits_of_the_band_are_not_apart_and_what_is_beyond_them_is():
    assert contrast([80] * 5, [100] * 5)["apart"] is False  # 0,80 exactly
    assert contrast([125] * 5, [100] * 5)["apart"] is False  # 1,25 exactly
    assert contrast([79] * 5, [100] * 5)["apart"] is True
    assert contrast([126] * 5, [100] * 5)["apart"] is True


def test_a_normalised_sum_that_is_not_positive_is_not_meaningful_and_counts_as_apart():
    out = contrast([100] * 5, [-10] * 5)
    assert out["last5"]["ratio"]["value"] is None
    assert out["last5"]["ratio"]["status"] == "not_meaningful"
    assert out["last5"]["ratio"]["reason"] == "denominator<=0:fcf_normalised"
    assert out["last5"]["apart"] is True and out["apart"] is True


def test_the_sums_are_over_exactly_the_years_in_which_both_figures_have_a_value():
    out = contrast([100, None, 100, 100, 100], [100, 100, None, 100, 100])
    assert out["last5"]["years"] == [2019, 2022, 2023]  # 2020 and 2021 lack one of the two
    assert D(out["last5"]["cash"]["value"]) == 300 and D(out["last5"]["normalised"]["value"]) == 300


def test_the_short_window_needs_two_years_and_is_null_with_fewer():
    out = contrast([100, 100, 100, None, None], [100] * 5)
    assert out["last5"]["years"] == [2019, 2020, 2021]
    assert out["last3"] is None and out["apart"] is False and out["shown"] == "last5"
    assert contrast([100, 100, 100, 100, None], [100] * 5)["last3"]["years"] == [2021, 2022]


def test_a_pair_with_fewer_than_three_years_falls_to_the_next_and_none_gives_no_contrast():
    pairs = [("cash_vs_normalised", series("c", [100, 100, None, None, None]), series("n", [100] * 5)),
             ("simple_vs_total_capex", series("s", [100] * 5), series("t", [200] * 5))]
    out = fcf_contrast(STORED, pairs)
    assert out["pair"] == "simple_vs_total_capex" and D(out["last5"]["ratio"]["value"]) == D("0.5")
    assert fcf_contrast(STORED, pairs[:1]) is None


# ---- beyond the brief ----

def test_the_name_of_the_ratio_is_in_spanish():
    assert name_es("fcf_contrast_ratio") == "Cociente del FCF de caja y el normalizado"


def test_the_key_sets_of_the_block_and_of_each_window_are_exact():
    out = contrast([100] * 5, [100] * 5)
    assert set(out) == {"pair", "last5", "last3", "apart", "shown"}
    for window in (out["last5"], out["last3"]):
        assert set(window) == {"years", "cash", "normalised", "ratio", "apart"}


def test_just_outside_the_band_is_apart():
    assert contrast([799] * 5, [1000] * 5)["apart"] is True  # 0,799
    assert contrast([1251] * 5, [1000] * 5)["apart"] is True  # 1,251
    assert contrast([801] * 5, [1000] * 5)["apart"] is False
    assert contrast([1249] * 5, [1000] * 5)["apart"] is False


def test_a_negative_cash_sum_gives_a_negative_ratio_that_is_apart():
    out = contrast([-100] * 5, [100] * 5)
    assert D(out["last5"]["cash"]["value"]) == -500
    assert D(out["last5"]["ratio"]["value"]) == -1
    assert out["last5"]["apart"] is True and out["shown"] == "last5"


def test_a_normalised_sum_of_exactly_zero_is_not_meaningful_too():
    out = contrast([100] * 5, [0] * 5)
    assert out["last5"]["ratio"]["reason"] == "denominator<=0:fcf_normalised"
    assert out["apart"] is True


def test_a_year_with_only_one_of_the_two_figures_is_in_neither_sum():
    out = contrast([100, 100, 100, 100, 100], [100, 100, 100, 100, None])
    assert out["last5"]["years"] == [2019, 2020, 2021, 2022]
    assert D(out["last5"]["cash"]["value"]) == 400  # the 2023 cash figure is left out
    assert out["last3"]["years"] == [2021, 2022]
    assert D(out["last3"]["cash"]["value"]) == 200 and D(out["last3"]["normalised"]["value"]) == 200


def test_exactly_three_pairs_compare_and_two_fall_to_the_next_pair_or_to_none():
    three = fcf_contrast(STORED, [("cash_vs_normalised", series("c", [None, None, 1, 2, 3]),
                                   series("n", [None, None, 1, 2, 3]))])
    assert three["pair"] == "cash_vs_normalised" and three["last5"]["years"] == [2021, 2022, 2023]
    two = [("cash_vs_normalised", series("c", [None, None, None, 2, 3]), series("n", [1, 1, 1, 2, 3]))]
    assert fcf_contrast(STORED, two) is None
    assert fcf_contrast(STORED, [*two, ("simple_vs_total_capex", series("s", [100] * 5),
                                        series("t", [100] * 5))])["pair"] == "simple_vs_total_capex"


def test_years_before_the_last_five_stored_ones_do_not_count_for_a_pair():
    stored = [2017, 2018, 2019, 2020, 2021, 2022, 2023]
    both = {y: calc(f"x@{y}", lambda: D(1)) for y in (2017, 2018, 2019)}
    assert fcf_contrast(stored, [("cash_vs_normalised", both, dict(both))]) is None  # only 2019 is inside


def test_when_both_pairs_qualify_the_first_is_chosen_and_when_only_the_second_does_it_is():
    first = ("cash_vs_normalised", series("c", [100] * 5), series("n", [100] * 5))
    second = ("simple_vs_total_capex", series("s", [100] * 5), series("t", [200] * 5))
    assert fcf_contrast(STORED, [first, second])["pair"] == "cash_vs_normalised"
    gappy = ("cash_vs_normalised", series("c", [None] * 5), series("n", [100] * 5))
    out = fcf_contrast(STORED, [gappy, second])
    assert out["pair"] == "simple_vs_total_capex" and D(out["last3"]["ratio"]["value"]) == D("0.5")


def test_the_short_window_with_exactly_two_years_is_there_and_with_one_it_is_not():
    two = contrast([100, 100, 100, 100, None], [100, 100, 100, 100, 100])
    assert two["last3"]["years"] == [2021, 2022] and two["last3"]["apart"] is False
    one = contrast([100, 100, 100, None, None], [100, 100, 100, None, 100])
    assert one["last5"]["years"] == [2019, 2020, 2021] and one["last3"] is None


def test_shown_in_the_four_combinations_of_apart():
    neither = contrast([100] * 5, [100] * 5)
    only_long = contrast([0, 0, 100, 100, 100], [100] * 5)  # 300 / 500 and 300 / 300
    only_short = contrast([130, 120, 100, 70, 60], [100] * 5)
    both = contrast([200] * 5, [100] * 5)
    assert [(o["last5"]["apart"], o["last3"]["apart"], o["apart"], o["shown"])
            for o in (neither, only_long, only_short, both)] == [
        (False, False, False, "last5"), (True, False, True, "last5"),
        (False, True, True, "last3"), (True, True, True, "last5")]


def test_a_long_window_that_is_apart_with_no_short_window_shows_the_long_one():
    out = contrast([300, 300, 300, None, None], [100] * 5)
    assert out["last3"] is None and out["apart"] is True and out["shown"] == "last5"


def test_flags_status_and_reasons_of_the_years_reach_the_sums_and_the_ratio():
    cash = series("c", [100] * 5)
    cash[2022] = Val("c@2022", D(100), Status.PDF_SINGLE, flags=frozenset({"estimate"}))
    cash[2023] = Val("c@2023", D(100), Status.OFFICIAL, flags=frozenset({"judgement"}),
                     notes=("a note",))
    out = fcf_contrast(STORED, [("cash_vs_normalised", cash, series("n", [100] * 5))])
    for window in ("last5", "last3"):
        cell = out[window]["cash"]
        assert cell["flags"] == ["estimate", "judgement"] and cell["status"] == "pdf_single"
        assert cell["notes"] == ["a note"]
        assert out[window]["ratio"]["flags"] == ["estimate", "judgement"]
        assert out[window]["ratio"]["status"] == "pdf_single"
        assert "flags" not in out[window]["normalised"]
    # a year left out because one figure is missing does not leak its flag
    cash[2019] = Val("c@2019", None, Status.MISSING, "missing_input:x", frozenset({"estimate"}))
    out = fcf_contrast(STORED, [("cash_vs_normalised", cash, series("n", [100] * 5))])
    assert out["last5"]["years"] == [2020, 2021, 2022, 2023]


def test_a_non_positive_sum_keeps_the_flags_of_its_inputs_on_the_ratio():
    normalised = series("n", [-10] * 5)
    normalised[2023] = Val("n@2023", D(-10), Status.OFFICIAL, flags=frozenset({"estimate"}))
    out = fcf_contrast(STORED, [("cash_vs_normalised", series("c", [100] * 5), normalised)])
    assert out["last5"]["ratio"]["flags"] == ["estimate"]


def test_with_fewer_than_five_stored_years_the_windows_are_what_there_is():
    four = [2020, 2021, 2022, 2023]
    one = {y: calc(f"x@{y}", lambda: D(100)) for y in four}
    out = fcf_contrast(four, [("cash_vs_normalised", one, dict(one))])
    assert out["last5"]["years"] == four and out["last3"]["years"] == [2021, 2022, 2023]
    assert fcf_contrast([2022, 2023], [("cash_vs_normalised", {y: one[y] for y in (2022, 2023)},
                                        {y: one[y] for y in (2022, 2023)})]) is None


YEARS = list(range(2014, 2024))


def run(*, drop=(), years=None, inside_from=None):
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10, "cfo": [200] * 10}
    if inside_from is not None:  # the debt of these years holds the leases
        inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
        lines |= {"lease_current": [5] * 10,
                  "lt_debt": {y: (inside if y >= inside_from else 70) for y in YEARS}}
    facts = facts_of({k: v for k, v in lines.items() if k not in drop}, years=YEARS)
    extra = {} if years is None else {"years": years}
    return analyse(company(), facts, quote(), FxBook({}), today=date(2024, 4, 5), **extra)


def test_on_a_world_written_by_hand_the_block_is_the_sums_of_the_last_five_and_three_years():
    block = run()["fcf_contrast"]  # cash 200 - 30 - 12 = 158 a year; normalised 158, 168, 178, 188, 198
    assert block is not None
    assert block["pair"] == "cash_vs_normalised"
    assert block["last5"]["years"] == [2019, 2020, 2021, 2022, 2023]
    assert D(block["last5"]["cash"]["value"]) == 790 and D(block["last5"]["normalised"]["value"]) == 890
    assert abs(D(block["last5"]["ratio"]["value"]) - D(790) / D(890)) < D("1e-12")
    assert D(block["last3"]["cash"]["value"]) == 474 and D(block["last3"]["normalised"]["value"]) == 564
    assert (block["apart"], block["shown"]) == (False, "last5")


def test_without_a_maintenance_capex_the_pair_is_the_simple_flow_and_the_figure_with_the_whole_capex():
    block = run(drop=("ppe_net",))["fcf_contrast"]  # no maintenance capex: the cash FCF has no figure
    assert block is not None
    assert block["pair"] == "simple_vs_total_capex"
    assert D(block["last5"]["cash"]["value"]) == 790  # 200 - 30 - 12 a year
    assert D(block["last5"]["normalised"]["value"]) == 890  # the whole capex is 30 as well


def test_second_pair_charges_no_principal_in_a_year_whose_debt_holds_the_leases():
    block = run(drop=("ppe_net",), inside_from=2021)["fcf_contrast"]
    assert block["pair"] == "simple_vs_total_capex"
    assert D(block["last5"]["cash"]["value"]) == 2 * 158 + 3 * 170  # 2019-20 with principal, 2021-23 without
    assert D(block["last3"]["cash"]["value"]) == 3 * 170
    assert D(block["last3"]["normalised"]["value"]) == 600


def test_the_years_shown_do_not_trim_the_contrast():
    block = run(years=2)["fcf_contrast"]
    assert block is not None
    assert block["last5"]["years"] == [2019, 2020, 2021, 2022, 2023]


def test_the_block_through_analyse_has_exactly_the_keys_and_is_json_clean():
    block = run()["fcf_contrast"]
    assert set(block) == {"pair", "last5", "last3", "apart", "shown"}
    assert set(block["last5"]) == {"years", "cash", "normalised", "ratio", "apart"}
    json.dumps(block, default=str)


def test_a_world_with_no_cash_flow_has_no_contrast():
    assert run(drop=("cfo",))["fcf_contrast"] is None


def test_compare_does_not_carry_the_contrast():
    from test_compare import TODAY
    from test_compare import entry as compare_entry
    out = compare([compare_entry("AAA", "USD")], [], today=TODAY)
    assert "fcf_contrast" not in json.dumps(out, default=str)
