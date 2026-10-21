import hashlib
from datetime import date
from pathlib import Path

import pytest

from valor.documents import (
    DocumentTooDeep,
    DocumentTooLarge,
    fold_typography,
    html_to_text,
    normalise_for_match,
    store_document,
)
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


# ---- text extraction ------------------------------------------------------------------------

def lines_of(html):
    return html_to_text(html.encode()).splitlines()


def test_nested_and_adjacent_blocks_never_glue_their_text():
    assert lines_of("<div>Heading<div>Body</div></div>") == ["Heading", "Body"]
    assert lines_of("<ul><li>Item<ul><li>sub</li></ul></li></ul>") == ["Item", "sub"]
    assert lines_of("<p>one</p>two<p>three</p>") == ["one", "two", "three"]


@pytest.mark.parametrize("tag", ["center", "blockquote", "main", "footer", "header", "address",
                                 "nav", "aside", "figure", "figcaption", "dl", "dt", "dd", "pre",
                                 "section", "article", "li", "tr", "table", "caption", "h3", "ul"])
def test_every_block_tag_breaks_the_line(tag):
    assert lines_of(f"a<{tag}>b</{tag}>c") == ["a", "b", "c"]


def test_line_break_and_rule_break_the_line():
    assert lines_of("a<br>b") == ["a", "b"]
    assert lines_of("a<hr>b") == ["a", "b"]


def test_table_cells_are_separated_and_rows_are_lines():
    assert lines_of("<table><tr><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>") == [
        "a b", "c"]


def test_text_after_a_removed_element_is_kept():
    assert lines_of("<p>a<script>x</script>b</p>") == ["ab"]
    assert lines_of("<p><ix:header>h</ix:header>tail</p>") == ["tail"]
    assert lines_of("<div>a<style>p{}</style><b>b</b></div>") == ["ab"]


def test_a_control_character_by_reference_in_text_after_a_comment_or_instruction_is_dropped():
    assert lines_of("<p>x<!-- c -->y&#1;z</p>") == ["xyz"]
    assert lines_of("<p>x<?pi z?>y&#1;z</p>") == ["xyz"]
    assert lines_of("<p>x<!-- c -->y&#12;z</p>") == ["xy z"]


def test_noscript_title_and_display_none_are_dropped():
    html = ("<html><head><title>Tit</title></head><body><noscript>enable js</noscript>"
            '<div style="Display: NONE">secret</div><p style="color:red">seen</p></body></html>')
    assert lines_of(html) == ["seen"]


def test_lines_are_trimmed_and_blank_lines_dropped():
    assert lines_of("<p>  a  </p>\n\n<p>   </p><p>\tb\t</p>") == ["a", "b"]


def test_empty_comment_only_and_doctype_only_documents_are_empty():
    for raw in (b"<!-- x -->", b"<!DOCTYPE html>", b"<?xml version='1.0'?><!-- x -->"):
        assert html_to_text(raw) == ""


def test_old_windows_encoded_documents_are_decoded_as_cp1252():
    assert lines_of("") == []
    assert html_to_text(b"<p>caf\xe9 \x93q\x94</p>").splitlines() == ['café "q"']


def test_a_huge_text_node_and_deep_nesting_are_kept_not_truncated():
    big = "<p>start</p><p>" + "a" * 11_000_000 + "</p><p>END MARKER</p>"
    assert lines_of(big)[-1] == "END MARKER"
    deep = "<div>" * 400 + "inside" + "</div>" * 400 + "<p>END MARKER</p>"
    assert lines_of(deep) == ["inside", "END MARKER"]


def test_a_document_over_the_cap_is_an_error_not_a_truncation(monkeypatch):
    import valor.documents as documents

    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)
    with pytest.raises(DocumentTooLarge):
        html_to_text(b"<p>12345678901</p>")
    assert html_to_text(b"<p>1</p>") == "1\n"


# ---- typography -----------------------------------------------------------------------------

def test_typography_is_folded_further():
    assert fold_typography("co­mbine") == "combine"  # soft hyphen
    assert fold_typography("wait…") == "wait..."
    assert fold_typography("«q» ‹r›") == "\"q\" 'r'"
    assert fold_typography("´aʼb‟c") == "'a'b\"c"
    assert fold_typography("a​b") == "ab"
    assert fold_typography("a b c d") == "a b c d"


