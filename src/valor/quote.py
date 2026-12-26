"""Market quote (docs/decisions/0001-quote-sources.md).

The price is the CLOSE of the last COMPLETED session, with its date, from Alpha Vantage's
``TIME_SERIES_DAILY`` (free key; no ``outputsize`` is sent, the documented default is compact:
100 raw bars). ``GLOBAL_QUOTE``'s ``price`` can be intraday, so it is never used as the price; only
its ``previous close`` is, as a fallback when the free key is refused the daily series (a "premium
endpoint" answer), and the detail says so. NOT yet verified against a real free key
(docs/decisions/0001-quote-sources.md says Alpha Vantage was never probed live): that the free plan
serves ``TIME_SERIES_DAILY`` is settled by the first real ``valor quote``; if it does not, the
answer is a "premium endpoint" one and the fallback runs by itself.

The spec's rule is two independent sources that agree within 1 %. Plan 1's decision found that
the only free source whose terms allow automated personal use is Alpha Vantage (a free key, 25
requests a day), so today there is one source: its price is kept, unchecked, and no quote is
"agreed" until a second permitted source exists. Josemi accepted that on 2026-10-21 on condition
that the quote is correct: it only counts once he has read the close of the same day on an
INDEPENDENT source and typed it (``confirm_by_hand``), never by echoing Alpha Vantage's figure.
The two-source rule is implemented here for two sources (the first two that answered; a third
is ignored until Plan 5 brings a second adapter), and tested.

A price is per ordinary share in major currency units: pence become pounds, an ADS price is
divided by the number of shares per ADS. The key travels in the URL, so nothing here ever puts a
URL in an error, and every stored error is redacted once more.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx

from valor.http import silence_http_logging

TOLERANCE = Decimal("0.01")
MAX_DATE_GAP_DAYS = 3
URL_AV = "https://www.alphavantage.co/query"
PENCE = {"GBp": "GBP", "GBX": "GBP", "GBx": "GBP"}
EXCHANGE_TZ = ZoneInfo("America/New_York")
SESSION_COMPLETE_FROM = time(16, 30)  # the regular session ends at 16:00 New York time
_CURRENCY = re.compile(r"[A-Z]{3}")
_US_SYMBOL = re.compile(r"[A-Z]{1,5}")  # BRK-B / BRK.B: no documented symbol, not guessed
_PLAIN_NUMBER = re.compile(r"[+-]?\d+(\.\d+)?")  # what Alpha Vantage prints: no exponent, no "_"
_NOT_FINITE = re.compile(r"[+-]?(nan|inf|infinity)", re.IGNORECASE)
MAX_STORED_TEXT = 200
_REFUSALS = ("Information", "Note", "Error Message")  # quota and key problems come as HTTP 200
_PARSE_ERRORS = (KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError)


class QuoteError(Exception):
    """A source answer that cannot be read, or an input that is not a valid quote."""


class PremiumEndpoint(QuoteError):
    """The free key is refused this endpoint (not a rate limit): the caller may use the fallback."""


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class SourceQuote:
    source: str
    price: Decimal  # as the source prints it (it may be pence)
    currency: str | None  # None when the source does not say
    price_date: date
    detail: dict[str, Any] = field(default_factory=dict)


STATUSES = ("agreed", "manual", "disagree", "single_source", "unavailable")  # what a Decision can say


@dataclass(frozen=True)
class Decision:
    status: str  # one of STATUSES
    price: Decimal | None
    currency: str | None
    price_date: date | None
    sources: tuple[str, ...]
    reason: str | None = None
    adr_ratio: Decimal | None = None


def _document(body: bytes, who: str) -> dict[str, Any]:
    try:
        doc = json.loads(body)
    except (ValueError, RecursionError) as exc:  # RecursionError: a body nested too deep to read
        raise QuoteError(f"{who}: the answer is not JSON") from exc
    if not isinstance(doc, dict):
        raise QuoteError(f"{who}: the answer is not a JSON object")
    for name in _REFUSALS:
        if name in doc:
            text = str(doc[name])
            message = f"{who}: {name.lower()}: {text}"  # cut only after the key is redacted
            # the rate-limit text also speaks of "premium plans": only an endpoint refusal counts
            if name == "Information" and "premium endpoint" in text.lower():
                raise PremiumEndpoint(message)
            raise QuoteError(message)
    return doc


def _price(raw: Any, what: str) -> Decimal:
    """A price as the source prints it: a plain decimal string. A JSON number, a bool, a list, an
    exponent or an underscore is not read (Decimal would turn some of them into a made-up price)."""
    text = raw.strip() if isinstance(raw, str) else None
    if text is not None and _NOT_FINITE.fullmatch(text):
        raise QuoteError(f"alphavantage: the {what} is not positive")
    if text is None or not _PLAIN_NUMBER.fullmatch(text):
        raise QuoteError("alphavantage: unreadable answer (the price is not a plain decimal)")
    value = Decimal(text)
    if value <= 0:
        raise QuoteError(f"alphavantage: the {what} is not positive")
    return value


def session_is_complete(day: date, at: datetime) -> bool:
    """Whether the regular session of ``day`` (a US exchange) has ended at ``at``."""
    if at.tzinfo is None:
        raise QuoteError("the clock must carry a timezone (a naive time is not read as local time)")
    local = at.astimezone(EXCHANGE_TZ)
    if day < local.date():
        return True
    return day == local.date() and local.time() >= SESSION_COMPLETE_FROM


def _good_friday(year: int) -> date:
    """Two days before the Easter Sunday of the Gregorian calendar (the anonymous algorithm)."""
    a, (b, c) = year % 19, divmod(year, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    month, day = divmod(h + i - 7 * ((a + 11 * h + 22 * i) // 451) + 114, 31)
    return date(year, month, day + 1) - timedelta(days=2)


def _closed(day: date) -> bool:
    """A weekend, or a day that the exchanges of Europe and the United States are all closed. A holiday of
    some of them only (1 May, 26 December) is not here: a price must not pass as the latest by mistake."""
    return day.weekday() >= 5 or (day.month, day.day) in ((1, 1), (12, 25)) or day == _good_friday(day.year)


def later_sessions(after: date, today: date) -> bool:
    """Whether a day of trading has passed between that of ``after`` and ``today``, neither counted. The day
    of ``today`` is left out because nothing here knows the hours of the company's exchange, and the holidays
    of each one are not known either: enough to say that a price is no longer the latest."""
    return any(not _closed(after + timedelta(days=n)) for n in range(1, (today - after).days))


def figures_by_session(detail: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every figure of Alpha Vantage a stored quote carries, by its session: ``figures``, and the one of its
    ``sources``."""
    found = dict(detail.get("figures") or {})
    if seen := (detail.get("sources") or {}).get("alphavantage"):
        found.setdefault(seen["price_date"], seen)
    return found


