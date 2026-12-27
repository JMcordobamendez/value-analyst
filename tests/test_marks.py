from decimal import Decimal

import pytest

from valor.calc import MARKET, calc, from_fact
from valor.marks import LEGEND, PDF_MARK, legend, mark, mark_of, split_mark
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


# ---- the PDF marks (Plan 6, Task 12) ------------------------------------------------------------


@pytest.mark.parametrize(("status", "flags", "expected"), [
    (Status.PDF_CHECKED, (), "P"),
    (Status.PDF_CHECKED_PARTIAL, (), "P½"),
    (Status.PDF_SINGLE, (), "P¹"),
    (Status.PDF_CHECKED, (Flag.ESTIMATE,), "PE"),
    (Status.PDF_CHECKED_PARTIAL, (Flag.JUDGEMENT,), "P½J"),
    (Status.PDF_SINGLE, (Flag.JUDGEMENT, Flag.RESTATED), "P¹JR"),
    (Status.PDF_CHECKED_PARTIAL, (Flag.ESTIMATE, Flag.JUDGEMENT, Flag.RESTATED), "P½EJR"),
])
def test_the_pdf_statuses_have_their_marks(status, flags, expected):
    assert mark_of(Decimal(1), status, frozenset(flags)) == expected


def test_the_pdf_mark_table_names_the_three_states():
    assert PDF_MARK == {Status.PDF_CHECKED: "P", Status.PDF_CHECKED_PARTIAL: "P½",
                        Status.PDF_SINGLE: "P¹"}


@pytest.mark.parametrize(("status", "expected"), [
    (Status.PDF_CHECKED, "QP"), (Status.PDF_CHECKED_PARTIAL, "QP½"), (Status.PDF_SINGLE, "QP¹"),
    (Status.OFFICIAL, "Q"), (Status.OFFICIAL_INCONSISTENT, "Q!")])
def test_a_market_figure_on_a_pdf_balance_keeps_the_pdf_state_after_Q(status, expected):
    assert mark_of(Decimal(1), status, frozenset({MARKET})) == expected
    assert mark_of(Decimal(1), status, frozenset({MARKET, Flag.JUDGEMENT})) == expected + "J"


def test_a_carve_out_figure_has_the_mark_C():
    assert mark_of(Decimal(1), Status.PDF_SINGLE, frozenset({Flag.CARVE_OUT})) == "P¹C"
    # after M, the last letter
    assert mark_of(Decimal(1), Status.PDF_CHECKED, frozenset(
        {Flag.CARVE_OUT, Flag.BASIS_BREAK, Flag.NOT_IN_LATEST_PRESENTATION})) == "PNMC"
    fact = Fact("c", "ebit", 2019, "2019-12-31", Source.PDF, Status.PDF_SINGLE,
                value=Decimal(1), flags=(Flag.CARVE_OUT,))
    assert mark(fact) == "P¹C" and from_fact(fact).mark == "P¹C"


def test_the_metric_of_a_pdf_year_carries_the_weakest_status():
    def fact(status):
        return from_fact(Fact("c", "ebit", 2019, "2019-12-31", Source.PDF, status, value=Decimal(2)),
                         "x")
    official = from_fact(_fact(), "y")
    assert calc("r", lambda a, b: a / b, fact(Status.PDF_CHECKED_PARTIAL), official).mark == "P½"
    assert calc("r", lambda a, b, c: a / b / c, official, fact(Status.PDF_CHECKED_PARTIAL),
                fact(Status.PDF_CHECKED)).mark == "P½"
    assert calc("r", lambda a, b: a / b, fact(Status.PDF_CHECKED_PARTIAL),
                fact(Status.PDF_SINGLE)).mark == "P¹"


def test_split_mark_separates_two_character_marks():
    assert split_mark("P½JR") == ["P½", "J", "R"]
    assert split_mark("QP½") == ["Q", "P½"]
    assert split_mark("Q!") == ["Q!"] and split_mark("✓!") == ["✓!"]
    assert split_mark("P¹C") == ["P¹", "C"]
    assert split_mark("✓EJRGSNM") == ["✓", "E", "J", "R", "G", "S", "N", "M"]
    assert split_mark("—") == ["—"] and split_mark("P") == ["P"]


@pytest.mark.parametrize(("marks", "keys"), [
    (["QP½"], ["Q", "P½"]), (["P½JR"], ["P½", "J", "R"]), (["P"], ["P"]), (["P¹C"], ["P¹", "C"]),
    (["Q", "P", "—"], ["Q", "P", "—"]), (["Q!"], ["✓!", "Q"])])
def test_legend_explains_only_the_pdf_marks_that_appear(marks, keys):
    line = legend(marks)
    listed = [k for k in LEGEND if f"{k} {LEGEND[k]}" in line]
    assert listed == [k for k in LEGEND if k in keys]
    assert line.count(" · ") + 1 == len(keys)
    for k in ("P", "P½", "P¹", "C"):
        assert (f"{k} {LEGEND[k]}" in line) == (k in keys)


def test_the_legend_keeps_the_order_of_the_marks():
    assert list(LEGEND) == ["✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "I", "R", "G", "S", "N", "M", "C", "—"]
