"""Lines the filer does not tag but that its own reported lines imply.

Four derivations, all recorded on the figure (``detail.derived`` and ``detail.components``) and
all run AFTER the integrity checks, so a derived total can never count as passing an identity:

* ``st_debt``: the short-term borrowings plus the current maturities of long-term debt, the rows
  that make up the current debt on a balance sheet with no single "short-term debt" line (Apple:
  commercial paper and the current term debt). Commercial paper is a component of "short-term
  borrowings" for a filer that tags the total (Coca-Cola until 2022), so it is added only when
  the total is not tagged: otherwise it would be counted twice.
* ``total_liabilities``: total liabilities and equity minus total equity and temporary (mezzanine)
  equity, an accounting identity (Coca-Cola prints no total-liabilities row).
* ``net_profit``: the profit attributable to the parent plus the profit attributable to the
  minorities, an accounting identity, only when the filer tags both parts but no consolidated
  total (``ProfitLoss``), which is what a filer with minorities that reports only the two shares
  looks like (Walmart does tag ``ProfitLoss``, so it does not use this).
* ``gross_profit``: revenue minus cost of sales, an accounting identity, when the filer tags both
  but no gross profit (Walmart prints no such row).

A component the filer does not tag in ANY period of its data (annual and interim together: a
tagging habit is one fact) is simply not part of the sum. One it tags in other periods but not
in this one is a gap, not a zero: the sum is still made but carries the judgement mark and
``detail.absent`` names what is missing (for the borrowings, one family of three rows, total,
commercial paper and other, a filer that moves from the total to its parts misses nothing, and
the family counts as absent only when none of its members is present; when the family is present
but one member is missing that the filer tags in another period, that single member is listed,
e.g. ``st_borrowings_other``). Known limit: a total tagged before and now only the commercial
paper, with the other borrowings never tagged on their own, gives a clean mark, because nothing
tells the missing remainder from zero without comparing values. A component that exists
but is unusable (in conflict, unmapped by a removed override) makes the sum refused, never zero,
and so do contradictory inputs (borrowings below their own commercial paper, a negative
liability): a debt total that silently leaves out a conflicting part is worse than no total.

The same rules hold for the figures read from a PDF (``pdf_checked``, ``pdf_checked_partial``,
``pdf_single``). A derived figure takes the weakest status of its inputs (``calc.weakest``): one
``pdf_single`` input makes it ``pdf_single``. A PDF figure in quarantine (``unverified``, no value)
exists but is not usable: it refuses the sum like a conflict, never counts as zero, and is never
filled in itself.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from valor.calc import weakest
from valor.chart import RENTS_NOTE
from valor.model import GROSS_OVER_RENTS, NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Status

USABLE = (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT, Status.PDF_CHECKED,
          Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE)
_ABSENT = (NOT_TAGGED, NO_FILING_FOR_YEAR)  # a year before the first filing is no tag either

_DEBT_HOW = "sum of the reported short-term debt rows of the balance sheet"
_LIABILITIES_HOW = ("accounting identity: total liabilities and equity - total equity"
                    " - temporary equity")
_NET_PROFIT_HOW = ("accounting identity: net profit attributable + profit attributable to"
                   " minorities")
_GROSS_PROFIT_HOW = "accounting identity: gross profit = revenue - cost of sales"


def _state(fact: Fact | None) -> str:
    """ok (usable value), absent (the filer does not tag it) or unusable (exists, no value)."""
    if fact is None:
        return "absent"
    if fact.status in USABLE and fact.value is not None:
        return "ok"
    if fact.status == Status.MISSING and fact.reason in _ABSENT:
        return "absent"
    return "unusable"


def _gap(fact: Fact) -> bool:
    """A placeholder for a line with no figure at all: not tagged, or no filing for the year.
    ``_needs`` refuses the second because a figure is only derived into a period the filer
    reported; this is for the placeholder a derived figure replaces, which may be that kind."""
    return _state(fact) == "absent"


def _needs(fact: Fact | None) -> bool:
    """The line is a gap that may be filled: absent, never an explicit 'no mapping' or conflict."""
    return fact is None or (fact.status == Status.MISSING and fact.reason == NOT_TAGGED)


_PERIOD_KEYS = ("months", "cumulative", "form", "filing_fp", "filed")


def _period_detail(template: Fact) -> dict[str, Any]:
    """What an interim figure says about its period (length, form, filing date). A figure derived
    for the same period carries it too: ``latest`` picks the period of a report by it. Whatever
    else the template carried (a gate, other values) stays behind."""
    if Flag.INTERIM not in template.flags:
        return {}
    return {key: template.detail[key] for key in _PERIOD_KEYS if key in template.detail}


def _build(line: str, parts: list[tuple[str, Fact]], how: str, value: Decimal,
           absent: tuple[str, ...] = ()) -> Fact:
    first = parts[0][1]
    status = weakest(f.status for _, f in parts)
    flags = tuple(dict.fromkeys(flag for _, f in parts for flag in f.flags))
    if absent and Flag.JUDGEMENT not in flags:
        flags = (*flags, Flag.JUDGEMENT)
    documents = sorted({f.document for _, f in parts if f.document})
    detail: dict[str, Any] = {
        **_period_detail(first),
        "derived": how,
        "components": {name: format(f.value, "f") for name, f in parts},
        # the basis of a derived figure is the basis of what it was computed from: ``latest`` compares it
        "component_concepts": {name: f.concept for name, f in parts},
        "documents": documents,
    }
    if absent:  # assumed zero although the filer tags it in other periods: say which
        detail["absent"] = list(absent)
    failed = list(dict.fromkeys(i for _, f in parts
                                for i in (f.detail or {}).get("failed_identities", ())))
    if failed:  # `valor gaps` groups the inconsistent figures by the identities that failed
        detail["failed_identities"] = failed
    for _, f in parts:  # a flag N must bring its evidence: `valor gaps` reads it without a default
        if Flag.NOT_IN_LATEST_PRESENTATION in f.flags and "latest_presentation" not in detail:
            evidence = f.detail or {}
            detail["latest_presentation"] = evidence.get("latest_presentation")
            detail["filed"] = evidence.get("filed")
    return Fact(
        company_id=first.company_id, line_item=line, fiscal_year=first.fiscal_year,
        period_end=first.period_end, source=first.source, status=status,
        period_start=first.period_start, value=value, unit=first.unit, currency=first.currency,
        document=", ".join(documents) or None, flags=flags, detail=detail)


def _refused(line: str, template: Fact, why: str) -> Fact:
    return Fact(company_id=template.company_id, line_item=line, fiscal_year=template.fiscal_year,
                period_end=template.period_end, source=template.source, status=Status.MISSING,
                period_start=template.period_start, reason=why,
                flags=tuple(f for f in template.flags if f == Flag.INTERIM),
                detail=_period_detail(template))


BORROWINGS = ("st_borrowings_total", "commercial_paper", "st_borrowings_other")
BORROWINGS_FAMILY = "short_term_borrowings"


def _short_term_debt(by_line: dict[str, Fact], template: Fact,
                     tagged_elsewhere: set[str]) -> Fact | None:
    total = by_line.get("st_borrowings_total")
    names = (["st_borrowings_total"] if _state(total) == "ok"
             else ["commercial_paper", "st_borrowings_other"]) + ["lt_debt_current"]
    parts: list[tuple[str, Fact]] = []
    absent: list[str] = []
    family_here = any(_state(by_line.get(n)) == "ok" for n in BORROWINGS)
    if not family_here and any(n in tagged_elsewhere for n in BORROWINGS):
        absent.append(BORROWINGS_FAMILY)  # the whole family is a gap, not each of its members
    for name in names:
        state = _state(by_line.get(name))
        if state == "unusable":
            return _refused("st_debt", template, f"component_unusable:{name}")
        if state == "ok":
            parts.append((name, by_line[name]))
        # tagged in other periods, so zero here is a guess (a borrowings member only if the family is here)
        elif name in tagged_elsewhere and (family_here or name not in BORROWINGS):
            absent.append(name)
    if _state(total) == "unusable":
        return _refused("st_debt", template, "component_unusable:st_borrowings_total")
    paper = by_line.get("commercial_paper")
    if _state(total) == "ok" and _state(paper) == "ok" and total.value < paper.value:  # type: ignore[union-attr, operator]
        return _refused("st_debt", template,
                        "contradiction:st_borrowings_total_below_commercial_paper")
    if not parts:
        return None
    return _build("st_debt", parts, _DEBT_HOW, sum((f.value for _, f in parts), Decimal(0)),  # type: ignore[misc]
                  tuple(absent))


def _total_liabilities(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    liabilities_and_equity = by_line.get("total_liabilities_and_equity")
    if _state(liabilities_and_equity) == "unusable":
        return _refused("total_liabilities", template,
                        "component_unusable:total_liabilities_and_equity")
    if _state(liabilities_and_equity) != "ok":
        return None
    equity = by_line.get("total_equity")
    if _state(equity) == "unusable":  # tagged, so minorities are inside it: never assume none
        return _refused("total_liabilities", template, "component_unusable:total_equity")
    if _state(equity) == "ok":
        parts = [("total_liabilities_and_equity", liabilities_and_equity), ("total_equity", equity)]
        subtract = equity.value  # type: ignore[union-attr]
    else:
        attributable, minorities = by_line.get("equity_attrib"), by_line.get("minorities_bs")
        for name, part in (("equity_attrib", attributable), ("minorities_bs", minorities)):
            if _state(part) == "unusable":
                return _refused("total_liabilities", template, f"component_unusable:{name}")
        if _state(attributable) != "ok":
            return None
        parts = [("total_liabilities_and_equity", liabilities_and_equity),
                 ("equity_attrib", attributable)]
        subtract = attributable.value  # type: ignore[union-attr]
        if _state(minorities) == "ok":
            parts.append(("minorities_bs", minorities))
            subtract += minorities.value  # type: ignore[union-attr, operator]
    temporary = by_line.get("temporary_equity")  # outside the equity, yet not a liability
    if _state(temporary) == "unusable":
        return _refused("total_liabilities", template, "component_unusable:temporary_equity")
    if _state(temporary) == "ok":
        parts.append(("temporary_equity", temporary))  # type: ignore[arg-type]
        subtract += temporary.value  # type: ignore[union-attr, operator]
    value = liabilities_and_equity.value - subtract  # type: ignore[union-attr, operator]
    if value < 0:
        return _refused("total_liabilities", template, "contradiction:negative_total_liabilities")
    return _build("total_liabilities", parts, _LIABILITIES_HOW, value)


def _net_profit(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    attributable, minorities = by_line.get("net_profit_attrib"), by_line.get("minorities_pl")
    if _state(attributable) == "absent" or _state(minorities) == "absent":
        return None  # without the minorities' share it is not known whether it is zero or missing
    for name, part in (("net_profit_attrib", attributable), ("minorities_pl", minorities)):
        if _state(part) == "unusable":
            return _refused("net_profit", template, f"component_unusable:{name}")
    parts = [("net_profit_attrib", attributable), ("minorities_pl", minorities)]
    return _build("net_profit", parts, _NET_PROFIT_HOW,
                  attributable.value + minorities.value)  # type: ignore[union-attr, operator]


def _gross_profit(by_line: dict[str, Fact], template: Fact) -> Fact | None:
    revenue, cost = by_line.get("revenue"), by_line.get("cost_of_sales")
    if _state(revenue) == "absent" or _state(cost) == "absent":
        return None
    for name, part in (("revenue", revenue), ("cost_of_sales", cost)):
        if _state(part) == "unusable":
            return _refused("gross_profit", template, f"component_unusable:{name}")
    if (revenue.detail or {}).get("candidate_note") == RENTS_NOTE:  # type: ignore[union-attr]
        return _refused("gross_profit", template, GROSS_OVER_RENTS)
    return _build("gross_profit", [("revenue", revenue), ("cost_of_sales", cost)],  # type: ignore[list-item]
                  _GROSS_PROFIT_HOW, revenue.value - cost.value)  # type: ignore[union-attr, operator]


def derive(facts: Iterable[Fact], elsewhere: Iterable[Fact] = ()) -> list[Fact]:
    """The same facts with the derivable gaps filled in. A period is one group (its start and
    end), so annual and interim figures, balances and flows are derived apart. ``elsewhere`` are
    the facts of the other list (annual for interim and the reverse): they only tell which lines
    the filer tags, never become part of a sum."""
    facts = list(facts)
    groups: dict[tuple[bool, str | None, str], dict[str, Fact]] = {}
    for f in facts:
        groups.setdefault((Flag.INTERIM in f.flags, f.period_start, f.period_end), {})[
            f.line_item] = f

    tagged = {f.line_item for f in [*facts, *elsewhere]  # tagged in some period: absent is a gap
              if _state(f) != "absent"}

    made: dict[tuple[bool, str | None, str, str], Fact] = {}
    for (interim, start, end), by_line in groups.items():
        template = next(iter(by_line.values()))
        for line, build in (("st_debt", lambda b, t=template: _short_term_debt(b, t, tagged)),
                            ("total_liabilities", lambda b, t=template: _total_liabilities(b, t)),
                            ("net_profit", lambda b, t=template: _net_profit(b, t)),
                            ("gross_profit", lambda b, t=template: _gross_profit(b, t))):
            if not _needs(by_line.get(line)):
                continue
            undated = groups.get((interim, None, end), {}).get(line)
            if start is not None and undated is not None and not (_needs(undated) or _gap(undated)):
                continue  # the engine never fills a no-mapping, a currency gap or a conflict
            derived = build(by_line)
            if derived is None:
                continue
            made[(interim, start, end, line)] = derived

    out: list[Fact] = []
    placed: set[tuple[bool, str | None, str, str]] = set()
    derived_lines = {(interim, end, line) for interim, _, end, line in made}
    for f in facts:
        key = (Flag.INTERIM in f.flags, f.period_start, f.period_end, f.line_item)
        if key in made:
            out.append(made[key])
            placed.add(key)
        elif _gap(f) and (key[0], f.period_end, f.line_item) in derived_lines:
            # the gap of a flow has no start date: the derived figure replaces it, also the one
            # of a year before the first filing (its comparatives can still give the components)
            continue
        else:
            out.append(f)
    out.extend(fact for key, fact in made.items() if key not in placed)
    return out
