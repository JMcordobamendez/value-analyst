"""Core value types: sources, statuses, flags and the normalised ``Fact``."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Source(StrEnum):
    SEC_XBRL = "sec_xbrl"
    ESEF_XBRL = "esef_xbrl"
    PDF = "pdf"
    QUOTE = "quote"
    FX = "fx"
    MANUAL = "manual"


class Status(StrEnum):
    OFFICIAL = "official"
    OFFICIAL_INCONSISTENT = "official_inconsistent"
    PDF_CHECKED = "pdf_checked"
    PDF_CHECKED_PARTIAL = "pdf_checked_partial"
    PDF_SINGLE = "pdf_single"
    CONFLICT = "conflict"
    UNVERIFIED = "unverified"
    MISSING = "missing"
    NOT_MEANINGFUL = "not_meaningful"


class Flag(StrEnum):
    ESTIMATE = "estimate"
    JUDGEMENT = "judgement"
    CARVE_OUT = "carve_out"  # a year from combined (carve-out) statements, not a standalone report
    INTERIM = "interim"  # unaudited, from a quarterly or half-year report: never in the 10 years
    RESTATED = "restated"
    BASIS_BREAK = "basis_break"
    IMAGE = "image"  # read in a picture of a report: there is no text to check it with
    # The newest annual filing that presents this year no longer reports the line (it may now sit
    # inside another line): the value stays, as that older filing printed it. Mark N.
    NOT_IN_LATEST_PRESENTATION = "not_in_latest_presentation"


# Why a value is null. These are plain strings (some carry a suffix, e.g. ``conflict:concepts``);
# the ones written by more than one module are named here so that they cannot drift apart.
# the basis register's event of a change that restated past balances, and the gap of what such a balance
# does not bring (esef/restated.py)
RESTATED_BASIS = "restated_basis"
NOT_IN_RESTATED = "not_in_restated_balance"
PROPERTY_NOT_REPEATED = "property_not_repeated"  # the newest report of the year is silent, no restatement
PAID_AS_RECEIPT = "paid_tagged_as_receipt"  # an ESEF payment with the sign of a receipt (normalise.py)
RENTS_AND_SALES_APART = "rents_and_sales_apart"  # tagged apart: the revenue is their sum
GROSS_OVER_RENTS = "gross_over_rents"  # no gross profit nor gross margin over a revenue that is the rents
NOT_READ_IN_PDF = "not_read_in_pdf"  # a line of a PDF year with a row nobody read
NOT_TAGGED = "not_tagged"  # the filer reports the year but does not tag the line
NO_FILING_FOR_YEAR = "no_filing_for_year"  # before the first report we have: a short history
# The same absence BETWEEN two years that have a report: not a short history, a report that is
# missing (``Grid.v`` tells them apart).
FILING_MISSING = "filing_missing"
# The filer tags a concept that could be this line or another (``ambiguous_concept:<concept>``),
# and none of the line's candidates: a gap that names the cause, never a zero.
AMBIGUOUS_CONCEPT = "ambiguous_concept"
NO_MAPPING = "no_mapping"  # the concept is reported but nothing maps it (or an override was removed)
SPLIT_ADJUSTMENT_UNKNOWN = "split_adjustment_unknown"
# A metric that needs more years than exist (a 10-year CAGR for a company listed two years ago):
# never computed on fewer years without saying so. Written by the metrics of Plan 2.
INSUFFICIENT_HISTORY = "insufficient_history"
# An ESEF year whose report gives the line only in a note (block-tagged text, no figure): the line is
# in the report, so it is not "not tagged", which a metric may read as zero (Plan 5).
NOTE_ONLY = "note_only"
# The filer tags the line for the year, but in a currency other than the reporting one (a change of
# presentation currency): ``other_currency:<units>``, never "not tagged" (Plan 5).
OTHER_CURRENCY = "other_currency"

# Statuses whose value must be null: there is no code path that fills these.
NULL_STATUSES = frozenset(
    {Status.MISSING, Status.UNVERIFIED, Status.CONFLICT, Status.NOT_MEANINGFUL}
)


@dataclass(frozen=True)
class Fact:
    """One normalised figure: a chart line for one fiscal year, with provenance."""

    company_id: str
    line_item: str
    fiscal_year: int
    period_end: str  # ISO date; for flows the end of the period
    source: Source
    status: Status
    period_start: str | None = None  # None for instants
    value: Decimal | None = None
    unit: str | None = None  # "USD", "EUR", "shares", "USD/shares"...
    currency: str | None = None
    scale: int = 1  # XBRL values are stored absolute
    document: str | None = None  # accession number / filing id / PDF file
    concept: str | None = None  # qualified name for XBRL, e.g. "us-gaap:Revenues"
    page: int | None = None  # PDF only
    label: str | None = None  # PDF only: printed row label
    reason: str | None = None  # why value is null
    flags: tuple[Flag, ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)  # alt values, restatement, identities...

    def __post_init__(self) -> None:
        if self.status in NULL_STATUSES and self.value is not None:
            raise ValueError(f"{self.status} fact must have value None")
        if self.status in NULL_STATUSES and not self.reason:
            raise ValueError(f"{self.status} fact needs a reason")
        if self.status not in NULL_STATUSES and self.value is None:
            raise ValueError(f"{self.status} fact needs a value")