def test_composed_and_decomposed_accents_match():
    assert normalise_for_match("café") == normalise_for_match("café")


# ---- stored files ---------------------------------------------------------------------------

def _stored(tmp_path, url=None, accession="0000000001-23-000001", cache_date="2026-10-21",
            company_id="sec:1", filed=None, body=HTML, fetcher_kw=None):
    url = url or "https://www.sec.gov/Archives/edgar/data/1/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, body, cache_date)
    store = Store(":memory:")
    store.upsert_company(Company(company_id, "Acme"))
    fetcher = CachedFetcher(cache, today=lambda: date(2026, 10, 21), **(fetcher_kw or {}))
    return store, store_document(store, fetcher, tmp_path / "docs", company_id=company_id,
                                 kind="sec_filing", url=url, accession=accession, filed=filed)


def test_the_row_carries_accession_hash_and_fetch_date(tmp_path):
    store, doc = _stored(tmp_path, filed="2023-11-01")
    [row] = store.documents("sec:1")
    assert row.accession == "0000000001-23-000001"
    assert row.sha256 == hashlib.sha256(HTML).hexdigest()
    assert row.fetched_on == "2026-10-21"


def test_filings_never_go_stale_so_an_old_cache_entry_is_not_refetched(tmp_path):
    def forbidden(url, headers):
        raise AssertionError("downloaded again")

    _, doc = _stored(tmp_path, cache_date="2020-01-01",
                     fetcher_kw={"transport": forbidden, "user_agent": "t"})
    assert doc.fetched_on == "2020-01-01"


def test_two_urls_without_an_accession_never_overwrite_each_other(tmp_path):
    a, b = b"<p>first</p>", b"<p>second</p>"
    urls = ["https://x.example/one/index.html", "https://x.example/two/index.html"]
    cache = tmp_path / "cache"
    for u, body in zip(urls, (a, b), strict=True):
        seed_cache(cache, u, body, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True)
    docs = [store_document(store, fetcher, tmp_path / "docs", company_id="sec:1", kind="web",
                           url=u, accession=None, filed=None) for u in urls]
    assert docs[0].raw_path != docs[1].raw_path
    assert Path(docs[0].raw_path).read_bytes() == a and Path(docs[1].raw_path).read_bytes() == b


@pytest.mark.parametrize("accession", ["../../evil", "a/b", "..\\..\\x", "/abs/path", ".", "...",
                                       "a/../../b", "%2e%2e%2f"])
def test_separators_can_never_pass_into_a_folder_name(tmp_path, accession):
    _, doc = _stored(tmp_path, accession=accession)
    folder = Path(doc.raw_path).parent
    assert folder.parent == (tmp_path / "docs" / "sec_1")
    assert "/" not in folder.name and "\\" not in folder.name and folder.name not in {".", ".."}


def test_long_names_are_truncated_and_hashed_and_still_distinct(tmp_path):
    one, two = "x" * 400, "x" * 399 + "y"
    _, d1 = _stored(tmp_path / "1", accession=one)
    _, d2 = _stored(tmp_path / "2", accession=two)
    n1, n2 = Path(d1.raw_path).parent.name, Path(d2.raw_path).parent.name
    assert len(n1) <= 100 and n1 != n2


@pytest.mark.parametrize("reserved", ["CON", "nul", "COM1", "lpt9", "aux.txt", "PRN"])
def test_windows_reserved_names_are_neutralised(tmp_path, reserved):
    _, doc = _stored(tmp_path, accession=reserved)
    assert Path(doc.raw_path).parent.name.split(".")[0].upper() != reserved.split(".")[0].upper()


def test_a_url_ending_in_dots_still_gets_a_file_name(tmp_path):
    _, doc = _stored(tmp_path, url="https://x.example/dir/..")
    assert Path(doc.raw_path).is_file() and Path(doc.raw_path).name == "document"


