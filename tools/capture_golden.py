"""Capture a frozen real-data fixture for the golden tests. Needs the network and a SEC User-Agent.

    VALOR_SEC_USER_AGENT="Your Name you@example.com" python tools/capture_golden.py AAPL
    ... python tools/capture_golden.py AAPL --document 2023-09-30 --as-of 2026-10-21

Writes tests/golden/<TICKER>/cache/ (trimmed ticker index, submissions and company facts, and
with ``--document`` the trimmed inline-XBRL annual report for that fiscal year-end) and
tests/golden/<TICKER>/CAPTURED.txt (date and size).

``--as-of`` (an ISO date) freezes the capture as of that day: nothing filed later is kept, so the
data is the same whenever you capture and a new 10-K the day after cannot change what the golden
tests mean (they use the 10-Qs filed after the last 10-K).

Trimming keeps every concept of the standard taxonomies (and the cover-page share counts), never
only the ones the mapping uses today: a capture that depended on the mapping would hide the very
concept a failing golden test says is missing. Recapture only when the fixture format changes,
and read the diff of the golden tests when you do.

Filings other than the ``--document`` one are not stored: the golden tests run without them, so
the extension scan reports ``source_unavailable`` for those years, said in the report.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from datetime import date
from pathlib import Path

from valor.config import load_config, require_user_agent
from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_tickers,
)
from valor.http import CachedFetcher
from valor.sec.client import (
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_TICKERS,
    SecClient,
    document_url,
    pad_cik,
)

# Fixed, not "today minus nine": a golden capture must not lose a year of history as time passes.
MIN_YEAR = 2017


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="capture_golden")
    parser.add_argument("ticker")
    parser.add_argument("--document", metavar="REPORT_DATE",
                        help="also keep the trimmed annual report with this period end (YYYY-MM-DD)")
    parser.add_argument("--as-of", metavar="DATE", default=None,
                        help="keep only what was filed on or before this day (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    ticker = args.ticker
    user_agent = require_user_agent(load_config())
    # A throwaway cache directory, so a stale entry can never leak into a fixture.
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=user_agent)
        client = SecClient(fetcher)
        exact = [c for c in client.candidates(ticker) if ticker.upper() in c.tickers]
        if len(exact) != 1:
            print(f"{ticker!r} is not one exact SEC ticker", file=sys.stderr)
            return 1
        company = exact[0]
        tickers_body = fetcher.get(URL_TICKERS).body
        subs_body = fetcher.get(URL_SUBMISSIONS.format(cik=company.cik)).body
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
            documents[url] = trim_inline_document(fetcher.get(url, max_age_days=None).body)

    out = Path("tests/golden") / ticker.upper() / "cache"
    seed_golden(
        out, cik=int(company.cik), tickers=trim_tickers(tickers_body, int(company.cik)),
        submissions=trim_submissions(subs_body, min_filed_year=MIN_YEAR, filed_through=args.as_of),
        facts=trim_companyfacts(facts_body, min_end_year=MIN_YEAR, filed_through=args.as_of),
        documents=documents,
        fetched_on=fetched_on.isoformat())
    size = sum(p.stat().st_size for p in out.iterdir())
    (out.parent / "CAPTURED.txt").write_text(
        f"{company.name} (CIK {company.cik}) captured {fetched_on.isoformat()}, {size} bytes, "
        f"{len(documents)} document(s), as of {args.as_of or 'capture day'}\n")
    print(f"captured {company.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
