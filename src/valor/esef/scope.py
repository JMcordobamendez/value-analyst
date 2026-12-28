"""Is a company outside the SEC a financial company? Read from its own consolidated statements.

The SEC gives a SIC code; ESEF and GLEIF give none. What a bank or an insurer is cannot hide is on the
face of its statements: the IFRS elements of ``data/financial_concepts.toml``. A property company is not
refused: ``realestate.py`` tells its kind.
Some banks tag only the ``...AtAmortisedCost`` names of their customers' deposits and loans, and an
insurer may tag only ``InsuranceContractsThatAreLiabilities``: names that are not on that list because other
companies tag them too. They are told by the share of those lines in ``Assets`` (``by_share``).
A false positive stops the analysis with the concept that caused it (said, never silent); a false
negative (a bank tagging only extensions) is what the skill's first look at the business catches.
Known false positive, with no override: an industrial whose captive finance arm tags bank elements
(e.g. LoansAndAdvancesToCustomers) stops as a bank. Only the latest balance sheet date is read, so a
bank line of an old year does not flag a company that no longer has it.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from decimal import ROUND_DOWN, Decimal
from importlib import resources

from valor import kinds
from valor.sec.facts import RawFact


def _table() -> dict:
    return tomllib.loads(resources.files("valor.data").joinpath("financial_concepts.toml")
                         .read_text(encoding="utf-8"))


def bank_by_share(facts: Iterable[RawFact]) -> str | None:
    """``by_share`` of a bank."""
    return by_share(facts, "bank")


def by_share(facts: Iterable[RawFact], kind: str) -> str | None:
    """The evidence when a line of ``kind`` (a bank: customers' deposits or loans; an insurer: what its
    contracts owe) is a large enough share of ``Assets`` to name it, else None. The lines are asked in the
    order of the file. Of the two tags of a line the larger share counts, and the
    first one listed when they agree. Only the ``ifrs-full`` figures of the latest ``Assets`` date count, a
    zero is no evidence, and a share is taken between figures of one unit: the largest total of that unit,
    and the size of the line, whatever sign it was tagged with."""
    facts = [f for f in facts if f.value != 0]
    totals = [f for f in facts if f.concept == "ifrs-full:Assets" and f.start is None and f.value > 0]
    if not totals:
        return None
    latest = max(f.end for f in totals)
    assets_in = {}
    for total in (f for f in totals if f.end == latest):
        assets_in[total.unit] = max(total.value, assets_in.get(total.unit, 0))
    for line in _table()[kind]["share"]:
        names = [f"ifrs-full:{c}" for c in line["concepts"]]
        found = [(abs(f.value) / assets_in[f.unit], -names.index(f.concept), f.concept, abs(f.value),
                  assets_in[f.unit])
                 for f in facts if f.end == latest and f.concept in names and f.unit in assets_in]
        if found:
            *_, concept, value, assets = max(found)
            part, whole = line["at_least"]
            if value * whole >= assets * part:  # exact: a third has no decimal writing
                return f"{concept} is {value * 100 / assets:.1f} % of Assets at {latest.isoformat()}"
    return None


def _latest_balance(facts: list[RawFact]) -> list[RawFact]:
    """The ``ifrs-full`` facts of the latest balance sheet date (that of the latest instant Assets fact,
    else the latest fact)."""
    facts = [f for f in facts if f.concept.startswith("ifrs-full:")]
    if not facts:
        return []
    dates = [f.end for f in facts if f.concept == "ifrs-full:Assets" and f.start is None]
    latest = max(dates or [f.end for f in facts])
    return [f for f in facts if f.end == latest]


# all the sales of a filing: the total, and where none is tagged that of the contracts with customers
_SALES = ("ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers")
_PREMIUMS = "ifrs-full:InsuranceRevenue"
_RESULT = "ifrs-full:InsuranceServiceResult"
_EXPENSES = "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued"


def _sales(facts: list[RawFact]) -> dict[tuple, Decimal]:
    """(unit, first day) -> all the sales of that period."""
    out: dict[tuple, Decimal] = {}
    for concept in reversed(_SALES):  # the total is read last, and stands where both are tagged
        of_concept: dict[tuple, Decimal] = {}
        for f in facts:
            if f.concept == concept and f.start is not None and f.value > 0:
                of_concept[f.unit, f.start] = max(f.value, of_concept.get((f.unit, f.start), f.value))
        out.update(of_concept)
    return out


def _under(value: Decimal, total: Decimal | None, limit: list[int]) -> bool:
    """Is ``value`` under the share ``limit`` of ``total``? Exact: no rounding at the limit. With no total
    nothing is."""
    part, whole = limit
    return total is not None and abs(value) * whole < total * part


def small_activity(facts: Iterable[RawFact], kind: str
                   ) -> list[tuple[str, Decimal, str, Decimal, str]] | None:
    """(concept, amount, unit, per cent, of what) of each tag of ``kind`` (bank, insurer) at the latest
    balance sheet, when every one is under its share of ``[small_activity]``; ``None`` when one is not, when
    there is nothing to measure it by, or when a bank's tags include customers' deposits. A balance is
    measured by the total of assets in its unit (``"assets"``); a figure of the year, revenue or result, by
    all the sales of the same period and unit (``"sales"``): beside the assets of a life insurer its whole
    revenue looks small. An insurer's tags are let through only beside a balance of insurance under an IFRS
    name (a life and savings insurer may name its liabilities itself, and its premiums are few beside what it
    invests), and its result, which is a margin, only with its revenue or its expenses."""
    table = _table()
    facts = [f for f in _latest_balance(list(facts)) if f.value != 0]
    names = list(table[kind]["concepts"])
    deposits: list[str] = []
    if kind == "bank":
        deposits = [f"ifrs-full:{c}" for c in table["bank"]["share"][0]["concepts"]]
    names += [c for line in table[kind].get("share", ()) for c in line["concepts"]]
    if any(f.concept in deposits for f in facts):
        return None
    assets: dict[str, Decimal] = {}
    for f in facts:
        if f.concept == "ifrs-full:Assets" and f.start is None and f.value > 0:
            assets[f.unit] = max(f.value, assets.get(f.unit, f.value))
    limits = table["small_activity"]
    of_balances = limits["under"]
    if kind == "insurer":
        of_balances = limits["under_of_insurance_balance"]
        tagged = {f.concept for f in facts}
        if not tagged.intersection(_INSURANCE_LIABILITIES):
            return None
        if _RESULT in tagged and not tagged.intersection((_PREMIUMS, _EXPENSES)):
            return None
    sales = _sales(facts)
    found: dict[tuple, Decimal] = {}
    for f in facts:
        if f.concept.removeprefix("ifrs-full:") in names:
            key = (f.concept, f.unit, f.start)
            found[key] = max(abs(f.value), found.get(key, Decimal(0)))
    out = []
    for (concept, unit, start), value in sorted(found.items(), key=lambda item: str(item[0])):
        of, total = ("assets", assets.get(unit)) if start is None else ("sales", sales.get((unit, start)))
        if not _under(value, total, of_balances if of == "assets" else limits["under_of_sales"]):
            return None
        out.append((concept, value, unit, (value * 100 / total).quantize(Decimal("0.1"), rounding=ROUND_DOWN),
                    of))
    return out


def let_through(found: str, asked: str | None, stored: str | None) -> bool:
    """A company the tags name (``found``: bank or insurer) goes on only when a person has named it that
    same kind: ``asked`` is the ``--kind`` of this fetch and, without one, ``stored`` is the kind the company
    records as. It then waits as a candidate of that kind, and of no other."""
    return (asked if asked is not None else stored) == found


def refusal(who: str, found: str, evidence: str) -> str:
    """Why a financial company is not fetched. While its kind is not open it reads as it did."""
    said = f"{who} is a financial company ({found}: {evidence}): "
    if found == "bank" and "bank" not in kinds.NOT_READY:
        return said + "if it is a lender, run valor fetch again with --kind bank and --kind-reason"
    if found == "insurer" and found not in kinds.NOT_READY:
        return said + "it is not analysed until a person names its kind"
    return said + "banks and insurers are out of scope in phase 1"


def _expenses_in_passing(facts: list[RawFact], table: dict) -> bool:
    """The one tag of insurance is that of its expenses, small beside the sales: an industrial company tags it
    for what a captive costs it, and it names no insurer."""
    share = [f"ifrs-full:{c}" for line in table["insurer"]["share"] for c in line["concepts"]]
    names = [f"ifrs-full:{c}" for c in table["insurer"]["concepts"]] + share
    held = [f for f in facts if f.concept in names and f.value != 0]
    sales = _sales(facts)
    limit = table["small_activity"]["under_of_sales"]
    return bool(held) and all(f.concept == _EXPENSES and f.start is not None
                              and _under(f.value, sales.get((f.unit, f.start)), limit) for f in held)


def financial_kind(facts: Iterable[RawFact]) -> tuple[str, str] | None:
    """``(kind, evidence)`` when the facts are those of a financial company (bank, insurer), else None.
    Only plain facts of the standard taxonomy count; a zero is no evidence. Only the latest balance sheet
    date (that of the latest instant Assets fact, else the latest fact) is read."""
    table = _table()
    facts = _latest_balance(list(facts))
    for kind in ("bank", "insurer"):
        names = {f"ifrs-full:{c}" for c in table[kind]["concepts"]}
        found = sorted({(f.end, f.concept) for f in facts if f.concept in names and f.value != 0})
        if found and not (kind == "insurer" and _expenses_in_passing(facts, table)):
            end, concept = found[-1]
            return kind, f"{concept} tagged at {end.isoformat()}"
        if share := by_share(facts, kind):
            return kind, share
    return None


# the liabilities of the insurance contracts: that of IFRS 17, the one of those issued, and the name of IFRS 4
_INSURANCE_LIABILITIES = tuple(f"ifrs-full:{c}" for c in (
    "InsuranceContractsThatAreLiabilities", "InsuranceContractsIssuedThatAreLiabilities",
    "LiabilitiesUnderInsuranceContractsAndReinsuranceContractsIssued"))


def insurance_tags(facts: Iterable[RawFact]) -> dict[str, dict[str, str | None]]:
    """Each closing at which the filings tag insurance liabilities, with the largest of the concepts and the
    ``Assets`` of that day in the same unit (``None``: not tagged): at any date, unlike ``financial_kind``,
    which asks what the company is now."""
    plain = [f for f in facts if f.start is None and f.value != 0]
    assets = {(f.end, f.unit): f.value for f in plain if f.concept == "ifrs-full:Assets"}
    held: dict = {}
    for f in plain:
        if f.concept in _INSURANCE_LIABILITIES:
            held[f.end, f.unit] = max(abs(f.value), held.get((f.end, f.unit), 0))
    kept: dict = {}  # of two currencies on a day, the larger share of its assets
    for (end, unit), value in sorted(held.items()):
        total = assets.get((end, unit))
        rank = (True, value / total) if total and total > 0 else (False, value)
        if end not in kept or rank > kept[end][0]:
            kept[end] = (rank, value, total)
    return {end.isoformat(): {"liabilities": str(value), "assets": None if total is None else str(total)}
            for end, (_, value, total) in kept.items()}
