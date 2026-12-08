"""The yields of the normalised FCF of the last year, their ranges and their own-cash twins."""

from datetime import date
from decimal import Decimal

from metric_support import facts_of
from test_analysis import company, quote

from valor.analysis import analyse
from valor.fx import FxBook

D = Decimal
YEARS = list(range(2014, 2024))
ENTRY = {"id": 4, "amount": "30", "printed": "30", "scale": "units", "pdf_sha256": "ab" * 32,
         "pdf_page": 3, "exceeds_liquid": False}

NORMALISED = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
              "fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_adjusted",
              "fcf_normalised_total_capex_yield_conservative")
RANGED = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_conservative",
          "fcf_normalised_total_capex_yield_adjusted", "fcf_normalised_total_capex_yield_conservative",
          "fcf_simple_yield_adjusted_year", "fcf_simple_yield_conservative_year")
SIMPLE = ("fcf_simple_yield_adjusted_year", "fcf_simple_yield_conservative_year")
NEW_KEYS = ({*NORMALISED, *SIMPLE}
            | {f"{k}_range_{side}" for k in RANGED for side in ("low", "high")})


def own(key):
    return key.replace("_year", "_own_cash_year") if key.endswith("_year") else f"{key}_own_cash"


NEW_OWN_KEYS = ({own(k) for k in (*NORMALISED, *SIMPLE) if "with_leases" not in k}
                | {f"{own(k)}_range_{side}" for k in RANGED for side in ("low", "high")})


LINES = {
    "revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
    "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
    "lease_principal_paid": [-12] * 10, "cfo": [200] * 10, "st_debt": [10] * 10, "lt_debt": [90] * 10,
    "cash": [50] * 10, "total_liabilities": [300] * 10, "lease_current": [2] * 10,
    "lease_noncurrent": [8] * 10,
    # a line of client funds in every year: ``analyse`` reads an own cash only for a year in which the
    # company has some (Plan 8, ``blocks.has_client_funds_in``), and no EV subtracts it
    "restricted_cash": [20] * 10}


def run(**kw):
    """``lines`` replaces some lines of ``LINES`` (a list as long as ``years``), ``years`` the years."""
    years = kw.pop("years", YEARS)
    lines = {name: (series[-len(years):] if name not in kw.get("lines", {}) else kw["lines"][name])
             for name, series in LINES.items()}
    kw.pop("lines", None)
    facts = facts_of(lines, years=years)
    firm = kw.pop("company", None) or company()
    return analyse(firm, facts, kw.pop("quote", quote()), FxBook({}), today=date(2024, 4, 5), **kw)


def near(cell, expected):
    assert cell["value"] is not None, cell
    assert abs(D(cell["value"]) - expected) < D("1e-12"), (cell["value"], expected)


def test_the_five_yields_are_the_last_year_over_each_ev_and_say_the_year():
    yields = run()["market"]["yields"]
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))
    near(yields["fcf_normalised_yield_adjusted_with_leases"], D(210) / D(1060))
    near(yields["fcf_normalised_yield_conservative"], D(210) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_adjusted"], D(198) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_conservative"], D(210) / D(1250))
    for key in NORMALISED:
        assert yields[key]["detail"]["fiscal_year"] == 2023, key


def test_the_simple_yields_of_the_year_are_the_simple_flow_over_each_ev():
    yields = run()["market"]["yields"]
    near(yields["fcf_simple_yield_adjusted_year"], D(158) / D(1050))
    near(yields["fcf_simple_yield_conservative_year"], D(170) / D(1250))
    assert yields["fcf_simple_yield_adjusted_year"]["detail"]["fiscal_year"] == 2023


