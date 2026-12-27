"""The FFO of a property owner and of a mixed company (spec of 2026-12-27): the profit of the parent without
what is not the year's rents, costs, interest or tax. The figures are those of the hand test, from the annex
of the spec."""

from __future__ import annotations

from decimal import Decimal

import pytest
from metric_support import C, facts_of
from realestate_support import MIXED, MIXED_SWAPPED, OWNER, entry, printed

from valor import reasons
from valor.calc import Grid
from valor.metrics import ffo
from valor.metrics import market as mk
from valor.metrics import real_estate as re_
from valor.model import Status
from valor.reasons import cell_text, explain, name_es

D = Decimal

# ---------------------------------------------------------------- the companies of the hand test

# year -> measure -> (effect, figure); a figure of money in thousands (Castellum prints SEK millions)
MERLIN = {
    2025: {"fair_value_change": ("raises", 493_846), "disposal_and_bargain_gains": ("raises", 9_313),
           "impairments": ("absent", None), "financial_value_change": ("lowers", 7_264),
           "tax_on_adjustments": ("lowers", 19_806), "jv_adjustments": ("raises", 12_147),
           "hybrid_coupon": ("absent", None), "trading_margin": ("absent", None),
           "epra_earnings": (None, 297_235), "company_ffo": (None, 326_677),
           "shareholder_distributions": (None, 236_381)},
    2024: {"fair_value_change": ("lowers", 1_067), "disposal_and_bargain_gains": ("raises", 5_351),
           "impairments": ("absent", None), "financial_value_change": ("lowers", 1_076),
           "tax_on_adjustments": ("lowers", 5_907), "jv_adjustments": ("lowers", 6_326),
           "hybrid_coupon": ("absent", None), "trading_margin": ("absent", None),
           "epra_earnings": (None, 294_825), "company_ffo": (None, 310_833),
           "shareholder_distributions": (None, 213_676)}}
MERLIN_SHARES = {2025: 562_702_000, 2024: 509_857_000}
MERLIN_LINES = {
    "net_profit_attrib": {2024: 283_759_000, 2025: 786_129_000},
    "total_equity": {2024: 7_000_000_000, 2025: 7_500_000_000},
    "equity_attrib": {2024: 7_000_000_000, 2025: 7_500_000_000},
    "associates_investments": {2024: 400_000_000, 2025: 500_000_000},
    "inventories": {2024: 54_005_000, 2025: 55_630_000},
    "income_tax": {2024: 7_000_000, 2025: 23_000_000},
}
COLONIAL = {
    2025: {"fair_value_change": ("raises", 132_705), "disposal_and_bargain_gains": ("raises", 2_571),
           "impairments": ("lowers", 2_886), "financial_value_change": ("lowers", 6_000),
           "tax_on_adjustments": ("raises", 27_000), "jv_adjustments": ("raises", 1_000),
           "minority_adjustments": ("lowers", 9_000), "hybrid_coupon": ("absent", None),
           "epra_earnings": (None, 199_000), "company_ffo": (None, 211_000),
           "shareholder_distributions": (None, 183_472)},
    2024: {"fair_value_change": ("raises", 102_399), "disposal_and_bargain_gains": ("raises", 15_063),
           "impairments": ("lowers", 1_343), "financial_value_change": ("lowers", 3_000),
           "tax_on_adjustments": ("raises", 37_000), "jv_adjustments": ("raises", 1_000),
           "minority_adjustments": ("lowers", 45_000), "hybrid_coupon": ("absent", None),
           "trading_sales": (None, 106_835), "trading_cost": (None, 92_344),
           "epra_earnings": (None, 188_000), "company_ffo": (None, 193_000),
           "shareholder_distributions": (None, 143_609)}}
