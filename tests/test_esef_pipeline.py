"""``fetch_esef`` on a frozen register: one consolidated report per year, the twins compared (a
disagreement is a conflict with both values), the parent-only report left out, the IFRS figures
stored with their report and concept, the note-only lines named, the extensions listed with their
anchors, the XHTML report stored for citations, and a failed fetch leaving the store as it was."""

from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, fact, filing_item, page, seed_esef_world, statements, xbrl_json, year

from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.pipeline import TWIN_CONFLICT, NotIndexed, fetch_esef
from valor.http import CachedFetcher, seed_cache
from valor.model import NOTE_ONLY, Flag, Source, Status
from valor.pipeline import NoAnnualReports, OutOfScope
from valor.store import Store

CHART, MAPPING = load_ifrs()
M = Decimal(10**6)


def run(tmp_path, **kw):
    cache = tmp_path / "cache"
    ids = seed_esef_world(cache)
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "valor.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
                        name="EJEMPLO INDUSTRIAL, S.A.", fetched_on=date(2026, 10, 31), **kw)
    return store, report, ids


def cells(store):
    return {(f.line_item, f.fiscal_year): f for f in store.facts(f"lei:{LEI}")}


def test_one_report_per_year_and_the_parent_only_one_left_out(tmp_path):
    store, report, ids = run(tmp_path)
    assert report.fiscal_years[-3:] == [2023, 2024, 2025] and report.source == "esef_xbrl"
    assert report.reports["2025"]["filing"] == ids[(2025, 1)]
    assert report.reports["2025"]["twins"] == [ids[(2025, 0)]]
    assert report.ignored == [{"filing": ids[(2025, 2)], "why": "parent_only"}]
    assert any(n == f"filing {ids[(2025, 2)]} left out: parent_only" for n in report.notes)


def test_the_figures_are_ifrs_ones_with_their_report_and_concept(tmp_path):
    store, report, ids = run(tmp_path)
    c = cells(store)
    revenue = c[("revenue", 2025)]
    assert (revenue.value, revenue.status, revenue.source) == (1000 * M, Status.OFFICIAL, Source.ESEF_XBRL)
    assert (revenue.document, revenue.concept) == (ids[(2025, 1)], "ifrs-full:Revenue")
    assert c[("lease_principal_paid", 2025)].value == -45 * M  # a payment, stored negative
    assert c[("interest_expense_debt", 2025)].concept == "ifrs-full:FinanceCosts"
    assert Flag.JUDGEMENT in c[("interest_expense_debt", 2025)].flags


def test_a_comparative_restated_by_the_next_report_is_restated(tmp_path):
    store, _, ids = run(tmp_path)
    revenue = cells(store)[("revenue", 2024)]
    assert revenue.value == 900 * M and Flag.RESTATED in revenue.flags
    assert revenue.detail["original_document"] == ids[(2024, 0)]


def test_twins_that_disagree_make_that_figure_a_conflict_with_both_values(tmp_path):
    store, report, ids = run(tmp_path)
    income = cells(store)[("finance_income", 2025)]
    assert (income.status, income.reason, income.value) == (Status.CONFLICT, TWIN_CONFLICT, None)
    assert {a["document"]: a["value"] for a in income.detail["alternatives"]} == {
        ids[(2025, 0)]: "12000000", ids[(2025, 1)]: "13000000"}
    assert report.reports["2025"]["disagreements"] == 1
    assert cells(store)[("revenue", 2025)].status == Status.OFFICIAL  # the rest of the twin agrees


def test_a_line_the_esef_report_gives_only_in_a_note_is_note_only(tmp_path):
    store, _, _ = run(tmp_path)
    c = cells(store)
    assert (c[("lease_interest", 2025)].status, c[("lease_interest", 2025)].reason) == (
        Status.MISSING, NOTE_ONLY)
    assert c[("goodwill", 2025)].reason == "not_tagged"


def test_the_balance_identity_is_checked_on_esef_figures(tmp_path):
    store, report, _ = run(tmp_path)
    company = store.company(LEI)
    assert set(range(2023, 2026)) <= set(company.detail["integrity_passed"]["bs_balance"])
    assert report.inconsistent_years == []


