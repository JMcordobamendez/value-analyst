"""A `valor fetch` stores the scan of the possible adjustments beside the company."""

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company

TERMS = {"impairment", "disposal_assets", "disposal_investments", "discontinued"}
KO_DISCONTINUED = [
    {"concept": "DiscontinuedOperationTaxEffectOfDiscontinuedOperation", "term": "discontinued"},
    {"concept": "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToNoncontrollingInterest",
     "term": "discontinued"}]
MU_ENTRY = [{"concept": "GainLossOnSalesOfAssetsAndAssetImpairmentCharges", "term": "impairment"}]


def test_a_sec_fetch_stores_the_scan(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("MU"), "MU")
    stored = stored_company(tmp_path, "sec:0000723125").detail["possible_adjustments"]
    assert isinstance(stored, dict)
    assert all(year.isdigit() and entries for year, entries in stored.items())
    assert all(set(e) == {"concept", "term"} and e["term"] in TERMS
               for entries in stored.values() for e in entries)


def test_the_scan_of_micron_is_the_one_measured_on_the_frozen_fixture(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("MU"), "MU")
    stored = stored_company(tmp_path, "sec:0000723125").detail["possible_adjustments"]
    assert stored == {"2017": MU_ENTRY, "2019": MU_ENTRY}


def test_a_company_with_nothing_to_hint_stores_an_empty_scan_not_a_missing_key(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    detail = stored_company(tmp_path, "sec:0000320193").detail
    assert "possible_adjustments" in detail and detail["possible_adjustments"] == {}


def test_the_scan_of_coca_cola_is_the_one_measured_on_the_frozen_fixture(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    stored = stored_company(tmp_path, "sec:0000021344").detail["possible_adjustments"]
    assert sorted(stored) == ["2017", "2018", "2025"]
    assert stored["2018"] == [
        *KO_DISCONTINUED, {"concept": "GoodwillAndIntangibleAssetImpairment", "term": "impairment"}]
    assert stored["2025"] == [{"concept": "DisposalGroupNotDiscontinuedOperationLossGainOnWriteDown",
                               "term": "disposal_assets"}]
    assert stored["2017"] == [
        *KO_DISCONTINUED,
        {"concept": "DisposalGroupNotDiscontinuedOperationLossGainOnWriteDown", "term": "disposal_assets"},
        {"concept": "GoodwillAndIntangibleAssetImpairment", "term": "impairment"},
        {"concept": "ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill", "term": "impairment"}]


@pytest.mark.parametrize("ticker", ["WMT"])
def test_a_scan_entry_the_name_alone_hints_is_stored_as_found(capsys, tmp_path, ticker):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    stored = stored_company(tmp_path, "sec:0000104169").detail["possible_adjustments"]
    assert list(stored) == ["2022"] and [e["term"] for e in stored["2022"]] == ["discontinued"]