COLONIAL_SHARES = {2025: 615_452_000, 2024: 576_863_000}
COLONIAL_LINES = {
    "net_profit_attrib": {2023: -1_018_973_000, 2024: 307_395_000, 2025: 344_449_000},
    "total_equity": {2024: 6_725_857_000, 2025: 6_851_393_000},
    "minorities_bs": {2024: 1_048_537_000, 2025: 978_348_000},
    "associates_investments": {2024: 100_000_000, 2025: 100_000_000},
    "inventories": {2023: 94_677_000, 2024: 0},  # 2025 has no fact
}
CASTELLUM = {
    2025: {"fair_value_change": ("lowers", 2_450_000), "disposal_and_bargain_gains": ("absent", None),
           "impairments": ("lowers", 145_000), "financial_value_change": ("lowers", 945_000),
           "tax_on_adjustments": ("lowers", 139_000), "jv_adjustments": ("raises", 268_000),
           "hybrid_coupon": ("raises", 349_000), "trading_margin": ("absent", None),
           "epra_earnings": (None, 4_408_000)},
    2024: {"fair_value_change": ("lowers", 1_627_000), "disposal_and_bargain_gains": ("absent", None),
           "impairments": ("lowers", 193_000), "financial_value_change": ("raises", 451_000),
           "tax_on_adjustments": ("lowers", 232_000), "jv_adjustments": ("lowers", 689_000),
           "hybrid_coupon": ("raises", 351_000), "trading_margin": ("absent", None),
           "epra_earnings": (None, 4_590_000)}}
CASTELLUM_SHARES = {2025: 492_229_000, 2024: 492_515_000}
CASTELLUM_LINES = {  # 2023 is stored, so that the year before 2024 is known to hold no buildings
    "net_profit_attrib": {2023: 1, 2024: 2_357_000_000, 2025: 938_000_000},
    "total_equity": {2024: 75_000_000_000, 2025: 75_000_000_000},
    "equity_attrib": {2024: 75_000_000_000, 2025: 75_000_000_000},
    "associates_investments": {2024: 10_000_000_000, 2025: 10_000_000_000},
}
INSUR = {
    2025: {"fair_value_change": ("raises", 14_322), "disposal_and_bargain_gains": ("raises", 96),
           "impairments": ("absent", None), "financial_value_change": ("raises", 22),
           "tax_on_adjustments": ("lowers", 4_918), "jv_adjustments": ("absent", None),
           "hybrid_coupon": ("absent", None)},
    2024: {"fair_value_change": ("raises", 8_587), "disposal_and_bargain_gains": ("lowers", 406),
           "impairments": ("absent", None), "financial_value_change": ("raises", 92),
           "tax_on_adjustments": ("lowers", 1_411), "jv_adjustments": ("absent", None),
           "hybrid_coupon": ("absent", None)}}
INSUR_SHARES = {2025: 18_335_482, 2024: 18_420_963}
INSUR_LINES = {
    "net_profit_attrib": {2024: 24_771_000, 2025: 39_330_000},
    "total_equity": {2024: 252_356_000, 2025: 279_029_000},
    "minorities_bs": {2024: 3_541_000, 2025: 3_723_000},
    "associates_investments": {2024: 50_000_000, 2025: 50_000_000},
    "inventories": {2024: 229_101_000, 2025: 160_842_000},
}
COMPANIES = {"merlin": (MERLIN, MERLIN_SHARES, MERLIN_LINES, OWNER),
             "colonial": (COLONIAL, COLONIAL_SHARES, COLONIAL_LINES, OWNER),
             "castellum": (CASTELLUM, CASTELLUM_SHARES, CASTELLUM_LINES, OWNER),
             "insur": (INSUR, INSUR_SHARES, INSUR_LINES, MIXED)}


def entries(records, shares):
    found = [entry(measure, year, figure, effect=effect)
             for year, measures in records.items() for measure, (effect, figure) in measures.items()]
    return found + [entry("diluted_shares", year, value=count) for year, count in shares.items()]


def market(cap=1_000_000_000):
    value = mk.Val("market_cap", D(cap), Status.OFFICIAL)
    return mk.Market(value, value, value, None, None)


def grid_of(name, *, without=(), add=(), lines=None, kind=None, years=None):
    """``without``: (measure, year) not recorded. ``lines``: chart lines replaced or, with None, removed."""
    records, shares, base, own_kind = COMPANIES[name]
    held = [e for e in entries(records, shares) if (e["measure"], e["fiscal_year"]) not in without]
    held = [e for e in held if (e["measure"], e["fiscal_year"]) not in
            {(a["measure"], a["fiscal_year"]) for a in add}]
    found = {k: v for k, v in {**base, **(lines or {})}.items() if v is not None}
    return Grid(facts_of(found, years=years), kind=kind or own_kind, printed=printed(*held, *add))


def of(name, *, cap=1_000_000_000, **changes):
    g = grid_of(name, **changes)
    return ffo.block(g, g.years, market(cap))


def cell(found, series, year=2025):
    return found["series"][series][str(year)]


