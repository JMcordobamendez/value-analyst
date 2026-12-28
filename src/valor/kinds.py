"""The registry of the kinds of company: what each one is asked, what it is not shown and what it may record
(spec of banks, «Shared with insurers»).

A leaf: it imports nothing of the engine, so any module may ask it. No module decides what to do by comparing
a kind with ``general``: it reads a field of ``spec(kind)``. ``tests/test_kinds.py`` lists the few places
that compare kinds, and fails when a new one appears.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

GENERAL, PROPERTY_OWNER, DEVELOPER = "general", "property_owner", "developer"
HOLDING = "holding"  # a candidate of the sum of the parts: never the kind of a company
BANK, INSURER = "bank", "insurer"
FINANCIAL = (BANK, INSURER)
# No command is answered one of these yet. The plan that opens a kind takes it out; a test empties the set.
NOT_READY: frozenset[str] = frozenset({BANK, INSURER})
# ``--kind`` also takes these, and answers ``kind_not_ready``: no plan opens them (spec of insurers, A).
LATER_INSURERS = ("reinsurer", "composite")

# The groups the printed measures are recorded and asked by, as (id, what section 11 calls it). The id of the
# question of a group is its place here, so a list only ever grows at its end.
PLAIN_GROUPS = (("debt", "deuda"), ("result", "resultado"), ("value", "valor"))
BANK_GROUPS = (("check_result", "resultado"), ("credit", "crédito"),
               ("capital_funding", "capital y financiación"))
INSURER_GROUPS = (("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital"))


@dataclass(frozen=True)
class RuleOut:
    """What is not shown for a kind, by rule and not for lack of data."""

    measures: frozenset[str]
    reason: str  # the reason code of those cells (``reasons.FAMILIES``)
    ratios: tuple[str, ...] = ()  # the market ratios
    yields_kept: str | None = None  # a yield is still shown when its name starts so...
    yields_ruled: str | None = None  # ...and does not start so
    quoted: bool = True  # False: a ruled out figure of the latest period has no reference to be quoted by
    evs: bool = False  # the enterprise values too, not only what is divided by them


# spec of real estate, D5
PROPERTY_RULE_OUT = RuleOut(frozenset({
    "fcf_before_split", "fcf_yield_ltm",  # the cash flow before leases, under the names of the interim one
    "maintenance_capex", "growth_capex", "fcf", "fcf_before_leases", "fcf_minus_sbc", "cash_conversion",
    "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
    "fcf_normalised_total_capex_before_leases", "roce", "roic", "roic_with_leases", "ev_ebit",
    # over an EBIT that holds the appraisals, and the block says them without it
    "net_debt_ebit", "net_debt_leases_ebit", "net_debt_ebit_ex_leases", "net_debt_own_cash_ebit",
    "interest_cover", "interest_cover_paid", "ebit_margin", "net_margin", "net_profit_attrib_margin",
    # over a profit that holds them, or blind to distributions that are not dividends
    "payout", "dps_over_eps",
    # flows that take a development's or a building's spending for that of an ordinary business
    "fcf_simple_before_leases", "accruals", "capex_revenue",
    # changes of an EBIT and an earnings per share that hold the appraisals: they measure the revaluation
    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
    "eps_diluted_yoy", "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10"}),
    reason="kind_rule", ratios=("ev_ebit",),
    # the simple yields are shown, but those built on the flow before leases
    yields_kept="fcf_simple_", yields_ruled="fcf_simple_yield_conservative_")


# spec of insurers, E: what an insurer is not asked, and the two figures it gives on its own basis
INSURER_RULE_OUT = RuleOut(frozenset({
    # no free cash flow: the cash is premiums collected for claims not yet paid
    "capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases", "fcf_simple",
    "fcf_simple_before_leases", "wc_change", "fcf_simple_ex_wc", "fcf_minus_sbc", "fcf_yield_ltm",
    "fcf_before_split", "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
    "fcf_normalised_total_capex_before_leases", "cash_conversion", "accruals", "capex_revenue", "sbc_revenue",
    # nor the operating cash flow of a latest period: it is mostly money of the insured
    "cfo",
    # investments are part of the business, and there is no capital employed apart from customers' money
    "gross_margin", "ebit_margin", "roce", "roic", "roic_with_leases", "ev_ebit",
    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
    # the investments are not spare cash, and the balance sheet is not split current and not current
    "net_debt", "net_debt_with_noncurrent_securities", "net_debt_ebit", "net_debt_leases_ebit",
    "ebit_without_leases", "net_debt_ebit_ex_leases", "net_debt_own_cash", "net_debt_own_cash_ebit",
    "interest_cover", "interest_cover_paid",
    # no liquidity, as in a bank: the balance is not split, and a sum with parts taken as zero misleads
    "liquid", "current_ratio",
    # one figure of each: these are in the table of the insurer, on its own equity and with its coupon
    "roe", "payout", "dps_over_eps",
    # no sales: the revenue of the insurance contracts has its own rows in the table of the insurer
    "revenue", "gross_profit", "ebit", "net_margin", "net_profit_attrib_margin",
    "revenue_yoy", "revenue_cagr3", "revenue_cagr5", "revenue_cagr10", "revenue_growth",
    "falling_revenue_years"}),
    reason="insurer_kind_rule", ratios=("ev_ebit",), evs=True, quoted=False)


# banks design, F: lending and taking deposits are the operating cash flow, deposits are raw material and
# interest is the cost of sales. ``roe`` and the goodwill ratios still say something.
BANK_RULE_OUT = RuleOut(frozenset({
    "roce", "roic", "roic_with_leases", "gross_margin", "ebit_margin", "net_margin",
    "net_profit_attrib_margin",
    "capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases", "fcf_before_split",
    "fcf_simple", "fcf_simple_before_leases", "wc_change", "fcf_simple_ex_wc", "fcf_minus_sbc",
    "cash_conversion", "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
    "fcf_normalised_total_capex_before_leases", "accruals", "capex_revenue", "sbc_revenue",
    "financial_debt", "liquid", "net_debt", "net_debt_with_noncurrent_securities", "leases",
    "net_debt_ebit", "net_debt_leases_ebit", "ebit_without_leases", "net_debt_ebit_ex_leases",
    "net_debt_own_cash", "net_debt_own_cash_ebit", "interest_cover", "interest_cover_paid",
    "current_ratio", "client_float",
    # the lines of a latest period (``latest.comparison``) that no annual series holds under these names
    "gross_profit", "ebit", "cfo",
    "ebit_yoy", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10", "fcf_normalised_yoy", "fcf_normalised_cagr3",
    "fcf_normalised_cagr5", "fcf_normalised_cagr10", "fcf_yield_ltm", "ev_ebit",
    # over the tagged earnings per share, which a bank's filing may give in another unit and which holds
    # the coupon of the AT1
    "eps_diluted", "eps_diluted_yoy", "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10",
    "payout", "dps_over_eps",
    # no sales: what a filing tags as revenue is not what a bank earns, so its growth says nothing
    "revenue_yoy", "revenue_cagr3", "revenue_cagr5", "revenue_cagr10", "revenue_growth",
    "falling_revenue_years"}),
    reason="bank_rule", ratios=("ev_ebit",), evs=True, quoted=False)


@dataclass(frozen=True)
class KindSpec:
    """One kind, question by question. A field left at its default is what a company with measures of its own
    answers; ``general`` says the opposite of most."""

    id: str
    name_es: str  # what the ficha and the notices call it
    plural_es: str = ""  # as a refusal names them: «empresas inmobiliarias»
    plain: bool = False  # the ordinary company: nothing is written about its kind
    tagged_debt: bool = False  # its tagged debt, and the identity built on it, are read
    block: str | None = None  # the key of its block in the analysis, and of its first page
    all_records: bool = True  # every printed measure of it is read (general: its debt and leases only)
    diluted_shares: bool = False  # its recorded diluted shares are a base of the share count check
    restates: bool = False  # the fetch reads the restated figures of later filings
    property_signs: bool = False  # the fetch keeps the figures of its property
    interim_from_filings: bool = False  # its half-years come from its filings: none there is none
    comparable: bool = False  # ``valor compare``
    has_parts: bool = False  # ``valor group-part``
    by_pdf: bool = False  # ``valor pdf-import --kind``
    rule_out: RuleOut | None = None
    judgement_keys: tuple[str, ...] = ()  # the judgements its note must mark
    groups: tuple[tuple[str, str], ...] = PLAIN_GROUPS
    qualifiers: tuple[str, ...] = ()  # compulsory on every printed measure of it
    pending_code: str | None = None  # the error of a candidate that has not answered everything
    takes_perimeter: bool = False  # the ``perimeter`` reading of ``valor basis-reading``
    capital_names: bool = False  # «CET1», «NIIF 17» and the like need no source in its note
    dividends_from_tag: bool = True  # the tagged dividends paid stand in for a record that is missing
    intangibles_total: bool = False  # the fetch keeps the tagged total of its intangibles
    # its account is the insurance one: ``--kind`` passes the financial test of the fetch, which keeps the
    # figures of that account; its analysis has the insurer block, and Graham asks it its own way
    insurance: bool = False
    bank_tags: bool = False  # the fetch keeps the tagged figures of a bank in ``detail["bank"]``
    debt_lines_hidden: bool = False  # the report does not print its tagged debt lines: they may hold a part
    # valued on its equity: PER on the owners' profit after the coupon over the shares at the close, the
    # tangible book, and no size, current ratio or long-term debt in Graham
    valued_on_equity: bool = False
    rents_are_revenue: bool = False  # with no tag of revenue, its tagged rents are its revenue


SPECS: dict[str, KindSpec] = {s.id: s for s in (
    KindSpec(GENERAL, "general", plain=True, tagged_debt=True, all_records=False, interim_from_filings=True,
             comparable=True, has_parts=True, by_pdf=True),
    KindSpec(PROPERTY_OWNER, "patrimonialista", "empresas inmobiliarias", block="real_estate",
             diluted_shares=True, restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT,
             debt_lines_hidden=True, rents_are_revenue=True,
             judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
    KindSpec(DEVELOPER, "promotora", "empresas inmobiliarias", block="real_estate", diluted_shares=True,
             restates=True, property_signs=True, rule_out=PROPERTY_RULE_OUT, debt_lines_hidden=True,
             rents_are_revenue=True,
             judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
    KindSpec(BANK, "banco", "bancos", block="bank", groups=BANK_GROUPS, qualifiers=("perimeter",),
             pending_code="bank_check_pending", takes_perimeter=True, dividends_from_tag=False,
             capital_names=True, intangibles_total=True, bank_tags=True, rule_out=BANK_RULE_OUT,
             valued_on_equity=True,
             judgement_keys=("banca.provisiones", "banca.depositos")),
    KindSpec(INSURER, "aseguradora", "aseguradoras", block="insurer", groups=INSURER_GROUPS,
             pending_code="insurer_check_pending", takes_perimeter=True, capital_names=True,
             intangibles_total=True, rule_out=INSURER_RULE_OUT, insurance=True, debt_lines_hidden=True,
             judgement_keys=("seguros.reservas",)),
)}


def unquoted_reasons() -> frozenset[str]:
    """The reasons of the rules whose refused figures cannot be quoted (``references``)."""
    return frozenset(s.rule_out.reason for s in SPECS.values() if s.rule_out and not s.rule_out.quoted)


def spec(kind: str | None) -> KindSpec:
    """The entry of a kind; ``None`` reads as general. ``holding`` is no kind and raises ``KeyError``."""
    return SPECS[kind or GENERAL]


# The check of each financial kind, put here by its plan (``cli.KIND_CHECKS`` is this table). A kind with no
# entry is not analysed yet, and what is said of its candidates says so.
KIND_CHECKS: dict[str, Callable[..., list[str]]] = {}


def pending(candidate: Mapping[str, Any] | None) -> str | None:
    """The financial kind a candidate waits for, or ``None``."""
    found = (candidate or {}).get("kind")
    return found if found in FINANCIAL else None


def record_kind(kind: str, candidate: Mapping[str, Any] | None) -> str:
    """The kind a record is made for: a candidate bank or insurer records as one before it is accepted."""
    return pending(candidate) or kind


def is_open(kind: str) -> bool:
    """Whether some command answers this kind yet (``NOT_READY``)."""
    return kind not in NOT_READY


def financial(kind: str, candidate: Mapping[str, Any] | None) -> str | None:
    """The financial kind of a company, candidate or not, or ``None``."""
    found = record_kind(kind, candidate)
    return found if found in FINANCIAL else None


def keeps_property_signs(kind: str, candidate: Mapping[str, Any] | None) -> bool:
    """A property company, or a candidate of a property business: the fetch keeps its property figures."""
    return spec(kind).property_signs or (
        candidate is not None and candidate.get("kind") not in (HOLDING, *FINANCIAL))
