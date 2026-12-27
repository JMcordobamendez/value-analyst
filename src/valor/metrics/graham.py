"""The seven defensive criteria of Graham, from the stored figures and the stored quote.

Each criterion answers ``pass``, ``fail`` or ``unknown``. A criterion that asks for many years
(10 or 20) and has fewer is ``unknown`` (``insufficient_history``) unless a year already fails
it, never a plain yes. Its ``holds_in_available_years`` figure says whether the years we do have
all hold (no failure and no gap), and the summary counts those as ``covered`` (not again as
``unknown``). Nothing is estimated: a gap in the years of
a criterion makes it ``unknown`` unless another year already fails it. The size criterion converts
the revenue to euros at the average rate of the fiscal year, so it needs the stored exchange rates.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal
from typing import Any

from valor.analysis import AnalysisError
from valor.breaks import grid_inputs
from valor.calc import Grid, Val, calc, div, missing
from valor.fx import FxBook
from valor.keyfigures import WITHOUT_HYBRID
from valor.metrics import blocks, equity, eur, insurer
from valor.metrics import market as mk
from valor.metrics.blocks import (
    TOTAL_DEBT,
    TOTAL_DEBT_NOT_RECORDED,
    _judged,
    debt_interest_reported,
    unread_debt,
)
from valor.metrics.ratios import current_ratio
from valor.model import INSUFFICIENT_HISTORY, NOT_TAGGED, Fact, Status
from valor.realestate import kind_in
from valor.store import Company, QuoteRow

PASS, FAIL, UNKNOWN, COVERED = "pass", "fail", "unknown", "covered"
NOT_APPLICABLE = "not_applicable"  # a criterion the kind of the company is not asked
MIN_REVENUE_EUR = Decimal(2000)  # millions of euros
EARNINGS_YEARS = 10
DIVIDEND_YEARS = 20
GROWTH_YEARS = 12  # ten years of growth between two three-year averages
PER_MAX = Decimal(15)
PB_MAX = Decimal("1.5")
PER_PB_MAX = Decimal("22.5")
CURRENT_RATIO_MIN = Decimal(2)
MILLION = Decimal(1_000_000)


def _criterion(id_: str, label: str, verdict: str, why: str | None = None, *,
               years: list[int], figures: Mapping[str, Val | bool] | None = None,
               **extra: Any) -> dict[str, Any]:
    return {"id": id_, "label": label, "verdict": verdict, "why": why, "years": years,
            "figures": {k: v if isinstance(v, bool) else v.as_dict()
                        for k, v in (figures or {}).items()}, **extra}


def _all_hold(checks: Mapping[str, bool | None]) -> tuple[str, str | None]:
    """False anywhere fails; otherwise a check that could not be made leaves it unknown."""
    failed = [k for k, ok in checks.items() if ok is False]
    unknown = [k for k, ok in checks.items() if ok is None]
    if failed:
        return FAIL, "fails:" + ",".join(failed)
    if unknown:
        return UNKNOWN, "cannot_check:" + ",".join(unknown)
    return PASS, None


def _holds(val: Val, test: Callable[[Decimal], bool]) -> bool | None:
    return None if val.value is None else test(val.value)


def _not_applicable(g: Grid, id_: str, label: str, last: int, why: str | None = None) -> dict[str, Any]:
    """A criterion that the kind does not ask: never passed or failed. ``why``: a reason of its own, in place
    of that of the rule of the kind, whose words are of a figure that is not shown."""
    assert g.spec.rule_out is not None
    return _criterion(id_, label, NOT_APPLICABLE, why or g.spec.rule_out.reason, years=[last])


def size(g: Grid, last: int, company: Company, fx: FxBook, minimum: Decimal) -> dict[str, Any]:
    if g.spec.valued_on_equity:
        label = f"Tamaño: ventas de al menos {format(minimum, 'f')} millones de euros"
        return _criterion("size", label, NOT_APPLICABLE, "bank_rule", years=[last])
    insured = g.spec.insurance  # its sales are the revenue of its insurance contracts
    label = (f"Tamaño: {'ingresos por seguro' if insured else 'ventas'} de al menos "
             f"{format(minimum, 'f')} millones de euros")
    found = insurer.figure(g, "insurance_revenue", last) if insured else g.v("revenue", last)
    revenue = eur.flow_eur(g, last, found, company.currency, fx)
    figures = {"insurance_revenue_eur" if insured else "revenue_eur": revenue}  # each with its own name
    if revenue.value is None:
        return _criterion("size", label, UNKNOWN, revenue.reason, years=[last], figures=figures)
    verdict = PASS if revenue.value >= minimum * MILLION else FAIL
    return _criterion("size", label, verdict, years=[last], figures=figures)


def _long_term_debt(g: Grid, y: int) -> Val:
    """The debt of the filer, with the guard ``blocks.debt_interest_reported``: a line that is not tagged is
    taken as 0 (judged) unless the filer reports interest on its debt, which makes it a gap. For a company of
    real estate it is a gap always: its tagged lines are not used and a recorded total is not split."""
    if not g.spec.tagged_debt:
        why = TOTAL_DEBT_NOT_RECORDED if g.recorded(TOTAL_DEBT, y) is None else "only_total_debt_recorded"
        return missing(f"lt_debt@{y}", why)
    if (unread := unread_debt(g, y)) is not None:
        return unread
    found = g.v("lt_debt", y)
    # Like ``blocks.financial_debt``, but more conservative: that one only fires when both the
    # short and the long-term debt are untagged, this one fires on lt_debt alone.
    if found.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                       "(not_tagged_but_interest_expense_reported)")
    return _judged(g.opt("lt_debt", y))


LIQUIDITY_LABEL = ("Liquidez: ratio corriente de al menos 2 y deuda a largo plazo no superior al activo "
                   "corriente neto")


def liquidity(g: Grid, last: int) -> dict[str, Any]:
    if g.spec.valued_on_equity:  # never «no cumple»: a bank's balance sheet has no current part
        return _criterion("liquidity", LIQUIDITY_LABEL, NOT_APPLICABLE, "bank_rule", years=[last])
    if g.spec.insurance:  # spec of insurers, E: never «no cumple», its balance has no current part
        return _not_applicable(g, "liquidity", LIQUIDITY_LABEL, last, "insurer_liquidity_rule")
    ratio = current_ratio(g, last)
    debt = _long_term_debt(g, last)
    net_current = calc(f"net_current_assets@{last}", lambda assets, debts: assets - debts,
                       g.v("total_current_assets", last), g.v("total_current_liabilities", last))
    checks = {
        "current_ratio>=2": _holds(ratio, lambda r: r >= CURRENT_RATIO_MIN),
        "long_term_debt<=net_current_assets": (
            None if debt.value is None or net_current.value is None
            else debt.value <= net_current.value)}
    verdict, why = _all_hold(checks)
    return _criterion("liquidity", LIQUIDITY_LABEL, verdict, why, years=[last],
                      figures={"current_ratio": ratio, "long_term_debt": debt,
                               "net_current_assets": net_current}, checks=checks)


def _window(g: Grid, last: int, need: int) -> list[int]:
    return [y for y in range(last - need + 1, last + 1) if g.first_year and y >= g.first_year]


def every_year(id_: str, label: str, g: Grid, last: int, need: int,
               series: Callable[[Grid, int], Val], *, untagged: str | None = None) -> dict[str, Any]:
    """The figure must be positive in each of the last ``need`` years. A year that fails beats a
    gap and a short history. With fewer years than asked and none failing the answer is
    ``unknown`` (``insufficient_history``); ``holds_in_available_years`` says whether the years we
    have all hold. A year the filer does not tag counts as a gap named ``untagged`` when given
    (never as an assumed zero)."""
    years = _window(g, last, need)
    cells = {y: series(g, y) for y in years}
    failed = [y for y, v in cells.items() if v.value is not None and v.value <= 0]
    gaps = [y for y, v in cells.items() if v.value is None]
    untagged_years = [y for y in gaps if untagged and NOT_TAGGED in (cells[y].reason or "")]
    other_gaps = [y for y in gaps if y not in untagged_years]
    parts = ([f"fails_in:{failed}"] if failed else []) + (
        [f"{untagged}:{untagged_years}"] if untagged_years else []) + (
        [f"no_figure_in:{other_gaps}"] if other_gaps else [])
    holds = not failed and not gaps
    short = [f"{INSUFFICIENT_HISTORY}:{len(years)}_of_{need}_years"] if len(years) < need else []
    if failed:  # a known failure is a fact, whatever the length of the history
        verdict = FAIL
    elif short or gaps:
        verdict = UNKNOWN
    else:
        verdict = PASS
    why = ",".join(short + parts) or None
    return _criterion(id_, label, verdict, why, years=years,
                      figures={"holds_in_available_years": holds} if len(years) < need else {},
                      series={str(y): v.as_dict() for y, v in cells.items()})


def _dividends(g: Grid, y: int) -> Val:
    if g.spec.valued_on_equity or g.spec.insurance:  # the figure read on the page; an insurer's else tagged
        return equity.dividends(g, y)
    return calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.v("dividends_paid", y))


def _eps(g: Grid, y: int) -> Val:
    """The tagged diluted EPS; a kind valued on its equity has its own, over the owners' profit."""
    return equity.eps_after_coupon(g, y) if g.spec.valued_on_equity else g.v("eps_diluted", y)


