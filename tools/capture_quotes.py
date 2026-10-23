"""Capture real quote responses, once, for the shape tests of tests/test_quote_real.py.

    python tools/capture_quotes.py

Needs the network. It uses Alpha Vantage's public ``demo`` key, which answers for IBM only, so no
personal key is ever involved and nothing secret is written. Writes tests/golden/quotes/* and
CAPTURED.txt (one line per file: name and capture date). A file already there is kept;
``--refresh`` captures everything again. An answer that is a refusal (``Information``, ``Note``,
``Error Message``, or not a JSON object) is not written. The responses change every day (and the
demo key may serve a frozen sample); the tests assert only what cannot change (shape), never a
price. Recapture only when a source changes its format. A real free key is NOT used here: whether
the free tier serves ``TIME_SERIES_DAILY`` is settled by the first ``valor quote`` with Josemi's key.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import httpx

from valor.fx import URL_ECB, FxError, parse_ecb
from valor.quote import URL_AV

OUT = Path(__file__).resolve().parent.parent / "tests" / "golden" / "quotes"
CAPTURED = OUT / "CAPTURED.txt"
# The demo key answers only the exact example URLs of Alpha Vantage's documentation: with
# ``outputsize=compact`` spelled out it refuses (``Information``), without it it serves the same
# compact series (checked 2026-10-22). ``valor quote`` sends the same request, with no
# ``outputsize`` (compact is the documented default).
CASES = {
    "IBM-alphavantage-daily.json": f"{URL_AV}?function=TIME_SERIES_DAILY&symbol=IBM&apikey=demo",
    "IBM-alphavantage-quote.json": f"{URL_AV}?function=GLOBAL_QUOTE&symbol=IBM&apikey=demo",
    "USD-ecb.csv": URL_ECB.format(currency="USD", start="2024-01-01"),
}


def is_refusal(content: bytes) -> bool:
    """True for an answer that is a refusal or not a JSON object (200 with Information, Note or
    Error Message): it must never be written as a golden file."""
    try:
        doc = json.loads(content)
    except ValueError:
        return True
    return not isinstance(doc, dict) or any(k in doc for k in ("Information", "Note", "Error Message"))


def is_refusal_for(name: str, content: bytes) -> bool:
    """Judge an answer by the kind of file it should become: the ECB CSV must parse into at least
    one rate; everything else is a JSON answer."""
    if name.endswith(".csv"):
        try:
            parse_ecb(content)
        except FxError:
            return True
        return False
    return is_refusal(content)


def main(argv: list[str]) -> int:
    """Capture what is missing; ``--refresh`` captures everything again."""
    refresh = "--refresh" in argv
    OUT.mkdir(parents=True, exist_ok=True)
    stamps = CAPTURED.read_text().splitlines() if CAPTURED.is_file() else []
    dates = dict(line.split() for line in stamps if line.strip())
    for name, url in CASES.items():
        if (OUT / name).is_file() and not refresh:
            print(f"{name}: kept")
            continue
        r = httpx.get(url, timeout=30, follow_redirects=True)
        if r.status_code != 200:
            print(f"{name}: HTTP {r.status_code}", file=sys.stderr)
            return 1
        if is_refusal_for(name, r.content):
            print(f"{name}: the source refused the request (not written)", file=sys.stderr)
            return 1
        (OUT / name).write_bytes(r.content)
        dates[name] = date.today().isoformat()
        print(f"{name}: {len(r.content)} bytes")
    CAPTURED.write_text("".join(f"{name} {day}\n" for name, day in sorted(dates.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