def _check_symbol(returned: Any, asked: str | None) -> None:
    if asked is not None and returned is None:
        raise QuoteError("alphavantage: the answer carries no symbol to check against the one asked")
    if asked is not None and returned != asked:
        raise QuoteError(f"alphavantage: the answer is for another symbol ({returned!r}, asked {asked!r})")


def parse_alphavantage_daily(body: bytes, currency: str, at: datetime,
                             symbol: str | None = None) -> SourceQuote:
    """``TIME_SERIES_DAILY``: the close of the last COMPLETED session. Alpha Vantage updates the bar
    of the current day while the market is open, so a bar whose session has not ended at ``at`` is
    dropped (and said). The source gives no currency: the caller passes the one it assumes. With
    ``symbol``, an answer for another symbol is refused."""
    doc = _document(body, "alphavantage")
    series = doc.get("Time Series (Daily)")
    if not series:
        raise QuoteError("alphavantage: no daily series for the symbol (empty answer)")
    try:
        bars = sorted(((date.fromisoformat(day), bar["4. close"]) for day, bar in series.items()),
                      key=lambda bar: bar[0])
    except _PARSE_ERRORS as exc:
        raise QuoteError(f"alphavantage: unreadable answer ({type(exc).__name__})") from exc
    done = [bar for bar in bars if session_is_complete(bar[0], at)]
    if not done:
        raise QuoteError("alphavantage: no completed session in the series")
    when, raw_close = done[-1]
    close = _price(raw_close, "close")
    meta = doc.get("Meta Data")
    meta = meta if isinstance(meta, dict) else {}
    _check_symbol(meta.get("2. Symbol"), symbol)
    return SourceQuote("alphavantage", close, currency, when, {
        "symbol": meta.get("2. Symbol"), "currency_assumed": "US listing",
        "endpoint": "TIME_SERIES_DAILY", "price_kind": "close of the last completed session",
        "time_zone": meta.get("5. Time Zone"),
        "dropped_incomplete": bars[-1][0].isoformat() if len(done) < len(bars) else None})


