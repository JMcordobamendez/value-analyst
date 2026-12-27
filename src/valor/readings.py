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

A change of ``perimeter`` (a merger, a purchase or a sale) of a bank or an insurer is read the same way. It
has no method: it names the other company, a company may have several, and it cuts every total
of its year from the year before and from the year after. It counts only while the company, or its candidate,
is of a kind that takes it.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any

from valor.breaks import PERIMETER
from valor.citations import Source, verify
from valor.documents import normalise_for_match
from valor.kinds import record_kind
from valor.kinds import spec as kind_spec
from valor.realestate import kind_in
from valor.store import Company, Store

# The fiscal years an adoption can fall in (early adoption: 2017; a year that starts in 2018 and ends in
# 2019, such as Diageo's to June, is 2019).
EVENTS = {"asc606": (2017, 2019), "ifrs15": (2017, 2019), "ifrs9": (2017, 2019)}
# Which events a company may read, by its accounting standard: an IFRS filer has no ASC 606 to read.
STANDARD_READINGS = {"us-gaap": ("asc606",), "ifrs-full": ("ifrs15", "ifrs9")}
METHODS = ("full_retrospective", "modified_retrospective", "not_material")
NO_METHOD = "none"  # what a reading of a change of perimeter stores: it has no method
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
# What says nothing of which company it is: articles, the words that join a name, and legal forms, each as
# its letters alone («S.A.» is ``sa``). A name needs a word more.
NOT_A_NAME = frozenset(
    "the an el la los las un una unos unas le les il lo gli der die das den dem ein eine os as um uma els "
    "of and de del du des da do di y e et und "
    "sa sau sad sl slu slne sc sca sccl scoop se spa srl sapa sarl sas sasu sgps ag kg kgaa gmbh nv bv plc "
    "ltd limited inc incorporated corp corporation co company llc llp lp ab as asa aps oy oyj cv rl sab "
    "sociedad societe societa sociedade anonima anonyme anonimo limitada limitee responsabilidad".split())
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
    other_name: str | None = None  # of a change of perimeter: the other company or business

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def as_row(self) -> dict[str, Any]:
        """Every field, as the command answers it and ``gaps`` lists it; ``name`` only where there is one."""
        row = {k: v for k, v in self.__dict__.items() if k != "other_name"}
        return row if self.other_name is None else {**row, "name": self.other_name}

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.basis_readings``)."""
        entry = {"id": self.id, "event": self.event, "first_fiscal_year": self.first_fiscal_year,
                 "method": self.method, "document": self.document, "section": self.section,
                 "quote": self.quote, "reason": self.reason}
        return entry if self.other_name is None else {**entry, "name": self.other_name}


def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, event: str,
                first_fiscal_year: int, document: str, section: str, quote: str, reason: str,
                method: str | None = None, filed: str | None = None, now: datetime | None = None,
                standard: str = "us-gaap", kind: str = "general",
                name: str | None = None) -> BasisReading:
    """Record a reading after checking its quotation against the stored filing it cites. A change of
    standard has a ``method``; a change of ``perimeter`` has the ``name`` of the other company instead, and
    only a company of a ``kind`` that takes it records one."""
    if event == PERIMETER:
        name = _perimeter_name(kind, name, method, quote)
        method = NO_METHOD
    else:
        if event not in EVENTS:
            raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join([*EVENTS, PERIMETER])}")
        if name is not None:
            raise ReadingError("usage", "--name is of a reading of the perimeter alone")
        if event not in STANDARD_READINGS.get(standard, ()):
            raise ReadingError("reading_wrong_standard", f"{event} is not a change of {standard}: read one "
                               f"of {', '.join(STANDARD_READINGS.get(standard, ())) or 'none'}")
        if method not in METHODS:
            raise ReadingError("usage", f"--method must be one of {', '.join(METHODS)}, not {method!r}")
        low, high = EVENTS[event]
        if not low <= first_fiscal_year <= high:
            raise ReadingError("usage", f"{event} cannot be first applied in fiscal year "
                                        f"{first_fiscal_year} (only {low} to {high})")
    if not reason.strip() or not section.strip():
        raise ReadingError("usage", "a reading needs the section it was read in and a justification")
    if event != PERIMETER:
        if not STANDARDS[event].search(quote):
            raise ReadingError("reading_quote_standard", f"the quotation does not name "
                               f"{STANDARD_NAMES[event]}: quote the sentence that says which standard it is "
                               "about")
        if not names_method(quote, method, event):
            raise ReadingError("reading_quote_method",
                               f"the quotation does not say {method.replace('_', ' ')}, or it denies it: "
                               "quote the sentence of the filing that names the method the company used")
    source = sources.get(document)
    if source is None or source.kind == "web":
        raise ReadingError("reading_unknown_document", f"{document!r} is not a filing stored for this "
                                                       "company: cite the filing the policy is in")
    if event == PERIMETER:
        if not _filed_since(filed, first_fiscal_year):
            raise ReadingError("reading_filing_year", f"{document} was filed {filed or '(no date)'}: "
                               f"a change of perimeter of {first_fiscal_year} is cited from a filing that "
                               f"reports it, one filed from June {first_fiscal_year} on")
    elif not _filed_in_time(filed, first_fiscal_year):
        raise ReadingError("reading_filing_year", f"{document} was filed {filed or '(no date)'}: cite the "
                           f"filing of fiscal year {first_fiscal_year} (the adoption) or the next, filed "
                           f"between June {first_fiscal_year} and June {first_fiscal_year + 2}")
    problem = verify(quote, source, section)
    if problem is not None:
        raise ReadingError(problem[0], f"the quotation is not where the reading says: {problem[1]}")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            if taken := _taken(store, company_id, event, first_fiscal_year, name):
                of = f"{event} of {taken.other_name!r}" if taken.other_name else event
                raise ReadingError("reading_exists", f"there is already a reading of {of} in "
                                   f"{taken.first_fiscal_year} for this company: remove it first (`valor "
                                   f"basis-reading remove {taken.id}`)")
            cur = db.execute(
                """INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document,
                       section, quote, reason, created_at, other_name) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (company_id, event, first_fiscal_year, method, document, section.strip(),
                 " ".join(quote.split()), reason.strip(), stamp, name))
    except sqlite3.IntegrityError as exc:  # another process wrote it since
        raise ReadingError("reading_exists", f"there is already a reading of {event} for this company: "
                                             "remove it first (`valor basis-reading remove <id>`)") from exc
    assert cur.lastrowid is not None
    return get_reading(store, cur.lastrowid)


