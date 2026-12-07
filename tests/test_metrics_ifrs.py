"""The metrics of an IFRS 16 filer (spec, «Metric definitions»): the FCF charges the lease principal,
and a lessee that does not tag it has an unknown FCF, never one that ignores its rent; EBIT without
leases is EBIT minus the lease interest; the cover of interest on a total of finance costs is a
judgement; the broad IFRS capex element is not added to the intangibles twice."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import CAPEX_DOUBLE_COUNT, fcf, lease_principal, total_capex
from valor.metrics.ratios import ebit_without_leases, interest_cover

D = Decimal
Y = [2024, 2025]
IFRS = "ifrs-full:"


def lessee(**extra):
    """An IFRS 16 retailer: CFO 400, capex 100 (PP&E stable), depreciation 50, leases 250."""
    lines = {"revenue": [1000, 1000], "ppe_net": [500, 500], "cfo": [380, 400],
             "capex_ppe": [-100, -100], "dep_ppe": [50, 50],
             "lease_current": [C(50, concept=IFRS + "CurrentLeaseLiabilities")] * 2,
             "lease_noncurrent": [C(200, concept=IFRS + "NoncurrentLeaseLiabilities")] * 2}
    lines.update(extra)
    return grid(lines, years=Y)


def test_the_fcf_of_an_ifrs_16_lessee_charges_the_lease_principal():
    g = lessee(lease_principal_paid=[-40, -45])
    assert lease_principal(g, 2025).value == D("45")
    assert fcf(g, 2025).value == D("255")  # 400 - 45 - maintenance 100


def test_an_ifrs_16_lessee_without_the_principal_tagged_has_an_unknown_fcf_not_a_rent_free_one():
    g = lessee()
    principal = lease_principal(g, 2025)
    assert principal.value is None
    assert principal.reason == ("missing_input:lease_principal_paid@2025"
                                "(not_tagged_but_ifrs16_lease_liabilities_reported)")
    assert fcf(g, 2025).value is None


def test_a_us_gaap_finance_lessee_keeps_its_judged_zero_decision_0006():
    g = grid({"lease_current": [10, 10], "lease_noncurrent": [40, 40], "cfo": [100, 100]}, years=Y)
    principal = lease_principal(g, 2025)
    assert principal.value == 0 and "lease_principal_not_tagged" in principal.notes


def test_a_grid_with_no_standard_and_no_leases_owes_no_principal():
    g = grid({"cfo": [100, 100], "lease_current": [C(0, concept=IFRS + "CurrentLeaseLiabilities")] * 2},
             years=Y)
    assert lease_principal(g, 2025).value == 0


def test_an_ifrs_filer_with_no_leases_tagged_still_has_a_gap_since_ifrs_16():
    g = grid({"cfo": [100, 100], "lease_current": [C(0, concept=IFRS + "CurrentLeaseLiabilities")] * 2},
             years=Y, standard="ifrs-full")
    out = lease_principal(g, 2025)
    assert out.value is None
    assert out.reason == "missing_input:lease_principal_paid@2025(not_tagged_ifrs_filer)"


def test_ebit_without_leases_takes_the_lease_interest_off_an_ifrs_16_ebit():
    interest = C(12, concept=IFRS + "InterestExpenseOnLeaseLiabilities")
    g = grid({"ebit": [200, 220], "lease_interest": [interest, interest]}, years=Y)
    assert ebit_without_leases(g, 2025).value == D("208")


def test_the_cover_on_a_total_of_finance_costs_is_a_judgement():
    g = grid({"ebit": [200, 220], "interest_expense_debt": [C(20, concept=IFRS + "FinanceCosts",
                                                              flags=("judgement",))] * 2}, years=Y)
    cover = interest_cover(g, 2025)
    assert cover.value == D("11") and "J" in cover.mark


def test_the_broad_ifrs_capex_element_is_not_added_to_the_intangibles_twice():
    broad = IFRS + ("PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentProperty"
                    "AndOtherNoncurrentAssets")
    g = grid({"capex_ppe": [C(-120, concept=broad)] * 2, "capex_intangibles": [-20, -20]}, years=Y)
    assert total_capex(g, 2025).reason == CAPEX_DOUBLE_COUNT