def test_an_unmapped_extension_is_a_gap_with_its_label_and_ifrs_anchor(tmp_path):
    store, _, ids = run(tmp_path)
    gaps = [g for g in store.gaps(f"lei:{LEI}") if g["document"] == ids[(2025, 1)]]
    assert [g["concept"] for g in gaps] == ["ejm:NetSales"]
    assert gaps[0]["detail"] == {"label": "Net sales", "definition": None,
                                 "anchors": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]}


def test_the_company_is_an_ifrs_filer_found_by_its_lei_with_its_reports_stored(tmp_path):
    store, report, ids = run(tmp_path, isin="ES0000EJEMP5", ticker="EJM")
    company = store.company("ES0000EJEMP5")
    assert (company.company_id, company.lei, company.accounting_standard, company.currency) == (
        f"lei:{LEI}", LEI, "ifrs-full", "EUR")
    assert company.detail["mapping_version"] == MAPPING.version
    assert company.detail["esef"]["reports"]["2025"]["filing"] == ids[(2025, 1)]
    docs = store.documents(f"lei:{LEI}", kind="esef_report")
    assert [d.accession for d in docs][-1] == ids[(2025, 1)] and report.documents == 3
    assert "Net sales are presented net of sales taxes" in open(docs[-1].text_path, encoding="utf-8").read()


def test_a_company_the_register_does_not_list_is_not_indexed_never_empty(tmp_path):
    cache = tmp_path / "cache"
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([]), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    with pytest.raises(NotIndexed, match="not_indexed"):
        fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART, MAPPING,
                   LEI)


def _register(tmp_path, facts):
    cache = tmp_path / "cache"
    item = filing_item(date(2025, 12, 31))
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([item]), "2026-10-31")
    seed_cache(cache, BASE + item["attributes"]["json_url"], xbrl_json(facts), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    return fetcher


def test_a_bank_is_out_of_scope_and_the_store_stays_empty(tmp_path):
    _, end = year(2025)
    fetcher = _register(tmp_path, statements(2025, revenue=1, assets=10,
                                             extra=[fact("ifrs-full:DepositsFromCustomers", 5, end)]))
    store = Store(tmp_path / "v.sqlite")
    with pytest.raises(OutOfScope, match="financial company"):
        fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "d", CHART, MAPPING, LEI)
    assert store.companies() == []


def test_a_register_with_only_unreadable_reports_has_no_annual_report(tmp_path):
    fetcher = _register(tmp_path, [fact("ifrs-full:Assets", 1, date(2025, 12, 31))])
    with pytest.raises(NoAnnualReports, match="no_annual_period"):
        fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART,
                   MAPPING, LEI)


def test_a_fetch_that_fails_half_way_leaves_the_store_and_the_documents_as_they_were(tmp_path, monkeypatch):
    store, _, _ = run(tmp_path)
    before = (store.facts(f"lei:{LEI}"), store.gaps(f"lei:{LEI}"))
    files = sorted(p for p in (tmp_path / "documents").rglob("*"))

    def broken(*args, **kwargs):
        raise RuntimeError("disk full")
    monkeypatch.setattr("valor.esef.pipeline.check_integrity", broken)
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    with pytest.raises(RuntimeError):
        fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI)
    assert (store.facts(f"lei:{LEI}"), store.gaps(f"lei:{LEI}")) == before
    assert sorted(p for p in (tmp_path / "documents").rglob("*")) == files


def test_a_second_fetch_keeps_the_name_ticker_isin_and_link_to_the_20f_it_is_not_given(tmp_path):
    from dataclasses import replace
    store, _, _ = run(tmp_path, ticker="EJM", isin="ES0000EJEMP5")
    company = store.company(f"lei:{LEI}")
    link = {"primary": "esef_xbrl", "cross_check": {"source": "sec_xbrl", "company_id": "sec:0000888888"}}
    store.upsert_company(replace(company, detail={**company.detail, "sources": link}))
    fetcher = CachedFetcher(tmp_path / "cache", offline=True)
    fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
               fetched_on=date(2026, 10, 31))  # no name (GLEIF not reached), ticker or ISIN
    again = store.company(f"lei:{LEI}")
    assert (again.name, again.ticker, again.isin) == ("EJEMPLO INDUSTRIAL, S.A.", "EJM", "ES0000EJEMP5")
    assert again.detail["sources"] == link and again.detail["tickers"] == ["EJM"]
    fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
               ticker="EJM2", fetched_on=date(2026, 10, 31))
    assert store.company(f"lei:{LEI}").ticker == "EJM2"  # what is given replaces what was kept
