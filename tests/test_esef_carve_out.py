"""A year the ESEF report's own text calls «combined financial statements» (the comparative of the
first report after a spin-off) carries ``carve_out``, so its figures and every metric built on them
show the C mark, as the years of a prospectus do through the PDF path (spec, «Short histories»).

Everything here is invented: the company is the one of ``esef_support``; the report texts are written
for each test."""

from datetime import date

import pytest
from esef_support import LEI, filing_item, page, statements, xbrl_json

from valor.calc import from_fact
from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.pipeline import fetch_esef
from valor.http import CachedFetcher, seed_cache
from valor.marks import mark
from valor.model import Flag
from valor.store import Store

CHART, MAPPING = load_ifrs()
PLAIN = "<html><body><p>Net sales are presented net of sales taxes.</p></body></html>"


def run(tmp_path, text_2024: str, text_2025: str = PLAIN):
    """Two reports: FY2024 (whose comparative is FY2023) and FY2025 (whose comparative is FY2024)."""
    cache = tmp_path / "cache"
    items = []
    c24, c23 = {"revenue": 880, "assets": 4800}, {"revenue": 800, "assets": 4600}
    reports = {2024: (statements(2024, revenue=880, assets=4800, comparative=c23), text_2024),
               2025: (statements(2025, revenue=1000, assets=5000, comparative=c24), text_2025)}
    for fy, (facts, text) in reports.items():
        item = filing_item(date(fy, 12, 31), package=False, date_added=f"{fy + 1}-03-10 09:00:00")
        items.append(item)
        a = item["attributes"]
        seed_cache(cache, BASE + a["json_url"], xbrl_json(facts), "2026-10-31")
        seed_cache(cache, BASE + a["report_url"], text.encode(), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "v.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "docs", CHART, MAPPING, LEI,
                        name="EJEMPLO INDUSTRIAL, S.A.", fetched_on=date(2026, 10, 31))
    return store, report


def flagged_years(store) -> set[int]:
    return {f.fiscal_year for f in store.facts(f"lei:{LEI}") if Flag.CARVE_OUT in f.flags}


def page_of(*paragraphs: str) -> str:
    return "<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>"


def test_a_year_the_report_calls_combined_carries_carve_out_and_the_C_mark(tmp_path):
    text = page_of("The Company prepared combined financial statements for the fiscal year 2023, drawn up",
                   "from the values of the former parent.")
    store, report = run(tmp_path, text)
    facts = [f for f in store.facts(f"lei:{LEI}") if f.fiscal_year == 2023 and f.value is not None]
    assert facts and all(Flag.CARVE_OUT in f.flags for f in facts)
    assert not any(Flag.CARVE_OUT in f.flags and f.value is None for f in store.facts(f"lei:{LEI}"))
    assert flagged_years(store) == {2023}  # 2024 and 2025 are standalone years
    revenue = next(f for f in facts if f.line_item == "revenue")
    assert mark(revenue).endswith("C") and from_fact(revenue).mark.endswith("C")
    assert any("2023" in n and "combined" in n for n in report.notes)


def test_the_flag_survives_the_next_report_that_gives_the_year_as_normal(tmp_path):
    # FY2025 only says it follows the FY2024 comparatives: the year stays flagged (any read from a
    # combined source keeps the flag, as the PDF path does).
    store, _ = run(tmp_path,
                   page_of("Combined financial statements for fiscal year 2023 are the comparative."),
                   page_of("The consolidated financial statements of fiscal year 2024 and 2025."))
    assert flagged_years(store) == {2023}


@pytest.mark.parametrize("sentence", [
    "The combined ratio for the fiscal year 2023 was 94%.",
    "The combined effect of the fiscal year 2023 changes was small.",
    "These are consistent with the combined financial statements as included in the listing prospectus "
    "filed on January 10, 2023.",
    "In preparing its first financial statements (Fiscal 2019 combined financial statements issued in "
    "the context of the spin-off) the Group used an exemption.",
    "The combined financial statements are available on request. Fiscal year 2023 was a good year.",
])
def test_a_passing_mention_of_combined_flags_no_year(tmp_path, sentence):
    store, _ = run(tmp_path, page_of(sentence))
    assert flagged_years(store) == set()


def test_a_metric_over_a_carve_out_year_shows_the_mark(tmp_path):
    from valor.calc import calc
    store, _ = run(tmp_path, page_of("Combined financial statements for fiscal year 2023 are shown."))
    revenue = {f.fiscal_year: from_fact(f, "revenue") for f in store.facts(f"lei:{LEI}")
               if f.line_item == "revenue"}
    growth = calc("growth", lambda a, b: b / a - 1, revenue[2023], revenue[2024])
    assert growth.mark.endswith("C") and not revenue[2025].mark.endswith("C")
