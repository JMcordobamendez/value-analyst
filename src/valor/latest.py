"""The latest period: the most recent interim report after the last annual one.

Pure: it takes the stored annual and interim facts, the latest stored quote and the stored
exchange rates, and returns a JSON-ready dict. Interim figures are never mixed into the 10-year
series (they come from ``Store.facts(..., interim=True)``) and nothing here is annualised: a
quarter is the reported one or the difference of two year-to-date figures of the same basis, and
the last twelve months are the last fiscal year plus the current year-to-date minus the prior
one, only when all three come on the same basis. Everything that cannot be had says why.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

from valor.analysis import AnalysisError, xbrl_lag_warnings
from valor.calc import Grid, NotMeaningful, Val, assumed_zero, calc, div, from_fact, missing
from valor.chart import RENTS_NOTE, Chart, Mapping
from valor.debtsigns import (
    CARRIED_KEY,
    DETAIL_KEY,
    LEASE_LINES,
    NOTE_KEY,
    OTHER_DEBT_NOTE,
    TOTALS_KEY,
)
from valor.fx import FxBook
from valor.integrity import check_integrity
from valor.kinds import RuleOut
from valor.kinds import spec as kind_spec
from valor.metrics import blocks, equity, ratios
from valor.metrics import market as mk
from valor.metrics.blocks import DEBT_LINES
from valor.metrics.capex import CAPEX_DOUBLE_COUNT, double_counts
from valor.metrics.real_estate import rule_out_lines
from valor.model import GROSS_OVER_RENTS, NOT_TAGGED, Fact, Flag, Source, Status
from valor.realestate import Kind, kind_in
from valor.store import Company, QuoteRow

NO_INTERIM = "no interim report after the last annual report"
# a property company: its half-year reports are PDFs the store never had, so «none» would be a claim
NO_INTERIM_STORED = f"{NO_INTERIM} is stored"
NOT_REPORTED = "not_reported_in_period"
# a flow that does not say how many months it covers (data stored by an older version): the reason
# tells the reader the way out
NO_LENGTH = "period_length_unknown: run valor fetch again (data stored by an older version)"
QUARTER = 3  # months
YEAR = timedelta(days=365)
QUARTER_DAYS = timedelta(days=91)
SAME_PERIOD_DAYS = 7  # a 52/53-week year moves its period ends by up to a week
PREVIOUS_QUARTER_DAYS = 10
FOLLOWS_DAYS = 7  # the year-to-date starts the day after the last balance sheet date, give or take
FLOWS = ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo")
# The key under which one interim period is run through the annual functions. It never shows: the
# names, reasons and inputs that carry it are relabelled ``interim`` on the way out.
SYNTHETIC_YEAR = 9999
INTERIM_LABEL = "interim"
# Closing cash of the previous year is not among the interim figures: not run, and said so.
NEVER_CHECKED = "cf_cash_roll"
DEBT_UNTAGGED = "debt_untagged_in_interim"
LEASES_UNTAGGED = "lease_untagged_in_interim"
MIXED_SOURCES = "ltm:mixed_sources"  # a last-twelve-months figure whose pieces come from two sources


def _interim(val: Val) -> Val:
    return replace(val, flags=val.flags | {Flag.INTERIM})


def _relabel(value: Any) -> Any:
    """The internal year is not a fiscal year: ``cash@9999`` is read as ``cash@interim``."""
    if isinstance(value, str):
        return value.replace(f"@{SYNTHETIC_YEAR}", f"@{INTERIM_LABEL}").replace(
            f" ({SYNTHETIC_YEAR})", f" ({INTERIM_LABEL})")
    if isinstance(value, dict):
        return {k: _relabel(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_relabel(v) for v in value]
    return value


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _piece(fact: Fact, role: str, name: str | None = None) -> Val:
    """A stored figure whose input label names the piece (``revenue@ytd2022``), never a bare
    ``revenue@2022`` that would read as the fiscal year."""
    val = from_fact(fact, name)
    if not val.inputs:
        return val
    own = {"derived": fact.detail["derived"]} if "derived" in (fact.detail or {}) else {}
    return replace(val, inputs=(f"{fact.line_item}@{role}{fact.fiscal_year}",),
                   detail={"sources": [_source(fact)], **own})  # the line itself keeps its derivation


def _source(fact: Fact) -> dict[str, Any]:
    return {"document": fact.document,
            "period": {"start": fact.period_start, "end": fact.period_end}}


def _sorted_sources(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each report and period once, the oldest end first."""
    unique = {(s["document"], s["period"]["start"], s["period"]["end"]): s for s in sources}
    return sorted(unique.values(), key=lambda s: (
        s["period"]["end"], s["period"]["start"] or "", s["document"] or ""))


