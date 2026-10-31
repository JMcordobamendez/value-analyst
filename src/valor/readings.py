"""Readings of an accounting-basis change the tags do not show: what the skill read in a filing's
accounting policies, cited and checked against the stored text of that filing.

ASC 606 (revenue from contracts with customers) is not tagged as an event: whether a company restated
its comparatives (full retrospective method), only its opening equity (modified retrospective) or
found no material effect is written in its accounting-policy note. The skill reads it and records it
with ``valor basis-reading``; the engine checks that the quotation is in the cited section of a filing
it stored, and nothing else. A reading is a judgement (the skill's, on the filer's words): the run
lists it, and the interrogation asks one mandatory question about it. It takes effect at the next
``report-tables`` (no ``fetch``): the ASC 606 line of the tables says what was read, and a modified
retrospective adoption becomes an event of the basis register, so that an average whose opening
balance is on the old basis carries M.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any

from valor.citations import Source, verify
from valor.store import Company, Store

# The fiscal years an adoption can fall in (early adoption: 2017; a year that starts in 2018 and ends in
# 2019, such as Diageo's to June, is 2019).
EVENTS = {"asc606": (2017, 2019), "ifrs15": (2017, 2019), "ifrs9": (2017, 2019)}
# Which events a company may read, by its accounting standard: an IFRS filer has no ASC 606 to read.
STANDARD_READINGS = {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
METHODS = ("full_retrospective", "modified_retrospective", "not_material")
# What the quotation must say, by words (the engine reads no meaning: what the passage means in its
# context, and whether it is the filer's own adoption, is the interrogation's to attack). It must name
# the standard (a quotation of the lease standard backs nothing here), name the method, and not deny it
# in the clause before.
STANDARD = re.compile(r"\b(?:ASC|Topic)\s*606\b|revenue\s+from\s+contracts?\s+with\s+customers"
                      r"|\brevenue\s+(?:recognition\s+)?(?:standard|guidance)\b", re.I)
# The words that name each standard in an IFRS filer's policy note (English or Spanish).
STANDARDS = {
    "asc606": STANDARD,
    "ifrs15": re.compile(r"\b(?:IFRS|NIIF)\s*15\b|revenue\s+from\s+contracts?\s+with\s+customers"
                         r"|ingresos\s+(?:ordinarios\s+)?procedentes\s+de\s+contratos", re.I),
    "ifrs9": re.compile(r"\b(?:IFRS|NIIF)\s*9\b|\bfinancial\s+instruments\b|instrumentos\s+financieros",
                        re.I),
}
STANDARD_NAMES = {"asc606": "the revenue standard (ASC 606, Topic 606, revenue from contracts with "
                            "customers)",
                  "ifrs15": "IFRS 15 (revenue from contracts with customers)",
                  "ifrs9": "IFRS 9 (financial instruments)"}
METHOD_WORDS = {
    "full_retrospective": re.compile(r"\bfull(y)?[\s-]+retrospective", re.I),
    "modified_retrospective": re.compile(r"\bmodified[\s-]+retrospective", re.I),
}
# IFRS filers say the modified method in other words too: the cumulative effect at the date of initial
# application, comparatives (or prior-period figures) not restated, an election not to restate.
IFRS_MODIFIED = re.compile(
    r"\bmodified[\s-]+retrospective|\bcumulative[\s-]+(?:catch[\s-]*up|effect)\b"
    r"|\b(?:comparative\s+(?:information|figures|amounts|periods?)|comparatives"
    r"|prior[\s-]+(?:periods?|years?)(?:\s+(?:information|figures|amounts))?)"
    r"\s+(?:was|were|has|have)\s+not\s+(?:been\s+)?restated"
    r"|\bnot\s+to\s+restate\b|\bwithout\s+restating\s+(?:the\s+)?comparative", re.I)
NOT_MATERIAL = re.compile(
    r"\bnot\s+(?:have\s+)?(?:a\s+)?(?:material|significant)\s+(?:effect|impact|change|adjustment|difference)"
    r"|\bno\s+(?:material|significant)\s+(?:effect|impact|change|adjustment|difference)"
    r"|\bnot\s+(?:be\s+)?materially\b|\b(?:was|were|is|are)\s+not\s+material\b|\bimmaterial\b", re.I)
DENIAL = re.compile(r"\b(?:not|no|never|neither|nor|without|unless|if|would|could)\b|n't", re.I)
CLAUSE_END = re.compile(r"[.;:]")


def names_method(quote: str, method: str, event: str = "asc606") -> bool:
    """Whether the words of the quotation say the method (not a denial of it: a negation or a
    condition in the clause before the phrase refuses it)."""
    if method == "not_material":
        return bool(NOT_MATERIAL.search(quote))
    words = IFRS_MODIFIED if (event != "asc606" and method == "modified_retrospective") \
        else METHOD_WORDS[method]
    for found in words.finditer(quote):
        before = quote[:found.start()]
        clause = CLAUSE_END.split(before)[-1][-80:]
        if not DENIAL.search(clause):
            return True
    return False


# The balance lines of the averages (ROE, ROCE, ROIC) that an ASC 606 adoption by the modified method
# adjusts at its opening date: the contract assets and liabilities are in the totals, and the
# cumulative effect goes to retained earnings.
ASC606_LINES = ("total_assets", "total_current_liabilities", "total_liabilities", "equity_attrib",
                "total_equity")
# IFRS 15 adjusts the same balances; IFRS 9 the receivables (expected credit losses) and the equity.
EVENT_LINES = {"asc606": ASC606_LINES, "ifrs15": ASC606_LINES,
               "ifrs9": ("total_assets", "trade_receivables", "total_current_assets", "equity_attrib",
                         "total_equity")}


class ReadingError(ValueError):
    """A reading that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class BasisReading:
    id: int
    company_id: str
    event: str
    first_fiscal_year: int
    method: str
    document: str
    section: str
    quote: str
    reason: str
    created_at: str
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.basis_readings``)."""
        return {"id": self.id, "event": self.event, "first_fiscal_year": self.first_fiscal_year,
                "method": self.method, "document": self.document, "section": self.section,
                "quote": self.quote, "reason": self.reason}


def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, event: str,
                first_fiscal_year: int, method: str, document: str, section: str, quote: str,
                reason: str, filed: str | None = None, now: datetime | None = None,
                standard: str = "us-gaap") -> BasisReading:
    """Record a reading after checking its quotation against the stored filing it cites."""
    if event not in EVENTS:
        raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join(EVENTS)}")
    if event not in STANDARD_READINGS.get(standard, ()):
        raise ReadingError("reading_wrong_standard", f"{event} is not a change of {standard}: read one of "
                           f"{', '.join(STANDARD_READINGS.get(standard, ())) or 'none'}")
    if method not in METHODS:
        raise ReadingError("usage", f"--method must be one of {', '.join(METHODS)}, not {method!r}")
    low, high = EVENTS[event]
    if not low <= first_fiscal_year <= high:
        raise ReadingError("usage", f"{event} cannot be first applied in fiscal year {first_fiscal_year} "
                                    f"(only {low} to {high})")
    if not reason.strip() or not section.strip():
        raise ReadingError("usage", "a reading needs the section it was read in and a justification")
    if not STANDARDS[event].search(quote):
        raise ReadingError("reading_quote_standard", f"the quotation does not name {STANDARD_NAMES[event]}: "
                           "quote the sentence that says which standard it is about")
    if not names_method(quote, method, event):
        raise ReadingError("reading_quote_method", f"the quotation does not say {method.replace('_', ' ')}, "
                                                   "or it denies it: quote the sentence of the filing "
                                                   "that names the method the company used")
    source = sources.get(document)
    if source is None or source.kind == "web":
        raise ReadingError("reading_unknown_document", f"{document!r} is not a filing stored for this "
                                                       "company: cite the filing the policy is in")
    if not _filed_in_time(filed, first_fiscal_year):
        raise ReadingError("reading_filing_year", f"{document} was filed {filed or '(no date)'}: cite the "
                           f"filing of fiscal year {first_fiscal_year} (the adoption) or the next, filed "
                           f"between June {first_fiscal_year} and June {first_fiscal_year + 2}")
    problem = verify(quote, source, section)
    if problem is not None:
        raise ReadingError(problem[0], f"the quotation is not where the reading says: {problem[1]}")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            cur = db.execute(
                """INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document,
                       section, quote, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (company_id, event, first_fiscal_year, method, document, section.strip(),
                 " ".join(quote.split()), reason.strip(), stamp))
    except sqlite3.IntegrityError as exc:
        raise ReadingError("reading_exists", f"there is already a reading of {event} for this company: "
                                             "remove it first (`valor basis-reading remove <id>`)") from exc
    assert cur.lastrowid is not None
    return get_reading(store, cur.lastrowid)


