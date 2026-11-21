"""A year the text of an ESEF report calls combined financial statements, when that year is only ever
the comparative of that report (no report of its own covers it), carries ``carve_out``, so its figures
and every metric built on them show the C mark, as the years of a prospectus do through the PDF path
(spec, «Short histories»).

The report texts are the real passages of ``esef_real_passages`` where the wording matters, and
written for the test elsewhere; the company is the invented one of ``esef_support``."""

from datetime import date

import pytest
from esef_real_passages import FIRST_REPORT, SECOND_REPORT
from esef_support import LEI, filing_item, page, statements, xbrl_json

from valor.calc import calc, from_fact
from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.combined import combined_reading
from valor.esef.pipeline import fetch_esef
from valor.http import CachedFetcher, seed_cache
from valor.marks import LEGEND, LEGEND_ES, mark
from valor.model import Flag, Source
from valor.report import identity_tables
from valor.store import Store

CHART, MAPPING = load_ifrs()
PLAIN = "<html><body><p>Net sales are presented net of sales taxes.</p></body></html>"


def page_of(*paragraphs: str) -> str:
    return "<html><body>" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>"


def run(tmp_path, texts: dict[int, str], end: tuple[int, int] = (12, 31)):
    """One report per key of ``texts`` (the year its period ends in, with the year before as its
    comparative); ``end`` is the month and day of the year-end."""
    cache = tmp_path / "cache"
    items = []
    for fy, text in sorted(texts.items()):
        figures = {"revenue": 100 + fy % 100, "assets": 1000 + fy % 100}
        before = {"revenue": 99 + fy % 100, "assets": 999 + fy % 100}
        facts = statements(fy, revenue=figures["revenue"], assets=figures["assets"], month=end[0],
                           day=end[1], comparative=before)
        item = filing_item(date(fy, *end), package=False, date_added=f"{fy + 1}-06-10 09:00:00")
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


def test_a_comparative_the_report_calls_combined_carries_carve_out_and_the_C_mark(tmp_path):
    text = page_of("The Company prepared combined financial statements for the fiscal year 2023, drawn up",
                   "from the values of the former parent.")
    store, report = run(tmp_path, {2024: text, 2025: PLAIN})
    facts = [f for f in store.facts(f"lei:{LEI}") if f.fiscal_year == 2023 and f.value is not None]
    assert facts and all(Flag.CARVE_OUT in f.flags for f in facts)
    assert not any(Flag.CARVE_OUT in f.flags and f.value is None for f in store.facts(f"lei:{LEI}"))
    assert flagged_years(store) == {2023}  # 2024 and 2025 are standalone years
    revenue = next(f for f in facts if f.line_item == "revenue")
    assert mark(revenue).endswith("C") and from_fact(revenue).mark.endswith("C")
    assert any("2023" in n and "combined" in n for n in report.notes)
    assert store.company(f"lei:{LEI}").detail["esef"]["carve_out"] == [2023]


def test_the_real_texts_of_the_first_two_reports_flag_the_comparative_and_nothing_else(tmp_path):
    # The auditor of the first report puts «Fiscal 2024» next to «combined financial statements» (it
    # compares the prospectus with its own year), and the second report's auditor repeats it for
    # «Fiscal 2024 and 2025»: those years have reports of their own and are not combined.
    store, _ = run(tmp_path, {2024: page_of(*FIRST_REPORT), 2025: page_of(*SECOND_REPORT)})
    assert flagged_years(store) == {2023}
    assert store.company(f"lei:{LEI}").detail["esef"]["carve_out"] == [2023]


def test_the_flag_survives_the_next_report_that_gives_the_year_as_normal(tmp_path):
    store, _ = run(tmp_path, {2024: page_of("Combined financial statements for fiscal year 2023 are shown."),
                              2025: page_of("The consolidated financial statements of fiscal year 2024.")})
    assert flagged_years(store) == {2023}


def test_a_year_with_a_report_of_its_own_is_never_a_comparative_only(tmp_path):
    # FY2023 has its own report, so the FY2024 text naming it next to the phrase flags nothing.
    store, _ = run(tmp_path, {2023: PLAIN, 2024: page_of("Combined financial statements of fiscal 2023."),
                              2025: PLAIN})
    assert flagged_years(store) == set()


