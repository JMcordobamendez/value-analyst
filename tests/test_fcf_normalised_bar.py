"""The bar of the section A5: one business written twice (US operating lease, IFRS 16) gives the same FCF
normalizado in each of its ten contract years, although the profit differs in every one."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics import capex
from valor.metrics.capex import capex_floor, maintenance_capex
from valor.metrics.normalised import fcf_normalised, fcf_normalised_total_capex
from valor.reasons import FAMILIES, cell_sentence, explain

D = Decimal
YEARS = list(range(2020, 2031))  # year 0 and ten years of contract
RENT, RATE, COSTS, RIGHT_OF_USE = D(100), D("0.05"), D(600), D(772)
CONTRACT = YEARS[1:]
SENTENCE = ("el suelo del capex de mantenimiento se calcula sobre una amortización que incluye la de los "
            "derechos de uso: puede cargar parte del alquiler dos veces y dejar la cifra más baja")


def _flat(value):
    return [None] + [value] * 10


def us_world():
    return grid({"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20),
                 "dep_ppe": _flat(20), "da_total": _flat(20), "net_profit": _flat(280)},
                years=YEARS, standard="us-gaap")


def ifrs_lines(*, dep_ppe: bool = True, dep_rou: bool = True, concept="ifrs-full:NoncurrentLeaseLiabilities"):
    depreciation = RIGHT_OF_USE / 10
    liability, interest, principal, balance = RIGHT_OF_USE, [None], [None], [None]
    for _ in range(10):
        opening = liability
        paid_interest = liability * RATE
        interest.append(paid_interest)
        principal.append(RENT - paid_interest)
        liability -= RENT - paid_interest
        balance.append(C(opening, concept=concept))
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20),
             "da_total": _flat(20 + depreciation),
             "net_profit": [None] + [D(1000) - COSTS - 20 - depreciation - i for i in interest[1:]],
             "lease_principal_paid": [None] + [-p for p in principal[1:]], "lease_noncurrent": balance}
    if dep_ppe:
        lines["dep_ppe"] = _flat(20)
    if dep_rou:
        lines["dep_rou"] = _flat(depreciation)
    return lines


def ifrs_world(**kw):
    return grid(ifrs_lines(**kw), years=YEARS, standard="ifrs-full")


def test_the_two_worlds_have_the_same_figure_in_each_contract_year_though_the_profit_differs():
    us, ifrs = us_world(), ifrs_world()
    for y in CONTRACT:
        for fn in (fcf_normalised, fcf_normalised_total_capex):
            assert fn(us, y).value == D(280), (fn.__name__, y)
            assert fn(ifrs, y).value == D(280), (fn.__name__, y)
    profits = {y: ifrs.v("net_profit", y).value for y in CONTRACT}
    assert len(set(profits.values())) == 10 and all(p != D(280) for p in profits.values())
    interest_year_1 = D(1000) - COSTS - 20 - RIGHT_OF_USE / 10 - profits[2021]
    assert interest_year_1 == D("38.6")  # 5 % of 772: the profit of year 1 is 264,2
    assert profits[2021] == D("264.20")  # 380 less 115,80 of lease cost (77,20 + 38,60): 116 in the spec
    assert profits[2030].quantize(D("0.01")) == D("298.05")  # 380 less 81,95: the spec's 82


def us_finance_world():
    lines = ifrs_lines(concept="us-gaap:FinanceLeaseLiabilityNoncurrent")
    return grid(lines, years=YEARS, standard="us-gaap")


def test_a_us_filer_with_finance_leases_on_the_same_schedule_has_the_same_figure_in_each_year():
    g = us_finance_world()
    for y in CONTRACT:
        for fn in (fcf_normalised, fcf_normalised_total_capex):
            assert fn(g, y).value == D(280), (fn.__name__, y)


def test_the_rent_is_in_the_figure_exactly_once_in_each_regime():
    once = D(1000) - COSTS - RENT - 20  # revenue less the other costs, the rent once, the capex of 20
    for world in (us_world(), ifrs_world()):
        for y in CONTRACT:
            assert fcf_normalised(world, y).value == once == D(280)


def test_the_floor_of_a_filer_with_dep_ppe_is_half_of_it_and_says_nothing_of_rights_of_use():
    out = capex_floor(ifrs_world(), 2025)
    assert out.value == D(10) and "floor_includes_rou" not in out.notes


def test_without_dep_ppe_and_dep_rou_the_ifrs_floor_holds_the_right_of_use_depreciation_and_says_so():
    g = ifrs_world(dep_ppe=False, dep_rou=False)
    floor = capex_floor(g, 2025)
    assert floor.value == D("48.6")  # half of 97,2
    assert {"floor_from_da_total", "floor_includes_rou", "assumed_zero:dep_rou@2025"} <= set(floor.notes)
    out = maintenance_capex(g, 2025)
    assert out.value == D(20) and "floor_exceeds_capex" in out.notes and "floor_includes_rou" in out.notes
    assert fcf_normalised(g, 2025).value == D(280)  # the capex caps it, the figure does not move
    assert "floor_includes_rou" in fcf_normalised(g, 2025).notes


def test_a_floor_that_subtracts_a_tagged_right_of_use_depreciation_does_not_say_it_holds_it():
    floor = capex_floor(ifrs_world(dep_ppe=False), 2025)
    assert floor.value == D(10) and "floor_from_da_total" in floor.notes  # half of 97,2 - 77,2
    assert "floor_includes_rou" not in floor.notes


def test_a_us_filer_with_only_operating_leases_gets_no_such_note():
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20), "da_total": _flat(20),
             "net_profit": _flat(280)}
    floor = capex_floor(grid(lines, years=YEARS, standard="us-gaap"), 2025)
    assert floor.value == D(10) and "floor_includes_rou" not in floor.notes


def test_a_us_filer_with_finance_leases_gets_the_note():
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20), "da_total": _flat(30),
             "net_profit": _flat(280), "lease_noncurrent": _flat(50)}
    floor = capex_floor(grid(lines, years=YEARS, standard="us-gaap"), 2025)
    assert floor.value == D(15) and "floor_includes_rou" in floor.notes  # half of 30, the note moves nothing


def test_a_us_filer_whose_finance_leases_start_in_the_last_year_gets_the_note_only_from_then():
    lines = {"revenue": [1000] * 11, "ppe_net": [200] * 11, "capex_ppe": _flat(-20), "da_total": _flat(30),
             "net_profit": _flat(280), "lease_noncurrent": [None] * 5 + [50] + [None] * 5}
    g = grid(lines, years=YEARS, standard="us-gaap")
    assert "floor_includes_rou" in capex_floor(g, 2025).notes
    assert "floor_includes_rou" not in capex_floor(g, 2024).notes


def test_a_tagged_zero_right_of_use_depreciation_is_not_held_in_the_floor_and_gets_no_note():
    lines = ifrs_lines(dep_ppe=False, dep_rou=False)
    lines["dep_rou"] = _flat(0)
    floor = capex_floor(grid(lines, years=YEARS, standard="ifrs-full"), 2025)
    assert floor.value == D("48.6") and "floor_includes_rou" not in floor.notes


def test_an_ifrs_filer_before_ifrs_16_gets_no_such_note():
    lines = {"revenue": [1000] * 3, "ppe_net": [200] * 3, "capex_ppe": [None, -20, -20],
             "da_total": [None, 30, 30], "net_profit": [None, 280, 280]}
    g = grid(lines, years=[2017, 2018, 2019], standard="ifrs-full")
    floor = capex_floor(g, 2018)
    assert floor.value == D(15) and "floor_includes_rou" not in floor.notes
    # the year IFRS 16 comes in force (it ends on 2019-12-31) does get it, with the same arithmetic
    floor = capex_floor(g, 2019)
    assert floor.value == D(15) and "floor_includes_rou" in floor.notes


def test_an_ifrs_filer_without_finance_leases_gets_the_note_and_a_us_filer_with_none_does_not():
    lines = {"revenue": [1000] * 3, "ppe_net": [200] * 3, "capex_ppe": [None, -20, -20],
             "da_total": [None, 30, 30], "net_profit": [None, 280, 280]}
    ifrs = capex_floor(grid(lines, years=[2020, 2021, 2022], standard="ifrs-full"), 2021)
    us = capex_floor(grid(lines, years=[2020, 2021, 2022], standard="us-gaap"), 2021)
    assert ifrs.value == us.value == D(15)
    assert "floor_includes_rou" in ifrs.notes and "floor_includes_rou" not in us.notes


def test_a_company_with_no_standard_and_no_finance_leases_gets_no_note():
    lines = {"revenue": [1000] * 3, "ppe_net": [200] * 3, "capex_ppe": [None, -20, -20],
             "da_total": [None, 30, 30], "net_profit": [None, 280, 280]}
    floor = capex_floor(grid(lines, years=[2020, 2021, 2022]), 2021)
    assert floor.value == D(15) and "floor_includes_rou" not in floor.notes


def test_a_floor_from_a_tagged_dep_ppe_never_gets_the_note_whatever_the_company():
    floor = capex_floor(ifrs_world(dep_rou=False), 2025)  # IFRS 16, dep_rou untagged, dep_ppe tagged
    assert floor.value == D(10) and floor.notes == ()


def test_a_right_of_use_depreciation_that_is_a_gap_leaves_a_gap_and_no_note():
    lines = ifrs_lines(dep_ppe=False, dep_rou=False)
    lines["dep_rou"] = [None] + [C(None, reason="unmapped_concept")] * 10
    floor = capex_floor(grid(lines, years=YEARS, standard="ifrs-full"), 2025)
    assert floor.value is None and "floor_includes_rou" not in floor.notes


def test_the_note_is_named_and_worded_by_hand():
    assert capex.FLOOR_INCLUDES_ROU == "floor_includes_rou"
    assert explain("floor_includes_rou") == SENTENCE
    assert cell_sentence("floor_includes_rou") == SENTENCE
    family = next(f for f in FAMILIES if f.prefix == "floor_includes_rou")
    assert family.note is True and family.shown is True
