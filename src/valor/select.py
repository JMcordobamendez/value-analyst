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
LOWER_RANK, OLDER_FILING, OVERRIDDEN = "lower_rank", "older_filing", "overridden"
PART_OF_TOTAL = "part_of_total"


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


def _when(obs: Obs) -> tuple[date, bool, str, str]:
    return obs.filed, obs.amendment, obs.accession, obs.concept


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
    per_candidate: list[tuple[Candidate, list[Obs]]], tagged_in: Callable[..., bool],
) -> tuple[list[tuple[Candidate, list[Obs]]], list[dict[str, str]]]:
    """Apply the candidates' conditions (``unless_tagged``) against the newest filing reporting
    the period. ``tagged_in(gate_concept, accession)`` says whether a concept is tagged for the
    period in that filing; for a ``part`` candidate it is asked for a value other than zero
    (``nonzero``). A ``part`` candidate is also left out where any filing tags a better-ranked
    concept, however old: a part never displaces the whole. Returns the usable candidates and a
    trace of every value left out (so a figure never loses a reported number without saying so)."""
    seen = [o for _, obs in per_candidate for o in obs]
    if not seen:
        return per_candidate, []
    newest = max(seen, key=_when).accession
    usable: list[tuple[Candidate, list[Obs]]] = []
    left_out: list[dict[str, str]] = []
    for cand, obs in per_candidate:
        asked = {"nonzero": True} if cand.part else {}
        gate = next((g for g in cand.unless_tagged if tagged_in(g, newest, **asked)), None)
        whole = [o for c, found in per_candidate if c.rank < cand.rank for o in found] if cand.part else []
        if gate is None and not whole:
            usable.append((cand, obs))
        elif obs:
            latest = max(obs, key=_when)
            if gate is not None:
                left_out.append(_entry(latest, f"gate:{gate}"))
            elif not any(same_value(latest.value, o.value) for o in whole):
                left_out.append(_entry(latest, PART_OF_TOTAL))
    return usable, left_out


def _entry(obs: Obs, why: str) -> dict[str, str]:
    return {"concept": obs.concept, "value": str(obs.value), "document": obs.accession,
            "why": why}


