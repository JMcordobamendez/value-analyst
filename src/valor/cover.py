"""What the most recent filings say about the present: the cover share count and the last
annual report. Both are facts of the last read, rewritten by every ``fetch``."""

from __future__ import annotations

from typing import Any

from valor.periods import is_annual_duration
from valor.sec.client import ANNUAL_FORMS
from valor.sec.facts import RawFact
from valor.splits import COVER_CONCEPT


def cover_count(raw: list[RawFact]) -> dict[str, Any]:
    """The share count on the cover of the latest filing that has one (10-K or 10-Q).

    Two different counts in that filing are share classes the data do not label: the total is
    not guessed (``unresolved_classes``), so the market capitalisation comes out null. An issuer
    whose cover count is dimensional (Alphabet) has none at all in ``companyfacts``.
    """
    covers = [f for f in raw if f.concept == COVER_CONCEPT and f.unit == "shares"]
    if not covers:
        return {"status": "not_available"}
    latest_day = max(f.filed for f in covers)  # the latest filing first, then validate it
    same = [f for f in covers if f.filed == latest_day and f.value > 0]
    if not same:
        return {"status": "not_available"}
    latest = max(same, key=lambda f: f.accession)
    values = sorted({f.value for f in same})  # filings of one day: which is "the" count is not
    found: dict[str, Any] = {  # decided by accession order, so different counts stay unresolved
        "as_of": max(f.end for f in same).isoformat(), "filed": latest.filed.isoformat(),
        "accession": latest.accession, "form": latest.form}
    if len(values) > 1:
        return {"status": "unresolved_classes", "values": [str(v) for v in values], **found}
    return {"status": "ok", "shares": str(values[0]), **found}


def last_annual_report(raw: list[RawFact]) -> dict[str, Any] | None:
    """The latest original annual report (amendments and 10-Qs do not count), or None."""
    annual = [f for f in raw if f.form in ANNUAL_FORMS]
    flows = [f for f in annual if is_annual_duration(f.start, f.end)]
    if not flows:
        return None
    latest = max(flows, key=lambda f: (f.filed, f.accession))
    of_filing = [f for f in flows if f.accession == latest.accession]
    return {"accession": latest.accession, "filed": latest.filed.isoformat(),
            "period_end": max(f.end for f in of_filing).isoformat(), "form": latest.form}
