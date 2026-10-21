"""Capture a frozen real-data fixture for the golden tests. Needs the network and a SEC User-Agent.

    VALOR_SEC_USER_AGENT="Your Name you@example.com" python tools/capture_golden.py AAPL
    ... python tools/capture_golden.py AAPL --document 2023-09-30 --as-of 2026-10-21

Writes tests/golden/<TICKER>/cache/ (trimmed ticker index, submissions, the archive pages of
submissions that can hold filings since MIN_YEAR, and company facts; with ``--document`` the trimmed
inline-XBRL annual report for that fiscal year-end) and tests/golden/<TICKER>/CAPTURED.txt (date,
size and the result of the strict parse). The paths hang from the repository, not from the
directory the tool is launched from. Everything is downloaded, trimmed and checked before the
previous capture of the ticker is deleted, so a failure leaves it as it was.

``--as-of`` (an ISO date) freezes the capture as of that day: nothing filed later is kept, so the
data is the same whenever you capture and a new 10-K the day after cannot change what the golden
tests mean (they use the 10-Qs filed after the last 10-K).

Trimming keeps every concept of the standard taxonomies (and the cover-page share counts), never
only the ones the mapping uses today: a capture that depended on the mapping would hide the very
concept a failing golden test says is missing. Recapture only when the fixture format changes,
and read the diff of the golden tests when you do.

The ``--document`` filing is first parsed whole, as strictly as the engine's inline reader parses
it. If it is refused, that is a finding: it is printed and nothing is frozen (the trimmed extract
would be well-formed XML whatever the original was).

Filings other than the ``--document`` one are not stored: the golden tests run without them, so
the extension scan reports ``source_unavailable`` for those years, said in the report.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from datetime import date
from pathlib import Path

from valor.config import ConfigError, load_config, require_user_agent
from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_submissions_page,
    trim_tickers,
    wanted_pages,
)
from valor.http import CachedFetcher, FetchError, Transport, _httpx_transport
from valor.sec.client import (
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    SecClient,
    document_url,
    pad_cik,
)

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "tests" / "golden"

# Fixed, not "today minus nine": a golden capture must not lose a year of history as time passes.
MIN_YEAR = 2017

_ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def iso_day(text: str) -> str:
    """A calendar day as YYYY-MM-DD, nothing looser (2026-1-21 and 20261021 would silently match
    nothing in a string comparison)."""
    try:
        if not _ISO_DAY.fullmatch(text):
            raise ValueError(text)
        date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a day as YYYY-MM-DD") from None
    return text


def main(argv: list[str], *, env: Mapping[str, str] | None = None,
         transport: Transport = _httpx_transport, golden_dir: Path = GOLDEN_DIR,
         min_interval: float = 0.11) -> int:
    parser = argparse.ArgumentParser(prog="capture_golden")
    parser.add_argument("ticker")
    parser.add_argument("--document", metavar="REPORT_DATE", type=iso_day,
                        help="also keep the trimmed annual report with this period end (YYYY-MM-DD)")
    parser.add_argument("--as-of", metavar="DATE", default=None, type=iso_day,
                        help="keep only what was filed on or before this day (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    ticker = args.ticker
    try:
        user_agent = require_user_agent(load_config(env))
    except ConfigError as exc:
        print(f"capture_golden: {exc}", file=sys.stderr)
        return 1
    # Everything is computed and checked BEFORE the previous capture is touched: a failed download,
    # a malformed payload or a refused filing must leave the files already frozen as they were.
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=user_agent, transport=transport,
                                min_interval=min_interval)
        client = SecClient(fetcher)
        try:
            exact = [c for c in client.candidates(ticker) if ticker.upper() in c.tickers]
            if len(exact) != 1:
                print(f"{ticker!r} is not one exact SEC ticker", file=sys.stderr)
                return 1
            company = exact[0]
            cik = int(company.cik)
            tickers_body = fetcher.get(URL_TICKERS).body
            subs_body = fetcher.get(URL_SUBMISSIONS.format(cik=company.cik)).body
            pages = {name: trim_submissions_page(
                fetcher.get(URL_SUBMISSIONS_PAGE.format(name=name)).body,
                min_filed_year=MIN_YEAR, filed_through=args.as_of)
                for name in wanted_pages(subs_body, min_filed_year=MIN_YEAR,
                                         filed_through=args.as_of)}
            _, _, fetched_on = client.companyfacts(company.cik)
            facts_body = fetcher.get(URL_FACTS.format(cik=pad_cik(company.cik))).body
            documents: dict[str, bytes] = {}
            if args.document:
                wanted = date.fromisoformat(args.document)
                sub = client.submissions(company.cik)
                filing = next((f for f in sub.annual_filings() if f.report_date == wanted), None)
                if filing is None:
                    print(f"no annual report for the period ending {wanted}", file=sys.stderr)
                    return 1
                url = document_url(sub.cik, filing)
                try:  # the strict parse of the whole filing, the one scan_inline does
                    documents[url] = trim_inline_document(fetcher.get(url, max_age_days=None).body)
                except ValueError as exc:
                    print(f"FINDING: the engine's inline reader refuses {url}: {exc}\n"
                          "nothing was frozen", file=sys.stderr)
                    return 1
            tickers = trim_tickers(tickers_body, cik)
            submissions = trim_submissions(subs_body, min_filed_year=MIN_YEAR,
                                           filed_through=args.as_of)
            facts = trim_companyfacts(facts_body, min_end_year=MIN_YEAR, filed_through=args.as_of)
        except (FetchError, ValueError, KeyError, TypeError) as exc:
            print(f"capture_golden: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    out = golden_dir / ticker.upper() / "cache"
    if out.exists():
        shutil.rmtree(out)  # seed_golden only writes: an older capture must not survive
    seed_golden(out, cik=cik, tickers=tickers, submissions=submissions, facts=facts,
                documents=documents, pages=pages, fetched_on=fetched_on.isoformat())
    size = sum(p.stat().st_size for p in out.iterdir())
    (out.parent / "CAPTURED.txt").write_text(
        f"{company.name} (CIK {company.cik}) captured {fetched_on.isoformat()}, {size} bytes, "
        f"{len(documents)} document(s), {len(pages)} archive page(s), "
        f"as of {args.as_of or 'capture day'}"
        + (", strict parse: ok" if documents else "") + "\n", encoding="utf-8")
    print(f"captured {company.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