def _sum3(name: str, g: Grid, last: int) -> Val:
    """The EPS of three consecutive fiscal years added up (the average is this over 3)."""
    if reason := g.crossed(last - 2, last, ("eps_diluted",)):
        return missing(name, reason)
    return calc(name, lambda a, b, c: a + b + c,
                *(_eps(g, y) for y in (last - 2, last - 1, last)))


def _average(total: Val, name: str) -> Val:
    return calc(name, lambda s: s / 3, total)


def eps_growth(g: Grid, last: int) -> dict[str, Any]:
    label = "Crecimiento del BPA de al menos un tercio en 10 años (medias de 3 años)"
    years = _window(g, last, GROWTH_YEARS)
    if len(years) < GROWTH_YEARS:
        return _criterion("eps_growth", label, UNKNOWN,
                          f"{INSUFFICIENT_HISTORY}:{len(years)}_of_{GROWTH_YEARS}_years",
                          years=years)
    if reason := g.crossed(years[0], last, ("eps_diluted",)):
        return _criterion("eps_growth", label, UNKNOWN, reason, years=years)
    first, ending = _sum3("eps_sum_start", g, years[2]), _sum3("eps_sum_end", g, last)
    figures = {"eps_avg_start": _average(first, "eps_avg_start"),
               "eps_avg_end": _average(ending, "eps_avg_end")}
    if first.value is None or ending.value is None:
        culprit = first if first.value is None else ending
        return _criterion("eps_growth", label, UNKNOWN, f"no_figure:{culprit.reason}", years=years,
                          figures=figures)
    if first.value <= 0:
        return _criterion("eps_growth", label, UNKNOWN, "start_eps_not_positive", years=years,
                          figures=figures)
    # A third of growth, without dividing the sums: 4/3 of the start sum, exactly.
    verdict = PASS if ending.value * 3 >= first.value * 4 else FAIL
    return _criterion("eps_growth", label, verdict, years=years, figures=figures)