def value(found, series, year=2025):
    got = cell(found, series, year)
    assert got["value"] is not None, (series, year, got)
    return got["value"]


def reason(found, series, year=2025):
    got = cell(found, series, year)
    assert got["value"] is None, (series, year, got)
    return got["reason"]


def percent(found, series, year=2025, places=2):
    return (value(found, series, year) * 100).quantize(D(1).scaleb(-places))


# ---------------------------------------------------------------- the eight columns of the hand test

@pytest.mark.parametrize("company, year, expected", [
    ("merlin", 2025, 297_893), ("merlin", 2024, 292_784), ("colonial", 2025, 199_059),
    ("colonial", 2024, 186_785), ("castellum", 2025, 4_000_000), ("castellum", 2024, 4_296_000),
    ("insur", 2025, 29_808), ("insur", 2024, 17_909)])
def test_the_ffo_of_the_hand_test(company, year, expected):
    assert value(of(company), "ffo", year) == D(expected) * 1000


@pytest.mark.parametrize("company, year, amount, share", [
    ("merlin", 2025, 658, "0.22"), ("merlin", 2024, -2_041, "-0.69"), ("colonial", 2025, 59, "0.03"),
    ("colonial", 2024, -1_215, "-0.65"), ("castellum", 2025, -408_000, "-9.26"),
    ("castellum", 2024, -294_000, "-6.41")])
def test_ours_against_the_epra_earnings(company, year, amount, share):
    found = of(company)
    assert value(found, "vs_epra", year) == D(amount) * 1000
    assert percent(found, "vs_epra_pct", year) == D(share)


@pytest.mark.parametrize("company, year, amount, share, added", [
    ("merlin", 2025, -28_784, "-8.81", 29_442), ("merlin", 2024, -18_049, "-5.81", 16_008),
    ("colonial", 2025, -11_941, "-5.66", 12_000), ("colonial", 2024, -6_215, "-3.22", 5_000)])
def test_ours_against_the_figure_of_the_company_and_what_it_adds(company, year, amount, share, added):
    found = of(company)
    assert value(found, "vs_company", year) == D(amount) * 1000
    assert percent(found, "vs_company_pct", year) == D(share)
    assert value(found, "company_over_epra", year) == D(added) * 1000


@pytest.mark.parametrize("company, year, expected", [
    ("merlin", 2025, "0.5294"), ("merlin", 2024, "0.5742"), ("colonial", 2025, "0.3234"),
    ("colonial", 2024, "0.3238"), ("castellum", 2025, "8.1263"), ("castellum", 2024, "8.7226"),
    ("insur", 2025, "1.6257"), ("insur", 2024, "0.9722")])
def test_per_share_over_the_recorded_diluted_shares(company, year, expected):
    assert value(of(company), "ffo_per_share", year).quantize(D("0.0001")) == D(expected)


def test_each_term_is_what_it_adds_to_the_profit_and_the_column_adds_up():
    found = of("merlin")
    assert value(found, "profit") == 786_129_000
    added = {"fair_value_change": -493_846, "disposal_and_bargain_gains": -9_313, "impairments": 0,
             "financial_value_change": 7_264, "tax_on_adjustments": 19_806, "jv_adjustments": -12_147,
             "minority_adjustments": 0, "hybrid_coupon": 0, "trading_margin": 0}
    assert {name: value(found, name) / 1000 for name in added} == added
    assert value(found, "profit") + sum(value(found, name) for name in added) == value(found, "ffo")


def test_the_figure_is_half_checked_and_a_judgement():
    got = cell(of("merlin"), "ffo")
    assert got["status"] == str(Status.PDF_CHECKED_PARTIAL) and got["mark"]
    assert "printed_measure" in got["notes"]


@pytest.mark.parametrize("company, year, expected", [("merlin", 2025, 3_194), ("colonial", 2024, 38_000)])
def test_the_tax_left_inside(company, year, expected):
    lines = {"income_tax": {2024: 1_000_000, 2025: 1_000_000}} if company == "colonial" else None
    assert value(of(company, lines=lines), "ffo_tax_inside", year) == D(expected) * 1000


def test_the_tax_left_inside_is_a_gap_without_the_tag_and_stops_nothing():
    found = of("merlin", lines={"income_tax": None})
    assert "income_tax" in reason(found, "ffo_tax_inside")
    assert value(found, "ffo") == 297_893_000


