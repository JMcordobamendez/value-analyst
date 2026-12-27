"""The block of metrics of a property owner and of a mixed company (spec of real estate, D), with its gaps,
and the figures of the acceptance. Merlin is not frozen yet: its cases are synthetic facts that carry the
figures of the spec."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of
from realestate_support import GENERAL, MIXED, MIXED_SWAPPED, OWNER, entry, of_kind, printed
from test_analysis import YEARS, quote
from test_analysis import company as analysis_company
from test_analysis_own_cash import ENTRY, funded
from test_latest import annual, company, run
from test_realestate import INSUR_LEI, IP, MERLIN_LEI, OTHER_DISTRIBUTIONS, _frozen

from valor import reasons
from valor.analysis import analyse
from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics import market as mk
from valor.metrics import real_estate as re_
from valor.model import Flag, Status
from valor.reasons import name_es
from valor.report import latest_market_table, latest_tables

D = Decimal
TODAY = date(2026, 12, 22)


def near(found, expected, places=1):
    assert found.value is not None, found
    assert found.value.quantize(D(1).scaleb(-places)) == D(expected), found


def percent(found, expected, places=1):
    assert found.value is not None, found
    assert (found.value * 100).quantize(D(1).scaleb(-places)) == D(expected), found


def thousands(found, expected):
    """A figure of money against one in thousands, within the 0.5 % of the acceptance."""
    assert found.value is not None, found
    assert abs(found.value / 1000 - D(expected)) <= D(expected).copy_abs() * D("0.005"), found


def gap(found, reason):
    assert (found.value, found.reason) == (None, reason), found


def market(cap):
    value = mk.Val("market_cap", D(cap), Status.OFFICIAL)
    return mk.Market(value, value, value, None, None)


# ---------------------------------------------------------------- Merlin, synthetic

MERLIN_LINES = {
    "ebit": {2024: 700_000_000, 2025: 892_318_000},
    "da_total": {2024: 2_000_000, 2025: 2_000_000},
    "pretax_profit": {2024: 500_000_000, 2025: 813_585_000},
    "interest_expense_debt": {2024: 140_000_000, 2025: 142_669_000},
    "cash": {2024: 900_000_000, 2025: 1_214_945_000},
    "associates_investments": {2024: 400_000_000, 2025: 500_000_000},
    "dividends_paid": {2024: -110_000_000, 2025: -123_316_000},
}
MERLIN_RAW = {"2024": {IP: "11100000000"}, "2025": {IP: "11726972000"}}


def merlin_entries():
    return [
        entry("total_debt", 2025, 4_967_543),
        entry("total_debt", 2024, 4_800_000),
        entry("fair_value_change", 2025, 493_846, effect="raises"),
        entry("jv_result_in_operating_result", 2025, effect="absent"),
        entry("disposal_and_bargain_gains", 2025, 1_000, effect="raises"),
        entry("debt_due_3y", 2025, 2_070_275),
        entry("average_debt_cost", 2025, value="0.0269"),
        entry("epra_earnings", 2025, 297_200),
        entry("shareholder_distributions", 2025, 236_000),
        entry("nav", 2025, 8_660_000, holders="parent"),
        entry("diluted_shares", 2024, value=509_857_000),
        entry("diluted_shares", 2025, value=562_702_000),
    ]


NO_MINORITIES = {"minorities_bs": {2025: 0}}


def merlin(*, kind=OWNER, without=(), add=(), raw=MERLIN_RAW, lines=(), add_lines=None):
    """The grid of Merlin less the entries ``without`` names as (measure, year) and the lines of ``lines``,
    with the lines of ``add_lines``."""
    entries = [e for e in merlin_entries() if (e["measure"], e["fiscal_year"]) not in without]
    facts = facts_of({**{k: v for k, v in MERLIN_LINES.items() if k not in lines}, **(add_lines or {})})
    return Grid(facts, kind=kind, printed=printed(*entries, *add), raw=raw)


def test_merlin_the_operating_result_and_what_is_computed_over_it():
    g = merlin()
    result = re_.property_operating_result(g, 2025)
    thousands(result, 399_472)
    assert result.status == Status.PDF_CHECKED_PARTIAL and Flag.JUDGEMENT in result.flags
    near(re_.net_debt_operating_result(g, 2025), "9.4")
    near(re_.interest_cover_property(g, 2025), "2.8")
    percent(re_.result_on_property(g, 2025), "3.5")
    percent(re_.fair_value_share(g, 2025), "60.7")


def test_an_item_is_subtracted_with_the_sign_of_its_effect():
    lowers = entry("fair_value_change", 2025, 1_067, effect="lowers")
    g = merlin(without=[("fair_value_change", 2025)], add=[lowers])
    assert re_.property_operating_result(g, 2025).value == D(892_318_000 + 2_000_000 + 1_067_000 - 1_000_000)


def test_merlin_the_debt_the_value_and_the_distributions():
    g = merlin()
    percent(re_.debt_due_3y_share(g, 2025), "41.7")
    gap(re_.debt_cost(g, 2025), "average_debt_cost_printed")
    percent(re_.debt_cost(merlin(without=[("average_debt_cost", 2025)]), 2025), "2.9")
    thousands(re_.distributions(g, 2025), 236_000)
    percent(re_.payout_epra(g, 2025), "79", 0)
    percent(re_.diluted_shares_growth(g, 2025), "10.4")
    price = re_.price_nav(g, 2025, market(6_928_000_000))
    near(price, "0.80", 2)
    assert "nav_includes_minorities" not in price.notes
    assert (price.detail["basis"], price.detail["appraiser"], price.detail["holders"]) == (
        "nta", "CBRE", "parent")


def test_price_nav_of_a_nav_with_the_minorities_says_it():
    g = merlin(without=[("nav", 2025)], add=[entry("nav", 2025, 8_000_000, holders="all")])
    assert "nav_includes_minorities" in re_.price_nav(g, 2025, market(1)).notes


def test_the_yield_of_an_owner_is_over_the_value_less_the_joint_ventures():
    found = re_.operating_yield(merlin(), 2025, market(8_000_000_000))
    # 8,000 + 4,967.543 - 1,214.945 - 500 million
    percent(found, "3.55", 2)


def test_distributions_without_the_record():
    without = [("shareholder_distributions", 2025)]
    g = merlin(without=without, raw={"2025": {OTHER_DISTRIBUTIONS: "-113065000"}}, add_lines=NO_MINORITIES)
    gap(re_.distributions(g, 2025), "other_distributions_tagged:PaymentsOfOtherEquityInstruments")
    assert re_.payout_epra(g, 2025).value is None
    assert re_.distributions(merlin(without=without, add_lines=NO_MINORITIES), 2025).value == D(123_316_000)
    unpaid = merlin(without=without, lines=["dividends_paid"], add_lines=NO_MINORITIES)
    found = re_.distributions(unpaid, 2025)
    assert found.value is None and "dividends_paid@2025" in found.reason, found


MINORITIES_SHOWN_NONE = [
    {"minorities_bs": {2025: 0}, "total_equity": {2025: 8_000_000_000}},
    {"total_equity": {2025: 8_000_000_000}, "equity_attrib": {2025: 8_000_000_000}},
    {"net_profit": {2025: 786_129_000}, "net_profit_attrib": {2025: 786_129_000}},
    # apart by the rounding of the filer
    {"minorities_bs": {2025: 0}, "net_profit": {2025: 786_000_000},
     "net_profit_attrib": {2025: 786_129_000}},
]
MINORITIES_HELD_OR_UNKNOWN = [
    {},  # nothing says whether there are any
    {"total_equity": {2025: 8_000_000_000}},
    {"net_profit": {2025: 786_129_000}},
    {"net_profit": {2025: 796_000_000}, "net_profit_attrib": {2025: 786_129_000}},
    # bought out during the year: none at the close, and a profit of theirs
    {"minorities_bs": {2025: 0}, "net_profit": {2025: 796_000_000},
     "net_profit_attrib": {2025: 786_129_000}},
    {"minorities_bs": {2025: 1_000_000}, "total_equity": {2025: 8_000_000_000}},  # under 5 %, but not none
    {"total_equity": {2025: 8_000_000_000}, "equity_attrib": {2025: 5_000_000_000}},
]


def test_two_profits_the_accounts_do_not_tag_are_not_two_equal_profits():
    g = merlin(without=[("shareholder_distributions", 2025)], lines=("net_profit", "net_profit_attrib"))
    assert g.v("net_profit", 2025).value is None and g.v("net_profit_attrib", 2025).value is None
    gap(re_.distributions(g, 2025), "dividends_may_hold_minorities")


@pytest.mark.parametrize("shown", MINORITIES_SHOWN_NONE)
def test_the_dividends_stand_for_the_distributions_where_there_are_no_minorities(shown):
    g = merlin(without=[("shareholder_distributions", 2025)], add_lines=shown)
    assert re_.distributions(g, 2025).value == D(123_316_000)


@pytest.mark.parametrize("shown", MINORITIES_HELD_OR_UNKNOWN)
def test_the_dividends_paid_may_hold_those_of_the_minorities(shown):
    g = merlin(without=[("shareholder_distributions", 2025)], add_lines=shown)
    gap(re_.distributions(g, 2025), "dividends_may_hold_minorities")
    gap(re_.payout_epra(g, 2025), "missing_input:distributions@2025(dividends_may_hold_minorities)")
    assert reasons.cell_text("dividends_may_hold_minorities")[0] == (
        "los dividendos pagados pueden incluir los de los socios minoritarios: sin la cifra copiada del "
        "informe, el reparto a los accionistas de la matriz saldría de más")
    # the figure of the report wins whatever the balance says
    assert re_.distributions(merlin(add_lines=shown), 2025).value == D(236_000_000)


@pytest.mark.parametrize("closes", [
    {"minorities_bs": {2024: 1, 2025: 0}},
    {"minorities_bs": {2025: 0}, "total_equity": {2024: 8_000_000_000},
     "equity_attrib": {2024: 7_000_000_000}}])
def test_the_dividends_may_hold_those_of_minorities_of_the_close_before(closes):
    g = merlin(without=[("shareholder_distributions", 2025)], add_lines=closes)
    gap(re_.distributions(g, 2025), "dividends_may_hold_minorities")
    assert re_.distributions(merlin(add_lines=closes), 2025).value == D(236_000_000)


@pytest.mark.parametrize("closes", [
    {"minorities_bs": {2024: 0, 2025: 0}},
    {"minorities_bs": {2025: 0}, "total_equity": {2024: 8_000_000_000}},  # the close before does not say
    {"minorities_bs": {2025: 0}}])
def test_a_close_before_with_no_minorities_or_not_saying_asks_nothing_more(closes):
    g = merlin(without=[("shareholder_distributions", 2025)], add_lines=closes)
    assert re_.distributions(g, 2025).value == D(123_316_000)


# ---------------------------------------------------------------- a gap in any term is a gap

@pytest.mark.parametrize("measure", [
    "fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains"])
def test_an_item_neither_recorded_nor_absent_is_a_gap_that_names_it(measure):
    g = merlin(without=[(measure, 2025)])
    gap(re_.property_operating_result(g, 2025), f"missing_input:{measure}@2025(item_not_recorded:{measure})")
    for fn in (re_.net_debt_operating_result, re_.interest_cover_property, re_.result_on_property):
        assert fn(g, 2025).value is None, fn.__name__


@pytest.mark.parametrize(("name", "without", "lines", "culprit"), [
    ("property_operating_result", [], ["ebit"], "ebit@2025"),
    ("property_operating_result", [], ["da_total"], "da_total@2025"),
    ("net_debt_operating_result", [("total_debt", 2025)], [], "total_debt_not_recorded"),
    ("interest_cover_property", [], ["interest_expense_debt"], "interest_expense_debt@2025"),
    ("debt_cost", [("average_debt_cost", 2025), ("total_debt", 2024)], [], "total_debt@2024"),
    ("debt_due_3y_share", [("debt_due_3y", 2025)], [], "measure_not_recorded:debt_due_3y"),
    ("debt_due_3y_share", [("total_debt", 2025)], [], "total_debt_not_recorded"),
    ("fair_value_share", [("fair_value_change", 2025)], [], "item_not_recorded:fair_value_change"),
    ("fair_value_share", [], ["pretax_profit"], "pretax_profit@2025"),
    ("payout_epra", [("epra_earnings", 2025)], [], "measure_not_recorded:epra_earnings"),
    ("diluted_shares_growth", [("diluted_shares", 2025)], [], "measure_not_recorded:diluted_shares"),
])
def test_each_metric_of_the_years_names_what_it_lacks(name, without, lines, culprit):
    # a line that is not given at all is a line the filer does not tag
    found = getattr(re_, name)(merlin(without=without, lines=lines), 2025)
    assert found.value is None and culprit in found.reason, found


def test_the_market_metrics_name_what_they_lack():
    g = merlin(without=[("nav", 2025)])
    assert "measure_not_recorded:nav" in re_.price_nav(g, 2025, market(1)).reason
    g = merlin(lines=["associates_investments"])
    assert "associates_investments@2025" in re_.operating_yield(g, 2025, market(1)).reason


def test_the_investment_property_of_both_ends_is_needed():
    g = merlin(raw={"2025": {IP: "11726972000"}})
    assert "investment_property@2024" in re_.result_on_property(g, 2025).reason


@pytest.mark.parametrize("effect", [None, "absent"])
def test_without_a_change_of_value_recorded_the_basis_of_the_property_is_not_shown(effect):
    add = [] if effect is None else [entry("fair_value_change", 2025, effect=effect)]
    g = merlin(without=[("fair_value_change", 2025)], add=add)
    gap(re_.result_on_property(g, 2025), "valuation_basis_not_shown")
    mixed = merlin(kind=MIXED, without=[("fair_value_change", 2025)],
                   add=[*add, entry("rent_result", 2025, 1)])
    gap(re_.rent_yield(mixed, 2025), "valuation_basis_not_shown")


def test_a_denominator_at_or_below_zero_is_not_meaningful():
    loss = [entry("epra_earnings", 2025, -1)]
    found = re_.payout_epra(merlin(without=[("epra_earnings", 2025)], add=loss), 2025)
    assert (found.status, found.reason) == (Status.NOT_MEANINGFUL, "denominator<=0:epra_earnings")
    found = re_.operating_yield(merlin(), 2025, market(-20_000_000_000))
    assert found.reason == "denominator<=0:adjusted_ev_less_associates"


def test_one_recorded_year_of_shares_is_no_growth():
    gap(re_.diluted_shares_growth(merlin(without=[("diluted_shares", 2024)]), 2025),
        "insufficient_history:needs_2_recorded_years")


@pytest.mark.parametrize("name", ["operating_yield", "result_on_property"])
def test_a_mixed_company_has_no_ratio_of_the_whole_over_the_property(name):
    g = merlin(kind=MIXED)
    args = (g, 2025, market(1)) if name == "operating_yield" else (g, 2025)
    found = getattr(re_, name)(*args)
    assert (found.status, found.reason) == (Status.NOT_MEANINGFUL, "mixed_company")


@pytest.mark.parametrize("name", ["rent_yield", "development_return"])
def test_an_owner_has_no_ratio_of_a_segment(name):
    found = getattr(re_, name)(merlin(), 2025)
    assert (found.status, found.reason) == (Status.NOT_MEANINGFUL, "not_mixed_company")


# ---------------------------------------------------------------- Insur, frozen

@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    store, _, _ = _frozen("INSUR", INSUR_LEI, tmp_path_factory.mktemp("insur"))
    cid = f"lei:{INSUR_LEI}"
    return store.company(cid), store.facts(cid)


INSUR_ENTRIES = [
    entry("fair_value_change", 2025, 14_322, effect="raises"),
    entry("fair_value_change", 2024, 8_587, effect="raises"),
    entry("jv_result_in_operating_result", 2025, 8_003, effect="raises"),
    entry("jv_result_in_operating_result", 2024, 3_167, effect="raises"),
    entry("disposal_and_bargain_gains", 2025, 96, effect="raises"),
    entry("disposal_and_bargain_gains", 2024, 406, effect="lowers"),
    entry("total_debt", 2025, 235_110),
    entry("total_debt", 2024, 255_305),
    entry("debt_due_3y", 2025, 123_077),
    entry("diluted_shares", 2023, value=18_484_456),
    entry("diluted_shares", 2024, value=18_420_963),
    entry("diluted_shares", 2025, value=18_335_482),
    entry("rent_result", 2025, 15_651),
    entry("development_result", 2025, 38_648),
    entry("development_one_off_sales", 2025, 10_042, effect="raises"),
    entry("development_one_off_sales", 2024, effect="absent"),
    entry("development_inventory", 2024, 229_101),
    entry("development_inventory", 2025, 160_842),
    entry("nav", 2025, 421_206, holders="parent"),
]


def analysed(insur, kind, entries=INSUR_ENTRIES):
    stored, facts = insur
    return analyse(of_kind(stored, kind, entries), facts, None, FxBook({}), today=TODAY)


def insur_grid(insur, kind=MIXED, without=(), add=()):
    stored, facts = insur
    entries = [*(e for e in INSUR_ENTRIES if (e["measure"], e["fiscal_year"]) not in without), *add]
    return Grid(facts, kind=kind, printed=printed(*entries), raw=stored.detail["real_estate"])


@pytest.mark.parametrize(("year", "result", "net", "times", "cover", "share"), [
    (2025, 34_058, 151_315, "4.4", "2.6", "28.7"),
    (2024, 27_406, 199_915, "7.3", "1.7", "27.1")])
def test_the_figures_of_insur(insur, year, result, net, times, cover, share):
    g = insur_grid(insur)
    thousands(re_.property_operating_result(g, year), result)
    thousands(re_.blocks.net_debt(g, year), net)
    near(re_.net_debt_operating_result(g, year), times)
    near(re_.interest_cover_property(g, year), cover)
    percent(re_.fair_value_share(g, year), share)


def test_the_figures_of_insur_that_are_of_one_year(insur):
    g = insur_grid(insur)
    percent(re_.debt_cost(g, 2025), "5.4")
    assert "total_debt@2023(total_debt_not_recorded)" in re_.debt_cost(g, 2024).reason
    percent(re_.debt_due_3y_share(g, 2025), "52", 0)
    percent(re_.development_return(g, 2025), "14.7")
    percent(re_.diluted_shares_growth(g, 2025), "-0.4")
    assert re_.diluted_shares_growth(g, 2025).detail == {"first_year": 2023, "last_year": 2025}
    # Insur has minorities: the 10,208 of dividends paid may hold theirs, until the report's figure is copied
    gap(re_.distributions(g, 2025), "dividends_may_hold_minorities")
    record = entry("shareholder_distributions", 2025, 10_208)
    thousands(re_.distributions(insur_grid(insur, add=[record]), 2025), 10_208)


def test_a_missing_year_of_shares_in_the_middle_does_not_matter(insur):
    found = re_.diluted_shares_growth(insur_grid(insur, without=[("diluted_shares", 2024)]), 2025)
    percent(found, "-0.4")
    assert found.detail == {"first_year": 2023, "last_year": 2025}


def test_the_two_records_of_development_leave_the_figure_the_company_prints(insur):
    g = insur_grid(insur)
    result = re_.blocks.recorded(g, "development_result", 2025, "x").value
    assert result - re_.blocks.recorded(g, "development_one_off_sales", 2025, "x").value == D(28_606_000)


def test_development_return_needs_the_one_off_sales_recorded_or_absent(insur):
    found = re_.development_return(insur_grid(insur, without=[("development_one_off_sales", 2025)]), 2025)
    assert "item_not_recorded:development_one_off_sales" in found.reason


@pytest.mark.parametrize(("measure", "year"), [
    ("development_result", 2025), ("development_inventory", 2025), ("development_inventory", 2024)])
def test_development_return_needs_its_segment(insur, measure, year):
    found = re_.development_return(insur_grid(insur, without=[(measure, year)]), 2025)
    assert f"measure_not_recorded:{measure}" in found.reason


def test_rent_yield_needs_the_rent_of_the_segment(insur):
    found = re_.rent_yield(insur_grid(insur, without=[("rent_result", 2025)]), 2025)
    assert "measure_not_recorded:rent_result" in found.reason


def test_the_rent_yield_of_insur(insur):
    percent(re_.rent_yield(insur_grid(insur), 2025), "4.5")


# ---------------------------------------------------------------- the block of the analysis

IDS = ["property_operating_result", "net_debt_operating_result", "interest_cover_property", "debt_cost",
       "debt_due_3y_share", "fair_value_share", "diluted_shares_growth", "distributions", "payout_epra",
       "result_on_property", "rent_yield", "development_return"]


def test_the_analysis_carries_the_block_of_a_company_of_real_estate(insur):
    block = analysed(insur, MIXED)["real_estate"]
    assert list(block["series"]) == IDS
    assert list(block["market"]) == ["price_nav", "operating_yield"]
    thousands_of = block["series"]["property_operating_result"]["2025"]["value"] / 1000
    assert thousands_of == D(34_058)
    assert block["series"]["distributions"]["2025"]["reason"] == "dividends_may_hold_minorities"
    assert block["market"]["operating_yield"]["reason"] == "mixed_company"
    assert "quote_not_stored" in block["market"]["price_nav"]["reason"]


def test_kind_and_also_swapped_give_the_same_block(insur):
    assert analysed(insur, MIXED)["real_estate"] == analysed(insur, MIXED_SWAPPED)["real_estate"]


def test_a_general_company_has_no_block_and_nothing_ruled_out(insur):
    out = analysed(insur, GENERAL)
    assert "real_estate" not in out
    assert out["series"]["returns"]["roce"]["2025"].get("reason") != "kind_rule"


@pytest.mark.parametrize("kind", [MIXED, OWNER])
def test_what_is_not_shown_for_these_kinds_is_a_rule_and_not_a_gap(insur, kind):
    out = analysed(insur, kind)
    ruled = [out["series"]["returns"][n]["2025"] for n in ("roce", "roic", "roic_with_leases")]
    ruled += [out["series"]["cash"][n]["2025"] for n in (
        "maintenance_capex", "growth_capex", "fcf", "fcf_before_leases", "fcf_minus_sbc", "cash_conversion",
        "fcf_normalised", "fcf_normalised_total_capex")]
    ruled += [out["series"]["fcf_bridge"]["result"]["2025"]]
    ruled += [out["series"]["growth"][n]["2025"] for n in ("fcf_normalised_yoy", "fcf_normalised_cagr3")]
    ruled += [out["averages"]["roce"]["last5"], out["averages"]["roic"]["full"]]
    ruled += [out["stability"]["roic"]["stdev"], out["market"]["ratios"]["ev_ebit"]]
    ruled += [cell for key, cell in out["market"]["yields"].items()
              if not key.startswith("fcf_simple_")]
    ruled += [out["fcf_cash_means"]["fcf"]["last5"]]
    for cell in ruled:
        assert (cell["value"], cell["status"], cell["reason"]) == (None, "not_meaningful", "kind_rule"), cell
    assert out["fcf_contrast"] is None
    # what stays: nothing estimated, and the ratios of the whole group
    assert out["series"]["cash"]["fcf_simple"]["2025"].get("reason") != "kind_rule"
    assert out["series"]["returns"]["roe"]["2024"]["value"] is not None
    assert out["market"]["ratios"]["per"].get("reason") != "kind_rule"


def test_a_contrast_of_the_ruled_out_flows_is_taken_out(insur):
    out = analysed(insur, GENERAL)
    out["fcf_contrast"] = {"pair": "cash_vs_normalised"}  # Insur has too few years for one
    re_.rule_out(out)
    assert out["fcf_contrast"] is None


def test_the_twelve_months_have_no_ev_ebit_for_these_kinds():
    out = run(comp=of_kind(company(), OWNER), yearly=annual())["market"]
    assert (out["ev_ebit_ltm"]["value"], out["ev_ebit_ltm"]["reason"]) == (None, "kind_rule")
    assert run(comp=of_kind(company(), GENERAL))["market"]["ev_ebit_ltm"].get("reason") != "kind_rule"


def merlin_analysed(raw, without=(), **detail):
    entries = [e for e in merlin_entries() if e["measure"] not in without]
    comp = of_kind(analysis_company(**detail), OWNER, entries)
    comp = replace(comp, detail={**comp.detail, "real_estate": raw})
    return analyse(comp, facts_of(MERLIN_LINES), None, FxBook({}), today=TODAY)


def test_the_analysis_reads_the_raw_figures_of_the_company():
    raw = {"2024": MERLIN_RAW["2024"], "2025": {**MERLIN_RAW["2025"], OTHER_DISTRIBUTIONS: "-113065000"}}
    series = merlin_analysed(raw, without=["shareholder_distributions"])["real_estate"]["series"]
    assert series["distributions"]["2025"].get("reason") == (
        "other_distributions_tagged:PaymentsOfOtherEquityInstruments")
    assert series["result_on_property"]["2025"]["value"] is not None


def test_the_block_on_own_cash_has_nothing_ruled_out_shown():
    owed = [entry("total_debt", 2023, value=100)]
    stored = of_kind(analysis_company(own_cash={"2023": ENTRY}), OWNER, owed)
    general = of_kind(stored, GENERAL)
    shown = analyse(general, funded(YEARS), quote(), FxBook({}), today=date(2024, 4, 5))["market"]["own_cash"]
    assert shown["ratios"]["ev_ebit"]["value"] is not None  # the control
    own = analyse(stored, funded(YEARS), quote(), FxBook({}), today=date(2024, 4, 5))["market"]["own_cash"]
    ruled = [own["ratios"]["ev_ebit"]]
    ruled += [cell for key, cell in own["yields"].items() if not key.startswith("fcf_simple_")]
    assert len(ruled) > 3
    for cell in ruled:
        assert (cell["value"], cell.get("reason")) == (None, "kind_rule"), cell
    assert own["yields"]["fcf_simple_yield_adjusted_own_cash_last5"]["value"] is not None


def test_the_growth_of_the_shares_is_compound():
    shares = [entry("diluted_shares", 2023, value=100), entry("diluted_shares", 2025, value=121)]
    g = Grid(facts_of({"ebit": {2023: 1, 2025: 1}}), kind=OWNER, printed=printed(*shares))
    percent(re_.diluted_shares_growth(g, 2025), "10.0")  # a mean of the total change would give 10.5


def test_the_operating_result_is_called_what_the_spec_calls_it():
    assert name_es("property_operating_result@2025") == (
        "Resultado operativo sin tasaciones, negocios conjuntos ni ventas de inmovilizado")


def test_merlin_frozen_the_block(tmp_path):
    store, _, _ = _frozen("MERLIN", MERLIN_LEI, tmp_path)
    cid = f"lei:{MERLIN_LEI}"
    stored, facts = store.company(cid), store.facts(cid)
    # the income statement of 2025 prints 9,313 of gains on disposals; the synthetic Merlin has 1,000
    gains = entry("disposal_and_bargain_gains", 2025, 9_313, effect="raises")
    entries = [e for e in merlin_entries() if e["measure"] != gains["measure"]] + [gains]
    g = Grid(facts, kind=OWNER, printed=printed(*entries), raw=stored.detail["real_estate"])
    result = re_.property_operating_result(g, 2025)
    assert result.value == 399_472_000  # 897,594 + 5,037 - 493,846 - 9,313
    thousands(re_.blocks.net_debt(g, 2025), 3_752_598)
    percent(re_.fair_value_share(g, 2025), "60.7")
    percent(re_.result_on_property(g, 2025), "3.5")


ALSO_RULED = {  # ratios whose EBIT holds appraisals, the payout on a profit that holds them, and their like
    "solidity": ("net_debt_ebit", "net_debt_leases_ebit", "net_debt_ebit_ex_leases", "interest_cover",
                 "interest_cover_paid"),
    "returns": ("ebit_margin", "net_margin"), "per_share": ("payout", "dps_over_eps"),
    "cash": ("fcf_simple_before_leases", "accruals", "capex_revenue")}


@pytest.mark.parametrize("kind", [MIXED, OWNER])
def test_no_ratio_on_the_tagged_result_is_shown_beside_the_one_without_appraisals(insur, kind):
    out, general = analysed(insur, kind), analysed(insur, GENERAL)
    for group, names in ALSO_RULED.items():
        for name in names:
            for year, cell in out["series"][group][name].items():
                assert (cell["value"], cell["reason"]) == (None, "kind_rule"), (name, year, cell)
                assert general["series"][group][name][year].get("reason") != "kind_rule", name
    for part in ("stdev", "min", "max"):
        assert out["stability"]["ebit_margin"][part]["reason"] == "kind_rule"
    assert out["stability"]["revenue_growth"]["stdev"].get("reason") != "kind_rule"
    yields = out["market"]["yields"]
    before_leases = [key for key in yields if key.startswith("fcf_simple_yield_conservative")]
    assert before_leases
    assert all(yields[key]["reason"] == "kind_rule" for key in before_leases)
    assert yields["fcf_simple_yield_adjusted_last5"].get("reason") != "kind_rule"


def test_the_cash_flow_before_leases_of_the_latest_period_follows_the_rule_under_any_name():
    owner = run(comp=of_kind(company(), OWNER), yearly=annual())
    general = run(comp=of_kind(company(), GENERAL), yearly=annual())
    for block in (owner["quarter"], owner["year_to_date"]):
        assert {c.get("reason") for c in block["lines"]["fcf_before_split"].values()} == {"kind_rule"}
    assert owner["ltm"]["lines"]["fcf_before_split"].get("reason") == "kind_rule"
    assert owner["market"]["fcf_yield_ltm"].get("reason") == "kind_rule"
    assert general["ltm"]["lines"]["fcf_before_split"].get("reason") != "kind_rule"
    assert general["market"]["fcf_yield_ltm"].get("reason") != "kind_rule"
    market = latest_market_table(owner, {"market": owner["market"]})
    tables = {**latest_tables(owner), "latest_market": market}
    for name in ("latest_quarter", "latest_ytd", "latest_ltm"):
        assert "| FCF antes de la separación |" not in tables[name], name
        assert "No se muestran, por regla" in tables[name] and "FCF antes de la separación" in tables[name]
    assert "| Rentabilidad FCF" not in tables["latest_market"]


def test_the_margins_of_the_latest_period_follow_the_same_rule():
    owner = run(comp=of_kind(company(), OWNER), yearly=annual())
    general = run(comp=of_kind(company(), GENERAL), yearly=annual())
    for block in (owner["quarter"], owner["year_to_date"]):
        if block is None:
            continue
        for name in ("ebit_margin", "net_profit_attrib_margin"):
            assert {cell.get("reason") for cell in block["lines"][name].values()} == {"kind_rule"}
        assert block["lines"]["gross_profit_margin"]["current"].get("reason") != "kind_rule"
    assert general["quarter"]["lines"]["ebit_margin"]["current"].get("reason") != "kind_rule"


def test_a_change_of_value_outside_the_operating_result_has_no_share_of_the_profit_rather_than_none_of_it():
    absent = [entry("fair_value_change", 2025, effect="absent")]
    g = merlin(without=[("fair_value_change", 2025)], add=absent)
    gap(re_.fair_value_share(g, 2025), "change_not_in_operating_result")
    assert "no está en el resultado operativo" in reasons.cell_sentence("change_not_in_operating_result")
    assert re_.property_operating_result(g, 2025).value is not None  # subtracting nothing is right there


# ---------------------------------------------------------------- price / NAV: one date

COUNT_DATE = "2026-06-30"  # Merlin's recorded count, after the balance of 2025-12-31


def at_price(price="11.30", count="619200000", as_of=COUNT_DATE, currency="EUR", guard=None):
    """A market with a price, a dated share count and their product."""
    quoted = (mk.Val("price", None, Status.MISSING, "quote_not_stored") if price is None
              else mk.Val("price", D(price), Status.OFFICIAL, detail={"currency": currency}))
    shares = mk.Val("shares", D(count), Status.OFFICIAL, detail={"as_of": as_of})
    cap = mk.calc("market_cap", lambda p, s: p * s, quoted, shares)
    return mk.Market(quoted, shares, cap, guard, None)


def merlin_nav(total=8_660_000, per_share="15.36", *, holders="parent", **per_share_changes):
    add = [] if total is None else [entry("nav", 2025, total, holders=holders)]
    if per_share is not None:
        add.append(entry("nav_per_share", 2025, value=per_share) | per_share_changes)
    return merlin(without=[("nav", 2025)], add=add)


def test_price_nav_is_the_price_over_the_nav_per_share_and_the_total_is_kept_beside_it():
    found = re_.price_nav(merlin_nav(), 2025, at_price())
    near(found, "0.74", 2)  # 11.30 / 15.36 = 0.7357; 619.2M x 11.30 / 8,660M = 0.808
    assert found.detail["per_share"] is True
    assert (found.detail["nav_date"], found.detail["count_date"]) == ("2025-12-31", COUNT_DATE)
    assert D(found.detail["total"]["value"]).quantize(D("0.01")) == D("0.81")
    assert [found.detail[k] for k in ("basis", "appraiser", "holders")] == ["nta", "CBRE", None]
    assert found.status == Status.PDF_CHECKED_PARTIAL and Flag.JUDGEMENT in found.flags


def test_price_nav_with_no_change_of_shares_gives_the_same_figure_both_ways():
    found = re_.price_nav(merlin_nav(total=8_660_000), 2025, at_price(count="563802083", as_of="2025-12-31"))
    near(found, "0.74", 2)  # 8,660M / 15.36 = 563,802,083 shares
    assert D(found.detail["total"]["value"]).quantize(D("0.01")) == D("0.74")


def test_price_nav_with_only_the_total_stays_as_it_was_and_keeps_both_dates():
    found = re_.price_nav(merlin_nav(per_share=None), 2025, at_price())
    near(found, "0.81", 2)
    assert "per_share" not in found.detail and "total" not in found.detail
    assert (found.detail["nav_date"], found.detail["count_date"]) == ("2025-12-31", COUNT_DATE)


def test_price_nav_with_only_the_nav_per_share_is_that_one():
    found = re_.price_nav(merlin_nav(total=None), 2025, at_price())
    near(found, "0.74", 2)
    assert found.detail["per_share"] is True and "total" not in found.detail


@pytest.mark.parametrize("change", [{"basis": "nrv"}, {"appraiser": "Savills"}])
def test_a_nav_per_share_of_another_measure_than_the_total_is_not_used(change):
    found = re_.price_nav(merlin_nav(**change), 2025, at_price())
    near(found, "0.81", 2)
    assert "per_share" not in found.detail


def test_a_total_with_the_minorities_is_not_the_measure_of_a_nav_per_share():
    found = re_.price_nav(merlin_nav(holders="all"), 2025, at_price())
    near(found, "0.81", 2)
    assert "per_share" not in found.detail and "nav_includes_minorities" in found.notes


def test_the_appraiser_is_the_same_whatever_its_spacing_and_capitals():
    assert re_.price_nav(merlin_nav(appraiser=" cbre "), 2025, at_price()).detail["per_share"] is True


def test_a_split_the_engine_knows_of_keeps_the_nav_per_share_out():
    found = re_.price_nav(merlin_nav(), 2025, at_price(guard="share_count_check:jump"))
    near(found, "0.81", 2)
    assert "per_share" not in found.detail
    alone = re_.price_nav(merlin_nav(total=None), 2025, at_price(guard="share_count_check:jump"))
    gap(alone, "per_share_refused:share_count_check:jump")
    assert reasons.cell_text(alone.reason)  # said in Spanish, not as a code


def test_a_cover_check_that_could_not_be_made_is_no_known_split():
    found = re_.price_nav(merlin_nav(), 2025, at_price(guard="share_count_check:not_available"))
    assert found.detail["per_share"] is True


@pytest.mark.parametrize("total", [8_660_000, None])
def test_price_nav_without_a_price_is_a_gap_that_says_so(total):
    found = re_.price_nav(merlin_nav(total=total), 2025, at_price(price=None))
    assert found.value is None and "quote_not_stored" in found.reason


def without_count(reason):
    """A price and no share count to multiply it by."""
    quoted = mk.Val("price", D("5.65"), Status.OFFICIAL, detail={"currency": "EUR"})
    shares = mk.Val("shares", None, Status.MISSING, reason)
    cap = mk.calc("market_cap", lambda p, s: p * s, quoted, shares)
    return mk.Market(quoted, shares, cap, "share_count_check:not_available", None)


@pytest.mark.parametrize("reason", ["cover_count_missing", "unresolved_share_classes"])
@pytest.mark.parametrize("total", [8_660_000, None])
def test_with_no_share_count_there_is_no_price_over_nav_at_all(reason, total):
    """Nothing says the price and the value per share count the same shares: a split nobody can see would
    print half the figure. With share classes, the price is of one of them."""
    found = re_.price_nav(merlin_nav(total=total), 2025, without_count(reason))
    assert found.value is None and reason in found.reason


# ---------------------------------------------------------------- the changes of EBIT and EPS are refused

REFUSED_GROWTH = ("ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10", "eps_diluted_yoy",
                  "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10")
KEPT_GROWTH = ("revenue_yoy", "revenue_cagr3", "revenue_cagr5", "revenue_cagr10")


def grown(kind):
    years = range(2014, 2026)
    lines = {line: {y: 100_000_000 + 10_000_000 * (y - 2014) for y in years}
             for line in ("revenue", "ebit", "eps_diluted")}
    comp = of_kind(company(), kind)
    return analyse(comp, facts_of(lines), None, FxBook({}), today=TODAY)


@pytest.mark.parametrize("kind", [OWNER, MIXED])
def test_the_changes_of_ebit_and_of_eps_of_a_property_company_are_refused_by_rule(kind):
    growth = grown(kind)["series"]["growth"]
    for name in REFUSED_GROWTH:
        assert {cell["reason"] for cell in growth[name].values()} == {"kind_rule"}, name
    for name in KEPT_GROWTH:
        assert growth[name]["2025"]["value"] is not None, name
    assert grown(kind)["series"]["returns"]["roe"]["2025"].get("reason") != "kind_rule"


def test_the_changes_of_ebit_and_of_eps_of_a_general_company_stay():
    growth = grown(GENERAL)["series"]["growth"]
    for name in (*REFUSED_GROWTH, *KEPT_GROWTH):
        assert growth[name]["2025"]["value"] is not None, name


def test_the_change_of_ebit_over_the_latest_period_is_refused_too():
    owner = run(comp=of_kind(company(), OWNER), yearly=annual())
    general = run(comp=of_kind(company(), GENERAL), yearly=annual())
    ebit = owner["quarter"]["lines"]["ebit"]
    assert ebit["change"]["reason"] == "kind_rule"
    assert ebit["current"]["value"] is not None and ebit["prior"]["value"] is not None  # the amounts stay
    assert owner["quarter"]["lines"]["revenue"]["change"]["value"] is not None
    assert general["quarter"]["lines"]["ebit"]["change"]["value"] is not None


@pytest.mark.parametrize("changes,why", [
    ({"basis": "nrv"}, ["basis"]), ({"appraiser": "Savills"}, ["appraiser"]),
    ({"basis": "nrv", "appraiser": "Savills"}, ["basis", "appraiser"]),
])
def test_the_total_keeps_why_the_value_per_share_was_not_used(changes, why):
    assert re_.price_nav(merlin_nav(**changes), 2025, at_price()).detail["per_share_unused"] == why


def test_the_minorities_and_a_known_split_are_causes_too():
    assert re_.price_nav(merlin_nav(holders="all"), 2025, at_price()).detail["per_share_unused"] == [
        "minorities"]
    split = re_.price_nav(merlin_nav(), 2025, at_price(guard="share_count_check:jump"))
    assert split.detail["per_share_unused"] == ["split"]
    assert "per_share_unused" not in re_.price_nav(merlin_nav(per_share=None), 2025, at_price()).detail


def test_the_total_beside_the_value_per_share_says_how_many_shares_it_implies():
    detail = re_.price_nav(merlin_nav(), 2025, at_price()).detail
    assert D(detail["total"]["shares"]).quantize(D("1")) == D(563_802_083)  # 8,660 M / 15.36
    assert D(detail["count"]) == D(619_200_000)
