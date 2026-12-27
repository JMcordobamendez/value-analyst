"""The traps of the spec's acceptance that the three banks do not spring by themselves. In each the right
answer is a gap or a note, never a zero."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D

import pytest
from bank_support import BANK, bank_grid, lines, record, records, tagged
from metric_support import C, facts_of
from realestate_support import printed

from valor import banktags
from valor.banktags import HELD_FOR_SALE
from valor.breaks import BREAKS
from valor.calc import Grid
from valor.metrics import bank, equity
from valor.metrics import market as mk
from valor.model import Status
from valor.printed import catalogue, cross_checks
from valor.reasons import cell_sentence, explain, name_es

PERIMETER_2025 = {"id": "perimeter", "first_fiscal_year": 2025, "lines": [], "cut": True, "every_total": True,
                  "evidence": "basis reading 1"}


def without(*names):
    return bank_grid(entries=records(without=names))


@pytest.mark.parametrize(("name", "gap"), [
    ("hybrid_capital", "hybrid_capital_not_answered"), ("hybrid_coupon", "hybrid_coupon_not_answered")])
def test_principal_and_coupon_unanswered_are_two_gaps(name, gap):
    got = bank.rote(without((name, 2025)), 2025)
    assert got.value is None and gap in got.reason, got


def test_a_dividend_tag_never_stands_in_for_the_record():
    g = without(("dividends_paid", 2025))
    for name in ("payout", "tbv_growth_with_dividends"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "dividends_paid_not_answered" in got.reason, got


def test_minorities_are_not_the_owners_equity():
    plain = bank.tangible_equity(bank_grid(), 2025).value
    held = bank_grid(chart_lines=lines(minorities_bs=[C(None), C(0), D(1_000_000_000)]))
    assert bank.tangible_equity(held, 2025).value == plain - D(1_000_000_000)


def test_a_tangible_book_under_zero_gives_no_return_and_no_leverage():
    g = bank_grid(chart_lines=lines(other_intangibles=[D(10**13)] * 3))
    for name in ("tangible_equity", "rote", "asset_leverage"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "denominator<=0:tangible_equity" in got.reason, (name, got)


def test_a_year_of_loss_is_a_negative_return_and_no_payout():
    values = [C(None), D(952_971_000), D(-1_000_000_000)]
    g = bank_grid(chart_lines=lines(net_profit_attrib=values))
    assert bank.rote(g, 2025).value < 0
    assert bank.payout(g, 2025).value is None


@pytest.mark.parametrize("name", ["rote", "return_on_assets", "asset_leverage", "net_interest_on_assets",
                                  "cost_of_risk"])
def test_no_average_across_a_merger(name):
    g = bank_grid(events=[PERIMETER_2025])
    got = bank.SERIES[name](g, 2025)
    assert got.value is None and "accounting_break_perimeter:2025" in got.reason, got


def test_the_figures_per_share_stay_across_a_merger():
    g = bank_grid(events=[PERIMETER_2025])
    assert bank.tbv_growth_with_dividends(g, 2025).value is not None


@pytest.mark.parametrize("change", [
    {"id": "restated_basis", "first_fiscal_year": 2025, "lines": ["total_equity"]},
    {"id": "ifrs17", "first_fiscal_year": 2025, "lines": ["total_equity"], "cut": True}])
def test_no_growth_of_the_book_across_a_restatement_of_the_equity(change):
    got = bank.tbv_growth_with_dividends(bank_grid(events=[change]), 2025)
    assert got.value is None and got.reason.endswith(":2025"), got


def test_gross_income_is_never_read_from_revenue():
    raw = tagged()
    for year in raw.values():
        if "GrossProfit" in year:
            year["Revenue"] = year.pop("GrossProfit")
    got = bank.losses_over_margin(bank_grid(raw=raw), 2025)
    assert got.value is None and "measure_not_recorded:gross_income" in got.reason, got


def test_a_figure_the_record_gives_replaces_the_tag():
    g = bank_grid(entries=[*records(), record("gross_income", 2025, thousands=4_000_000)])
    assert bank.figure(g, "gross_income", 2025).value == D(4_000_000_000)
    assert bank.losses_over_margin(g, 2025).value < bank.losses_over_margin(bank_grid(), 2025).value


@pytest.mark.parametrize(("thousands", "said"), [(2_237_092, False), (2_240_000, False), (2_100_000, True)])
def test_a_record_that_differs_from_its_tag_says_so(thousands, said):
    entry = record("net_interest_income", 2025, thousands=thousands)
    assert ("record_differs_from_tag" in cross_checks(entry, bank_grid())) is said


def test_a_record_with_no_tag_or_with_a_tag_in_conflict_is_compared_with_nothing():
    entry = record("net_interest_income", 2025, thousands=1)
    for tags in ({}, {"InterestRevenueExpense": "conflict"}):
        assert cross_checks(entry, Grid([], raw={"2025": tags})) == [], tags


def test_the_formula_with_the_perpetual_bonds_inside_equity():
    """FinecoBank 2024 and 2025, thousands (Accounts and Reports 2025): equity and intangibles p. 15, the
    AT1 bonds p. 69, the profit p. 18, the coupon net of tax p. 70. It is refused as a bank (it lives on
    fees); the formula is tested on its figures all the same."""
    chart = {"total_equity": (2_389_312, 2_553_324), "goodwill": (89_602, 89_602),
             "other_intangibles": (35_242, 34_014), "net_profit_attrib": (652_285, 647_041)}
    entries = [*(record("hybrid_capital", year, thousands=500_000) for year in (2024, 2025)),
               record("hybrid_coupon", 2025, thousands=27_200)]
    g = Grid(facts_of({name: [D(v) * 1000 for v in values] for name, values in chart.items()},
                      years=[2024, 2025]), kind=BANK, printed=printed(*entries))
    assert bank.tangible_equity(g, 2025).value == D(1_929_708_000)
    assert bank.rote(g, 2025).value.quantize(D("0.001")) == D("0.336")


@pytest.mark.parametrize(("thousands", "said"), [(356_272, True), (592_239, False)])
def test_in_the_italian_format_the_tagged_costs_are_not_the_costs(thousands, said):
    """FinecoBank 2025: the tagged administrative costs (564,496, p. 285) hold the taxes it recovers from
    its clients, so with the depreciation they make 592,239; the reclassified statement prints 356,272
    (p. 18). The record replaces the tags and says that it differs."""
    raw = {"2025": {"AdministrativeExpense": "564496000",
                    "DepreciationAndAmortisationExpense": "27743000"}}
    entry = record("operating_costs", 2025, thousands=thousands)
    g = bank_grid(entries=[entry], raw=raw)
    assert bank.operating_costs(g, 2025).value == D(thousands) * 1000
    assert bank.operating_costs(bank_grid(entries=[], raw=raw), 2025).value == D(592_239_000)
    assert ("record_differs_from_tag" in cross_checks(entry, g)) is said


def test_own_funds_are_not_the_owners_equity():
    """CaixaBank, millions (tagged notes of 2025): equity 38,526, of which 16 of the minorities; the
    «fondos propios», 38,962, leave out the other comprehensive income, and are what some tag as the owners'
    equity."""
    chart = {"total_equity": [C(38_526)], "minorities_bs": [C(16)], "equity_attrib": [C(38_962)]}
    g = Grid(facts_of(chart, years=[2025]), kind=BANK)
    assert equity.owners_equity(g, 2025).value == D(38_510)
    del chart["minorities_bs"]
    g = Grid(facts_of(chart, years=[2025]), kind=BANK)
    assert equity.owners_equity(g, 2025).reason == equity.MINORITIES_GAP


def with_charges(*parts, year=2025, **said):
    """The bank with the levies of ``year`` replaced."""
    return bank_grid(entries=[*records(without=(("regulatory_charges", year),)),
                              record("regulatory_charges", year, parts=list(parts), **said)])


# place of a charge with no amount: does the ratio with charges say «at least», the one without «at most»
@pytest.mark.parametrize(("place", "least", "most"), [
    ("in_income", True, True), ("in_costs", False, True), ("separate", True, False), ("in_tax", True, False),
    ("in_equity", False, False)])
def test_a_charge_with_no_amount_says_which_way_each_ratio_can_move(place, least, most):
    g = with_charges(("4,335", "in_costs"), (None, place))
    assert (bank.AT_LEAST in bank.efficiency(g, 2025).notes) is least
    assert (bank.AT_MOST in bank.efficiency_without_charges(g, 2025).notes) is most


@pytest.mark.parametrize("amount", ["1,000", None])
def test_a_charge_with_no_place_is_told_and_leaves_the_ratio_without_charges_open(amount):
    g = with_charges(("4,335", "in_income"), (amount, "unknown"))
    got = bank.efficiency(g, 2025)
    assert got.value == bank.efficiency(with_charges(("4,335", "in_income")), 2025).value
    assert bank.AT_LEAST in got.notes
    assert (bank.TOLD_APART in got.notes) is (amount is not None)
    assert bank.efficiency_without_charges(g, 2025).reason == "charge_place_unknown"


def test_a_total_of_levies_with_a_place_outside_the_ratio_is_told_and_not_added():
    g = with_charges(("4,335", "in_income"), ("1,000", "in_equity"))
    alone = with_charges(("4,335", "in_income"))
    assert bank.efficiency(g, 2025).value == bank.efficiency(alone, 2025).value
    notes = bank.efficiency(g, 2025).notes
    assert bank.TOLD_APART in notes and bank.AT_LEAST not in notes


@pytest.mark.parametrize("place", ["separate", "in_tax"])
def test_a_levy_outside_gross_income_is_added_to_the_costs(place):
    apart, inside = with_charges(("10,000", place)), with_charges(("10,000", "in_costs"))
    assert bank.efficiency(apart, 2025).value > bank.efficiency(inside, 2025).value
    costs_without = bank.efficiency_without_charges
    assert costs_without(inside, 2025).value < costs_without(apart, 2025).value


def test_a_year_of_levies_recorded_as_none_adds_nothing():
    entries = [*records(without=(("regulatory_charges", 2025),)),
               record("regulatory_charges", 2025, absent=True)]
    g = bank_grid(entries=entries)
    assert bank.efficiency(g, 2025).value == bank.efficiency_without_charges(g, 2025).value


def test_levies_recorded_without_their_perimeter_are_not_read():
    g = bank_grid(entries=[*records(without=(("regulatory_charges", 2025),)),
                           record("regulatory_charges", 2025, parts=[("1,000", "unknown")], group=False)])
    for formula in (bank.efficiency, bank.efficiency_without_charges):
        got = formula(g, 2025)
        assert got.value is None and "record_without_qualifier:perimeter" in got.reason, got
        assert not got.notes, got


@pytest.mark.parametrize("concept", ["AdministrativeExpense", "DepreciationAndAmortisationExpense"])
def test_a_tagged_cost_below_zero_is_a_gap_not_a_wider_margin(concept):
    """Some file their expenses with a minus: added up as they come, the margin before losses would grow."""
    g = bank_grid(raw=tagged(**{concept: (None, 90_000, -90_000)}))
    got = bank.operating_costs(g, 2025)
    assert got.value is None and got.reason.startswith("bank_tag_sign:"), got
    assert "bank_tag_sign" in bank.losses_over_margin(g, 2025).reason
    assert bank.operating_costs(g, 2024).value is not None


def test_no_return_when_the_profit_would_hold_the_minorities_and_the_equity_would_not():
    """No tag of the owners' profit nor of the minorities' share of it, and minorities in the balance."""
    chart = lines(net_profit_attrib=[C(None)] * 3, net_profit=[C(None), D(10**9), D(10**9)],
                  minorities_bs=[C(None), D(10**8), D(10**8)])
    g = bank_grid(chart_lines=chart)
    for name in ("rote", "return_on_assets", "payout"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "minorities_profit_not_tagged" in got.reason, (name, got)


def test_without_minorities_the_whole_profit_is_the_owners():
    chart = lines(net_profit_attrib=[C(None)] * 3, net_profit=[C(None), D(10**9), D(10**9)],
                  minorities_bs=[C(None), C(0), C(0)])
    assert bank.rote(bank_grid(chart_lines=chart), 2025).value is not None


@pytest.mark.parametrize(("raw", "name", "word"), [
    (tagged(**{HELD_FOR_SALE: (None, None, "conflict")}), "cost_of_risk", "en venta"),
    (tagged(ProfitLossFromDiscontinuedOperations=(None, None, "conflict")), "cost_of_risk", "interrumpid"),
    (tagged(DepositsFromCustomers=(None, None, None)), "loans_to_deposits", "Depósitos"),
    (tagged(DepositsFromCustomers=(None, "conflict", "conflict")), "loans_to_deposits", "Depósitos")])
def test_a_gap_says_which_figure_is_missing(raw, name, word):
    said = cell_sentence(bank.SERIES[name](bank_grid(raw=raw), 2025).reason)
    assert word in said and "anotada" not in said, said


def test_ifrs9_in_the_middle_of_a_series_leaves_one_year_without_a_mean():
    years = [2017, 2018, 2019]
    chart = {"total_assets": [D(1000)] * 3}
    entries = [record(measure, year, thousands=1) for year in years
               for measure in ("customer_loans", "loan_impairment")]
    g = Grid(facts_of(chart, years=years), kind=BANK, printed=printed(*entries))
    assert "first_year_of_standard:2018" in bank.cost_of_risk(g, 2018).reason
    assert bank.cost_of_risk(g, 2019).value == D(1)


def test_an_average_with_a_year_of_assets_missing_is_no_average():
    g = bank_grid(chart_lines=lines(total_assets=[D(10**11), C(None), D(10**11)]))
    for name in ("return_on_assets", "asset_leverage", "net_interest_on_assets"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and "total_assets@2024" in got.reason, (name, got)


def test_a_year_of_loss_is_negative_on_the_assets_and_costs_over_the_margin_give_no_ratio():
    values = [C(None), D(952_971_000), D(-1_000_000_000)]
    g = bank_grid(chart_lines=lines(net_profit_attrib=values),
                  raw=tagged(AdministrativeExpense=(None, 966_269, 4_000_000)))
    assert bank.return_on_assets(g, 2025).value < 0
    assert bank.losses_over_margin(g, 2025).reason == "denominator<=0:margin_before_losses"


def test_costs_are_compared_with_no_other_tag_when_the_first_one_is_in_conflict():
    raw = {"2025": {"AdministrativeExpense": "5000", "DepreciationAndAmortisationExpense": "conflict",
                    "AmortisationExpense": "10"}}
    entry = record("operating_costs", 2025, thousands=1)
    assert cross_checks(entry, Grid([], raw=raw)) == []


def test_nobody_is_told_to_record_the_deposits():
    """No measure records them: the long sentence of the gap says there is no way to copy them by hand."""
    said = explain(bank.loans_to_deposits(bank_grid(raw=tagged(DepositsFromCustomers=(None, None, None))),
                                          2025).reason.partition("(")[2])
    assert "depósitos" in said and "no hay forma de copiarlos" in said, said


def over_the_margin(*parts):
    """Costs of 1,099 millions over a gross income of 1,000: a ratio over 100 %."""
    return bank_grid(entries=[*records(without=(("regulatory_charges", 2025),)),
                              record("regulatory_charges", 2025, parts=list(parts))],
                     raw=tagged(GrossProfit=(None, 2_901_478, 1_000_000)))


@pytest.mark.parametrize("missing_part", [(None, "in_income"), (None, "unknown"), ("1,000", "unknown")])
def test_with_costs_over_the_margin_a_levy_netted_in_income_bounds_nothing(missing_part):
    """(c + L) / (g + L) falls when c > g: «al menos» would be on the wrong side."""
    g = over_the_margin(("4,335", "in_costs"), missing_part)
    got = bank.efficiency(g, 2025)
    assert (got.value, got.reason) == (None, "charge_bound_unknown")


@pytest.mark.parametrize("place", ["separate", "in_tax"])
def test_with_costs_over_the_margin_a_levy_added_to_the_costs_is_still_a_floor(place):
    got = bank.efficiency(over_the_margin(("4,335", "in_costs"), (None, place)), 2025)
    assert got.value > 1 and bank.AT_LEAST in got.notes


def test_with_costs_over_the_margin_and_every_amount_the_ratio_stands():
    got = bank.efficiency(over_the_margin(("4,335", "in_income")), 2025)
    assert got.value > 1 and not {bank.AT_LEAST, bank.AT_MOST} & set(got.notes)


def test_levies_over_the_costs_they_are_said_to_be_in_give_no_negative_ratio():
    g = with_charges(("2,000,000", "in_costs"))
    got = bank.efficiency_without_charges(g, 2025)
    assert (got.value, got.reason) == (None, "charges_over_costs")


def refunded(*parts, raw=None):
    """The levies of 2025 as given; a refund is a part the value subtracts."""
    entry = record("regulatory_charges", 2025, parts=[(f.lstrip("-") if f else f, p) for f, p in parts])
    for part, (figure, _) in zip(entry["printed"], parts, strict=True):
        if figure and figure.startswith("-"):
            part["subtracted"] = True
    return bank_grid(entries=[*records(without=(("regulatory_charges", 2025),)), entry], raw=raw)


@pytest.mark.parametrize("other", [("4,335", "in_income"), (None, "in_tax")])
def test_a_refund_with_no_line_is_not_said_to_be_a_floor(other):
    """Not subtracted from a sum it may belong to, the true ratio would be lower: no «al menos»."""
    got = bank.efficiency(refunded(other, ("-1,000", "unknown")), 2025)
    assert (got.value, got.reason) == (None, "refund_place_unknown")


def test_a_refund_with_its_line_is_subtracted():
    plain = bank.efficiency(refunded(("10,000", "separate")), 2025).value
    less = bank.efficiency(refunded(("10,000", "separate"), ("-4,000", "separate")), 2025)
    assert less.value < plain and not {bank.AT_LEAST, bank.AT_MOST} & set(less.notes)
    assert less.value == bank.efficiency(refunded(("6,000", "separate")), 2025).value


def test_the_weighted_assets_over_the_total_say_they_are_two_perimeters():
    """Capital covers the prudential group and the balance the accounting one (spec of banks, D)."""
    got = bank.rwa_density(bank_grid(), 2025)
    assert got.value is not None and bank.TWO_PERIMETERS in got.notes
    assert bank.TWO_PERIMETERS not in bank.cet1_ratio(bank_grid(), 2025).notes
    assert "contable" in cell_sentence(bank.TWO_PERIMETERS)


def facts_of_the_last_year(g):
    price = mk.Val("price", D(10), Status.OFFICIAL)
    return bank.block(g, [2024, 2025], mk.Market(price, price, price, None, None))["sentences"]


@pytest.mark.parametrize(("figure", "said"), [("8,400", "8400000"), ("-8,400", None)])
def test_only_a_charge_to_equity_is_said_to_be_one(figure, said):
    """A net refund taken to equity is not «N were charged to equity» with a negative N."""
    g = refunded(("4,335", "in_income"), (figure, "in_equity"))
    assert facts_of_the_last_year(g)["equity_charges"] == said


def test_provisions_over_the_bad_loans_cover_more_than_all_of_them():
    entries = [*records(without=(("credit_provisions", 2025),)),
               record("credit_provisions", 2025, thousands=2_500_000, base="loans_and_guarantees")]
    g = bank_grid(entries=entries)
    assert bank.coverage(g, 2025).value > 1
    assert "foreclosed_net" in bank.uncovered_bad_loans(g, 2025).reason  # not answered: never taken as none
    g = bank_grid(entries=[*entries, record("foreclosed_net", 2025, absent=True)])
    assert bank.uncovered_bad_loans(g, 2025).value < 0


def test_capital_under_the_requirement_is_a_negative_headroom():
    entries = [*records(without=(("cet1_requirement", 2025),)), record("cet1_requirement", 2025,
                                                                       percent="14.00")]
    g = bank_grid(entries=entries)
    assert bank.cet1_headroom(g, 2025).value < 0
    assert bank.cet1_headroom_amount(g, 2025).value < 0


# ---- the review of task 4a ---------------------------------------------------------------------------

def test_every_line_a_reason_of_a_bank_can_name_is_said_in_spanish():
    names = {m for m, definition in catalogue().items() if "bank" in definition.groups}
    names |= {*banktags.TAGS, *bank.SERIES, *(line for b in BREAKS["bank"] for line in b.lines)}
    names |= {"owners_equity", "intangibles", "owners_profit_after_coupon", "net_profit_attrib", "per",
              "dividends_paid_amount", "shares_outstanding", "price_tbv", "total_assets", "total_equity",
              "administrative_expense", "depreciation", "margin_before_losses"}
    assert sorted(name for name in names if name_es(name) == name) == []


def test_no_growth_of_a_book_that_ends_below_zero():
    huge = lines(other_intangibles=[D(302_000_000), D(320_446_000), D(10**13)])
    g = bank_grid(chart_lines=huge)
    got = bank.tbv_growth_with_dividends(g, 2025)
    assert got.value is None and "denominator<=0:tangible_equity" in got.reason, got
    assert bank.SERIES["tbv_per_share"](g, 2025).value < 0


def insured(years, *, inside=True, new=(2021, 2023)):
    """A bank with round figures and no hybrid, with an insurer inside or without one."""
    chart = {"total_assets": [D(1000)] * len(years), "total_equity": [D(100)] * len(years),
             "goodwill": [D(1)] * len(years), "net_profit_attrib": [D(10)] * len(years)}
    entries = [record(m, year, absent=True) for year in years for m in ("hybrid_capital", "hybrid_coupon")]
    entries += [record("net_interest_income", year, thousands=1) for year in years]
    # the first year is read in its own report, on the old standard; the later ones in one on the new
    before, after = (f"r{y}" for y in new)
    facts = [replace(f, document=before if f.fiscal_year <= new[0] else after)
             for f in facts_of(chart, years=years)]
    entries = [{**e, "pdf_sha256": before if e["fiscal_year"] <= new[0] else after} for e in entries]
    return Grid(facts, kind=BANK, printed=printed(*entries), reports={before: new[0], after: new[1]},
                conditions=("insurer_inside",) if inside else ())


def test_ifrs17_with_an_insurer_inside_gaps_the_return_and_both_its_parts():
    for name in ("rote", "return_on_assets", "asset_leverage"):
        got = bank.SERIES[name](insured([2021, 2022, 2023]), 2022)
        assert got.value is None and "first_year_of_standard:2022" in got.reason, (name, got)
        assert bank.SERIES[name](insured([2021, 2022, 2023], inside=False), 2022).value is not None


def test_ifrs18_does_not_move_the_assets():
    assert bank.net_interest_on_assets(insured([2025, 2026, 2027], new=(2025, 2027)), 2026).value is not None


@pytest.mark.parametrize("name", ["cost_of_risk", "net_interest_on_assets"])
def test_a_business_for_sale_at_the_opening_balance_stops_the_ratio_too(name):
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, 5_000_000, 100_000)}))
    assert bank.SERIES[name](g, 2025).reason == bank.FOR_SALE_GAP
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, "conflict", 100_000)}))
    assert bank.SERIES[name](g, 2025).reason == "bank_tag_conflict:held_for_sale"
    assert bank.return_on_assets(g, 2025).value is not None


@pytest.mark.parametrize("name", ["rote", "return_on_assets", "asset_leverage", "net_interest_on_assets",
                                  "cost_of_risk"])
def test_a_break_says_that_there_is_no_average_not_that_a_figure_is_missing(name):
    got = bank.SERIES[name](bank_grid(events=[PERIMETER_2025]), 2025)
    assert got.reason == "no_average:accounting_break_perimeter:2025"
    said = cell_sentence(got.reason)
    assert "media con el año anterior" in said and "perímetro" in said and "falta" not in said, said


def test_with_no_total_assets_an_asset_for_sale_cannot_be_called_small():
    g = bank_grid(chart_lines=lines(total_assets=[D(10**11), D(10**11), C(None)]))
    assert bank.cost_of_risk(g, 2025).reason == bank.FOR_SALE_GAP


@pytest.mark.parametrize("line", ["cost_of_risk", "loan_impairment"])
def test_each_line_of_the_average_of_the_loans_is_asked(line):
    change = {"id": "restated_basis", "first_fiscal_year": 2025, "lines": [line]}
    got = bank.cost_of_risk(bank_grid(events=[change]), 2025)
    assert got.value is None and "restated_basis:2025" in got.reason, got


def test_minorities_that_only_the_equity_shows_leave_the_profit_unknown():
    """No tag of the minorities anywhere, and an owners' equity that is not the total one."""
    chart = lines(net_profit_attrib=[C(None)] * 3, net_profit=[C(None), D(10**9), D(10**9)],
                  equity_attrib=[C(None), D(4 * 10**9), D(4 * 10**9)])
    got = bank.return_on_assets(bank_grid(chart_lines=chart), 2025)
    assert got.value is None and "minorities_profit_not_tagged" in got.reason, got