def _sources_of(*vals: Val) -> dict[str, Any] | None:
    """The detail of a figure built from other figures: the union of what they come from."""
    found = _sorted_sources([s for v in vals for s in v.detail.get("sources", ())])
    return {"sources": found} if found else None


class Index:
    """The interim flows by line and length in months."""

    def __init__(self, facts: list[Fact]):
        self.flows: dict[tuple[str, int], list[Fact]] = defaultdict(list)
        self.nameless: dict[str, list[Fact]] = defaultdict(list)  # flows with no length: unplaceable
        for f in facts:
            if f.period_start is None:
                continue
            if "months" in f.detail:
                self.flows[(f.line_item, f.detail["months"])].append(f)
            else:
                self.nameless[f.line_item].append(f)

    def unplaced(self, line: str, target: date, tolerance: int) -> bool:
        """Is there a flow of this line near the period whose length nobody gave?"""
        return any(abs((_day(f.period_end) - target).days) <= tolerance
                   for f in self.nameless.get(line, []))

    def near(self, line: str, months: int, target: date, tolerance: int) -> Fact | None:
        found = [f for f in self.flows.get((line, months), [])
                 if abs((_day(f.period_end) - target).days) <= tolerance]
        return min(found, key=lambda f: abs((_day(f.period_end) - target).days)) if found else None


def _basis_difference(a: Fact, b: Fact) -> str | None:
    """Why two pieces of one last-twelve-months figure are not on one basis. A PDF figure has no concept
    (and a derived one no component concepts) to compare: where either piece is a PDF figure the line is
    the same by construction, and what still has to agree is the unit (the currency) and, in
    ``ltm_line``, the basis events."""
    if len({(f.detail or {}).get("candidate_note") == RENTS_NOTE for f in (a, b)}) > 1:
        return "rents"  # one piece is the rents and another the revenue of the report
    pdf = Source.PDF in (a.source, b.source)
    if not pdf and a.concept != b.concept:
        return f"concept:{a.concept}!={b.concept}"
    if a.unit != b.unit:
        return f"unit:{a.unit}!={b.unit}"
    if pdf:
        return None
    # a derived figure has no concept of its own (both None above): its basis is its components'
    mine = (a.detail or {}).get("component_concepts")  # ``detail`` is None on a hand-built fact
    theirs = (b.detail or {}).get("component_concepts")
    if mine == theirs:
        return None
    if mine is None or theirs is None:  # recorded before the components were kept: cannot be told
        return "components:not_recorded"
    for name in sorted(mine.keys() | theirs.keys()):
        if mine.get(name) != theirs.get(name):
            return f"component:{name}:{mine.get(name)}!={theirs.get(name)}"
    return None


