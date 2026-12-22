"""Recorded measures and kinds for the real estate tests, and the frozen Grupo Insur."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from decimal import Decimal
from typing import Any

from valor.realestate import Kind
from valor.store import Company

THOUSAND = Decimal(1000)
OWNER = Kind("property_owner", None, None, {}, None)
MIXED = Kind("developer", "property_owner", None, {}, None)
MIXED_SWAPPED = Kind("property_owner", "developer", None, {}, None)
GENERAL = Kind("general", None, None, {}, None)


def entry(measure: str, year: int, thousands: Any = None, *, value: Any = None, effect: str | None = None,
          holders: str | None = None, ident: int = 1) -> dict[str, Any]:
    """A recorded measure as ``printed.PrintedMeasure.as_entry`` gives it, without the path of the PDF.
    ``thousands`` is a figure of money in thousands; ``value`` is stored as it is."""
    if thousands is not None:
        value = Decimal(str(thousands)) * THOUSAND
    nav = measure in ("nav", "nav_per_share")
    return {"id": ident, "measure": measure, "fiscal_year": year,
            "value": None if value is None else str(value), "effect": effect, "currency": "EUR",
            "printed": [], "quotes": [], "definition": None, "definition_page": None,
            "basis": "nta" if nav else None, "appraiser": "CBRE" if nav else None, "holders": holders,
            "later": None, "pdf_sha256": "0" * 64, "reason": "printed"}


def printed(*entries: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """``detail.printed_measures``: year -> measure -> entry."""
    out: dict[str, dict[str, Any]] = {}
    for e in entries:
        out.setdefault(str(e["fiscal_year"]), {})[e["measure"]] = e
    return out


def of_kind(company: Company, kind: Kind, entries: Sequence[Mapping[str, Any]] = ()) -> Company:
    detail = {k: v for k, v in (company.detail or {}).items() if k != "kind"}
    detail["kind"] = asdict(kind)
    if entries:
        detail["printed_measures"] = printed(*entries)
    return replace(company, detail=detail)
