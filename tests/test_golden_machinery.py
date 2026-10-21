"""The golden harness itself, proven on a synthetic company (so it is exercised everywhere)."""

from golden_support import assert_table, fetch_and_read

from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_tickers,
)

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)


def test_trimmed_fixture_round_trips_through_the_whole_offline_pipeline(capsys, tmp_path):
    cache = tmp_path / "frozen"
    seed_golden(
        cache, cik=ACME_CIK,
        tickers=trim_tickers(tickers_payload([(ACME_CIK, "ACME", "Acme Corp"), (7, "ZZ", "Z")]),
                             ACME_CIK),
        submissions=trim_submissions(
            submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
            min_filed_year=2019),
        facts=trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", acme_rows()), min_end_year=2019),
        documents={acme_document_url(2021): trim_inline_document(acme_html(2021))},
        fetched_on="2026-10-21")
    report, accounts, lines = fetch_and_read(capsys, tmp_path / "run", cache, "ACME")
    # only the frozen filing is scanned; the others are said to be unavailable, never skipped
    scan = report["extension_scan"]
    assert sorted(scan.values(), key=str)[0] == "ok" and report["documents"] == 1
    assert [v.split(":")[0] for v in scan.values()].count("source_unavailable") == 2
    assert_table(lines, {"revenue": {2019: "100", 2020: "110", 2021: "120"},
                         "total_assets": {2021: "560"}, "cfo": {2020: "33"}})