# ---- what the fetch says of a tagged figure ----------------------------------------------------------

def noted(figure, reason, **figures):
    """The tagged figures of 2025, with what the fetch said of ``figure``, through ``grid_raw``."""
    detail = {"bank": {"2025": figures}, "bank_notes": {"2025": {figure: {"reason": reason}}}}
    return bank_grid(raw=equity.grid_raw(detail))


def test_deposits_read_only_in_part_say_so_on_the_loans_over_them():
    g = noted("deposits", banktags.PART_ONLY, DepositsFromCustomersAtAmortisedCost="50000000000")
    got = bank.loans_to_deposits(g, 2025)
    assert got.value is not None and banktags.PART_ONLY in got.notes, got
    assert "parte" in cell_sentence(banktags.PART_ONLY)


@pytest.mark.parametrize(("name", "figure"), [("loans_to_deposits", "deposits"),
                                              ("efficiency", "administrative_expense")])
def test_a_figure_that_closes_another_day_is_not_said_to_be_untagged(name, figure):
    g = noted(figure, banktags.OTHER_CLOSE)
    g = bank_grid(entries=records(without=(("operating_costs", 2025),)), raw=g.raw)
    got = bank.SERIES[name](g, 2025)
    assert got.value is None and banktags.OTHER_CLOSE in got.reason, got


def test_the_notes_of_the_tags_add_nothing_to_a_company_with_none():
    assert equity.grid_raw({"real_estate": {"2025": {"a": "1"}}}) == {"2025": {"a": "1"}}