def _filed_in_time(filed: str | None, first_fiscal_year: int) -> bool:
    """A filing of the adoption year or the next: filed from June of the adoption year (before it, the
    company can only say what it will do) to June two years on."""
    try:
        day = date.fromisoformat(filed or "")
    except ValueError:
        return False
    return date(first_fiscal_year, 6, 1) <= day <= date(first_fiscal_year + 2, 6, 30)


def get_reading(store: Store, reading_id: int) -> BasisReading:
    row = store.conn.execute("SELECT * FROM basis_reading WHERE id = ?", (reading_id,)).fetchone()
    if row is None:
        raise ReadingError("reading_not_found", f"no basis reading with id {reading_id}")
    return BasisReading(**dict(row))


def remove_reading(store: Store, reading_id: int, *, now: datetime | None = None) -> BasisReading:
    current = get_reading(store, reading_id)
    if not current.active:
        raise ReadingError("reading_not_found", f"basis reading {reading_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE basis_reading SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                   (stamp, reading_id))
    return get_reading(store, reading_id)


def readings_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[BasisReading]:
    sql = "SELECT * FROM basis_reading WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [BasisReading(**dict(r)) for r in store.conn.execute(sql + " ORDER BY id", (company_id,))]


def basis_events_of(readings: list[BasisReading]) -> list[dict[str, Any]]:
    """The events of the basis register a set of readings adds: an adoption by the modified method
    adjusted the opening balances of its first year, so the average of that year and the one before
    straddles the change. The full method restated the comparatives and adds none here (the restated
    values come from the later filing, marked R); no material effect adds none."""
    return [{"id": r.event, "first_fiscal_year": r.first_fiscal_year, "lines": list(EVENT_LINES[r.event]),
             "evidence": f"basis reading {r.id}: {r.document}, {r.section}"}
            for r in readings if r.active and r.method == "modified_retrospective"]


def with_readings(company: Company, readings: list[BasisReading]) -> Company:
    """The company with the events of its readings added to its basis register (an event the tags
    already showed is not added twice)."""
    detail = dict(company.detail or {})
    events = list(detail.get("basis_events", ()))
    known = {e["id"] for e in events}
    events += [e for e in basis_events_of(readings) if e["id"] not in known]
    return replace(company, detail={**detail, "basis_events": events})
