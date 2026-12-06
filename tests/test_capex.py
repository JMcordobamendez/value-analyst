from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import (
    CAPEX_DOUBLE_COUNT,
    capex_floor,
    fcf,
    fcf_before_leases,
    fcf_minus_sbc,
    fcf_simple,
    fcf_simple_before_leases,
    fcf_simple_flow,
    growth_capex,
    lease_principal,
    maintenance_capex,
    total_capex,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def base(**extra):
    """Revenue 800 -> 1000 and PP&E 280 -> 360 (ratios 0.35 and 0.36), capex 100, depreciation 50."""
    return grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
                 "dep_ppe": [45, 50], **extra}, years=Y)


def test_the_growth_capex_is_the_average_ratio_of_ppe_to_revenue_times_the_revenue_increase():
    out = growth_capex(base(), 2023)
    assert out.value == D("71")  # (0.35 + 0.36) / 2 x 200: not the closing ratio (72)
    assert out.inputs == ("ppe_net@2022", "ppe_net@2023", "revenue@2022", "revenue@2023")


def test_the_maintenance_capex_is_capex_less_growth_and_is_always_an_estimate():
    out = maintenance_capex(base(), 2023)
    assert out.value == D("29")  # 100 - 71, above the floor of 25
    assert Flag.ESTIMATE in out.flags and out.mark == "✓E"
    assert out.detail == {"capex": "100", "growth": "71", "floor": "25", "binding": "growth"}


def test_the_floor_of_half_the_ppe_depreciation_applies_when_growth_eats_the_capex():
    g = base(dep_ppe=[45, 100])
    out = maintenance_capex(g, 2023)
    assert out.value == D("50") and out.detail["binding"] == "floor"


def test_when_the_floor_exceeds_the_capex_the_maintenance_is_the_capex_and_it_is_flagged():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -30],
              "dep_ppe": [45, 100]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.value == D("30") and out.detail["binding"] == "capex"
    assert "floor_exceeds_capex" in out.notes and Flag.JUDGEMENT in out.flags


def test_with_falling_revenue_there_is_no_growth_capex_and_all_the_capex_is_maintenance():
    g = grid({"revenue": [1000, 800], "ppe_net": [360, 300], "capex_ppe": [-90, -100],
              "dep_ppe": [45, 50]}, years=Y)
    assert growth_capex(g, 2023).value == 0
    assert maintenance_capex(g, 2023).value == 100


def test_intangibles_capex_is_split_with_its_own_ratio_when_the_filer_gives_the_balance():
    g = base(capex_intangibles=[-15, -20], other_intangibles=[80, 120])
    assert total_capex(g, 2023).value == 120
    out = growth_capex(g, 2023)
    assert out.value == D("71") + D("22")  # intangibles ratio (0.1 + 0.12) / 2 x 200
    assert maintenance_capex(g, 2023).value == D("27")  # 120 - 93


def test_without_the_intangibles_balance_the_total_capex_uses_the_ppe_ratio_and_is_flagged():
    g = base(capex_intangibles=[-15, -20])
    out = maintenance_capex(g, 2023)
    assert out.value == D("49")  # 120 - 71
    assert "growth_capex_on_total_capex_with_ppe_ratio" in out.notes
    assert Flag.JUDGEMENT in out.flags


def test_untagged_intangibles_capex_is_zero_and_needs_no_flag():
    g = base()
    assert total_capex(g, 2023).value == 100
    assert Flag.JUDGEMENT not in maintenance_capex(g, 2023).flags


def test_the_floor_falls_back_on_total_depreciation_less_the_other_amortisations():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
              "da_total": [90, 80], "amort_acquired_intangibles": [8, 10],
              "amort_other": [4, 5], "dep_rou": [14, 15]}, years=Y)
    floor = capex_floor(g, 2023)
    assert floor.value == D("25") and Flag.JUDGEMENT in floor.flags  # 0.5 x (80 - 30)
    assert floor.notes == ("floor_from_da_total",)
    neither = capex_floor(grid({"revenue": [1, 2]}, years=Y), 2023)
    assert neither.value is None and neither.reason.startswith("missing_input:da_total@2023")


