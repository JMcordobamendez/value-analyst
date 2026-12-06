"""The own-cash basis one figure at a time, on hand-built years: Y = [2022, 2023]."""

from datetime import date
from decimal import Decimal

from metric_support import grid, q

from valor.calc import MARKET, Val
from valor.metrics.blocks import OWN_CASH_NOT_RECORDED, net_debt_own_cash, own_cash
from valor.metrics.market import Market, adjusted_ev, adjusted_ev_own_cash, conservative_ev_own_cash, ev_ebit
from valor.metrics.ratios import net_debt_own_cash_ebit
from valor.model import Status
from valor.reasons import cell_sentence, explain, name_es
from valor.report import PLAIN_ABSENCE

D = Decimal
Y = [2022, 2023]
OWN = {"2023": {"id": 3, "amount": "40", "pdf_page": 2, "exceeds_liquid": False}}


def lines(**extra):
    base = {"st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60], "minorities_bs": [5, 5],
            "temporary_equity": [20, 20], "total_liabilities": [400, 400],
            "client_funds_obligations": [50, 50], "ebit": [90, 100]}
    return grid({**base, **extra}, years=Y)


def market():
    cap = Val("market_cap", D(1000), Status.OFFICIAL, flags=frozenset({MARKET}))
    return Market(price=Val("price", D(10), Status.OFFICIAL, flags=frozenset({MARKET})),
                  shares=Val("shares", D(100), Status.OFFICIAL), cap=cap, guard=None,
                  price_date=date(2024, 3, 31))


def test_the_own_cash_is_half_checked_judged_and_noted():
    cash = own_cash(OWN, 2023)
    assert cash.value == 40 and cash.status == Status.PDF_CHECKED_PARTIAL and cash.mark == "P½J"
    assert cash.notes == ("own_cash",) and cash.detail == {"own_cash_id": 3, "pdf_page": 2}


def test_an_own_cash_the_balance_cannot_hold_says_so():
    cash = own_cash({"2023": OWN["2023"] | {"exceeds_liquid": True}}, 2023)
    assert cash.notes == ("own_cash", "own_cash_exceeds_liquid")


def test_a_year_with_no_record_is_a_gap_that_says_so():
    cash = own_cash(OWN, 2022)
    assert cash.value is None and cash.status == Status.MISSING and cash.reason == OWN_CASH_NOT_RECORDED


def test_the_net_debt_on_own_cash_is_the_debt_less_the_own_cash():
    debt = net_debt_own_cash(lines(), 2023, OWN)
    assert debt.value == 60 and debt.mark == "P½J"  # 20 + 80 less 40
    assert "own_cash" in debt.notes


def test_a_year_with_no_record_has_no_net_debt_on_own_cash_and_never_the_first_basis():
    g = lines()
    for fn in (net_debt_own_cash, net_debt_own_cash_ebit):
        cell = fn(g, 2022, OWN)
        assert cell.value is None and cell.status == Status.MISSING
        assert cell.reason == "own_cash_not_recorded"  # not wrapped in missing_input:


def test_the_ratio_over_ebit_and_its_refusal_when_the_ebit_is_not_positive():
    assert q(net_debt_own_cash_ebit(lines(), 2023, OWN)) == D("0.6")
    losing = lines(ebit=[90, -5])
    cell = net_debt_own_cash_ebit(losing, 2023, OWN)
    assert cell.value is None and cell.status == Status.NOT_MEANINGFUL
    assert cell.reason == "denominator<=0:ebit"
    assert net_debt_own_cash(losing, 2023, OWN).value == 60


def test_the_adjusted_ev_takes_off_only_the_own_cash():
    g, m = lines(), market()
    ev = adjusted_ev_own_cash(g, 2023, m, OWN)
    assert ev.value == 1085 and ev.mark == "QP½J"  # 1,000 + 100 + 5 + 20 - 40
    assert adjusted_ev(g, 2023, m).value == 1065  # the first basis takes off all its 60 of cash
    assert ev.detail["balance_sheet_date"] == "2023-12-31"
    assert q(ev_ebit(g, 2023, ev)) == D("10.85")


def test_the_conservative_ev_keeps_the_client_obligations_out_and_takes_off_the_own_cash():
    ev = conservative_ev_own_cash(lines(), 2023, market(), OWN)
    assert ev.value == 1335  # 1,000 + 400 - 50 + 5 + 20 - 40
    assert "balance_sheet_date" in ev.detail
    assert ev.detail["balance_sheet_date"] == "2023-12-31"


def test_the_registry_knows_the_three_codes_and_their_order_does_not_mix_them_up():
    assert cell_sentence("own_cash_not_recorded") == "sin cifra de caja propia registrada para ese año"
    assert explain("own_cash_exceeds_liquid") == (
        "la caja propia registrada supera la caja que muestra el balance: se aceptó con la cita del informe")
    assert explain("own_cash") == (
        "caja propia leída de la página citada del informe y registrada a mano: es un juicio, "
        "no una cifra del balance")
    assert "own_cash_not_recorded" in PLAIN_ABSENCE


def test_the_names_of_the_new_figures_are_in_spanish():
    assert name_es("own_cash@2026") == "Caja propia"
    assert name_es("net_debt_own_cash") == "Deuda financiera neta (solo caja propia)"
    assert name_es("net_debt_own_cash_ebit") == "Deuda neta / EBIT (solo caja propia)"
    assert name_es("adjusted_ev_own_cash") == "VE ajustado (solo caja propia)"
    assert name_es("conservative_ev_own_cash") == "VE conservador (solo caja propia)"
