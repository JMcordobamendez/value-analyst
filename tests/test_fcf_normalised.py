"""FCF normalizado: the four figures and the bridge. Every cell is computed by hand."""

from decimal import Decimal

from metric_support import C, grid

from valor.calc import Grid
from valor.metrics.normalised import (
    BRIDGE_ROWS,
    VARIANTS,
    bridge,
    bridge_row,
    discontinued_year,
    fcf_normalised,
    fcf_normalised_before_leases,
    fcf_normalised_total_capex,
    fcf_normalised_total_capex_before_leases,
)
from valor.model import Flag, Status
from valor.reasons import FAMILIES, cell_sentence, explain, name_es

D = Decimal
Y = [2022, 2023]
FOUR = (fcf_normalised, fcf_normalised_before_leases, fcf_normalised_total_capex,
        fcf_normalised_total_capex_before_leases)


def world(**lines):
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "net_profit": [90, 100], "da_total": [48, 50],
            "lease_principal_paid": [-10, -12]}
    return grid({**base, **lines}, years=Y)


def four(g):
    return [f(g, 2023).value for f in FOUR]


def test_the_four_figures_of_a_plain_world():
    # profit 100 + D&A 50 = 150; minus principal 12 and maintenance capex 29 = 109
    g = world()
    assert four(g) == [D(109), D(121), D(38), D(50)]
    assert fcf_normalised(g, 2023).mark == "✓E" and fcf_normalised_before_leases(g, 2023).mark == "✓E"
    assert fcf_normalised_total_capex(g, 2023).mark == "✓"  # nothing estimated


def test_the_adjustments_enter_with_their_sign():
    g = world(impairment_goodwill=[0, 10], disposal_gains_assets=[0, 5])
    assert four(g) == [D(114), D(126), D(43), D(55)]  # + 10 impairment - 5 gain
    assert four(world(impairments=[0, -20])) == [D(89), D(101), D(18), D(30)]  # a reversal lowers it
    assert four(world(disposal_gains_assets=[0, -7]))[0] == D(116)  # a loss on a disposal is added back
    assert four(world(associates_undistributed=[0, 25]))[0] == D(84)


def test_a_gain_on_a_sold_business_comes_out():
    assert four(world(disposal_gains_investments=[0, 30]))[0] == D(79)  # 109 - 30


def test_a_discontinued_year_takes_its_result_out_reads_no_investment_gain_and_is_judged():
    g = world(discontinued_ops=[0, -40], disposal_gains_investments=[0, 30])
    out = fcf_normalised(g, 2023)
    assert discontinued_year(g, 2023) is True
    assert out.value == D(149)  # 109 + 40; the 30 of the sold business is inside the discontinued result
    assert Flag.JUDGEMENT in out.flags and "discontinued_ops_year" in out.notes
    for fn in FOUR:
        assert Flag.JUDGEMENT in fn(g, 2023).flags and "discontinued_ops_year" in fn(g, 2023).notes
    plain = fcf_normalised(world(), 2023)
    assert "discontinued_ops_year" not in plain.notes and discontinued_year(world(), 2023) is False


