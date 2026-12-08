"""A `valor fetch` stores the scan of the possible adjustments beside the company."""

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company

from valor.cli import build_context
from valor.config import load_config

TERMS = {"impairment", "disposal_assets", "disposal_investments", "discontinued"}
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
    assert stored["2018"] == [{"concept": "GoodwillAndIntangibleAssetImpairment", "term": "impairment"}]
    assert stored["2025"] == [{"concept": "DisposalGroupNotDiscontinuedOperationLossGainOnWriteDown",
                               "term": "disposal_assets"}]
    assert stored["2017"] == [
        {"concept": "DisposalGroupNotDiscontinuedOperationLossGainOnWriteDown", "term": "disposal_assets"},
        {"concept": "GoodwillAndIntangibleAssetImpairment", "term": "impairment"},
        {"concept": "ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill", "term": "impairment"}]


def test_the_scan_of_walmart_is_empty_once_the_cash_and_tax_names_are_out(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("WMT"), "WMT")
    assert stored_company(tmp_path, "sec:0000104169").detail["possible_adjustments"] == {}


UL_ENTRY = [{"concept": ("GainLossRecognisedOnMeasurementToFairValueLessCostsToSellOrOnDisposalOfAssets"
                         "OrDisposalGroupsConstitutingDiscontinuedOperation"), "term": "discontinued"}]
DEO_ENTRY = [{"concept": "ImpairmentLossRecognisedInProfitOrLossPropertyPlantAndEquipment",
              "term": "impairment"}]


@pytest.mark.parametrize(("ticker", "expected"), [
    ("UL", {year: UL_ENTRY for year in ("2021", "2022", "2023", "2024")}),
    ("DEO", {year: DEO_ENTRY for year in ("2018", "2020", "2022", "2023", "2024")})])
def test_the_scan_of_the_other_frozen_sec_filers_is_the_one_measured(capsys, tmp_path, ticker, expected):
    """The fixtures carry 0 filing documents: only the standard concepts reach the scan."""
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    ctx = build_context(load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}))
    try:
        [company] = ctx.store.companies()
        assert company.detail["possible_adjustments"] == expected
    finally:
        ctx.store.close()
