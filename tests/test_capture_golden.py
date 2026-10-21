"""tools/capture_golden.py run end to end against a fake SEC (no network, a fake HOME)."""

import json
from datetime import date

import pytest
from golden_support import ascii_locale, load_tool

from valor.http import CachedFetcher, OfflineMiss
from valor.sec.client import (
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    SecClient,
    pad_cik,
)

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_document_url,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)

UA = "Test Agent test@example.invalid"
PAGE_MID, PAGE_OLD = "mid.json", "old.json"
PAGE_EDGE, PAGE_CUT, PAGE_LATE = "edge.json", "cut.json", "late.json"


@pytest.fixture
def capture():
    return load_tool("capture_golden")


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # never the real ~/.config


class FakeSec:
    """The SEC of a synthetic company; records every URL asked for."""

    def __init__(self, *, document=None, replace=None, status=None, name="Acme Corp"):
        quarterly = [
            {"accessionNumber": "q1", "filingDate": "2021-02-01", "reportDate": "2020-12-31",
             "form": "10-Q", "primaryDocument": "q1.htm"}]
        subs = json.loads(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571",
                                              ACME_FILINGS + quarterly))
        subs["filings"]["files"] = [
            {"name": PAGE_OLD, "filingFrom": "2001-01-01", "filingTo": "2016-12-31"},
            {"name": PAGE_MID, "filingFrom": "2017-01-01", "filingTo": "2018-12-31"},
            {"name": PAGE_EDGE, "filingFrom": "2015-01-01", "filingTo": "2017-03-31"},
            {"name": PAGE_CUT, "filingFrom": "2021-06-30", "filingTo": "2021-12-31"},
            {"name": PAGE_LATE, "filingFrom": "2021-07-01", "filingTo": "2022-12-31"}]
        # the middle page holds, besides the 10-K to keep, what the cut must drop
        page = {"accessionNumber": ["x17", "q18", "x16", "x22"],
                "filingDate": ["2018-02-01", "2018-05-01", "2016-02-01", "2022-02-01"],
                "reportDate": ["2017-09-30", "2018-03-31", "2015-09-30", "2021-09-30"],
                "form": ["10-K", "10-Q", "10-K", "10-K"],
                "primaryDocument": ["x17.htm", "q18.htm", "x16.htm", "x22.htm"]}
        edge = {"accessionNumber": ["e17"], "filingDate": ["2017-02-01"],
                "reportDate": ["2016-09-30"], "form": ["10-K"], "primaryDocument": ["e17.htm"]}
        late = {"accessionNumber": ["l22"], "filingDate": ["2022-02-01"],
                "reportDate": ["2021-09-30"], "form": ["10-K"], "primaryDocument": ["l22.htm"]}
        on_cut = {"accessionNumber": ["c21"], "filingDate": ["2021-06-30"],
                  "reportDate": ["2021-03-31"], "form": ["10-K"], "primaryDocument": ["c21.htm"]}
        rows = acme_rows() + [dict(concept="Assets", unit="USD", end="2018-09-30", val=1,
                                   accn="x", fy=2018, filed="2018-11-01"),
                                   *(dict(concept="Assets", unit="USD", end="2020-12-31", val=1,
                                          accn=f"q{day}", fy=2021, fp="Q1", form="10-Q", filed=day)
                                     for day in ("2021-02-01", "2021-07-01"))]
        self.urls: list[str] = []
        self.headers: list[dict[str, str]] = []
        self.bodies = {
            URL_TICKERS: tickers_payload([(ACME_CIK, "ACME", name), (7, "ZZ", "Z")]),
            URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK)): json.dumps(subs).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_MID): json.dumps(page).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_EDGE): json.dumps(edge).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_CUT): json.dumps(on_cut).encode(),
            URL_SUBMISSIONS_PAGE.format(name=PAGE_LATE): json.dumps(late).encode(),
            URL_FACTS.format(cik=pad_cik(ACME_CIK)): facts_payload(ACME_CIK, "Acme Corp", rows),
            acme_document_url(2020): document or acme_html(2020)}
        self.bodies.update(replace or {})
        self.status = status or {}  # url -> HTTP status to answer instead of 200

    def __call__(self, url, headers):
        self.urls.append(url)
        self.headers.append(headers)
        if url in self.status:
            return self.status[url], b""
        if url in self.bodies:
            return 200, self.bodies[url]
        return 404, b""


def run(capture, tmp_path, sec, *argv, env=None):
    out = tmp_path / "golden"
    code = capture.main(list(argv), env={"VALOR_SEC_USER_AGENT": UA} if env is None else env,
                        transport=sec, golden_dir=out, min_interval=0)
    return code, out


