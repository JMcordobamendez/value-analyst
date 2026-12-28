"""The kind of a company outside the SEC: ``general``, ``property_owner`` or ``developer`` (spec of the
real-estate plan, section B).

The rule reads the latest annual balance over total assets: what the company *owns* and lets
(``InvestmentProperty``) and what it *develops* (inventories plus the joint ventures, where a developer
builds too). A case the rule cannot settle is a ``candidate``, never a silent ``general``. A person answers
it, or corrects the engine, with ``--kind`` and a reason: a judgement, kept by later fetches until
``--kind auto``. Banks and insurers are refused before any of this (``esef/scope.py``).

The raw figures the later rules and signs need are kept by year in ``detail.real_estate``. They are not chart
lines: an industrial tags ``InvestmentProperty`` too, and a line would put a row in its report.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from decimal import ROUND_DOWN, Decimal
from typing import Any

from valor import kinds, stakes
from valor.esef.report import fiscal_year_label
from valor.kinds import DEVELOPER, GENERAL, PROPERTY_OWNER
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact
from valor.store import Company

AUTO = "auto"
BUSINESSES = (PROPERTY_OWNER, DEVELOPER)

OWNER_SHARE = Decimal("0.50")  # owned from here: a property owner
SECOND_SHARE = Decimal("0.10")  # a second business (development), or owned in a mixed candidate
MIXED_SHARE = Decimal("0.50")  # owned plus development of a mixed candidate

ASSETS = "ifrs-full:Assets"
INVESTMENT_PROPERTY = "ifrs-full:InvestmentProperty"
INVENTORIES = ("ifrs-full:Inventories", "ifrs-full:InventoriesTotal")  # the larger one, never their sum
JOINT_VENTURES = "ifrs-full:InvestmentAccountedForUsingEquityMethod"
# The closed list of B6: the property, its revaluation, its disposals, a bargain purchase and the
# distributions that are not dividends.
RAW_SIGNS = frozenset({
    INVESTMENT_PROPERTY,
    "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty",
    "ifrs-full:GainsLossesOnDisposalsOfInvestmentProperties",
    "ifrs-full:GainsOnDisposalsOfInvestmentProperties",
    "ifrs-full:GainRecognisedInBargainPurchaseTransaction",
    "ifrs-full:PaymentsOfOtherEquityInstruments",
})


@dataclass(frozen=True)
class Kind:
    kind: str
    also: str | None
    candidate: dict[str, str] | None  # what the rule cannot settle, until a person answers it
    evidence: dict[str, Any]  # date, owned, development, and the concepts read
    set_by_hand: dict[str, Any] | None  # {"reason", "at"[, "looked_at"]}; its judgement id is always 1

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Choice:
    """A valid answer of ``--kind``, ``--also`` and ``--kind-reason``."""

    kind: str  # general | property_owner | developer | auto
    also: str | None
    reason: str


class KindError(Exception):
    """An answer that cannot be taken: ``code`` is ``usage``, ``kind_refused`` or ``kind_not_ready``.
    ``extra`` goes to the error as it is: the ``reason`` of a refusal."""

    def __init__(self, code: str, message: str, **extra: str):
        super().__init__(message)
        self.code = code
        self.extra = extra


def choose(kind: str | None, also: str | None, reason: str | None) -> Choice | None:
    """The answer of the options, or ``None`` when there is none. Checked before anything is read or
    written, so that a refused answer changes nothing."""
    if kind is None:
        if also is not None or reason is not None:
            raise KindError("usage", "--also and --kind-reason go with --kind")
        return None
    reason = (reason or "").strip()
    also = None if also == "none" else also
    if kind == stakes.HOLDING:
        if also is not None:
            raise KindError("kind_refused", "--also is the other business of a property company")
        if not reason:
            raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
        raise KindError("kind_not_ready", "a holding company is analysed from phase 2: nothing is stored. If "
                                          "its stakes serve its own business, answer --kind general")
    if kind in (*kinds.FINANCIAL, *kinds.LATER_INSURERS):
        if also is not None:
            raise KindError("kind_refused", "--also is the other business of a property company")
        if not reason:
            raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
        if kind in kinds.NOT_READY or kind in kinds.LATER_INSURERS:
            raise KindError("kind_not_ready", f"--kind {kind} is not answered yet: nothing is stored")
        return Choice(kind, None, reason)
    if kind not in (GENERAL, AUTO, *BUSINESSES) or (also is not None and (
            kind not in BUSINESSES or also not in BUSINESSES or also == kind)):
        raise KindError("kind_refused", f"--kind {kind} with --also {also or 'none'} is no kind of company: "
                                        f"--also is the other business of {' or '.join(BUSINESSES)}")
    if kind != AUTO and not reason:
        raise KindError("usage", "--kind needs --kind-reason: it is a judgement")
    if kind == DEVELOPER and also != PROPERTY_OWNER:
        raise KindError("kind_not_ready", "in this phase a developer is accepted only with --also "
                                          "property_owner: the company stays as it is")
    return Choice(kind, also, reason)


def _balance(facts: list[RawFact]) -> tuple[Any, dict[str, Decimal], list[Decimal]]:
    """The day of the latest balance sheet, its figures in the currency of the report and its totals of
    assets. The currency is that of the total (with totals in two, the one with more figures there): no share
    divides one currency by another. A concept given two values counts with the largest and the total with the
    smallest (a candidate too many, never one too few)."""
    dates = [f.end for f in facts if f.concept == ASSETS and f.start is None]
    if not dates:
        return None, {}, []
    latest = max(dates)
    units: dict[str, dict[str, set[Decimal]]] = {}
    for f in facts:
        if f.start is None and f.end == latest:
            units.setdefault(f.unit, {}).setdefault(f.concept, set()).add(f.value)
    values = units[max(sorted(u for u in units if ASSETS in units[u]), key=lambda u: len(units[u]))]
    totals = sorted(v for v in values[ASSETS] if v > 0)
    balance = {concept: max(found) for concept, found in values.items()}
    balance[ASSETS] = totals[0] if totals else Decimal(0)
    return latest, balance, totals


def kind_of(facts: Iterable[RawFact]) -> Kind:
    """The kind the rule gives, from the facts of the latest annual report. With two totals of assets it gives
    none: what it would say over the smaller one is a candidate, and a company that reaches no edge even there
    is ``general`` like any other."""
    latest, balance, totals = _balance(list(facts))
    assets = balance.get(ASSETS, 0)
    if assets <= 0:
        return Kind(GENERAL, None, None, {}, None)
    given = [c for c in INVENTORIES if c in balance]
    inventories = max(given, key=balance.__getitem__) if given else None
    used = [c for c in (INVESTMENT_PROPERTY, inventories, JOINT_VENTURES) if c in balance]
    owned = balance.get(INVESTMENT_PROPERTY, 0) / assets
    development = (balance.get(inventories, 0) + balance.get(JOINT_VENTURES, 0)) / assets
    kind, candidate = GENERAL, None
    if owned >= OWNER_SHARE:
        kind = PROPERTY_OWNER
        if development >= SECOND_SHARE:
            candidate = {"also": DEVELOPER}
    elif owned >= SECOND_SHARE and owned + development >= MIXED_SHARE:
        candidate = {"kind": PROPERTY_OWNER, "also": DEVELOPER}
    if len(totals) > 1:
        if kind == PROPERTY_OWNER:
            candidate = {"kind": PROPERTY_OWNER, **(candidate or {})}
        kind = GENERAL
    held = stakes.stakes_of(balance) / assets
    holding = kind == GENERAL and candidate is None and held >= stakes.STAKE_SHARE
    if holding:  # after the property tests: a candidate, never a kind
        candidate = {"kind": stakes.HOLDING}
        used += [c for c in stakes.STAKES if c in balance and c not in used]
    # cut, never rounded up: the evidence must not show a threshold that was not reached
    shares = {name: str(share.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))
              for name, share in (("owned", owned), ("development", development))}
    evidence = {"date": latest.isoformat(), **shares,
                "concepts": {c: str(balance[c]) for c in (ASSETS, *used)}}
    if holding:
        evidence["stakes"] = str(held.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))
    if len(totals) > 1:
        evidence["two_totals_of_assets"] = [str(t) for t in totals]
    return Kind(kind, None, candidate, evidence, None)


def resolve(found: Kind, choice: Choice | None, stored: Kind | None, at: str) -> Kind:
    """What the company is: the answer of this fetch, else the one an earlier fetch kept, else the rule.
    The evidence is always the one read now; ``--kind auto`` drops the answer. A ``general`` kept from
    before the stakes were asked about (its evidence gave none) does not answer that question."""
    if choice is None:
        if stored is None or stored.set_by_hand is None:
            return found
        if kinds.pending(stored.candidate):  # a person named it a bank or an insurer: the rule keeps out
            return replace(found, kind=GENERAL, also=None, candidate=stored.candidate,
                           set_by_hand=stored.set_by_hand)
        if stored.kind == GENERAL and "stakes" in found.evidence and "stakes" not in stored.evidence:
            return found
        return replace(found, kind=stored.kind, also=stored.also, candidate=None,
                       set_by_hand=stored.set_by_hand)
    if choice.kind == AUTO:
        return found
    if choice.kind in kinds.FINANCIAL:  # a candidate: no figure is computed until everything is answered
        before = (stored.set_by_hand or {}) if stored is not None else {}
        looked = {"looked_at": before["looked_at"]} if "looked_at" in before else {}
        return replace(found, kind=GENERAL, also=None, candidate={"kind": choice.kind},
                       set_by_hand={"reason": choice.reason, "at": at, **looked})
    return replace(found, kind=choice.kind, also=choice.also, candidate=None,
                   set_by_hand={"reason": choice.reason, "at": at})


def said_no_insurer(choice: Choice | None, stored: Kind) -> bool:
    """Has a person said the company is no bank or insurer: ``general`` in this answer or, with no answer
    now, any kind given by hand before?"""
    if choice is not None:
        return choice.kind == GENERAL
    return stored.set_by_hand is not None and not stored.candidate


def said_general(choice: Choice | None, stored: Kind | None) -> bool:
    """Has a person said the company is ``general``: in this answer or, with no answer now, in one kept?"""
    if choice is not None:
        return choice.kind == GENERAL
    return (stored is not None and stored.set_by_hand is not None and not stored.candidate
            and stored.kind == GENERAL)


def raw_signs(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str]]:
    """Fiscal year -> {concept: value} of the closed list, zeros left out: the property at the close of the
    year and the flows of the whole year, in the currency of the report. The latest close of the year wins,
    and at the same date the newest report."""
    figures: dict[tuple[str, str], Decimal] = {}
    for f in sorted(facts, key=lambda f: (f.end, f.filed)):
        instant = f.concept == INVESTMENT_PROPERTY
        if (f.concept in RAW_SIGNS and f.unit == currency
                and (f.start is None if instant else is_annual_duration(f.start, f.end))):
            figures[str(fiscal_year_label(f.end)), f.concept] = f.value
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(figures.items()):
        if value != 0:
            out.setdefault(year, {})[concept] = str(value)
    return out


def kind_in(company: Company) -> Kind:
    """The kind stored with a company; one without the key is ``general``. The one accessor."""
    stored = (company.detail or {}).get("kind")
    return Kind(**stored) if stored else Kind(GENERAL, None, None, {}, None)
