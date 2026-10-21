from decimal import Decimal

import pytest

from valor.model import INSUFFICIENT_HISTORY, Fact, Flag, Source, Status


def test_flags_are_the_ones_the_spec_names():
    assert {str(f) for f in Flag} == {
        "estimate", "judgement", "carve_out", "interim", "restated", "basis_break"}


def _fact(**kw):
    base = dict(company_id="x", line_item="revenue", fiscal_year=2023, period_end="2023-12-31",
                source=Source.SEC_XBRL, status=Status.MISSING)
    return Fact(**{**base, **kw})


def test_a_metric_without_enough_years_is_missing_with_its_reason_and_no_value():
    f = _fact(line_item="revenue_cagr_10y", reason=INSUFFICIENT_HISTORY)
    assert (f.status, f.value, f.reason) == (Status.MISSING, None, "insufficient_history")
    with pytest.raises(ValueError):
        _fact(value=Decimal(1), reason=INSUFFICIENT_HISTORY)  # a null status never carries a value
    with pytest.raises(ValueError):
        _fact()  # and always says why
