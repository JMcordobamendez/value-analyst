"""The competition table: the same engine for each company, side by side.

Absolute amounts are converted to euros (flows at the average rate of each company's own fiscal
year, balances at the closing rate of its balance sheet date, market data at the price date);
ratios are never converted. Each company is shown at its own last fiscal year with its period end
and its coverage. A company the engine cannot analyse appears as "not covered" with the reason,
and the table goes on without it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from valor.analysis import AnalysisError, analyse
from valor.calc import Grid, Val
from valor.fx import FxBook
from valor.keyfigures import has_client_funds
from valor.kinds import spec as kind_spec
from valor.metrics import blocks, eur, normalised
from valor.metrics import market as mk
from valor.model import Fact
from valor.realestate import kind_in
from valor.store import Company, QuoteRow

# (id, label, path in the answer of ``analyse``, is the last step a fiscal year?)
RATIOS = (
    ("roic", "ROIC", ("series", "returns", "roic"), True),
    ("roce", "ROCE", ("series", "returns", "roce"), True),
    ("roic_avg_last5", "ROIC medio", ("averages", "roic", "last5"), False),
    ("gross_margin", "Margen bruto", ("series", "returns", "gross_margin"), True),
    ("ebit_margin", "Margen EBIT", ("series", "returns", "ebit_margin"), True),
    ("net_margin", "Margen neto", ("series", "returns", "net_margin"), True),
    ("revenue_cagr5", "Ventas CAGR 5 años", ("series", "growth", "revenue_cagr5"), True),
    ("net_debt_ebit", "Deuda neta / EBIT", ("series", "solidity", "net_debt_ebit"), True),
    ("interest_cover", "Cobertura de intereses", ("series", "solidity", "interest_cover"), True),
    ("current_ratio", "Ratio corriente", ("series", "solidity", "current_ratio"), True),
    ("cash_conversion", "Conversión en caja", ("series", "cash", "cash_conversion"), True),
    ("per", "PER", ("market", "ratios", "per"), False),
    ("ev_ebit", "VE / EBIT", ("market", "ratios", "ev_ebit"), False),
    ("price_book", "Precio / valor contable", ("market", "ratios", "price_book"), False),
    ("fcf_normalised_yield_adjusted", "Rentabilidad FCF normalizado sobre VE ajustado",
     ("market", "yields", "fcf_normalised_yield_adjusted"), False),
    ("fcf_normalised_yield_adjusted_with_leases",
     "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
     ("market", "yields", "fcf_normalised_yield_adjusted_with_leases"), False),
    ("fcf_normalised_yield_conservative", "Rentabilidad FCF normalizado sobre VE conservador",
     ("market", "yields", "fcf_normalised_yield_conservative"), False),
)
# The row that is an average over a window of years: each company can have used a different number of
# them, so the report says it in the cell (``window_label``), never in the label. The normalised FCF
# and its yields are those of the last fiscal year and say which one (``detail.fiscal_year``).
WINDOWED = {"roic_avg_last5": "last5"}
AMOUNTS = (
    ("revenue", "Ventas"), ("ebit", "EBIT"), ("net_profit_attrib", "Beneficio atribuible"),
    ("fcf_normalised", "FCF normalizado del año"), ("net_debt", "Deuda financiera neta"),
    ("market_cap", "Capitalización"), ("adjusted_ev", "VE ajustado"))


@dataclass(frozen=True)
class Entry:
    company: Company
    facts: list[Fact]
    quote: QuoteRow | None
    fx: FxBook


def _walk(analysis: dict[str, Any], path: tuple[str, ...], last: int, yearly: bool) -> Any:
    node: Any = analysis
    for key in path:
        node = node[key]
    return node[str(last)] if yearly else node


def amounts(entry: Entry, g: Grid, last: int, today: date) -> dict[str, Val]:
    company, fx = entry.company, entry.fx
    m = mk.build_market(company, entry.quote, fx, today)
    currency = company.currency

    def flow(val: Val) -> Val:
        return eur.flow_eur(g, last, val, currency, fx)

    def market(val: Val) -> Val:
        return eur.at_date_eur(val, currency, m.price_date, fx)

    return {
        "revenue": flow(g.v("revenue", last)), "ebit": flow(g.v("ebit", last)),
        "net_profit_attrib": flow(g.v("net_profit_attrib", last)),
        "fcf_normalised": flow(normalised.fcf_normalised(g, last)),
        "net_debt": eur.balance_eur(g, last, blocks.net_debt(g, last), currency, fx),
        "market_cap": market(m.cap), "adjusted_ev": market(mk.adjusted_ev(g, last, m))}


def header(entry: Entry, analysis: dict[str, Any]) -> dict[str, Any]:
    last = analysis["latest_balance"]["fiscal_year"]
    quote = entry.quote
    return {"name": entry.company.name, "ticker": entry.company.ticker,
            "currency": entry.company.currency, "last_fiscal_year": last,
            "period_end": analysis["latest_balance"]["period_end"],
            "first_year": analysis["history"]["first_year"],
            "years_with_data": analysis["history"]["years_with_data"],
            "lines_with_value": len({f.line_item for f in entry.facts
                                     if f.fiscal_year == last and f.value is not None}),
            "client_funds": has_client_funds(analysis),
            "quote": ({"status": quote.status, "price_date": quote.price_date}
                      if quote else None)}


def compare(entries: list[Entry], not_covered: list[dict[str, str]], *, today: date,
            years: int = 10) -> dict[str, Any]:
    """``entries[0]`` is the company under study; ``not_covered`` are the peers that could not
    even be loaded, with their reason."""
    if apart := [e for e in entries if not kind_spec(kind_in(e.company).kind).comparable]:
        kinds = dict.fromkeys(kind_spec(kind_in(e.company).kind).plural_es for e in apart)
        raise AnalysisError("kind_not_comparable", "`valor compare` no compara todavía "
                            f"{' ni '.join(kinds)}: {', '.join(e.company.name for e in apart)}")
    covered: list[tuple[Entry, dict[str, Any], dict[str, Val]]] = []
    skipped = list(not_covered)
    for entry in entries:
        try:
            analysis = analyse(entry.company, entry.facts, entry.quote, entry.fx, years=years,
                               today=today)
        except AnalysisError as exc:
            if entry is entries[0]:
                raise  # the company under study has to be analysable: a peer may be missing
            skipped.append({"company": entry.company.name, "reason": f"{exc.code}: {exc}"})
            continue
        g = Grid(entry.facts, (entry.company.detail or {}).get("basis_events", ()),
                 standard=entry.company.accounting_standard,
                 possible_adjustments=(entry.company.detail or {}).get("possible_adjustments"),
                 kind=kind_in(entry.company),
                 printed=(entry.company.detail or {}).get("printed_measures"))
        covered.append((entry, analysis, amounts(entry, g, analysis["latest_balance"]["fiscal_year"],
                                                  today)))
    rows: list[dict[str, Any]] = [
        {"id": key, "label": label, "kind": "amount",
         "values": [shown[key].as_dict() for _, _, shown in covered]} for key, label in AMOUNTS]
    rows += [
        {"id": key, "label": label, "kind": "ratio",
         **({"window": WINDOWED[key]} if key in WINDOWED else {}),
         "values": [_walk(analysis, path, analysis["latest_balance"]["fiscal_year"], yearly)
                    for _, analysis, _ in covered]} for key, label, path, yearly in RATIOS]
    return {
        "currency": "EUR",
        "companies": [header(entry, analysis) for entry, analysis, _ in covered],
        "rows": rows, "not_covered": skipped,
        "notes": ["Amounts in euros: flows at the average rate of each fiscal year, balances at "
                  "the closing rate of the balance sheet date, market data at the price date. "
                  "Ratios are not converted. Each company is at its own last fiscal year; the "
                  "average ROIC uses the last-5-years window and each cell says the years it "
                  "actually used; the normalised FCF and its yields are those of the last fiscal "
                  "year."]}
