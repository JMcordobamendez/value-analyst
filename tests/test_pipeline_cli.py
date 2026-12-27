import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from valor.chart import load_us_gaap
from valor.cli import main
from valor.http import cache_key, seed_cache
from valor.model import Fact, Flag, Source, Status
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_TICKERS

from factories import (
    ACCN,
    ACME_CIK,
    ACME_FILINGS,
    FILED,
    FY_END,
    FY_START,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    seed_acme,
    seed_sec,
    seed_tickers,
)


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.lstrip().startswith(("{", "[")) else out)


def test_find_resolves_a_ticker_and_reports_scope(capsys, env):
    code, out = run(capsys, env, "find", "acme")
    assert code == 0 and out["ambiguous"] is False
    [c] = out["candidates"]
    assert (c["cik"], c["sic"], c["in_scope"]) == ("0000999999", "3571", True)


def test_fetch_stores_figures_and_documents_and_reports_the_run(capsys, env):
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "5")
    assert code == 0
    assert rep["fiscal_years"] == [2017, 2018, 2019, 2020, 2021]
    assert rep["currency"] == "USD" and rep["documents"] == 3
    assert rep["extension_scan"] == {a: "ok" for a in rep["extension_scan"]} and len(
        rep["extension_scan"]) == 3
    assert rep["inconsistent_years"] == [] and rep["restated_years"] == []
    assert rep["counts"]["official"] > 0 and rep["counts"]["missing"] > 0


def test_fetch_stores_the_versions_of_the_chart_and_the_mapping_it_ran_with(capsys, env):
    from valor.cli import build_context
    from valor.config import load_config

    assert run(capsys, env, "fetch", "ACME", "--years", "5")[0] == 0
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        detail = ctx.store.company("ACME").detail
    finally:
        ctx.store.close()
    assert (detail["chart_version"], detail["mapping_version"]) == (load_us_gaap()[0].version,
                                                                   load_us_gaap()[1].version)


def test_accounts_returns_hand_checked_values_with_marks(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")
    code, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert code == 0 and acc["fiscal_years"] == [2019, 2020, 2021]
    lines = {line["line_item"]: line for line in acc["lines"]}
    rev = lines["revenue"]["values"]
    assert [Decimal(rev[y]["value"]) for y in ("2019", "2020", "2021")] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    assert rev["2021"]["mark"] == "✓" and rev["2021"]["concept"] == "us-gaap:Revenues"
    assert Decimal(lines["capex_ppe"]["values"]["2021"]["value"]) == Decimal(-8_000_000)
    assert lines["gross_profit"]["values"]["2020"]["period_end"] == "2020-09-30"
    assert lines["total_assets"]["values"]["2021"]["value"] == "560000000"


def test_accounts_table_is_human_readable(capsys, env):
    run(capsys, env, "fetch", "ACME")
    code, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert code == 0 and "Revenue" in out and "120.0 ✓" in out


def test_gaps_lists_unmapped_extensions_and_what_could_not_be_checked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, gaps = run(capsys, env, "gaps", "ACME")
    assert code == 0
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert "gross_profit" not in gaps["not_tagged_by_line"]
    assert "ebit" in gaps["not_tagged_by_line"]
    checked = {r["identity"] for r in gaps["identities_not_checked_or_failed"]}
    assert "cf_net_change" in checked  # net change in cash is not tagged: not checked
    # and what did hold is said too, so a golden test can tell 'passed' from 'never ran'
    assert 2021 in gaps["identities_passed"]["bs_balance"]
    assert "cf_net_change" not in gaps["identities_passed"]


def test_unbalanced_balance_sheet_is_official_inconsistent_end_to_end(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", break_balance=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["inconsistent_years"] == [2021]
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assets = next(line for line in acc["lines"] if line["line_item"] == "total_assets")
    assert assets["values"]["2021"]["mark"] == "✓!"
    assert assets["values"]["2021"]["value"] == "560000000"  # kept
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["official_inconsistent"] == [
        {"fiscal_year": 2021, "failed_identities": ["bs_liabilities_equity_no_minorities"]}]


ARGS = ["--from", "2019-01-01", "--to", "2021-12-31", "--reason", "Extension of the filing"]


def ebit_2021(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    return next(line for line in acc["lines"] if line["line_item"] == "ebit")["values"]["2021"]


def test_an_override_applies_at_the_next_fetch_marks_its_figures_and_is_listed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert code == 0 and created["removed_at"] is None and created["semantic"] is False
    assert "undo with `valor override remove" in created["next"]
    ebit = ebit_2021(capsys, env)
    assert (ebit["value"], ebit["mark"], ebit["flags"]) == ("33000000", "✓J", ["judgement"])
    assert ebit["detail"] == {"override_id": created["id"], "override_semantic": False}
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["unmapped_extensions"] == []
    [listed] = gaps["overrides"]
    assert (listed["reason"], listed["semantic"], listed["sign"]) == (
        "Extension of the filing", False, 1)


def test_a_semantic_override_is_flagged_on_the_figure_and_in_the_listing(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS, "--semantic")
    assert ebit_2021(capsys, env)["detail"]["override_semantic"] is True
    assert run(capsys, env, "gaps", "ACME")[1]["overrides"][0]["semantic"] is True


def test_removing_an_override_puts_its_figures_back_to_missing_no_mapping(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert ebit_2021(capsys, env)["value"] == "33000000"

    code, gone = run(capsys, env, "override", "remove", str(created["id"]))
    assert code == 0 and gone["removed_at"] is not None
    # what `next` promises is what happens: the mapped value, or no_mapping if nothing maps it
    assert "revert to the mapped value, or to missing:no_mapping if no mapped concept is reported" \
        in gone["next"]
    ebit = ebit_2021(capsys, env)
    assert (ebit["status"], ebit["reason"], ebit["value"]) == ("missing", "no_mapping", None)
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert gaps["overrides"][0]["removed_at"] is not None  # kept on record, marked

    code, err = run(capsys, env, "override", "remove", str(created["id"]))
    assert code == 1 and err["error"] == "override" and "already removed" in err["message"]
    code, err = run(capsys, env, "override", "remove", "x")
    assert code == 1 and err["error"] == "usage"


def test_the_approval_step_no_longer_exists(capsys, env):
    code, err = run(capsys, env, "override", "approve", "1", "--non-interactive")
    assert code == 1 and err["error"] == "usage"  # a usage error is JSON on stdout, never exit 2
    code, err = run(capsys, env, "override", "approve", "1")  # parsed as a company named "approve"
    assert code == 1 and err["error"] == "usage"


def test_the_sign_of_an_override_defaults_to_the_lines_convention_and_can_be_forced(
        capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, capex = run(capsys, env, "override", "ACME", "acme:Capex", "capex_ppe", *ARGS)
    _, revenue = run(capsys, env, "override", "ACME", "acme:Sales", "revenue", *ARGS)
    _, forced = run(capsys, env, "override", "ACME", "acme:Spend", "capex_ppe", *ARGS,
                    "--sign", "1")
    assert (capex["sign"], revenue["sign"], forced["sign"]) == (-1, 1, 1)


def test_financial_company_stops_before_producing_any_figure(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", sic="6021")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 3 and err["error"] == "out_of_scope" and "financial company" in err["message"]
    code, status = run(capsys, env, "status")
    assert status["companies"] == []


def test_ambiguous_company_is_listed_not_resolved(capsys, tmp_path):
    from factories import seed_tickers
    seed_tickers(tmp_path / "data" / "cache", [(1, "AAA", "Holdings One"), (2, "BBB", "Holdings Two")])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "holdings")
    assert code == 2 and err["error"] == "ambiguous" and len(err["candidates"]) == 2


def test_unfetched_company_and_offline_miss_are_clean_errors(capsys, env):
    code, err = run(capsys, env, "accounts", "ACME")
    assert code == 1 and err["error"] == "not_fetched"
    code, err = run(capsys, env, "find", "ES0148396007")  # an ISIN is asked of GLEIF (Plan 5)
    assert code == 1 and err["error"] == "fetch" and "ES0148396007" in err["message"]


def test_status_lists_fetched_companies(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert (c["ticker"], c["fiscal_years"]) == ("ACME", [2019, 2020, 2021])


def test_status_does_not_list_years_the_company_has_no_filing_for(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "12")  # far more than the three years it has
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert c["fiscal_years"] == [2019, 2020, 2021]


def test_a_second_fetch_replaces_the_figures_instead_of_doubling_them(capsys, env):
    _, first = run(capsys, env, "fetch", "ACME", "--years", "3")
    _, second = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert first["facts"] == second["facts"] and second["facts"] > 0
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert len({line["line_item"] for line in acc["lines"]}) == len(acc["lines"])


def test_a_registrant_without_annual_reports_is_a_clean_error(capsys, tmp_path):
    from factories import (
        ACME_CIK,
        facts_payload,
        seed_sec,
        seed_tickers,
    )

    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "NEWC", "Newco Inc")])
    q_only = [{"concept": "Revenues", "unit": "USD", "start": "2026-04-01", "end": "2026-06-30",
               "val": 5, "accn": "0000999999-26-000001", "fy": 2026, "fp": "Q2",
               "form": "10-Q", "filed": "2026-08-01"}]
    seed_sec(cache, cik=ACME_CIK, name="Newco Inc", ticker="NEWC", sic="7372",
             facts=facts_payload(ACME_CIK, "Newco Inc", q_only), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "NEWC")
    assert code == 1 and err["error"] == "no_annual_reports"
    _, status = run(capsys, env, "status")
    assert status["companies"] == []


def test_a_company_can_be_fetched_and_read_by_its_cik(capsys, env):
    code, rep = run(capsys, env, "fetch", "999999", "--years", "3")
    assert code == 0 and rep["fiscal_years"] == [2019, 2020, 2021]
    code, acc = run(capsys, env, "accounts", "999999", "--years", "3")
    assert code == 0 and acc["ticker"] == "ACME"


def test_a_registrant_of_neither_us_gaap_nor_ifrs_is_out_of_scope_not_an_empty_company(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
                 end="2020-12-31", val=5, accn="0000999999-21-000009", fy=2020, form="20-F",
                 filed="2021-03-01")]
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="3571",
             facts=facts_payload(ACME_CIK, "Foreign Plc", rows), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "FORE")
    assert code == 3 and err["error"] == "out_of_scope" and "IFRS" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []


def test_an_unreadable_archive_page_is_a_note_in_the_run_not_a_failure(capsys, tmp_path):
    from factories import acme_rows
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows()), filings=ACME_FILINGS,
             archive={"CIK0000999999-submissions-001.json": None})
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and any(n.startswith("source_unavailable:") and "submissions-001" in n
                             for n in rep["notes"])


