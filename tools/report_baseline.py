"""The whole report of every frozen company the engine accepts, as one digest per table.

    python tools/report_baseline.py                 # compares with tests/golden/report_baseline.json
    python tools/report_baseline.py --write         # writes it again: only on purpose, and said in the commit
    python tools/report_baseline.py --dump DIR      # the full outputs as files, to see WHAT moved with a diff
    python tools/report_baseline.py AAPL DIAGEO     # only those

It exists to show that a change meant for one kind of company leaves the report of every other as it was.
Each company is fetched from its frozen cache into a temporary store, offline, with a fixed quote, the
frozen ECB rates and a fixed clock; then ``accounts``, ``metrics``, ``latest``, ``graham`` and
``report-tables`` run through the command line. Version stamps and the path of the temporary store are left
out of the digests, so a new version of the chart alone moves nothing. An ESEF report has no share count on
a cover, so those companies get one, and Pluxee its two overrides and its own cash: without them every
figure with a price would be a dash, and a change there would not be seen. Those records go straight into
the store, with a document that does not exist: they are the state to report on, not a test of how they are
recorded. A company with no frozen cache in this checkout is an error, never a silent pass.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import shutil
import sqlite3
import sys
import tempfile
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, NamedTuple
from unittest import mock

import valor.esef.pipeline as esef
import valor.quote as market
from valor.cli import main as valor
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden"
BASELINE = GOLDEN / "report_baseline.json"
NOW = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
PRICE_DATE = date(2026, 10, 20)
VERSIONS = frozenset({"engine", "chart_version", "mapping_version", "pdf_labels_version", "version"})


class Frozen(NamedTuple):
    cache: str  # the folder under tests/golden that holds the cache
    ref: str  # what `valor fetch` is asked for
    currency: str  # of the quote: the reporting currency, so that no rate outside the frozen file is needed
    price: str
    extra: tuple[str, ...] = ()
    shares: tuple[int, str] | None = None  # outstanding, and the day: not before the close of the last year
    overrides: tuple[tuple[str, str], ...] = ()  # concept, line item
    own_cash: tuple[int, int] | None = None  # fiscal year, amount
    # recorded from the text of a report: measure, fiscal year, value, figure as printed
    printed: tuple[tuple[str, int, str, str], ...] = ()


# the answer the developer needs before any table is written
INSUR_KIND = ("--kind", "developer", "--also", "property_owner", "--kind-reason", "baseline")

COMPANIES: dict[str, Frozen] = {
    "AAPL": Frozen("AAPL", "AAPL", "USD", "250"),
    "KO": Frozen("KO", "KO", "USD", "70"),
    "MU": Frozen("MU", "MU", "USD", "120"),
    "WMT": Frozen("WMT", "WMT", "USD", "100"),
    "DEO": Frozen("DEO", "DEO", "USD", "110"),
    "UL": Frozen("UL", "UL", "EUR", "52"),
    "DIAGEO": Frozen("esef/DIAGEO", "213800ZVIELEA55JMJ32", "USD", "27",
                     shares=(2_220_000_000, "2026-06-30")),
    "UNILEVER": Frozen("esef/UNILEVER", "549300MKFYEKVRWML317", "EUR", "52",
                       shares=(2_180_000_000, "2025-12-31")),
    "INDITEX": Frozen("esef/INDITEX", "549300TTCXZOGZM2EY83", "EUR", "48",
                      shares=(3_113_000_000, "2026-01-31")),
    "PLUXEE": Frozen("esef/PLUXEE", "213800RQNIQT48SEEO85", "EUR", "20",
                     ("--isin", "NL0015001W49", "--ticker", "PLX"), shares=(137_640_289, "2026-08-31"),
                     overrides=(("plx:ValueInCirculationAndRelatedPayables", "client_funds_obligations"),
                                ("plx:RestrictedCashRelatedToTheFloat", "client_funds_assets")),
                     own_cash=(2026, 548_000_000)),
    "MERLIN": Frozen("esef/MERLIN", "959800L8KD863DP30X04", "EUR", "12",
                     shares=(563_724_899, "2025-12-31")),
    "INSUR": Frozen("esef/INSUR", "959800WGUAJ7RBWZRY77", "EUR", "10", INSUR_KIND,
                    shares=(18_669_031, "2025-12-31"),
                    # recorded from the text of a report only: no record read in a picture
                    printed=(("total_debt", 2025, "235110000", "235110"),
                             ("nav", 2025, "286000000", "286000"),
                             ("nav_per_share", 2025, "15.36", "15.36"),
                             ("net_initial_yield", 2025, "0.0375", "3.75"),
                             ("minority_property", 2025, "2000000", "2000"))),
}


class FixedDay(date):
    """The day of the download, which the ESEF route takes from the clock and the report prints."""

    @classmethod
    def today(cls) -> date:
        return NOW.date()


class BaselineError(Exception):
    """A company cannot be read: no frozen cache, or a command that fails."""


def run(root: Path, *argv: str) -> dict[str, Any]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = valor(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    if code != 0:
        raise BaselineError(f"valor {' '.join(argv)}: exit {code}: {out.getvalue()[:600]}")
    return json.loads(out.getvalue())


def record(root: Path, company_id: str, spec: Frozen) -> None:
    """The share count, the own cash and the printed measures of the company, as rows of the store."""
    at, quotes = NOW.isoformat(timespec="seconds"), json.dumps(["baseline"])
    pdf = ("0" * 64, "baseline.pdf", 1, quotes, "baseline")
    db = sqlite3.connect(root / "valor.sqlite")
    try:
        with db:
            if spec.shares:
                db.execute("""INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256,
                                  pdf_path, pdf_page, quotes, reason, reference, created_at)
                              VALUES (?,?,0,?,?,?,?,?,?,'{}',?)""", (company_id, *spec.shares, *pdf, at))
            if spec.own_cash:
                year, amount = spec.own_cash
                db.execute("""INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale,
                                  pdf_sha256, pdf_path, pdf_page, quotes, reason, reference, created_at)
                              VALUES (?,?,?,?,'units',?,?,?,?,?,'{}',?)""",
                           (company_id, year, str(amount), str(amount), *pdf, at))
            for measure, year, value, typed in spec.printed:
                page = json.dumps([{"figure": typed, "page": 1, "scale": None}])
                db.execute("""INSERT INTO printed_measure (company_id, measure, fiscal_year, value, currency,
                                  printed, quotes, definition, definition_page, basis, appraiser, holders,
                                  pdf_sha256, pdf_path, reason, created_at)
                              VALUES (?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?)""",
                           (company_id, measure, year, value, "EUR", page, quotes,
                            "a definition long enough to be one",
                            "nta" if measure.startswith("nav") else None,
                            "baseline" if measure.startswith("nav") else None,
                            "parent" if measure == "nav" else None, "0" * 64, "baseline.pdf", "baseline",
                            at))
    finally:
        db.close()


def plain(value: Any, root: str) -> Any:
    """The output without its version stamps and without the path of the temporary store."""
    if isinstance(value, Mapping):
        return {k: plain(v, root) for k, v in value.items() if k not in VERSIONS}
    if isinstance(value, list):
        return [plain(v, root) for v in value]
    return value.replace(root, "<store>") if isinstance(value, str) else value


def outputs(name: str) -> dict[str, str]:
    """Every part of the report of one company as text: ``<command>/<table or section>`` -> its content."""
    spec = COMPANIES[name]
    cache = GOLDEN / spec.cache / "cache"
    if not cache.is_dir():
        raise BaselineError(f"no frozen cache for {name} in {cache}")
    with (tempfile.TemporaryDirectory(prefix="valor-baseline-") as folder,
          mock.patch.object(market, "now", lambda: NOW), mock.patch.object(esef, "date", FixedDay)):
        root = Path(folder)
        shutil.copytree(cache, root / "cache")
        run(root, "fetch", spec.ref, "--years", "12", *spec.extra)
        for concept, line in spec.overrides:
            run(root, "override", spec.ref, concept, line, "--from", "2023-08-31", "--to", "2026-08-31",
                "--reason", "baseline")
        if spec.overrides:
            run(root, "fetch", spec.ref, "--years", "12", *spec.extra)
        store = Store(root / "valor.sqlite")
        try:
            store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
            company_id = store.company(spec.ref).company_id
            store.add_quote(QuoteRow(company_id, "2026-10-22T09:00:00", "agreed",
                                     Decimal(spec.price), spec.currency, PRICE_DATE.isoformat(), None,
                                     {"reason": None}))
        finally:
            store.close()
        record(root, company_id, spec)
        parts: dict[str, str] = {}
        for command in ("accounts", "metrics", "latest", "graham", "report-tables"):
            years = () if command in ("latest", "graham") else ("--years", "10")
            answer = plain(run(root, command, spec.ref, *years), str(root))
            if command == "report-tables":
                answer.pop("markdown")  # the same tables, joined
                parts |= {f"{command}/{table}": text for table, text in answer.pop("tables").items()}
            parts |= {f"{command}/{key}": value if isinstance(value, str) else
                      json.dumps(value, ensure_ascii=False, indent=1) for key, value in answer.items()}
        return parts


def digests(parts: Mapping[str, str]) -> dict[str, str]:
    return {key: hashlib.sha256(text.encode("utf-8")).hexdigest()[:16] for key, text in parts.items()}


def moved(stored: Mapping[str, str], now: Mapping[str, str]) -> list[str]:
    """What differs, one line per part: changed, new or gone. The order of the parts counts too."""
    out = [f"changed {k}" for k in now if k in stored and stored[k] != now[k]]
    out += [f"new {k}" for k in now if k not in stored]
    out += [f"gone {k}" for k in stored if k not in now]
    return out or ([] if list(stored) == list(now) else ["the order of the parts"])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="report_baseline", description=__doc__.split("\n")[0])
    parser.add_argument("names", nargs="*", metavar="COMPANY", help=f"default: all ({', '.join(COMPANIES)})")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dump", type=Path, help="folder for the full outputs")
    args = parser.parse_args(argv)
    if unknown := [n for n in args.names if n not in COMPANIES]:
        parser.error(f"unknown company: {', '.join(unknown)}")
    stored = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    different = False
    for name in args.names or COMPANIES:
        try:
            parts = outputs(name)
        except BaselineError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if args.dump:
            for key, text in parts.items():
                target = args.dump / name / f"{key}.txt"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
        now = digests(parts)
        for line in moved(stored.get(name, {}), now):
            different = True
            print(f"{name}: {line}")
        stored[name] = now
    if args.write:
        BASELINE.write_text(json.dumps({n: stored[n] for n in COMPANIES if n in stored}, indent=1) + "\n",
                            encoding="utf-8")
        return 0
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
