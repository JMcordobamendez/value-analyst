"""What the most recent filings say about the present: the cover share count and the last
annual report. Both are facts of the last read, rewritten by every ``fetch``."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from valor.interim import is_interim_form
from valor.periods import is_annual_duration
from valor.sec.client import ANNUAL_FORMS, Filing
from valor.sec.facts import RawFact
from valor.splits import COVER_CONCEPT


def cover_count(raw: list[RawFact]) -> dict[str, Any]:
    """The share count on the cover of the filings of the latest filing day (10-K or 10-Q).

    The latest day is chosen first and only then validated: an accession of that day with no
    usable (positive) count makes the answer ``not_available`` (an older count is never used
    instead), and two different counts on that day are share classes the data do not label, so
    the total is not guessed (``unresolved_classes``) and the market capitalisation is null.
    Which accession is "the" count of a day is never decided by accession order. An issuer whose
    cover count is dimensional (Alphabet) has none at all in ``companyfacts``.
    """
    covers = [f for f in raw if f.concept == COVER_CONCEPT and f.unit == "shares"]
    if not covers:
        return {"status": "not_available"}
    latest_day = max(f.filed for f in covers)
    of_day = [f for f in covers if f.filed == latest_day]
    if any(not any(f.value > 0 for f in of_day if f.accession == accn)
           for accn in {f.accession for f in of_day}):
        return {"status": "not_available"}
    same = [f for f in of_day if f.value > 0]
    latest = max(same, key=lambda f: f.accession)
    values = sorted({f.value for f in same})
    # accession and form are those of the highest accession of the day, even for several classes
    found: dict[str, Any] = {
        "as_of": max(f.end for f in same).isoformat(), "filed": latest.filed.isoformat(),
        "accession": latest.accession, "form": latest.form}
    if len(values) > 1:
        return {"status": "unresolved_classes", "values": [str(v) for v in values], **found}
    return {"status": "ok", "shares": str(values[0]), **found}


def xbrl_lag(filings: Iterable[Filing], raw: list[RawFact]) -> dict[str, Any] | None:
    """The newest 10-K or 10-Q in the submissions filed after everything in ``companyfacts``.

    The XBRL data lag behind the filings: such a filing exists but its figures (and its cover
    count) are not in the facts yet. Amendments of annual reports do not count (they are not
    annual reports for this code); interim amendments do, as everywhere else.
    """
    if not raw:
        return None
    seen = max(f.filed for f in raw)
    later = [f for f in filings if (f.is_annual or is_interim_form(f.form)) and f.filed > seen]
    if not later:
        return None
    newest = max(later, key=lambda f: (f.filed, f.accession))
    return {"form": newest.form, "filed": newest.filed.isoformat(),
            "accession": newest.accession,
            "report_date": newest.report_date.isoformat() if newest.report_date else None}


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
