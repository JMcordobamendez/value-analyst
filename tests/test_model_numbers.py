from decimal import Decimal

import pytest

from valor.model import Fact, Source, Status
from valor.numbers import same_value, tolerance, unit_of


def test_unit_of_integers_and_decimals():
    assert unit_of(Decimal("365817000000")) == Decimal("1000000")
    assert unit_of(Decimal("365817")) == Decimal("1")
    assert unit_of(Decimal("6.16")) == Decimal("0.01")
    assert unit_of(Decimal("0")) == Decimal("1")
    # rounded to the thousand
    assert unit_of(Decimal("15744231000")) == Decimal("1000")


def test_same_value_allows_rounding_between_scales():
    # one filing in thousands, the next in millions
    assert same_value(Decimal("365817000000"), Decimal("365817400000")) is True
    assert same_value(Decimal("365817000000"), Decimal("365800000000")) is False
    assert tolerance(Decimal("100"), Decimal("101")) == Decimal("0.5")
    # a short round number is exact, not "rounded to the million"
    assert same_value(Decimal("1000000"), Decimal("1400000")) is False


def test_fact_null_statuses_need_reason_and_no_value():
    ok = Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING,
              reason="not_tagged")
    assert ok.value is None
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING)
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
             value=Decimal(1), reason="x")
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.OFFICIAL)


def test_same_value_is_inclusive_at_exactly_the_tolerance():
    # 1,000,000 has unit 10,000, so the tolerance is 5,000
    assert same_value(Decimal("1000000"), Decimal("1005000")) is True
    assert same_value(Decimal("1000000"), Decimal("1005001")) is False


def test_unit_of_small_round_numbers_keeps_three_significant_digits():
    # a value is read as carrying at least 3 significant digits in BOTH directions: "2" and
    # "2.00" are 2.00, not 2 +- 0.5 (a per-share restatement 2.00 -> 2.40 is not "the same")
    assert unit_of(Decimal("2")) == Decimal("0.01")
    assert unit_of(Decimal("2.00")) == Decimal("0.01")
    assert unit_of(Decimal("20")) == Decimal("0.1")
    assert unit_of(Decimal("10")) == Decimal("0.1")
    assert unit_of(Decimal("50")) == Decimal("0.1")
    assert unit_of(Decimal("200")) == Decimal("1")
    assert unit_of(Decimal("2.5")) == Decimal("0.1")  # a printed decimal keeps its own exponent


def test_zero_contributes_no_unit_to_the_tolerance():
    assert same_value(Decimal("0"), Decimal("0.4")) is False
    assert same_value(Decimal("0.4"), Decimal("0")) is False
    assert same_value(Decimal("0"), Decimal("0.00")) is True
    assert same_value(Decimal("0"), Decimal("0.004")) is False  # its own unit is 0.001


def test_unit_of_caps_large_exponents_at_the_million_and_keeps_tiny_decimals():
    assert unit_of(Decimal("3E+12")) == Decimal("1E+6")
    assert unit_of(Decimal("0.0001")) == Decimal("0.0001")
    assert unit_of(Decimal("1E-7")) == Decimal("1E-7")


def test_small_round_values_are_not_the_same_as_a_clearly_different_one():
    assert same_value(Decimal("2.00"), Decimal("2.40")) is False
    assert same_value(Decimal("2"), Decimal("2.4")) is False
    assert same_value(Decimal("2.00"), Decimal("2.01")) is False
    assert same_value(Decimal("2.00"), Decimal("2.004")) is True
    assert same_value(Decimal("2.00"), Decimal("2")) is True


@pytest.mark.parametrize("bad", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_unit_of_rejects_non_finite_values(bad):
    with pytest.raises(ValueError):
        unit_of(bad)
