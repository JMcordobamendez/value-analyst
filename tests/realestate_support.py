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


# ---- the report: Grupo Insur with the records of the spec, and a synthetic Merlin --------------------

LATER = {"amount": "28310000", "figure": "28310", "page": 91, "scale": "thousands",
         "quote": "On 4 February 2026 the bond was extended to December 2030", "quote_page": 93,
         "until": 2030}


def with_entry(found: Mapping[str, Any], **changes: Any) -> dict[str, Any]:
    return {**found, **changes}


INSUR_PRINTED = [
    entry("fair_value_change", 2025, 14_322, effect="raises"),
    entry("fair_value_change", 2024, 8_587, effect="raises"),
    entry("jv_result_in_operating_result", 2025, 8_003, effect="raises"),
    entry("jv_result_in_operating_result", 2024, 3_167, effect="raises"),
    entry("disposal_and_bargain_gains", 2025, 96, effect="raises"),
    entry("disposal_and_bargain_gains", 2024, 406, effect="lowers"),
    entry("total_debt", 2025, 235_110),
    entry("total_debt", 2024, 255_305),
    with_entry(entry("debt_due_3y", 2025, 123_077), later=LATER, printed=[
        {"figure": "94172", "page": 91, "scale": "thousands"},
        {"figure": "16958", "page": 95, "scale": "thousands"},
        {"figure": "11947", "page": 95, "scale": "thousands"}]),
    entry("company_net_debt", 2025, 137_347),
    entry("company_net_debt", 2024, 185_846),
    entry("ltv", 2025, value="0.315"),
    entry("ltv", 2024, value="0.403"),
    entry("jv_net_debt_share", 2025, 20_020),
    entry("diluted_shares", 2023, value=18_484_456),
    entry("diluted_shares", 2024, value=18_420_963),
    entry("diluted_shares", 2025, value=18_335_482),
    entry("rent_result", 2025, 15_651),
    entry("development_result", 2025, 38_648),
    entry("development_one_off_sales", 2025, 10_042, effect="raises"),
    entry("development_one_off_sales", 2024, effect="absent"),
    entry("development_inventory", 2024, 229_101),
    entry("development_inventory", 2025, 160_842),
    entry("development_margin", 2025, value="0.197"),
    with_entry(entry("nav", 2025, 421_206, holders="parent"), basis="assets_less_debt"),
    with_entry(entry("nav", 2024, 399_969, holders="all"), basis="assets_less_debt"),
]

MERLIN_PRINTED = [
    entry("total_debt", 2025, 4_967_543),
    entry("total_debt", 2024, 4_800_000),
    entry("fair_value_change", 2025, 493_846, effect="raises"),
    entry("jv_result_in_operating_result", 2025, effect="absent"),
    entry("disposal_and_bargain_gains", 2025, 1_000, effect="raises"),
    entry("debt_due_3y", 2025, 2_070_275),
    entry("average_debt_cost", 2025, value="0.0269"),
    entry("company_net_debt", 2025, 3_742_600),
    entry("ltv", 2025, value="0.289"),
    entry("epra_earnings", 2025, 297_200),
    entry("shareholder_distributions", 2025, 236_000),
    entry("nav", 2025, 8_660_000, holders="parent"),
    with_entry(entry("nav_per_share", 2025, value="15.36"), basis="nta"),
    with_entry(entry("occupancy", 2025, value="0.956"), definition="Leased area over lettable area"),
    entry("diluted_shares", 2024, value=509_857_000),
    entry("diluted_shares", 2025, value=562_702_000),
]