def test_the_range_runs_over_the_last_five_years_and_names_the_year_of_each_end():
    yields = run()["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    high = yields["fcf_normalised_yield_adjusted_range_high"]
    near(low, D(158) / D(1050))
    near(high, D(198) / D(1050))
    assert (low["detail"]["fiscal_year"], high["detail"]["fiscal_year"]) == (2019, 2023)
    assert low["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
    near(yields["fcf_normalised_yield_conservative_range_low"], D(170) / D(1250))
    near(yields["fcf_normalised_yield_conservative_range_high"], D(210) / D(1250))
    assert "window" not in low["detail"] and "J" not in low["mark"]


def test_the_yield_with_leases_has_no_range():
    yields = run()["market"]["yields"]
    assert not [k for k in yields if k.startswith("fcf_normalised_yield_adjusted_with_leases_range")]


def test_the_simple_yield_of_the_year_has_a_range():
    yields = run()["market"]["yields"]
    near(yields["fcf_simple_yield_adjusted_year_range_low"], D(158) / D(1050))
    near(yields["fcf_simple_yield_adjusted_year_range_high"], D(158) / D(1050))


def test_a_judged_window_widens_the_range_and_marks_it():
    yields = run(fcf_window=7, lynch="cyclical")["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    near(low, D(138) / D(1050))  # 2017 is the first of the last seven years
    assert low["detail"]["fiscal_year"] == 2017 and low["detail"].get("window") == 7
    # Q: the EV is of the market; E: the maintenance capex is an estimate; J: the window is a judgement
    assert low["mark"] == "QEJ"
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))  # the headline did not move


def test_the_old_cash_yields_keep_their_keys_and_the_new_ones_are_all_there():
    yields = run()["market"]["yields"]
    assert {"fcf_yield_adjusted_last5", "fcf_yield_adjusted_full", "fcf_yield_conservative_last5",
            "fcf_simple_yield_adjusted_last5"} <= set(yields)
    assert NEW_KEYS <= set(yields)


def test_the_own_cash_twins_use_the_own_cash_ev():
    out = run(company=company(own_cash={"2023": ENTRY}))
    yields = out["market"]["own_cash"]["yields"]
    near(yields["fcf_normalised_yield_adjusted_own_cash"], D(198) / D(1070))  # 1 000 + 100 - 30
    near(yields["fcf_normalised_yield_conservative_own_cash"], D(210) / D(1270))  # 1 000 + 300 - 30
    near(yields["fcf_normalised_yield_adjusted_own_cash_range_low"], D(158) / D(1070))
    near(yields["fcf_simple_yield_adjusted_own_cash_year"], D(158) / D(1070))
    assert NEW_OWN_KEYS <= set(yields)
    assert "fcf_normalised_yield_adjusted_with_leases_own_cash" not in yields
    assert not [k for k in out["market"]["yields"] if "own_cash" in k]


OLD_MAIN = {"fcf_yield_adjusted_last5", "fcf_yield_adjusted_full", "fcf_yield_adjusted_with_leases_last5",
            "fcf_yield_adjusted_with_leases_full", "fcf_yield_conservative_last5",
            "fcf_yield_conservative_full", "fcf_simple_yield_adjusted_last5",
            "fcf_simple_yield_conservative_last5"}
OLD_JUDGED = {"fcf_yield_adjusted_judgement", "fcf_yield_adjusted_with_leases_judgement",
              "fcf_yield_conservative_judgement"}
OLD_OWN = {"fcf_yield_adjusted_own_cash_last5", "fcf_yield_conservative_own_cash_last5",
           "fcf_simple_yield_adjusted_own_cash_last5", "fcf_simple_yield_conservative_own_cash_last5"}
# the digests of the old keys of each world, taken before this task wrote any key
OLD_DIGESTS = {
    "plain": "859dc07474b7c4f45ec4be3fc815769c30cebf74a2f15298eef920385a1b4de8",
    "window": "068cadbb9567ec5b224aa98792a679db3c2c4ab654b60844c05e889b2bd52ee9",
    "own": "ace3aeff7bf3bc721587ecc9035e463687d917d05f4abd5a2b5028c29edac224"}


def test_the_exact_set_of_keys_of_the_market_yields_and_of_the_own_cash_yields():
    plain = run(company=company(own_cash={"2023": ENTRY}))["market"]
    assert set(plain["yields"]) == OLD_MAIN | NEW_KEYS
    assert set(plain["own_cash"]["yields"]) == OLD_OWN | NEW_OWN_KEYS
    judged = run(fcf_window=7, lynch="cyclical")["market"]["yields"]
    assert set(judged) == OLD_MAIN | OLD_JUDGED | NEW_KEYS


def test_the_keys_are_spelled_as_the_brief_says():
    assert len(NEW_KEYS) == 5 + 2 + 12 and len(NEW_OWN_KEYS) == 4 + 2 + 12
    out = run(company=company(own_cash={"2023": ENTRY}))["market"]
    assert {"fcf_simple_yield_adjusted_own_cash_year", "fcf_simple_yield_conservative_own_cash_year",
            "fcf_simple_yield_adjusted_own_cash_year_range_low",
            "fcf_normalised_total_capex_yield_conservative_own_cash_range_high",
            "fcf_normalised_total_capex_yield_adjusted_own_cash"} <= set(out["own_cash"]["yields"])
    assert "fcf_normalised_yield_adjusted_with_leases_own_cash" not in out["own_cash"]["yields"]
    assert not [k for k in out["yields"] if k.startswith("fcf_normalised_yield_adjusted_with_leases_")]


def test_the_old_keys_are_byte_identical_to_what_they_were():
    import hashlib
    import json

    def digest(out):
        m = out["market"]

        def old(yields):
            return {k: v for k, v in yields.items() if k.endswith(("_last5", "_full", "_judgement"))}
        blob = json.dumps({"y": old(m["yields"]), "o": old((m.get("own_cash") or {}).get("yields") or {})},
                          default=str, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    assert digest(run()) == OLD_DIGESTS["plain"]
    assert digest(run(fcf_window=7, lynch="cyclical")) == OLD_DIGESTS["window"]
    assert digest(run(company=company(own_cash={"2023": ENTRY}))) == OLD_DIGESTS["own"]


def test_the_range_of_every_ranged_yield_over_its_own_ev_and_its_own_flow():
    yields = run()["market"]["yields"]
    near(yields["fcf_normalised_total_capex_yield_adjusted_range_low"], D(158) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_adjusted_range_high"], D(198) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_conservative_range_low"], D(170) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_conservative_range_high"], D(210) / D(1250))
    near(yields["fcf_simple_yield_conservative_year_range_low"], D(170) / D(1250))
    near(yields["fcf_simple_yield_conservative_year_range_high"], D(170) / D(1250))
    for key in RANGED:
        for side in ("low", "high"):
            assert yields[f"{key}_range_{side}"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]


def test_the_years_of_the_two_ends_and_of_the_yields_of_the_year():
    yields = run()["market"]["yields"]
    # the simple flow is the same in every year: the tie goes to the earliest year at the low end
    assert yields["fcf_simple_yield_adjusted_year_range_low"]["detail"]["fiscal_year"] == 2019
    assert yields["fcf_simple_yield_adjusted_year_range_high"]["detail"]["fiscal_year"] == 2019
    for key in (*NORMALISED, *SIMPLE):
        assert yields[key]["detail"]["years_used"] == [2023], key
    high = yields["fcf_normalised_yield_conservative_range_high"]
    assert high["detail"]["fiscal_year"] == 2023


def test_a_year_without_a_flow_is_left_out_of_the_range_and_not_out_of_the_year_yield():
    profit = [100 + 10 * k for k in range(10)]
    profit[7] = None  # 2021 has no net profit: a gap in its flow
    yields = run(lines={"net_profit": profit})["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    near(low, D(158) / D(1050))
    assert low["detail"]["years_used"] == [2019, 2020, 2022, 2023]
    assert low["detail"]["fiscal_year"] == 2019
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))
    assert yields["fcf_normalised_yield_adjusted"]["detail"]["fiscal_year"] == 2023


def test_the_first_stored_year_has_no_flow_so_four_stored_years_make_a_range_of_three():
    yields = run(years=[2020, 2021, 2022, 2023])["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    near(low, D(178) / D(1050))  # 2021: 2020 is the first stored year and has no flow
    near(yields["fcf_normalised_yield_adjusted_range_high"], D(198) / D(1050))
    assert low["detail"]["years_used"] == [2021, 2022, 2023] and low["detail"]["fiscal_year"] == 2021
    # the whole capex of 2020 is a figure (it needs no year before), so its range keeps that year
    total = yields["fcf_normalised_total_capex_yield_adjusted_range_low"]
    assert total["detail"]["years_used"] == [2020, 2021, 2022, 2023]


def test_only_two_stored_years_leave_the_range_without_a_figure_and_the_yield_with_one():
    yields = run(years=[2022, 2023])["market"]["yields"]
    near(yields["fcf_normalised_yield_adjusted"], D(198) / D(1050))
    for side in ("low", "high"):
        cell = yields[f"fcf_normalised_yield_adjusted_range_{side}"]
        assert cell["value"] is None
        assert cell["reason"] == "insufficient_history:needs_3_meaningful_years"
        assert cell["detail"]["years_used"] == []


def test_a_window_of_nine_runs_over_nine_years_and_marks_both_ends():
    yields = run(fcf_window=9, lynch="cyclical")["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    high = yields["fcf_normalised_yield_adjusted_range_high"]
    near(low, D(118) / D(1050))  # 2015, the first of the last nine years
    near(high, D(198) / D(1050))
    for cell in (low, high):
        assert cell["detail"]["window"] == 9 and "J" in cell["mark"]
        assert cell["detail"]["years_used"] == list(range(2015, 2024))
    assert low["detail"]["fiscal_year"] == 2015


def test_a_window_longer_than_the_stored_history_covers_all_of_it_and_still_says_its_size():
    yields = run(fcf_window=12, lynch="cyclical")["market"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_range_low"]
    near(low, D(118) / D(1050))  # 2015: 2014, the first stored year, has no flow
    assert low["detail"]["years_used"] == list(range(2015, 2024)) and low["detail"]["window"] == 12


def test_without_a_window_no_range_is_judged_nor_says_a_window():
    out = run(company=company(own_cash={"2023": ENTRY}))["market"]
    for yields in (out["yields"], out["own_cash"]["yields"]):
        ranges = [c for k, c in yields.items() if "_range_" in k]
        assert len(ranges) == 12
        for cell in ranges:
            assert "window" not in cell["detail"]
            # the own-cash EV is itself a judgement (a J on every own-cash cell): only the main block can
            # tell a judged range from a plain one by its mark
            assert yields is out["own_cash"]["yields"] or "J" not in cell["mark"]


def test_a_window_judges_the_ranges_of_the_own_cash_twins_too():
    out = run(company=company(own_cash={"2023": ENTRY}), fcf_window=7, lynch="cyclical")["market"]
    yields = out["own_cash"]["yields"]
    low = yields["fcf_normalised_yield_adjusted_own_cash_range_low"]
    near(low, D(138) / D(1070))
    assert low["detail"]["window"] == 7 and low["detail"]["fiscal_year"] == 2017
    simple = yields["fcf_simple_yield_adjusted_own_cash_year_range_high"]
    assert simple["detail"]["window"] == 7
    # the yield of the year is not a range: it says no window
    year = yields["fcf_normalised_yield_adjusted_own_cash"]
    assert "window" not in year["detail"]


def test_an_ev_that_is_not_positive_is_the_reason_of_every_yield_and_of_both_ends_of_the_range():
    yields = run(lines={"cash": [5000] * 10})["market"]["yields"]
    for key, ev in (("fcf_normalised_yield_adjusted", "adjusted_ev"),
                    ("fcf_normalised_yield_conservative", "conservative_ev"),
                    ("fcf_simple_yield_adjusted_year", "adjusted_ev")):
        for suffix in ("", "_range_low", "_range_high"):
            cell = yields[key + suffix]
            assert cell["value"] is None and cell["reason"] == f"denominator<=0:{ev}", key + suffix


def test_an_ev_that_is_a_gap_is_the_reason_of_every_yield_and_of_both_ends_of_the_range():
    yields = run(quote=None)["market"]["yields"]
    reason = yields["fcf_normalised_yield_adjusted"]["reason"]
    assert reason and not reason.startswith("insufficient_history")
    for suffix in ("_range_low", "_range_high"):
        assert yields["fcf_normalised_yield_adjusted" + suffix]["value"] is None
        assert yields["fcf_normalised_yield_adjusted" + suffix]["reason"] == reason
    assert reason == yields["fcf_yield_adjusted_last5"]["reason"]


GROWING = {"revenue": [1000 + 100 * k for k in range(10)]}
# Revenue grows 100 a year, so the growth capex of 2019..2023 is 100 x the mean of 360/revenue over the two
# years (24.86, 22.7, 21.6, 20.5 and 19.47 in round figures): the capex of 30 less that is below the floor
# of 20 (half the 40 of depreciation), so the maintenance capex is 20 and the whole capex 30 in every year.
# The flow of a year is its profit (100 + 10k) + 50 of D&A - 12 of lease principal - the capex charged:
# 2023 (profit 190): 190 + 50 - 12 - 20 = 208 normalised; 190 + 50 - 12 - 30 = 198 with the whole capex;
# 220 and 210 before the lease principal. The EVs do not depend on revenue: 1050, 1250 and 1060.


def test_the_maintenance_capex_and_the_whole_capex_each_have_their_own_flow_in_every_yield():
    yields = run(lines=GROWING)["market"]["yields"]
    near(yields["fcf_normalised_yield_adjusted"], D(208) / D(1050))
    near(yields["fcf_normalised_yield_adjusted_with_leases"], D(220) / D(1060))
    near(yields["fcf_normalised_yield_conservative"], D(220) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_adjusted"], D(198) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_conservative"], D(210) / D(1250))


def test_the_ends_of_the_ranges_each_read_their_own_flow_when_the_two_capex_differ():
    yields = run(lines=GROWING)["market"]["yields"]
    # 2019 (profit 150) to 2023 (profit 190)
    near(yields["fcf_normalised_yield_adjusted_range_low"], D(168) / D(1050))
    near(yields["fcf_normalised_yield_adjusted_range_high"], D(208) / D(1050))
    near(yields["fcf_normalised_yield_conservative_range_low"], D(180) / D(1250))
    near(yields["fcf_normalised_yield_conservative_range_high"], D(220) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_adjusted_range_low"], D(158) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_adjusted_range_high"], D(198) / D(1050))
    near(yields["fcf_normalised_total_capex_yield_conservative_range_low"], D(170) / D(1250))
    near(yields["fcf_normalised_total_capex_yield_conservative_range_high"], D(210) / D(1250))


def test_the_first_stored_year_enters_the_ranges_of_the_whole_capex_and_the_simple_flow_only():
    yields = run(fcf_window=12, lynch="cyclical")["market"]["yields"]
    # 2014 has no maintenance capex (it needs the revenue of 2013) but its whole capex is a figure
    for key in ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_conservative"):
        for side in ("low", "high"):
            assert yields[f"{key}_range_{side}"]["detail"]["years_used"] == list(range(2015, 2024)), key
    low = yields["fcf_normalised_total_capex_yield_adjusted_range_low"]
    near(low, D(108) / D(1050))  # 2014: profit 100 + 50 - 12 - 30
    assert low["detail"]["fiscal_year"] == 2014
    near(yields["fcf_normalised_total_capex_yield_conservative_range_low"], D(120) / D(1250))
    for key in ("fcf_normalised_total_capex_yield_adjusted", "fcf_normalised_total_capex_yield_conservative",
                "fcf_simple_yield_adjusted_year", "fcf_simple_yield_conservative_year"):
        for side in ("low", "high"):
            assert yields[f"{key}_range_{side}"]["detail"]["years_used"] == list(range(2014, 2024)), key
