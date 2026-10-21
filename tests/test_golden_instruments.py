"""The golden instruments, shown to fail on bad data: an assertion that only ever saw good data
could be empty and nobody would know."""

import pytest
from golden_support import (
    GOLDEN,
    assert_identities_passed,
    assert_no_conflict_and_no_inconsistency,
    assert_restated,
    assert_table,
    golden_cache,
)

M = 10**6


def cell(value, status="official", **extra):
    return {"status": status, "value": str(value), **extra}


def test_assert_table_fails_on_a_wrong_value_a_wrong_status_and_a_missing_year():
    lines = {"revenue": {"2023": cell(5 * M)}}
    assert_table(lines, {"revenue": {2023: "5"}})
    with pytest.raises(AssertionError):
        assert_table(lines, {"revenue": {2023: "6"}})
    with pytest.raises(AssertionError):
        assert_table({"revenue": {"2023": cell(5 * M, "conflict")}}, {"revenue": {2023: "5"}})
    with pytest.raises(KeyError):
        assert_table(lines, {"revenue": {2022: "5"}})


def test_assert_table_per_share_lines_are_not_scaled():
    lines = {"eps": {"2023": cell("6.13")}}
    assert_table(lines, {"eps": {2023: "6.13"}}, millions=False)
    with pytest.raises(AssertionError):
        assert_table(lines, {"eps": {2023: "6.13"}})  # scaled by a million: must not match


def restated(value, history, flags=("restated",), status="official", mark="✓R"):
    return {"status": status, "value": str(value), "flags": list(flags), "mark": mark,
            "detail": {"history": [{"value": str(v)} for v in history]}}


GOOD = {"cfo": {"2017": restated(3 * M, [1 * M, 2 * M, 3 * M])}}


def test_assert_restated_accepts_the_whole_chain_and_pins_it():
    assert_restated(GOOD, {"cfo": {2017: "3"}})
    assert_restated(GOOD, {"cfo": {2017: "3"}}, {"cfo": ["1", "2", "3"]}, year=2017)


@pytest.mark.parametrize("bad", [
    restated(3 * M, [1 * M, 2 * M, 3 * M], flags=()),               # not flagged restated
    restated(3 * M, [1 * M, 2 * M, 3 * M], status="conflict"),      # a conflict
    restated(3 * M, [2 * M, 3 * M]),                                 # a chain cut short
    restated(3 * M, [1 * M, 2 * M, 4 * M]),                          # the last is not the value
    restated(2 * M, [1 * M, 2 * M, 3 * M]),                          # not the latest value
    restated(3 * M, [1 * M, 2 * M, 3 * M], mark="✓"),                # the reader sees no R
])
def test_assert_restated_fails_on_each_way_a_restatement_can_go_wrong(bad):
    with pytest.raises(AssertionError):
        assert_restated({"cfo": {"2017": bad}}, {"cfo": {2017: "3"}})


def test_assert_restated_fails_when_the_pinned_chain_differs():
    with pytest.raises(AssertionError):
        assert_restated(GOOD, {"cfo": {2017: "3"}}, {"cfo": ["9", "2", "3"]}, year=2017)


def test_assert_identities_passed_needs_every_year_to_have_held():
    gaps = {"identities_passed": {"bs_balance": [2019, 2020]},
            "identities_not_checked_or_failed": []}
    assert_identities_passed(gaps, {"bs_balance": range(2019, 2021)})
    with pytest.raises(AssertionError):
        assert_identities_passed(gaps, {"bs_balance": range(2019, 2022)})
    with pytest.raises(AssertionError):  # an identity that never ran is not a pass
        assert_identities_passed(gaps, {"cf_cash_roll": range(2019, 2020)})


def test_the_conflict_and_inconsistency_check_fails_on_either_and_ignores_other_years():
    ok = {"a": {"2023": cell(1)}}
    assert_no_conflict_and_no_inconsistency(ok, {2023})
    with pytest.raises(AssertionError):
        assert_no_conflict_and_no_inconsistency({"a": {"2017": cell(1, "conflict")}}, {2023})
    bad_year = {"a": {"2023": cell(1, "official_inconsistent")}}
    with pytest.raises(AssertionError):
        assert_no_conflict_and_no_inconsistency(bad_year, {2023})
    assert_no_conflict_and_no_inconsistency(bad_year, {2019})  # outside the years it bounds


def outcome_of_a_missing_fixture():
    """What golden_cache does for a ticker with no frozen data, as a plain word: a Skipped that
    escapes would end the test as 'skipped' and the run would still exit 0."""
    try:
        golden_cache("NOSUCHTICKER")
    except pytest.fail.Exception:
        return "fail"
    except pytest.skip.Exception:
        return "skip"
    return "returned"


def test_a_missing_fixture_fails_when_golden_is_required_and_skips_otherwise(monkeypatch):
    monkeypatch.setenv("VALOR_REQUIRE_GOLDEN", "1")
    assert outcome_of_a_missing_fixture() == "fail"
    monkeypatch.delenv("VALOR_REQUIRE_GOLDEN")
    assert outcome_of_a_missing_fixture() == "skip"
    monkeypatch.setenv("VALOR_REQUIRE_GOLDEN", "0")  # only "1" turns the gate on
    assert outcome_of_a_missing_fixture() == "skip"
    assert not (GOLDEN / "NOSUCHTICKER").exists()
