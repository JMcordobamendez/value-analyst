"""Read one ESEF/UKSEF report in xBRL-JSON (the OIM form filings.xbrl.org publishes) into raw facts.

No interpretation beyond what the format itself fixes:

* only numeric facts of the reporting entity, with no dimension beyond concept, entity, period, unit
  (and language): the primary statements. Dimensional facts are counted, never read as a line;
* a period is ``start/end`` or an instant with an EXCLUSIVE end (a year ending 31 January 2025 is
  written ``.../2025-02-01T00:00:00``): stored inclusive, as the SEC data is;
* a null value is missing, never the text "None"; the same fact repeated with the same value
  (presentation contexts) is one fact, compared as ``Decimal`` ("1.20" is "1.2"); repeated with
  another value, both are kept, so the normaliser sees a conflict;
* prefixes are read by namespace, never trusted by name: the IFRS taxonomy is ``ifrs-full`` whatever
  the document calls it, and an extension that binds a standard prefix to its own namespace is not
  read;
* the report's own fiscal year end is the latest end among durations of one year, 300 to 400 days
  (not the API ``period_end``, which for Unilever is a filing date; a vesting period of several years
  is not a year), and its label is that year, minus one when it ends in January, February or March
  (decision 0002: Inditex's year to 31-01-2025 is 2024);
* a report that tags no balance sheet (``ifrs-full:Assets`` as a plain instant) is not a
  consolidated report: ``parent_only`` when its figures carry the separate member of
  ``ConsolidatedAndSeparateFinancialStatementsAxis`` (axis and member read by namespace, as the
  concepts), ``untagged`` otherwise. Neither is used. This is a heuristic with a known hole: a
  parent-only report of a company with no consolidated statements may tag ``Assets`` with no
  dimension, and is then read as consolidated; only the entity (the LEI) and the axis say which, as
  the register gives no report type (decision 0010; Task 21 checks the reports chosen on real data);
* a balance given again under the restatement axis is handed over apart (``restated``), only when the
  column of one member proves to be a whole balance: it adds up and agrees with every plain fact it
  repeats, one of the totals among them (a column of adjustments adds up too). Nothing reads it here:
  the pipeline does, for a property company.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from valor.periods import ESEF_FORM
from valor.sec.facts import STANDARD_NAMESPACE_ROOTS, STANDARD_PREFIXES, RawFact

PLAIN_DIMENSIONS = frozenset({"concept", "entity", "period", "unit", "language"})
LEI_SCHEME = "http://standards.iso.org/iso/17442"
UNIT_NAMESPACES = ("http://www.xbrl.org/2003/iso4217", "http://www.xbrl.org/2003/instance")
ESMA_ROOT = "http://www.esma.europa.eu/taxonomy/"
SEPARATE_AXIS = "ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis"
SEPARATE_MEMBER = "ifrs-full:SeparateMember"
RESTATEMENT_AXIS = "ifrs-full:RetrospectiveApplicationAndRetrospectiveRestatementAxis"
STATED_MEMBER = "ifrs-full:PreviouslyStatedMember"  # the old figures, never a restated balance
ASSETS, EQUITY = "ifrs-full:Assets", "ifrs-full:Equity"
LIABILITIES = ("ifrs-full:CurrentLiabilities", "ifrs-full:NoncurrentLiabilities")
ANNUAL_FLOOR_DAYS = 300  # decision 0002: drops the 1-day dividend contexts Unilever ends on the API date
ANNUAL_CEIL_DAYS = 400  # a year of 52 or 53 weeks, or a long one after a change of year end; never more
CONSOLIDATED, PARENT_ONLY, UNTAGGED = "consolidated", "parent_only", "untagged"


class ReportError(ValueError):
    """The report cannot be read as an annual report; ``code`` says why (the vocabulary of the run)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class EsefReport:
    filing_id: str  # the fxo_id of filings.xbrl.org, the document id of every figure
    lei: str
    fiscal_end: date
    fiscal_year: int
    kind: str  # consolidated | parent_only | untagged
    facts: list[RawFact]
    null_facts: int = 0  # facts with a null value: missing, not read
    conflicting: int = 0  # (concept, period, unit) keys reported with two values
    dimensional: int = 0  # numeric facts on a dimension: notes and breakdowns, never a line
    unreadable: list[str] = field(default_factory=list)  # "concept: why", never guessed
    prefixes: dict[str, str] = field(default_factory=dict)  # extension prefix -> namespace
    # balance date -> the facts of its proved restated balance that are not also reported plain
    restated: dict[date, tuple[RawFact, ...]] = field(default_factory=dict)
    # balance dates a restatement column is given for with no balance that can be proved
    unproven: frozenset[date] = frozenset()
    # dates whose column brings only the equity, in a report that proves no balance: a mere trace
    traced: frozenset[date] = frozenset()