def select_value(per_candidate: list[tuple[Candidate, list[Obs]]]) -> Selection | None:
    """Pick among ranked candidate concepts. None when nothing is reported.

    An override (rank < 0) is always in force when its concept is reported for the period in ANY
    filing: whatever the newest filing says under other concepts is listed as ``overridden``.
    Otherwise, of the concepts the newest filing reports, the highest rank wins; equal ranks with
    different values are a conflict, equal ranks that agree pool their reports into one chain.
    A concept whose last report is in an OLDER filing was superseded (a concept change between
    years): in each old filing only its best-ranked concepts are history of the chosen one, folded
    into its restatement check; the others (a different measure reported beside it) are listed as
    ``older_filing``, and so is any concept of ANOTHER rank that some filing reported BESIDE the
    chosen one (a different measure all along: never history, however old its other reports), or
    a same-rank one that disagrees with it in a filing they share (tied synonyms that agree where
    they overlap stay in the chain). A concept can therefore be in both ``history`` and
    ``shadowed`` when the verdict differs between filings. The best rank of
    an old filing counts every other concept it tagged, current rivals included, and concepts of
    that rank that disagree there are listed, not folded.

    ``shadowed`` lists one value per concept, its newest, by design. Two overrides of different
    keys on the same line may give ``conflict:concepts``: conservative, and visible.
    """
    resolved = [(c, resolve_filings(obs), obs) for c, obs in per_candidate if obs]
    if not resolved:
        return None
    overrides = [x for x in resolved if x[0].rank < 0]
    if overrides:
        best = min(c.rank for c, _, _ in overrides)
        top = [x for x in overrides if x[0].rank == best]
        rivals = [x for x in resolved if not any(x is t for t in top)]
        older: list[tuple[Candidate, Resolved, list[Obs]]] = []
        rival_why = OVERRIDDEN
    else:
        newest = max(_standing(r.latest) for _, r, _ in resolved)
        current = [x for x in resolved if _standing(x[1].latest) == newest]
        older = [x for x in resolved if _standing(x[1].latest) != newest]
        best = min(c.rank for c, _, _ in current)
        top = [x for x in current if x[0].rank == best]
        rivals = [x for x in current if x[0].rank > best]
        rival_why = LOWER_RANK
    top.sort(key=lambda x: x[0].concept)  # the outcome must not depend on the input order
    for cand, res, _ in top:
        if res.status == CONFLICT:
            return Selection(CONFLICT, reason=f"conflict:filings:{cand.concept}",
                             alternatives=_history(res))
    if any(not same_value(top[0][1].latest.value, res.latest.value) for _, res, _ in top[1:]):
        return Selection(CONFLICT, reason="conflict:concepts",
                         alternatives=_alternatives([(c, r) for c, r, _ in top]))

    own = {o.accession for _, _, obs in top for o in obs}
    rank_in: dict[str, int] = {}  # best rank among the other concepts each filing tagged
    for c, _, obs in [*older, *rivals]:
        for o in obs:
            rank_in[o.accession] = min(rank_in.get(o.accession, c.rank), c.rank)
    listed: dict[int, list[Obs]] = {}  # abandoned concept -> reports kept out of the history
    by_filing: dict[str, list[tuple[int, Obs]]] = {}
    for i, (c, _, obs) in enumerate(older):
        beside = any(o.accession in own for o in obs)
        clash = any(o.accession == t.accession and not same_value(o.value, t.value)
                    for o in obs for _, _, t_obs in top for t in t_obs)
        if (beside and c.rank != best) or clash:  # another measure, not an earlier version
            listed[i] = list(obs)
            continue
        for o in obs:
            if c.rank == rank_in[o.accession]:
                by_filing.setdefault(o.accession, []).append((i, o))
            else:
                listed.setdefault(i, []).append(o)
    superseded: list[Obs] = []
    for entries in by_filing.values():  # per old filing, only its best-ranked concepts are history
        if len(_clusters(sorted((o for _, o in entries), key=_when))) > 1:  # and only if they agree
            for i, o in entries:
                listed.setdefault(i, []).append(o)
        else:
            superseded.extend(o for _, o in entries)

    final = resolve_filings([o for _, _, obs in top for o in obs] + superseded)
    if final.status == CONFLICT:  # tied reports that agree pairwise but not all together
        return Selection(CONFLICT, reason="conflict:concepts", alternatives=_history(final))
    chosen_cand = next((c for c, _, _ in top if c.concept == final.latest.concept), top[0][0])
    shadowed = [_entry(r.latest, rival_why) for _, r, _ in rivals
                if not same_value(r.latest.value, final.latest.value)]
    for obs in listed.values():
        newest_listed = max(obs, key=_when)
        if not same_value(newest_listed.value, final.latest.value):
            shadowed.append(_entry(newest_listed, OLDER_FILING))
    shadowed.sort(key=lambda e: (e["concept"], e["document"]))
    return Selection(final.status, chosen=final.latest, original=final.original,
                     candidate=chosen_cand, shadowed=shadowed,
                     history=_history(final) if final.status == RESTATED else [])


def _history(res: Resolved) -> list[dict[str, str]]:
    """Every distinct value of a period, with the concept and filing that first reported it."""
    return [{"concept": o.concept, "value": str(o.value), "document": o.accession}
            for o in res.values]


def _alternatives(resolved: list[tuple[Candidate, Resolved]]) -> list[dict[str, str]]:
    return [{"concept": c.concept, "value": str(r.latest.value), "document": r.latest.accession}
            for c, r in sorted(resolved, key=lambda x: x[0].concept)]
