"""Spike 1: which two free sources can give a checked share price? (docs/decisions/0001)

Run it live, on two different days:

    python spikes/quotes_probe.py            # writes spikes/out/quotes-<date>.json

Keyed sources are probed only when their key is in the environment (VALOR_ALPHAVANTAGE_KEY,
VALOR_TWELVEDATA_KEY); the demo keys these services publish work for a handful of symbols and
prove nothing about real use.
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

import httpx

TOLERANCE = Decimal("0.01")
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64)"
# one liquid name per market the engine will meet; the UK one is quoted in pence
PROBES = {
    "US": [("AAPL", "AAPL"), ("KO", "KO")],
    "ES": [("ITX", "ITX.MC")],
    "DE": [("SAP", "SAP.DE")],
    "NL": [("ASML", "ASML.AS")],
    "FR": [("MC", "MC.PA")],
    "UK": [("ULVR", "ULVR.L")],
}


# Yahoo suffix -> (Alpha Vantage suffix or None, ISO 10383 MIC for Twelve Data). Alpha Vantage's
# documentation lists .LON and .DEX (and Canada, India, China...) but no suffix for Madrid, Paris or
# Amsterdam: None means "no documented mapping", and the probe does not guess one.
SUFFIXES = {
    ".L": (".LON", "XLON"),
    ".DE": (".DEX", "XETR"),
    ".MC": (None, "XMAD"),
    ".PA": (None, "XPAR"),
    ".AS": (None, "XAMS"),
}


class QuotaError(Exception):
    """The source answered 200 but with a quota/limit message instead of a quote."""


def _split(yahoo_symbol: str) -> tuple[str, str]:
    base, dot, suffix = yahoo_symbol.rpartition(".")
    return (base, "." + suffix) if dot else (yahoo_symbol, "")


def alphavantage_symbol(yahoo_symbol: str) -> str | None:
    base, suffix = _split(yahoo_symbol)
    if not suffix:
        return base
    av = SUFFIXES.get(suffix, (None, None))[0]
    return base + av if av else None


def twelvedata_params(yahoo_symbol: str) -> dict[str, str] | None:
    base, suffix = _split(yahoo_symbol)
    if not suffix:
        return {"symbol": base}
    mic = SUFFIXES.get(suffix, (None, None))[1]
    return {"symbol": base, "mic_code": mic} if mic else None


def _redact(text: str) -> str:
    """Never let a credential reach the evidence files."""
    return re.sub(r"(?i)\b(apikey|api_key|token|key)=[^&\s'\")]+", r"\1=REDACTED", text)


@dataclass(frozen=True)
class Quote:
    source: str
    price: Decimal
    currency: str | None  # None when the source does not say
    as_of: str | None  # ISO timestamp or date; None when the source does not say


def to_major(q: Quote) -> Quote:
    """Pence to pounds: GBp / GBX / GBx are 1/100 of GBP."""
    if q.currency in ("GBp", "GBX", "GBx"):
        return Quote(q.source, q.price / 100, "GBP", q.as_of)
    return q


def parse_yahoo(body: bytes) -> Quote:
    meta = json.loads(body)["chart"]["result"][0]["meta"]
    as_of = datetime.fromtimestamp(meta["regularMarketTime"], UTC).isoformat()
    return Quote("yahoo", Decimal(str(meta["regularMarketPrice"])), meta.get("currency"), as_of)


def parse_nasdaq(body: bytes) -> Quote:
    """Last regular-session price. Outside market hours ``primaryData`` is the pre/after-hours
    trade, which is not comparable with another source's close, so ``secondaryData`` is used."""
    data = json.loads(body)["data"]
    block = data["primaryData"]
    if data.get("marketStatus") != "Market Open" and (data.get("secondaryData") or {}).get(
            "lastSalePrice"):
        block = data["secondaryData"]
    price = Decimal(block["lastSalePrice"].replace("$", "").replace(",", ""))
    # the API does not state a currency (null): US listings only, so USD is an assumption
    return Quote("nasdaq", price, block.get("currency") or None, block.get("lastTradeTimestamp"))