def test_a_recurring_profit_of_100_with_a_revaluation_its_tax_and_minorities_gives_100():
    """100 of rents after costs; 50 of revaluation, 12.5 of deferred tax on it and 7.5 of it that is the
    minorities': the profit of the parent is 130."""
    rows = {"fair_value_change": ("raises", 50), "disposal_and_bargain_gains": ("absent", None),
            "impairments": ("absent", None), "financial_value_change": ("absent", None),
            "tax_on_adjustments": ("lowers", "12.5"), "minority_adjustments": ("lowers", "7.5"),
            "hybrid_coupon": ("absent", None), "trading_margin": ("absent", None)}
    g = Grid(facts_of({"net_profit_attrib": {2025: 130_000}, "total_equity": {2025: 1_000_000},
                       "minorities_bs": {2025: 100_000}, "associates_investments": {2025: 0},
                       "associates_share": {2025: 0}}),
             kind=OWNER, printed=printed(*(entry(m, 2025, f, effect=e) for m, (e, f) in rows.items())))
    assert value(ffo.block(g, [2025], market()), "ffo") == 100_000


# ---------------------------------------------------------------- the gaps

NEEDED = ["fair_value_change", "disposal_and_bargain_gains", "impairments", "financial_value_change",
          "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon", "trading_sales",
          "trading_cost"]


@pytest.mark.parametrize("measure", NEEDED)
def test_without_a_needed_term_the_ffo_is_a_gap_that_names_it(measure):
    found = of("colonial", without={(measure, 2024)})
    for series in ("ffo", "ffo_per_share", "vs_epra", "vs_company"):
        assert f"item_not_recorded:{measure}" in reason(found, series, 2024), series
    said, _ = cell_text(reason(found, "ffo", 2024))
    # ``impairments`` is also a chart line, of the cash flow: the hole is named as the term of the FFO
    name = "ffo_impairments" if measure == "impairments" else measure
    assert said.startswith(f"falta «{name_es(name)}»") and "sin copiar del informe" in said
    assert name_es(name) != name
    assert value(found, "company_over_epra", 2024) == 5_000_000  # the company's figures stand alone


def test_without_the_margin_the_gap_names_it_and_its_other_form():
    found = of("merlin", without={("trading_margin", 2025)})
    assert "item_not_recorded:trading_margin" in reason(found, "ffo")
    said, _ = cell_text(reason(found, "ffo"))
    assert "ventas y su coste" in said
    both = of("colonial", without={("trading_sales", 2024), ("trading_cost", 2024)})
    assert "item_not_recorded:trading_margin" in reason(both, "ffo", 2024)


def test_no_partial_sum_is_shown_as_the_ffo():
    found = of("merlin", without={("jv_adjustments", 2025)})
    assert cell(found, "ffo")["value"] is None and cell(found, "vs_epra")["value"] is None
    assert value(found, "fair_value_change") == -493_846_000  # each term that is there is still said
    assert "item_not_recorded:jv_adjustments" in reason(found, "jv_adjustments")


@pytest.mark.parametrize("form", [("trading_margin",), ("trading_sales",)])
def test_a_margin_recorded_in_two_forms_is_a_gap(form):
    more = {"trading_margin": entry("trading_margin", 2024, 14_491, effect="raises"),
            "trading_sales": entry("trading_sales", 2025, 10)}
    added = [more[m] for m in form]
    if form == ("trading_sales",):
        found = of("merlin", add=added)
        year = 2025
    else:
        found = of("colonial", add=added)
        year = 2024
    assert reason(found, "ffo", year).endswith("(trading_margin_twice)")
    assert explain("trading_margin_twice") is not None


def test_a_margin_recorded_whole_counts_as_the_pair():
    found = of("colonial", without={("trading_sales", 2024), ("trading_cost", 2024)},
               add=[entry("trading_margin", 2024, 14_491, effect="raises")])
    assert value(found, "trading_margin", 2024) == -14_491_000
    assert value(found, "ffo", 2024) == 186_785_000


def test_a_change_of_value_recorded_as_absent_says_the_property_may_be_at_cost():
    found = of("merlin", add=[entry("fair_value_change", 2025, effect="absent")])
    assert reason(found, "ffo").endswith("(valuation_basis_not_shown)")