def parse_alphavantage_previous_close(body: bytes, currency: str,
                                      symbol: str | None = None) -> SourceQuote:
    """``GLOBAL_QUOTE`` fallback: its ``previous close``, never its ``price`` (which can be
    intraday). The answer does not date the previous close: it is the weekday before the latest
    trading day (a holiday in between would make it earlier), and the detail says it was inferred."""
    doc = _document(body, "alphavantage")
    block = doc.get("Global Quote")
    if not block:
        raise QuoteError("alphavantage: no quote for the symbol (empty answer)")
    try:
        raw_close = block["08. previous close"]
        latest = date.fromisoformat(block["07. latest trading day"])
    except _PARSE_ERRORS as exc:
        raise QuoteError(f"alphavantage: unreadable answer ({type(exc).__name__})") from exc
    close = _price(raw_close, "previous close")
    _check_symbol(block.get("01. symbol"), symbol)
    when = latest - timedelta(days=1)
    while when.weekday() >= 5:
        when -= timedelta(days=1)
    return SourceQuote("alphavantage", close, currency, when, {
        "symbol": block.get("01. symbol"), "currency_assumed": "US listing",
        "endpoint": "GLOBAL_QUOTE", "price_kind": "previous close",
        "date_inferred": True,
        "date_inference": (f"the weekday before the latest trading day {latest.isoformat()}; "
                           "a holiday in between would make it earlier")})


def av_symbol(ticker: str) -> str | None:
    """The symbol for a plain US ticker; None where the documentation gives no mapping."""
    return ticker if _US_SYMBOL.fullmatch(ticker) else None


def to_major(q: SourceQuote) -> SourceQuote:
    """Pence to pounds; any currency code that is not three capitals is refused."""
    if q.currency is None:
        return q
    if q.currency in PENCE:
        return replace(q, price=q.price / 100, currency=PENCE[q.currency],
                       detail={**q.detail, "minor_unit": q.currency})
    if not _CURRENCY.fullmatch(q.currency):
        raise QuoteError(f"{q.source}: unrecognised currency {q.currency!r}")
    return q


def _check_ratio(adr_ratio: Decimal | None) -> None:
    if adr_ratio is not None and (not adr_ratio.is_finite() or adr_ratio <= 0):
        raise QuoteError("the number of shares per ADS must be positive")


def _compare(a: SourceQuote, b: SourceQuote) -> str:
    if a.currency and b.currency and a.currency != b.currency:
        return "currency_mismatch"
    if abs(a.price - b.price) / ((a.price + b.price) / 2) > TOLERANCE:
        return "price_mismatch"
    if abs((a.price_date - b.price_date).days) > MAX_DATE_GAP_DAYS:
        return "date_mismatch"
    return "agree"


def decide(quotes: list[SourceQuote], *, adr_ratio: Decimal | None = None) -> Decision:
    """Two sources agree: the first one's price is used. One source alone, or disagreement: no
    price (decision 0001)."""
    _check_ratio(adr_ratio)
    majors = [to_major(q) for q in quotes]
    if not majors:
        return Decision("unavailable", None, None, None, (), "no_source_answered")
    if len(majors) == 1:
        return Decision("single_source", None, None, None, (majors[0].source,),
                        f"single_source:{majors[0].source}")
    a, b = majors[0], majors[1]
    verdict = _compare(a, b)
    if verdict != "agree":
        shown = f"{verdict}:{a.source}={a.price.normalize():f},{b.source}={b.price.normalize():f}"
        return Decision("disagree", None, None, None, (a.source, b.source), shown)
    price = a.price / adr_ratio if adr_ratio else a.price
    return Decision("agreed", price, a.currency or b.currency, a.price_date,
                    (a.source, b.source), None, adr_ratio)


def manual_quote(price: Decimal, price_date: date, currency: str,
                 adr_ratio: Decimal | None = None) -> Decision:
    """A price Josemi gave: stored as his input, never mixed up with a checked one."""
    _check_ratio(adr_ratio)
    if not price.is_finite() or price <= 0:
        raise QuoteError("the price must be positive")
    major = to_major(SourceQuote("manual", price, currency, price_date))
    return Decision("manual", major.price / adr_ratio if adr_ratio else major.price,
                    major.currency, price_date, ("manual",), None, adr_ratio)