def frozen(out):
    return SecClient(CachedFetcher(out / "ACME" / "cache", offline=True))


def test_capture_freezes_the_trimmed_data_as_of_the_day_and_the_pages_it_needs(
        capture, tmp_path):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME", "--document", "2020-09-30",
                    "--as-of", "2021-06-30")
    assert code == 0
    client = frozen(out)
    sub = client.submissions(str(ACME_CIK))
    filed = {f.filed for f in sub.filings}
    # as of the day (T04): the FY2021 10-K (2021-11-01) is not there; the archive page is
    assert date(2021, 11, 1) not in filed
    assert "x17" in {f.accession for f in sub.filings} and sub.unavailable == ()
    # the page that ends before MIN_YEAR is not frozen (the client may ask for it, the SEC has it)
    cache = CachedFetcher(out / "ACME" / "cache", offline=True)
    with pytest.raises(OfflineMiss):
        cache.get(URL_SUBMISSIONS_PAGE.format(name=PAGE_OLD))
    _, facts, _ = client.companyfacts(str(ACME_CIK))
    assert max(f.filed for f in facts) == date(2021, 2, 1)  # the 10-Q of the snapshot, no later
    # the document is trimmed (T06) and the capture says its strict parse was fine
    doc = CachedFetcher(out / "ACME" / "cache", offline=True).get(
        acme_document_url(2020), max_age_days=None).body
    assert b"Risk Factors" not in doc
    note = (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "strict parse: ok" in note and "1 document(s)" in note and "2021-06-30" in note


def test_capture_cuts_the_history_at_a_fixed_year(capture, tmp_path, monkeypatch):
    assert capture.MIN_YEAR == 2017
    monkeypatch.setattr(capture, "MIN_YEAR", 2020)
    code, out = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0
    _, facts, _ = frozen(out).companyfacts(str(ACME_CIK))
    assert min(f.end.year for f in facts) == 2020
    years = {f.filed.year for f in frozen(out).submissions(str(ACME_CIK)).filings}
    assert 2019 not in years


def test_capture_deletes_an_older_capture_before_writing(capture, tmp_path):
    out = tmp_path / "golden"
    stale = out / "ACME" / "cache"
    stale.mkdir(parents=True)
    (stale / "stale-document.body").write_bytes(b"old")
    code, _ = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0 and not (stale / "stale-document.body").exists()
    assert "0 document(s)" in (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")


def test_capture_refuses_a_document_the_strict_parse_refuses_and_freezes_nothing(
        capture, tmp_path, capsys):
    broken = acme_html(2020).replace(b"Risk Factors", b"Risk&nbsp;Factors")
    code, out = run(capture, tmp_path, FakeSec(document=broken), "ACME", "--document", "2020-09-30")
    assert code == 1 and not out.exists()
    err = capsys.readouterr().err
    assert "xml_error" in err and "nbsp" in err


def test_capture_without_a_user_agent_is_a_clean_error_and_asks_nothing(capture, tmp_path, capsys):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME", env={})
    assert code == 1 and sec.urls == [] and not out.exists()
    err = capsys.readouterr().err
    assert "User-Agent" in err and "Traceback" not in err


def test_capture_sends_the_user_agent_but_never_writes_it(capture, tmp_path):
    sec = FakeSec()
    code, out = run(capture, tmp_path, sec, "ACME")
    assert code == 0 and all(h.get("User-Agent") == UA for h in sec.headers)
    for path in out.rglob("*"):
        if path.is_file():
            assert UA.encode() not in path.read_bytes() and b"example.invalid" not in path.read_bytes()


@pytest.mark.parametrize("bad", ["21/10/2026", "2026-1-21", "20261021", "2026-13-01", ""])
def test_capture_rejects_a_malformed_as_of_with_a_usage_error(capture, tmp_path, bad):
    with pytest.raises(SystemExit) as exit_:
        run(capture, tmp_path, FakeSec(), "ACME", "--as-of", bad)
    assert exit_.value.code == 2


def test_the_tools_write_where_the_repo_is_not_where_the_shell_is(capture):
    verify = load_tool("verify_golden_sources")
    root = capture.ROOT
    assert (root / "src" / "valor").is_dir()
    assert capture.GOLDEN_DIR == root / "tests" / "golden"
    assert verify.OUT == root / "tests" / "golden" / "SOURCES.md"


def test_verify_without_a_user_agent_is_a_clean_error(tmp_path, capsys):
    verify = load_tool("verify_golden_sources")
    assert verify.main([], env={}, out=tmp_path / "SOURCES.md") == 1
    err = capsys.readouterr().err
    assert "User-Agent" in err and "Traceback" not in err and not (tmp_path / "SOURCES.md").exists()


SUBS = URL_SUBMISSIONS.format(cik=pad_cik(ACME_CIK))


def previous_capture(tmp_path):
    cache = tmp_path / "golden" / "ACME" / "cache"
    cache.mkdir(parents=True)
    (cache / "previous.body").write_bytes(b"previous")
    (cache.parent / "CAPTURED.txt").write_text("previous\n", encoding="utf-8")
    return cache


def assert_previous_capture_intact(cache):
    assert (cache / "previous.body").read_bytes() == b"previous"
    assert (cache.parent / "CAPTURED.txt").read_text(encoding="utf-8") == "previous\n"


def test_archive_pages_are_followed_at_the_edges_and_cut_like_the_rest(capture, tmp_path):
    code, out = run(capture, tmp_path, FakeSec(), "ACME", "--as-of", "2021-06-30")
    assert code == 0
    cache = CachedFetcher(out / "ACME" / "cache", offline=True)

    def page(name):
        return json.loads(cache.get(URL_SUBMISSIONS_PAGE.format(name=name)).body)

    # a page ending in MIN_YEAR and one starting on the snapshot day are frozen...
    assert page(PAGE_EDGE)["accessionNumber"] == ["e17"]
    assert page(PAGE_CUT)["accessionNumber"] == ["c21"]
    # ...one starting the day after is not, nor one that ends before MIN_YEAR
    for name in (PAGE_LATE, PAGE_OLD):
        with pytest.raises(OfflineMiss):
            cache.get(URL_SUBMISSIONS_PAGE.format(name=name))
    # and the page that is frozen is cut: annual filings of the window and of the snapshot only
    assert page(PAGE_MID)["accessionNumber"] == ["x17"]
    listed = json.loads(cache.get(SUBS).body)["filings"]["files"]
    assert [f["name"] for f in listed] == [PAGE_MID, PAGE_EDGE, PAGE_CUT]


def test_capture_with_a_malformed_document_date_is_a_usage_error_before_any_download(
        capture, tmp_path):
    sec = FakeSec()
    with pytest.raises(SystemExit) as exit_:
        run(capture, tmp_path, sec, "ACME", "--document", "2020-9-30")
    assert exit_.value.code == 2 and sec.urls == []


@pytest.mark.parametrize("failing", [URL_FACTS.format(cik=pad_cik(ACME_CIK)),
                                     URL_SUBMISSIONS_PAGE.format(name=PAGE_MID), SUBS])
def test_a_failed_download_is_a_clean_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys, failing):
    cache = previous_capture(tmp_path)
    code, _ = run(capture, tmp_path, FakeSec(status={failing: 500}), "ACME")
    err = capsys.readouterr().err
    assert code == 1 and "HTTP 500" in err and "Traceback" not in err
    assert_previous_capture_intact(cache)


def test_a_malformed_submissions_row_is_a_clean_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    subs = json.loads(FakeSec().bodies[SUBS])
    del subs["filings"]["recent"]["filingDate"]
    code, _ = run(capture, tmp_path, FakeSec(replace={SUBS: json.dumps(subs).encode()}), "ACME")
    assert code == 1 and "Traceback" not in capsys.readouterr().err
    assert_previous_capture_intact(cache)


def test_a_document_without_inline_facts_is_refused_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    plain = b"<html><body><p>no facts</p></body></html>"
    code, _ = run(capture, tmp_path, FakeSec(document=plain), "ACME", "--document", "2020-09-30")
    err = capsys.readouterr().err
    assert code == 1 and "FINDING" in err and "no inline XBRL facts" in err
    assert_previous_capture_intact(cache)


def test_a_capture_without_a_document_does_not_claim_a_strict_parse(capture, tmp_path):
    code, out = run(capture, tmp_path, FakeSec(), "ACME")
    assert code == 0
    note = (out / "ACME" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "strict parse" not in note and "0 document(s)" in note


def test_the_capture_note_is_utf8_even_when_the_locale_is_not(capture, tmp_path, monkeypatch):
    ascii_locale(monkeypatch)
    code, out = run(capture, tmp_path, FakeSec(name="Acm\u00e9 Corp\u2019s"), "ACME")
    assert code == 0
    assert "Acm\u00e9 Corp\u2019s".encode("utf-8") in (out / "ACME" / "CAPTURED.txt").read_bytes()


def test_a_period_with_no_annual_report_is_an_error_and_leaves_the_previous_capture(
        capture, tmp_path, capsys):
    cache = previous_capture(tmp_path)
    code, _ = run(capture, tmp_path, FakeSec(), "ACME", "--document", "1999-09-30")
    assert code == 1 and "no annual report for the period ending 1999-09-30" in (
        capsys.readouterr().err)
    assert_previous_capture_intact(cache)
