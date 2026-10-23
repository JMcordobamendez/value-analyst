from decimal import Decimal

import pytest

from valor.calc import MARKET, calc, from_fact
from valor.marks import LEGEND, legend, mark, mark_of
from valor.model import Fact, Flag, Source, Status


@pytest.mark.parametrize(("status", "flags", "expected"), [
    (Status.OFFICIAL, (), "✓"),
    (Status.OFFICIAL_INCONSISTENT, (), "✓!"),
    (Status.OFFICIAL, (Flag.ESTIMATE,), "✓E"),
    (Status.OFFICIAL, (Flag.ESTIMATE, Flag.JUDGEMENT), "✓EJ"),
    (Status.OFFICIAL, (Flag.BASIS_BREAK,), "✓M"),
    (Status.OFFICIAL, (Flag.JUDGEMENT, Flag.BASIS_BREAK), "✓JM"),
    (Status.OFFICIAL, (Flag.RESTATED,), "✓R"),
    (Status.OFFICIAL, (Flag.RESTATED, Flag.JUDGEMENT, Flag.BASIS_BREAK), "✓JRM"),
    (Status.OFFICIAL, (Flag.BASIS_BREAK, Flag.NOT_IN_LATEST_PRESENTATION), "✓NM"),
    (Status.OFFICIAL, (Flag.BASIS_BREAK, Flag.RESTATED, Flag.ESTIMATE, Flag.JUDGEMENT,
                       Flag.NOT_IN_LATEST_PRESENTATION), "✓EJRNM"),
    (Status.OFFICIAL, (MARKET, Flag.RESTATED), "QR"),
    (Status.OFFICIAL, (MARKET,), "Q"),
    (Status.OFFICIAL, (MARKET, Flag.JUDGEMENT), "QJ"),
    (Status.OFFICIAL_INCONSISTENT, (MARKET,), "Q!"),
])
def test_the_mark_is_the_status_then_the_letters_in_a_fixed_order(status, flags, expected):
    assert mark_of(Decimal(1), status, frozenset(flags)) == expected


def test_a_figure_without_a_value_is_a_dash_whatever_its_flags():
    assert mark_of(None, Status.MISSING, frozenset({Flag.ESTIMATE})) == "—"


def test_the_mark_of_a_stored_fact_is_the_same_function():
    fact = Fact("c", "ebit", 2023, "2023-12-31", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), flags=(Flag.JUDGEMENT,))
    assert mark(fact) == "✓J"


def _fact(flags=(), detail=None):
    return Fact("c", "ebit", 2023, "2023-12-31", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), flags=tuple(flags), detail=detail or {})


@pytest.mark.parametrize(("flags", "detail", "expected"), [
    ((), {"gate_unchecked": True}, "✓G"),
    ((), {"original_basis_unknown": True}, "✓S"),
    ((), {"history": [{"basis_unknown": True}]}, "✓S"),
    ((Flag.NOT_IN_LATEST_PRESENTATION,), {}, "✓N"),
    ((Flag.RESTATED, Flag.NOT_IN_LATEST_PRESENTATION),
     {"gate_unchecked": True, "original_basis_unknown": True}, "✓RGSN"),
])
def test_a_stored_fact_keeps_the_g_s_and_n_marks_of_plan_1(flags, detail, expected):
    assert mark(_fact(flags, detail)) == expected
    assert from_fact(_fact(flags, detail)).mark == expected  # ...and so does the Val read from it


def test_a_metric_carries_the_g_s_and_n_of_every_input_it_was_computed_from():
    gate = from_fact(_fact(detail={"gate_unchecked": True}), "a")
    basis = from_fact(_fact(detail={"original_basis_unknown": True}), "b")
    moved = from_fact(_fact(flags=(Flag.NOT_IN_LATEST_PRESENTATION,)), "c")
    assert calc("x", lambda p, q, r: p + q + r, gate, basis, moved).mark == "✓GSN"
    assert calc("y", lambda p: p, gate).mark == "✓G"


def test_the_legend_explains_q_and_m_and_a_q_mark_is_not_read_as_official():
    line = legend(["Q", "✓JM", "—"])
    assert "Q market data" in line and "M average across a change of accounting basis" in line
    assert "official XBRL" in line  # from ✓JM
    assert legend(["Q"]) == "Marks: Q " + LEGEND["Q"]
    assert "✓! official, its statement fails an identity" in legend(["Q!"])
