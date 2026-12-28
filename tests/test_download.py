"""Where the shared download of a page or a PDF may go: no network, a fake transport stands for the server."""

from __future__ import annotations

import socket

import httpx
import pytest

from valor.pdf import fetch

URL = "https://files.example.com/a.pdf"


@pytest.fixture(autouse=True)
def sockets(monkeypatch):
    """No test of this file reaches a network: an attempt is refused and also fails the test."""
    tried: list[object] = []

    def refuse(*args, **kwargs):
        tried.append(args)
        raise OSError("a test opens no socket")

    for holder, name in ((socket.socket, "connect"), (socket.socket, "connect_ex"),
                         (socket, "create_connection"), (socket, "getaddrinfo")):
        monkeypatch.setattr(holder, name, refuse)
    yield tried
    assert not tried, "a test tried to open a real socket"


def server(*locations, body=b"%PDF-x"):
    """Answers each request with the next redirect of ``locations`` and then with ``body``."""
    requests: list[httpx.Request] = []

    def answer(request):
        requests.append(request)
        if len(requests) <= len(locations):
            return httpx.Response(302, headers={"location": locations[len(requests) - 1]})
        return httpx.Response(200, content=body)

    return httpx.MockTransport(answer), requests


def get(url=URL, *locations, **given):
    transport, requests = server(*locations)
    try:
        return fetch.download(url, transport, **given), requests
    except fetch.PdfFetchError as exc:
        exc.requests = requests
        raise


def refused(url=URL, *locations, **given):
    with pytest.raises(fetch.PdfFetchError) as caught:
        get(url, *locations, **given)
    assert caught.value.code == "pdf_refused", caught.value
    return str(caught.value), caught.value.requests


@pytest.mark.parametrize("location", [
    "/other.pdf", "https://files.example.com/b.pdf", "https://www.files.example.com/b.pdf"])
def test_a_redirect_over_https_to_the_same_host_is_followed_and_its_address_kept(location):
    (body, served), requests = get(URL, location)
    assert body == b"%PDF-x" and served == str(requests[-1].url) and served != URL


def test_a_redirect_to_another_host_is_followed_only_where_asked():
    (_, served), _ = get(URL, "https://cdn.example.org/b.pdf", cross_host=True)
    assert served == "https://cdn.example.org/b.pdf"
    message, requests = refused(URL, "https://cdn.example.org/b.pdf")
    assert "another host" in message and len(requests) == 1


@pytest.mark.parametrize("location", [
    "http://files.example.com/b.pdf", "ftp://files.example.com/b.pdf",
    "https://user:pw@files.example.com/b.pdf", "https://user@files.example.com/b.pdf",
    "https://127.0.0.1/b", "https://127.1/b", "https://2130706433/b", "https://localhost/b",
    "https://a.localhost./b", "https://10.0.0.8/b", "https://192.168.1.1/b", "https://172.16.0.1/b",
    "https://169.254.169.254/latest", "https://100.64.0.1/b", "https://0.0.0.0/b", "https://[::1]/b",
    "https://[fe80::1]/b", "https://[fd00::1]/b", "https://[::ffff:127.0.0.1]/b", "https://224.0.0.1/b"])
def test_where_a_redirect_never_goes(location):
    message, requests = refused(URL, location, cross_host=True)
    assert len(requests) == 1 and "pw" not in message


@pytest.mark.parametrize("url", ["https://127.0.0.1/a", "http://169.254.169.254/a", "https://localhost/a"])
def test_a_first_address_that_is_not_public_is_not_asked(url):
    _, requests = refused(url)
    assert requests == []


@pytest.mark.parametrize(("answers", "goes"), [(["10.1.1.1"], False), (["93.184.216.34", "127.0.0.1"], False),
                                               (["93.184.216.34"], True)])
def test_a_name_that_resolves_to_a_private_address_is_not_asked(answers, goes):
    if goes:
        assert get(resolve=lambda host: answers)[0][0] == b"%PDF-x"
    else:
        assert refused(resolve=lambda host: answers)[1] == []


def test_the_address_kept_hides_a_secret_of_the_redirect():
    (_, served), requests = get(URL, "https://files.example.com/b.pdf?token=abc123")
    assert "abc123" not in served and "abc123" in str(requests[-1].url)


def test_the_whole_download_has_a_deadline(monkeypatch):
    now = iter(range(0, 100_000, 400))
    monkeypatch.setattr(fetch.time, "monotonic", lambda: next(now))
    served = []

    class Trickle(httpx.SyncByteStream):
        def __iter__(self):
            for i in range(10_000):
                served.append(i)
                yield b"x"

    transport = httpx.MockTransport(lambda request: httpx.Response(200, stream=Trickle()))
    with pytest.raises(fetch.PdfFetchError) as caught:
        fetch.download(URL, transport)
    assert caught.value.code == "pdf_refused" and "seconds" in str(caught.value) and len(served) < 10


def test_the_deadline_also_counts_the_redirects(monkeypatch):
    now = iter(range(0, 100_000, 400))
    monkeypatch.setattr(fetch.time, "monotonic", lambda: next(now))
    _, requests = refused(URL, *["/next"] * 8)
    assert len(requests) < 4


def test_a_pdf_is_recorded_under_the_address_that_served_it(tmp_path):
    from test_pdf_fetch import WORDS, make_pdf

    transport, _ = server("https://cdn.example.org/real.pdf", body=make_pdf([WORDS]))
    assert fetch.fetch_pdf(URL, tmp_path, transport=transport).url == "https://cdn.example.org/real.pdf"


@pytest.mark.parametrize("address", ["64:ff9b::7f00:1", "64:ff9b::a9fe:a9fe", "64:ff9b:1::1", "fec0::1",
                                     "2002:7f00:1::1"])
def test_an_address_that_leads_inside_is_not_public(address):
    assert not fetch._public(address)


@pytest.mark.parametrize("address", ["64:ff9b::5db8:d822", "2606:2800:220:1::1", "93.184.216.34"])
def test_a_public_address_stays_public(address):
    assert fetch._public(address)