INSIDE = {"lease_current": [5, 6],
          "lt_debt": [60, C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")]}


def test_a_year_whose_debt_holds_the_leases_does_not_charge_the_principal_again():
    stale = {"lease_principal_paid": [-10, C(None, Status.CONFLICT, reason="conflict:filings")]}
    g = world(**INSIDE, **stale)
    out = fcf_normalised(g, 2023)
    assert out.value == D(121)  # 150 - 29, with no read of the principal, even a gap
    assert Flag.JUDGEMENT in out.flags and "leases_inside_debt" in out.notes
    before = fcf_normalised_before_leases(g, 2023)
    assert before.value == D(121) and "leases_inside_debt" not in before.notes
    assert fcf_normalised_total_capex(g, 2023).value == D(50)
    usual = fcf_normalised(world(), 2023)
    assert usual.value == D(109) and "leases_inside_debt" not in usual.notes


def test_a_lease_principal_that_is_a_gap_empties_only_the_figures_that_charge_it():
    g = world(lease_principal_paid=[-10, C(None, Status.CONFLICT, reason="conflict:filings")])
    assert four(g) == [None, D(121), None, D(50)]


def test_a_maintenance_capex_that_is_a_gap_empties_only_the_figures_that_use_it():
    g = world(dep_ppe=[C(None, reason="note_only"), C(None, reason="note_only")])
    assert four(g) == [None, None, D(38), D(50)]


def test_a_profit_or_a_da_that_is_not_tagged_is_a_gap_of_the_figure():
    out = fcf_normalised(world(da_total=[None, None]), 2023)
    assert out.value is None and "da_total" in (out.reason or "")


def test_the_bridge_follows_the_figure_from_the_profit_row_by_row():
    g = world(impairment_goodwill=[0, 10], disposal_gains_assets=[0, 5])
    rows = bridge(g, 2023)
    assert list(rows) == [*BRIDGE_ROWS, "result"]
    assert {k: v.value for k, v in rows.items()} == {
        "net_profit": D(100), "da": D(50), "impairments": D(10), "disposal_gains": D(-5),
        "discontinued_ops": D(0), "associates": D(0), "lease_principal": D(-12), "capex": D(-29),
        "result": D(114)}
    assert sum(rows[k].value for k in BRIDGE_ROWS) == rows["result"].value
    assert rows["result"].detail["which"] == "fcf_normalised"
    assert bridge_row(g, 2023, "capex").value == D(-29)


def test_the_bridge_falls_to_the_first_twin_that_has_a_figure():
    g = world(dep_ppe=[C(None, reason="note_only"), C(None, reason="note_only")])
    rows = bridge(g, 2023)
    assert rows["result"].value == D(38) and rows["result"].detail["which"] == "fcf_normalised_total_capex"
    assert rows["capex"].value == D(-100) and rows["lease_principal"].value == D(-12)
    assert sum(rows[k].value for k in BRIDGE_ROWS) == D(38)


def test_the_bridge_of_a_before_leases_result_charges_no_lease_row():
    g = world(lease_principal_paid=[-10, C(None, Status.CONFLICT, reason="conflict:filings")])
    rows = bridge(g, 2023)
    assert rows["result"].detail["which"] == "fcf_normalised_before_leases"
    assert rows["lease_principal"].value == D(0) and rows["result"].value == D(121)


def test_an_assumed_zero_term_keeps_its_note_in_the_bridge_row():
    rows = bridge(world(), 2023)
    assert "assumed_zero:disposal_gains_assets@2023" in rows["disposal_gains"].notes
    assert "assumed_zero:disposal_gains_investments@2023" in rows["disposal_gains"].notes


def test_the_total_capex_twin_is_never_above_the_maintenance_one():
    for lines in ({}, {"impairment_goodwill": [0, 10]}, {"capex_ppe": [-90, -60]}, {"revenue": [800, 800]}):
        g = world(**lines)
        for whole, maintenance in ((fcf_normalised_total_capex, fcf_normalised),
                                   (fcf_normalised_total_capex_before_leases, fcf_normalised_before_leases)):
            if whole(g, 2023).value is not None and maintenance(g, 2023).value is not None:
                assert whole(g, 2023).value <= maintenance(g, 2023).value, lines


def test_the_variants_are_listed_in_the_order_of_the_spec():
    assert list(VARIANTS) == ["fcf_normalised", "fcf_normalised_before_leases",
                              "fcf_normalised_total_capex", "fcf_normalised_total_capex_before_leases"]


def world5(impaired):
    lines = {"revenue": [800, 850, 900, 950, 1000], "ppe_net": [280, 300, 320, 340, 360],
             "capex_ppe": [-90] * 5, "dep_ppe": [45] * 5, "net_profit": [90] * 5, "da_total": [48] * 5,
             "lease_principal_paid": [-10] * 5, "impairment_goodwill": impaired}
    return grid(lines, years=[2019, 2020, 2021, 2022, 2023])


def test_impairments_in_three_of_the_last_five_years_put_the_note_on_the_figures_of_the_last_year_only():
    g = world5([10, 10, 10, 10, 10])
    for fn in FOUR:
        out = fn(g, 2023)
        assert out.value is not None and "impairments_recur" in out.notes, fn.__name__
        assert fn(g, 2022).value is not None, fn.__name__  # so «not on the previous year» is not vacuous
        assert "impairments_recur" not in fn(g, 2022).notes, fn.__name__  # only the last stored year
    assert "impairments_recur" in bridge(g, 2023)["result"].notes


def test_two_years_with_impairments_in_five_do_not_recur_and_a_year_with_none_has_no_note():
    assert "impairments_recur" not in fcf_normalised(world5([0, 10, 0, 10, 0]), 2023).notes
    assert "impairments_recur" not in fcf_normalised(world5([0, 0, 0, 0, 0]), 2023).notes
    assert "impairments_recur" not in fcf_normalised(world(), 2023).notes


# ---- beyond the plan: names, sentences, signs, boundaries and gaps, all typed by hand ----

GAP = C(None, Status.CONFLICT, reason="conflict:filings")
DA_INSIDE = ("ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLoss"
             "RecognisedInProfitOrLoss")


def test_the_constants_are_what_the_spec_says_typed_by_hand():
    assert BRIDGE_ROWS == ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops",
                           "associates", "lease_principal", "capex")
    assert VARIANTS == {"fcf_normalised": (False, True), "fcf_normalised_before_leases": (False, False),
                        "fcf_normalised_total_capex": (True, True),
                        "fcf_normalised_total_capex_before_leases": (True, False)}


def test_each_figure_is_named_by_its_year_and_has_a_spanish_name():
    g = world()
    said = {
        "fcf_normalised": "FCF normalizado",
        "fcf_normalised_before_leases": "FCF normalizado antes de arrendamientos",
        "fcf_normalised_total_capex": "FCF normalizado con todo el capex",
        "fcf_normalised_total_capex_before_leases":
            "FCF normalizado con todo el capex, antes de arrendamientos",
    }
    for fn, (code, text) in zip(FOUR, said.items(), strict=True):
        assert fn(g, 2023).name == f"{code}@2023" and fn(g, 2022).name == f"{code}@2022"
        assert name_es(fn(g, 2023).name) == text


def test_each_row_of_the_bridge_is_named_by_its_year_and_has_a_spanish_name():
    rows = bridge(world(), 2023)
    assert rows["disposal_gains"].name == "disposal_gains_removed@2023"
    assert rows["discontinued_ops"].name == "discontinued_ops_removed@2023"
    assert rows["lease_principal"].name == "lease_principal_charged@2023"
    assert rows["capex"].name == "capex_charged@2023"
    assert rows["result"].name == "fcf_normalised@2023"
    assert name_es("disposal_gains_removed@2023") == "Plusvalías por ventas quitadas"
    assert name_es("discontinued_ops_removed@2023") == "Operaciones interrumpidas quitadas"
    assert name_es("lease_principal_charged@2023") == "Principal de arrendamientos restado"
    assert name_es("lease_principal_not_charged@2023") == "Principal de arrendamientos no restado"
    assert name_es("capex_charged@2023") == "Capex restado"
    before = bridge(world(lease_principal_paid=[-10, GAP]), 2023)
    assert before["lease_principal"].name == "lease_principal_not_charged@2023"


def test_the_discontinued_note_says_what_it_says_and_is_a_note_of_judgement():
    text = ("hay operaciones interrumpidas en el año: su resultado sale del FCF normalizado, pero las "
            "amortizaciones, los deterioros y el capex del año pueden incluirlas; la cifra de ese año no "
            "es fiable sin leer la nota")
    assert explain("discontinued_ops_year") == text and cell_sentence("discontinued_ops_year") == text
    family = next(f for f in FAMILIES if f.prefix == "discontinued_ops_year")
    assert family.note is True and family.shown is True


def test_a_gain_or_a_loss_on_each_disposal_enters_with_its_own_sign():
    assert four(world(disposal_gains_investments=[0, -30]))[0] == D(139)  # a loss on a business is added
    assert four(world(disposal_gains_assets=[0, 5], disposal_gains_investments=[0, -8]))[0] == D(112)
    assert four(world(disposal_gains_assets=[0, -5], disposal_gains_investments=[0, 8]))[0] == D(106)


def test_the_term_of_a_year_is_read_for_that_year():
    g = world(disposal_gains_assets=[4, 0], impairments=[6, 0])
    # 2022: profit 90 + D&A 48 + 6 - 4 - principal 10 - whole capex 90 = 40
    assert fcf_normalised_total_capex(g, 2022).value == D(40)
    assert fcf_normalised_total_capex_before_leases(g, 2022).value == D(50)
    assert fcf_normalised_total_capex(g, 2023).value == D(38)


def test_a_zero_discontinued_result_is_not_a_discontinued_year_and_reads_the_investment_gain():
    g = world(discontinued_ops=[0, 0], disposal_gains_investments=[0, 30])
    out = fcf_normalised(g, 2023)
    assert discontinued_year(g, 2023) is False
    assert out.value == D(79) and "discontinued_ops_year" not in out.notes and Flag.JUDGEMENT not in out.flags


def test_a_positive_result_of_a_discontinued_business_comes_out_too():
    g = world(discontinued_ops=[0, 40])
    assert fcf_normalised(g, 2023).value == D(69) and discontinued_year(g, 2023) is True


def test_the_discontinued_year_is_decided_year_by_year():
    g = world(discontinued_ops=[-40, 0])
    assert discontinued_year(g, 2022) is True and discontinued_year(g, 2023) is False
    # 2022 has no earlier year for the maintenance capex, so the figures that use the whole capex speak
    assert "discontinued_ops_year" in fcf_normalised_total_capex(g, 2022).notes
    assert "discontinued_ops_year" not in fcf_normalised_total_capex(g, 2023).notes


def test_a_discontinued_year_still_takes_out_the_gain_on_assets_and_never_reads_the_investment_gain():
    g = world(discontinued_ops=[0, -40], disposal_gains_assets=[0, 5], disposal_gains_investments=[0, GAP])
    out = fcf_normalised(g, 2023)
    assert out.value == D(144)  # 109 + 40 - 5; the gap of the investment gain is not read
    rows = bridge(g, 2023)
    assert rows["disposal_gains"].value == D(-5) and rows["discontinued_ops"].value == D(40)
    assert not [n for n in rows["disposal_gains"].notes if "investments" in n]
    assert "discontinued_ops_year" in rows["discontinued_ops"].notes
    assert Flag.JUDGEMENT in rows["discontinued_ops"].flags
    assert "discontinued_ops_year" in rows["result"].notes and Flag.JUDGEMENT in rows["result"].flags
    assert sum(rows[k].value for k in BRIDGE_ROWS) == rows["result"].value


def test_an_investment_gain_that_is_a_gap_empties_the_figure_outside_a_discontinued_year():
    out = fcf_normalised(world(disposal_gains_investments=[0, GAP]), 2023)
    assert out.value is None
    assert out.reason == "missing_input:disposal_gains_investments@2023(conflict:filings)"


def test_a_discontinued_result_that_is_a_gap_empties_the_figure_and_is_no_discontinued_year():
    g = world(discontinued_ops=[0, GAP])
    assert discontinued_year(g, 2023) is False
    out = fcf_normalised(g, 2023)
    assert out.value is None and out.reason == "missing_input:discontinued_ops@2023(conflict:filings)"


def test_a_gap_names_the_missing_input_exactly():
    out = fcf_normalised(world(net_profit=[90, None]), 2023)
    assert out.value is None and out.reason == "missing_input:net_profit@2023(not_tagged)"
    out = fcf_normalised(world(da_total=[None, None]), 2023)
    assert out.reason == "missing_input:da_total@2023(not_tagged)"


def test_an_impairment_gap_empties_the_figure_and_a_da_that_holds_them_adds_none():
    out = fcf_normalised(world(impairments=[0, C(None, reason="conflict")]), 2023)
    assert out.value is None and out.reason == "missing_input:impairments@2023(conflict)"
    inside = world(da_total=[C(50, concept=DA_INSIDE)] * 2, impairments=[0, 500])
    assert fcf_normalised(inside, 2023).value == D(109)


def test_associates_enter_with_their_sign_and_a_gap_empties_the_figure():
    g = world(associates_share=[0, 300], associates_dividends=[0, 120])
    assert four(g) == [D(-71), D(-59), D(-142), D(-130)]  # 109 - 300 + 120
    assert four(world(associates_share=[0, -100], associates_dividends=[0, 20]))[0] == D(229)
    out = fcf_normalised(world(associates_share=[0, GAP], associates_dividends=[0, 5]), 2023)
    assert out.value is None and out.reason == "missing_input:associates_share@2023(conflict:filings)"


def test_the_lease_row_of_a_year_with_leases_in_the_debt_is_judged_noted_and_worth_zero():
    rows = bridge(world(**INSIDE), 2023)
    row = rows["lease_principal"]
    assert row.value == D(0) and Flag.JUDGEMENT in row.flags and "leases_inside_debt" in row.notes
    assert rows["result"].detail["which"] == "fcf_normalised" and rows["result"].value == D(121)
    assert "leases_inside_debt" in rows["result"].notes


def test_a_term_that_is_not_read_carries_no_note_flag_or_gap():
    row = bridge(world(lease_principal_paid=[-10, GAP]), 2023)["lease_principal"]
    assert row.value == D(0) and not row.notes and not row.inputs
    assert Flag.JUDGEMENT not in row.flags


def test_the_before_leases_twin_of_total_capex_has_no_estimate_mark():
    g = world()
    assert fcf_normalised_total_capex_before_leases(g, 2023).mark == "✓"
    assert fcf_normalised_before_leases(g, 2023).mark == "✓E"


def test_the_bridge_goes_down_the_variants_in_order_until_one_has_a_figure():
    both = world(lease_principal_paid=[-10, GAP], dep_ppe=[C(None, reason="note_only")] * 2)
    rows = bridge(both, 2023)
    assert rows["result"].detail["which"] == "fcf_normalised_total_capex_before_leases"
    assert rows["result"].value == D(50) and rows["lease_principal"].value == D(0)
    assert rows["capex"].value == D(-100)
    assert sum(rows[k].value for k in BRIDGE_ROWS) == D(50)


def test_the_bridge_of_a_year_with_no_figure_shows_the_first_variant():
    rows = bridge(world(net_profit=[90, None]), 2023)
    assert rows["result"].value is None and rows["result"].detail["which"] == "fcf_normalised"
    assert list(rows) == [*BRIDGE_ROWS, "result"]


def test_the_bridge_result_is_the_figure_of_its_variant():
    g = world(impairment_goodwill=[0, 10])
    assert bridge(g, 2023)["result"].value == fcf_normalised(g, 2023).value == D(119)
    assert bridge_row(g, 2023, "impairments").value == D(10)
    assert bridge_row(g, 2023, "net_profit").value == D(100) and bridge_row(g, 2023, "da").value == D(50)


def world_n(impaired):
    n = len(impaired)
    lines = {"revenue": [800 + 50 * i for i in range(n)], "ppe_net": [280 + 20 * i for i in range(n)],
             "capex_ppe": [-90] * n, "dep_ppe": [45] * n, "net_profit": [90] * n, "da_total": [48] * n,
             "lease_principal_paid": [-10] * n, "impairment_goodwill": impaired}
    return grid(lines, years=list(range(2024 - n, 2024)))


def test_the_recurrence_note_follows_the_window_of_five_years_at_its_edges():
    assert "impairments_recur" in fcf_normalised(world_n([10, 10, 0, 0, 10]), 2023).notes  # 3 of 5
    assert "impairments_recur" not in fcf_normalised(world_n([10, 10, 0, 0, 0]), 2023).notes  # 2 of 5
    # six stored years: the first one leaves the window, so 2 of the last 5
    assert "impairments_recur" not in fcf_normalised(world_n([10, 10, 10, 0, 0, 0]), 2023).notes
    assert "impairments_recur" in fcf_normalised(world_n([0, 10, 10, 0, 0, 10]), 2023).notes


def test_the_recurrence_note_is_not_on_a_year_before_the_last_stored_one_nor_on_other_rows():
    g = world_n([10, 10, 10, 10, 10, 10])
    assert "impairments_recur" in fcf_normalised(g, 2023).notes
    assert "impairments_recur" not in fcf_normalised(g, 2022).notes
    rows = bridge(g, 2023)
    assert [k for k in rows if "impairments_recur" in rows[k].notes] == ["result"]


def test_a_reversal_is_not_an_impairment_year_for_the_recurrence_note():
    assert "impairments_recur" not in fcf_normalised(world_n([-10, -10, -10, 10, 10]), 2023).notes


# ---- review of task 5: twins in a year with leases in the debt, zeros, signs, no grid ----

def test_the_before_leases_twin_has_no_judgement_and_the_total_capex_twin_has_both_in_such_a_year():
    g = world(**INSIDE)
    assert Flag.JUDGEMENT not in fcf_normalised_before_leases(g, 2023).flags
    whole = fcf_normalised_total_capex(g, 2023)
    assert Flag.JUDGEMENT in whole.flags and "leases_inside_debt" in whole.notes


def test_a_figure_of_exactly_zero_is_still_the_figure_of_the_bridge():
    g = world(net_profit=[90, -9])  # -9 + 50 - 12 - 29 = 0
    assert fcf_normalised(g, 2023).value == D(0)
    rows = bridge(g, 2023)
    assert rows["result"].detail["which"] == "fcf_normalised" and rows["result"].value == D(0)


def test_a_refund_of_capex_is_added_whole_and_a_refund_of_principal_is_added():
    g = world(capex_ppe=[-90, 5])  # total capex -5 comes back: 150 - 12 + 5 and 150 + 5
    assert four(g) == [None, None, D(143), D(155)]
    rows = bridge(g, 2023)
    assert rows["result"].detail["which"] == "fcf_normalised_total_capex" and rows["capex"].value == D(5)
    assert fcf_normalised(world(lease_principal_paid=[-10, 3]), 2023).value == D(124)  # 150 + 3 - 29


def test_a_grid_with_no_year_has_a_gap_and_not_an_error():
    try:
        out = fcf_normalised(Grid([]), 2023)
    except IndexError:
        assert False, "an empty grid must give a gap, not an IndexError"  # noqa: B011
    assert out.value is None
