"""ECB reference rates: the annual average for flows, the closing rate for balances, and the
rate of the quote's date for the share price. A rate is units of the currency per 1 EUR, so
converting to euros divides.

The series are fetched by ``valor fx`` and stored; everything here reads stored rows, so a
read command never touches the network.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from valor.http import CachedFetcher, EmptyBody, FetchError, SourceRefused
from valor.store import Store

URL_ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D.{currency}.EUR.SP00.A"
           "?startPeriod={start}&format=csvdata&detail=dataonly")
USER_AGENT = "valor/0.1 (personal research tool)"
STALE_DAYS = 7  # a closing rate older than this is not the rate of that date
HISTORY_DAYS = 11 * 365 + 3  # eleven years of history by default (the three days cover leap years)
CURRENCY_CODE = re.compile(r"[A-Z]{3}")  # it goes into the URL: never anything else
# What the ECB prints: ASCII digits and one point, a bounded length; no sign, exponent or "_".
_PLAIN_RATE = re.compile(r"[0-9]{1,12}(\.[0-9]{1,12})?")
EDGE_DAYS = 7  # an average needs rows within a week of both ends of the period...
MAX_GAP_DAYS = 10  # ...and no hole longer than this between two of them (a holiday week fits)


class FxError(Exception):
    """A series that cannot be fetched or read: the currency is not convertible, or the source failed."""


class FxRefused(FxError):
    """The source refused the request (HTTP 403 or 429): the caller must stop asking, not retry."""


@dataclass(frozen=True)
class FxStored:
    """What one fetch left in the store: the rows it read, and the stored rates it changed."""
    rows: int
    revised: list[tuple[date, Decimal, Decimal]]  # (date, old, new)


@dataclass(frozen=True)
class Rate:
    value: Decimal | None  # units of currency per 1 EUR
    reason: str | None = None  # why there is no value
    basis: str = ""  # what the value is, for the footnote: "closing 2026-10-16"


def parse_ecb(body: bytes) -> list[tuple[date, Decimal]]:
    """(date, rate) ascending, from the SDMX CSV; observations without a value are skipped."""
    try:
        reader = csv.DictReader(io.StringIO(body.decode("utf-8")))
        rows = []
        for r in reader:
            if not r.get("OBS_VALUE"):
                continue
            if not _PLAIN_RATE.fullmatch(r["OBS_VALUE"]):
                raise ValueError(f"{r['OBS_VALUE'][:20]!r} is not a plain decimal")
            rate = Decimal(r["OBS_VALUE"])
            if rate <= 0:
                raise ValueError("a rate that is not a positive number")
            rows.append((date.fromisoformat(r["TIME_PERIOD"]), rate))
    except (KeyError, TypeError, ValueError, ArithmeticError, UnicodeDecodeError,
            csv.Error) as exc:
        raise FxError(f"unreadable ECB answer ({type(exc).__name__}: {exc})") from exc
    if not rows:
        raise FxError("the ECB answer holds no rates")
    days = [d for d, _ in rows]
    if len(set(days)) != len(days):
        raise FxError("unreadable ECB answer (the same date appears twice)")
    return sorted(rows)


def default_start(today: date) -> date:
    """The first day fetched when ``--from`` is not given (no ``replace(year=...)``: it fails on 29 Feb)."""
    return today - timedelta(days=HISTORY_DAYS)


def fetch_fx(fetcher: CachedFetcher, store: Store, currency: str, start: date,
             fetched_on: str) -> FxStored:
    """Fetch and store the daily series of one currency since ``start``; the euro has none.

    ``fetched_on`` is the day valor read the data (the caller's clock), not the day the ECB
    published it: a cache entry replayed offline is stamped with the day of the replay. It stamps
    only the rows stored or changed by this fetch; a row that came back unchanged keeps its old
    stamp. An answer with no rows at all in the window (a weekend, before the 14:15 CET
    publication) is not an error here (``valor fx`` judges the window): nothing new, nothing
    stored. A stored rate that the source now gives differently is
    overwritten and returned in ``revised``."""
    if not CURRENCY_CODE.fullmatch(currency):
        raise FxError(f"not_convertible:{currency!r} (not a three-letter currency code)")
    if currency == "EUR":
        return FxStored(0, [])
    url = URL_ECB.format(currency=currency, start=start.isoformat())
    try:
        body = fetcher.get(url, max_age_days=0).body
    except SourceRefused as exc:
        raise FxRefused(f"source_refused:{exc}") from exc
    except EmptyBody:
        return FxStored(0, [])  # HTTP 200, 0 bytes: the window had no publications
    except FetchError as exc:
        if "HTTP 404" in str(exc):
            raise FxError(f"not_convertible:{currency} (the ECB does not publish it)") from exc
        raise FxError(f"source_unavailable:{exc}") from exc
    try:
        rows = parse_ecb(body)
    except FxError:
        if not fetcher.offline:  # a bad body must not be served as fresh for the rest of the day
            for path in fetcher._paths(url):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass  # the next run asks again anyway once the day changes
        raise
    return FxStored(len(rows), store.replace_fx(currency, rows, fetched_on))


class FxBook:
    """The stored series of the currencies a report needs."""

    def __init__(self, rates: dict[str, list[tuple[date, Decimal]]]):
        self._rates = {c: sorted(rows) for c, rows in rates.items()}  # closing() reads the last row

    @classmethod
    def load(cls, store: Store, currencies: list[str]) -> FxBook:
        return cls({c: store.fx_rates(c) for c in set(currencies) if c != "EUR"})

    def closing(self, currency: str, on: date) -> Rate:
        """The last rate published on or before ``on``, if it is at most a week old."""
        if currency == "EUR":
            return Rate(Decimal(1), None, "EUR")
        rows = self._rates.get(currency, [])
        before = [(d, r) for d, r in rows if d <= on]
        if not before:
            return Rate(None, f"fx_unavailable:{currency}@{on.isoformat()}")
        day, rate = before[-1]
        if (on - day).days > STALE_DAYS:
            return Rate(None, f"fx_stale:{currency}@{on.isoformat()}")
        return Rate(rate, None, f"closing {day.isoformat()}")

    def average(self, currency: str, start: date, end: date) -> Rate:
        """The mean of the rates published in the period, only if the series covers it."""
        if currency == "EUR":
            return Rate(Decimal(1), None, "EUR")
        span = f"{currency}@{start.isoformat()}..{end.isoformat()}"
        rows = [(d, r) for d, r in self._rates.get(currency, []) if start <= d <= end]
        if not rows:
            return Rate(None, f"fx_unavailable:{span}")
        days = [d for d, _ in rows]
        if (days[0] - start > timedelta(days=EDGE_DAYS)
                or end - days[-1] > timedelta(days=EDGE_DAYS)
                or any((b - a).days > MAX_GAP_DAYS for a, b in zip(days, days[1:], strict=False))):
            return Rate(None, f"fx_coverage:{span}")
        mean = sum((r for _, r in rows), Decimal(0)) / len(rows)
        return Rate(mean, None, f"average {start.isoformat()}..{end.isoformat()}")


def convert(amount: Decimal, source: Rate, target: Rate) -> Decimal | None:
    """``amount`` of the source currency in the target currency, through the euro."""
    if source.value is None or target.value is None:
        return None
    return amount / source.value * target.value