def test_an_oversized_document_is_an_error_and_writes_nothing(tmp_path, monkeypatch):
    import valor.documents as documents

    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)
    with pytest.raises(DocumentTooLarge):
        _stored(tmp_path)
    assert not (tmp_path / "docs").exists()


def test_a_title_outside_the_head_is_dropped_too():
    assert lines_of("<title>Tit</title><p>x</p>") == ["x"]


@pytest.mark.parametrize("accession", ["trailing.", "dots..", "x. "])
def test_names_never_end_in_a_dot(tmp_path, accession):
    _, doc = _stored(tmp_path, accession=accession)
    assert not Path(doc.raw_path).parent.name.endswith(".")


# ---- fix round 2 -----------------------------------------------------------------------------

def test_control_characters_do_not_crash_the_extraction():
    out = html_to_text(b"<html><body><p>a\x01b\x0cc\x0b</p><div>d\x7f</div></body></html>")
    assert out.splitlines() == ["ab c", "d"]
    assert html_to_text(b"<p>tab\tnew\nline\r</p>").splitlines() == ["tab new", "line"]


def test_nesting_beyond_the_parser_limit_is_an_explicit_error():
    html = b"<div>" * 2100 + b"text" + b"</div>" * 2100 + b"<p>END MARKER</p>"
    with pytest.raises(DocumentTooDeep):
        html_to_text(html)
    assert issubclass(DocumentTooDeep, DocumentTooLarge)
    assert lines_of("<div>" * 1000 + "x" + "</div>" * 1000) == ["x"]


@pytest.mark.parametrize("company_id", ["../x", "CON", "a/b", "..", "x" * 300])
def test_company_ids_are_sanitised_too(tmp_path, company_id):
    _, doc = _stored(tmp_path, company_id=company_id)
    folder = Path(doc.raw_path).parent
    assert folder.parent.parent == tmp_path / "docs"
    assert folder.parent.name not in {".", ".."} and len(folder.parent.name) <= 100
    assert folder.parent.name.split(".")[0].upper() != "CON"


# ---- fix round 3 -----------------------------------------------------------------------------

@pytest.mark.parametrize("ref", ["&#1;", "&#12;", "&#x1f;", "&#xB;", "&#xFFFE;", "&#xffff;",
                                 "&#127;", "￾"])
def test_references_to_control_characters_do_not_crash(ref):
    out = html_to_text(f"<p>a{ref}b</p><div>c</div>".encode())
    assert out.splitlines()[-1] == "c" and out.splitlines()[0].startswith("a")


@pytest.mark.parametrize("raw", ["\x0b", "\x0c", "\x1c", "\x1f", "&#12;", "&#xB;", "&#31;"])
def test_line_and_form_separators_become_a_space(raw):
    assert html_to_text(f"<p>Total{raw}Revenue</p>".encode()).splitlines() == ["Total Revenue"]


@pytest.mark.parametrize("raw, want", [("\x00", "ab"), ("\x01", "ab"), ("\x08", "ab"),
                                       ("\x0e", "ab"), ("\x1b", "ab"), ("\x7f", "ab")])
def test_other_controls_are_dropped(raw, want):
    assert html_to_text(f"<p>a{raw}b</p>".encode()) == want + "\n"


@pytest.mark.parametrize("codec, bom", [("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff"),
                                        ("utf-32-le", b"\xff\xfe\x00\x00"),
                                        ("utf-32-be", b"\x00\x00\xfe\xff")])
def test_a_bom_document_is_decoded_not_garbled(codec, bom):
    raw = bom + "<p>It’s ok — yes</p>".encode(codec)
    assert html_to_text(raw) == "It's ok - yes\n"


def test_any_depth_complaint_from_the_parser_is_too_deep(monkeypatch):
    import valor.documents as documents

    class Entry:
        level, message = 0, "Excessive depth in document: 2048"

    class Parser:
        error_log = [Entry()]

    monkeypatch.setattr(documents.lxml_html, "HTMLParser", lambda **kw: Parser())
    monkeypatch.setattr(documents.lxml_html, "fromstring",
                        lambda text, parser: documents.lxml_html.document_fromstring("<p>x</p>"))
    with pytest.raises(DocumentTooDeep):
        html_to_text(b"<p>x</p>")