def _per3(g: Grid, last: int, m: mk.Market) -> Val:
    if m.guard:
        return missing(f"per3@{last}", f"per_share_refused:{m.guard}")
    return mk.judged_by_official_count(
        calc(f"per3@{last}", lambda price, avg: div(price, avg, "eps_diluted_avg3"), m.price,
             _average(_sum3("eps_sum_3", g, last), "eps_avg_3")), m)


def per(per3: Val, last: int) -> dict[str, Any]:
    label = "PER no superior a 15 sobre la media de 3 años del BPA"
    figures = {"per3": per3}
    if per3.value is not None:
        return _criterion("per", label, PASS if per3.value <= PER_MAX else FAIL, years=[last],
                          figures=figures)
    if per3.status == Status.NOT_MEANINGFUL:  # losses: "PER <= 15" is not met
        return _criterion("per", label, FAIL, per3.reason, years=[last], figures=figures)
    return _criterion("per", label, UNKNOWN, per3.reason, years=[last], figures=figures)


def price_book(g: Grid, last: int, m: mk.Market, per3: Val) -> dict[str, Any]:
    hybrid = blocks.recorded(g, "hybrid_capital", last, "").value if g.spec.insurance else None
    label = (f"Precio / valor contable{WITHOUT_HYBRID if hybrid else ''} no superior a 1,5, "
             "o PER x P/VC no superior a 22,5")
    if g.spec.valued_on_equity:
        label = "Precio / valor contable tangible no superior a 1,5, o PER x P/VC no superior a 22,5"
        pb = equity.price_tbv(g, last, m)
    else:
        pb = insurer.price_book(g, last, m) if g.spec.insurance else mk.price_book(g, last, m)
    figures = {"price_tbv" if g.spec.valued_on_equity else "price_book": pb, "per3": per3}
    if pb.value is not None and pb.value <= PB_MAX:
        return _criterion("price_book", label, PASS, years=[last], figures=figures)
    if pb.value is None:
        verdict = FAIL if pb.status == Status.NOT_MEANINGFUL else UNKNOWN
        return _criterion("price_book", label, verdict, pb.reason, years=[last], figures=figures)
    if per3.value is None:  # the book value is too high on its own: the product is needed
        verdict = FAIL if per3.status == Status.NOT_MEANINGFUL else UNKNOWN
        return _criterion("price_book", label, verdict, per3.reason, years=[last], figures=figures)
    product = per3.value * pb.value
    return _criterion("price_book", label, PASS if product <= PER_PB_MAX else FAIL,
                      f"per_x_pb={format(product, 'f')}", years=[last], figures=figures)


