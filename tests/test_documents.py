from datetime import date
from pathlib import Path

import pytest

from valor.documents import fold_typography, html_to_text, normalise_for_match, store_document
from valor.http import CachedFetcher, SourceRefused, seed_cache
from valor.store import Company, Store

HTML = """<?xml version="1.0" encoding="utf-8"?>
<html><head><title>x</title><style>p{color:red}</style></head><body>
<ix:header>hidden resources</ix:header>
<h2>Item 1A.  Risk Factors</h2>
<p>Our results depend on “the cost of components” — and on demand.</p>
<table><tr><td>Net&nbsp;sales</td><td>1,000</td></tr></table>
<script>var x = 1;</script>
<p>We can’t assure   growth.</p></body></html>""".encode()


def test_html_to_text_keeps_one_block_per_line_and_drops_hidden_parts():
    text = html_to_text(HTML)
    lines = text.splitlines()
    assert "Item 1A. Risk Factors" in lines
    assert 'Our results depend on "the cost of components" - and on demand.' in lines
    assert "hidden resources" not in text and "var x" not in text and "color:red" not in text
    assert "Net sales" in text and "We can't assure growth." in lines


def test_normalise_for_match_is_symmetric_across_typography_and_whitespace():
    quote = "We can't assure “growth”"
    stored = "We can’t   assure\n\"growth\""
    assert normalise_for_match(quote) == normalise_for_match(stored)
    assert normalise_for_match("Growth") == normalise_for_match("GROWTH")
    assert fold_typography("a–b c") == "a-b c"


def test_store_document_writes_raw_text_and_row(tmp_path):
    url = "https://www.sec.gov/Archives/edgar/data/1/000000000123000001/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, HTML, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True, today=lambda: date(2026, 10, 21))
    doc = store_document(store, fetcher, tmp_path / "docs", company_id="sec:1",
                         kind="sec_filing", url=url, accession="0000000001-23-000001",
                         filed="2023-11-01")
    assert (tmp_path / "docs" / "sec_1" / "0000000001-23-000001" / "a.htm").read_bytes() == HTML
    assert "Item 1A. Risk Factors" in open(doc.text_path, encoding="utf-8").read()
    [row] = store.documents("sec:1", kind="sec_filing")
    assert (row.url, row.sha256 == doc.sha256, row.filed) == (url, True, "2023-11-01")


def test_html_to_text_of_an_empty_document_is_empty():
    assert html_to_text(b"") == "" and html_to_text(b"  \n") == ""


def test_a_hostile_accession_cannot_leave_the_documents_folder(tmp_path):
    url = "https://www.sec.gov/Archives/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, HTML, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True, today=lambda: date(2026, 10, 21))
    docs = tmp_path / "docs"
    doc = store_document(store, fetcher, docs, company_id="sec:1", kind="sec_filing", url=url,
                         accession="..", filed=None)
    assert (docs / "sec_1").resolve() in Path(doc.raw_path).resolve().parents


def test_a_refused_fetch_is_not_swallowed(tmp_path):
    def refuse(url, headers):
        return 429, b""

    store = Store(":memory:")
    fetcher = CachedFetcher(tmp_path / "cache", transport=refuse, sleep=lambda s: None)
    with pytest.raises(SourceRefused):
        store_document(store, fetcher, tmp_path / "docs", company_id="sec:1", kind="sec_filing",
                       url="https://www.sec.gov/a.htm", accession="a", filed=None)