def test_a_non_positive_revenue_makes_the_ratio_meaningless():
    g = grid({"revenue": [0, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
              "dep_ppe": [45, 50]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:growth_capex@2023(denominator<=0:revenue)"


def test_the_first_year_has_no_opening_balance_so_no_maintenance_capex():
    out = maintenance_capex(base(), 2022)
    assert out.reason == "insufficient_history:ppe_net@2021"


def fcf_lines(**extra):
    return base(cfo=[140, 150], sbc=[10, 12], lease_principal_paid=[-8, -10], **extra)


def test_the_fcf_is_cfo_less_lease_principal_less_maintenance_capex():
    g = fcf_lines()
    assert lease_principal(g, 2023).value == 10  # stored as an outflow, used as a positive
    out = fcf(g, 2023)
    assert out.value == D("111") and out.mark == "✓E"  # 150 - 10 - 29
    assert fcf_before_leases(g, 2023).value == D("121")  # 150 - 29


def test_the_simple_fcf_uses_total_capex_and_is_not_an_estimate():
    out = fcf_simple(fcf_lines(), 2023)
    assert out.value == D("40") and out.mark == "✓"  # 150 - 100 - 10


def test_the_fcf_less_sbc_subtracts_the_stock_compensation():
    assert fcf_minus_sbc(fcf_lines(), 2023).value == D("99")  # 111 - 12


def test_a_company_without_lease_principal_has_a_zero_term_and_the_note_says_so():
    g = base(cfo=[140, 150])
    out = fcf(g, 2023)
    assert out.value == D("121") and "assumed_zero:lease_principal_paid@2023" in out.notes


def test_an_untagged_lease_principal_with_finance_leases_on_the_balance_is_judged_not_a_plain_zero():
    """The zero of the principal is justified for operating leases only (they are not in financing
    activities); a balance that holds finance leases whose principal is not tagged hides a payment."""
    g = base(cfo=[140, 150], lease_noncurrent=[30, 40])
    for out, mark in ((fcf(g, 2023), "✓EJ"), (fcf_simple(g, 2023), "✓J"),
                      (fcf_minus_sbc(base(cfo=[140, 150], sbc=[10, 12], lease_noncurrent=[30, 40]),
                                     2023), "✓EJ")):
        assert out.mark == mark and Flag.JUDGEMENT in out.flags
        assert "lease_principal_not_tagged" in out.notes
        assert "assumed_zero:lease_principal_paid@2023" in out.notes  # the zero is still said
    assert fcf(g, 2023).value == D("121") and fcf_simple(g, 2023).value == D("50")  # still no charge
    assert lease_principal(g, 2023).mark == "✓J"


def test_either_lease_line_with_a_balance_makes_the_untagged_principal_a_judgement():
    for lines in ({"lease_current": [5, 6]}, {"lease_noncurrent": [5, 6]}):
        assert "lease_principal_not_tagged" in fcf_simple(base(cfo=[140, 150], **lines), 2023).notes


def conflicting(*values):
    alternatives = [{"concept": f"us-gaap:Concept{i}", "value": str(v), "document": "DOC"}
                    for i, v in enumerate(values)]
    return C(None, Status.CONFLICT, reason="conflict:concepts", detail={"alternatives": alternatives})


def test_a_lease_line_in_conflict_with_an_alternative_above_zero_counts_as_finance_leases():
    """Walmart 2019: the finance lease concept says 0 and the capital lease one 729 M."""
    for lines in ({"lease_current": [5, conflicting(0, 729)]},
                  {"lease_noncurrent": [5, conflicting(729, 0)]}):
        out = fcf_simple(base(cfo=[140, 150], **lines), 2023)
        assert out.mark == "✓J" and "lease_principal_not_tagged" in out.notes


def test_a_lease_line_in_conflict_whose_alternatives_are_all_zero_holds_no_leases():
    g = base(cfo=[140, 150], lease_current=[0, conflicting(0, 0)])
    assert fcf_simple(g, 2023).mark == "✓" and "lease_principal_not_tagged" not in fcf_simple(g, 2023).notes


def test_the_judgement_is_the_one_year_that_has_the_leases_not_the_others():
    g = base(cfo=[140, 150], lease_noncurrent=[None, 40])
    assert "lease_principal_not_tagged" not in fcf_simple(g, 2022).notes
    assert fcf_simple(g, 2022).mark == "✓" and fcf_simple(g, 2023).mark == "✓J"


def test_without_finance_leases_on_the_balance_the_untagged_principal_stays_an_assumed_zero():
    for lines in ({}, {"lease_current": [0, 0], "lease_noncurrent": [0, 0]},
                  {"lease_current": [None, None]}):
        g = base(cfo=[140, 150], **lines)
        for out in (fcf(g, 2023), fcf_simple(g, 2023)):
            assert out.mark in ("✓E", "✓") and "lease_principal_not_tagged" not in out.notes
            assert "assumed_zero:lease_principal_paid@2023" in out.notes


def test_a_tagged_principal_is_never_judged_whatever_the_balance_holds():
    g = fcf_lines(lease_noncurrent=[30, 40])
    assert fcf(g, 2023).mark == "✓E" and fcf_simple(g, 2023).mark == "✓"
    assert "lease_principal_not_tagged" not in fcf(g, 2023).notes
    zero = base(cfo=[140, 150], lease_principal_paid=[0, 0], lease_noncurrent=[30, 40])
    assert fcf_simple(zero, 2023).mark == "✓"  # a tagged zero is the filer's own


def test_the_headline_inside_the_debt_reads_no_principal_but_the_simple_fcf_still_does():
    g = base(cfo=[140, 150], lease_noncurrent=[30, 40], lt_debt=[60, C(
        100, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")])
    assert "lease_principal_not_tagged" not in fcf(g, 2023).notes
    assert "lease_principal_not_tagged" in fcf_simple(g, 2023).notes


def test_the_fcf_is_missing_when_cash_from_operations_is_not_tagged():
    g = base(cfo=[140, None])
    assert fcf(g, 2023).reason == "missing_input:cfo@2023(not_tagged)"


def test_a_conflicting_capex_is_never_replaced_by_zero():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "dep_ppe": [45, 50],
              "capex_ppe": [-90, C(None, Status.CONFLICT, reason="conflict:concepts")]},
             years=Y)
    assert total_capex(g, 2023).reason == "missing_input:capex_ppe@2023(conflict:concepts)"


def test_a_negative_fallback_floor_is_not_meaningful_and_never_a_negative_maintenance():
    g = grid({"revenue": [800, 2000], "ppe_net": [280, 700], "capex_ppe": [-90, -100],
              "da_total": [100, 100], "amort_acquired_intangibles": [300, 300]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.value is None and out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:capex_floor@2023(non_positive_depreciation)"
    assert "floor_exceeds_capex" not in out.notes


def test_a_zero_ppe_depreciation_is_not_a_floor():
    g = grid({"revenue": [800, 2000], "ppe_net": [280, 700], "capex_ppe": [-90, -100],
              "dep_ppe": [0, 0]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:capex_floor@2023(non_positive_depreciation)"


def test_a_net_capex_refund_is_not_meaningful_and_not_a_floor_exceeds_capex_case():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, 50],
              "dep_ppe": [45, 50]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL and out.reason == "negative_capex"
    assert "floor_exceeds_capex" not in out.notes


def test_a_floor_equal_to_the_capex_is_not_an_excess():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -30],
              "dep_ppe": [45, 60]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.value == 30 and out.detail["binding"] == "floor"
    assert Flag.JUDGEMENT not in out.flags and "floor_exceeds_capex" not in out.notes


def test_a_tie_between_the_residual_and_the_floor_is_labelled_growth():
    out = maintenance_capex(base(dep_ppe=[45, 58]), 2023)  # 100 - 71 = 29 = 0.5 x 58
    assert out.value == 29 and out.detail["binding"] == "growth"
    assert "floor_binds" not in out.notes


def test_the_floor_binding_is_a_note_and_travels_to_the_fcf_and_not_to_the_judgement():
    g = base(dep_ppe=[45, 100], cfo=[140, 150])
    out = maintenance_capex(g, 2023)
    assert out.detail["binding"] == "floor" and "floor_binds" in out.notes
    assert Flag.JUDGEMENT not in out.flags
    assert "floor_binds" in fcf(g, 2023).notes
    assert "floor_binds" not in maintenance_capex(base(), 2023).notes


def test_with_only_the_closing_intangibles_balance_the_fallback_applies_and_is_flagged():
    g = base(capex_intangibles=[-15, -20], other_intangibles=[None, 120])
    out = maintenance_capex(g, 2023)
    assert out.value == D("49") and "growth_capex_on_total_capex_with_ppe_ratio" in out.notes
    g2 = base(capex_intangibles=[-15, -20], other_intangibles=[80, None])
    assert maintenance_capex(g2, 2023).value == D("49")


def test_a_non_positive_closing_revenue_makes_the_ratio_meaningless():
    g = grid({"revenue": [800, 0], "ppe_net": [280, 300], "capex_ppe": [-90, -100],
              "dep_ppe": [45, 50]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:growth_capex@2023(denominator<=0:revenue)"


def test_a_zero_capex_is_a_real_outlay_of_nothing_not_a_refund():
    g = grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, 0],
              "dep_ppe": [45, 50]}, years=Y)
    out = maintenance_capex(g, 2023)
    assert out.status == Status.OFFICIAL and out.value == 0
    assert out.detail["binding"] == "capex" and "floor_exceeds_capex" in out.notes


BROAD = "us-gaap:PaymentsToAcquireProductiveAssets"


def broad(**extra):
    """Capex read from the concept that covers PP&E and intangibles together, a judgement."""
    ppe = [C(-90, flags=(Flag.JUDGEMENT,), concept=BROAD), C(-100, flags=(Flag.JUDGEMENT,), concept=BROAD)]
    return grid({"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": ppe,
                 "dep_ppe": [45, 50], "cfo": [300, 320], **extra}, years=Y)


def test_a_capex_read_from_the_wide_concept_is_a_judgement_and_so_is_every_figure_built_on_it():
    g = broad()
    assert total_capex(g, 2023).value == 100 and total_capex(g, 2023).mark == "✓J"
    assert fcf_simple(g, 2023).value == D("220") and fcf_simple(g, 2023).mark == "✓J"
    assert fcf(g, 2023).value == D("291")  # 320 - maintenance capex 29 (100 - growth 71)
    assert Flag.JUDGEMENT in fcf(g, 2023).flags


def test_the_wide_concept_is_not_added_to_the_intangibles_capex_it_already_contains():
    g = broad(capex_intangibles=[-15, -20])
    out = total_capex(g, 2023)
    assert out.value is None and out.reason == CAPEX_DOUBLE_COUNT == "capex_ppe_includes_intangibles"
    # the free cash flow and the maintenance capex say why, with the root cause named once
    for built in (fcf_simple(g, 2023), maintenance_capex(g, 2023), fcf(g, 2023)):
        assert built.value is None
        assert built.reason == f"missing_input:capex@2023({CAPEX_DOUBLE_COUNT})", built
def test_the_guard_looks_at_the_concept_and_the_intangibles_of_each_year_on_its_own():
    wide = lambda v: C(v, flags=(Flag.JUDGEMENT,), concept=BROAD)  # noqa: E731
    both = {"capex_intangibles": [-15, -20]}
    moved_to_wide = grid({"capex_ppe": [-90, wide(-100)], **both}, years=Y)
    assert total_capex(moved_to_wide, 2022).value == 105  # plain concept: PP&E 90 + intangibles 15
    assert total_capex(moved_to_wide, 2022).mark == "✓"
    assert total_capex(moved_to_wide, 2023).reason == CAPEX_DOUBLE_COUNT
    moved_back = grid({"capex_ppe": [wide(-90), -100], **both}, years=Y)
    assert total_capex(moved_back, 2022).reason == CAPEX_DOUBLE_COUNT
    assert total_capex(moved_back, 2023).value == 120 and total_capex(moved_back, 2023).mark == "✓"
    # the intangibles tagged in the other year only do not make this year's capex a gap
    only_before = grid({"capex_ppe": [wide(-90), wide(-100)],
                        "capex_intangibles": [-15, None]}, years=Y)
    assert total_capex(only_before, 2023).value == 100 and total_capex(only_before, 2022).value is None


def test_a_wide_capex_with_an_intangibles_capex_of_exactly_zero_adds_nothing_and_is_no_gap():
    g = broad(capex_intangibles=[0, 0])  # tagged, but nothing to count twice
    assert total_capex(g, 2023).value == 100 and total_capex(g, 2023).mark == "✓J"


def test_the_judgement_of_the_other_intangibles_reaches_the_growth_capex_and_what_is_built_on_it():
    J = (Flag.JUDGEMENT,)
    g = base(capex_intangibles=[-15, -20], cfo=[300, 320],
             other_intangibles=[C(80, flags=J), C(120, flags=J)])
    assert growth_capex(g, 2023).mark == "✓J"  # PP&E 71 + intangibles (0.1 + 0.12) / 2 x 200
    assert maintenance_capex(g, 2023).mark == "✓EJ" and fcf(g, 2023).mark == "✓EJ"
    assert fcf_before_leases(g, 2023).mark == "✓EJ"
    # what does not consume the stock of intangibles stays plain
    assert total_capex(g, 2023).mark == "✓" and fcf_simple(g, 2023).mark == "✓"
    plain = base(capex_intangibles=[-15, -20], cfo=[300, 320], other_intangibles=[80, 120])
    assert growth_capex(plain, 2023).mark == "✓"


def test_the_headline_fcf_does_not_charge_the_lease_principal_when_the_leases_sit_inside_the_debt():
    """The spec pairs the headline FCF (leases charged, not in the EV) with an EV that leaves
    leases out of the debt. A debt that already holds them is the other pair: no charge."""
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    lines = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
             "dep_ppe": [45, 50], "cfo": [200, 300], "lease_principal_paid": [-10, -12],
             "lease_current": [5, 6], "lt_debt": [60, inside]}
    g = grid(lines, years=Y)
    out = fcf(g, 2023)
    assert out.value == 271 and not any("lease_principal" in i for i in out.inputs)
    assert Flag.JUDGEMENT in out.flags and "leases_inside_debt" in out.notes
    assert fcf_simple(g, 2023).value == 188 and not fcf_simple(g, 2023).flags & {Flag.JUDGEMENT}
    assert fcf_before_leases(g, 2023).value == 271
    # with the usual debt concept the principal is charged, with no mark
    usual = fcf(grid({**lines, "lt_debt": [60, 70]}, years=Y), 2023)
    assert usual.value == 259 and "leases_inside_debt" not in usual.notes
    assert Flag.JUDGEMENT not in usual.flags


def test_the_headline_fcf_inside_the_debt_reads_no_lease_principal_at_all():
    """Neither its mark nor a gap in the principal may reach a figure that does not use it."""
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    lines = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
             "dep_ppe": [45, 50], "cfo": [200, 300], "lease_current": [5, 6],
             "lt_debt": [60, inside]}
    stale = grid({**lines, "lease_principal_paid": [-10, C(-12, flags=(Flag.NOT_IN_LATEST_PRESENTATION,))]},
                 years=Y)
    assert fcf(stale, 2023).mark == fcf_before_leases(stale, 2023).mark + "J" == "✓EJ"
    assert fcf_simple(stale, 2023).mark == "✓N"  # the literal formula does read the principal
    conflict = grid({**lines, "lease_principal_paid": [-10, C(None, Status.CONFLICT,
                                                              reason="conflict:filings")]}, years=Y)
    assert fcf(conflict, 2023).value == 271 and fcf_before_leases(conflict, 2023).value == 271
    assert fcf_simple(conflict, 2023).value is None


def test_the_simple_fcf_before_leases_is_cash_from_operations_less_total_capex():
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "capex_intangibles": [-5, -20],
              "lease_principal_paid": [-8, -12]}, years=Y)
    out = fcf_simple_before_leases(g, 2023)
    assert out.value == 180  # 300 - (100 + 20): the lease principal is not charged
    assert out.mark == "✓"
    assert out.inputs == ("cfo@2023", "capex_ppe@2023", "capex_intangibles@2023")
    assert fcf_simple(g, 2023).value == 168  # the same year with the principal of 12


def test_the_simple_flow_is_the_simple_fcf_when_the_leases_are_outside_the_debt():
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "lease_principal_paid": [-8, -12],
              "lease_current": [5, 6], "lt_debt": [60, 70]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value == 188 and out.mark == "✓" and "leases_inside_debt" not in out.notes


def test_the_simple_flow_does_not_charge_leases_twice_when_they_are_inside_the_debt():
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    g = grid({"cfo": [200, 300], "capex_ppe": [-90, -100], "lease_principal_paid": [-10, -12],
              "lease_current": [5, 6], "lt_debt": [60, inside]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value == 200  # 300 - 100: no principal
    assert Flag.JUDGEMENT in out.flags and out.mark == "✓J" and "leases_inside_debt" in out.notes
    assert not any("lease_principal" in i for i in out.inputs)
    assert fcf_simple(g, 2023).value == 188  # what the old flow would have said


def test_the_simple_flow_of_a_missing_cash_flow_is_a_gap_with_the_reason():
    g = grid({"cfo": [200, None], "capex_ppe": [-90, -100]}, years=Y)
    out = fcf_simple_flow(g, 2023)
    assert out.value is None and out.status == Status.MISSING
    assert out.reason.startswith("missing_input:cfo")
