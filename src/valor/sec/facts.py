"""Parse SEC ``companyfacts`` into flat raw facts. No interpretation happens here."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TAXONOMIES = ("us-gaap", "ifrs-full", "dei")

# The ONE definition of "standard taxonomy" (everything else is a company extension). By prefix
# for ``companyfacts`` concepts (their prefix is the taxonomy), and by namespace URI for inline
# XBRL, where a document may bind any prefix to any namespace.
STANDARD_PREFIXES = frozenset({
    "us-gaap", "ifrs-full", "dei", "srt", "ecd", "cyd", "invest", "country", "currency", "stpr",
    "exch", "naics", "sic", "utr",
})
STANDARD_NAMESPACE_ROOTS = (
    "http://fasb.org/", "http://xbrl.sec.gov/", "http://xbrl.ifrs.org/taxonomy/",
    "http://www.xbrl.org/", "https://fasb.org/", "https://xbrl.sec.gov/",
    "https://xbrl.ifrs.org/taxonomy/", "https://www.xbrl.org/",
)


def is_standard_concept(concept: str) -> bool:
    return concept.split(":", 1)[0] in STANDARD_PREFIXES


@dataclass(frozen=True)
class RawFact:
    concept: str  # qualified: "us-gaap:Revenues"
    unit: str  # "USD", "shares", "USD/shares"...
    start: date | None  # None for instants
    end: date
    value: Decimal
    accession: str
    form: str
    filed: date
    fy: int | None  # describes the FILING, not the fact: never used as the fact's year
    fp: str | None


def parse_companyfacts(body: bytes) -> tuple[str, list[RawFact]]:
    """Return (entity name, facts) for the standard taxonomies in the payload."""
    data = json.loads(body, parse_float=Decimal)
    entity = data.get("entityName", "")
    if not isinstance(entity, str):
        raise TypeError("the entity name is not text")
    facts: list[RawFact] = []
    for taxonomy, concepts in data.get("facts", {}).items():
        if taxonomy not in TAXONOMIES:
            continue
        for name, spec in concepts.items():
            for unit, rows in spec.get("units", {}).items():
                for r in rows:
                    if not isinstance(r["accn"], str) or not isinstance(r["form"], str):
                        raise TypeError("a fact's accession or form is not text")
                    facts.append(RawFact(
                        concept=f"{taxonomy}:{name}", unit=unit,
                        start=date.fromisoformat(r["start"]) if r.get("start") else None,
                        end=date.fromisoformat(r["end"]), value=Decimal(r["val"]),
                        accession=r["accn"], form=r["form"],
                        filed=date.fromisoformat(r["filed"]),
                        fy=r.get("fy"), fp=r.get("fp"),
                    ))
    return entity, facts
