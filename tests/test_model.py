import dataclasses
from decimal import Decimal

import pytest

from valor import model
from valor.model import INSUFFICIENT_HISTORY, NULL_STATUSES, Fact, Flag, Source, Status


def test_flags_are_the_ones_the_spec_names():
    assert {str(f) for f in Flag} == {
        "estimate", "judgement", "carve_out", "interim", "restated", "basis_break",
        "not_in_latest_presentation", "image"}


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


@pytest.mark.parametrize(
    "status", [Status.MISSING, Status.CONFLICT, Status.UNVERIFIED, Status.NOT_MEANINGFUL])
def test_every_null_status_rejects_a_value_and_needs_a_reason(status):
    assert status in NULL_STATUSES
    with pytest.raises(ValueError):
        _fact(status=status, value=Decimal(1), reason="x")
    with pytest.raises(ValueError):
        _fact(status=status)
    assert _fact(status=status, reason="x").value is None


def test_pdf_single_is_not_a_null_status():
    assert Status.PDF_SINGLE not in NULL_STATUSES
    assert _fact(status=Status.PDF_SINGLE, value=Decimal(1)).value == Decimal(1)
    with pytest.raises(ValueError):
        _fact(status=Status.PDF_SINGLE)


def test_an_empty_reason_does_not_count_as_a_reason():
    with pytest.raises(ValueError):
        _fact(reason="")


def test_fact_is_frozen():
    f = _fact(reason="x")
    with pytest.raises(dataclasses.FrozenInstanceError):
        f.value = Decimal(1)  # type: ignore[misc]


def test_reason_constants_have_their_spec_values():
    assert model.NOT_TAGGED == "not_tagged"
    assert model.NO_FILING_FOR_YEAR == "no_filing_for_year"
    assert model.NO_MAPPING == "no_mapping"
    assert model.SPLIT_ADJUSTMENT_UNKNOWN == "split_adjustment_unknown"
    assert model.INSUFFICIENT_HISTORY == "insufficient_history"
