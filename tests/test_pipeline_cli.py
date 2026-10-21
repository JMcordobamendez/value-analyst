import json
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main
from valor.http import cache_key
from valor.model import Flag
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_TICKERS

from factories import (
    ACME_CIK,
    ACME_FILINGS,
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
    ebit = ebit_2021(capsys, env)
    assert (ebit["status"], ebit["reason"], ebit["value"]) == ("missing", "no_mapping", None)
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert gaps["overrides"][0]["removed_at"] is not None  # kept on record, marked

    code, err = run(capsys, env, "override", "remove", str(created["id"]))
    assert code == 1 and err["error"] == "OverrideError" and "already removed" in err["message"]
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
    code, err = run(capsys, env, "find", "ES0148396007")
    assert code == 1 and err["error"] == "UnsupportedQuery"


def test_status_lists_fetched_companies(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert (c["ticker"], c["fiscal_years"]) == ("ACME", [2019, 2020, 2021])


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


def test_an_ifrs_registrant_is_out_of_scope_not_an_empty_company(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    rows = [dict(taxonomy="ifrs-full", concept="Revenue", unit="EUR", start="2020-01-01",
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
    assert code == 1 and err["error"] == "FetchError"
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
    assert code == 1 and err["error"] == "FetchError" and "unusable" in err["message"]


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
    assert code == 1 and err["error"] == "NormaliseError" and "currency" in err["message"]


def test_a_database_from_a_newer_program_is_a_clean_error(capsys, env, tmp_path):
    import sqlite3
    raw = sqlite3.connect(tmp_path / "data" / "valor.sqlite")
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    code, err = run(capsys, env, "status")
    assert code == 1 and err["error"] == "StoreError" and "newer valor" in err["message"]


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
    ctx = build_context(load_config(env))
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


def test_a_label_key_override_is_stored_but_says_it_is_inactive(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, created = run(capsys, env, "override", "ACME", "Subscription revenue", "ebit", *ARGS)
    assert code == 0 and "plan 6" in created["next"] and "valor fetch" not in created["next"]
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["overrides"][0]["effect"] == "inactive"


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
    assert code == 1 and err["error"] == "OverrideError" and "must be dates" in err["message"]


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
