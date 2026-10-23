"""The register of accounting-basis changes that break the comparability of an average.

Only what the tags show reliably is detected here: the adoption of ASC 842 (operating leases on
the balance sheet), whose first balance sheet is the first one with an operating-lease asset or
liability. The comparatives are not restated (modified retrospective), so the year before has
the old basis and the average of the two straddles the change. Other changes (ASC 606, IFRS 16,
IFRS 15) are not tagged as such and are registered by later plans.
"""

from __future__ import annotations

from typing import Any

from valor.model import Fact
from valor.periods import YearLabels, is_annual_form
from valor.sec.facts import RawFact

ASC842_CONCEPTS = (
    "us-gaap:OperatingLeaseRightOfUseAsset",
    "us-gaap:OperatingLeaseLiability",
    "us-gaap:OperatingLeaseLiabilityNoncurrent",
    "us-gaap:OperatingLeaseLiabilityCurrent",
)

# The balance lines that start to include operating leases (an asset and a liability each).
BASIS_LINES: dict[str, tuple[str, ...]] = {
    "asc842": ("total_assets", "other_noncurrent_assets", "total_current_liabilities",
               "other_current_liabilities", "other_noncurrent_liabilities", "total_liabilities",
               "total_liabilities_and_equity"),
}


def detect_basis_events(raw: list[RawFact], labels: YearLabels,
                        facts: list[Fact]) -> list[dict[str, Any]]:
    """The events found in the annual reports, only when an earlier year with a balance sheet
    exists to be compared with."""
    # a tag at zero is no lease on the balance sheet (Micron tags zeros a year early)
    tagged = [f for f in raw if f.concept in ASC842_CONCEPTS and f.start is None and f.value != 0
              and is_annual_form(f.form) and f.end in labels.annual_ends]
    if not tagged:
        return []
    first = min(tagged, key=lambda f: (f.end, f.filed, f.concept))
    year = labels.label(first.end)[0]
    earlier = [f for f in facts if f.line_item == "total_assets" and f.fiscal_year < year
               and f.value is not None]
    if not earlier:
        return []
    return [{"id": "asc842", "first_fiscal_year": year, "period_end": first.end.isoformat(),
             "lines": list(BASIS_LINES["asc842"]),
             "evidence": f"{first.concept} first tagged at {first.end.isoformat()} in "
                         f"{first.accession}"}]


def basis_coverage(facts: list[Fact]) -> dict[str, Any]:
    """What was checked and over which fiscal years, so that an empty register cannot be read
    as "no basis change": it only says that none of ``checked`` showed in these years."""
    years = sorted({f.fiscal_year for f in facts
                    if f.line_item == "total_assets" and f.value is not None})
    return {"checked": list(BASIS_LINES), "years": [years[0], years[-1]] if years else None}