def confirm_by_hand(price: Decimal, price_date: date, currency: str, source: str | None,
                    seen: dict[str, Any] | None, adr_ratio: Decimal | None = None
                    ) -> tuple[Decision, dict[str, Any]]:
    """Josemi's own reading of the close, from a source other than Alpha Vantage (``source`` names
    it), compared with what Alpha Vantage said (``seen``: its stored ``price``, ``currency`` and
    ``price_date``). The quote is always the figure he TYPED, never Alpha Vantage's. Same day and
    same currency and within 1 %: ``manual``. Same day and currency but further apart:
    ``disagree``, no price. Anything not comparable (another day or currency, nothing stored):
    ``manual`` too, but the check says it was not compared, so the price stays his own unchecked
    reading. When the stored date was inferred (the ``GLOBAL_QUOTE`` fallback), the check says so
    and never presents it as a plain same-date comparison. The comparison is made before the ADR
    ratio is applied (both are per ADS). A malformed ``seen`` (not ``None``) raises: a corrupt
    stored row fails loudly."""
    if not source or not source.strip():
        raise QuoteError("name the independent source where you read the price (--source)")
    manual = manual_quote(price, price_date, currency, adr_ratio)
    check: dict[str, Any] = {"checked_against": None, "read_from": source.strip()}
    inferred = bool(seen and seen.get("date_inferred") is True)
    if inferred:
        check["date_inferred"] = True
    if seen is None:
        return manual, {**check, "why": "no_alphavantage_figure_stored"}
    typed = to_major(SourceQuote("manual", price, currency, price_date))
    av = to_major(SourceQuote("alphavantage", Decimal(seen["price"]), seen["currency"],
                              date.fromisoformat(seen["price_date"])))
    if av.price_date != typed.price_date or av.currency != typed.currency:
        return manual, {**check, "why": (f"not_comparable:alphavantage={av.price_date} {av.currency},"
                                         f"typed={typed.price_date} {typed.currency}")}
    gap = abs(av.price - typed.price) / ((av.price + typed.price) / 2)
    shown = f"alphavantage={av.price.normalize():f},manual={typed.price.normalize():f}"
    named = "alphavantage (date inferred: the weekday before its latest trading day)" if inferred \
        else "alphavantage"
    check = {**check, "checked_against": named, "gap": f"{gap:.6f}",
             "alphavantage_price": f"{av.price.normalize():f}",
             "typed_price": f"{typed.price.normalize():f}"}
    if gap > TOLERANCE:
        return Decision("disagree", None, None, None, ("alphavantage", "manual"),
                        f"price_mismatch:{shown}"), check
    return manual, check


def http_get(url: str) -> bytes:
    """GET with no cache: a quote must be of now, and the URL holds the key, which a cache file
    would keep. Only the kind of failure and the HTTP status are reported, never the URL."""
    silence_http_logging()  # the URL holds the key: whoever lowered the log level cannot print it
    try:
        r = httpx.get(url, timeout=30.0)
    except httpx.HTTPError as exc:
        raise QuoteError(f"network error ({type(exc).__name__})") from None
    if r.status_code != 200:
        raise QuoteError(f"HTTP {r.status_code}")
    return r.content


def _redact(text: str, key: str | None) -> str:
    return text.replace(key, "REDACTED") if key else text


def _url(function: str, symbol: str, key: str, **extra: str) -> str:
    return f"{URL_AV}?{urlencode({'function': function, 'symbol': symbol, **extra, 'apikey': key})}"


def fetch_quote(ticker: str, key: str | None, *, adr_ratio: Decimal | None = None,
                offline: bool = False, get=None, at: datetime | None = None
                ) -> tuple[Decision, dict[str, Any]]:
    """Ask Alpha Vantage for the daily series (one of the 25 requests of the day) and, only if the
    free key is refused it as a premium endpoint, for ``GLOBAL_QUOTE`` (a second one). The detail
    keeps what the source said, each error (redacted) and the notes (the fallback is one). It
    never raises for a source failure: a failed fetch is a stored null quote."""
    _check_ratio(adr_ratio)  # before any request: one of the 25 of the day
    get = get or http_get  # resolved here, so a test can replace ``http_get``
    at = at or now()
    if at.tzinfo is None:
        raise QuoteError("the clock must carry a timezone (a naive time is not read as local time)")
    errors: dict[str, str] = {}
    notes: list[str] = []
    quotes: list[SourceQuote] = []
    symbol = av_symbol(ticker)
    if offline:
        errors["alphavantage"] = "offline: no quote is fetched without the network"
    elif not key:
        errors["alphavantage"] = "no_api_key: set VALOR_ALPHAVANTAGE_KEY (a free Alpha Vantage key)"
    elif symbol is None:
        errors["alphavantage"] = (f"symbol_not_mapped:{ticker} (only plain US tickers are mapped; "
                                  "give the price with --price)")
    else:
        try:
            try:
                quote = parse_alphavantage_daily(
                    get(_url("TIME_SERIES_DAILY", symbol, key)), "USD", at, symbol)
            except PremiumEndpoint as refused:
                notes.append(_redact(str(refused), key)[:MAX_STORED_TEXT]
                             + " -> the previous close of GLOBAL_QUOTE is used instead")
                quote = parse_alphavantage_previous_close(
                    get(_url("GLOBAL_QUOTE", symbol, key)), "USD", symbol)
            to_major(quote)  # cannot fail while the currency is the constant USD; a guard for when it is not
            quotes.append(quote)
        except QuoteError as exc:
            errors["alphavantage"] = _redact(str(exc), key)[:MAX_STORED_TEXT]
    decision = decide(quotes, adr_ratio=adr_ratio)
    detail = {
        "sources": {q.source: {"price": f"{q.price.normalize():f}", "currency": q.currency,
                               "price_date": q.price_date.isoformat(), **q.detail}
                    for q in quotes},
        "errors": errors, "notes": notes, "reason": decision.reason,
    }
    return decision, detail
