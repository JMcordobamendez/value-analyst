"""The command line for ESEF companies: `find` by ISIN, LEI or name (SEC and ESEF side by side, an
answer or why there is none), `fetch` by LEI or ISIN (never by ticker), the 20-F of the same company
as the cross-check with `--sec`, and every reading command on the figures of the primary source."""

import json

import pytest
from esef_support import ISIN, LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

from valor.cli import main
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache

from factories import facts_payload, seed_sec, seed_tickers


@pytest.fixture
def env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    seed_tickers(cache, [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_find_by_isin_goes_through_gleif_to_the_register(capsys, env):
    code, out = run(capsys, env, "find", ISIN.lower())
    assert code == 0 and out["ambiguous"] is False
    assert out["candidates"] == [{"lei": LEI, "name": "EJEMPLO INDUSTRIAL, S.A.", "source": "esef",
                                  "country": "ES", "isin": ISIN, "esef_filings": 5, "reason": None}]


def test_find_by_lei_names_the_company_and_counts_its_filings(capsys, env):
    code, out = run(capsys, env, "find", LEI)
    assert code == 0 and out["candidates"][0]["name"] == "EJEMPLO INDUSTRIAL, S.A."


def test_an_lei_the_register_does_not_list_is_not_indexed(capsys, env, tmp_path):
    other = "529900OTRAENTIDAD094"
    seed_cache(tmp_path / "data" / "cache", URL_FILINGS.format(lei=other), b'{"data": []}', "2026-10-31")
    code, out = run(capsys, env, "find", other)
    assert code == 0 and out["gleif"].startswith("source_unavailable:")
    assert out["candidates"][0]["reason"] == "source_unavailable:not_indexed"
    code, err = run(capsys, env, "fetch", other)
    assert code == 1 and err["error"] == "not_indexed" and err["reason"] == "source_unavailable:not_indexed"


def test_find_by_name_says_when_the_register_could_not_be_asked(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, out = run(capsys, env, "find", "EJM")
    assert code == 0 and [c["source"] for c in out["candidates"]] == ["sec"]
    assert out["esef_search"].startswith("source_unavailable:")


def test_fetch_by_isin_stores_the_esef_company_with_its_identifiers(capsys, env):
    code, report = run(capsys, env, "fetch", ISIN, "--ticker", "EJM")
    assert code == 0 and report["source"] == "esef_xbrl" and report["company_id"] == f"lei:{LEI}"
    code, accounts = run(capsys, env, "accounts", ISIN, "--years", "3")
    assert code == 0 and accounts["fiscal_years"] == [2023, 2024, 2025]
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["concept"] == "ifrs-full:Revenue" and "source" not in revenue["2025"]
    code, status = run(capsys, env, "status")
    assert [(c["company_id"], c["ticker"]) for c in status["companies"]] == [(f"lei:{LEI}", "EJM")]


def test_the_reading_commands_work_on_an_esef_company(capsys, env):
    run(capsys, env, "fetch", LEI)
    for argv in (("metrics", LEI, "--years", "3"), ("graham", LEI), ("latest", LEI), ("gaps", LEI)):
        code, out = run(capsys, env, *argv)
        assert code == 0, (argv, out)
    gaps = run(capsys, env, "gaps", LEI)[1]
    assert gaps["source"] == "esef_xbrl" and gaps["cross_check"] is None
    net = next(g for g in gaps["unmapped_extensions"] if g["concept"] == "ejm:NetSales")
    assert net["detail"]["anchors"] == [
        {"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]


def test_an_isin_that_gleif_does_not_link_to_the_lei_is_refused(capsys, env):
    code, err = run(capsys, env, "fetch", LEI, "--isin", "ES0148396007")
    assert code == 1 and err["error"] == "isin_not_of_lei"


def test_the_esef_options_go_only_with_an_esef_company(capsys, env):
    code, err = run(capsys, env, "fetch", "EJM", "--sec", "EJM")
    assert code == 1 and err["error"] == "usage" and "--sec" in err["message"]


def seed_20f(tmp_path, **kw):
    seed_sec(tmp_path / "data" / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM",
             sic="2300", facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows(**kw)),
             filings=[])


def test_the_20f_is_the_cross_check_and_gives_the_years_before_esef(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0
    link = report["cross_check"]
    assert (link["primary"], link["cross_check"]["company_id"]) == ("esef_xbrl", f"sec:{SEC_CIK:010d}")
    assert link["summary"]["cross_check_years"] == [2020, 2021, 2022]
    assert link["summary"]["conflicts"] == [] and link["summary"]["agreed"] > 0
    code, accounts = run(capsys, env, "accounts", LEI, "--years", "6")
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]
    assert (revenue["2021"]["source"], revenue["2025"]["source"]) == ("sec_xbrl", "esef_xbrl")
    assert revenue["2025"]["detail"]["cross_check"]["agrees"] is True


def test_a_disagreement_between_the_two_sources_is_a_conflict_with_both_values(capsys, env, tmp_path):
    seed_20f(tmp_path, revenue_2025=1010)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0 and [c["fiscal_year"] for c in report["cross_check"]["summary"]["conflicts"]] == [2025]
    code, accounts = run(capsys, env, "accounts", LEI, "--years", "1")
    revenue = next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]["2025"]
    assert revenue["status"] == "conflict" and revenue["reason"] == "conflict:sources"
    assert {a["value"] for a in revenue["detail"]["alternatives"]} == {"1000000000", "1010000000"}


def test_the_primary_source_can_be_the_sec_one(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    assert code == 0 and report["cross_check"]["primary"] == "sec_xbrl"
    revenue = next(line for line in run(capsys, env, "accounts", LEI, "--years", "6")[1]["lines"]
                   if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["source"] == "sec_xbrl"


def test_the_register_and_gleif_are_never_sent_the_sec_contact(tmp_path):
    from valor.cli import _open_fetcher, build_context
    from valor.config import load_config
    ctx = build_context(load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1",
                                     "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.com"}))
    try:
        assert ctx.fetcher.user_agent == "Jane Doe jane@example.com"
        assert "@" not in _open_fetcher(ctx).user_agent
    finally:
        ctx.store.close()


def test_a_stale_cross_check_makes_the_company_stale(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    store.upsert_company(replace(sec, detail={**sec.detail, "mapping_version": "2020.1"}))
    store.close()
    code, err = run(capsys, env, "accounts", LEI)
    assert code == 1 and err["error"] == "stale_data"


def test_a_name_in_both_registers_is_ambiguous_and_none_is_picked(capsys, env, tmp_path):
    from urllib.parse import quote

    from esef_support import entity_item, page

    from valor.esef.client import URL_SEARCH
    seed_20f(tmp_path)
    flt = json.dumps([{"name": "name", "op": "ilike", "val": "%ejemplo%"}], separators=(",", ":"))
    seed_cache(tmp_path / "data" / "cache", URL_SEARCH.format(filter=quote(flt)),
               page([entity_item(LEI, "EJEMPLO INDUSTRIAL SA")]), "2026-10-31")
    code, out = run(capsys, env, "find", "Ejemplo")
    assert code == 0 and out["ambiguous"] is True and out["total"] == 2
    assert [(c["source"], c.get("cik") or c.get("lei")) for c in out["candidates"]] == [
        ("sec", f"{SEC_CIK:010d}"), ("esef", LEI)]
    assert "esef_search" not in out


def test_the_basis_events_of_the_cross_check_years_reach_the_analysis(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    event = {"id": "ifrs16", "first_fiscal_year": 2021, "lines": ["total_assets"], "evidence": "20-F"}
    store.upsert_company(replace(sec, detail={**sec.detail, "basis_events": [event]}))
    store.close()
    code, out = run(capsys, env, "report-tables", LEI, "--years", "6")
    assert code == 0
    assert "NIIF 16 (arrendamientos) desde FY2021 (20-F)" in out["tables"]["accounts_is"]


def test_an_esef_company_is_fetched_again_by_its_ticker_and_keeps_what_it_was_given(capsys, env):
    run(capsys, env, "fetch", ISIN, "--ticker", "EJM")
    code, report = run(capsys, env, "fetch", "ejm")  # the ticker of the stored ESEF company, not the SEC
    assert code == 0 and report["company_id"] == f"lei:{LEI}" and report["source"] == "esef_xbrl"
    code, again = run(capsys, env, "fetch", LEI)
    assert code == 0
    code, status = run(capsys, env, "status")
    assert [(c["company_id"], c["ticker"]) for c in status["companies"]] == [(f"lei:{LEI}", "EJM")]
    code, accounts = run(capsys, env, "accounts", "EJM")
    assert code == 0 and accounts["ticker"] == "EJM"


def test_a_second_fetch_keeps_the_link_to_the_20f_and_compares_again(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    from dataclasses import replace

    from valor.store import Store
    store = Store(tmp_path / "data" / "valor.sqlite")  # a summary that is not the comparison's
    company = store.company(LEI)
    link = {**company.detail["sources"], "summary": {"compared_years": []}}
    store.upsert_company(replace(company, detail={**company.detail, "sources": link}))
    store.close()
    code, report = run(capsys, env, "fetch", LEI)
    assert code == 0
    link = report["cross_check"]
    assert (link["primary"], link["cross_check"]["company_id"]) == ("sec_xbrl", f"sec:{SEC_CIK:010d}")
    assert link["summary"]["compared_years"] and "fetch" not in link
    assert any(f"sec:{SEC_CIK:010d}" in note and "--sec" in note for note in report["notes"])
    revenue = next(line for line in run(capsys, env, "accounts", LEI, "--years", "6")[1]["lines"]
                   if line["line_item"] == "revenue")["values"]
    assert revenue["2025"]["source"] == "sec_xbrl"


def test_an_esef_fetch_without_a_20f_does_not_need_the_sec_contact(capsys, tmp_path):
    from datetime import date
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache, fetched_on=date.today().isoformat())  # fresh: nothing is asked
    seed_gleif(cache, fetched_on=date.today().isoformat())
    online = {"VALOR_DATA_DIR": str(tmp_path / "data")}  # no VALOR_OFFLINE, no VALOR_SEC_USER_AGENT
    code, report = run(capsys, online, "fetch", LEI)
    assert code == 0 and report["company_id"] == f"lei:{LEI}"
    code, err = run(capsys, online, "fetch", LEI, "--sec", "EJM")
    assert code == 1 and err["error"] == "config" and "User-Agent" in err["message"]


def test_find_by_isin_says_when_gleif_has_more_candidates_than_it_listed(capsys, env, tmp_path):
    from esef_support import lei_record

    from valor.gleif import URL_BY_ISIN
    body = json.dumps({"data": [lei_record()], "links": {"next": "https://api.gleif.org/next"}}).encode()
    seed_cache(tmp_path / "data" / "cache", URL_BY_ISIN.format(isin=ISIN), body, "2026-10-31")
    code, out = run(capsys, env, "find", ISIN)
    assert code == 0 and out["more"] is True and out["ambiguous"] is True and len(out["candidates"]) == 1
    assert "more candidates" in out["note"]
    code, err = run(capsys, env, "fetch", ISIN)
    assert code != 0 and err["error"] == "ambiguous"


def test_the_esef_client_has_its_own_user_agent_and_an_esef_fetch_makes_no_sec_request(
        capsys, tmp_path, monkeypatch):
    from datetime import date

    from valor.cli import _open_fetcher, build_context
    from valor.config import load_config
    from valor.esef.client import USER_AGENT
    from valor.http import CachedFetcher
    assert "@" not in USER_AGENT and "SEC" not in USER_AGENT.upper().replace("ESEF", "")
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache, fetched_on=date.today().isoformat())
    seed_gleif(cache, fetched_on=date.today().isoformat())
    online = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.com"}
    ctx = build_context(load_config(online))
    try:
        assert _open_fetcher(ctx).user_agent == USER_AGENT != ctx.fetcher.user_agent
    finally:
        ctx.store.close()
    seen = []
    real = CachedFetcher.get

    def spy(self, url, *a, **kw):
        seen.append((url, self.user_agent))
        return real(self, url, *a, **kw)
    monkeypatch.setattr(CachedFetcher, "get", spy)
    code, report = run(capsys, online, "fetch", LEI)
    assert code == 0 and seen
    assert not [u for u, _ in seen if "sec.gov" in u]
    assert {ua for _, ua in seen} == {USER_AGENT}


# ---- fix round: the review of task 14 ------------------------------------------------------


@pytest.fixture
def refuse(monkeypatch):
    """Make the hosts whose URL holds a given text answer HTTP 429."""
    from valor.http import CachedFetcher, SourceRefused
    real = CachedFetcher.get
    hosts: list[str] = []

    def get(self, url, *a, **kw):
        if any(h in url for h in hosts):
            raise SourceRefused(f"{url}: HTTP 429, refused")
        return real(self, url, *a, **kw)
    monkeypatch.setattr(CachedFetcher, "get", get)
    return hosts


def test_gleif_refusing_the_record_stops_find_by_lei(capsys, env, refuse):
    refuse.append("api.gleif.org")
    code, err = run(capsys, env, "find", LEI)
    assert code == 1 and err["error"] == "fetch" and "HTTP 429" in err["message"]


def test_gleif_refusing_the_record_stops_fetch_by_lei(capsys, env, refuse):
    refuse.append("api.gleif.org")
    code, err = run(capsys, env, "fetch", LEI)
    assert code == 1 and err["error"] == "fetch" and "HTTP 429" in err["message"]
    code, status = run(capsys, env, "status")
    assert status["companies"] == []  # nothing stored under a bare LEI


def test_the_register_refusing_the_name_search_stops_find(capsys, env, tmp_path, refuse):
    seed_20f(tmp_path)
    refuse.append("filings.xbrl.org")
    code, err = run(capsys, env, "find", "EJM")
    assert code == 1 and err["error"] == "fetch" and "HTTP 429" in err["message"]


def test_a_refusal_from_the_sec_path_has_the_same_code(capsys, env, tmp_path, refuse):
    seed_20f(tmp_path)
    refuse.append("sec.gov")
    code, err = run(capsys, env, "fetch", "EJM")
    assert code == 1 and err["error"] == "fetch"


def test_primary_without_sec_is_a_usage_error_not_ignored(capsys, env):
    code, err = run(capsys, env, "fetch", LEI, "--primary", "sec")
    assert code == 1 and err["error"] == "usage" and "--sec" in err["message"]
    run(capsys, env, "fetch", LEI)
    code, err = run(capsys, env, "fetch", LEI, "--primary", "sec")
    assert code == 1 and err["error"] == "usage"


def test_find_by_isin_or_lei_needs_no_sec_contact_but_a_name_does(capsys, tmp_path):
    from datetime import date
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache, fetched_on=date.today().isoformat())
    seed_gleif(cache, fetched_on=date.today().isoformat())
    online = {"VALOR_DATA_DIR": str(tmp_path / "data")}  # no VALOR_SEC_USER_AGENT
    assert run(capsys, online, "find", ISIN)[0] == 0
    assert run(capsys, online, "find", LEI)[0] == 0
    code, err = run(capsys, online, "find", "EJM")
    assert code == 1 and err["error"] == "config"


def test_two_stored_esef_companies_on_one_ticker_are_ambiguous_at_fetch(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    run(capsys, env, "fetch", LEI, "--ticker", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    company = store.company(f"lei:{LEI}")
    store.upsert_company(replace(company, company_id="lei:529900OTRAENTIDAD094",
                                 lei="529900OTRAENTIDAD094", isin=None))
    store.close()
    code, err = run(capsys, env, "fetch", "EJM")
    assert code == 2 and err["error"] == "ambiguous"
    assert {c["lei"] for c in err["candidates"]} == {LEI, "529900OTRAENTIDAD094"}


def test_a_us_gaap_cross_check_is_fresh_by_its_own_mapping(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.cli import load_us_gaap
    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    chart, mapping = load_us_gaap()
    store.upsert_company(replace(sec, accounting_standard="us-gaap", detail={
        **sec.detail, "chart_version": chart.version, "mapping_version": mapping.version}))
    store.close()
    code, out = run(capsys, env, "accounts", LEI)
    assert code == 0, out


def test_the_interim_figures_are_the_companys_own_never_merged(capsys, env, tmp_path, monkeypatch):
    import valor.cli as cli
    from valor.cli import _facts, _own_facts, build_context
    from valor.config import load_config
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    ctx = build_context(load_config({**env}))
    try:
        company = ctx.store.company(f"lei:{LEI}")
        assert cli._linked(ctx, company) is not None
        monkeypatch.setattr(cli, "_linked", lambda *a: pytest.fail("the 20-F is read for interim figures"))
        assert _facts(ctx, company, interim=True) == _own_facts(ctx, company, interim=True)
    finally:
        ctx.store.close()


def test_the_documents_of_the_20f_are_listed_with_the_esef_ones(capsys, env, tmp_path):

    from valor.cli import _documents, build_context
    from valor.config import load_config
    from valor.store import Document, Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_document(Document("https://sec.example/20f", f"sec:{SEC_CIK:010d}", "sec_filing",
                                   "r", "t", "0" * 64, "2026-10-31"))
    store.close()
    ctx = build_context(load_config({**env}))
    try:
        company = ctx.store.company(f"lei:{LEI}")
        urls = {d.url for d in _documents(ctx, company)}
        assert "https://sec.example/20f" in urls and len(urls) > 1
    finally:
        ctx.store.close()


def _revenue(capsys, env, ref, years="6"):
    accounts = run(capsys, env, "accounts", ref, "--years", years)[1]
    return accounts, next(line for line in accounts["lines"] if line["line_item"] == "revenue")["values"]


def test_with_the_sec_as_primary_the_figures_carry_the_currency_of_the_20f(capsys, env, tmp_path):
    rows = sec_20f_rows()
    for row in rows:
        row["unit"] = "USD"
    seed_sec(tmp_path / "data" / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM",
             sic="2300", facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", rows), filings=[])
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    assert code == 0
    accounts, revenue = _revenue(capsys, env, LEI)
    assert revenue["2025"]["source"] == "sec_xbrl" and accounts["currency"] == "USD"
    assert run(capsys, env, "metrics", LEI, "--years", "3")[1]["currency"] == "USD"
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "esef")  # ESEF primary again: EUR
    assert run(capsys, env, "accounts", LEI, "--years", "3")[1]["currency"] == "EUR"


def test_a_year_the_esef_has_only_as_a_comparative_is_the_20fs_own_year(capsys, env, tmp_path):
    rows = sec_20f_rows()
    for y in (2021, 2022, 2023):
        rows.append(dict(taxonomy="ifrs-full", unit="EUR", accn=f"0000888888-{y - 1999:02d}-000001",
                         fy=y, form="20-F", filed=f"{y + 1}-04-01", end=f"{y}-12-31",
                         start=f"{y}-01-01",
                         concept="PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
                         val=55 * 10**6))
    seed_sec(tmp_path / "data" / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM",
             sic="2300", facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", rows), filings=[])
    code, report = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0
    summary = report["cross_check"]["summary"]
    assert 2022 in summary["cross_check_years"] and 2022 in summary["compared_years"]
    accounts = run(capsys, env, "accounts", LEI, "--years", "6")[1]
    capex = next(line for line in accounts["lines"] if line["line_item"] == "capex_ppe")["values"]
    assert (capex["2021"]["value"], capex["2021"]["source"]) == ("-55000000", "sec_xbrl")
    assert (capex["2022"]["value"], capex["2022"]["source"]) == ("-55000000", "sec_xbrl")
    assert capex["2022"]["reason"] is None
    assert capex["2023"]["source"] == "esef_xbrl"  # an own ESEF year is the ESEF's


def test_gaps_with_the_sec_as_primary_point_to_the_gaps_of_the_20f(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    gaps = run(capsys, env, "gaps", LEI)[1]
    assert gaps["primary_gaps"] == f"sec:{SEC_CIK:010d}"
    own = run(capsys, env, "gaps", gaps["primary_gaps"])[1]
    assert own["source"] == "sec_xbrl" and own["primary_gaps"] is None
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "esef")
    assert run(capsys, env, "gaps", LEI)[1]["primary_gaps"] is None


def test_fetching_the_20f_again_keeps_the_primary_unless_one_is_given(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    code, again = run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0 and again["cross_check"]["primary"] == "sec_xbrl"
    assert "kept" in again["cross_check"]["chosen_by"]
    assert _revenue(capsys, env, LEI)[1]["2025"]["source"] == "sec_xbrl"
    code, back = run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "esef")
    assert back["cross_check"]["primary"] == "esef_xbrl"
    assert back["cross_check"]["chosen_by"] == "the option --primary"
    assert run(capsys, env, "fetch", LEI, "--sec", "EJM")[1]["cross_check"]["primary"] == "esef_xbrl"


def test_the_basis_events_of_the_20f_take_the_labels_of_the_primary(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    sec = store.company(f"sec:{SEC_CIK:010d}")
    event = {"id": "ifrs16", "first_fiscal_year": 2022, "period_end": "2023-12-31",
             "lines": ["total_assets"], "evidence": "20-F"}  # the 20-F labels this period one year early
    store.upsert_company(replace(sec, detail={**sec.detail, "basis_events": [event]}))
    store.close()
    out = run(capsys, env, "report-tables", LEI, "--years", "6")[1]
    assert "NIIF 16 (arrendamientos) desde FY2023 (20-F)" in out["tables"]["accounts_is"]


def test_a_mistyped_isin_is_unsupported_without_the_sec_contact(capsys, tmp_path):
    online = {"VALOR_DATA_DIR": str(tmp_path / "data")}  # no VALOR_SEC_USER_AGENT
    bad = "ES0000EJEMP4"  # the shape of an ISIN, the check digit wrong
    for verb in ("find", "fetch"):
        code, err = run(capsys, online, verb, bad)
        assert code == 1 and err["error"] == "unsupported_query", (verb, err)


def test_an_override_on_the_20f_names_the_fetch_that_applies_it(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--ticker", "EJM", "--sec", "EJM", "--primary", "sec")
    sec_id = f"sec:{SEC_CIK:010d}"
    code, out = run(capsys, env, "override", sec_id, "ifrs-full:Revenue", "revenue", "--from",
                    "2020-01-01", "--to", "2025-12-31", "--reason", "x")
    assert code == 0
    command = f"valor fetch {LEI} --sec EJM"
    assert f"`{command}`" in out["next"] and "valor fetch EJM`" not in out["next"]
    code, report = run(capsys, env, *command.split()[1:])  # the command it names applies the override
    assert code == 0
    assert run(capsys, env, "gaps", sec_id)[1]["overrides"][0]["effect"] == "applied"
    revenue = _revenue(capsys, env, LEI)[1]["2025"]  # the primary series carries it
    assert revenue["source"] == "sec_xbrl" and revenue["detail"]["override_id"] == out["id"]
    assert command in run(capsys, env, "override", "remove", str(out["id"]))[1]["next"]


def test_chosen_by_is_said_once_however_often_the_20f_is_fetched_again(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    seen = [run(capsys, env, "fetch", LEI, "--sec", "EJM")[1]["cross_check"]["chosen_by"]
            for _ in range(3)]
    assert seen[0] == "kept from the earlier fetch (the option --primary)" and len(set(seen)) == 1


def test_both_events_of_a_restated_basis_survive_beside_the_20f(capsys, env, tmp_path):
    from dataclasses import replace

    from valor.store import Store
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    store = Store(tmp_path / "data" / "valor.sqlite")
    company = store.company(f"lei:{LEI}")
    events = [{"id": "restated_basis", "first_fiscal_year": year_, "lines": ["revenue"], "evidence": "x"}
              for year_ in (2023, 2024)]
    store.upsert_company(replace(company, detail={**company.detail, "basis_events": events}))
    store.close()
    code, out = run(capsys, env, "metrics", LEI, "--years", "6")
    assert code == 0
    yoy = out["series"]["growth"]["revenue_yoy"]
    assert [yoy[y].get("reason") for y in ("2023", "2024")] == ["restated_basis:2023", "restated_basis:2024"]