def graham(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBook, *,
           today: date, min_revenue_eur: Decimal = MIN_REVENUE_EUR) -> dict[str, Any]:
    g = Grid(facts, (company.detail or {}).get("basis_events", ()), kind=kind_in(company),
             printed=(company.detail or {}).get("printed_measures"), raw=equity.grid_raw(company.detail),
             standard=company.accounting_standard, **grid_inputs(company.detail, facts))
    if not g.years:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    last = g.years[-1]
    m = mk.build_market(company, quote, fx, today)
    per3 = _per3(g, last, m)
    criteria = [
        size(g, last, company, fx, min_revenue_eur),
        liquidity(g, last),
        every_year("earnings", "Beneficios positivos en cada uno de los últimos 10 años", g, last,
                   EARNINGS_YEARS, lambda grid, y: grid.v("net_profit_attrib", y)),
        every_year("dividends", "Dividendos pagados sin interrupción durante 20 años", g, last,
                   DIVIDEND_YEARS, _dividends, untagged="dividends_not_tagged"),
        eps_growth(g, last),
        per(per3, last),
        price_book(g, last, m, per3),
    ]
    count = {v: sum(c["verdict"] == v for c in criteria) for v in (PASS, FAIL, UNKNOWN)}
    # criteria without the years they ask for that hold in the years we do have
    count[COVERED] = sum(c["figures"].get("holds_in_available_years") is True for c in criteria)
    count[UNKNOWN] -= count[COVERED]
    if ruled := sum(c["verdict"] == NOT_APPLICABLE for c in criteria):  # only a kind with a rule has it
        count[NOT_APPLICABLE] = ruled
    lag = (company.detail or {}).get("xbrl_lag")
    return {"company": company.name, "ticker": company.ticker, "currency": company.currency,
            "last_fiscal_year": last, "period_end": g.period_end(last),
            "minimum_revenue_eur_millions": format(min_revenue_eur, "f"),
            "price": m.price.as_dict(), "criteria": criteria,
            "passed": count[PASS], "covered": count[COVERED], "failed": count[FAIL],
            "unknown": count[UNKNOWN], "of": len(criteria), "xbrl_lag": lag,
            **({NOT_APPLICABLE: count[NOT_APPLICABLE]} if NOT_APPLICABLE in count else {}),
            "warnings": ([f"data from the latest filing are missing: the {lag['form']} filed on "
                          f"{lag['filed']} is not in the XBRL facts yet"] if lag else [])}
