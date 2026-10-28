"""Web snapshots: what is stored, what is refused, and the ids a note cites."""

import hashlib
import io
import os
import random
import zipfile
from datetime import date

import pymupdf
import pytest
from secret_urls import LEAKY_URLS

import valor.documents
from valor.runfile import RunFileError
from valor.snapshots import (
    SnapshotError,
    _write_bytes,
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


# ---- round 1 ----------------------------------------------------------------------------------


def exact(n: int) -> bytes:
    return f"<html><body><p>{'a' * n}</p></body></html>".encode()


def zipped() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", random.Random(1).randbytes(3000))
    return out.getvalue()


@pytest.mark.parametrize("raw", [
    bytes(range(256)) * 20,  # the head of a PNG, or any binary
    zipped(),  # a .docx or .xlsx: a zip of incompressible bytes
    b"\x00\x01 garbage before the header\n" + pdf("Texto. " * 40),  # the PDF is not found there
], ids=["png-like", "zip", "garbage-before-pdf"])
def test_binary_content_that_is_not_a_pdf_is_unreadable_not_html(raw):
    with pytest.raises(SnapshotError) as caught:
        extract(raw)
    assert caught.value.code == "snapshot_unreadable" and "binary" in str(caught.value)


def test_a_page_in_utf16_with_a_byte_order_mark_is_still_html():
    found = extract(page(LONG).decode().encode("utf-16"))
    assert found.kind == "html" and "recompra" in found.text


def test_a_nul_after_the_first_8_kb_is_not_enough_to_call_it_binary():
    found = extract(page(LONG + " " * 9000 + "\x00"))
    assert found.kind == "html"


def test_a_pdf_with_blank_space_before_its_header_is_still_a_pdf():
    found = extract(b"\n  \r\n" + pdf("Una pagina. " + "Texto largo de prueba. " * 12))
    assert (found.kind, found.pages) == ("pdf", 1)


def test_an_encrypted_pdf_is_unreadable_and_says_so():
    doc = pymupdf.open()
    doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), "Texto. " * 60, fontsize=9)
    locked = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    with pytest.raises(SnapshotError) as caught:
        extract(locked)
    assert caught.value.code == "snapshot_unreadable" and str(caught.value) == "the PDF is encrypted"


def test_a_document_over_the_size_limit_is_not_storable_and_says_too_large(monkeypatch):
    monkeypatch.setattr(valor.documents, "MAX_DOCUMENT_BYTES", 10)
    with pytest.raises(SnapshotError, match="too large") as caught:
        extract(page(LONG))
    assert caught.value.code == "snapshot_not_storable"


def test_exactly_200_characters_are_enough_and_199_are_not():
    assert extract(exact(200)).text == "a" * 200 + "\n"
    with pytest.raises(SnapshotError) as caught:
        extract(exact(199))
    assert caught.value.code == "snapshot_not_storable"


def test_the_page_breaks_of_a_pdf_do_not_count_as_text():
    with pytest.raises(SnapshotError) as caught:
        extract(pdf(*["x"] * 150))
    assert caught.value.code == "snapshot_not_storable" and "150 pages" not in str(caught.value)


class FakePage:
    def __init__(self, text):
        self.text = text

    def get_text(self, kind):
        assert kind == "text"
        return self.text


class FakeDoc(list):
    needs_pass = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_the_text_of_a_pdf_is_folded_and_has_no_blank_lines_or_runs_of_spaces(monkeypatch):
    """No bundled font draws curly quotes, so the page text comes from a stand-in for pymupdf."""
    doc = FakeDoc([FakePage("Dijo \u201chola\u201d  y\t \u00a0 se fue.\n\n  \n\r\nSegunda l\u00ednea.\n"),
                   FakePage("Otra pagina. " + "Relleno de texto. " * 15)])
    monkeypatch.setattr("pymupdf.open", lambda **kw: doc)
    first, second = extract(b"%PDF-1.7 stand-in").text.split("\f")
    assert first == 'Dijo "hola" y se fue.\nSegunda l\u00ednea.' and second.startswith("Otra pagina.")


def test_the_text_hash_is_that_of_the_text_file_not_of_the_bytes(tmp_path):
    raw = page(LONG)
    entry = store(tmp_path, "https://example.com/r", raw, extract(raw), tier="B", published=None,
                  fetched_on=date(2026, 10, 22))
    kept = (tmp_path / entry["id"] / "text.txt").read_bytes()
    assert entry["text_sha256"] == hashlib.sha256(kept).hexdigest() != hashlib.sha256(raw).hexdigest()


def test_the_text_path_is_absolute_even_from_a_relative_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw = page(LONG)
    entry = store(__import__("pathlib").Path("rel"), "https://example.com/r", raw, extract(raw), tier="B",
                  published=None, fetched_on=date(2026, 10, 22))
    assert entry["text_path"] == str((tmp_path / "rel" / entry["id"] / "text.txt").resolve())


