"""Spike 2: the real shape of filings.xbrl.org (docs/decisions/0002).

    python spikes/esef_probe.py     # writes spikes/out/esef-<date>.json

Entities probed: Inditex (ES), Diageo (UK), Unilever (NL/UK), Pluxee and Sodexo (FR), by LEI.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx

BASE = "https://filings.xbrl.org"
ENTITIES = {
    "Inditex": "549300TTCXZOGZM2EY83",
    "Diageo": "213800ZVIELEA55JMJ32",
    "Unilever": "549300MKFYEKVRWML317",
    "Pluxee": "213800RQNIQT48SEEO85",  # Euronext Paris, FY ends 31 Aug, spun off from Sodexo in 2024
    "Sodexo": "969500LCBOG12HXPYM84",  # Pluxee's former parent, for the pre-spin-off history
}


@dataclass(frozen=True)
class FilingRow:
    fxo_id: str
    period_end: date
    variant: int  # the trailing -0 / -1 of the fxo_id: a re-submission of the same period
    published: str | None  # absent on some filings
    date_added: str
    json_url: str | None
    error_count: int


def filing_rows(body: bytes) -> list[FilingRow]:
    rows = []
    for item in json.loads(body)["data"]:
        a = item["attributes"]
        rows.append(FilingRow(
            fxo_id=a["fxo_id"], period_end=date.fromisoformat(a["period_end"]),
            variant=int(a["fxo_id"].rsplit("-", 1)[-1]), published=a.get("published"),
            date_added=a["date_added"], json_url=a.get("json_url"),
            error_count=a.get("error_count") or 0))
    return rows


def latest_per_period(rows: list[FilingRow]) -> dict[date, FilingRow]:
    """One filing per period: the highest re-submission number, then the latest upload."""
    best: dict[date, FilingRow] = {}
    for row in rows:
        cur = best.get(row.period_end)
        if cur is None or (row.variant, row.date_added) > (cur.variant, cur.date_added):
            best[row.period_end] = row
    return best


@dataclass(frozen=True)
class JsonFact:
    concept: str
    start: date | None
    end: date  # INCLUSIVE last day: the file's exclusive end minus one day
    unit: str | None
    value: str
    decimals: int | None


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def plain_facts(body: bytes) -> list[JsonFact]:
    """Facts with no dimension beyond concept, entity, period and unit (the primary statements)."""
    out = []
    for fact in json.loads(body)["facts"].values():
        dims = fact["dimensions"]
        if set(dims) - {"concept", "entity", "period", "unit"}:
            continue
        period = dims["period"]
        if "/" in period:
            start_text, end_text = period.split("/")
            start, end = _day(start_text), _day(end_text) - timedelta(days=1)
        else:
            start, end = None, _day(period) - timedelta(days=1)
        decimals = fact.get("decimals")
        out.append(JsonFact(dims["concept"], start, end, dims.get("unit"), str(fact["value"]),
                            int(decimals) if decimals not in (None, "INF") else None))
    return out


def fiscal_period_end(body: bytes) -> date:
    """The report's fiscal year end: the latest end among duration contexts of 300+ days.

    Not the API `period_end` (Unilever's is a filing date), not the latest end of any duration (1-day
    dividend contexts end on that date), and not the context with most facts (the comparative year can
    win).
    """
    ends = [f.end for f in plain_facts(body) if f.start and (f.end - f.start).days + 1 >= 300]
    return max(ends)


def summarise(body: bytes) -> dict[str, object]:
    data = json.loads(body)
    facts = list(data["facts"].values())
    plain = plain_facts(body)
    keys = Counter((f.concept, f.start, f.end, f.unit) for f in plain)
    values: dict[tuple, set[Decimal]] = {}
    for f in plain:
        values.setdefault((f.concept, f.start, f.end, f.unit), set()).add(Decimal(f.value))
    return {
        "facts": len(facts),
        "plain_facts": len(plain),
        "extra_dimension_keys": dict(Counter(
            k for fact in facts for k in fact["dimensions"]
            if k not in ("concept", "entity", "period", "unit"))),
        "concept_prefixes": dict(Counter(f.concept.split(":")[0] for f in plain)),
        "repeated_keys": sum(1 for n in keys.values() if n > 1),
        "conflicting_repeats": sum(1 for v in values.values() if len(v) > 1),
        "namespaces": data["documentInfo"].get("namespaces", {}),
        "units": sorted({f.unit or "" for f in plain}),
        "period_ends": sorted({f.end.isoformat() for f in plain if f.start})[-4:],
    }


def _get(path: str) -> bytes:
    r = httpx.get(BASE + path, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


def main() -> int:
    report = {}
    for name, lei in ENTITIES.items():
        try:
            body = _get(f"/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=50")
            rows = filing_rows(body)
            chosen = latest_per_period(rows)
            entry: dict[str, object] = {
                "filings": len(rows), "periods": sorted(d.isoformat() for d in chosen),
                "resubmitted_periods": sorted(
                    d.isoformat() for d in chosen if sum(r.period_end == d for r in rows) > 1),
                "without_published_date": sum(r.published is None for r in rows),
                "with_errors": sum(r.error_count > 0 for r in rows)}
            newest = chosen[max(chosen)]
            if newest.json_url:
                entry["newest_summary"] = summarise(_get(newest.json_url))
            report[name] = entry
        except Exception as exc:
            report[name] = {"error": f"{type(exc).__name__}: {exc}"}
    path = Path("spikes/out") / f"esef-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str, ensure_ascii=False))
    print(json.dumps(report, indent=2, default=str, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
