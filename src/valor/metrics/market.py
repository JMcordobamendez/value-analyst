"""The price, the share count and what depends on them: market cap, EV, yields, current ratios.

Everything built from the stored quote carries the market flag (mark Q). A figure that cannot be
computed says why: no stored quote, two sources that disagreed, a share count that is not known,
or a share count that jumped (a split) and so makes the filing's per-share figures incomparable with
today's price.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Any

from valor.calc import MARKET, Grid, NotMeaningful, Val, calc, div, missing
from valor.fx import FxBook, convert
from valor.metrics.blocks import financial_debt, leases, liquid, own_cash
from valor.model import INSUFFICIENT_HISTORY, Flag, Status
from valor.quote import figures_by_session, later_sessions
from valor.store import Company, QuoteRow

STALE_SHARE_DAYS = 183  # six months
MONTH_DAYS = Decimal("30.4375")


@dataclass(frozen=True)
class Market:
    price: Val  # per ordinary share, in the reporting currency
    shares: Val
    cap: Val
    guard: str | None  # why a per-share figure must not be set against the price
    price_date: date | None
    guard_lifted: bool = False  # an official share count did what the cover check does for an SEC filer


def shown_reason(status: str, reason: str | None) -> str | None:
    """The reason of a stored quote as the output may print it. A disputed quote's reason carries
    both closes (``price_mismatch:alphavantage=..,manual=..``); only its code is shown."""
    if status == "disagree" and reason:
        return reason.split(":", 1)[0]
    return reason


def _price(company: Company, quote: QuoteRow | None, fx: FxBook) -> Val:
    if quote is None:
        return missing("price", "quote_not_stored")
    if quote.price is None:
        why = shown_reason(quote.status, quote.detail.get("reason"))
        return missing("price", f"quote_{quote.status}" + (f":{why}" if why else ""))
    if company.currency is None:
        return missing("price", "reporting_currency_unknown")
    if quote.currency is None:
        return missing("price", "quote_currency_missing")
    if quote.price_date is None:
        return missing("price", "quote_date_missing")
    when, price, notes = date.fromisoformat(quote.price_date), quote.price, []
    if quote.currency != company.currency:
        source, target = fx.closing(quote.currency, when), fx.closing(company.currency, when)
        converted = convert(price, source, target)
        if converted is None:
            return missing("price", source.reason or target.reason or "fx_unavailable")
        price = converted
        notes.append(f"converted_{quote.currency}_to_{company.currency}:"
                     f"{source.basis}|{target.basis}")
    detail = {"price_date": quote.price_date, "currency": company.currency,
              "quote_status": quote.status}
    if quote.status == "manual":
        notes.append("price_given_by_hand")
        check = quote.detail.get("confirmation") or {}
        if check.get("read_from"):
            detail["read_from"] = check["read_from"]
        if check.get("checked_against"):  # read elsewhere and compared with the stored figure
            notes.append("price_checked")
            detail["checked_against"] = check["checked_against"]
            if check.get("date_inferred"):  # the compared day was inferred, not dated by the source
                notes.append("price_check_date_inferred")
                detail["date_inferred"] = True
        else:
            notes.append("price_not_checked")
            if check.get("why"):
                detail["why"] = check["why"]
    return Val("price", price, Status.OFFICIAL, flags=frozenset({MARKET}), notes=tuple(notes),
               inputs=("quote_price",), detail=detail)


def _stale(official: dict[str, Any], reference: date) -> bool:
    """More than six months from the date of the count to the reference date: one rule for the estimate
    mark and for lifting the guard, so the two cannot part."""
    return (reference - date.fromisoformat(official["as_of"])).days > STALE_SHARE_DAYS


def _official(company: Company, reference: date) -> Val:
    official = (company.detail or {}).get("official_count")
    if official is None:
        return missing("shares", "cover_share_count_not_available")
    if official.get("status") != "ok":
        return missing("shares", f"official_count_{official.get('status')}")
    stale = _stale(official, reference)
    flags = {Flag.JUDGEMENT, *((Flag.ESTIMATE,) if stale else ())}
    return Val("shares", Decimal(official["shares"]), Status.PDF_CHECKED_PARTIAL, flags=frozenset(flags),
               notes=("official_share_count", *(("stale_share_count",) if stale else ())),
               inputs=("official_shares",),
               detail={k: official[k] for k in ("as_of", "source", "pdf_sha256", "pdf_page",
                                                "treasury_page", "share_count_id") if k in official})


def _shares(company: Company, reference: date) -> Val:
    cover = (company.detail or {}).get("cover_count") or {"status": "not_available"}
    if cover.get("status") == "unresolved_classes":
        return missing("shares", "unresolved_share_classes")
    if cover.get("status") != "ok":
        return _official(company, reference)  # an ESEF or PDF company
    detail = {k: cover[k] for k in ("as_of", "filed", "accession", "form") if k in cover}
    stale = (reference - date.fromisoformat(cover["as_of"])).days > STALE_SHARE_DAYS
    return Val("shares", Decimal(cover["shares"]), Status.OFFICIAL,
               flags=frozenset({Flag.ESTIMATE}) if stale else frozenset(),
               notes=("stale_share_count",) if stale else (), inputs=("cover_shares",),
               detail=detail)


def official_count_lifts_guard(company: Company, reference: date | None) -> bool:
    """A fresh official count, cross-checked with the per-share basis of the latest report, does what the
    cover check does for an SEC filer up to its date (decision 10 of Plan 7), but only where it is the
    count that gives the shares: a cover count in ``ok`` rules (decision 1), and with unresolved share
    classes the guard also protects against mixing the classes. A jump is never lifted."""
    detail = company.detail or {}
    cover = detail.get("cover_count") or {"status": "not_available"}
    if cover.get("status") in ("ok", "unresolved_classes"):
        return False
    official = detail.get("official_count") or {}
    return (detail.get("share_count_check") in (None, "not_available") and official.get("status") == "ok"
            and reference is not None and not _stale(official, reference))


def per_share_guard(company: Company, reference: date | None = None) -> str | None:
    """Why the per-share figures of the filings must not be mixed with the price, or None. The only
    defence is Plan 1's share-count check (a jump of 1.4 or more between the latest cover and the
    last annual report): a split after the latest filed document, or a ratio under 1.4, is not seen.
    A fresh official share count stands in for the check of a company without a cover count."""
    check = (company.detail or {}).get("share_count_check")
    if check == "ok" or official_count_lifts_guard(company, reference):
        return None
    return f"share_count_check:{check or 'not_recorded'}"


def judged_by_official_count(val: Val, m: Market) -> Val:
    """A per-share figure set against the price because an official count lifted the guard: J, and why."""
    if not m.guard_lifted or val.value is None:
        return val
    return replace(val, flags=val.flags | {Flag.JUDGEMENT},
                   notes=(*val.notes, "split_check_by_official_count"))


def _lagged(val: Val, lag: dict[str, str]) -> Val:
    """The data of the latest filing are not in the facts yet: say so on the figure."""
    if val.value is None:
        return val
    return replace(val, notes=(*val.notes, f"xbrl_lag:{lag['form']}:{lag['filed']}"),
                   detail={**val.detail, "xbrl_lag": lag})


def _aged(price: Val, quote: QuoteRow | None, today: date) -> Val:
    """The price with its age in days and whether there are sessions after it: by the calendar, or because
    the source has already given a later one."""
    if price.value is None:
        return price
    when = date.fromisoformat(quote.price_date)
    later = later_sessions(when, today) or any(
        day > quote.price_date for day in figures_by_session(quote.detail))
    return replace(price, detail={**price.detail, "days_old": (today - when).days, "later_sessions": later})


def build_market(company: Company, quote: QuoteRow | None, fx: FxBook, today: date) -> Market:
    price = _aged(_price(company, quote, fx), quote, today)
    when = date.fromisoformat(quote.price_date) if quote and quote.price_date else None
    shares = _shares(company, when or today)
    lag = (company.detail or {}).get("xbrl_lag")
    if lag:
        price, shares = _lagged(price, lag), _lagged(shares, lag)
    cap = calc("market_cap", lambda p, s: p * s, price, shares,
               detail={"xbrl_lag": lag} if lag else None)
    reference = when or today
    return Market(price, shares, cap, per_share_guard(company, reference), when,
                  guard_lifted=official_count_lifts_guard(company, reference))


def _dated(ev: Val, g: Grid, y: int, m: Market) -> Val:
    end = g.period_end(y)
    detail: dict[str, Any] = {"balance_sheet_date": end}
    notes = ev.notes
    if end and m.price_date:
        months = (m.price_date - date.fromisoformat(end)).days / MONTH_DAYS
        detail["lag_months"] = format(months.quantize(Decimal("0.1")), "f")
        if months < 0:  # a price older than the balance sheet: the EV mixes two moments backwards
            notes = (*notes, "price_before_balance")
    if "xbrl_lag" in m.cap.detail:
        detail["xbrl_lag"] = m.cap.detail["xbrl_lag"]
    return replace(ev, detail=detail, notes=notes)


def adjusted_ev(g: Grid, y: int, m: Market) -> Val:
    """Market cap + financial debt + minorities + temporary equity - cash - liquid investments."""
    ev = calc(f"adjusted_ev@{y}", lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              liquid(g, y))
    return _dated(ev, g, y, m)


def ev_with_leases(g: Grid, y: int, m: Market) -> Val:
    """Judged (J) when the filer gives neither lease line: it would be the headline in disguise."""
    ev = calc(f"ev_with_leases@{y}", lambda base, lease: base + lease, adjusted_ev(g, y, m),
              leases(g, y))
    return _dated(ev, g, y, m)


def ev_pension_associates(g: Grid, y: int, m: Market) -> Val:
    ev = calc(f"ev_pension_associates@{y}", lambda base, pension, assoc: base + pension - assoc,
              adjusted_ev(g, y, m), g.opt("pension_deficit", y), g.opt("associates_investments", y))
    return _dated(ev, g, y, m)


def conservative_ev(g: Grid, y: int, m: Market) -> Val:
    """Every liability counts as debt, except the obligations for client funds (the funds that
    back them are not credited either); minorities and temporary equity are added."""
    ev = calc(f"conservative_ev@{y}",
              lambda cap, liabilities, clients, mi, temp, cash: (
                  cap + liabilities - clients + mi + temp - cash),
              m.cap, g.v("total_liabilities", y), g.opt("client_funds_obligations", y),
              g.opt("minorities_bs", y), g.opt("temporary_equity", y), liquid(g, y))
    return _dated(ev, g, y, m)


def adjusted_ev_own_cash(g: Grid, y: int, m: Market, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The adjusted EV with the company's own cash as the only cash taken off (the second basis of a company
    with client funds): market cap + financial debt + minorities + temporary equity - own cash."""
    ev = calc(f"adjusted_ev_own_cash@{y}", lambda cap, debt, mi, temp, cash: cap + debt + mi + temp - cash,
              m.cap, financial_debt(g, y), g.opt("minorities_bs", y), g.opt("temporary_equity", y),
              own_cash(entries, y))
    return _dated(ev, g, y, m)


