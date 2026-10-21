"""Command line: JSON on stdout (``--table`` for a human table), errors as JSON with an exit code.

Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.chart import Chart, ChartError, load_us_gaap
from valor.chart import Mapping as ChartMapping
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError
from valor.marks import NO_VALUE, legend, mark
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Source
from valor.normalise import NormaliseError
from valor.overrides import (
    Override,
    OverrideError,
    add_override,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.redact import redact
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.store import AmbiguousCompany, Company, Store, StoreError

EXIT_OK, EXIT_ERROR, EXIT_AMBIGUOUS, EXIT_OUT_OF_SCOPE = 0, 1, 2, 3
MAX_YEARS = 100


# The ``error`` field of the JSON line is one vocabulary: snake_case codes, never a class name (a
# renamed class must not break the contract of the skill that reads it). First match wins.
ERROR_CODES: dict[type[BaseException], str] = {
    ConfigError: "config", OverrideError: "override", UnsupportedQuery: "unsupported_query",
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    sqlite3.Error: "database", OSError: "io",
}
INTERNAL = "internal"


def error_code(exc: BaseException) -> str:
    return next((code for cls, code in ERROR_CODES.items() if isinstance(exc, cls)), INTERNAL)


class CliError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = EXIT_ERROR, **extra: Any):
        super().__init__(message)
        self.code, self.exit_code, self.extra = code, exit_code, extra


@dataclass
class Context:
    config: Config
    store: Store
    fetcher: CachedFetcher
    client: SecClient
    chart: Chart
    mapping: ChartMapping


def build_context(config: Config) -> Context:
    ua = config.sec_user_agent if config.offline else require_user_agent(config)
    fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    chart, mapping = load_us_gaap()
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping)


def _json_default(value: object) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"not serialisable: {type(value)}")


def _emit(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default))


# ---- helpers ---------------------------------------------------------------------------------


def _resolve_stored(ctx: Context, ref: str) -> Company:
    try:
        company = ctx.store.company(ref)
    except AmbiguousCompany as exc:
        raise CliError("ambiguous", f"{exc}", EXIT_AMBIGUOUS, candidates=[
            {"company_id": c.company_id, "name": c.name, "ticker": c.ticker}
            for c in exc.matches]) from exc
    if company is None:
        raise CliError("not_fetched", f"{ref!r} has not been fetched yet: run `valor fetch {ref}`")
    return company


def _resolve_remote(ctx: Context, ref: str) -> CompanyMatch:
    matches = ctx.client.candidates(ref)
    if not matches:
        raise CliError("not_found", f"no SEC registrant matches {ref!r}")
    if len(matches) > 1:
        raise CliError("ambiguous", f"{len(matches)} companies match {ref!r}; ask Josemi which",
                       EXIT_AMBIGUOUS,
                       candidates=[{"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
                                   for c in matches[:10]])
    return matches[0]


# ---- commands --------------------------------------------------------------------------------


def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
        if len(matches) <= 3:
            sub = ctx.client.submissions(c.cik)
            row.update(sic=sub.sic, sic_description=sub.sic_description,
                       in_scope=not is_financial_sic(sub.sic))
        rows.append(row)
    _emit({"query": args.query, "ambiguous": len(matches) > 1, "candidates": rows,
           "total": len(matches)})


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
    candidate = _resolve_remote(ctx, args.company)
    report = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart,
                       ctx.mapping, candidate.cik, years=args.years)
    _emit(report.as_dict())


def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    all_years = sorted({f.fiscal_year for f in facts})[-years:]
    by_line: dict[str, dict[int, Any]] = {}
    for f in facts:
        if f.fiscal_year not in all_years:
            continue
        by_line.setdefault(f.line_item, {})[f.fiscal_year] = {
            "value": f.value, "status": str(f.status), "mark": mark(f), "reason": f.reason,
            "concept": f.concept, "document": f.document, "period_end": f.period_end,
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
        }
    lines = []
    for line in ctx.chart.lines:
        if line.id in by_line:
            lines.append({"line_item": line.id, "label": line.label, "statement": line.statement,
                          "unit": line.unit, "values": {str(y): v for y, v in
                                                         sorted(by_line[line.id].items())}})
    with_report = sorted({f.fiscal_year for f in facts
                          if f.reason != NO_FILING_FOR_YEAR and f.fiscal_year in all_years})
    return {"company": company.name, "company_id": company.company_id, "ticker": company.ticker,
            "currency": company.currency, "fetched_on": company.fetched_on,
            "share_count_check": (company.detail or {}).get("share_count_check"),
            "fiscal_years": all_years, "lines": lines,
            # A short history is said, never padded (spin-offs, recent listings).
            "history": {"requested": years, "with_data": len(with_report),
                        "first": with_report[0] if with_report else None,
                        "short": len(with_report) < years}}


def _table(data: dict[str, Any]) -> str:
    years = data["fiscal_years"]
    out = [f"{data['company']} ({data['currency']}, millions unless per share)  "
           f"fetched {data['fetched_on']}",
           f"{'':34}" + "".join(f"{y:>14}" for y in years)]
    marks: list[str] = []
    for line in data["lines"]:
        cells = []
        for y in years:
            cell = line["values"].get(str(y))
            if not cell or cell["value"] is None:
                cells.append(f"{NO_VALUE:>14}")
                marks.append(NO_VALUE)
                continue
            marks.append(cell["mark"])
            v = Decimal(cell["value"])
            shown = f"{v:,.2f}" if line["unit"] == "per_share" else f"{v / Decimal(10**6):,.1f}"
            cells.append(f"{shown + ' ' + cell['mark']:>14}")
        out.append(f"{line['label'][:33]:34}" + "".join(cells))
    if data.get("share_count_check") != "ok":  # the ✓ of a per-share line would overstate it
        out.append(f"Per-share lines: split check {data.get('share_count_check')} (the cover-page "
                   "share count cannot rule out a split after the last annual report)")
    if marks:
        out.append(legend(marks))
    return "\n".join(out)


def cmd_accounts(ctx: Context, args: argparse.Namespace) -> None:
    data = _accounts(ctx, _resolve_stored(ctx, args.company), args.years)
    print(_table(data)) if args.table else _emit(data)


def cmd_gaps(ctx: Context, args: argparse.Namespace) -> None:
    company = _resolve_stored(ctx, args.company)
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    interim = ctx.store.facts(company.company_id, source=Source.SEC_XBRL, interim=True)
    problems = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "status": str(f.status),
                 "reason": f.reason, "detail": f.detail or None}
                for f in facts if f.value is None and f.reason != NOT_TAGGED]
    not_tagged: dict[str, list[int]] = {}
    for f in facts:
        if f.reason == NOT_TAGGED:
            not_tagged.setdefault(f.line_item, []).append(f.fiscal_year)
    inconsistent = sorted({(f.fiscal_year, tuple((f.detail or {}).get("failed_identities", ())))
                           for f in facts if str(f.status) == "official_inconsistent"})
    # Values the figure did not use: a higher-ranked concept won, or a condition left them out.
    shadowed = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "concept": f.concept,
                 "value": f.value, "also_reported": f.detail["shadowed"]}
                for f in [*facts, *interim] if f.detail and f.detail.get("shadowed")]
    # Rule N: the value is kept as the older filing printed it, but the newest filing that presents
    # the year no longer reports the line (it may now sit inside another line).
    not_in_latest = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "value": f.value,
                      "document": f.document,
                      "latest_presentation": f.detail["latest_presentation"],
                      "filed": f.detail["filed"]}
                     for f in facts if Flag.NOT_IN_LATEST_PRESENTATION in f.flags]
    effects = override_effects(overrides_for(ctx.store, company.company_id, include_removed=True),
                               [*facts, *interim])
    _emit({
        "company": company.name,
        "unavailable_or_disputed": problems,
        "interim_unavailable_or_disputed": [
            {"line_item": f.line_item, "period_start": f.period_start, "period_end": f.period_end,
             "status": str(f.status), "reason": f.reason, "detail": f.detail or None}
            for f in interim if f.value is None and f.reason != NOT_TAGGED],
        "also_reported_not_used": shadowed,
        "not_in_latest_presentation": not_in_latest,
        "not_tagged_by_line": not_tagged,
        "unmapped_extensions": ctx.store.gaps(company.company_id),
        "official_inconsistent": [{"fiscal_year": y, "failed_identities": list(i)}
                                  for y, i in inconsistent],
        "identities_not_checked_or_failed": (company.detail or {}).get("integrity", []),
        "identities_passed": (company.detail or {}).get("integrity_passed", {}),
        "extension_scan": (company.detail or {}).get("extension_scan", {}),
        "unread_inline_facts": (company.detail or {}).get("unread_inline", []),
        "gate_unchecked": (company.detail or {}).get("gate_unchecked", []),
        "label_collisions": (company.detail or {}).get("label_collisions", {}),
        "currency_tie": (company.detail or {}).get("currency_tie", []),
        "overrides": [_override_row(o, effects[o.id]) for o in overrides_for(
            ctx.store, company.company_id, include_removed=True)],
    })


def cmd_override(ctx: Context, args: argparse.Namespace) -> None:
    rest = args.rest
    if rest and rest[0] == "remove":
        if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal()
                                  and len(rest[1]) <= 18):
            raise CliError("usage", "usage: valor override remove <id>")
        removed = remove_override(ctx.store, int(rest[1]))
        company = ctx.store.company(removed.company_id)
        ref = company.ticker or company.company_id if company else removed.company_id
        _emit({**_override_row(removed),
               "next": f"removed; after `valor fetch {ref}` its figures revert to the mapped value, "
                       "or to missing:no_mapping if no mapped concept is reported"})
        return
    if len(rest) != 3 or not (args.from_period and args.to_period and args.reason):
        raise CliError("usage", "usage: valor override <company> <concept|label> <line_item> "
                       '--from <date> --to <date> --reason "<text>" [--semantic] [--sign 1|-1]; '
                       "or: valor override remove <id>")
    company = _resolve_stored(ctx, rest[0])
    # default_sign raises KeyError for a line outside the chart: add_override says it properly
    sign = args.sign if args.sign is not None else (
        ctx.mapping.default_sign(rest[2]) if rest[2] in ctx.chart.ids() else 1)
    created = add_override(ctx.store, ctx.chart, company_id=company.company_id, key=rest[1],
                           line_item=rest[2], from_period=args.from_period,
                           to_period=args.to_period, reason=args.reason, semantic=args.semantic,
                           sign=sign)
    ref = company.ticker or company.company_id
    if created.key_kind == "label":
        note = ("stored, but a printed-label key maps PDF figures (plan 6): it changes nothing in "
                "XBRL figures")
    else:
        note = (f"stored; it takes effect at the next `valor fetch {ref}`, whose report (and "
                f"`valor gaps {ref}`) says how many figures it changed, or why none; every figure "
                "using it carries J")
    _emit({**_override_row(created), "next": f"{note}; undo with `valor override remove "
                                              f"{created.id}`"})


def _override_row(o: Override, effect: dict[str, Any] | None = None) -> dict[str, Any]:
    row = dict(o.__dict__)
    row["from_period"], row["to_period"] = str(o.from_period), str(o.to_period)
    return {**row, **(effect or {})}


def cmd_status(ctx: Context, args: argparse.Namespace) -> None:
    rows = []
    for c in ctx.store.companies():
        # only the years some filing reports: `fetch --years 12` pads a short history with empty ones
        years = sorted({f.fiscal_year for f in ctx.store.facts(c.company_id)
                        if f.reason != NO_FILING_FOR_YEAR})
        rows.append({"company_id": c.company_id, "name": c.name, "ticker": c.ticker,
                     "currency": c.currency, "fiscal_years": years, "fetched_on": c.fetched_on})
    _emit({"companies": rows})


# ---- entry point -----------------------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    """A usage mistake is a JSON error with exit code 1, not argparse's text and code 2 (which
    this contract reserves for 'ambiguous company')."""

    def error(self, message: str):  # type: ignore[override]
        raise CliError("usage", message)


def _years(text: str) -> int:
    try:
        n = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
    if not 1 <= n <= MAX_YEARS:
        raise argparse.ArgumentTypeError(f"--years must be from 1 to {MAX_YEARS}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="valor", description="value-analyst engine")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("find", help="resolve a ticker or name to SEC registrants")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=12)
    s.set_defaults(func=cmd_fetch)
    s = sub.add_parser("accounts", help="the stored chart of accounts, line items x years")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_accounts)
    s = sub.add_parser("gaps", help="what is missing, disputed or unmapped")
    s.add_argument("company")
    s.set_defaults(func=cmd_gaps)
    s = sub.add_parser("override", help="apply a mapping override, or `override remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--from", dest="from_period")
    s.add_argument("--to", dest="to_period")
    s.add_argument("--reason")
    s.add_argument("--semantic", action="store_true",
                   help="the override changes what the figure means, not just its name")
    s.add_argument("--sign", type=int, choices=(1, -1),
                   help="-1 when the concept is tagged positive but is an outflow; default: the "
                        "sign convention of the chart line")
    s.set_defaults(func=cmd_override)
    s = sub.add_parser("status", help="which companies and years are already fetched")
    s.set_defaults(func=cmd_status)
    return p


def _is_on(value: str | None) -> bool:
    return value is not None and value.strip().lower() in ("1", "true", "yes", "on")


def _fail(code: str, message: str, exit_code: int, secrets: Sequence[str | None],
          **extra: Any) -> int:
    _emit({"error": code, "message": redact(message, secrets), **extra})
    return exit_code


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    environ = os.environ if env is None else env
    secrets: list[str | None] = [environ.get("VALOR_SEC_USER_AGENT")]
    try:
        args = build_parser().parse_args(argv)
        config = load_config(env)
        secrets.append(config.sec_user_agent)
        ctx = build_context(config)
        try:
            args.func(ctx, args)
        finally:
            ctx.store.close()
    except CliError as exc:
        return _fail(exc.code, str(exc), exc.exit_code, secrets, **exc.extra)
    except OutOfScope as exc:
        return _fail("out_of_scope", str(exc), EXIT_OUT_OF_SCOPE, secrets)
    except NoAnnualReports as exc:
        return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets)
    except tuple(ERROR_CODES) as exc:
        return _fail(error_code(exc), str(exc), EXIT_ERROR, secrets)
    except Exception as exc:  # a fault of the program: one redacted line, a traceback on request
        if _is_on(environ.get("VALOR_DEBUG")):  # the usual JSON line, and the traceback beside it
            print(redact(traceback.format_exc(), secrets), file=sys.stderr)
        return _fail(INTERNAL, str(exc), EXIT_ERROR, secrets)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
