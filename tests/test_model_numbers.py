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