def _perimeter_name(kind: str, name: str | None, method: str | None, quote: str) -> str:
    """The name of the other company or business, once the reading of a change of perimeter may be made."""
    if not kind_spec(kind).takes_perimeter:
        raise ReadingError("reading_wrong_kind", "a change of perimeter is read for a bank or an insurer: "
                           "this company is neither")
    name = " ".join((name or "").split())
    if not name or method is not None:
        raise ReadingError("usage", "a reading of the perimeter has --name (the other company or business) "
                                    "and no --method")
    if not _is_a_name(name):
        raise ReadingError("reading_quote_name", f"{name!r} names no company: give the name of the other "
                                                 "company or business, not an article, a letter or a legal "
                                                 "form")
    # whole words: «ING» is not named by «during», nor «M» by «M&G» or «Duero» by «España-Duero»
    if not re.search(rf"(?<![\w&-]){re.escape(normalise_for_match(name))}(?![\w&-])",
                     normalise_for_match(quote)):
        raise ReadingError("reading_quote_name", f"the quotation does not name {name!r}: quote the sentence "
                                                 "that says what was merged, bought or sold")
    return name


def _is_a_name(name: str) -> bool:
    """Has it a word of two letters or more that is no article and no legal form?"""
    plain = unicodedata.normalize("NFD", name.casefold())  # an accent is then a mark apart, and no letter
    words = ("".join(c for c in word if c.isalpha()) for word in plain.split())
    return any(len(word) >= 2 and word not in NOT_A_NAME for word in words)


def _taken(store: Store, company_id: str, event: str, year: int, name: str | None) -> BasisReading | None:
    """The reading in force that a new one would repeat: of its event or, for the perimeter, of the same year
    and name in any letters (the index of the store folds only those without an accent)."""
    for r in readings_for(store, company_id):
        same = r.first_fiscal_year == year and _folded(r.other_name) == _folded(name)
        if r.event == event and (event != PERIMETER or same):
            return r
    return None


def _folded(name: str | None) -> str:
    return unicodedata.normalize("NFC", (name or "").casefold())


def _filed_in_time(filed: str | None, first_fiscal_year: int) -> bool:
    """A filing of the adoption year or the next: filed from June of the adoption year (before it, the
    company can only say what it will do) to June two years on."""
    try:
        day = date.fromisoformat(filed or "")
    except ValueError:
        return False
    return date(first_fiscal_year, 6, 1) <= day <= date(first_fiscal_year + 2, 6, 30)


def _filed_since(filed: str | None, first_fiscal_year: int) -> bool:
    """Any later filing may tell of a merger of years before, and the series of filings starts late: only a
    filing from before the year could have happened is refused."""
    try:
        day = date.fromisoformat(filed or "")
    except ValueError:
        return False
    return day >= date(first_fiscal_year, 6, 1)


def by_event(entries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The readings in force as the run keeps them: one per event, and for the perimeter, which a company
    may have several of, the list of them."""
    out: dict[str, Any] = {e["event"]: e for e in entries if e["event"] != PERIMETER}
    if perimeters := [e for e in entries if e["event"] == PERIMETER]:
        out[PERIMETER] = perimeters
    return out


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
    values come from the later filing, marked R); no material effect adds none. A change of perimeter adds an
    event that cuts every total (``valor.breaks``)."""
    out = []
    for r in readings:
        evidence = f"basis reading {r.id}: {r.document}, {r.section}"
        if r.active and r.event == PERIMETER:
            out.append({"id": PERIMETER, "first_fiscal_year": r.first_fiscal_year, "lines": [], "cut": True,
                        "every_total": True, "evidence": evidence})
        elif r.active and r.method == "modified_retrospective":
            out.append({"id": r.event, "first_fiscal_year": r.first_fiscal_year,
                        "lines": list(EVENT_LINES[r.event]), "evidence": evidence})
    return out


def that_count(company: Company, readings: list[BasisReading]) -> list[BasisReading]:
    """The readings that count for the company as it is now: one of the perimeter stays recorded, and cuts
    nothing, when the company or its candidate is no longer of a kind that takes it."""
    kind = kind_in(company)
    takes = kind_spec(record_kind(kind.kind, kind.candidate)).takes_perimeter
    return [r for r in readings if takes or r.event != PERIMETER]


def with_readings(company: Company, readings: list[BasisReading]) -> Company:
    """The company with the events of its readings added to its basis register (an event the tags
    already showed is not added twice)."""
    readings = that_count(company, readings)
    detail = dict(company.detail or {})
    events = list(detail.get("basis_events", ()))
    known = {e["id"] for e in events}
    events += [e for e in basis_events_of(readings)
               if e["id"] == PERIMETER or e["id"] not in known]  # two mergers are two breaks
    return replace(company, detail={**detail, "basis_events": events})
