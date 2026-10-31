"""The register of accounting-basis changes that break the comparability of an average.

Only what the tags show reliably is detected here, for each standard its lease event: the adoption of
ASC 842 (US GAAP: operating leases on the balance sheet) and of IFRS 16 (every lease on the balance
sheet, from 2019). The first balance sheet with a right-of-use asset or a lease liability of the new
standard is the first on the new basis, so the average of it and the year before straddles the
change. IFRS 16 moves more than the balance sheet (EBIT, finance costs and the cash flows too): the
report says so in a note on the tables whose years cross it (``report.basis_notes``). Other changes
(ASC 606, IFRS 15, IFRS 9) are not tagged as such: they are readings of the skill (``readings.py``).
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
# The IFRS 16 elements (taxonomy 2017 on): they did not exist under IAS 17.
IFRS16_CONCEPTS = (
    "ifrs-full:RightofuseAssets",
    "ifrs-full:LeaseLiabilities",
    "ifrs-full:CurrentLeaseLiabilities",
    "ifrs-full:NoncurrentLeaseLiabilities",
)
EVENT_CONCEPTS = {"asc842": ASC842_CONCEPTS, "ifrs16": IFRS16_CONCEPTS}
# The events the tags can show, by accounting standard.
STANDARD_EVENTS = {"us-gaap": ("asc842",), "ifrs-full": ("ifrs16",)}

# The balance lines that start to include the leases (an asset and a liability each). IFRS 16 also
# brings the lease lines and, by the transition method, the equity.
BASIS_LINES: dict[str, tuple[str, ...]] = {
    "asc842": ("total_assets", "other_noncurrent_assets", "total_current_liabilities",
               "other_current_liabilities", "other_noncurrent_liabilities", "total_liabilities",
               "total_liabilities_and_equity"),
    "ifrs16": ("total_assets", "ppe_net", "rou_assets", "other_noncurrent_assets",
               "total_current_liabilities", "lease_current", "lease_noncurrent", "total_liabilities",
               "total_liabilities_and_equity", "equity_attrib", "total_equity"),
}


def detect_basis_events(raw: list[RawFact], labels: YearLabels, facts: list[Fact],
                        standard: str = "us-gaap") -> list[dict[str, Any]]:
    """The events found in the annual reports, only when an earlier year with a balance sheet
    exists to be compared with."""
    events = []
    for event in STANDARD_EVENTS.get(standard, ()):
        # a tag at zero is no lease on the balance sheet (Micron tags zeros a year early)
        tagged = [f for f in raw if f.concept in EVENT_CONCEPTS[event] and f.start is None
                  and f.value != 0 and is_annual_form(f.form) and f.end in labels.annual_ends]
        if not tagged:
            continue
        first = min(tagged, key=lambda f: (f.end, f.filed, f.concept))
        year = labels.label(first.end)[0]
        earlier = [f for f in facts if f.line_item == "total_assets" and f.fiscal_year < year
                   and f.value is not None]
        if not earlier:
            continue
        events.append({"id": event, "first_fiscal_year": year, "period_end": first.end.isoformat(),
                       "lines": list(BASIS_LINES[event]),
                       "evidence": f"{first.concept} first tagged at {first.end.isoformat()} in "
                                   f"{first.accession}"})
    return events


def basis_coverage(facts: list[Fact], standard: str = "us-gaap") -> dict[str, Any]:
    """What was checked and over which fiscal years, so that an empty register cannot be read
    as "no basis change": it only says that none of ``checked`` showed in these years."""
    years = sorted({f.fiscal_year for f in facts
                    if f.line_item == "total_assets" and f.value is not None})
    return {"checked": list(STANDARD_EVENTS.get(standard, ())),
            "years": [years[0], years[-1]] if years else None}
