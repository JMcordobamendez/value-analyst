"""``fetch_esef`` on a frozen register: one consolidated report per year, the twins compared (a
disagreement is a conflict with both values), the parent-only report left out, the IFRS figures
stored with their report and concept, the note-only lines named, the extensions listed with their
anchors, the XHTML report stored for citations, and a failed fetch leaving the store as it was."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from esef_support import LEI, fact, filing_item, page, seed_esef_world, statements, xbrl_json, year

from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.pipeline import TWIN_CONFLICT, NotIndexed, _twin_conflicts, fetch_esef
from valor.http import CachedFetcher, FetchError, SourceRefused, seed_cache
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
    assert [g["concept"] for g in gaps] == ["ejm:ExciseDuties", "ejm:NetSales"]
    assert gaps[1]["detail"] == {"label": "Net sales", "definition": None,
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
    cache = tmp_path / "cache"
    seed_esef_world(cache)
    fetcher = CachedFetcher(cache, offline=True)
    store, docs = Store(tmp_path / "v.sqlite"), tmp_path / "documents"
    seen = {}

    def broken(facts):  # after the company and the documents were written
        seen["files"] = [p for p in docs.rglob("*") if p.is_file()]
        seen["company"] = store.company(f"lei:{LEI}")
        raise RuntimeError("disk full")
    monkeypatch.setattr("valor.esef.pipeline.derive", broken)
    with pytest.raises(RuntimeError):
        fetch_esef(store, EsefClient(fetcher), fetcher, docs, CHART, MAPPING, LEI,
                   fetched_on=date(2026, 10, 31))
    assert seen["files"] and seen["company"] is not None  # the writes had started
    assert store.companies() == [] and store.facts(f"lei:{LEI}") == [] and store.gaps(f"lei:{LEI}") == []
    assert store.documents(f"lei:{LEI}", kind="esef_report") == []
    assert not docs.exists() or list(docs.rglob("*")) == []  # the files it made are gone


class Refusing(CachedFetcher):
    """An offline fetcher that fails for the URLs ending in one of ``failing``."""
    failing: dict = {}

    def get(self, url, **kw):
        for suffix, exc in self.failing.items():
            if url.endswith(suffix):
                raise exc(url)
        return super().get(url, **kw)


def _failing(tmp_path, suffix, exc):
    cache = tmp_path / "cache"
    ids = seed_esef_world(cache)
    fetcher = Refusing(cache, offline=True)
    fetcher.failing = {suffix: exc}
    return fetcher, ids


def _fetch(tmp_path, fetcher, **kw):
    store = Store(tmp_path / "v.sqlite")
    return store, fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING,
                             LEI, **kw)


@pytest.mark.parametrize("suffix", [".json", ".zip", ".xhtml"])
def test_a_refusal_of_the_source_stops_the_fetch_wherever_it_comes(tmp_path, suffix):
    fetcher, _ = _failing(tmp_path, suffix, SourceRefused)
    with pytest.raises(SourceRefused):
        _fetch(tmp_path, fetcher, fetched_on=date(2026, 10, 31))
    assert not (tmp_path / "v.sqlite").exists() or Store(tmp_path / "v.sqlite").companies() == []


def test_a_file_that_cannot_be_read_is_said_not_hidden(tmp_path):
    fetcher, ids = _failing(tmp_path, ".zip", FetchError)
    store, report = _fetch(tmp_path, fetcher)  # no fetched_on: today
    assert report.extension_scan[f"{ids[(2025, 1)]}:package"].startswith("source_unavailable:")
    assert any(n.startswith("3 files could not be read") for n in report.notes)
    assert report.fetched_on == date.today().isoformat()


def test_the_documents_keep_the_day_the_report_was_filed(tmp_path):
    store, report, ids = run(tmp_path)
    docs = {d.accession: d for d in store.documents(f"lei:{LEI}", kind="esef_report")}
    assert docs[ids[(2025, 1)]].filed == report.reports["2025"]["day"] != None  # noqa: E711


def test_the_years_window_keeps_the_newest_years(tmp_path):
    _, report, _ = run(tmp_path, years=2)
    assert sorted(report.reports) == ["2024", "2025"]
    assert min(report.fiscal_years) >= 2023


def test_a_company_is_a_bank_by_its_newest_report_not_the_oldest(tmp_path):
    cache = tmp_path / "cache"
    items = []
    for fy, extra in ((2024, [fact("ifrs-full:DepositsFromCustomers", 5, year(2024)[1])]), (2025, [])):
        item = filing_item(date(fy, 12, 31))
        items.append(item)
        seed_cache(cache, BASE + item["attributes"]["json_url"],
                   xbrl_json(statements(fy, revenue=1, assets=10, extra=extra)), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "v.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "d", CHART, MAPPING, LEI,
                        fetched_on=date(2026, 10, 31))
    assert report.company_id == f"lei:{LEI}"


def test_a_twin_conflict_keeps_the_unit_the_flags_and_the_restatement_of_the_figure(tmp_path):
    store, _, ids = run(tmp_path)
    income = cells(store)[("finance_income", 2025)]
    assert (income.unit, income.currency) == ("EUR", "EUR")
    base = cells(store)[("revenue", 2024)]  # restated
    fact_ = replace(base, document="D", period_start="2024-01-01", period_end="2024-12-31")
    choice = SimpleNamespace(row=SimpleNamespace(filing_id="D"), disagreements=[
        {"concept": base.concept, "start": "2024-01-01", "end": "2024-12-31",
         "values": {"D": ["1"], "T": ["2"]}}])
    (out,) = _twin_conflicts([fact_], {date(2024, 12, 31): choice})
    assert out.status == Status.CONFLICT and out.value is None
    assert Flag.RESTATED in out.flags and out.detail["original_document"] == base.detail["original_document"]
    assert (out.unit, out.currency, out.scale) == (base.unit, base.currency, base.scale)
    # a figure that is already empty is not turned into a conflict
    empty = replace(fact_, value=None, status=Status.MISSING, reason="not_tagged")
    assert _twin_conflicts([empty], {date(2024, 12, 31): choice}) == [empty]


def test_an_error_that_is_not_an_unscannable_document_propagates(tmp_path, monkeypatch):
    def bug(*args, **kwargs):
        raise ValueError("a bug in the document store")
    monkeypatch.setattr("valor.esef.pipeline.store_document", bug)
    cache = tmp_path / "cache"
    seed_esef_world(cache)
    fetcher = CachedFetcher(cache, offline=True)
    with pytest.raises(ValueError, match="a bug"):
        fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART,
                   MAPPING, LEI, fetched_on=date(2026, 10, 31))


def test_a_document_too_large_is_recorded_not_fatal(tmp_path, monkeypatch):
    from valor.documents import DocumentTooLarge

    def big(*args, **kwargs):
        raise DocumentTooLarge("999 bytes")
    monkeypatch.setattr("valor.esef.pipeline.store_document", big)
    cache = tmp_path / "cache"
    ids = seed_esef_world(cache)
    fetcher = CachedFetcher(cache, offline=True)
    report = fetch_esef(Store(tmp_path / "v.sqlite"), EsefClient(fetcher), fetcher, tmp_path / "d", CHART,
                        MAPPING, LEI, fetched_on=date(2026, 10, 31))
    assert report.extension_scan[f"{ids[(2025, 1)]}:report"].startswith("unscannable:DocumentTooLarge")


def test_a_second_fetch_keeps_the_name_ticker_isin_and_link_to_the_20f_it_is_not_given(tmp_path):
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


def test_the_gross_profit_identity_is_bridged_by_an_extension_fact_of_the_same_report(tmp_path):
    # Revenue 1000 - cost of sales 30 is not the gross profit 920: ejm:ExciseDuties 50 is the bridge and
    # ejm:NetSales 950 the printed subtotal. The fetch hands the report's facts to the identity.
    store, report, _ = run(tmp_path)
    assert cells(store)[("revenue", 2025)].status == Status.OFFICIAL
    assert report.inconsistent_years == []


def test_an_extension_concept_an_override_maps_is_no_bridge(tmp_path):
    # the skill mapped ejm:ExciseDuties to a line: it is a figure of that line now, not a presentation
    # bridge, so the gross profit identity is off by its 50M again
    from valor.overrides import add_override
    store, report, _ = run(tmp_path)
    assert report.inconsistent_years == []
    add_override(store, CHART, company_id=f"lei:{LEI}", key="ejm:ExciseDuties", line_item="sga",
                 from_period="2025-01-01", to_period="2025-12-31", reason="seeded: mapped by the skill")
    cache = tmp_path / "cache"
    fetcher = CachedFetcher(cache, offline=True)
    again = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI,
                       name="EJEMPLO INDUSTRIAL, S.A.", fetched_on=date(2026, 10, 31))
    assert 2025 in again.inconsistent_years


def test_an_esef_report_with_bonds_no_line_reads_names_them_on_its_long_term_debt(tmp_path):
    cache = tmp_path / "cache"
    ids = seed_esef_world(cache)
    facts = statements(2025, revenue=1000, assets=5000, extra=[
        fact("ifrs-full:NoncurrentPortionOfNoncurrentBondsIssued", 800 * 10**6, year(2025)[1])])
    row = filing_item(date(2025, 12, 31), variant=1)["attributes"]
    assert row["fxo_id"] == ids[(2025, 1)]
    seed_cache(cache, BASE + row["json_url"], xbrl_json(facts), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "valor.sqlite")
    fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "documents", CHART, MAPPING, LEI)
    debt = cells(store)[("lt_debt", 2025)]
    assert debt.value is None and [s["concept"] for s in debt.detail.get("debt_signs", [])] == [
        "ifrs-full:NoncurrentPortionOfNoncurrentBondsIssued"]
