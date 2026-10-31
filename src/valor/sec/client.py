"""SEC EDGAR access: ticker index, submissions and company facts, all through the cache."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypeVar

from valor.http import CachedFetcher, Fetched, FetchError, SourceRefused, cache_key
from valor.sec.facts import RawFact, parse_companyfacts
from valor.tickers import ticker_key

T = TypeVar("T")

URL_TICKERS = "https://www.sec.gov/files/company_tickers.json"
URL_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
URL_SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
URL_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
URL_DOCUMENT = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_nodash}/{document}"

ANNUAL_FORMS = ("10-K", "10-K405", "10-KT", "20-F", "40-F")
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


class UnsupportedQuery(ValueError):
    """The query kind is not resolvable by the SEC adapter."""


def refuse_isin_shape(query: str) -> None:
    """A code of the shape of an ISIN that the callers found no valid ISIN: no ticker or name."""
    q = query.strip()
    if _ISIN.match(q.upper()):
        raise UnsupportedQuery(f"{q} is not a valid ISIN (bad check digit): check it, or use a ticker "
                               "or a name")


def pad_cik(cik: int | str) -> str:
    return f"{int(cik):010d}"


def is_financial_sic(sic: str | int | None) -> bool:
    """Banks, brokers, asset managers, insurers, REITs and other investment vehicles.

    The whole 6000-6799 block is out of scope in phase 1; 65xx real-estate operators are
    included on purpose until phase 3 decides about them.
    """
    if sic in (None, ""):
        return False
    return 6000 <= int(sic) <= 6799


@dataclass(frozen=True)
class CompanyMatch:
    cik: str  # 10 digits
    name: str
    tickers: tuple[str, ...]


@dataclass(frozen=True)
class Filing:
    accession: str
    form: str
    filed: date
    report_date: date | None
    primary_document: str

    @property
    def is_annual(self) -> bool:
        return self.form in ANNUAL_FORMS  # amendments (10-K/A) are not annual reports


@dataclass(frozen=True)
class Submissions:
    cik: str
    name: str
    tickers: tuple[str, ...]
    sic: str | None
    sic_description: str | None
    filings: tuple[Filing, ...]
    fetched_on: date
    # Archive pages (older filings) that could not be read: said in the run, never silent.
    unavailable: tuple[str, ...] = ()

    def annual_filings(self) -> list[Filing]:
        return sorted((f for f in self.filings if f.is_annual), key=lambda f: f.filed)


def document_url(cik: str, filing: Filing) -> str:
    return URL_DOCUMENT.format(
        cik_int=int(cik),
        accession_nodash=filing.accession.replace("-", ""),
        document=filing.primary_document,
    )


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _filings(block: dict[str, list[Any]]) -> list[Filing]:
    for column in ("form", "filingDate", "reportDate", "primaryDocument"):
        if len(block[column]) != len(block["accessionNumber"]):
            raise ValueError(f"column {column} and accessionNumber differ in length")
    out = []
    for column in ("accessionNumber", "form", "primaryDocument"):
        if not all(isinstance(v, str) for v in block[column]):
            raise TypeError(f"column {column} holds a value that is not text")
    for i, accession in enumerate(block["accessionNumber"]):
        out.append(Filing(
            accession=accession, form=block["form"][i], filed=date.fromisoformat(block["filingDate"][i]),
            report_date=_date(block["reportDate"][i] or None),
            primary_document=block["primaryDocument"][i],
        ))
    return out


class SecClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _load(self, url: str, parse: Callable[[bytes], T]) -> tuple[T, Fetched]:
        """Fetch through the cache and parse. A truncated or oddly shaped body is a FetchError
        that names the cache entry, never a traceback."""
        got = self.fetcher.get(url)
        try:
            return parse(got.body), got
        except (ValueError, KeyError, IndexError, TypeError, AttributeError,
                ArithmeticError) as exc:
            entry = self.fetcher.cache_dir / f"{cache_key(url)}.body"
            what = f"{url}: the response is unusable ({type(exc).__name__}: {exc}); cache entry "
            if self.fetcher.offline:  # nothing is deleted here: this is only the advice
                raise FetchError(f"{what}{entry} (fetched {got.fetched_on}) is a frozen entry "
                                 "and is unusable") from exc
            raise FetchError(f"{what}{entry} (fetched {got.fetched_on}): delete it and retry"
                             ) from exc

    def candidates(self, query: str) -> list[CompanyMatch]:
        """Resolve a ticker, a CIK or a name. More than one result means ambiguity: never pick."""
        q = query.strip()
        refuse_isin_shape(q)
        by_cik, _ = self._load(URL_TICKERS, _index_tickers)
        chosen: list[str] = []
        if q.isdecimal() and q.isascii():
            chosen = [c for c in by_cik if int(c) == int(q)]
        if not chosen:
            wanted = ticker_key(q)
            chosen = [c for c, e in by_cik.items()
                      if wanted in (ticker_key(t) for t in e["tickers"])]
        if not chosen:
            words = q.casefold().split()
            chosen = [c for c, e in by_cik.items()
                      if words and all(w in e["name"].casefold() for w in words)]
        return [CompanyMatch(c, by_cik[c]["name"], tuple(by_cik[c]["tickers"]))
                for c in sorted(chosen, key=lambda c: (len(by_cik[c]["name"]), c))]

    def submissions(self, cik: str) -> Submissions:
        cik = pad_cik(cik)
        (head, filings, pages), first = self._load(URL_SUBMISSIONS.format(cik=cik),
                                                   _parse_submissions)
        unavailable = []
        for i, extra in enumerate(pages):
            url = URL_SUBMISSIONS_PAGE.format(name=extra)
            try:
                page, _ = self._load(url, _parse_page)
            except SourceRefused as exc:  # the source said stop: do not request the rest
                unavailable.append(f"source_unavailable:{exc}")
                unavailable.extend(
                    f"source_unavailable:{URL_SUBMISSIONS_PAGE.format(name=rest)}: "
                    "not requested after the source refused an earlier page"
                    for rest in pages[i + 1:])
                break
            except FetchError as exc:  # older filings are missing; the recent ones still count
                unavailable.append(f"source_unavailable:{exc}")
                continue
            filings.extend(page)
        return Submissions(
            cik=cik, name=head["name"], tickers=head["tickers"], sic=head["sic"],
            sic_description=head["sic_description"],
            filings=tuple(filings), fetched_on=first.fetched_on, unavailable=tuple(unavailable),
        )

    def companyfacts(self, cik: str) -> tuple[str, list[RawFact], date]:
        """(entity name, raw facts, date fetched)."""
        (name, facts), got = self._load(URL_FACTS.format(cik=pad_cik(cik)), parse_companyfacts)
        return name, facts, got.fetched_on


def _index_tickers(body: bytes) -> dict[str, dict[str, Any]]:
    by_cik: dict[str, dict[str, Any]] = {}
    for row in json.loads(body).values():
        if not isinstance(row["ticker"], str) or not isinstance(row["title"], str):
            raise TypeError("a ticker or a company title is not text")
        entry = by_cik.setdefault(pad_cik(row["cik_str"]), {"name": row["title"], "tickers": []})
        entry["tickers"].append(row["ticker"])
    return by_cik


def _parse_submissions(body: bytes) -> tuple[dict[str, Any], list[Filing], list[str]]:
    """Validate the whole payload here: (header fields, recent filings, archive page names)."""
    data = json.loads(body)
    if not isinstance(data, dict):
        raise TypeError(f"expected a JSON object, got {type(data).__name__}")
    name = data["name"]
    tickers = data.get("tickers", [])
    files = data["filings"].get("files", [])
    if not isinstance(name, str):
        raise TypeError("the registrant name is not text")
    if not isinstance(tickers, list) or not all(isinstance(t, str) for t in tickers):
        raise TypeError("the tickers are not a list of text")
    if not isinstance(files, list):
        raise TypeError("the archive page list is not a list")
    pages = [f["name"] for f in files]
    if not all(isinstance(n, str) for n in pages):
        raise TypeError("an archive page name is not text")
    sic = data.get("sic") or None
    if sic is not None and not (isinstance(sic, str) and sic.isascii() and sic.isdecimal()):
        raise TypeError(f"the SIC code {sic!r} is not a numeric string")
    head = {"name": name, "tickers": tuple(tickers), "sic": sic,
            "sic_description": data.get("sicDescription") or None}
    return head, _filings(data["filings"]["recent"]), pages


def _parse_page(body: bytes) -> list[Filing]:
    return _filings(json.loads(body))