def test_the_profit_is_the_consolidated_one_only_where_the_accounts_show_no_minorities():
    lines = {"net_profit_attrib": None, "net_profit": {2024: 283_759_000, 2025: 786_129_000}}
    assert value(of("merlin", lines=lines), "ffo") == 297_893_000
    for equity in ({"equity_attrib": {2024: 1, 2025: 1}},  # the parent's is not the total
                   {"equity_attrib": None, "total_equity": None}):  # nothing says
        found = of("merlin", lines={**lines, **equity})
        assert "net_profit_attrib" in reason(found, "ffo"), equity


# ---------------------------------------------------------------- the terms that are not always asked

CONFLICT = C(None, Status.CONFLICT, reason="conflict:twins")


def minorities(part):
    return {"total_equity": {2024: 1_000_000, 2025: 1_000_000}, "equity_attrib": None,
            "minorities_bs": {2024: part, 2025: part}}


def in_parent(found, year=2025):
    return [n for n in cell(found, "minority_adjustments", year).get("notes", [])
            if n.startswith("ffo_minorities_in_parent")]


@pytest.mark.parametrize("part, share", [(50_000, "5,0 %"), (13_449, "1,3 %"), (-40_000, "4,0 %")])
def test_minorities_up_to_five_percent_are_charged_to_the_parent(part, share):
    found = of("merlin", lines=minorities(part))
    assert value(found, "ffo") == 297_893_000 and value(found, "minority_adjustments") == 0
    note, = in_parent(found)
    assert note in cell(found, "ffo")["notes"]
    assert cell_text(note)[0] == (f"los socios minoritarios tienen el {share} del patrimonio, no más del "
                                  "5 %: todo el ajuste se carga a la matriz")
    assert explain(note) is not None and reasons._family(note).note


def test_a_balance_with_no_minorities_says_nothing_of_them():
    found = of("merlin", lines=minorities(0))
    assert value(found, "ffo") == 297_893_000 and in_parent(found) == []


@pytest.mark.parametrize("lines", [
    {"total_equity": None, "equity_attrib": None},
    {"equity_attrib": None},  # the total alone says nothing of who holds it
    {"equity_attrib": None, "minorities_bs": {2024: CONFLICT, 2025: CONFLICT}}])
def test_minorities_the_accounts_do_not_show_are_a_gap(lines):
    found = of("merlin", lines=lines)
    assert "item_not_recorded:minority_adjustments" in reason(found, "ffo")
    recorded = of("merlin", lines=lines, add=[entry("minority_adjustments", 2025, effect="absent")])
    assert value(recorded, "ffo") == 297_893_000


def test_colonial_without_the_minorities_tag_and_without_their_part_is_a_gap():
    found = of("colonial", lines={"minorities_bs": None}, without={("minority_adjustments", 2024)})
    assert "item_not_recorded:minority_adjustments" in reason(found, "ffo", 2024)


def test_a_consolidated_profit_equal_to_the_attributable_one_shows_no_minorities():
    unknown = {"equity_attrib": None}
    profit = {2024: 283_759_000, 2025: 786_129_000}
    found = of("merlin", lines={**unknown, "net_profit": profit})
    assert value(found, "ffo") == 297_893_000 and value(found, "minority_adjustments") == 0
    assert in_parent(found) == []
    for other in ({2024: 283_759_000, 2025: 787_129_000}, {2024: 283_759_000, 2025: CONFLICT}):
        found = of("merlin", lines={**unknown, "net_profit": other})
        assert "item_not_recorded:minority_adjustments" in reason(found, "ffo"), other


# Colonial 2025 with the minorities bought out during the year: none at the close, 9 million of profit theirs
BOUGHT_OUT = {"minorities_bs": {2024: 1_048_537_000, 2025: 0},
              "net_profit": {2024: 300_000_000, 2025: 353_449_000}}


def test_minorities_bought_out_during_the_year_are_still_asked():
    found = of("colonial", lines=BOUGHT_OUT, without={("minority_adjustments", 2025)})
    assert "item_not_recorded:minority_adjustments" in reason(found, "ffo")  # not 190,059 with no word
    assert in_parent(found) == []
    assert found["market"]["payout_ffo"]["value"] is None
    assert value(of("colonial", lines=BOUGHT_OUT), "ffo") == 199_059_000  # recorded, it is taken


@pytest.mark.parametrize("consolidated", [786_000_000, 786_129_400])
def test_two_profits_apart_by_the_rounding_of_the_filer_are_the_same(consolidated):
    lines = {"net_profit": {2024: 283_759_000, 2025: consolidated}}
    for balance in (minorities(0), {"equity_attrib": None}):
        found = of("merlin", lines={**balance, **lines})
        assert value(found, "ffo") == 297_893_000 and value(found, "minority_adjustments") == 0, balance
        assert in_parent(found) == []