def parse_alphavantage(body: bytes) -> Quote:
    doc = json.loads(body)
    for field in ("Information", "Note"):  # quota / demo-key messages come as HTTP 200
        if field in doc:
            raise QuotaError(str(doc[field]))
    q = doc["Global Quote"]
    return Quote("alphavantage", Decimal(q["05. price"]), None, q["07. latest trading day"])


def parse_twelvedata(body: bytes) -> Quote:
    return Quote("twelvedata", Decimal(json.loads(body)["price"]), None, None)


def agree(a: Quote, b: Quote, tolerance: Decimal = TOLERANCE) -> bool:
    """Same currency after the pence fix, prices within ``tolerance`` of each other."""
    a, b = to_major(a), to_major(b)
    if a.currency and b.currency and a.currency != b.currency:
        return False
    mid = (a.price + b.price) / 2
    return mid > 0 and abs(a.price - b.price) / mid <= tolerance


def decide(quotes: list[Quote]) -> dict[str, object]:
    """The rule the engine will apply: two agreeing sources give a price, anything else gives none.

    A third source that disagrees with the agreeing pair does not veto it (the spec asks for two
    independent sources to agree) but is listed as ``dissent``, so the Ficha can say so.
    """
    if len(quotes) < 2:
        return {"status": "single_source", "price": None, "sources": [q.source for q in quotes]}
    for i, a in enumerate(quotes):
        for b in quotes[i + 1:]:
            if agree(a, b):
                return {"status": "agreed", "price": str(to_major(a).price),
                        "sources": [a.source, b.source],
                        "dissent": [q.source for q in quotes if q is not a and q is not b
                                    and not (agree(a, q) and agree(b, q))]}
    return {"status": "disagree", "price": None, "sources": [q.source for q in quotes]}


def _get(url: str) -> bytes:
    r = httpx.get(url, headers={"User-Agent": BROWSER_UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    return r.content


def collect(ticker: str, yahoo_symbol: str, market: str) -> dict[str, object]:
    sources: dict[str, object] = {}

    def attempt(name, url, parser):
        try:
            q = parser(_get(url))
            sources[name] = {"price": str(q.price), "currency": q.currency, "as_of": q.as_of}
            return q
        except QuotaError as exc:
            sources[name] = {"quota": _redact(str(exc))}
            return None
        except httpx.HTTPStatusError as exc:  # its message holds the URL, so the key
            sources[name] = {"error": f"HTTPStatusError: HTTP {exc.response.status_code}"}
            return None
        except Exception as exc:  # a probe records every failure, it never hides one
            sources[name] = {"error": f"{type(exc).__name__}: {_redact(str(exc))}"}
            return None

    quotes = [attempt("yahoo", "https://query1.finance.yahoo.com/v8/finance/chart/"
                      f"{yahoo_symbol}?range=5d&interval=1d", parse_yahoo)]
    if market == "US":
        quotes.append(attempt("nasdaq", f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks",
                              parse_nasdaq))
    if key := os.environ.get("VALOR_ALPHAVANTAGE_KEY"):
        if av := alphavantage_symbol(yahoo_symbol):
            quotes.append(attempt("alphavantage", "https://www.alphavantage.co/query?"
                                  + urlencode({"function": "GLOBAL_QUOTE", "symbol": av, "apikey": key}),
                                  parse_alphavantage))
        else:
            sources["alphavantage"] = {"error": "no documented symbol mapping for this market"}
    if key := os.environ.get("VALOR_TWELVEDATA_KEY"):
        if td := twelvedata_params(yahoo_symbol):
            quotes.append(attempt("twelvedata", "https://api.twelvedata.com/price?"
                                  + urlencode({**td, "apikey": key}), parse_twelvedata))
        else:
            sources["twelvedata"] = {"error": "no documented symbol mapping for this market"}
    usable = [q for q in quotes if q is not None]
    return {"market": market, "ticker": ticker, "sources": sources, "decision": decide(usable)}


def main() -> int:
    out = [collect(t, y, m) for m, rows in PROBES.items() for t, y in rows]
    path = Path("spikes/out") / f"quotes-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    for row in out:
        print(row["market"], row["ticker"], row["decision"]["status"], list(row["sources"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