def test_a_year_named_by_a_later_report_than_the_one_it_is_the_comparative_of_is_not_flagged(tmp_path):
    store, _ = run(tmp_path, {2024: PLAIN, 2025: page_of("Combined financial statements of fiscal 2023.")})
    assert flagged_years(store) == set()


def test_the_real_ifrs1_remark_names_a_year_with_figures_of_its_own_and_flags_nothing(tmp_path):
    # «(Fiscal 2019 combined financial statements issued in the context of the Spin-off)»: the text of a
    # real report naming a year, here one with real figures and a report of its own.
    remark = page_of("In preparing its first financial statements in accordance with IFRS 1 (Fiscal 2019",
                     "combined financial statements issued in the context of the Spin-off), the Group",
                     "used the exemption provided for by this standard.")
    store, _ = run(tmp_path, {2019: PLAIN, 2020: PLAIN, 2021: remark})
    assert any(f.fiscal_year == 2019 and f.value is not None for f in store.facts(f"lei:{LEI}"))
    assert flagged_years(store) == set()


@pytest.mark.parametrize("sentence", [
    "The combined ratio for the fiscal year 2023 was 94%.",
    "The combined effect of the fiscal year 2023 changes was small.",
    "These are consistent with the combined financial statements as included in the listing prospectus "
    "filed on January 10, 2023.",
    "The combined financial statements are available on request. Fiscal year 2023 was a good year.",
    "The combined accounts receivable of fiscal year 2023 grew.",
])
def test_a_passing_mention_of_combined_flags_no_year(tmp_path, sentence):
    store, _ = run(tmp_path, {2024: page_of(sentence), 2025: PLAIN})
    assert flagged_years(store) == set()


def test_a_february_year_end_is_compared_through_the_engines_fiscal_year(tmp_path):
    # Year ends on 28 February: the report closing 2025-02-28 is fiscal 2024 (decision 0002), its
    # comparative, closing 2024-02-28, is fiscal 2023. The company calls that year «FY2024»: it is the
    # comparative, and the engine's own 2024 (which has a report) stays clean.
    text = page_of("The Company prepared combined financial statements for FY2024, drawn up from",
                   "the values of the former parent.")
    store, _ = run(tmp_path, {2025: text, 2026: PLAIN}, end=(2, 28))
    assert flagged_years(store) == {2023}
    store, _ = run(tmp_path / "b", {2025: page_of("Combined financial statements for the year ended "
                                                  "28 February 2024 are shown."), 2026: PLAIN}, end=(2, 28))
    assert flagged_years(store) == {2023}
    store, _ = run(tmp_path / "c", {2025: page_of("The combined financial statements of fiscal 2023."),
                                    2026: PLAIN}, end=(2, 28))
    assert flagged_years(store) == {2023}


def test_a_phrase_with_no_readable_year_flags_nothing_and_says_so(tmp_path):
    text = page_of("The combined financial statements as included in the listing prospectus were used.")
    store, report = run(tmp_path, {2024: text, 2025: PLAIN})
    assert flagged_years(store) == set()
    unread = [n for n in report.notes if "combined" in n and "year" in n and "by hand" in n]
    assert len(unread) == 1 and "2024" in unread[0]


def test_a_metric_over_a_carve_out_year_shows_the_mark(tmp_path):
    store, _ = run(tmp_path, {2024: page_of("Combined financial statements for fiscal year 2023 are shown."),
                              2025: PLAIN})
    revenue = {f.fiscal_year: from_fact(f, "revenue") for f in store.facts(f"lei:{LEI}")
               if f.line_item == "revenue"}
    growth = calc("growth", lambda a, b: b / a - 1, revenue[2023], revenue[2024])
    assert growth.mark.endswith("C") and not revenue[2025].mark.endswith("C")


def test_the_ficha_lists_the_esef_carve_out_years():
    rows = identity_tables({"standard": "ifrs-full", "esef_carve_out": [2023]})["identity"]
    assert "Años con carve-out | 2023" in rows
    both = identity_tables({"standard": "ifrs-full", "esef_carve_out": [2023],
                            "pdf": {"carve_out": [2021, 2022], "years": {}}})["identity"]
    assert both.count("Años con carve-out") == 1 and "2021-2023" in both