def test_minorities_over_five_percent_need_their_part():
    found = of("merlin", lines=minorities(50_001))
    assert "item_not_recorded:minority_adjustments" in reason(found, "ffo")
    recorded = of("merlin", lines=minorities(1), add=[entry("minority_adjustments", 2025, 5,
                                                             effect="lowers")])
    assert value(recorded, "ffo") == 297_898_000  # recorded, it is taken whatever the size
    assert "ffo_minorities_in_parent" not in cell(recorded, "ffo")["notes"]


NO_JV_RECORD = {("jv_adjustments", 2025)}


@pytest.mark.parametrize("balance, share", [
    (None, None), (CONFLICT, None), (500_000_000, None), (500_000_000, 0),
    (0, 1), (0, -1), (0, CONFLICT), (CONFLICT, 0), (None, 0)])
def test_the_joint_ventures_are_asked_unless_the_accounts_show_none(balance, share):
    lines = {"associates_investments": {2025: balance}, "associates_share": {2025: share}}
    found = of("merlin", lines=lines, without=NO_JV_RECORD,
               add=[entry("jv_result_in_operating_result", 2025, effect="absent")])
    assert "item_not_recorded:jv_adjustments" in reason(found, "ffo")
    assert value(of("merlin", lines=lines), "ffo") == 297_893_000  # recorded, it is taken


@pytest.mark.parametrize("share", [None, 0])
def test_no_joint_ventures_where_their_balance_is_tagged_zero(share):
    lines = {"associates_investments": {2024: 0, 2025: 0}, "associates_share": {2025: share}}
    found = of("merlin", lines=lines, without=NO_JV_RECORD)
    assert value(found, "ffo") == 310_040_000 and value(found, "jv_adjustments") == 0
    assert "ffo_no_associates" in cell(found, "jv_adjustments")["notes"]
    assert value(of("merlin", lines=lines), "ffo") == 297_893_000  # recorded, it is taken


@pytest.mark.parametrize("before", [400_000_000, None, CONFLICT])
def test_associates_sold_during_the_year_are_asked_without_a_tagged_result(before):
    lines = {"associates_investments": {2024: before, 2025: 0}}
    found = of("merlin", lines=lines, without=NO_JV_RECORD)
    assert "item_not_recorded:jv_adjustments" in reason(found, "ffo")
    # a result in conflict is not an untagged one: asked even with both closes at 0
    conflict = {"associates_investments": {2024: 0, 2025: 0}, "associates_share": {2025: CONFLICT}}
    assert "item_not_recorded:jv_adjustments" in reason(of("merlin", lines=conflict, without=NO_JV_RECORD),
                                                        "ffo")
    # a result of the year tagged 0 says there was nothing, whatever the close before
    found = of("merlin", lines={**lines, "associates_share": {2025: 0}}, without=NO_JV_RECORD)
    assert value(found, "ffo") == 310_040_000


@pytest.mark.parametrize("effect", ["raises", "lowers"])
def test_a_result_of_joint_ventures_inside_the_operating_one_asks_for_the_adjustment(effect):
    lines = {"associates_investments": {2024: 0, 2025: 0}, "associates_share": {2025: 0}}
    found = of("merlin", lines=lines, without=NO_JV_RECORD,
               add=[entry("jv_result_in_operating_result", 2025, 100, effect=effect)])
    assert "item_not_recorded:jv_adjustments" in reason(found, "ffo")
    found = of("merlin", lines=lines, without=NO_JV_RECORD,
               add=[entry("jv_result_in_operating_result", 2025, effect="absent")])
    assert value(found, "ffo") == 310_040_000


def test_the_associates_looked_at_are_those_of_the_year_of_the_column():
    lines = {"associates_investments": {2024: 0, 2025: 500_000_000}, "associates_share": {2024: 0}}
    found = of("merlin", lines=lines, without={("jv_adjustments", 2024), ("jv_adjustments", 2025)})
    assert value(found, "jv_adjustments", 2024) == 0
    assert "item_not_recorded:jv_adjustments" in reason(found, "jv_adjustments", 2025)