class Slice:
    """One column: the standalone quarter or the year-to-date, of this year or of the last."""

    def __init__(self, ix: Index, kind: str, side: str, end: date, ytd: int):
        self.ix, self.kind, self.side, self.ytd = ix, kind, side, ytd
        self.months = QUARTER if kind == "quarter" else ytd
        self.end = end - YEAR if side == "prior" else end
        self.tolerance = SAME_PERIOD_DAYS if side == "prior" else 0
        self.role = ("prior_" if side == "prior" else "") + ("q" if kind == "quarter" else "ytd")

    def fact(self, line: str) -> Fact | None:
        return self.ix.near(line, self.months, self.end, self.tolerance)

    def concepts(self, line: str) -> list[str | None]:
        """The concepts the figure of a line is read from: its own fact, or the two year-to-date
        facts a derived quarter is the difference of."""
        found = [self.fact(line)]
        if found[0] is None and self.kind == "quarter" and self.ytd > QUARTER:
            found = list(self._pair(line))
        return [f.concept for f in found if f is not None]

    def _pair(self, line: str) -> tuple[Fact | None, Fact | None]:
        """The two year-to-date facts a derived quarter is the difference of."""
        return (self.ix.near(line, self.ytd, self.end, self.tolerance),
                self.ix.near(line, self.ytd - QUARTER, self.end - QUARTER_DAYS,
                             PREVIOUS_QUARTER_DAYS))

    def get(self, line: str) -> Val:
        name = f"{line}[{self.kind}:{self.side}]"
        found = self.fact(line)
        if found is not None:
            return _piece(found, self.role, name)
        if self.kind == "quarter" and self.ytd > QUARTER:
            return self._derived(line, name)
        return missing(name, self._absent(line))

    def _absent(self, line: str) -> str:
        return NO_LENGTH if self.ix.unplaced(line, self.end, self.tolerance) else NOT_REPORTED

    def _derived(self, line: str, name: str) -> Val:
        """The quarter as year-to-date minus the previous year-to-date, on one basis only."""
        whole, part = self._pair(line)
        if whole is None:
            return missing(name, self._absent(line))
        if part is None:
            return missing(name, f"derived_needs:{self.ytd - QUARTER}_months_to_date")
        role = ("prior_" if self.side == "prior" else "") + "ytd"
        if whole.value is not None and part.value is not None:  # a null names its own reason
            why = _basis_difference(whole, part)
            if why is None and whole.period_start != part.period_start:
                why = "period_start"
            if why:
                return missing(name, f"derived_basis_differs:{why}")
        return calc(name, lambda a, b: a - b, _piece(whole, role), _piece(part, f"{role}_before"),
                    notes=[f"derived:{self.ytd}m-{self.ytd - QUARTER}m"],
                    detail={"sources": _sorted_sources([_source(whole), _source(part)])})

    def described(self) -> dict[str, Any]:
        """The period as the filings give it (the real dates, not the nominal ones)."""
        found = next((f for line in FLOWS if (f := self.fact(line)) is not None), None)
        if found is None:  # the current period is the report's own; a prior one not found is unknown
            end = self.end.isoformat() if self.side == "current" else None
            return {"months": self.months, "end": end, "start": None}
        return {"months": self.months, "end": found.period_end, "start": found.period_start}


def _optional(val: Val) -> Val:
    """A line the period does not report is none, as in the annual series (``Grid.opt``)."""
    return assumed_zero(val.name, val.name) if val.reason == NOT_REPORTED else val


def capex(s: Slice) -> Val:
    ppe, intangibles = s.get("capex_ppe"), _optional(s.get("capex_intangibles"))
    if double_counts(s.concepts("capex_ppe"), intangibles):  # as in metrics.capex.total_capex
        return missing(f"capex[{s.kind}:{s.side}]", CAPEX_DOUBLE_COUNT)
    return calc(f"capex[{s.kind}:{s.side}]", lambda ppe, intangibles: -ppe - intangibles,
                ppe, intangibles, detail=_sources_of(ppe, intangibles))


def fcf_before_split(s: Slice) -> Val:
    cfo, spent = s.get("cfo"), capex(s)
    return calc(f"fcf_before_split[{s.kind}:{s.side}]", lambda cfo, spent: cfo - spent, cfo, spent,
                detail=_sources_of(cfo, spent))


def _margin(name: str, part: Val, revenue: Val) -> Val:
    return calc(name, lambda a, b: div(a, b, "revenue"), part, revenue)


def figures(s: Slice) -> dict[str, Val]:
    out = {line: s.get(line) for line in FLOWS}
    out["capex"], out["fcf_before_split"] = capex(s), fcf_before_split(s)
    return out


def margins(s: Slice, shown: dict[str, Val]) -> dict[str, Val]:
    out = {f"{line}_margin": _margin(f"{line}_margin[{s.kind}:{s.side}]", shown[line], shown["revenue"])
           for line in ("gross_profit", "ebit", "net_profit_attrib")}
    if RENTS_NOTE in shown["revenue"].notes:  # as ``returns.gross_margin``
        out["gross_profit_margin"] = missing(out["gross_profit_margin"].name, GROSS_OVER_RENTS)
    return out


def _change(name: str, current: Val, prior: Val) -> Val:
    return calc(f"{name}_change", lambda c, p: div(c - p, p, f"{name}_prior"), current, prior)


def comparison(current: Slice, prior: Slice) -> dict[str, Any]:
    now, before = figures(current), figures(prior)
    lines = {k: {"current": now[k].as_dict(), "prior": before[k].as_dict(),
                 "change": _change(k, now[k], before[k]).as_dict()} for k in now}
    ratio_now, ratio_before = margins(current, now), margins(prior, before)
    lines.update({k: {"current": ratio_now[k].as_dict(), "prior": ratio_before[k].as_dict()}
                  for k in ratio_now})
    return {"period": current.described(), "prior_period": prior.described(), "lines": lines}


def _ltm_period(current: Slice, prior: Slice) -> dict[str, Any]:
    before = prior.described()["end"]
    start = (_day(before) + timedelta(days=1)).isoformat() if before else None
    return {"start": start, "end": current.described()["end"]}


