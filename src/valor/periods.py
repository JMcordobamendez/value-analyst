"""Annual periods and the filer's own fiscal-year labels, derived from the facts' periods.

``fy``/``fp`` in SEC data describe the filing, not the fact: a 2020 comparative inside the
FY2021 10-K carries ``fy=2021``. The label of a period is therefore taken from the annual
filing whose own period it is, never from the fact itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from valor.sec.client import ANNUAL_FORMS
from valor.sec.facts import RawFact

ANNUAL_MIN_DAYS = 350  # 52/53-week years included
ANNUAL_MAX_DAYS = 380
_STANDARD = ("us-gaap:", "ifrs-full:")
# The form of a fact read from an ESEF/UKSEF annual financial report (filings.xbrl.org): it has no SEC
# form, and it is an annual report like a 10-K.
ESEF_FORM = "ESEF"
ANNUAL_REPORT_FORMS = (*ANNUAL_FORMS, ESEF_FORM)


def is_annual_form(form: str) -> bool:
    return form.removesuffix("/A") in ANNUAL_REPORT_FORMS


def is_annual_duration(start: date | None, end: date) -> bool:
    if start is None:
        return False
    return ANNUAL_MIN_DAYS <= (end - start).days <= ANNUAL_MAX_DAYS


@dataclass(frozen=True)
class YearLabels:
    own: dict[date, int]  # period end -> label, from the annual filing of that period
    annual_ends: frozenset[date]  # every end with an annual-duration fact (own or comparative)

    def label(self, end: date) -> tuple[int, bool]:
        """(fiscal year label, derived). Derived means no annual filing is for this period."""
        if end in self.own:
            return self.own[end], False
        if not self.own:
            return end.year, True
        nearest = min(self.own, key=lambda known: abs((end - known).days))
        return self.own[nearest] + round((end - nearest).days / 365.25), True


def build_year_labels(facts: list[RawFact]) -> YearLabels:
    annual = [f for f in facts if is_annual_form(f.form) and f.concept.startswith(_STANDARD)]
    annual_ends = frozenset(f.end for f in annual if is_annual_duration(f.start, f.end))

    by_accession: dict[str, list[RawFact]] = {}
    for f in annual:
        if f.form in ANNUAL_REPORT_FORMS and f.fy is not None:  # originals only, not amendments
            by_accession.setdefault(f.accession, []).append(f)

    # end -> (filed, accession, label); the earliest filing wins, the accession breaks a tie
    own: dict[date, tuple[date, str, int]] = {}
    for facts_of_filing in by_accession.values():
        flows = [f for f in facts_of_filing if is_annual_duration(f.start, f.end)]
        if not flows:
            continue
        end = max(f.end for f in flows)
        filed = min(f.filed for f in facts_of_filing)
        accession = facts_of_filing[0].accession
        label = facts_of_filing[0].fy
        assert label is not None
        if end not in own or (filed, accession) < own[end][:2]:
            own[end] = (filed, accession, label)
    return YearLabels({e: v[2] for e, v in own.items()}, annual_ends)
