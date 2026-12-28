"""filings.xbrl.org: the companies it indexes, their filings and the choice of one report per year.

The API is JSON:API (decision 0002): ``/api/entities?filter=...`` finds an entity by name,
``/api/entities/<LEI>/filings`` lists its filings, each with ``fxo_id``, ``period_end``, ``date_added``,
``published`` (absent on most), ``json_url`` (the xBRL-JSON), ``report_url`` (the XHTML report),
``package_url`` (the report package) and ``error_count``. Everything goes through the cache: the
lists are refreshed after 7 days (a new filing must not be missed), a filing's files never go stale.

The register is best-effort and not complete: a year with no filing there is
``source_unavailable:not_indexed`` for the caller to say, never "the company does not report it".

One report per fiscal year. The API ``period_end`` is not the fiscal end (for Unilever it is a filing
date): the year is the report's own (``EsefReport.fiscal_end``). Of the consolidated reports of one
year, the highest re-submission number wins, then the latest upload (decision 0002; the register's
``error_count`` is kept on the row for information and plays no part in the choice); the others are
its twins (a language version, a second jurisdiction), compared with it figure by figure on the
standard taxonomy: they must agree, and a disagreement is listed so the figures it touches can be a
conflict. Extension concepts are never compared across twins (Inditex's English and Spanish versions
share none of their names).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any
from urllib.parse import quote

from valor.esef.report import CONSOLIDATED, EsefReport
from valor.http import CachedFetcher, FetchError, NotJson, SourceRefused
from valor.identifiers import is_lei

BASE = "https://filings.xbrl.org"
# Its own User-Agent: the SEC contact address is never sent to another host.
USER_AGENT = "valor/0.1 (personal research; ESEF reports)"
URL_FILINGS = BASE + "/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=100"
URL_SEARCH = BASE + "/api/entities?filter={filter}&page%5Bsize%5D=20"
MAX_PAGES = 20
NOT_INDEXED = "source_unavailable:not_indexed"


@dataclass(frozen=True)
class EsefEntity:
    lei: str
    name: str


@dataclass(frozen=True)
class FilingRow:
    filing_id: str  # fxo_id: "<LEI>-<period end>-ESEF-<country>-<n>"
    api_period_end: date | None  # what the API calls the period end; only to order and to find
    variant: int  # the trailing <n>: a re-submission of the same period
    country: str | None
    date_added: str
    published: str | None
    json_url: str | None
    report_url: str | None
    package_url: str | None
    error_count: int = 0

    @property
    def day(self) -> str:
        """The day the report was made public, as the register knows it: ``published`` when it says,
        else the day it was added."""
        return (self.published or self.date_added)[:10]


@dataclass
class YearChoice:
    """The report used for one fiscal year and the twins it was checked against."""

    row: FilingRow
    report: EsefReport
    twins: list[str] = field(default_factory=list)  # filing ids
    # (concept, start, end, unit) the twins report with another value: {key..., "values": {id: [..]}}
    disagreements: list[dict[str, Any]] = field(default_factory=list)
    others: list[EsefReport] = field(default_factory=list)  # the twins' own reports


class ClientError(ValueError):
    """The answer of the register cannot be read; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def absolute(path: str) -> str:
    """A file of the register as a full URL; anything that is not on filings.xbrl.org is refused."""
    if path.startswith("/"):
        return BASE + path
    if path.startswith(BASE + "/"):
        return path
    raise ClientError("esef_foreign_url", f"{path!r} is not a file of filings.xbrl.org")


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _row(item: dict[str, Any]) -> FilingRow:
    a = item["attributes"]
    fxo = a["fxo_id"]
    if not isinstance(fxo, str) or not fxo:
        raise TypeError("a filing without its fxo_id")
    tail = fxo.rsplit("-", 1)[-1]
    period = _text(a.get("period_end"))
    errors = a.get("error_count") or 0
    return FilingRow(
        filing_id=fxo, api_period_end=date.fromisoformat(period[:10]) if period else None,
        variant=int(tail) if tail.isdecimal() else 0, country=_text(a.get("country")),
        date_added=str(a["date_added"]), published=_text(a.get("published")),
        json_url=_text(a.get("json_url")), report_url=_text(a.get("report_url")),
        package_url=_text(a.get("package_url")),
        error_count=errors if isinstance(errors, int) else 0)


def _entity(item: dict[str, Any]) -> EsefEntity | None:
    a = item.get("attributes", {})
    lei = next((x for x in (a.get("identifier"), a.get("lei"), item.get("id"))
                if isinstance(x, str) and is_lei(x)), None)
    name = a.get("name")
    return EsefEntity(lei, name) if lei and isinstance(name, str) else None


class EsefClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _pages(self, url: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for number in range(MAX_PAGES):
            try:
                data = self.fetcher.get_json(url)  # a list goes stale after 7 days; non-JSON is evicted
            except SourceRefused:
                raise  # stop, never retry: the callers tell it apart from a failure
            except NotJson as exc:  # unreadable (and evicted from the cache), on any page
                raise ClientError("esef_unreadable", f"{url}: {exc}") from exc
            except FetchError as exc:
                if number == 0:
                    raise  # the caller tells a first page the register does not know (404) apart
                # a later page must never end the list quietly with the pages read so far
                raise ClientError("esef_unreadable", f"{url}: {exc}") from exc
            try:
                page = data["data"]
                if not isinstance(page, list):
                    raise TypeError("data is not a list")
            except (ValueError, KeyError, TypeError) as exc:
                raise ClientError("esef_unreadable", f"{url}: not a JSON:API list ({exc})") from exc
            items.extend(page)
            following = (data.get("links") or {}).get("next")
            if not following:
                return items
            url = absolute(following)
        raise ClientError("esef_unreadable", f"more than {MAX_PAGES} pages of filings")

    def search(self, name: str) -> list[EsefEntity]:
        """The entities whose name contains every word of ``name``, in any order and any case. One
        request, by the longest word (folded, so the same words are one cache entry), with ``%`` and
        ``_`` sent as characters, never as wildcards; the other words are checked here."""
        words = name.casefold().split()
        if not words:
            return []
        longest = max(words, key=lambda w: (len(w), w))
        pattern = longest.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        flt = json.dumps([{"name": "name", "op": "ilike", "val": f"%{pattern}%"}], separators=(",", ":"))
        found = [_entity(item) for item in self._pages(URL_SEARCH.format(filter=quote(flt)))]
        return sorted({e for e in found if e is not None and all(w in e.name.casefold() for w in words)},
                      key=lambda e: (e.name, e.lei))

    def filings(self, lei: str) -> list[FilingRow]:
        if not is_lei(lei):
            raise ClientError("usage", f"{lei!r} is not a valid LEI")
        try:
            items = self._pages(URL_FILINGS.format(lei=lei))
        except FetchError as exc:
            if "HTTP 404" in str(exc):  # the register does not know the entity: nothing indexed
                return []
            raise
        try:
            return [_row(item) for item in items]
        except (KeyError, TypeError, ValueError) as exc:
            raise ClientError("esef_unreadable", f"a filing of {lei} cannot be read ({exc})") from exc


def standard_values(report: EsefReport) -> dict[tuple[str, date | None, date, str], set]:
    out: dict[tuple[str, date | None, date, str], set] = {}
    for f in report.facts:
        if f.concept.startswith("ifrs-full:"):
            out.setdefault((f.concept, f.start, f.end, f.unit), set()).add(f.value)
    return out


def choose_reports(read: Iterable[tuple[FilingRow, EsefReport]], lei: str
                   ) -> tuple[dict[date, YearChoice], list[dict[str, str]]]:
    """(fiscal end -> the report used and its twins, the filings left out with why)."""
    ignored: list[dict[str, str]] = []
    years: dict[date, list[tuple[FilingRow, EsefReport]]] = {}
    for row, report in read:
        if report.lei != lei:
            ignored.append({"filing": row.filing_id, "why": f"other_entity:{report.lei}"})
        elif report.kind != CONSOLIDATED:
            ignored.append({"filing": row.filing_id, "why": report.kind})
        else:
            years.setdefault(report.fiscal_end, []).append((row, report))
    chosen: dict[date, YearChoice] = {}
    for end, group in sorted(years.items()):
        # date_added is compared as text: it relies on the register's ISO format (YYYY-MM-DD HH:MM:SS)
        group.sort(key=lambda pair: (pair[0].variant, pair[0].date_added, pair[0].filing_id))
        row, report = group[-1]
        choice = YearChoice(row, report)
        mine = standard_values(report)
        for twin_row, twin in group[:-1]:
            choice.twins.append(twin_row.filing_id)
            choice.others.append(twin)
            theirs = standard_values(twin)
            for key in sorted(set(mine) & set(theirs), key=str):
                if mine[key] != theirs[key]:
                    concept, start, stop, unit = key
                    choice.disagreements.append({
                        "concept": concept, "start": start.isoformat() if start else None,
                        "end": stop.isoformat(), "unit": unit,
                        "values": {row.filing_id: sorted(str(v) for v in mine[key]),
                                   twin_row.filing_id: sorted(str(v) for v in theirs[key])}})
        chosen[end] = choice
    return chosen, ignored
