"""Web snapshots: what is stored, what is refused, and the ids a note cites."""

from datetime import date

import pymupdf
import pytest

from valor.snapshots import (
    SnapshotError,
    check_url,
    extract,
    is_stale,
    parse_published,
    register,
    snapshot_id,
    store,
)

LONG = ("La compañía publicó resultados récord y anunció un programa de recompra de acciones de "
        "diez mil millones. " * 4)


def page(body: str) -> bytes:
    return f"<html><head><title>x</title></head><body><h1>Resultados</h1><p>{body}</p></body></html>".encode()


def pdf(*pages: str) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    return doc.tobytes()


def test_the_id_is_web_and_twelve_hex_digits_of_the_bytes():
    ident = snapshot_id(b"abc")
    assert ident == "web-ba7816bf8f01" and snapshot_id(b"abc") == ident != snapshot_id(b"abd")


def test_a_page_gives_its_text_without_markup():
    found = extract(page(LONG))
    assert found.kind == "html" and found.pages is None
    assert "Resultados" in found.text and "<p>" not in found.text and "recompra" in found.text


def test_a_pdf_gives_one_text_per_page_split_by_a_form_feed():
    found = extract(pdf("Primera pagina. " + "Texto uno. " * 15, "Segunda pagina. " + "Texto dos. " * 15))
    assert (found.kind, found.pages) == ("pdf", 2)
    first, second = found.text.split("\f")
    assert "Primera pagina" in first and "Segunda pagina" in second and "Segunda" not in first


@pytest.mark.parametrize("raw", [b"", page("corto"), pdf("poco"), b"%PDF-1.7 truncated"])
def test_a_source_with_no_text_worth_quoting_is_refused(raw):
    with pytest.raises(SnapshotError) as caught:
        extract(raw)
    assert caught.value.code in ("snapshot_not_storable", "snapshot_unreadable")


def test_a_paywall_notice_is_not_storable_and_says_to_link_it():
    with pytest.raises(SnapshotError, match="link it as context") as caught:
        extract(page("Suscríbete para seguir leyendo."))
    assert caught.value.code == "snapshot_not_storable"


@pytest.mark.parametrize("url", ["ftp://x.org/a", "x.org/a", "https://", "file:///etc/passwd", ""])
def test_only_http_urls_are_snapshotted(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_url"
    assert check_url("https://example.com/a?b=1") == "https://example.com/a?b=1"


def test_the_publication_date_is_a_date_or_nothing():
    assert parse_published(None) is None and parse_published("2024-02-29") == date(2024, 2, 29)
    for bad in ("2024-13-01", "29/02/2024", "ayer"):
        with pytest.raises(SnapshotError) as caught:
            parse_published(bad)
        assert caught.value.code == "usage"


@pytest.mark.parametrize("published, expected", [
    (None, None), (date(2023, 10, 22), False), (date(2023, 10, 21), True),
    (date(2020, 2, 29), True), (date(2023, 2, 28), True)])
def test_a_source_older_than_three_years_is_flagged(published, expected):
    assert is_stale(published, date(2026, 10, 22)) is expected


def test_a_leap_day_has_a_limit_in_a_year_without_one():
    assert is_stale(date(2024, 2, 29), date(2027, 2, 28)) is False
    assert is_stale(date(2024, 2, 29), date(2027, 3, 1)) is True


def test_the_files_and_the_entry_of_a_stored_page(tmp_path):
    raw = page(LONG)
    entry = store(tmp_path / "snapshots", "https://example.com/r", raw, extract(raw), tier="B",
                  published=date(2026, 10, 1), fetched_on=date(2026, 10, 22))
    folder = tmp_path / "snapshots" / entry["id"]
    assert (folder / "raw.html").read_bytes() == raw
    assert (folder / "text.txt").read_text(encoding="utf-8") == extract(raw).text
    assert entry["text_path"] == str(folder / "text.txt") and len(entry["text_sha256"]) == 64
    assert {k: entry[k] for k in ("url", "tier", "published", "fetched_on", "kind", "stale")} == {
        "url": "https://example.com/r", "tier": "B", "published": "2026-10-01",
        "fetched_on": "2026-10-22", "kind": "html", "stale": False}
    assert entry["text_chars"] == len(extract(raw).text)
    assert sorted(p.name for p in folder.iterdir()) == ["raw.html", "text.txt"]  # no .tmp left


def test_a_pdf_is_kept_as_a_pdf(tmp_path):
    raw = pdf("Una pagina. " + "Texto largo de prueba. " * 12)
    entry = store(tmp_path, "https://example.com/r.pdf", raw, extract(raw), tier="A", published=None,
                  fetched_on=date(2026, 10, 22))
    assert (tmp_path / entry["id"] / "raw.pdf").read_bytes() == raw
    assert (entry["kind"], entry["pages"], entry["published"], entry["stale"]) == ("pdf", 1, None, None)


def test_registering_twice_replaces_and_never_duplicates():
    run = {"snapshots": [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]}
    first = register(run, {"id": "web-aaaaaaaaaaaa", "tier": "B"})
    again = register(first, {"id": "web-aaaaaaaaaaaa", "tier": "A"})
    assert [(s["id"], s["tier"]) for s in again["snapshots"]] == [
        ("web-aaaaaaaaaaaa", "A"), ("web-bbbbbbbbbbbb", "C")]
    assert run["snapshots"] == [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]  # the argument is not changed