def ltm_line(line: str, annual: Fact | None, annual_val: Val, current: Slice, prior: Slice,
             events: list[dict[str, Any]], fiscal_year: int, follows: str | None,
             optional: bool = False) -> Val:
    """Last fiscal year + current year-to-date - prior year-to-date, or the reason it cannot be
    had. A line the filer does not report anywhere (``optional``) is none, as in the annual series.
    A figure stored without a value keeps its own reason (a conflict, an unmapped concept)."""
    name = f"{line}[ltm]"
    now, before = current.fact(line), prior.fact(line)
    pieces = [("last_fiscal_year", annual), ("year_to_date", now), ("prior_year_to_date", before)]
    present = [f for _, f in pieces if f is not None]
    if optional and not present:
        if any(s.ix.unplaced(line, s.end, s.tolerance) for s in (current, prior)):
            return missing(name, NO_LENGTH)  # the line has a figure whose length is unknown: not a zero
        return assumed_zero(name, name)
    if follows:
        return missing(name, follows)
    if len(present) < 3:  # one or two pieces: the others are not zero, they are unknown
        absent = ",".join(label for label, f in pieces if f is None)
        return missing(name, f"ltm_needs:{absent}")
    valued = [f for f in present if f.value is not None]
    for other in valued[1:]:
        if why := _basis_difference(valued[0], other):
            return missing(name, f"ltm_basis_differs:{why}")
    for event in events:
        if event["first_fiscal_year"] == fiscal_year and line in event["lines"]:
            return missing(name, f"ltm_basis_differs:basis_break:{event['id']}")
    year = replace(annual_val, inputs=(f"{line}@fy{annual.fiscal_year}",)
                   if annual_val.inputs else ())
    detail: dict[str, Any] = {"sources": _sorted_sources([_source(f) for f in present])}
    notes = ["ltm:fy+ytd-prior_ytd"]
    kinds = sorted({str(f.source) for f in present})
    if len(kinds) > 1:  # an ESEF year and PDF half-years: one figure from two sources, and it says so
        notes.append(MIXED_SOURCES)
        detail["mixed_sources"] = kinds
    return calc(name, lambda fy, ytd, before_ytd: fy + ytd - before_ytd, year,
                _piece(now, "ytd"), _piece(before, "prior_ytd"), notes=notes, detail=detail)


def _rekeyed(facts: list[Fact]) -> list[Fact]:
    return [replace(f, fiscal_year=SYNTHETIC_YEAR,
                    flags=tuple(x for x in f.flags if x != Flag.INTERIM)) for f in facts]


def _say_derived(detail: str, derived: set[str]) -> str:
    """``missing input: gross_profit (interim)`` for a line left out because it is derived reads
    ``derived, not read: gross_profit``: the figure is there, it just proves nothing."""
    head = "missing input: "
    if not detail.startswith(head):
        return detail
    entries = detail[len(head):].split(", ")
    lines = [entry.split(" (")[0] for entry in entries]
    parts = [head + ", ".join(e for e, ln in zip(entries, lines, strict=True) if ln not in derived)
             ] if any(ln not in derived for ln in lines) else []
    if any(ln in derived for ln in lines):
        parts.append("derived, not read: " + ", ".join(ln for ln in lines if ln in derived))
    return "; ".join(parts)


def check_period(name: str, facts: list[Fact], chart: Chart, mapping: Mapping
                 ) -> tuple[dict[int, Fact], list[dict[str, Any]]]:
    """The accounting identities of one interim period; a statement that fails marks its
    figures ``official_inconsistent`` exactly as in the annual series. A derived figure is an
    identity written the other way round, so it never takes part in the outcomes (it would pass
    by construction); it is still marked with the rest of its statement when that fails."""
    marked, _ = check_integrity(_rekeyed(facts), chart, mapping)
    # an official figure of a failing statement is marked inconsistent; a PDF one goes to quarantine
    # (no value, its reason: ``integrity.PDF_IDENTITY_FAILED``)
    swap = {id(f): replace(f, status=m.status, value=m.value, reason=m.reason,
                           detail={**f.detail, **m.detail})
            for f, m in zip(facts, marked, strict=True) if m.status != f.status}
    _, results = check_integrity(_rekeyed([f for f in facts if "derived" not in f.detail]),
                                 chart, mapping)
    derived = {f.line_item for f in facts if "derived" in f.detail}
    return swap, [_relabel({"period": name, "identity": r.identity, "outcome": r.outcome,
                            "detail": _say_derived(r.detail, derived)}) for r in results
                           if r.identity != NEVER_CHECKED]


