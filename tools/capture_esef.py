"""Capture a frozen ESEF fixture for the golden tests. Needs the network (filings.xbrl.org and GLEIF).

    python tools/capture_esef.py INDITEX 549300TTCXZOGZM2EY83 --as-of 2026-10-31 \\
        --terms "<what the terms of filings.xbrl.org and GLEIF say, as read today>"

Writes tests/golden/esef/<NAME>/cache/ (the filings list of the LEI as one page, every report's
xBRL-JSON without its text facts, every package's taxonomy without its report and images, the text of
the newest consolidated report, and GLEIF's record and ISINs of the LEI) and
tests/golden/esef/<NAME>/CAPTURED.txt (date, as-of, what was kept and left out, sizes, the terms as
read, and the SHA-256 of each original xBRL-JSON). Everything is downloaded, trimmed and read back
by the engine's own reader, and written whole beside the previous capture before it is swapped in:
a failure leaves it as it was. ``--terms`` left empty or as the placeholder is refused.
Nothing filed (added to the register) after ``--as-of`` is kept. A capture over ``--max-mb`` is
refused: trim more, or capture fewer years, never commit a large fixture by accident.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

from valor.esef.client import URL_FILINGS, USER_AGENT, ClientError, EsefClient, absolute, choose_reports
from valor.esef.fixtures import trim_filings, trim_package, trim_report, trim_xbrl_json
from valor.esef.report import ReportError, read_report
from valor.gleif import URL_ISINS, URL_RECORD
from valor.http import CachedFetcher, FetchError, Transport, _httpx_transport, seed_cache
from valor.identifiers import is_lei

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "tests" / "golden" / "esef"
_NAME = re.compile(r"[A-Z][A-Z0-9_]{1,30}")


def main(argv: list[str], *, transport: Transport = _httpx_transport, golden_dir: Path = GOLDEN_DIR,
         min_interval: float = 1.0) -> int:
    parser = argparse.ArgumentParser(prog="capture_esef")
    parser.add_argument("name", help="the folder name, in capitals (INDITEX)")
    parser.add_argument("lei")
    parser.add_argument("--as-of", required=True, help="keep only what was added on or before this day")
    parser.add_argument("--terms", required=True, help="the terms of use of the sources, as read today")
    parser.add_argument("--max-mb", type=float, default=3.0)
    parser.add_argument("--work", type=Path, help="keep the downloads in this folder, so that a second run "
                        "after a cut connection goes on from there; delete it yourself afterwards")
    args = parser.parse_args(argv)
    if not _NAME.fullmatch(args.name) or not is_lei(args.lei):
        print("capture_esef: NAME is capitals and digits, LEI a valid LEI", file=sys.stderr)
        return 1
    if not args.terms.strip() or "<" in args.terms or ">" in args.terms:
        print("capture_esef: --terms is what the terms of use say as read today, not left empty "
              "or as the placeholder", file=sys.stderr)
        return 1
    try:
        if date.fromisoformat(args.as_of).isoformat() != args.as_of:
            raise ValueError(args.as_of)
    except ValueError:
        print(f"capture_esef: {args.as_of!r} is not a day as YYYY-MM-DD", file=sys.stderr)
        return 1
    bodies: dict[str, bytes] = {}
    where = args.lei
    hashes: list[str] = []
    with contextlib.nullcontext(args.work) if args.work else tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=USER_AGENT, transport=transport,
                                min_interval=min_interval)
        try:
            client = EsefClient(fetcher)
            items = []
            url = URL_FILINGS.format(lei=args.lei)
            while url:  # every page, as the client reads them
                page = json.loads(fetcher.get(url).body)
                items += page["data"]
                url = absolute(page["links"]["next"]) if (page.get("links") or {}).get("next") else ""
            bodies[URL_FILINGS.format(lei=args.lei)] = trim_filings(items, args.as_of)
            rows = [r for r in client.filings(args.lei) if r.date_added[:10] <= args.as_of]
            read = []
            for row in rows:
                where = row.filing_id
                if row.json_url:
                    original = fetcher.get(absolute(row.json_url), max_age_days=None).body
                    hashes.append(f"{row.filing_id} {hashlib.sha256(original).hexdigest()}")
                    trimmed = trim_xbrl_json(original)
                    before = read_report(original, filing_id=row.filing_id)
                    after = read_report(trimmed, filing_id=row.filing_id)
                    if (before.kind, before.fiscal_end, len(before.facts)) != (
                            after.kind, after.fiscal_end, len(after.facts)):
                        print(f"FINDING: trimming changes what the engine reads of {row.filing_id}",
                              file=sys.stderr)
                        return 1
                    bodies[absolute(row.json_url)] = trimmed
                    read.append((row, after))
                if row.package_url:
                    bodies[absolute(row.package_url)] = trim_package(
                        fetcher.get(absolute(row.package_url), max_age_days=None).body)
            chosen, ignored = choose_reports(read, args.lei)
            if not chosen:
                print("capture_esef: no consolidated report to freeze", file=sys.stderr)
                return 1
            newest = chosen[max(chosen)].row
            if newest.report_url:
                bodies[absolute(newest.report_url)] = trim_report(
                    fetcher.get(absolute(newest.report_url), max_age_days=None).body)
            for gleif in (URL_RECORD.format(lei=args.lei), URL_ISINS.format(lei=args.lei)):
                bodies[gleif] = fetcher.get(gleif).body
        except (FetchError, ClientError, ReportError, ValueError, KeyError, TypeError,
                zipfile.BadZipFile, AttributeError) as exc:
            print(f"capture_esef: {type(exc).__name__}: {exc} (while reading {where})", file=sys.stderr)
            return 1
    size = sum(len(b) for b in bodies.values())
    if size > args.max_mb * 1_000_000:
        print(f"capture_esef: {size} bytes is over the budget of {args.max_mb} MB: nothing was written",
              file=sys.stderr)
        return 1
    out = golden_dir / args.name / "cache"
    years = sorted(str(chosen[end].report.fiscal_year) for end in chosen)
    out.parent.mkdir(parents=True, exist_ok=True)
    record = out.parent / "CAPTURED.txt"
    installed = False
    stage = Path(tempfile.mkdtemp(prefix=".capture-", dir=out.parent))  # beside it: one rename away
    try:  # written whole beside the previous capture, then swapped in: a failure leaves it as it was
        for url, body in sorted(bodies.items()):
            seed_cache(stage / "cache", url, body, args.as_of)
        (stage / "CAPTURED.txt").write_text(
            f"{args.name} (LEI {args.lei}) captured {date.today().isoformat()} as of {args.as_of}: "
            f"{size} bytes, {len(rows)} filing(s), fiscal years {', '.join(years)}, newest report text "
            f"{newest.filing_id}, left out: {json.dumps(ignored, ensure_ascii=False)}\n"
            f"terms as read: {args.terms}\n" + "".join(f"sha256 {h}\n" for h in hashes),
            encoding="utf-8")
        if out.exists():
            out.rename(stage / "previous")
        if record.exists():
            record.rename(stage / "previous.txt")
        (stage / "CAPTURED.txt").rename(record)
        installed = True
        (stage / "cache").rename(out)  # the last step: the capture and its record go in together
    except OSError as exc:
        if (stage / "previous").exists() and not out.exists():
            (stage / "previous").rename(out)
        if installed:  # the new record was already in place: take it out
            record.unlink(missing_ok=True)
        if (stage / "previous.txt").exists():
            (stage / "previous.txt").rename(record)
        print(f"capture_esef: {exc}: the previous capture is kept", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"captured {args.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