def test_the_margin_is_asked_with_inventories_at_either_close():
    assert value(of("colonial"), "trading_margin", 2025) == 0  # 2024 closes at 0 and 2025 has no fact
    assert "ffo_no_trading" in cell(of("colonial"), "trading_margin", 2025)["notes"]
    # 2024 closes at 0 and 2023 did not: without the sales and the cost, a gap
    found = of("colonial", without={("trading_sales", 2024), ("trading_cost", 2024)})
    assert "item_not_recorded:trading_margin" in reason(found, "ffo", 2024)
    gone = of("colonial", lines={"inventories": {2023: 0, 2024: 0}},
              without={("trading_sales", 2024), ("trading_cost", 2024)})
    assert value(gone, "ffo", 2024) == 201_276_000


NO_TRADING_RECORD = {("trading_sales", 2024), ("trading_cost", 2024)}


@pytest.mark.parametrize("inventories", [
    None,  # no line at all
    {2023: None, 2024: 0},  # the close before is not tagged
    {2023: CONFLICT, 2024: 0},
    {2023: 0, 2024: CONFLICT},
    {2023: 0, 2024: 1},
    {2023: 0, 2024: -1}])
def test_the_margin_is_asked_unless_the_closes_show_no_buildings(inventories):
    found = of("colonial", lines={"inventories": inventories}, without=NO_TRADING_RECORD)
    assert "item_not_recorded:trading_margin" in reason(found, "ffo", 2024)


@pytest.mark.parametrize("inventories", [{2023: 0, 2024: 0}, {2023: 0, 2024: None}])
def test_no_margin_is_asked_after_a_close_tagged_zero(inventories):
    found = of("colonial", lines={"inventories": inventories}, without=NO_TRADING_RECORD)
    assert value(found, "ffo", 2024) == 201_276_000
    assert "ffo_no_trading" in cell(found, "trading_margin", 2024)["notes"]
    # the note claims no more than what was seen: a zero of the close itself may not be there
    assert explain("ffo_no_trading") == (
        "existencias a cero al cierre del año anterior y ninguna distinta de cero etiquetada al cierre de "
        "este: no se pide el margen de edificios vendidos")


def test_the_margin_is_asked_when_no_earlier_year_is_stored():
    found = of("merlin", lines={"inventories": {2024: 0, 2025: 0}},
               without={("trading_margin", 2024), ("trading_margin", 2025)})
    assert "item_not_recorded:trading_margin" in reason(found, "ffo", 2024)  # the first stored year
    assert value(found, "ffo", 2025) == 297_893_000


@pytest.mark.parametrize("kind", [MIXED, MIXED_SWAPPED])
def test_a_mixed_company_is_never_asked_for_the_margin_and_has_no_multiples(kind):
    found = of("insur", kind=kind, add=[entry("trading_margin", 2025, 100, effect="raises")])
    assert value(found, "ffo") == 29_808_000  # even recorded: the development is its business
    assert "trading_margin" not in found["series"] and found["market"] == {}


# ---------------------------------------------------------------- differences, multiples, years

@pytest.mark.parametrize("theirs", [0, -100])
def test_no_percentage_on_a_base_of_zero_or_below(theirs):
    base = entry("epra_earnings", 2025, theirs) if theirs else entry("epra_earnings", 2025, value=0)
    found = of("merlin", add=[base])
    assert value(found, "vs_epra") == 297_893_000 - theirs * 1000
    assert reason(found, "vs_epra_pct") == "denominator<=0:epra_earnings"


def test_without_a_figure_of_the_company_there_is_no_difference():
    found = of("merlin", without={("epra_earnings", 2025), ("company_ffo", 2025)})
    assert value(found, "ffo") == 297_893_000
    assert "measure_not_recorded:epra_earnings" in reason(found, "vs_epra")
    assert "measure_not_recorded:company_ffo" in reason(found, "vs_company")
    assert cell(found, "company_over_epra")["value"] is None


def test_per_share_only_with_the_diluted_shares_of_that_year():
    found = of("merlin", without={("diluted_shares", 2025)})
    assert "measure_not_recorded:diluted_shares" in reason(found, "ffo_per_share")
    assert value(found, "ffo_per_share", 2024) > 0


def test_price_and_payout_over_the_ffo_of_the_last_year():
    found = of("merlin", cap=D("563724899") * D("12.43"))
    assert found["market"]["price_ffo"]["value"].quantize(D("0.1")) == D("23.5")
    assert (found["market"]["payout_ffo"]["value"] * 100).quantize(D("0.1")) == D("79.4")
    assert set(found["market"]) == {"price_ffo", "payout_ffo"}
    colonial = of("colonial")["market"]["payout_ffo"]["value"]
    assert (colonial * 100).quantize(D("0.1")) == D("92.2")