def _carry_lease_gap(rows: list[Fact], last_year: dict[str, Fact], chart: Chart,
                     record: dict[str, Any] | None = None) -> list[Fact]:
    """``rows`` of an interim balance sheet, with a lease gap on them while they tag no lease line: a silent
    interim must not read as no leases. The gap is the one of the last fiscal year or, where that year gave
    leases above zero and the interim has no sign of its own, that the interim does not tag them."""
    present = {f.line_item: f for f in rows}
    if any(line in present and present[line].reason != NOT_TAGGED for line in LEASE_LINES):
        return rows
    printed = {SYNTHETIC_YEAR: {blocks.TOTAL_LEASES: record}} if record else None
    annual = Grid(_rekeyed(list(last_year.values())), chart=chart, printed=printed)
    found = blocks.leases(annual, SYNTHETIC_YEAR)  # a total recorded from the page goes before the tags
    if (gap := blocks.unread_leases(annual, SYNTHETIC_YEAR)) and found.value is None:
        why = gap.reason
    elif found.reason == blocks.TOTAL_LEASES_NO_AMOUNT:
        why = found.reason
    elif ((found.value or 0) > 0
          and blocks.unread_leases(Grid(_rekeyed(rows), chart=chart), SYNTHETIC_YEAR) is None):
        why = f"missing_input:lease_noncurrent@{SYNTHETIC_YEAR}({LEASES_UNTAGGED})"
    else:
        return rows
    row = present.get("lease_noncurrent") or Fact(
        rows[0].company_id, "lease_noncurrent", rows[0].fiscal_year, rows[0].period_end, Source.SEC_XBRL,
        Status.MISSING, reason=NOT_TAGGED)
    carried = replace(row, detail={**(row.detail or {}), blocks.LEASE_CARRIED_KEY: why})
    return [*(f for f in rows if f.line_item != "lease_noncurrent"), carried]


def _balance(facts: list[Fact], end: date, chart: Chart, ytd: int,
             last_year: dict[str, Fact], kind: Kind | None = None,
             lease_record: dict[str, Any] | None = None) -> Grid | None:
    """The interim balance sheet as a grid of its own. Two things a balance sheet cannot say are
    added so that the debt is judged as in the annual series: the interest expense on debt (the
    year to date, else the last fiscal year's), so that untagged debt with interest paid is a gap;
    and a gap for each debt line when the last fiscal year tagged debt and the interim tags none."""
    at = [f for f in facts if f.period_start is None and f.period_end == end.isoformat()]
    if not at:
        return None
    extra: list[Fact] = []
    interest = next((f for f in facts if f.line_item == "interest_expense_debt"
                     and f.period_end == end.isoformat() and f.detail.get("months") == ytd),
                    None) or last_year.get("interest_expense_debt")
    # An interest read from a total of finance costs (a judgement candidate) is evidence of debt
    # interest as well: untagged debt is then a gap, not an assumed zero (see blocks.debt_interest_reported).
    if interest is not None:
        extra.append(interest)
    tagged = {f.line_item for f in at if f.line_item in DEBT_LINES and f.value is not None}
    if not tagged and any(last_year.get(line) is not None and last_year[line].value is not None
                          for line in DEBT_LINES):
        present = {f.line_item for f in at}
        extra += [Fact(at[0].company_id, line, at[0].fiscal_year, end.isoformat(), Source.SEC_XBRL,
                       Status.MISSING, reason=DEBT_UNTAGGED)
                  for line in DEBT_LINES if line not in present]
    # The interim never shows a debt the annual verdict would refuse, unless it has its own evidence (a total
    # of its date, or an override that covers it).
    lt_last = last_year.get("lt_debt")
    lt_now = next((f for f in [*at, *extra] if f.line_item == "lt_debt"), None)
    evidence = {TOTALS_KEY, "override_id"} & set((lt_now.detail or {}) if lt_now is not None else {})
    said = (lt_last.detail or {}) if lt_last is not None else {}
    if (said.get(NOTE_KEY) == OTHER_DEBT_NOTE and lt_now is not None and lt_now.value is not None
            and "override_id" in lt_now.detail and lt_now.concept == lt_last.concept):
        # the same override of a part: the debt it leaves unread does not vanish with a quarterly report
        judged = tuple(dict.fromkeys((*lt_now.flags, Flag.JUDGEMENT)))
        noted = {**lt_now.detail, NOTE_KEY: OTHER_DEBT_NOTE, DETAIL_KEY: said[DETAIL_KEY]}
        at = [replace(f, flags=judged, detail=noted) if f is lt_now else f for f in at]
    if lt_last is not None and not evidence:
        silent = lt_now is None or lt_now.value is None and lt_now.reason == NOT_TAGGED
        row = lt_now or Fact(at[0].company_id, "lt_debt", at[0].fiscal_year, end.isoformat(), Source.SEC_XBRL,
                             Status.MISSING, reason=NOT_TAGGED)
        rest = [f for f in [*at, *extra] if f is not lt_now]
        alone = Grid(_rekeyed([*rest, row]), chart=chart)
        own = blocks.unread_debt(alone, SYNTHETIC_YEAR) if silent else None
        annual = Grid(_rekeyed(list(last_year.values())), chart=chart)
        verdict = (blocks.unread_debt(annual, SYNTHETIC_YEAR)
                   or blocks.unread_short_debt(annual, SYNTHETIC_YEAR))
        why = None
        detail = lt_last.detail or {}
        if own is None and detail.get("removed"):  # the line has no mapping left: mute is a gap, never 0
            if silent:
                why = f"missing_input:lt_debt@{SYNTHETIC_YEAR}({lt_last.reason})"
        elif own is None and "override_id" in detail:  # an annual override says nothing here
            if silent or lt_now is not None and lt_now.concept != lt_last.concept:
                why = f"missing_input:lt_debt@{SYNTHETIC_YEAR}(debt_override_not_covering_date)"
        elif own is None and verdict is not None and (silent or lt_last.value is not None):
            why = verdict.reason
        if why:
            at, extra = rest, []
            extra.append(replace(row, detail={**(row.detail or {}), CARRIED_KEY: why}))
    rows = _carry_lease_gap([*at, *extra], last_year, chart, lease_record)
    # no records: the total recorded from the page is of the annual close (spec of real estate, C6)
    return Grid(_rekeyed(rows), chart=chart, kind=kind)