def truncate(cache_dir: Path, url: str) -> None:
    body = cache_dir / f"{cache_key(url)}.body"
    body.write_bytes(body.read_bytes()[: len(body.read_bytes()) // 2])


@pytest.mark.parametrize("url", [URL_TICKERS, URL_SUBMISSIONS.format(cik="0000999999"),
                                 URL_FACTS.format(cik="0000999999")], ids=["tickers", "submissions",
                                                                           "companyfacts"])
def test_a_truncated_cache_entry_is_a_clean_error_that_names_the_entry_to_delete(
        capsys, env, tmp_path, url):
    truncate(tmp_path / "data" / "cache", url)
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "fetch"
    assert url in err["message"] and "cache entry" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []  # nothing half-stored


def test_a_payload_of_the_wrong_shape_is_a_clean_error_too(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571", filings=ACME_FILINGS,
             facts=b'{"entityName":"x","facts":{"us-gaap":{"Revenues":{"units":{"USD":[{"end":'
                   b'"2021-09-30"}]}}}}}')
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "fetch" and "unusable" in err["message"]


def test_facts_without_any_monetary_amount_are_a_clean_error(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    rows = [dict(concept="WeightedAverageNumberOfDilutedSharesOutstanding", unit="shares",
                 start="2020-10-01", end="2021-09-30", val=5, accn="0000999999-21-000001",
                 fy=2021, filed="2021-11-01")]
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "normalise" and "currency" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []  # a failed first fetch leaves no trace


def test_a_database_from_a_newer_program_is_a_clean_error(capsys, env, tmp_path):
    import sqlite3
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    code, err = run(capsys, env, "status")
    assert code == 1 and err["error"] == "store" and "newer valor" in err["message"]


def test_a_split_after_the_last_annual_report_shows_in_the_run_and_the_per_share_lines(
        capsys, tmp_path):
    from factories import acme_rows
    rows = acme_rows() + [
        dict(concept="EarningsPerShareDiluted", unit="USD/shares", start="2020-10-01",
             end="2021-09-30", val="1.20", accn="0000999999-21-000001", fy=2021, filed="2021-11-01"),
        dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
             end="2021-10-20", val=100, accn="0000999999-21-000001", fy=2021, filed="2021-11-01"),
        dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
             end="2022-04-20", val=400, accn="0000999999-22-000007", fy=2022, fp="Q2",
             form="10-Q", filed="2022-05-01")]
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["share_count_check"] == "jump"
    assert any("split_adjustment_unknown" in n for n in rep["notes"])
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    eps = next(line for line in acc["lines"] if line["line_item"] == "eps_diluted")["values"]["2021"]
    assert (eps["status"], eps["reason"], eps["value"]) == ("missing", "split_adjustment_unknown",
                                                            None)


def test_interim_reports_are_kept_beside_the_ten_years_never_inside_them(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    _, report = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert report["interim"]["latest_period_end"] == "2022-06-30"
    assert report["interim"]["months_to_date"] == [3, 9] and report["interim"]["fiscal_year"] == 2022
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert acc["fiscal_years"] == [2019, 2020, 2021]  # no fiscal 2022 column from a 10-Q
    revenue = next(line for line in acc["lines"] if line["line_item"] == "revenue")
    assert revenue["values"]["2021"]["value"] == "120000000"
    from valor.cli import build_context
    from valor.config import load_config
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        interim = ctx.store.facts("sec:0000999999", interim=True)
    finally:
        ctx.store.close()
    assert {(f.period_start, f.period_end) for f in interim if f.line_item == "revenue"} == {
        ("2021-10-01", "2021-12-31"), ("2020-10-01", "2020-12-31"), ("2022-04-01", "2022-06-30"),
        ("2021-10-01", "2022-06-30"), ("2021-04-01", "2021-06-30"), ("2020-10-01", "2021-06-30")}
    assert all(Flag.INTERIM in f.flags for f in interim)


def test_without_an_interim_report_the_run_says_so(capsys, env):
    _, report = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert report["interim"] == {
        "figures": 0, "note": "no interim report after the last annual report"}


def test_a_short_history_is_said_not_padded(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "12")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "12")
    assert acc["history"] == {"requested": 12, "with_data": 3, "first": 2019, "short": True}
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert acc["history"]["short"] is False


# ---- ranked concepts, overrides that must show their effect, tickers -----------------------


def lease_2021(capsys, env):
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    return next(line for line in acc["lines"] if line["line_item"] == "lease_current")["values"]["2021"]


@pytest.fixture
def env_lease(tmp_path):
    seed_acme(tmp_path / "data" / "cache", lease_conflict=True)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def test_an_override_on_a_line_in_conflict_resolves_it_and_the_report_says_so(capsys, env_lease):
    run(capsys, env_lease, "fetch", "ACME", "--years", "3")
    assert lease_2021(capsys, env_lease)["value"] is None  # equal-rank synonyms disagree
    _, created = run(capsys, env_lease, "override", "ACME", "us-gaap:FinanceLeaseLiabilityCurrent",
                     "lease_current", *ARGS)
    code, rep = run(capsys, env_lease, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert (row["id"], row["effect"], row["figures"]) == (created["id"], "applied", 1)
    cell = lease_2021(capsys, env_lease)
    assert (cell["value"], cell["mark"]) == ("12000000", "✓J")
    _, gaps = run(capsys, env_lease, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "applied" and gaps["overrides"][0]["figures"] == 1


def test_an_override_that_changes_nothing_says_why_instead_of_claiming_it_applied(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "acme:Typo", "ebit", *ARGS)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert row["effect"] == "no_effect" and row["figures"] == 0 and "spelling" in row["why"]
    assert any("acme:Typo" in n and "no figure" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "no_effect"


def test_a_label_key_override_says_to_run_pdf_recheck(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, created = run(capsys, env, "override", "ACME", "Subscription revenue", "ebit", *ARGS)
    assert code == 0 and "valor pdf-recheck ACME" in created["next"]
    assert "valor fetch" not in created["next"] and "changes nothing" not in created["next"]
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "no_effect"


def test_a_removed_override_reports_as_removed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "override", "remove", str(created["id"]))
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "removed"


def test_a_bad_date_is_an_override_error_not_a_traceback(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "ebit", "--from", "2019-13-01",
                    "--to", "2021-12-31", "--reason", "x")
    assert code == 1 and err["error"] == "override" and "must be dates" in err["message"]


def test_values_a_figure_did_not_use_are_listed_in_gaps(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", lease_conflict=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert any(g["line_item"] == "lease_current" for g in gaps["unavailable_or_disputed"])
    assert gaps["also_reported_not_used"] == []  # a conflict has no winner to shadow anything


def test_the_table_says_when_the_split_check_could_not_be_made(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "Per-share lines: split check not_available" in out


@pytest.fixture
def env_brk(tmp_path):
    seed_acme(tmp_path / "data" / "cache", ticker="BRK-B", extra_tickers=("BRK-A",))
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.mark.parametrize("spelling", ["BRK.B", "brk b", "BRK/B", "BRK-B", "brk-a", "BRK.A"])
def test_a_dotted_ticker_works_in_every_command_after_the_fetch(capsys, env_brk, spelling):
    code, rep = run(capsys, env_brk, "fetch", "BRK.B", "--years", "3")
    assert code == 0 and rep["fiscal_years"] == [2019, 2020, 2021]
    code, acc = run(capsys, env_brk, "accounts", spelling, "--years", "3")
    assert code == 0 and acc["fiscal_years"] == [2019, 2020, 2021]
    code, gaps = run(capsys, env_brk, "gaps", spelling)
    assert code == 0 and gaps["company"] == "Acme Corp"
    code, created = run(capsys, env_brk, "override", spelling, "acme:SubscriptionRevenue", "ebit",
                        *ARGS)
    assert code == 0 and created["company_id"] == "sec:0000999999"
    code, again = run(capsys, env_brk, "fetch", spelling, "--years", "3")
    assert code == 0 and again["overrides"][0]["effect"] == "applied"


# ---- additions carried from the reviews of tasks 9-16 ---------------------------------------


def test_an_override_on_an_unknown_chart_line_is_an_override_error_not_a_traceback(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "no_such_line", *ARGS)
    assert code == 1 and err["error"] == "override" and "unknown chart line" in err["message"]


def reseed_document(tmp_path, year, body):
    seed_cache(tmp_path / "data" / "cache", acme_document_url(year), body, "2026-10-21")


def test_a_refusal_stops_the_document_requests_and_records_the_rest_as_unavailable(tmp_path):
    from datetime import date

    from valor.chart import load_us_gaap
    from valor.http import CachedFetcher
    from valor.pipeline import fetch_sec
    from valor.sec.client import SecClient
    from valor.store import Store

    cache = tmp_path / "cache"
    seed_acme(cache)
    for year in (2019, 2020, 2021):  # the documents are not cached: every one would be requested
        for suffix in (".body", ".meta.json"):
            (cache / f"{cache_key(acme_document_url(year))}{suffix}").unlink()
    calls: list[str] = []

    def refuse(url, headers):
        calls.append(url)
        return 403, b""

    fetcher = CachedFetcher(cache, user_agent="Test Agent test@example.com", min_interval=0,
                            transport=refuse, today=lambda: date(2026, 10, 21))
    chart, mapping = load_us_gaap()
    store = Store(tmp_path / "valor.sqlite")
    try:
        report = fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, mapping,
                           "0000999999", years=3)
    finally:
        store.close()
    assert len(calls) == 1  # the refusal ended the loop: no further request
    assert report.documents == 0 and report.facts > 0
    assert set(report.extension_scan) == set(ACCN.values())
    assert all(v.startswith("source_unavailable:") for v in report.extension_scan.values())
    assert sum("not requested" in v for v in report.extension_scan.values()) == 2
    assert any("refused" in n for n in report.notes)


def test_a_company_extension_of_a_sec_filing_reaches_the_scan_of_possible_adjustments(
        capsys, env, tmp_path):
    fact = (b'<ix:nonFraction name="acme:ImpairmentOfOwnThing" contextRef="FY" unitRef="usd" '
            b'scale="6">5</ix:nonFraction>')
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", fact + b"</p>"))
    assert run(capsys, env, "fetch", "ACME", "--years", "5")[0] == 0
    from valor.store import Store

    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        detail = store.company("ACME").detail
    finally:
        store.close()
    assert detail["possible_adjustments"] == {
        "2021": [{"concept": "ImpairmentOfOwnThing", "term": "impairment"}]}


def test_an_inline_document_that_cannot_be_read_is_unscannable_never_no_inline_xbrl(
        capsys, env, tmp_path):
    reseed_document(tmp_path, 2021, acme_html(2021)[:-20])  # cut off: not well-formed XML
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["documents"] == 3
    assert rep["extension_scan"][ACCN[2021]].startswith("unscannable:xml_error")
    assert rep["extension_scan"][ACCN[2020]] == "ok"
    assert any("could not be scanned" in n for n in rep["notes"])
    assert not any("no inline XBRL" in n for n in rep["notes"])


def test_a_document_over_the_size_limit_is_unscannable_and_not_stored(
        capsys, env, monkeypatch):
    monkeypatch.setattr("valor.documents.MAX_DOCUMENT_BYTES", 100)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["documents"] == 0
    assert all(v.startswith("unscannable:too_large") for v in rep["extension_scan"].values())


def test_a_document_nested_too_deep_is_unscannable(capsys, env, monkeypatch):
    from valor.documents import DocumentTooDeep

    def too_deep(*args, **kwargs):
        raise DocumentTooDeep("depth 3000")

    monkeypatch.setattr("valor.pipeline.store_document", too_deep)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert all(v == "unscannable:too_deep:depth 3000" for v in rep["extension_scan"].values())


def test_inline_facts_that_could_not_be_read_are_named_in_the_run_and_in_gaps(
        capsys, env, tmp_path):
    odd = (b'<ix:nonFraction name="acme:Odd" contextRef="NOPE" unitRef="usd">1</ix:nonFraction>'
           b"</p>")
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", odd))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert any("acme:Odd" in n and "unknown_context" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["unread_inline_facts"] == [
        {"concept": "acme:Odd", "reason": "unknown_context", "document": ACCN[2021]}]


def own_revenue_rows(*extra):
    return [dict(concept="Revenues", unit="USD", start="2020-10-01", end="2021-09-30", val=5,
                 accn=ACCN[2021], fy=2021, filed=FILED[2021]), *extra]


def seed_rows(tmp_path, rows):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def test_two_period_ends_sharing_a_fiscal_year_label_are_named_in_the_run_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    rows = [dict(r, fy=2021) if r["accn"] == ACCN[2020] else r for r in acme_rows()]
    env = seed_rows(tmp_path, rows)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert any("2021" in n and "2020-09-30" in n and "2021-09-30" in n and "label" in n
               for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["label_collisions"] == {"2021": ["2020-09-30", "2021-09-30"]}


def test_a_reporting_currency_decided_by_a_tie_is_said(capsys, tmp_path):
    env = seed_rows(tmp_path, own_revenue_rows(
        dict(concept="Revenues", unit="EUR", start="2020-10-01", end="2021-09-30", val=5,
             accn=ACCN[2021], fy=2021, filed=FILED[2021])))
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "1")
    assert code == 0 and rep["currency"] == "EUR"
    assert any("tie" in n and "EUR" in n and "USD" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["currency_tie"] == ["EUR", "USD"]


def test_a_profit_whose_minorities_gate_was_not_checked_is_marked_and_listed(capsys, tmp_path):
    env = seed_rows(tmp_path, own_revenue_rows(
        dict(concept="NetIncomeLoss", unit="USD", start="2020-10-01", end="2021-09-30", val=3,
             accn=ACCN[2021], fy=2021, filed=FILED[2021])))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "1")
    assert any("net_profit" in n and "not checked" in n for n in rep["notes"])
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "1")
    profit = next(line for line in acc["lines"] if line["line_item"] == "net_profit")
    assert profit["values"]["2021"]["mark"] == "✓G"
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["gate_unchecked"] == [
        {"line_item": "net_profit", "fiscal_year": 2021, "gates": ["us-gaap:MinorityInterest"]}]


def test_the_gate_note_names_the_interim_period_not_just_its_end():
    from valor.pipeline import gate_unchecked_note
    note = gate_unchecked_note([
        {"line_item": "net_profit", "fiscal_year": 2025, "period_start": "2024-12-29",
         "period_end": "2025-03-29", "months": 3, "interim": True, "gates": ["g"]},
        {"line_item": "net_profit", "fiscal_year": 2025, "period_start": "2024-09-29",
         "period_end": "2025-03-29", "months": 6, "interim": True, "gates": ["g"]},
        {"line_item": "net_profit", "fiscal_year": 2021, "gates": ["g"]}])
    assert "net_profit 2024-12-29..2025-03-29 (interim, 3 months)" in note
    assert "net_profit 2024-09-29..2025-03-29 (interim, 6 months)" in note
    assert note.endswith("net_profit 2021")


def test_a_fault_in_the_interim_figures_is_a_clean_error_and_stores_nothing(
        capsys, env, monkeypatch):
    from valor.interim import InterimFault

    def boom(*args, **kwargs):
        raise InterimFault("balance: a selection without a chosen value")

    monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "normalise"
    assert "interim" in err["message"] and "a selection without a chosen value" in err["message"]
    assert "fault of the program" in err["message"]
    assert run(capsys, env, "status")[1]["companies"] == []


def test_a_year_no_filing_reports_is_not_an_identity_failure_in_gaps(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")  # 2017 and 2018 predate every report
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert all(r["identity"] != "skipped_years" for r in gaps["identities_not_checked_or_failed"])
    assert "skipped_years" not in gaps["identities_passed"]


# ---- marks ---------------------------------------------------------------------------------


def fact_with(*, flags=(), detail=None, status=Status.OFFICIAL):
    return Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, status,
                value=Decimal(1), flags=flags, detail=detail or {})


@pytest.mark.parametrize("fact, expected", [
    (fact_with(), "✓"),
    (fact_with(status=Status.OFFICIAL_INCONSISTENT), "✓!"),
    (fact_with(flags=(Flag.JUDGEMENT,)), "✓J"),
    (fact_with(flags=(Flag.ESTIMATE, Flag.JUDGEMENT)), "✓EJ"),
    (fact_with(flags=(Flag.RESTATED,)), "✓R"),
    (fact_with(detail={"gate_unchecked": ["us-gaap:MinorityInterest"]}), "✓G"),
    (fact_with(detail={"original_basis_unknown": True}), "✓S"),
    (fact_with(detail={"history": [{"value": None, "basis_unknown": True}]}), "✓S"),
    (fact_with(flags=(Flag.JUDGEMENT, Flag.RESTATED),
               detail={"gate_unchecked": ["x"], "original_basis_unknown": True}), "✓JRGS"),
    (fact_with(detail={"history": [{"value": "1"}, {"value": "2"},
                                   {"value": None, "basis_unknown": True}]}), "✓S"),
    (fact_with(detail={"history": [{"value": "1"}]}), "✓"),
], ids=["plain", "inconsistent", "judgement", "estimate+judgement", "restated", "gate",
        "original-basis", "history-basis", "all", "history-unknown-in-a-later-entry",
        "history-without-unknown-basis"])
def test_a_mark_shows_every_caveat_a_figure_carries(fact, expected):
    from valor.marks import mark
    assert mark(fact) == expected


def test_a_figure_without_a_value_has_no_mark():
    from valor.marks import mark
    missing = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
                   reason="not_tagged", detail={"gate_unchecked": ["x"]})
    assert mark(missing) == "—"


def test_the_table_ends_with_a_legend_of_the_marks_it_shows(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    last = out.rstrip("\n").splitlines()[-1]
    assert last.startswith("Marks: ✓ official XBRL") and "— no value" in last
    assert "judgement" not in last and "S " not in last
    run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "J judgement" in out.rstrip("\n").splitlines()[-1]


def test_the_s_mark_is_explained_as_a_per_share_basis_not_a_source_level():
    from valor.marks import legend
    line = legend(["✓S", "✓!", "✓RG", "—"])
    assert "S per-share basis" in line and "R restated" in line and "G minorities" in line
    assert "✓! official, its statement fails an identity" in line


# ---- the User-Agent never reaches an output; every error is JSON ---------------------------

UA = "Zed Quux zed.quux@corp.example"


def online_env(tmp_path, ua=UA + "\r\n"):
    seed_acme(tmp_path / "data" / "cache")
    for url in (URL_TICKERS,):  # an empty cache entry makes the (fake) network the only way on
        for suffix in (".body", ".meta.json"):
            (tmp_path / "data" / "cache" / f"{cache_key(url)}{suffix}").unlink()
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_SEC_USER_AGENT": ua,
            "VALOR_OFFLINE": "0"}


def with_transport(monkeypatch, transport):
    import functools

    from valor.http import CachedFetcher
    monkeypatch.setattr("valor.cli.CachedFetcher",
                        functools.partial(CachedFetcher, transport=transport, min_interval=0))


def test_a_transport_error_that_echoes_the_user_agent_is_redacted_in_the_output(
        capsys, tmp_path, monkeypatch):
    from valor.http import FetchError

    def leaky(url, headers):
        raise FetchError(f"{url}: Illegal header value {headers['User-Agent']!r} "
                         f"(also {headers['User-Agent'].encode('unicode_escape').decode()})")

    with_transport(monkeypatch, leaky)
    code, err = run(capsys, online_env(tmp_path), "fetch", "ACME")
    text = json.dumps(err)
    assert code == 1 and err["error"] == "fetch" and "<redacted>" in err["message"]
    assert "quux" not in text.lower() and "corp.example" not in text and "Zed" not in text


def test_the_user_agent_sent_is_the_stripped_one(capsys, tmp_path, monkeypatch):
    seen = []

    def spy(url, headers):
        seen.append(headers["User-Agent"])
        return 404, b""

    with_transport(monkeypatch, spy)
    run(capsys, online_env(tmp_path), "fetch", "ACME")
    assert seen == [UA]


def test_any_email_looking_token_in_an_error_is_redacted(capsys, tmp_path, monkeypatch):
    from valor.http import FetchError

    def odd(url, headers):
        raise FetchError("the server said: contact someone.else@other.example for help")

    with_transport(monkeypatch, odd)
    _, err = run(capsys, online_env(tmp_path), "fetch", "ACME")
    assert "other.example" not in err["message"] and "<redacted>" in err["message"]


def test_a_user_agent_with_a_control_character_is_a_config_error_that_does_not_echo_it(
        capsys, tmp_path):
    env = online_env(tmp_path, ua="Zed\x00 Quux zed.quux@corp.example")
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "config" and "control character" in err["message"]
    assert "quux" not in json.dumps(err).lower()


def test_a_hundred_years_is_allowed_and_each_command_has_its_own_default(capsys, env):
    from valor.cli import build_parser
    assert run(capsys, env, "fetch", "ACME", "--years", "100")[0] == 0
    assert run(capsys, env, "accounts", "ACME", "--years", "100")[0] == 0
    parser = build_parser()
    assert parser.parse_args(["fetch", "ACME"]).years == 12
    assert parser.parse_args(["accounts", "ACME"]).years == 10


@pytest.mark.parametrize("years", ["0", "-1", "abc", "101", "2.5"])
@pytest.mark.parametrize("command", ["fetch", "accounts"])
def test_years_must_be_a_whole_number_from_one_to_a_hundred(capsys, env, command, years):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, before = run(capsys, env, "accounts", "ACME", "--years", "3")
    code, err = run(capsys, env, command, "ACME", "--years", years)
    assert code == 1 and err["error"] == "usage"  # never argparse's own exit code 2
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[1] == before  # nothing deleted


@pytest.mark.parametrize("bad_id", ["\u00b2", "9" * 29, "1" * 5000, "-1", "1.5", "\u0661"],
                         ids=["superscript", "too-big", "5000-digits", "negative", "decimal",
                              "arabic-digit"])
def test_override_remove_with_an_odd_id_is_a_usage_error(capsys, env, bad_id):
    code, err = run(capsys, env, "override", "remove", bad_id)
    assert code == 1 and err["error"] == "usage"


def test_a_data_dir_that_is_a_file_is_a_clean_error(capsys, tmp_path):
    (tmp_path / "afile").write_text("x")
    code, err = run(capsys, {"VALOR_DATA_DIR": str(tmp_path / "afile"), "VALOR_OFFLINE": "1"},
                    "status")
    assert code == 1 and err["error"] == "io"


def test_a_documents_folder_that_cannot_be_written_is_a_clean_error_and_leaves_nothing(
        capsys, env, tmp_path):
    (tmp_path / "data" / "documents").write_text("in the way")
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "io"
    assert run(capsys, env, "status")[1]["companies"] == []


def test_a_database_that_is_not_one_is_a_clean_error(capsys, env, tmp_path):
    (tmp_path / "data" / "valor.sqlite").write_bytes(b"this is not a database" * 100)
    code, err = run(capsys, env, "status")
    assert code == 1 and err["error"] == "database"


def test_every_error_code_is_snake_case_and_names_a_kind_of_error_not_a_class():
    from valor.cli import ERROR_CODES
    code = re.compile(r"^[a-z]+(_[a-z]+)*$")
    assert ERROR_CODES and all(code.match(c) for c in ERROR_CODES.values())
    assert all(code.match(c) for c in ("usage", "ambiguous", "not_found", "not_fetched",
                                       "out_of_scope", "no_annual_reports", "internal"))


def test_a_corrupt_stored_detail_is_a_clean_error(capsys, env, tmp_path):
    import sqlite3
    run(capsys, env, "fetch", "ACME", "--years", "3")
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    raw.execute("UPDATE company SET detail = '{broken'")
    raw.commit()
    raw.close()
    code, err = run(capsys, env, "gaps", "ACME")
    assert code == 1 and err["error"] == "internal"


def test_an_unexpected_exception_is_one_redacted_json_line_unless_debugging(
        capsys, env, monkeypatch):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code, err = run(capsys, env, "status")
    assert (code, err["error"]) == (1, "internal") and err["message"] == "boom for <redacted>"


@pytest.mark.parametrize("value", ["1", "true", "YES", "on"])
def test_debugging_prints_a_redacted_traceback_and_still_exits_1(capsys, env, monkeypatch, value):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": value})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out)["error"] == "internal"
    assert "Traceback" in err and "RuntimeError: boom for <redacted>" in err
    assert "host.example" not in err and "a.person" not in err


@pytest.mark.parametrize("value", ["0", "false", "no", "off", "", "maybe"])
def test_debugging_is_off_unless_the_value_says_yes(capsys, env, monkeypatch, value):
    def boom(ctx, args):
        raise RuntimeError("boom")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": value})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out)["error"] == "internal" and "Traceback" not in err


def test_an_ambiguous_stored_ticker_is_listed_with_exit_code_2(capsys, env, tmp_path):
    from valor.store import Company, Store
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_company(Company("sec:1", "One Inc", ticker="DUP"))
    store.upsert_company(Company("sec:2", "Two Inc", ticker="DUP"))
    store.close()
    code, err = run(capsys, env, "accounts", "DUP")
    assert code == 2 and err["error"] == "ambiguous"
    assert {c["company_id"] for c in err["candidates"]} == {"sec:1", "sec:2"}


def test_the_cli_reads_its_config_only_from_the_isolated_home(capsys, env, tmp_path):
    cfg = Path.home() / ".config" / "valor"
    assert "pytest" in str(cfg)  # conftest made HOME a temp dir: check before writing anything
    cfg.mkdir(parents=True)
    (cfg / "config.toml").write_text("this is [not toml")
    code, err = run(capsys, {}, "status")
    assert code == 1 and err["error"] == "config"


def test_redact_leaves_our_own_text_alone_and_only_hides_plausible_secrets():
    from valor.cli import redact
    assert redact("SEC needs a User-Agent under ~/.config/valor/config.toml", ["a", "valor"]) == (
        "SEC needs a User-Agent under ~/.config/valor/config.toml")  # short, no "@": not a secret
    assert redact("sent by Zed Quux zed@x.io today", ["Zed Quux zed@x.io"]) == "sent by <redacted> today"
    assert redact("sent by abcdefgh today", ["abcdefgh"]) == "sent by <redacted> today"  # 8 chars
    assert redact("sent by abcdefg today", ["abcdefg"]) == "sent by abcdefg today"  # 7, no "@"
    assert redact("sent by a@b today", ["a@b"]) == "sent by <redacted> today"  # has an "@"
    assert redact("write to someone@host.example", []) == "write to <redacted>"


def test_the_missing_user_agent_message_keeps_its_example(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "0"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 1 and err["error"] == "config"
    assert '"Jane Doe' in err["message"] and "<redacted>" not in err["message"]


def test_a_second_writer_gets_a_clear_message_and_exit_1(capsys, env, tmp_path, monkeypatch):
    import sqlite3

    import valor.store as store_module
    run(capsys, env, "fetch", "ACME", "--years", "3")
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT", 0.05)
    holder = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    holder.execute("BEGIN IMMEDIATE")  # another valor command is in the middle of a write
    before = tree(tmp_path)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "store"
    assert "another valor command is writing; try again" in err["message"]
    code, err = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert code == 1 and "another valor command is writing" in err["message"]
    holder.rollback()
    holder.close()
    assert tree(tmp_path) == before
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[0] == 0  # readers were never blocked


def test_a_document_error_that_carries_an_email_is_redacted_in_the_run_and_in_gaps(
        capsys, tmp_path, monkeypatch):
    import valor.pipeline as pipeline
    from valor.http import FetchError

    def leaky(*args, **kwargs):
        raise FetchError("the server wrote back to leaky.person@host.example")

    monkeypatch.setattr(pipeline, "store_document", leaky)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    seed_acme(tmp_path / "data" / "cache")
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and any(v.startswith("source_unavailable:") for v in rep["extension_scan"].values())
    _, gaps = run(capsys, env, "gaps", "ACME")
    for text in (json.dumps(rep), json.dumps(gaps)):
        assert "leaky" not in text and "host.example" not in text and "<redacted>" in text
    import sqlite3
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    stored = raw.execute("SELECT detail FROM company").fetchone()[0]
    raw.close()
    assert "host.example" not in stored


def test_the_legend_explains_the_n_mark_and_the_engine_guide_lists_exactly_the_marks():
    from valor.marks import LEGEND, legend
    line = legend(["✓N"])
    assert "N not re-reported, under this line's concepts, by the latest filing that presents" in line
    assert "inside another line, or be tagged under another concept" in line
    readme = (Path(__file__).resolve().parent.parent / "docs/engine.md").read_text(encoding="utf-8")
    block = readme.split("Marks, as printed beside each figure", 1)[1].split("\n\n", 1)[0]
    listed = re.findall(r"`([^`]+)`", block.split("used):", 1)[1])
    assert [m for m in listed if m != "valor gaps"] == list(LEGEND)  # same marks, same order


def test_the_legend_of_nothing_is_nothing():
    from valor.marks import legend
    assert legend([]) == ""


# ---- a fetch is all or nothing ---------------------------------------------------------------

TABLES = ("company", "fact", "gap", "document", "override")


def snapshot(tmp_path):
    """Everything a fetch can touch: every table row and every file under documents/."""
    import hashlib
    import sqlite3
    db = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    rows = {t: db.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in TABLES}
    db.close()
    docs = tmp_path / "data" / "documents"
    files = {str(p.relative_to(docs)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(docs.rglob("*")) if p.is_file()} if docs.is_dir() else {}
    return rows, files


def late_failure(monkeypatch):
    def boom(self, company_id, gaps):
        raise RuntimeError("the very last write failed")

    monkeypatch.setattr("valor.store.Store.replace_gaps", boom)


def test_a_failed_fetch_of_a_new_company_leaves_no_row_and_no_file(
        capsys, env, tmp_path, monkeypatch):
    late_failure(monkeypatch)  # after the documents, the figures and the company are written
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "internal"
    rows, files = snapshot(tmp_path)
    assert all(not r for r in rows.values()) and files == {}


@pytest.mark.parametrize("failure", ["late", "interim"])
def test_a_failed_fetch_of_a_stored_company_leaves_it_exactly_as_it_was(
        capsys, env, tmp_path, monkeypatch, failure):
    run(capsys, env, "fetch", "ACME", "--years", "1")  # one document on disk; two more to come
    before = snapshot(tmp_path)
    _, accounts = run(capsys, env, "accounts", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert before[0]["company"] and len(before[1]) == 2  # a raw file and its text
    if failure == "late":
        late_failure(monkeypatch)
    else:
        from valor.interim import InterimFault

        def boom(*args, **kwargs):
            raise InterimFault("broken")

        monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    assert snapshot(tmp_path) == before  # rows, the company's currency/detail, and the files
    assert run(capsys, env, "accounts", "ACME", "--years", "3")[1] == accounts
    assert run(capsys, env, "gaps", "ACME")[1] == gaps


def test_a_stored_company_keeps_its_old_documents_when_a_later_fetch_fails(
        capsys, env, tmp_path, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    before = snapshot(tmp_path)
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert snapshot(tmp_path) == before and len(before[1]) == 6


def tree(tmp_path):
    docs = tmp_path / "data" / "documents"
    return sorted(str(p.relative_to(docs)) for p in docs.rglob("*")) if docs.is_dir() else None


def test_a_failed_fetch_of_a_new_company_leaves_no_folder_either(
        capsys, env, tmp_path, monkeypatch):
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert tree(tmp_path) is None  # not even the empty documents/ folder this run created


def test_a_failed_fetch_of_a_stored_company_leaves_its_folders_as_they_were(
        capsys, env, tmp_path, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "1")
    before = tree(tmp_path)
    late_failure(monkeypatch)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    assert tree(tmp_path) == before


def test_a_failed_fetch_never_deletes_what_another_fetch_wrote_meanwhile(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_neighbour(*args, **kwargs):
        done = real(*args, **kwargs)
        (docs / "sec:other" / "acc-1").mkdir(parents=True, exist_ok=True)  # a concurrent fetch
        (docs / "sec:other" / "acc-1" / "other.htm").write_text("theirs")
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_neighbour)
    late_failure(monkeypatch)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    assert tree(tmp_path) == ["sec:other", "sec:other/acc-1", "sec:other/acc-1/other.htm"]


def test_a_failed_fetch_keeps_a_foreign_file_written_in_a_folder_it_made(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_neighbour(*args, **kwargs):
        done = real(*args, **kwargs)
        (Path(done.raw_path).parent / "theirs.htm").write_text("theirs")  # beside our own files
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_neighbour)
    late_failure(monkeypatch)
    code, _ = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1
    left = [p for p in docs.rglob("*") if p.is_file()]
    assert left and all(p.name == "theirs.htm" and p.read_text() == "theirs" for p in left)


def test_an_interrupted_fetch_cleans_up_too(capsys, env, tmp_path, monkeypatch):
    def interrupt(self, company_id, gaps):
        raise KeyboardInterrupt

    monkeypatch.setattr("valor.store.Store.replace_gaps", interrupt)
    with pytest.raises(KeyboardInterrupt):
        main(["fetch", "ACME", "--years", "3"], env=env)
    capsys.readouterr()
    rows, _ = snapshot(tmp_path)
    assert all(not r for r in rows.values()) and tree(tmp_path) is None


def test_a_fetch_that_committed_keeps_its_files_even_if_interrupted_right_after(
        capsys, env, tmp_path, monkeypatch):
    from contextlib import contextmanager

    import valor.pipeline as pipeline

    original_atomic = pipeline.Store.atomic

    @contextmanager
    def interrupting_atomic(self):
        with original_atomic(self):
            yield
        raise KeyboardInterrupt  # after the commit, before fetch_sec returns

    monkeypatch.setattr(pipeline.Store, "atomic", interrupting_atomic)
    with pytest.raises(KeyboardInterrupt):
        main(["fetch", "ACME", "--years", "3"], env=env)
    capsys.readouterr()
    rows, files = snapshot(tmp_path)
    assert rows["company"] and len(files) == 6


# ---- what the run says, end to end ---------------------------------------------------------


def seed_acme_facts(tmp_path, rows, **kw):
    """Acme with its documents, but with these companyfacts rows instead."""
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=kw.get("filings", ACME_FILINGS))
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def quarter(concept, val, *, start="2021-10-01", end="2021-12-31", taxonomy="us-gaap", unit="USD"):
    return dict(taxonomy=taxonomy, concept=concept, unit=unit, start=start, end=end, val=val,
                accn="0000999999-22-000001", fy=2022, fp="Q1", form="10-Q", filed="2022-02-01")


def test_an_interim_profit_whose_gate_was_not_checked_is_in_the_notes_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [quarter("NetIncomeLoss", 4)])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert any("net_profit 2021-10-01..2021-12-31 (interim, 3 months)" in n
               and "not checked" in n for n in rep["notes"])
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["gate_unchecked"] == [{
        "line_item": "net_profit", "fiscal_year": 2022, "period_start": "2021-10-01",
        "period_end": "2021-12-31", "months": 3, "interim": True, "gates": ["us-gaap:MinorityInterest"]}]


def test_an_override_that_only_changes_interim_figures_is_applied_in_the_run_and_in_gaps(
        capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [quarter("Revenues", 31_000_000)])
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "override", "ACME", "us-gaap:Revenues", "ebit", "--from", "2021-10-01",
        "--to", "2021-12-31", "--reason", "only the quarter")  # no annual period end is in range
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [row] = rep["overrides"]
    assert (row["effect"], row["figures"]) == ("applied", 1)
    [listed] = run(capsys, env, "gaps", "ACME")[1]["overrides"]
    assert (listed["effect"], listed["figures"]) == ("applied", 1)


def test_a_removed_override_is_not_listed_as_applied_in_the_run(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    run(capsys, env, "override", "remove", str(created["id"]))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["overrides"] == []


def test_values_a_later_interim_figure_did_not_use_are_listed_in_gaps(capsys, tmp_path):
    from factories import acme_rows
    env = seed_acme_facts(tmp_path, acme_rows() + [
        quarter("Revenues", 31_000_000), quarter("SalesRevenueNet", 30_000_000)])
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    [row] = [g for g in gaps["also_reported_not_used"] if g["fiscal_year"] == 2022]
    assert row["line_item"] == "revenue" and row["also_reported"]


def test_the_interim_summary_names_the_months_of_the_latest_period_only(capsys, tmp_path):
    from factories import acme_interim_rows, acme_rows
    six = dict(quarter("Revenues", 60, start="2021-10-01", end="2022-03-31"),
               accn="0000999999-22-000002", fp="Q2", filed="2022-05-01")
    env = seed_acme_facts(tmp_path, acme_rows() + acme_interim_rows() + [six])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["interim"]["months_to_date"] == [3, 9]  # the 6 months end earlier: not shown


def test_only_the_asked_number_of_annual_reports_is_fetched(capsys, env):
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "2")
    assert rep["fiscal_years"] == [2020, 2021] and rep["documents"] == 2
    assert set(rep["extension_scan"]) == {ACCN[2020], ACCN[2021]}


def test_a_filing_without_inline_xbrl_is_said(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", inline=False)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert set(rep["extension_scan"].values()) == {"no_inline_xbrl"}
    assert any("no inline XBRL" in n for n in rep["notes"])


def test_more_unread_inline_facts_than_the_notes_show_are_counted(capsys, env, tmp_path):
    odd = "".join(f'<ix:nonFraction name="acme:Odd{i}" contextRef="NOPE" unitRef="usd">1'
                  "</ix:nonFraction>" for i in range(12))
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", odd.encode() + b"</p>"))
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert sum("inline fact acme:Odd" in n for n in rep["notes"]) == 10
    assert any("and 2 more inline facts" in n for n in rep["notes"])
    assert len(run(capsys, env, "gaps", "ACME")[1]["unread_inline_facts"]) == 12


def test_a_refusal_note_counts_the_documents_it_did_not_request(tmp_path):
    from datetime import date

    from valor.chart import load_us_gaap
    from valor.http import CachedFetcher
    from valor.pipeline import fetch_sec
    from valor.sec.client import SecClient
    from valor.store import Store

    cache = tmp_path / "cache"
    seed_acme(cache)
    for year in (2019, 2020, 2021):
        for suffix in (".body", ".meta.json"):
            (cache / f"{cache_key(acme_document_url(year))}{suffix}").unlink()
    fetcher = CachedFetcher(cache, user_agent="Test Agent test@example.com", min_interval=0,
                            transport=lambda url, headers: (429, b""),
                            today=lambda: date(2026, 10, 21))
    chart, mapping = load_us_gaap()
    store = Store(tmp_path / "valor.sqlite")
    try:
        report = fetch_sec(store, SecClient(fetcher), fetcher, tmp_path / "docs", chart, mapping,
                           "0000999999", years=3)
    finally:
        store.close()
    assert any("2 further documents were not requested" in n for n in report.notes)
    [fetched] = [n for n in report.notes if "could not be fetched" in n]
    assert fetched.startswith("1 filings could not be fetched")  # the refused one, not the others


def test_the_cover_page_and_other_currency_notes_are_in_the_run(capsys, tmp_path):
    from factories import acme_rows
    eur = dict(concept="Revenues", unit="EUR", start="2020-10-01", end="2021-09-30", val=1,
               accn=ACCN[2021], fy=2021, filed=FILED[2021])
    env = seed_acme_facts(tmp_path, acme_rows() + [eur])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["dropped_other_currency"] == 1
    assert any("1 facts in a currency other than USD" in n for n in rep["notes"])
    assert any("no cover-page share count" in n for n in rep["notes"])


def test_a_restated_year_shows_in_the_run_and_with_an_r_mark(capsys, tmp_path):
    from factories import acme_rows
    rows = [dict(r, val=r["val"] + 1_000_000) if (r["accn"] == ACCN[2021]
            and r["concept"] == "Revenues" and r["end"] == "2020-09-30") else r
            for r in acme_rows()]
    env = seed_acme_facts(tmp_path, rows)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["restated_years"] == [2020]
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    revenue = next(line for line in acc["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2020"]["mark"], revenue["2021"]["mark"]) == ("✓R", "✓")


def test_the_table_has_no_split_warning_when_the_cover_count_rules_a_split_out(capsys, tmp_path):
    from factories import acme_rows
    cover = dict(taxonomy="dei", concept="EntityCommonStockSharesOutstanding", unit="shares",
                 end="2021-10-20", val=100, accn=ACCN[2021], fy=2021, filed=FILED[2021])
    env = seed_acme_facts(tmp_path, acme_rows() + [cover])
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["share_count_check"] == "ok"
    _, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert "Per-share lines" not in out


def test_the_not_checked_count_counts_only_identities_that_could_not_be_checked(capsys, env):
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    _, gaps = run(capsys, env, "gaps", "ACME")
    listed = [r for r in gaps["identities_not_checked_or_failed"] if r["outcome"] == "not_checked"]
    assert rep["not_checked"] == len(listed) > 0


def test_an_override_needs_its_reason_dates_and_arguments(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run(capsys, env, "override", "ACME", "acme:X", "ebit", "--from", "2019-01-01",
                    "--to", "2021-12-31")
    assert code == 1 and err["error"] == "usage"


def test_find_lists_the_scope_of_up_to_three_matches_and_only_names_beyond(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(1, "A", "Holdings One"), (2, "B", "Holdings Two"),
                         (3, "C", "Holdings Three"), (4, "D", "Holdings Four")])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "find", "holdings")  # four: no submissions needed (none cached)
    assert code == 0 and out["total"] == 4 and all("sic" not in c for c in out["candidates"])
    for cik, ticker in ((1, "A"), (2, "B")):
        seed_sec(cache, cik=cik, name="x", ticker=ticker, sic="3571",
                 facts=facts_payload(cik, "x", []), filings=[])
    seed_tickers(cache, [(1, "A", "Holdings One"), (2, "B", "Holdings Two")])
    code, out = run(capsys, env, "find", "holdings")
    assert code == 0 and [c["sic"] for c in out["candidates"]] == ["3571", "3571"]


def test_a_run_online_without_a_user_agent_is_a_config_error(capsys, tmp_path):
    code, err = run(capsys, {"VALOR_DATA_DIR": str(tmp_path / "data")}, "find", "acme")
    assert code == 1 and err["error"] == "config"


def test_a_window_year_no_filing_can_be_matched_to_is_noted_not_dropped(capsys, tmp_path):
    from factories import acme_rows
    filings = [dict(f, reportDate="") if f["accessionNumber"] == ACCN[2020] else f
               for f in ACME_FILINGS]
    env = seed_acme_facts(tmp_path, acme_rows(), filings=filings)
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    [key] = [k for k in rep["extension_scan"] if "2020-09-30" in k]
    assert rep["extension_scan"][key].startswith("source_unavailable:")
    assert rep["documents"] == 2
    assert any("could not be fetched or matched" in n and "2020-09-30" in n for n in rep["notes"])


def test_a_document_that_cannot_be_fetched_leaves_a_note(capsys, env, tmp_path):
    for suffix in (".body", ".meta.json"):
        (tmp_path / "data" / "cache" / f"{cache_key(acme_document_url(2020))}{suffix}").unlink()
    _, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["extension_scan"][ACCN[2020]].startswith("source_unavailable:")
    assert any("could not be fetched or matched" in n and ACCN[2020] in n for n in rep["notes"])


def test_an_input_error_inside_normalising_is_not_called_a_fault_of_the_program(
        capsys, env, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("year 20210 is out of range")

    monkeypatch.setattr("valor.normalise.interim_figures", boom)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "normalise"
    assert "out of range" in err["message"] and "fault of the program" not in err["message"]


# ---- fix round 3: small gaps the second re-review found ------------------------------------

def test_a_foreign_file_inside_the_folder_this_fetch_made_survives_and_the_real_error_is_said(
        capsys, env, tmp_path, monkeypatch):
    import valor.pipeline as pipeline

    real = pipeline.store_document
    docs = tmp_path / "data" / "documents"

    def with_a_guest(*args, **kwargs):
        done = real(*args, **kwargs)
        (next(docs.iterdir()) / "guest.txt").write_text("theirs")  # in the company folder
        return done

    monkeypatch.setattr(pipeline, "store_document", with_a_guest)
    late_failure(monkeypatch)
    code, err = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 1 and err["error"] == "internal"  # not the OSError of the rmdir
    assert sorted(p.name for p in docs.rglob("*") if p.is_file()) == ["guest.txt"]  # only theirs
    assert next(docs.iterdir()).joinpath("guest.txt").read_text() == "theirs"


@pytest.mark.parametrize("exc_name, prefix", [
    ("DocumentTooDeep", "unscannable:too_deep:"),
    ("DocumentTooLarge", "unscannable:too_large:"),
    ("ValueError", "unscannable:ValueError:"),
])
def test_a_scan_refusal_that_carries_an_email_is_redacted_in_the_run_and_the_store(
        capsys, env, tmp_path, monkeypatch, exc_name, prefix):
    import sqlite3

    import valor.documents as documents

    cls = ValueError if exc_name == "ValueError" else getattr(documents, exc_name)

    def refuse(*args, **kwargs):
        raise cls("the parser wrote to leaky.person@host.example")

    monkeypatch.setattr("valor.pipeline.store_document", refuse)
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0
    assert all(v.startswith(prefix) and "<redacted>" in v for v in rep["extension_scan"].values())
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    stored = raw.execute("SELECT detail FROM company").fetchone()[0]
    raw.close()
    for text in (json.dumps(rep), stored):
        assert "leaky" not in text and "host.example" not in text


def test_a_table_without_any_mark_has_no_legend_and_no_trailing_blank_line():
    import valor.cli as cli
    out = cli._table({"company": "Acme", "currency": "USD", "fetched_on": "2026-10-21",
                      "share_count_check": "ok", "fiscal_years": [2021], "lines": []})
    assert "Marks:" not in out and not out.endswith("\n")
    assert out.splitlines()[-1].startswith(" ")  # the header of the years is the last line


def test_a_user_agent_without_an_address_sign_is_still_hidden_in_errors_and_the_traceback(
        capsys, env, monkeypatch):
    secret = "Zedquuxcorp"  # 8+ characters, no "@": only the explicit secrets list can hide it

    def boom(ctx, args):
        raise RuntimeError(f"the library echoed {secret} back")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    for debug in ("", "1"):
        e = {**env, "VALOR_SEC_USER_AGENT": secret, "VALOR_DEBUG": debug}
        code = main(["status"], env=e)
        out, err = capsys.readouterr()
        assert code == 1 and secret not in out and secret not in err
        assert "<redacted>" in (err if debug else out)


def test_a_user_agent_set_only_in_the_config_file_is_hidden_too(capsys, env, monkeypatch):
    secret = "Fileonlyname"  # 8+ characters, no "@"
    cfg = Path.home() / ".config" / "valor"
    assert "pytest" in str(cfg)
    cfg.mkdir(parents=True)
    (cfg / "config.toml").write_text(f'sec_user_agent = "{secret}"\n')

    def boom(ctx, args):
        raise RuntimeError(f"echo {secret}")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    for debug in ("", "1"):
        code = main(["status"], env={**env, "VALOR_DEBUG": debug})
        out, err = capsys.readouterr()
        assert code == 1 and secret not in out and secret not in err


def test_debugging_also_prints_the_usual_json_error_line_on_stdout(capsys, env, monkeypatch):
    def boom(ctx, args):
        raise RuntimeError("boom for a.person@host.example")

    monkeypatch.setattr("valor.cli.cmd_status", boom)
    code = main(["status"], env={**env, "VALOR_DEBUG": "1"})
    out, err = capsys.readouterr()
    assert code == 1 and json.loads(out) == {"error": "internal", "message": "boom for <redacted>"}
    assert "Traceback" in err and "host.example" not in err


def test_fetch_derives_what_the_filer_does_not_tag_after_the_integrity_checks(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    common = dict(accn=ACCN[2021], fy=2021, filed=FILED[2021], unit="USD", end="2021-09-30")
    rows = [r for r in acme_rows() if r["concept"] != "Liabilities"] + [
        dict(concept="CommercialPaper", val=5_000_000, **common),
        dict(concept="LongTermDebtCurrent", val=7_000_000, **common)]
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    lines = {line["line_item"]: line["values"] for line in acc["lines"]}
    debt = lines["st_debt"]["2021"]
    assert (debt["value"], debt["mark"]) == ("12000000", "✓")
    assert debt["detail"]["components"] == {"commercial_paper": "5000000",
                                            "lt_debt_current": "7000000"}
    assert lines["total_liabilities"]["2021"]["value"] == "330000000"  # 560 - 230, an identity
    assert lines["st_debt"]["2020"]["reason"] == "not_tagged"  # nothing to derive from in 2020
    _, gaps = run(capsys, env, "gaps", "ACME")
    # the derived total is not a reported one: it never counts as passing the identity it closes
    assert "bs_liabilities_equity_no_minorities" not in gaps["identities_passed"]


def test_fetch_derives_the_net_profit_of_a_filer_with_minorities_that_tags_no_total(
        capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    common = dict(accn=ACCN[2021], fy=2021, filed=FILED[2021], unit="USD", start=FY_START[2021],
                  end=FY_END[2021])
    rows = acme_rows() + [
        dict(concept="NetIncomeLoss", val=12_000_000, **common),
        dict(concept="NetIncomeLossAttributableToNoncontrollingInterest", val=1_000_000,
             **common)]
    seed_tickers(cache, [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    lines = {line["line_item"]: line["values"] for line in acc["lines"]}
    profit = lines["net_profit"]["2021"]
    assert (profit["value"], profit["mark"]) == ("13000000", "✓")
    assert profit["detail"]["components"] == {"net_profit_attrib": "12000000",
                                              "minorities_pl": "1000000"}
    assert lines["net_profit_attrib"]["2021"]["value"] == "12000000"  # the reported part is intact
    assert lines["net_profit"]["2020"]["reason"] == "not_tagged"


def test_fetch_derives_the_interim_balances_too(capsys, tmp_path):
    from factories import acme_interim_rows
    q3 = dict(accn="0000999999-22-000003", fy=2022, filed="2022-08-01", fp="Q3", form="10-Q",
              unit="USD", end="2022-06-30")
    rows = acme_rows() + acme_interim_rows() + [
        dict(concept="CommercialPaper", val=3_000_000, **q3),
        dict(concept="LongTermDebtCurrent", val=2_000_000, **q3)]
    seed_tickers(tmp_path / "data" / "cache", [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(tmp_path / "data" / "cache", cik=ACME_CIK, name="Acme Corp", ticker="ACME",
             sic="3571", facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    from valor.cli import build_context
    from valor.config import load_config
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        interim = ctx.store.facts("sec:0000999999", interim=True)
    finally:
        ctx.store.close()
    [debt] = [f for f in interim if f.line_item == "st_debt" and f.period_end == "2022-06-30"]
    assert debt.value == Decimal(5_000_000) and Flag.INTERIM in debt.flags
    assert "derived" in debt.detail


def test_fetch_tells_the_interim_sum_what_the_annual_reports_tag(capsys, tmp_path):
    from factories import acme_interim_rows
    q3 = dict(accn="0000999999-22-000003", fy=2022, filed="2022-08-01", fp="Q3", form="10-Q",
              unit="USD", end="2022-06-30")
    rows = acme_rows() + acme_interim_rows() + [
        dict(concept="CommercialPaper", val=3_000_000, **q3),
        dict(concept="LongTermDebtCurrent", val=2_000_000, **q3),
        dict(concept="OtherShortTermBorrowings", val=400_000, accn=ACCN[2021], fy=2021,
             filed=FILED[2021], unit="USD", end="2021-09-30")]
    seed_tickers(tmp_path / "data" / "cache", [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(tmp_path / "data" / "cache", cik=ACME_CIK, name="Acme Corp", ticker="ACME",
             sic="3571", facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    from valor.cli import build_context
    from valor.config import load_config
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        interim = ctx.store.facts("sec:0000999999", interim=True)
    finally:
        ctx.store.close()
    [debt] = [f for f in interim if f.line_item == "st_debt" and f.period_end == "2022-06-30"]
    assert debt.detail["absent"] == ["st_borrowings_other"] and Flag.JUDGEMENT in debt.flags


def test_pipeline_wires_interim_tagging_into_the_annual_derivation(capsys, tmp_path):
    from factories import acme_interim_rows
    q3 = dict(accn="0000999999-22-000003", fy=2022, filed="2022-08-01", fp="Q3", form="10-Q",
              unit="USD", end="2022-06-30")
    rows = acme_rows() + acme_interim_rows() + [
        dict(concept="CommercialPaper", val=3_000_000, **q3),  # tagged only in interim data
        dict(concept="LongTermDebtCurrent", val=7_000_000, accn=ACCN[2021], fy=2021,
             filed=FILED[2021], unit="USD", end="2021-09-30")]
    seed_tickers(tmp_path / "data" / "cache", [(ACME_CIK, "ACME", "Acme Corp")])
    seed_sec(tmp_path / "data" / "cache", cik=ACME_CIK, name="Acme Corp", ticker="ACME",
             sic="3571", facts=facts_payload(ACME_CIK, "Acme Corp", rows), filings=ACME_FILINGS)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    lines = {line["line_item"]: line["values"] for line in acc["lines"]}
    debt = lines["st_debt"]["2021"]
    assert debt["value"] == "7000000" and debt["mark"] == "✓J"
    assert debt["detail"]["absent"] == ["short_term_borrowings"]


def test_fetch_records_the_present_of_the_company_for_the_market_metrics(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    from pathlib import Path

    from valor.store import Store

    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        detail = store.company("ACME").detail
    finally:
        store.close()
    assert detail["last_annual"] == {"accession": ACCN[2021], "filed": FILED[2021],
                                     "period_end": "2021-09-30", "form": "10-K"}
    assert detail["cover_count"] == {"status": "not_available"}
    assert detail["basis_events"] == []
    assert detail["basis_coverage"] == {"checked": ["asc842"], "years": [2019, 2021]}
    assert detail["xbrl_lag"] is None


def test_fetch_records_a_10q_that_the_submissions_list_and_the_facts_do_not_have_yet(
        capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    lagging = {"accessionNumber": "0000999999-22-000009", "filingDate": "2022-08-01",
               "reportDate": "2022-06-30", "form": "10-Q", "primaryDocument": "q.htm"}
    seed_sec(cache, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows()),
             filings=[*ACME_FILINGS, lagging])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    from valor.store import Store

    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        detail = store.company("ACME").detail
    finally:
        store.close()
    assert detail["xbrl_lag"] == {"form": "10-Q", "filed": "2022-08-01",
                                  "accession": "0000999999-22-000009", "report_date": "2022-06-30"}


def _stamp(env, **versions):
    """Rewrite the versions a fetch stored, as if an older valor had fetched the company."""
    from dataclasses import replace

    from valor.cli import build_context
    from valor.config import load_config

    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        company = ctx.store.company("ACME")
        ctx.store.upsert_company(replace(company, detail={**company.detail, **versions}))
    finally:
        ctx.store.close()


ANALYSIS = (("accounts", "ACME"), ("metrics", "ACME"), ("latest", "ACME"), ("graham", "ACME"),
            ("report-tables", "ACME"), ("compare", "ACME", "ACME"))


@pytest.mark.parametrize("stamp", [{"chart_version": "2026.1"}, {"mapping_version": "2026.1"},
                                   {"chart_version": None},
                                   {"chart_version": "2026.3"}, {"mapping_version": "2026.3"}])
@pytest.mark.parametrize("command", ANALYSIS, ids=lambda c: c[0])
def test_data_stored_by_another_chart_or_mapping_is_refused_with_the_cure(
        capsys, env, command, stamp):
    run(capsys, env, "fetch", "ACME", "--years", "5")
    _stamp(env, **stamp)
    code, out = run(capsys, env, *command)
    assert code == 1 and out["error"] == "stale_data"
    assert out["message"].startswith("run valor fetch")
    assert "data stored by chart" in out["message"] and "mapping" in out["message"]
    stamped = next(iter(stamp.values()))
    assert str(stamped) in out["message"]  # the version the data was stored by


def test_a_current_fetch_is_not_refused(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")
    for command in ANALYSIS[:2]:
        assert run(capsys, env, *command)[0] == 0


def test_a_stale_peer_is_not_covered_and_the_comparison_goes_on(capsys, env):
    from dataclasses import replace

    from valor.cli import build_context
    from valor.config import load_config

    run(capsys, env, "fetch", "ACME", "--years", "5")
    ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
    try:
        acme = ctx.store.company("ACME")
        ctx.store.upsert_company(replace(acme, company_id="OLDCO", name="Old Co", ticker="OLDCO",
                                         cik="0000000042", detail={**acme.detail, "tickers": ["OLDCO"],
                                                                   "chart_version": "2026.1"}))
    finally:
        ctx.store.close()
    code, out = run(capsys, env, "compare", "ACME", "OLDCO")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp"]
    assert out["not_covered"][0]["company"] == "OLDCO"
    assert out["not_covered"][0]["reason"].startswith("stale_data: run valor fetch")


@pytest.mark.parametrize(("guide", "at_least"), [("README.md", 5), ("docs/engine.md", 20)])
def test_every_example_command_of_the_guides_parses(guide, at_least):
    """Final review m4: an example of a guide the parser refuses (``pdf-pages`` takes the PDF alone)."""
    import shlex

    from valor.cli import CliError, build_parser

    readme = (Path(__file__).resolve().parent.parent / guide).read_text(encoding="utf-8")
    lines = [line.strip() for line in readme.splitlines() if line.startswith("    valor ")]
    assert len(lines) > at_least
    parser = build_parser()
    for line in lines:
        command = re.sub(r"<[^>]*>", "x", line.split("   #")[0]).replace("[", "").replace("]", "")
        argv = shlex.split(command)[1:]
        try:
            parser.parse_args(argv)
        except (SystemExit, CliError):
            raise AssertionError(line) from None


def test_a_gross_profit_bridged_by_an_extension_fact_of_the_filing_is_consistent(capsys, tmp_path):
    # FY2021: revenue 120M - cost of sales 72M = 48M, but the gross profit is 15M: the 33M between
    # them is acme:SubscriptionRevenue, an extension fact of the same inline filing, and the filing
    # prints the subtotal 87M (120M - 33M) as acme:NetRevenue. The SEC fetch hands the scanned
    # extension facts to the identities.
    from factories import acme_rows
    rows = [dict(r, val=15_000_000) if r["concept"] == "GrossProfit" and r["end"] == FY_END[2021]
            else r for r in acme_rows()]
    env = seed_acme_facts(tmp_path, rows)
    printed = (b'<ix:nonFraction name="acme:NetRevenue" contextRef="FY" unitRef="usd" scale="6">87'
               b"</ix:nonFraction></p>")
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", printed))
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and rep["extension_scan"][ACCN[2021]] == "ok"
    assert rep["inconsistent_years"] == []


def test_an_extension_concept_an_override_maps_is_no_bridge_in_the_sec_fetch(capsys, tmp_path):
    from factories import acme_rows
    rows = [dict(r, val=15_000_000) if r["concept"] == "GrossProfit" and r["end"] == FY_END[2021]
            else r for r in acme_rows()]
    env = seed_acme_facts(tmp_path, rows)
    printed = (b'<ix:nonFraction name="acme:NetRevenue" contextRef="FY" unitRef="usd" scale="6">87'
               b"</ix:nonFraction></p>")
    reseed_document(tmp_path, 2021, acme_html(2021).replace(b"</p>", printed))
    assert run(capsys, env, "fetch", "ACME", "--years", "3")[1]["inconsistent_years"] == []
    run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "sga", "--from",
        "2020-10-01", "--to", "2021-09-30", "--reason", "seeded: mapped by the skill")
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert code == 0 and 2021 in rep["inconsistent_years"]


def test_a_removed_override_is_listed_until_the_next_fetch_leaves_only_gaps(capsys, env):
    """The real round trip of a paid run: remove, fetch again, and the gaps are not a carried figure."""
    from valor.cli import RETIRED_WHY, _overrides_in_force, build_context
    from valor.config import load_config

    def in_force():
        ctx = build_context(load_config(env, Path(env["VALOR_DATA_DIR"]) / "no-config.toml"))
        try:
            company = ctx.store.company("ACME")
            facts = ctx.store.facts(company.company_id)
            return _overrides_in_force(ctx, company, facts), facts
        finally:
            ctx.store.close()

    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, created = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit", *ARGS)
    assert ebit_2021(capsys, env)["value"] == "33000000"
    [row], _ = in_force()
    assert (row["id"], row["effect"]) == (created["id"], "applied") and row["figures"] > 0

    run(capsys, env, "override", "remove", str(created["id"]))
    [row], _ = in_force()  # removed, not fetched again: the figures still carry it
    assert (row["effect"], row["why"]) == ("removed", RETIRED_WHY) and row["figures"] > 0

    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows, facts = in_force()
    gaps = [f for f in facts if f.detail and f.detail.get("override_id") == created["id"]]
    assert gaps and all(f.detail["removed"] is True and f.value is None for f in gaps)
    assert rows == []  # nothing carries it any more: the report does not list it
