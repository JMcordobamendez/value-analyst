"""GLEIF, the register of LEIs: who an LEI is, which LEI an ISIN belongs to, and which ISINs an LEI
has (shares and bonds alike: which one is the share is never guessed here).

The spec: "the GLEIF API (name/LEI <-> ISIN)". JSON:API at api.gleif.org, read through the cache (a
record is refreshed after 7 days). An ambiguous name is shown, never resolved.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from valor.http import CachedFetcher, FetchError
from valor.identifiers import is_isin, is_lei

API = "https://api.gleif.org/api/v1"
URL_BY_ISIN = API + "/lei-records?filter%5Bisin%5D={isin}"
URL_SEARCH = API + "/lei-records?filter%5Bfulltext%5D={name}&page%5Bsize%5D=20"
URL_RECORD = API + "/lei-records/{lei}"
URL_ISINS = API + "/lei-records/{lei}/isins?page%5Bsize%5D=200"
MAX_PAGES = 10


class GleifError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LeiRecord:
    lei: str
    name: str
    country: str | None  # of the legal address
    status: str | None  # ACTIVE, INACTIVE...


class Candidates(list):
    """The records of a search; ``more`` is true when GLEIF has further candidates beyond this page
    (the list is cut at the page size), so the caller can say the list is not whole."""

    more: bool = False


def _record(item: Any) -> LeiRecord:
    if not isinstance(item, dict) or not isinstance(item["attributes"], dict):
        raise TypeError("a record is not an object")
    a = item["attributes"]
    entity = a["entity"]
    if not isinstance(entity, dict) or not isinstance(entity["legalName"], dict):
        raise TypeError("the entity is not an object")
    address = entity.get("legalAddress")
    if address is not None and not isinstance(address, dict):
        raise TypeError("the legal address is not an object")
    lei = a.get("lei") or item.get("id")
    if not isinstance(lei, str) or not is_lei(lei):
        raise TypeError(f"{lei!r} is not an LEI")
    name = entity["legalName"]["name"]
    if not isinstance(name, str):
        raise TypeError("the legal name is not text")
    return LeiRecord(lei, name, (address or {}).get("country"), entity.get("status"))


class GleifClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def _read(self, url: str) -> dict[str, Any]:
        got = self.fetcher.get(url)
        try:
            data = json.loads(got.body)
            if not isinstance(data, dict) or not isinstance(data.get("data"), (list, dict)):
                raise TypeError("no data")
            links = data.get("links")
            if links is not None and (not isinstance(links, dict)
                                      or not isinstance(links.get("next"), (str, type(None)))):
                raise TypeError("the links are malformed")
            return data
        except (ValueError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{url}: not a GLEIF answer ({exc})") from exc

    def _records(self, url: str) -> Candidates:
        data = self._read(url)
        try:
            if not isinstance(data["data"], list):
                raise TypeError("data is not a list")
            found = Candidates(_record(item) for item in data["data"])
            found.more = bool((data.get("links") or {}).get("next"))
            return found
        except (KeyError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{url}: a record cannot be read ({exc})") from exc

    def by_isin(self, isin: str) -> list[LeiRecord]:
        if not is_isin(isin):
            raise GleifError("usage", f"{isin!r} is not a valid ISIN")
        return self._records(URL_BY_ISIN.format(isin=isin))

    def search(self, name: str) -> Candidates:
        if not name.strip():
            return Candidates()
        return self._records(URL_SEARCH.format(name=quote(" ".join(name.split()))))

    def record(self, lei: str) -> LeiRecord | None:
        if not is_lei(lei):
            raise GleifError("usage", f"{lei!r} is not a valid LEI")
        try:
            data = self._read(URL_RECORD.format(lei=lei))
        except FetchError as exc:
            if "HTTP 404" in str(exc):
                return None
            raise
        try:
            return _record(data["data"])
        except (KeyError, TypeError) as exc:
            raise GleifError("gleif_unreadable", f"{lei}: the record cannot be read ({exc})") from exc

    def isins(self, lei: str) -> list[str]:
        """Every ISIN GLEIF links to the LEI, sorted: shares, bonds and notes together."""
        if not is_lei(lei):
            raise GleifError("usage", f"{lei!r} is not a valid LEI")
        url, found = URL_ISINS.format(lei=lei), set()
        for _ in range(MAX_PAGES):
            data = self._read(url)
            if not isinstance(data["data"], list):
                raise GleifError("gleif_unreadable", f"{url}: data is not a list")
            for item in data["data"]:
                isin = (item.get("attributes") or {}).get("isin") if isinstance(item, dict) else None
                if isinstance(isin, str) and is_isin(isin):
                    found.add(isin)
            following = (data.get("links") or {}).get("next")
            if not following:
                return sorted(found)
            if not following.startswith(API + "/"):
                raise GleifError("gleif_unreadable", f"a next page off the GLEIF API: {following!r}")
            url = following
        raise GleifError("gleif_unreadable", f"more than {MAX_PAGES} pages of ISINs for {lei}")