@pytest.mark.parametrize("profit", [488_236_000, 0])  # FFO of 0, and below it
def test_a_zero_or_negative_ffo_gives_no_multiple(profit):
    lines = {"net_profit_attrib": {2024: 283_759_000, 2025: profit}}
    found = of("merlin", lines=lines)
    assert value(found, "ffo") == profit - 488_236_000
    for name in ("price_ffo", "payout_ffo"):
        assert found["market"][name]["value"] is None
        assert cell_text(found["market"][name]["reason"])[0] == (
            "no significativa: «FFO, calculado» es cero o negativo")


def test_a_gap_of_the_ffo_is_a_gap_of_its_multiples():
    found = of("merlin", without={("impairments", 2025)})
    assert "item_not_recorded:impairments" in found["market"]["price_ffo"]["reason"]


def years_grid(complete, stored=range(2018, 2026)):
    rows = ("fair_value_change", "disposal_and_bargain_gains", "impairments", "financial_value_change",
            "tax_on_adjustments", "hybrid_coupon", "trading_margin")
    held = [entry(m, y, 1, effect="raises") for y in complete for m in rows]
    # no minorities and no joint ventures, as the balance shows them
    lines = {line: {y: value for y in stored} for line, value in (
        ("net_profit_attrib", 100_000), ("associates_investments", 0), ("associates_share", 0),
        ("total_equity", 1_000_000),
        ("equity_attrib", 1_000_000))}
    g = Grid(facts_of(lines), kind=OWNER, printed=printed(*held))
    return ffo.block(g, list(stored), market())


@pytest.mark.parametrize("complete, years, skipped", [
    ([2025, 2024], [2024, 2025], []),
    ([], [2024, 2025], []),  # the two last always, with their gaps
    ([2025, 2024, 2023, 2022, 2021, 2020, 2019], [2021, 2022, 2023, 2024, 2025], []),
    ([2025, 2024, 2022, 2021, 2020, 2019], [2020, 2021, 2022, 2024, 2025], [2023]),
    ([2025, 2021, 2018], [2018, 2021, 2024, 2025], [2019, 2020, 2022, 2023])])
def test_the_years_of_the_table(complete, years, skipped):
    found = years_grid(complete)
    assert found["years"] == [str(y) for y in years] and found["skipped"] == skipped


def test_one_stored_year_is_one_column():
    assert years_grid([2025], stored=[2025])["years"] == ["2025"]


# ---------------------------------------------------------------- the block and the words

def test_the_block_of_a_property_company_holds_it():
    g = grid_of("merlin", lines={**{line: {2024: 1, 2025: 1} for line in (
        "ebit", "da_total", "pretax_profit", "interest_expense_debt", "cash", "dividends_paid")}})
    found = re_.block(g, g.years, market())
    assert found["ffo"]["series"]["ffo"]["2025"]["value"] == 297_893_000


def test_the_notes_of_the_ffo_are_translated():
    for code in ("ffo_minorities_in_parent", "ffo_no_associates", "ffo_no_trading"):
        assert explain(code) is not None and reasons._family(code).note, code


def test_minorities_gone_during_the_year_with_no_two_profits_to_compare_are_asked_for():
    """None at the close, some at the close before, and the accounts do not say whose the profit is."""
    lines = {"equity_attrib": None, "minorities_bs": {2024: 1_000_000_000, 2025: 0}, "net_profit": None}
    found = of("merlin", lines=lines)
    assert "item_not_recorded:minority_adjustments" in reason(found, "ffo")
    kept = of("merlin", lines={**lines, "minorities_bs": {2024: 0, 2025: 0}})
    assert value(kept, "ffo") == 297_893_000


def test_the_consolidated_profit_is_not_the_parents_when_the_minorities_left_during_the_year():
    lines = {"equity_attrib": None, "net_profit_attrib": None,
             "net_profit": {2024: 283_758_000, 2025: 786_129_000}}
    found = of("merlin", lines={**lines, "minorities_bs": {2024: 1_000_000_000, 2025: 0}})
    assert cell(found, "profit", 2025)["value"] is None
    assert value(of("merlin", lines={**lines, "minorities_bs": {2024: 0, 2025: 0}}), "profit") == 786_129_000