def fiscal_year_label(end: date) -> int:
    """Decision 0002: the year of the period end, minus one when it ends in January to March."""
    return end.year - 1 if end.month <= 3 else end.year


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def _period(text: str) -> tuple[date | None, date]:
    """(start, inclusive end): the file's end is exclusive, one day after the last day."""
    if "/" in text:
        start, end = text.split("/")
        return _day(start), _day(end) - timedelta(days=1)
    return None, _day(text) - timedelta(days=1)


def _prefix_map(namespaces: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """(document prefix -> engine prefix, extension prefix -> namespace). The IFRS taxonomy is
    ``ifrs-full`` and the ESMA one ``esef_cor`` whatever the document calls them; an extension keeps
    its prefix unless it is a standard one (then it maps to nothing and its facts are unreadable)."""
    names: dict[str, str] = {}
    extensions: dict[str, str] = {}
    for prefix, uri in namespaces.items():
        if uri.rstrip("/").endswith("/ifrs-full") and uri.startswith(
                ("http://xbrl.ifrs.org/taxonomy/", "https://xbrl.ifrs.org/taxonomy/")):
            names[prefix] = "ifrs-full"
        elif uri.startswith(ESMA_ROOT):
            names[prefix] = "esef_cor"
        elif uri.startswith(STANDARD_NAMESPACE_ROOTS) or uri in UNIT_NAMESPACES or uri == LEI_SCHEME:
            names[prefix] = prefix
        elif prefix in STANDARD_PREFIXES or prefix == "esef_cor":
            names[prefix] = ""  # a company namespace under a standard name: never read as standard
        else:
            names[prefix] = prefix
            extensions[prefix] = uri
    return names, extensions


def _concept(qname: str, names: dict[str, str]) -> str | None:
    prefix, _, local = qname.partition(":")
    engine = names.get(prefix)
    return f"{engine}:{local}" if engine and local else None


def _unit(text: str, namespaces: dict[str, str]) -> str:
    """``iso4217:EUR/xbrli:shares`` -> ``EUR/shares``; an unknown measure keeps its qname."""
    parts = []
    for measure in text.split("/"):
        prefix, _, local = measure.partition(":")
        parts.append(local if namespaces.get(prefix) in UNIT_NAMESPACES else measure)
    return "/".join(parts)


def _entity(text: str, namespaces: dict[str, str]) -> str | None:
    prefix, _, ident = text.partition(":")
    return ident if namespaces.get(prefix) == LEI_SCHEME and ident else None


# concept -> value -> the size of its last reported digit, of one member (or the plain ones) at a date
Column = dict[str, dict[Decimal, Decimal]]


def _step(decimals: object) -> Decimal:
    """The size of the last digit ``decimals`` says is right; nothing, or ``INF``, is an exact figure."""
    if isinstance(decimals, bool) or not isinstance(decimals, int) or abs(decimals) > 100:
        return Decimal(0)
    return Decimal(1).scaleb(-decimals)


def _keep(column: dict, key: object, value: Decimal, decimals: object) -> None:
    """One value into ``column``; said twice, the finer of its two steps counts."""
    found = column.setdefault(key, {})
    found[value] = min(_step(decimals), found.get(value, _step(decimals)))


def _whole_balance(column: Column, plain: Column) -> bool:
    """Is the column a balance sheet? Its two liabilities and the equity make exactly the total assets (the
    two totals may be the plain ones), everything also reported plain agrees within one unit, and one total
    is among that."""
    both = set(column) & set(plain)
    repeated = all(abs(a - b) <= min(column[c][a], plain[c][b])
                   for c in both for a in column[c] for b in plain[c])
    if not {ASSETS, EQUITY} & both or not repeated:
        return False
    terms = [column.get(c) for c in LIABILITIES] + [column.get(c) or plain.get(c) for c in (EQUITY, ASSETS)]
    if not all(values is not None and len(values) == 1 for values in terms):
        return False
    current, noncurrent, equity, assets = (next(iter(values)) for values in terms)
    return current + noncurrent + equity == assets


def _restated(columns: dict[tuple[date, str, str], Column], plain: dict, *, fiscal_end: date,
              filing_id: str) -> tuple[dict[date, tuple[RawFact, ...]], frozenset[date], frozenset[date]]:
    """(date -> the restated facts the plain ones do not give, the dates left unproved, the dates merely
    traced). A date for which two members pass is left unproved: which of them is the balance, nobody says.
    A column of nothing but equity, where the report proves no balance at all, is a trace: its date is
    left alone."""
    reported: dict[tuple[date, str], Column] = {}
    for (concept, start, end, unit), values in plain.items():
        if start is None:
            reported.setdefault((end, unit), {})[concept] = values
    passed: dict[date, list[tuple[str, Column]]] = {}
    for (end, member, unit), column in sorted(columns.items()):
        if member != STATED_MEMBER and _whole_balance(column, reported.get((end, unit), {})):
            passed.setdefault(end, []).append((unit, column))
    out = {}
    for end, found in passed.items():
        if len(found) == 1:
            unit, column = found[0]
            out[end] = tuple(
                RawFact(concept=concept, unit=unit, start=None, end=end, value=value, accession=filing_id,
                        form=ESEF_FORM, filed=fiscal_end, fy=fiscal_year_label(fiscal_end), fp="FY")
                for concept, values in sorted(column.items()) for value in sorted(values)
                if concept not in reported.get((end, unit), {}))
    failed = [(end, set(column)) for (end, member, _), column in columns.items()
              if member != STATED_MEMBER and end not in out]
    unproven = frozenset(end for end, concepts in failed if out or concepts - {EQUITY})
    return out, unproven, frozenset(end for end, _ in failed) - unproven


def _add_restated(columns: dict, dims: dict, member: str, item: dict, names: dict[str, str],
                  namespaces: dict[str, str]) -> None:
    """One balance fact of a member of the restatement axis; what cannot be read proves nothing."""
    concept, found = _concept(str(dims.get("concept", "")), names), _concept(member, names)
    value = item.get("value")
    try:
        start, end = _period(str(dims["period"]))
        number = Decimal(str(value))
    except (ValueError, KeyError, InvalidOperation, OverflowError):
        return
    if concept is None or found is None or start is not None or value is None or not number.is_finite():
        return
    unit = _unit(str(dims["unit"]), namespaces)
    _keep(columns.setdefault((end, found, unit), {}), concept, number, item.get("decimals"))


def read_report(body: bytes, *, filing_id: str) -> EsefReport:
    """The plain numeric facts of the report's entity, as raw facts of one annual report. Every fact
    is ranked by the report's fiscal end (``filed``): a later year's report supersedes the
    comparatives of an earlier one, whatever day each was uploaded."""
    try:
        data = json.loads(body)
        namespaces = dict(data["documentInfo"]["namespaces"])
        items = list(data["facts"].values())
        if not all(isinstance(prefix, str) and isinstance(uri, str) for prefix, uri in namespaces.items()):
            raise TypeError("a namespace that is not a string")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ReportError("not_xbrl_json", f"{filing_id}: not an xBRL-JSON report ({exc})") from exc
    names, extensions = _prefix_map(namespaces)
    entities = Counter(e for item in items if isinstance(item, dict)
                       if isinstance(item.get("dimensions"), dict)
                       for e in [_entity(str(item["dimensions"].get("entity", "")), namespaces)]
                       if e)
    if not entities:
        raise ReportError("no_lei", f"{filing_id}: no fact is reported for an entity identified by LEI")
    lei = entities.most_common(1)[0][0]

    plain: Column = {}  # keyed by (concept, start, end, unit)
    nulls = dimensional = separate = 0
    columns: dict[tuple[date, str, str], Column] = {}  # (date, member, unit) under the restatement axis
    unreadable: list[str] = []
    durations: list[date] = []  # the ends of the one-year periods of any numeric fact
    for item in items:
        dims = item.get("dimensions") if isinstance(item, dict) else None
        if not isinstance(dims, dict):
            unreadable.append("a fact: its dimensions are not an object, skipped")
            continue
        if "unit" not in dims or _entity(str(dims.get("entity", "")), namespaces) != lei:
            continue  # text facts and other entities
        qname = str(dims.get("concept", ""))
        if dims["unit"] is None:  # a numeric fact always has a unit: never read, never silent
            unreadable.append(f"{qname}: its unit is null, skipped"[:200])
            continue
        try:
            start, end = _period(str(dims.get("period", "")))
            if start is not None and ANNUAL_FLOOR_DAYS <= (end - start).days + 1 <= ANNUAL_CEIL_DAYS:
                durations.append(end)
        except (ValueError, OverflowError):
            pass  # said below, if it is a fact that would have been read
        if set(dims) - PLAIN_DIMENSIONS:
            dimensional += 1
            if any(_concept(axis, names) == SEPARATE_AXIS
                   and _concept(str(member), names) == SEPARATE_MEMBER for axis, member in dims.items()):
                separate += 1
            extra = set(dims) - PLAIN_DIMENSIONS
            if len(extra) == 1 and _concept(min(extra), names) == RESTATEMENT_AXIS:
                _add_restated(columns, dims, str(dims[min(extra)]), item, names, namespaces)
            continue
        if item.get("value") is None:
            nulls += 1
            continue
        concept = _concept(qname, names)
        try:
            if concept is None:
                raise ValueError("its prefix binds a standard name to a company namespace")
            start, end = _period(str(dims["period"]))
            value = Decimal(str(item["value"]))
            if not value.is_finite():
                raise ValueError("not a finite number")
        except (ValueError, KeyError, InvalidOperation, OverflowError) as exc:
            unreadable.append(f"{qname}: {type(exc).__name__}: {exc}"[:200])
            continue
        _keep(plain, (concept, start, end, _unit(str(dims["unit"]), namespaces)), value,
              item.get("decimals"))

    if not durations:
        raise ReportError("no_annual_period", f"{filing_id}: no period of {ANNUAL_FLOOR_DAYS} to "
                                              f"{ANNUAL_CEIL_DAYS} days: not an annual report")
    fiscal_end = max(durations)
    label = fiscal_year_label(fiscal_end)
    has_balance = any(concept == "ifrs-full:Assets" and start is None
                      for concept, start, _, _ in plain)
    kind = CONSOLIDATED if has_balance else PARENT_ONLY if separate else UNTAGGED
    facts = [RawFact(concept=concept, unit=unit, start=start, end=end, value=value,
                     accession=filing_id, form=ESEF_FORM, filed=fiscal_end, fy=label, fp="FY")
             for (concept, start, end, unit), values in sorted(plain.items(), key=lambda kv: str(kv[0]))
             for value in sorted(values)]
    restated, unproven, traced = _restated(columns, plain, fiscal_end=fiscal_end, filing_id=filing_id)
    return EsefReport(filing_id=filing_id, lei=lei, fiscal_end=fiscal_end, fiscal_year=label, kind=kind,
                      facts=facts, null_facts=nulls,
                      conflicting=sum(1 for values in plain.values() if len(values) > 1),
                      dimensional=dimensional, unreadable=unreadable, prefixes=extensions,
                      restated=restated, unproven=unproven, traced=traced)