def test_the_legend_of_C_is_true_for_both_paths():
    assert LEGEND["C"] == ("carve-out: a year from combined (carve-out) statements, from before the "
                           "separation, not a standalone year")
    assert LEGEND_ES["C"] == ("carve-out: un año de cuentas combinadas (carve-out), anteriores a la "
                              "separación, no de un año independiente")


def years_of(text: str) -> set[tuple[str, int]]:
    return combined_reading(text)[0]


@pytest.mark.parametrize("text, expected", [
    ("Combined financial statements for the year ended 31 August 2023.", {("ended", 2023)}),
    ("Combined financial statements for the year ended August 31, 2023.", {("ended", 2023)}),
    ("Combined financial statements for the years ended August 31, 2023 and 2022.",
     {("ended", 2023), ("ended", 2022)}),
    ("The combined financial statements of FY23.", {("fiscal", 2023)}),
    ("The combined financial statements of FY2023.", {("fiscal", 2023)}),
    ("The combined financial statements of financial year 2023.", {("fiscal", 2023)}),
    ("The combined accounts of fiscal 2023.", {("fiscal", 2023)}),
    ("The carve-out financial statements of fiscal 2023.", {("fiscal", 2023)}),
    ("The carved-out financial statements of fiscal 2023.", {("fiscal", 2023)}),
    ("The combined and consolidated financial statements of fiscal 2023.", {("fiscal", 2023)}),
    ("For fiscal 2023 the audited combined financial statements were used.", {("fiscal", 2023)}),
])
def test_the_forms_of_phrase_and_year_that_are_read(text, expected):
    assert years_of(text) == expected


@pytest.mark.parametrize("text", [
    "The combined financial statements were issued in 2021. Fiscal 2022 was a standalone year.",
    "The combined financial statements were audited; fiscal 2022 was not.",
    "The combined financial statements were issued on 5 May. Fiscal 2022 was a standalone year.",
    "The combined accounts receivable at fiscal 2022.",
    "The combined accounts payable at fiscal 2022.",
    "The combined ratio of fiscal 2022.",
    "Combined with the year ended 2022 figures.",
    "The combined financial statements of 2022.",
    "The combined financial statements as included in the prospectus dated 10 January 2024.",
])
def test_the_forms_that_are_not_read(text):
    assert years_of(text) == set()


def test_the_year_must_sit_within_a_hundred_characters_of_the_phrase():
    def near(gap: int) -> str:  # exactly ``gap`` characters between the phrase and the year
        return "combined financial statements " + "x" * (gap - 2) + " fiscal 2023"
    assert years_of(near(100)) == {("fiscal", 2023)}
    assert years_of(near(101)) == set()
    before = "fiscal 2023 " + "x" * 98 + " combined financial statements"
    assert years_of(before) == {("fiscal", 2023)}
    assert years_of("fiscal 2023 " + "x" * 99 + " combined financial statements") == set()


def test_a_phrase_with_no_year_near_it_is_counted_unread():
    assert combined_reading("The combined financial statements as included in the prospectus.") == (set(), 1)
    years, unread = combined_reading("Combined financial statements of fiscal 2023. And the combined "
                                     "accounts of the group were used.")
    assert years == {("fiscal", 2023)} and unread == 1


def test_a_long_text_with_many_phrases_is_read_fast():
    import time
    text = ("combined financial statements " + "word " * 40) * 3000 + " fiscal 2023"
    started = time.perf_counter()
    combined_reading(text)
    assert time.perf_counter() - started < 2


def test_the_identity_of_a_company_names_its_esef_carve_out_years(tmp_path):
    from test_pdf_merge import ctx_of

    from valor.cli import _identity
    store, _ = run(tmp_path, {2024: page_of("Combined financial statements for fiscal year 2023."),
                              2025: PLAIN})
    ctx = ctx_of(tmp_path / "ctx")
    company = store.company(f"lei:{LEI}")
    ctx.store.upsert_company(company)
    ctx.store.replace_facts(company.company_id, Source.ESEF_XBRL, store.facts(company.company_id))
    assert _identity(ctx, company, [2023, 2024, 2025])["esef_carve_out"] == [2023]
    assert "esef_carve_out" not in _identity(ctx, company, [2024, 2025])