def conservative_ev_own_cash(g: Grid, y: int, m: Market, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The conservative EV (every liability but the client obligations counts as debt) with the company's own
    cash as the only cash taken off."""
    ev = calc(f"conservative_ev_own_cash@{y}",
              lambda cap, liabilities, clients, mi, temp, cash: (
                  cap + liabilities - clients + mi + temp - cash),
              m.cap, g.v("total_liabilities", y), g.opt("client_funds_obligations", y),
              g.opt("minorities_bs", y), g.opt("temporary_equity", y), own_cash(entries, y))
    return _dated(ev, g, y, m)


def fcf_yield(name: str, normalised: Val, ev: Val) -> Val:
    out = calc(name, lambda flow, value: div(flow, value, ev.name.split("@")[0]), normalised, ev)
    if out.value is None:  # a null used no year, whatever the flow's window was
        return replace(out, detail={"years_used": []})
    return replace(out, detail={**normalised.detail, **ev.detail})


RANGE_YEARS = 5  # the stored fiscal years the range of a yield looks at, unless a window was judged
RANGE_MIN = 3  # the years with a figure a range needs


def year_yield(name: str, flow: Val, year: int, ev: Val) -> Val:
    """The yield of the flow of fiscal year ``year`` over today's EV; the cell says which year it is."""
    out = fcf_yield(name, flow, ev)
    if out.value is None:
        return out
    return replace(out, detail={**out.detail, "fiscal_year": year, "years_used": [year]})


def yield_range(low: str, high: str, flows: Mapping[int, Val], ev: Val, *, size: int = RANGE_YEARS,
                judged: bool = False) -> tuple[Val, Val]:
    """The lowest and the highest yield of the last ``size`` stored fiscal years (each year's flow over
    today's EV), each naming its year. A range, not a mean: it shows how much one year can mislead. A
    year without a figure is left out; with fewer than ``RANGE_MIN`` there is no range, and when the EV
    is the reason (a gap, or not positive) the range says that one."""
    years = sorted(flows)[-size:]
    each = {y: fcf_yield(low, flows[y], ev) for y in years}
    kept = {y: v for y, v in each.items() if v.value is not None}
    if len(kept) < RANGE_MIN:
        ev_is_the_reason = ev.value is None or ev.value <= 0
        gap = each[years[-1]] if ev_is_the_reason else missing(
            low, f"{INSUFFICIENT_HISTORY}:needs_{RANGE_MIN}_meaningful_years")
        return (replace(gap, name=low, detail={"years_used": []}),
                replace(gap, name=high, detail={"years_used": []}))

    def end(name: str, year: int) -> Val:
        cell = kept[year]
        detail = {**cell.detail, "fiscal_year": year, "years_used": sorted(kept),
                  **({"window": size} if judged else {})}
        flags = cell.flags | {Flag.JUDGEMENT} if judged else cell.flags
        return replace(cell, name=name, flags=flags, detail=detail)

    lowest = min(kept, key=lambda y: kept[y].value)
    highest = max(kept, key=lambda y: kept[y].value)
    return end(low, lowest), end(high, highest)


def per(g: Grid, y: int, m: Market) -> Val:
    """Price over the diluted EPS of fiscal year ``y``; refused when a split may separate them."""
    if m.guard:
        return missing(f"per@{y}", f"per_share_refused:{m.guard}")
    return judged_by_official_count(
        calc(f"per@{y}", lambda price, eps: div(price, eps, "eps_diluted"), m.price,
             g.v("eps_diluted", y)), m)


def ev_ebit(g: Grid, y: int, ev: Val) -> Val:
    def ratio(value: Decimal, ebit: Decimal) -> Decimal:
        if value <= 0:  # a negative multiple would read as a bargain
            raise NotMeaningful(f"denominator<=0:{ev.name.split('@')[0]}")
        return div(value, ebit, "ebit")

    out = calc(f"ev_ebit@{y}", ratio, ev, g.v("ebit", y))
    return replace(out, detail=dict(ev.detail)) if out.value is not None else out


def price_book(g: Grid, y: int, m: Market) -> Val:
    return calc(f"price_book@{y}", lambda cap, equity: div(cap, equity, "equity_attrib"), m.cap,
                g.v("equity_attrib", y))
