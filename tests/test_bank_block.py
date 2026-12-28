"""The review of tasks 4b and 4c: the whole block against figures made by hand, and what may not be divided,
compared or left unsaid."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import YEARS, bank_grid, record, records, tagged

from valor.banktags import HELD_FOR_SALE
from valor.breaks import PERIMETER
from valor.metrics import bank
from valor.metrics import market as mk
from valor.model import Status
from valor.reasons import cell_sentence, explain

PRICE = D(10)
BOTH = "loans_and_guarantees"


def market():
    price = mk.Val("price", PRICE, Status.OFFICIAL)
    return mk.Market(price, price, price, None, None)


def block(g):
    return bank.block(g, [2024, 2025], market())


def swap(measure, year, **given):
    """The records with one of them replaced."""
    return [*records(without=((measure, year),)), record(measure, year, **given)]


def same(found, expected):
    assert found is not None and abs(D(str(found)) - expected) < D("1e-9"), (found, expected)


def test_the_block_of_the_last_year_against_figures_made_by_hand():
    """Thousands of euros; the sources are in ``bank_support``. Foreclosed assets are invented: 100,000."""
    g = bank_grid(entries=[*records(), record("foreclosed_net", 2025, thousands=100_000)])
    got = block(g)
    profit = D(1_089_976 - 41_350)
    book25, book24 = D(6_411_484 - 370_906), D(5_877_665 - 320_446)
    mean_book, mean_assets = (book25 + book24) / 2, D(131_018_892 + 121_971_823) / 2
    shares25, shares24 = D(898_696_272), D(898_677_068)
    per_share25, per_share24 = book25 * 1000 / shares25, book24 * 1000 / shares24
    costs, gross, levy = D(1_009_125 + 90_358), D(3_046_869), D(4_335)
    ratio = D(5_781_431) / D(45_453_891)
    expected = {
        "tangible_equity": book25 * 1000, "tbv_per_share": per_share25, "rote": profit / mean_book,
        "return_on_assets": profit / mean_assets, "asset_leverage": mean_assets / mean_book,
        "net_interest_on_assets": D(2_237_092) / mean_assets,
        "efficiency": (costs + levy) / (gross + levy), "efficiency_without_charges": costs / (gross + levy),
        "cost_of_risk": D(312_500) / (D(77_060_329 + 80_675_874) / 2),
        "losses_over_margin": D(312_500) / (gross - costs),
        "bad_loan_ratio": D("0.0194"), "coverage": D(1_230_032) / D(1_811_685),
        "uncovered_bad_loans": D(1_811_685 - 1_230_032 + 100_000) / book25,
        "cet1_ratio": ratio, "cet1_headroom": ratio - D("0.0836"),
        "cet1_headroom_amount": (ratio - D("0.0836")) * D(45_453_891) * 1000,
        "rwa_density": D(45_453_891) / D(131_018_892), "lcr": D("1.812"),
        "loans_to_deposits": D(80_675_874) / D(96_190_234),
        "bond_gap": D(15_058_078 - 15_101_561) / D(5_781_431),
        "tbv_growth_with_dividends": (per_share25 + D(516_717_000) / shares25) / per_share24 - 1,
        "payout": D(516_717) / profit,
    }
    assert list(expected) == list(bank.SERIES)
    for name, value in expected.items():
        same(got["series"][name]["2025"]["value"], value)
    same(got["market"]["price_tbv"]["value"], PRICE / per_share25)
    same(got["market"]["per"]["value"], PRICE * shares25 / (profit * 1000))
    facts = got["sentences"]
    assert got["first_year"] == YEARS[0]
    assert (facts["compares_years"], facts["held_over_limit"], facts["held_over_limit_reason"]) == \
        (True, False, None)
    assert (facts["rules"], facts["average"], facts["base"]) == ("full", "closing", BOTH)
    assert (facts["capital_date"], facts["coverage"], facts["hedges"]) == ("2025-12-31", "computed", False)
    assert "held_for_sale" not in facts
    assert got["by_year"] == {"bad_loan_base": {"2024": BOTH, "2025": BOTH},
                              "cet1_rules": {"2024": "full", "2025": "full"},
                              "coverage_base": {"2024": BOTH, "2025": BOTH},
                              "lcr_average": {"2024": None, "2025": "closing"}}


# ---- 1. capital that does not square, or of other rules than the assets ------------------------------

@pytest.mark.parametrize(("given", "why"), [
    ({"thousands": 4_545_389, "rules": "full", "as_of": "2025-12-31"}, "cet1_disagrees"),
    ({"thousands": 45_453_891, "rules": "transitional", "as_of": "2025-12-31"}, "cet1_bases_differ"),
    ({"thousands": 45_453_891, "rules": "full", "as_of": "2025-06-30"}, "cet1_bases_differ")])
def test_capital_that_does_not_hold_together_gives_no_density_and_no_bonds_over_it(given, why):
    g = bank_grid(entries=swap("risk_weighted_assets", 2025, **given))
    for name in ("cet1_ratio", "rwa_density", "bond_gap", "cet1_headroom", "cet1_headroom_amount"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and why in got.reason, (name, got)


# ---- 2. the published ratio with an amount missing ---------------------------------------------------

@pytest.mark.parametrize("gone", ["cet1_capital", "risk_weighted_assets"])
def test_the_published_cet1_is_shown_unchecked_when_an_amount_is_missing(gone):
    g = bank_grid(entries=records(without=((gone, 2025),)))
    got = bank.cet1_ratio(g, 2025)
    assert got.value == D("0.1272") and bank.UNCHECKED in got.notes, got
    headroom = bank.cet1_headroom(g, 2025)
    assert headroom.value == D("0.1272") - D("0.0836") and bank.UNCHECKED in headroom.notes
    assert "comprobar" in cell_sentence(bank.UNCHECKED)
    assert bank.UNCHECKED not in bank.cet1_ratio(bank_grid(), 2025).notes


def test_with_no_published_ratio_a_missing_amount_is_still_a_gap():
    g = bank_grid(entries=records(without=(("cet1_capital", 2025), ("cet1_ratio_printed", 2025))))
    assert bank.cet1_ratio(g, 2025).value is None


# ---- 3. the base of the provisions -------------------------------------------------------------------

@pytest.mark.parametrize(("said", "why"), [({"base": "loans"}, "coverage_bases_differ"),
                                           ({}, "coverage_base_missing")])
@pytest.mark.parametrize("measure", ["credit_provisions", "coverage_printed"])
def test_a_coverage_of_another_base_than_the_bad_loans_is_a_gap(measure, said, why):
    given = {"thousands": 1_230_032} if measure == "credit_provisions" else {"percent": "67.89"}
    g = bank_grid(entries=swap(measure, 2025, **given, **said))
    for name in ("coverage", "uncovered_bad_loans"):
        got = bank.SERIES[name](g, 2025)
        assert got.value is None and why in got.reason, (name, got)
    assert explain(why) != why


def test_the_published_coverage_comes_first_and_the_block_says_which_it_is():
    g = bank_grid(entries=swap("coverage_printed", 2025, percent="67.9", base=BOTH))
    got = bank.coverage(g, 2025)
    assert got.value == D("0.679") and bank.COMPUTED not in got.notes, got
    assert block(g)["sentences"]["coverage"] == "published"
    ours = bank.coverage(bank_grid(), 2025)
    assert bank.COMPUTED in ours.notes and "publique" in cell_sentence(bank.COMPUTED)


# ---- 4. bases and rules that change from a year to the next ------------------------------------------

def test_a_change_of_base_of_the_bad_loans_is_said_on_the_year():
    entries = records(without=(("bad_loan_ratio", 2024), ("bad_loans", 2024), ("bad_loan_base", 2024),
                               ("credit_provisions", 2024)))
    entries += [record(m, 2024, **given, base="loans") for m, given in (
        ("bad_loan_ratio", {"percent": "2.11"}), ("bad_loans", {"thousands": 1_883_804}),
        ("bad_loan_base", {"thousands": 89_204_429}), ("credit_provisions", {"thousands": 1_296_822}))]
    got = block(bank_grid(entries=entries))
    assert got["by_year"]["bad_loan_base"] == {"2024": "loans", "2025": BOTH}
    for name in ("bad_loan_ratio", "coverage"):
        assert bank.BASE_CHANGED in got["series"][name]["2025"]["notes"], name
        assert bank.BASE_CHANGED not in got["series"][name]["2024"]["notes"], name
    assert bank.RULES_CHANGED not in got["series"]["cet1_ratio"]["2025"]["notes"]
    assert "base" in cell_sentence(bank.BASE_CHANGED)


def test_a_change_of_capital_rules_is_said_on_the_year():
    entries = records(without=(("cet1_capital", 2024), ("risk_weighted_assets", 2024),
                               ("cet1_ratio_printed", 2024)))
    old = {"rules": "transitional", "as_of": "2024-12-31"}
    entries += [record("cet1_capital", 2024, thousands=5_272_237, **old),
                record("risk_weighted_assets", 2024, thousands=42_475_608, **old)]
    got = block(bank_grid(entries=entries))
    assert got["by_year"]["cet1_rules"] == {"2024": "transitional", "2025": "full"}
    for name in ("cet1_ratio", "cet1_headroom", "rwa_density"):
        assert bank.RULES_CHANGED in got["series"][name]["2025"]["notes"], name
    assert "reglas" in cell_sentence(bank.RULES_CHANGED)


# ---- 5 and 6 -----------------------------------------------------------------------------------------

def test_no_years_are_compared_across_a_merger():
    merger = {"id": PERIMETER, "first_fiscal_year": 2025, "lines": [], "cut": True, "every_total": True,
              "evidence": "basis reading 1"}
    assert block(bank_grid(events=[merger]))["sentences"]["compares_years"] is False


@pytest.mark.parametrize(("held", "over"), [(1_300_000, False), (1_320_000, True)])
def test_the_limit_of_what_is_held_for_sale(held, over):
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, 164_523, held)}))
    facts = block(g)["sentences"]
    assert (facts["held_over_limit"], facts["held_over_limit_reason"]) == (over, None)


def test_whether_what_is_held_for_sale_is_over_the_limit_can_be_unknown():
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, 164_523, "conflict")}))
    facts = block(g)["sentences"]
    assert (facts["held_over_limit"], facts["held_over_limit_reason"]) == \
        (None, "bank_tag_conflict:held_for_sale")
    from bank_support import C, lines
    g = bank_grid(chart_lines=lines(total_assets=[D(10**11), D(10**11), C(None)]))
    facts = block(g)["sentences"]
    assert facts["held_over_limit"] is None and "total_assets@2025" in facts["held_over_limit_reason"]


def levy(*parts):
    """The levies of 2025; a figure with a minus is a refund the value subtracts."""
    entry = record("regulatory_charges", 2025, parts=[(f and f.lstrip("-"), p) for f, p in parts])
    for part, (figure, _) in zip(entry["printed"], parts, strict=True):
        if figure and figure.startswith("-"):
            part["subtracted"] = True
    return bank_grid(entries=[*records(without=(("regulatory_charges", 2025),)), entry])


def test_a_levy_taken_to_equity_with_no_amount_is_said():
    got = bank.efficiency(levy(("4,335", "in_income"), (None, "in_equity")), 2025)
    assert bank.TOLD_APART in got.notes and bank.REFUND_APART not in got.notes


def test_a_refund_taken_to_equity_is_not_called_a_charge():
    got = bank.efficiency(levy(("4,335", "in_income"), ("-8,400", "in_equity")), 2025)
    assert bank.REFUND_APART in got.notes and bank.TOLD_APART not in got.notes
    assert "devolu" in cell_sentence(bank.REFUND_APART) and "cargo" not in cell_sentence(bank.REFUND_APART)


def test_a_levy_with_no_line_is_named_as_such():
    got = bank.efficiency_without_charges(levy(("4,335", "unknown")), 2025)
    said = "hay una tasa o aportación que no se sabe en qué línea está"
    assert explain(got.reason) == said and cell_sentence(got.reason) == said


# ---- a year of net release of impairments -----------------------------------------------------------

def releasing(*entries):
    """Loans of 660 and 684 million and a tag of -8 million: the filing releases more than it provides."""
    loans = [record("customer_loans", year, thousands=amount)
             for year, amount in ((2024, 660_000), (2025, 684_000))]
    others = records(without=(("customer_loans", 2024), ("customer_loans", 2025)))
    return bank_grid(entries=[*others, *loans, *entries],
                     raw=tagged(ImpairmentLossOnFinancialAssets=(None, 359_100, -8_000)))


def test_a_net_release_is_a_cost_of_risk_below_zero():
    got = bank.cost_of_risk(releasing(), 2025)
    same(got.value, D(-8) / 672)
    assert round(got.value, 4) == D("-0.0119") and bank.NET_RELEASE in got.notes
    assert "liberación" in cell_sentence(bank.NET_RELEASE)
    assert bank.losses_over_margin(releasing(), 2025).value < 0
    assert bank.NET_RELEASE not in bank.cost_of_risk(bank_grid(), 2025).notes


def test_a_record_of_a_charge_against_a_tag_of_release_is_neither():
    g = releasing(record("loan_impairment", 2025, thousands=8_000))
    got = bank.cost_of_risk(g, 2025)
    assert got.value is None and "record_against_tag" in got.reason, got


def test_the_base_of_the_coverage_is_not_said_where_there_is_no_coverage():
    g = bank_grid(entries=records(without=(("coverage_printed", 2023), ("coverage_printed", 2024),
                                           ("coverage_printed", 2025), ("bad_loans", 2023),
                                           ("bad_loans", 2024), ("bad_loans", 2025))))
    out = block(g)
    assert set(out["by_year"]["coverage_base"].values()) == {None}, out["by_year"]["coverage_base"]