BALANCE_FIGURES = frozenset({"financial_debt", "liquid", "net_debt", "current_ratio", "total_assets"})


def balance_sheet(grid: Grid | None, end: date) -> dict[str, Any]:
    if grid is None:
        return {"date": end.isoformat(), "reason": "no_interim_balance_sheet"}
    y = SYNTHETIC_YEAR
    shown: dict[str, Callable[[Grid, int], Val]] = {
        "financial_debt": blocks.financial_debt, "liquid": blocks.liquid,
        "net_debt": blocks.net_debt, "current_ratio": ratios.current_ratio,
        "total_assets": lambda g, year: g.v("total_assets", year)}
    return _relabel({"date": end.isoformat(),
                     **{k: _interim(fn(grid, y)).as_dict() for k, fn in shown.items()}})


def _ruled_balance(sheet: dict[str, Any], ruled: RuleOut | None) -> dict[str, Any]:
    """The interim balance without what the kind's rule refuses, with or without a balance sheet."""
    for name in sorted(ruled.measures & BALANCE_FIGURES) if ruled else ():
        sheet[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL).as_dict()
    return sheet


def market_ltm(company: Company, quote: QuoteRow | None, fx: FxBook, today: date,
               grid: Grid | None, ltm: dict[str, Val]) -> dict[str, Any]:
    """The current-price ratios on the last twelve months, with the interim balance sheet."""
    m = mk.build_market(company, quote, fx, today)
    ev = (_interim(mk.adjusted_ev(grid, SYNTHETIC_YEAR, m)) if grid is not None
          else missing("adjusted_ev", "no_interim_balance_sheet"))
    # The last twelve months charge no lease principal (cash from operations - capex), so the pair of
    # the spec (486-492) is the one that treats the leases as debt: over the EV that counts them.
    ev_leases = (_interim(mk.ev_with_leases(grid, SYNTHETIC_YEAR, m)) if grid is not None
                 else missing("ev_with_leases", "no_interim_balance_sheet"))

    ruled = kind_spec(kind_in(company).kind).rule_out

    def multiple(value: Any, ebit: Any) -> Any:
        if value <= 0:  # a negative multiple would read as a bargain
            raise NotMeaningful("denominator<=0:adjusted_ev")
        return div(value, ebit, "ebit_ltm")

    # a kind valued on its equity is priced over the profit after the AT1 coupon, which no half-year gives
    coupon_unknown = kind_spec(kind_in(company).kind).valued_on_equity
    out = {
        "market_cap": m.cap,
        "per_cap_ltm": (missing("per_cap_ltm", "ltm_coupon_unknown") if coupon_unknown else
                        calc("per_cap_ltm", lambda cap, profit: div(cap, profit, "net_profit_ltm"),
                             m.cap, ltm["net_profit_attrib"])),
        "adjusted_ev": ev,
        "ev_ebit_ltm": (missing("ev_ebit_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                        _with_detail(calc("ev_ebit_ltm", multiple, ev, ltm["ebit"]), ev)),
        "ev_with_leases": ev_leases,
        "fcf_yield_ltm": (missing("fcf_yield_ltm", ruled.reason, Status.NOT_MEANINGFUL) if ruled else
                          mk.fcf_yield("fcf_yield_ltm", ltm["fcf_before_split"], ev_leases))}
    if ruled and ruled.evs:
        for name in ("adjusted_ev", "ev_with_leases"):
            out[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL)
    price = {"price": m.price.as_dict()} if m.price.value is not None else {}  # with its age
    return _relabel({"per_share_guard": m.guard, "shares": m.shares.as_dict(), **price,
                     **{k: v.as_dict() for k, v in out.items()}})


def _with_detail(out: Val, ev: Val) -> Val:
    return replace(out, detail=dict(ev.detail)) if out.value is not None else out


def _warnings(company: Company, market: dict[str, Any] | None) -> list[str]:
    out = xbrl_lag_warnings((company.detail or {}).get("xbrl_lag"))
    if market is not None:
        broken = [k for k, ev in (("ev_ebit_ltm", "adjusted_ev"), ("fcf_yield_ltm", "ev_with_leases"))
                  if market[k].get("reason") == f"denominator<=0:{ev}"]
        if broken:
            out.append("EV <= 0: " + " and ".join(broken) + " are not meaningful with an "
                       "enterprise value of zero or less")
    return out


def latest(company: Company, annual: list[Fact], interim: list[Fact], quote: QuoteRow | None,
           fx: FxBook, chart: Chart, mapping: Mapping, *, today: date) -> dict[str, Any]:
    g = Grid(annual, (company.detail or {}).get("basis_events", ()), chart, kind=kind_in(company),
             raw=equity.grid_raw(company.detail))
    if not g.years:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    head: dict[str, Any] = {"company": company.name, "currency": company.currency}
    lag = (company.detail or {}).get("xbrl_lag")
    interim = [f for f in interim if Flag.INTERIM in f.flags]
    valued = [f for f in interim if f.period_start is not None and f.value is not None
              and "months" in f.detail]  # a figure that does not say its length cannot be placed
    if not valued:
        note = NO_INTERIM if kind_spec(kind_in(company).kind).interim_from_filings else NO_INTERIM_STORED
        return {**head, "available": False, "note": note,
                **({"xbrl_lag": lag, "warnings": _warnings(company, None)} if lag else {})}
    end = max(_day(f.period_end) for f in valued)
    months = {f.detail["months"] for f in valued if _day(f.period_end) == end}
    ytd = max(months)

    # identities first: a failing statement marks its figures before anything is read from them
    at_end = [f for f in interim if _day(f.period_end) == end]
    period_checks = [("year_to_date", [f for f in at_end if f.period_start is None
                                       or f.detail.get("months") == ytd])]
    if ytd > QUARTER:
        period_checks.append(("quarter", [f for f in at_end if f.detail.get("months") == QUARTER]))
    # The columns of the year before are statements too: a figure that fails an identity there is no
    # more to be trusted (nor the last twelve months built on it). Only flows: the interim balance
    # sheet of the same date a year ago is not among the facts.
    prior_end = end - YEAR
    prior = [f for f in interim if f.period_start is not None
             and abs((_day(f.period_end) - prior_end).days) <= SAME_PERIOD_DAYS]
    for name, months in (("prior_year_to_date", ytd), ("prior_quarter", QUARTER)):
        if (name == "prior_year_to_date" or ytd > QUARTER) and (
                of_months := [f for f in prior if f.detail.get("months") == months]):
            period_checks.append((name, of_months))
    swap: dict[int, Fact] = {}
    identities: list[dict[str, Any]] = []
    for name, facts in period_checks:
        changed, results = check_period(name, facts, chart, mapping)
        swap.update(changed)
        identities += results
    interim = [swap.get(id(f), f) for f in interim]

    ix = Index(interim)
    slices = {(kind, side): Slice(ix, kind, side, end, ytd)
              for kind in ("quarter", "ytd") for side in ("current", "prior")}
    now_q, before_q = slices["quarter", "current"], slices["quarter", "prior"]
    now_y, before_y = slices["ytd", "current"], slices["ytd", "prior"]
    of_period = [f for f in valued if _day(f.period_end) == end]
    reported = [f for f in of_period if "derived" not in f.detail]  # never a derived figure
    report = max(reported, key=lambda f: (f.detail.get("filed") or "", f.document or ""))

    last = g.years[-1]
    annual_by = {(f.line_item, f.fiscal_year): f for f in annual if Flag.INTERIM not in f.flags}
    first_start = next((f.period_start for f in valued if _day(f.period_end) == end
                        and f.detail["months"] == ytd), None)
    last_end_text = g.period_end(last)
    if last_end_text is None:  # the last year is a label collision: no balance sheet date to follow
        follows: str | None = "interim_does_not_follow_the_last_annual"
    else:
        follows = None
        if first_start is None or not (
                0 < (_day(first_start) - _day(last_end_text)).days <= FOLLOWS_DAYS):
            follows = "interim_does_not_follow_the_last_annual"
    events = list((company.detail or {}).get("basis_events", ()))

    def ltm_of(line: str, optional: bool = False) -> Val:
        value = g.opt(line, last) if optional else g.v(line, last)
        found = annual_by.get((line, last))
        if optional and found is not None and found.value is None and found.reason == NOT_TAGGED:
            found = None  # the store's marker row of an untagged line: the line is absent, not a piece
        return ltm_line(line, found, value, now_y, before_y, events, report.fiscal_year, follows,
                        optional)

    ltm = {line: ltm_of(line) for line in FLOWS}
    ppe, intangibles = ltm_of("capex_ppe"), ltm_of("capex_intangibles", optional=True)
    pieces = [annual_by.get(("capex_ppe", last)), now_y.fact("capex_ppe"), before_y.fact("capex_ppe")]
    if double_counts([f.concept for f in pieces if f is not None], intangibles):
        ltm["capex"] = missing("capex[ltm]", CAPEX_DOUBLE_COUNT)  # as in metrics.capex.total_capex
    else:
        ltm["capex"] = calc("capex[ltm]", lambda ppe, intangibles: -ppe - intangibles, ppe,
                            intangibles, detail=_sources_of(ppe, intangibles))
    ltm["fcf_before_split"] = calc("fcf_before_split[ltm]", lambda cfo, spent: cfo - spent,
                                   ltm["cfo"], ltm["capex"],
                                   detail=_sources_of(ltm["cfo"], ltm["capex"]))
    ruled = kind_spec(kind_in(company).kind).rule_out
    if ruled is not None:
        for name in ruled.measures & ltm.keys():
            ltm[name] = missing(name, ruled.reason, Status.NOT_MEANINGFUL)
    last_year = {line: f for (line, year), f in annual_by.items() if year == last}
    records = (company.detail or {}).get("printed_measures") or {}
    grid = _balance(interim, end, chart, ytd, last_year, kind_in(company),
                    records.get(str(last), {}).get(blocks.TOTAL_LEASES))
    market = market_ltm(company, quote, fx, today, grid, ltm)
    quarter = comparison(now_q, before_q)
    year_to_date = comparison(now_y, before_y) if ytd > QUARTER else None
    if ruled is not None:
        for block in (quarter, year_to_date):
            if block is not None:
                rule_out_lines(block["lines"], ruled)
    sheet = _ruled_balance(balance_sheet(grid, end), ruled)
    return {
        **head, "available": True,
        "report": {"period_end": end.isoformat(), "fiscal_year": report.fiscal_year,
                   "months_to_date": ytd, **{k: report.detail.get(k) for k in
                                              ("form", "filing_fp", "filed")},
                   "document": report.document},
        "quarter": quarter,
        "year_to_date": year_to_date,
        "ltm": {"period": _ltm_period(now_y, before_y),
                "lines": {k: v.as_dict() for k, v in ltm.items()}},
        "balance_sheet": sheet,
        "market": market,
        "identities": identities,
        "xbrl_lag": lag,
        "warnings": _warnings(company, market),
        "note": "Interim figures are unaudited. Nothing is annualised: a quarter is the reported "
                "one or year-to-date minus the previous year-to-date, and the last twelve months "
                "are the last fiscal year plus the year-to-date minus the prior year-to-date. "
                "The cash roll identity (cf_cash_roll) is never checked on interim figures: the "
                "closing cash of the previous year is not among them.",
    }