def test_a_publication_date_after_the_day_of_the_fetch_is_a_usage_error_and_writes_nothing(tmp_path):
    raw = page(LONG)
    with pytest.raises(SnapshotError) as caught:
        store(tmp_path / "s", "https://example.com/r", raw, extract(raw), tier="B",
              published=date(2026, 10, 23), fetched_on=date(2026, 10, 22))
    assert caught.value.code == "usage" and not (tmp_path / "s").exists()
    store(tmp_path / "s", "https://example.com/r", raw, extract(raw), tier="B",
          published=date(2026, 10, 22), fetched_on=date(2026, 10, 22))  # the same day is fine


@pytest.mark.parametrize("url", ["https://user:pa55w0rd@e.com/doc", "https://user@e.com/doc",
                                 "http://:pw@e.com/"])
def test_a_url_with_credentials_is_refused(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_url" and "pa55w0rd" not in str(caught.value)


def test_secret_looking_query_parameters_are_hidden_before_the_url_is_kept():
    assert check_url("https://e.com/doc?page=2&api_key=SUPERSECRET&x=1") == (
        "https://e.com/doc?page=2&api_key=<redacted>&x=1")
    assert check_url("https://e.com/doc?access_token=abc123") == "https://e.com/doc?access_token=<redacted>"
    assert check_url("https://e.com/doc?page=2") == "https://e.com/doc?page=2"


@pytest.mark.parametrize("url", ["http://[bad", "https://e.com:abc/x", "https://e.com:99999/x"])
def test_a_malformed_url_is_a_usage_error(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "usage"


def entry_of(ident="web-aaaaaaaaaaaa", **kw):
    return {"id": ident, "url": "https://e.com/a", "urls": ["https://e.com/a"], "tier": "B",
            "published": None, "fetched_on": "2026-10-22", "stale": None, **kw}


def test_registering_again_without_a_date_keeps_the_date_and_its_staleness():
    first = register({"snapshots": []}, entry_of(published="2019-01-01", stale=True))
    again = register(first, entry_of(tier="A"))
    (kept,) = again["snapshots"]
    assert (kept["tier"], kept["published"], kept["stale"]) == ("A", "2019-01-01", True)


def test_the_kept_date_is_judged_against_the_new_fetch_day():
    first = register({"snapshots": []}, entry_of(published="2023-12-01", stale=False))
    (kept,) = register(first, entry_of(fetched_on="2026-12-02"))["snapshots"]
    assert kept["stale"] is True


def test_a_new_date_replaces_the_old_one():
    first = register({"snapshots": []}, entry_of(published="2019-01-01", stale=True))
    (kept,) = register(first, entry_of(published="2026-10-01", stale=False))["snapshots"]
    assert (kept["published"], kept["stale"]) == ("2026-10-01", False)


def test_two_urls_with_the_same_bytes_are_both_remembered_under_one_entry():
    first = register({"snapshots": []}, entry_of())
    other = entry_of(url="https://mirror.com/a", urls=["https://mirror.com/a"])
    (kept,) = register(first, other)["snapshots"]
    assert kept["url"] == "https://e.com/a"  # the first stays the citable one
    assert kept["urls"] == ["https://e.com/a", "https://mirror.com/a"]
    (again,) = register(register(first, other), other)["snapshots"]
    assert again["urls"] == ["https://e.com/a", "https://mirror.com/a"]


@pytest.mark.parametrize("run", [{}, {"snapshots": None}, {"snapshots": {}}, {"snapshots": [{"tier": "B"}]},
                                 {"snapshots": [{"id": 3}]}])
def test_a_run_without_a_list_of_entries_with_ids_is_a_run_file_error(run):
    with pytest.raises(RunFileError):
        register(run, entry_of())


# ---- round 2 ----------------------------------------------------------------------------------


@pytest.mark.parametrize("url", ["e.com/doc?api_key=SUPERSECRET", "htps://e.com/doc?access_token=SUPERSECRET",
                                 "ftp://u:pa55w0rd@host/doc", "https://"])
def test_the_error_for_a_url_that_is_not_http_never_repeats_it(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_url"
    assert "SUPERSECRET" not in str(caught.value) and "pa55w0rd" not in str(caught.value)


@pytest.mark.parametrize("url", ["https://e.com/a\nb", "https://e.com/a b", "https://e.com/a\x01b",
                                 " https://e.com/a", "https://e.com/a\x7f", "https://e.com/a\tb"])
def test_spaces_and_control_characters_in_a_url_are_a_usage_error(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "usage" and "e.com" not in str(caught.value)


@pytest.mark.parametrize("name", ["api_ke%79", "%6Bey", "%61pi_key", "API_KEY", "x-api-key", "apikey",
                                  "access_token", "Security-Token", "X-Amz-Signature", "password", "secret",
                                  "sig", "signature", "auth", "token_id", "token", "key", "client_secret"])
def test_a_parameter_named_like_a_secret_is_hidden_even_percent_encoded(name):
    assert check_url(f"https://e.com/doc?page=2&{name}=SUPERSECRET&x=1") == (
        f"https://e.com/doc?page=2&{name}=<redacted>&x=1")


@pytest.mark.parametrize("name", ["sortkey", "pageToken", "monkey", "keyword", "tokenizer", "author",
                                  "signal", "design", "page", "id"])
def test_a_parameter_that_only_contains_the_word_is_left_alone(name):
    url = f"https://e.com/doc?{name}=abc"
    assert check_url(url) == url


def test_a_secret_hidden_inside_another_value_is_still_hidden():
    assert check_url("https://e.com/go?next=https://x.com/?key=SUPERSECRET&p=1") == (
        "https://e.com/go?next=https://x.com/?key=<redacted>&p=1")
    assert "SUPERSECRET" not in check_url("https://e.com/go?next=%2F%3Fkey%3DSUPERSECRET")
    assert "SUPERSECRET" not in check_url("https://e.com/go#access_token=SUPERSECRET")


def test_three_addresses_for_the_same_bytes_are_all_kept_in_order():
    run = {"snapshots": []}
    for n in "abc":
        run = register(run, entry_of(url=f"https://{n}.com/x", urls=[f"https://{n}.com/x"]))
    (kept,) = run["snapshots"]
    assert kept["url"] == "https://a.com/x"
    assert kept["urls"] == ["https://a.com/x", "https://b.com/x", "https://c.com/x"]


@pytest.mark.parametrize("at, kind", [(5000, None), (8191, None), (8192, "html")])
def test_the_nul_check_covers_exactly_the_first_8192_bytes(at, kind):
    raw = page(LONG).replace(b"</p>", b" " * 9000 + b"</p>")
    raw = raw[:at] + b"\x00" + raw[at + 1:]
    if kind:
        assert extract(raw).kind == "html"
        return
    with pytest.raises(SnapshotError) as caught:
        extract(raw)
    assert caught.value.code == "snapshot_unreadable"


def test_each_write_goes_through_its_own_temporary_file(tmp_path, monkeypatch):
    seen = []
    real = os.replace
    monkeypatch.setattr("valor.snapshots.os.replace", lambda src, dst: (seen.append(src), real(src, dst))[1])
    _write_bytes(tmp_path / "a" / "text.txt", b"one")
    _write_bytes(tmp_path / "a" / "text.txt", b"two")
    assert len(set(map(str, seen))) == 2 and (tmp_path / "a" / "text.txt").read_bytes() == b"two"
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == ["text.txt"]


# ---- round 3 ----------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["api_token", "bearer_token", "private_key", "subscription_key", "app_key",
                                  "consumer_key", "csrf_token", "x-session-token", "private_token",
                                  "sas_token", "authkey", "x-functions-key", "apikey",
                                  "Ocp-Apim-Subscription-Key",
                                  "github_token", "signing_key"])
def test_any_name_that_ends_in_key_or_token_is_hidden_in_the_url_kept(name):
    assert check_url(f"https://e.com/doc?page=2&{name}=SUPERSECRET&x=1") == (
        f"https://e.com/doc?page=2&{name}=<redacted>&x=1")


@pytest.mark.parametrize("name", ["sortkey", "monkey", "pageToken", "nextPageToken", "next_page_token",
                                  "page_token", "continuation_token", "cursor_token"])
def test_the_short_list_of_benign_names_that_end_in_key_or_token_is_left_alone(name):
    url = f"https://e.com/doc?{name}=abc"
    assert check_url(url) == url


@pytest.mark.parametrize("url", ["https://e.com/a\udcffb", "https://e.com/\ud800", "https://e.com/?k=\udc80"])
def test_a_lone_surrogate_in_a_url_is_a_usage_error_not_a_crash(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "usage" and "e.com" not in str(caught.value)


@pytest.mark.parametrize("url", ["https://user:pa55w0rd/doc", "https://e.com:SUPERSECRET/x"])
def test_the_error_for_a_bad_port_never_repeats_what_was_typed(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "usage"
    assert "pa55w0rd" not in str(caught.value) and "SUPERSECRET" not in str(caught.value)


def test_a_failed_write_leaves_no_temporary_file(tmp_path, monkeypatch):
    def broken(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError):
        _write_bytes(tmp_path / "s" / "text.txt", b"abc")
    assert list((tmp_path / "s").iterdir()) == []


def test_the_lock_of_a_run_is_the_one_of_its_resolved_path(tmp_path):
    from valor.snapshots import lock_path

    real = tmp_path / "run.json"
    real.write_text("{}")
    link = tmp_path / "link.json"
    link.symlink_to(real)
    assert lock_path(link) == lock_path(real) == tmp_path / "run.lock"


# ---- round 4: the URL kept never carries a secret, whatever its encoding --------------------------


@pytest.mark.parametrize("url", LEAKY_URLS)
def test_the_url_kept_hides_a_secret_behind_any_encoding(url):
    kept = check_url(url)
    assert "SUPERSECRET" not in kept and "<redacted>" in kept and kept.startswith("https://e.com/doc")


def test_a_benign_name_inside_a_nested_url_is_left_alone():
    url = "https://e.com/go?next=https%3A%2F%2Fa.b%2F%3Fsortkey%3Dasc%26p%3D2"
    assert check_url(url) == url


def test_a_benign_name_behind_an_escape_as_written_is_left_alone():
    url = "https://e.com/p?ref=%3Fsortkey=asc&x=1"
    assert check_url(url) == url
