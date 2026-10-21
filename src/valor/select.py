"""Choose one value for a chart line and period out of what the filings report.

Two questions, answered separately. *Which concept?* The candidates of a chart line are ranked:
the highest-ranked concept the filings tag for the period is used, and a lower-ranked one with a
different value is a different measure (Walmart's ``Revenues`` includes membership income;
``RevenueFromContractWithCustomerExcludingAssessedTax`` does not), listed in ``shadowed`` and never
dropped silently. Only concepts of EQUAL rank disagreeing are a conflict. *Which filing?* The
latest one wins; the earlier values are the history of a restatement, and only filings of the
same standing disagreeing with each other are a conflict.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.numbers import same_value

OK, RESTATED, CONFLICT = "ok", "restated", "conflict"
LOWER_RANK, OLDER_FILING = "lower_rank", "older_filing"


@dataclass(frozen=True)
class Obs:
    """One value of one concept for one period, as reported by one filing (sign applied)."""

    concept: str
    value: Decimal
    accession: str
    filed: date
    start: date | None = None
    amendment: bool = False  # a 10-K/A: supersedes the filing it amends, filed the same day or later


@dataclass(frozen=True)
class Resolved:
    """What one concept says about one period across every filing that reports it."""

    status: str  # ok | restated | conflict
    latest: Obs
    original: Obs  # earliest report; differs from latest only when restated
    distinct: int
    values: tuple[Obs, ...] = ()  # the first report of each distinct value, oldest first


@dataclass(frozen=True)
class Selection:
    status: str  # ok | restated | conflict
    chosen: Obs | None = None
    original: Obs | None = None
    candidate: Candidate | None = None
    reason: str | None = None
    alternatives: list[dict[str, str]] = field(default_factory=list)
    # Every distinct value the period has had, oldest first (a restatement chain): value, document.
    history: list[dict[str, str]] = field(default_factory=list)
    # Other concepts reported for the period with a different value: concept, value, document, why.
    shadowed: list[dict[str, str]] = field(default_factory=list)


def _clusters(ordered: list[Obs]) -> list[Obs]:
    """The first observation of each distinct value (beyond rounding), oldest first."""
    firsts: list[Obs] = []
    for obs in ordered:
        if not any(same_value(obs.value, c.value) for c in firsts):
            firsts.append(obs)
    return firsts


def _when(obs: Obs) -> tuple[date, bool, str]:
    return obs.filed, obs.amendment, obs.accession


def _standing(obs: Obs) -> tuple[date, bool]:
    """Two filings have the same standing when they were filed the same day and are both
    originals or both amendments: neither supersedes the other."""
    return obs.filed, obs.amendment


def resolve_filings(observations: list[Obs]) -> Resolved:
    """The same concept and period in several filings: the latest filing wins.

    Successive restatements (A in the first report, B in the next, C in the one after) are
    ``restated`` with the whole chain kept: each later filing corrects the earlier one. A conflict
    needs filings of the SAME standing (same day, both originals or both amendments) giving
    different values: nothing then says which is the right one.
    """
    ordered = sorted(observations, key=_when)
    latest, original = ordered[-1], ordered[0]
    firsts = _clusters(ordered)
    same_standing = _clusters([o for o in ordered if _standing(o) == _standing(latest)])
    if len(same_standing) >= 2:
        return Resolved(CONFLICT, latest, original, len(same_standing), tuple(same_standing))
    if len(firsts) >= 2:
        return Resolved(RESTATED, latest, original, len(firsts), tuple(firsts))
    return Resolved(OK, latest, original, 1, tuple(firsts))


def split_gated(
    per_candidate: list[tuple[Candidate, list[Obs]]], tagged_in: Callable[[str, str], bool],
) -> tuple[list[tuple[Candidate, list[Obs]]], list[dict[str, str]]]:
    """Apply the candidates' conditions (``unless_tagged``) against the newest filing reporting
    the period. ``tagged_in(gate_concept, accession)`` says whether a concept is tagged for the
    period in that filing. Returns the usable candidates and a trace of every value a condition
    left out (so a figure never loses a reported number without saying so)."""
    seen = [o for _, obs in per_candidate for o in obs]
    if not seen:
        return per_candidate, []
    newest = max(seen, key=_when).accession
    usable: list[tuple[Candidate, list[Obs]]] = []
    left_out: list[dict[str, str]] = []
    for cand, obs in per_candidate:
        gate = next((g for g in cand.unless_tagged if tagged_in(g, newest)), None)
        if gate is None:
            usable.append((cand, obs))
        elif obs:
            left_out.append(_entry(max(obs, key=_when), f"gate:{gate}"))
    return usable, left_out


def _entry(obs: Obs, why: str) -> dict[str, str]:
    return {"concept": obs.concept, "value": str(obs.value), "document": obs.accession,
            "why": why}


def select_value(per_candidate: list[tuple[Candidate, list[Obs]]]) -> Selection | None:
    """Pick among ranked candidate concepts. None when nothing is reported.

    Of the concepts the newest filing reports, the highest rank wins; equal ranks with different
    values are a conflict. A concept whose last report is in an OLDER filing was superseded (a
    concept change between years): its reports are history, folded into the restatement check of
    the chosen one, never a rival, unless the same filing also reported the chosen concept (then
    it was a different measure all along and is listed as shadowed).
    """
    resolved = [(c, resolve_filings(obs), obs) for c, obs in per_candidate if obs]
    if not resolved:
        return None
    newest = max(_standing(r.latest) for _, r, _ in resolved)
    current = [(c, r, o) for c, r, o in resolved if _standing(r.latest) == newest]
    older = [(c, r, o) for c, r, o in resolved if _standing(r.latest) != newest]
    best = min(c.rank for c, _, _ in current)
    top = [(c, r, o) for c, r, o in current if c.rank == best]
    for cand, res, _ in top:
        if res.status == CONFLICT:
            return Selection(CONFLICT, reason=f"conflict:filings:{cand.concept}",
                             alternatives=_history(res))
    chosen_cand, chosen_res, chosen_obs = top[0]
    if any(not same_value(chosen_res.latest.value, res.latest.value) for _, res, _ in top[1:]):
        return Selection(CONFLICT, reason="conflict:concepts",
                         alternatives=_alternatives([(c, r) for c, r, _ in top]))

    shadowed = [_entry(r.latest, LOWER_RANK) for c, r, _ in current
                if c.rank > best and not same_value(r.latest.value, chosen_res.latest.value)]
    own = {o.accession for o in chosen_obs}
    superseded: list[Obs] = []
    for _, res, obs in older:
        folded = [o for o in obs if o.accession not in own]
        superseded.extend(folded)
        if len(folded) < len(obs) and not same_value(res.latest.value, chosen_res.latest.value):
            shadowed.append(_entry(res.latest, OLDER_FILING))  # reported beside the chosen one
    final = chosen_res
    if superseded:  # fold the superseded concepts' reports into the history of the chosen one
        final = resolve_filings(chosen_obs + superseded)
        if final.status == CONFLICT:
            return Selection(CONFLICT, reason=f"conflict:filings:{chosen_cand.concept}",
                             alternatives=_history(final))
    return Selection(final.status, chosen=final.latest, original=final.original,
                     candidate=chosen_cand, shadowed=shadowed,
                     history=_history(final) if final.status == RESTATED else [])


def _history(res: Resolved) -> list[dict[str, str]]:
    """Every distinct value of a period, with the concept and filing that first reported it."""
    return [{"concept": o.concept, "value": str(o.value), "document": o.accession}
            for o in res.values]


def _alternatives(resolved: list[tuple[Candidate, Resolved]]) -> list[dict[str, str]]:
    return [{"concept": c.concept, "value": str(r.latest.value), "document": r.latest.accession}
            for c, r in resolved]
