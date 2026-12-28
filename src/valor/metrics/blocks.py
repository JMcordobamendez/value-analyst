"""Balance-sheet building blocks shared by the metrics: debt, liquidity, capital.

Financial debt is short-term plus long-term loans and bonds. Lease liabilities and the
obligations for client funds are NOT in it (they have their own lines). The liquid assets are
cash plus the lines the chart marks as highly liquid; the non-current marketable securities are
a variant, never the headline; restricted cash and client funds are never subtracted.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor import banktags, docmarks
from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing, signed
from valor.chart import load_chart
from valor.debtsigns import (
    BALANCE,
    CARRIED_KEY,
    DETAIL_KEY,
    DISCOUNTS_KEY,
    INTEREST,
    INTEREST_PAID,
    LEASE_KEY,
    LEASE_LINES,
    LEASE_TOTAL,
    NOTE_KEY,
    OTHER_DEBT_NOTE,
    PRINCIPAL,
    SHORT_KEY,
    TOTAL,
    TOTAL_TOLERANCE,
    TOTALS_KEY,
    current_fit,
    discount_allowance,
    load_current,
    load_split,
)
from valor.model import NOT_READ_IN_PDF, NOT_TAGGED, Flag, Status
from valor.numbers import unit_of

_LEASE_LINES = LEASE_LINES
# Under IFRS 16 only: each of them means that there are lease liabilities (the right-of-use asset, their
# interest, their principal), tagged or not. Other financial liabilities are no evidence: derivatives too.
_LEASE_EVIDENCE = (("rou_assets", "ifrs-full:RightofuseAssets"),
                   ("lease_interest", "ifrs-full:InterestExpenseOnLeaseLiabilities"),
                   ("lease_principal_paid",
                    "ifrs-full:PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities"))
LEASES_NOT_TAGGED = "lease_liabilities_not_tagged"
LEASES_TOTAL_ONLY = "lease_total_not_split"
# A right-of-use asset below 0.1 % of the total assets moves no figure that can be read, and a gap would blank
# every figure that counts the leases (Insur: 0.08 to 0.27 M of right-of-use assets).
LEASES_NOT_MATERIAL = Decimal("0.001")
LEASE_CARRIED_KEY = "lease_gap_carried"
BORROWINGS_UNREAD = "debt_borrowings_unread"
# Debt concepts that already contain the finance leases (see ``leases``).
DEBT_WITH_LEASES = frozenset({"us-gaap:DebtAndCapitalLeaseObligations",
                              "us-gaap:LongTermDebtAndCapitalLeaseObligations",
                              "us-gaap:LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
                              "us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent"})


def invested_capital_lines(*, with_leases: bool = False) -> tuple[str, ...]:
    """The chart lines ``invested_capital`` reads, for the basis-break check of its average."""
    own = ("total_equity", "equity_attrib", "minorities_bs", "temporary_equity", "st_debt",
           "lt_debt", *ev_cash_lines())
    return (*own, *_LEASE_LINES) if with_leases else own


def _judged(part: Val) -> Val:
    # only an assumed zero is a judgement; a note that the figure was derived is not
    zero = any(note.startswith(ASSUMED_ZERO) for note in part.notes)
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if zero else part


def debt_interest_reported(g: Grid, y: int) -> bool:
    """Does the filer report interest on debt, or in a way that cannot be read? Then an untagged
    debt line is a gap ("no lo sé"), never an assumed zero. The one guard ``financial_debt``, the
    Graham liquidity test and the interim balance sheet (``latest._balance`` supplies the interest
    fact, this reads it) all use.

    Interest read from a total of finance costs (a judgement candidate: InterestExpenseNonoperating,
    InterestAndDebtExpense) counts as evidence of debt interest too: a total that may hold debt
    interest cannot rule debt out. The cost: a debt-free filer whose total holds other finance
    costs gets a gap (pinned in tests/test_interest_totals.py). Unusable (a conflict, an unmapped
    concept) is not "no interest" either."""
    interest = g.v("interest_expense_debt", y)
    return (interest.value is not None and interest.value > 0) or (
        interest.value is None and interest.reason != NOT_TAGGED)


def _excess_over_read(g: Grid, y: int) -> tuple[list[str], bool, bool]:
    """Of the totals of debt the filing tags, those the lines read do not reach (the long-term debt is
    partial), whether some total is only reached counting the leases (it may hold them, or hide a part), and
    whether some total is slightly above the debt read. An excess explained by the discount and issue costs of
    the date, or by rounding, is the difference between a principal and its carrying amount; above that but
    under 2 % of the total it does not make a gap, only a judgement. Nothing is said while a line of the debt
    is a gap for a reason of its own."""
    lines = [g.v(line, y) for line in ("st_debt", "lt_debt")]
    if any(x.value is None and x.reason != NOT_TAGGED for x in lines):
        return [], False, False
    detail = g.detail("lt_debt", y)
    debt = [v for line in ("st_debt", "lt_debt") if (v := g.v(line, y).value) is not None]
    held = [] if _tags_hold_leases(g, y) else [v for line in _LEASE_LINES
                                                if (v := g.v(line, y).value) is not None]
    discount = discount_allowance(detail.get(DISCOUNTS_KEY, ()))
    above, by_leases, slight = [], False, False
    for total in detail.get(TOTALS_KEY, ()):
        value = Decimal(total["value"])

        def excess(read: list[Decimal], value: Decimal = value) -> Decimal:
            """What the total has above ``read`` that rounding and discount do not explain, or 0."""
            over, rounding = value - sum(read), sum(unit_of(x) / 2 for x in (value, *read))
            return over if over > rounding + discount else Decimal(0)

        if excess([*debt, *held]) >= value * TOTAL_TOLERANCE:
            above.append(total["concept"])
        else:
            slight = slight or excess([*debt, *held]) > 0
            by_leases = by_leases or excess(debt) >= value * TOTAL_TOLERANCE
    return above, by_leases, slight


def _no_short_debt(g: Grid, y: int) -> bool:
    short = g.v("st_debt", y)
    return short.value == 0 or short.reason == NOT_TAGGED


def unread_concepts(g: Grid, y: int) -> list[dict[str, str]]:
    """The concepts that make the long-term debt of a year a gap (``detail.debt_signs`` and
    ``detail.debt_totals``, set at ingestion), as ``concept``, ``value`` and ``kind``; empty when none does.
    Interest and principal explain nothing only while no short-term debt is read: with some, they are that
    debt's. Interest paid says nothing either without a borrowing flow in the year: fees and leases are paid
    too."""
    above = _excess_over_read(g, y)[0]
    if above:
        return [t for t in g.detail("lt_debt", y)[TOTALS_KEY] if t["concept"] in above]
    if g.v("lt_debt", y).reason != NOT_TAGGED:
        return []
    alone = _no_short_debt(g, y)
    borrowed = alone and any(g.v(line, y).value for line in ("debt_issued", "debt_repaid"))
    counts = {BALANCE: True, PRINCIPAL: alone, INTEREST: alone, INTEREST_PAID: borrowed}
    signs = [s for s in g.detail("lt_debt", y).get(DETAIL_KEY, ()) if counts[s["kind"]]]
    short, current = g.v("st_debt", y).value, load_current()
    if short is not None and current_fit([s for s in signs if s["concept"] in current], short):
        signs = [s for s in signs if s["concept"] not in current]  # inside the short-term debt read
    return signs


def unread_debt(g: Grid, y: int) -> Val | None:
    """The gap of a year whose filing shows debt the lines do not hold, or None: a long-term debt that is not
    tagged beside debt in concepts no line reads, or one that is below a total the filing tags
    (``unread_concepts``). A debt repaid during the year, with its interest and no debt line at all, is a gap
    too: from here it cannot be told from a debt that is not read."""
    if carried := g.detail("lt_debt", y).get(CARRIED_KEY):  # the last annual verdict (latest.py)
        return missing(f"lt_debt@{y}", str(carried))
    found = unread_concepts(g, y)
    if not found:
        return None
    if found[0]["kind"] == TOTAL:
        why = "debt_total_above_debt_read"
    elif any(s["concept"] in load_split() for s in found):
        why = BORROWINGS_UNREAD
    elif all(s["kind"] in (INTEREST, INTEREST_PAID) for s in found):
        why = "not_tagged_but_debt_interest_unread"
    else:
        why = "not_tagged_but_debt_concept_unread"
    concepts = "+".join(s["concept"] for s in found)
    return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}({why}:{concepts})")


def short_unread_concepts(g: Grid, y: int) -> list[dict[str, str]]:
    """The short-term borrowings no line reads that make the debt of a year a gap although its long-term debt
    is read (``detail.debt_current_signs``, judged at ingestion)."""
    return g.detail("lt_debt", y).get(SHORT_KEY, [])


def unread_short_debt(g: Grid, y: int) -> Val | None:
    """The gap of ``short_unread_concepts``, or None. Of the short-term debt: the long-term one is read."""
    found = short_unread_concepts(g, y)
    if not found:
        return None
    concepts = "+".join(s["concept"] for s in found)
    return missing(f"st_debt@{y}", f"missing_input:st_debt@{y}({BORROWINGS_UNREAD}:{concepts})")


def tagged_debt(g: Grid, y: int) -> Decimal | None:
    """The most debt the filing tags for a year: the debt lines together, or the ``Borrowings`` it tags beside
    them; None without either. Only to check a recorded total against (``printed.cross_checks``)."""
    found = [v for line in DEBT_LINES if (v := g.v(line, y).value) is not None]
    detail = g.detail("lt_debt", y)
    whole = [Decimal(s["value"]) for key in (TOTALS_KEY, DETAIL_KEY) for s in detail.get(key, ())
             if s["concept"] == "ifrs-full:Borrowings"]
    return max([sum(found, Decimal(0)), *whole]) if found or whole else None


def _no_balance_sheet(g: Grid, y: int) -> bool:
    """The year has its balance sheet rows and not one of them has a figure."""
    rows = [line.id for line in load_chart().lines if line.statement == "bs" and g.has_row(line.id, y)]
    return (bool(rows) and g.v("lt_debt", y).reason == NOT_TAGGED
            and all(g.v(line, y).value is None for line in rows))


TOTAL_DEBT = "total_debt"
TOTAL_LEASES = "total_leases"
GENERAL_MEASURES = (TOTAL_DEBT, TOTAL_LEASES)  # what a general company may record from a page
DEBT_LINES = ("st_debt", "lt_debt")  # the tagged ones
TOTAL_DEBT_NOT_RECORDED = "total_debt_not_recorded"
TOTAL_LEASES_NO_AMOUNT = "total_leases_no_own_amount"  # an at-most record, as a recorded figure
PRINTED_NOTE = "printed_measure"
AGAINST_TAG = "record_against_tag"
SIGNED_TAGS = {"loan_impairment": "loan_impairment"}  # measure -> its tags, where either sign can be recorded
UNQUALIFIED = "record_without_qualifier"  # made before the company was of a kind that asks for one
PARENT_UNPROVEN = "record_of_parent_document"  # of the parent's accounts, nothing saying it is the group's


OFF_SCALE = "record_off_scale"  # :<measure or line>
# a thousand or a million times, either way: what a scale read wrong does; any other difference is not one
SCALE_FACTORS = (Decimal(1000), Decimal(1_000_000))
SCALE_SLACK = Decimal("1.25")
FAIR_VALUE_TAG = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"
# the measures of a bank that stand in for a tag of ``banktags.TAGS``
REPLACES_TAG = {"customer_loans": "loans", "net_interest_income": "net_interest_income",
                "gross_income": "gross_income", "loan_impairment": "loan_impairment",
                "insurance_liabilities": "insurance_liabilities"}
# measure -> the tagged line of the same money
TAGGED_LINE = {"dividends_paid": "dividends_paid", "share_repurchases": "buybacks"}
# shares: any of the counts of the accounts, each on its own
SHARE_MEASURES = ("shares_outstanding", "diluted_shares")
SHARE_LINES = ("shares_diluted", "shares_basic")


def off_scale(value: Decimal, tags: Sequence[Decimal]) -> bool:
    """Whether every figure tagged, sizes only, is a factor of scale away from ``value``. A zero on either
    side says nothing."""
    size, held = abs(value), [abs(tag) for tag in tags if tag]
    if not size or not held:
        return False
    return all(any(factor / SCALE_SLACK <= max(size, tag) / min(size, tag) <= factor * SCALE_SLACK
                   for factor in SCALE_FACTORS) for tag in held)


def _tags_of(g: Grid, measure: str, y: int) -> list[Decimal]:
    """What the filing tags to compare a record with; nothing where it tags nothing."""
    figures = g.raw.get(y, {})
    if measure == TOTAL_DEBT:
        debt = tagged_debt(g, y)
        return [] if debt is None else [debt]
    if measure == TOTAL_LEASES:
        held = [v for line in LEASE_LINES if (v := g.v(line, y).value) is not None]
        return [sum(held, Decimal(0))] if held else []
    if measure in TAGGED_LINE:
        found = g.v(TAGGED_LINE[measure], y).value
        return [] if found is None else [found]
    if measure in SHARE_MEASURES:
        return [v for line in SHARE_LINES if (v := g.v(line, y).value) is not None]
    if measure == "fair_value_change":
        return [Decimal(raw)] if (raw := figures.get(FAIR_VALUE_TAG)) else []
    if measure == "operating_costs":  # two tags added up, each as the formula reads it
        read = [next((figures[c] for c in banktags.TAGS[key] if c in figures), banktags.CONFLICT)
                for key in ("administrative_expense", "depreciation")]
        return [] if banktags.CONFLICT in read else [sum(Decimal(value) for value in read)]
    if key := REPLACES_TAG.get(measure):
        return [Decimal(value) for concept in banktags.TAGS[key]
                if (value := figures.get(concept)) not in (None, banktags.CONFLICT)]
    return []


def off_scale_of(g: Grid, entry: Mapping[str, Any]) -> str | None:
    """A record a thousand or a million times its tag, or the other way round: one of the two was read at
    another scale, and nothing here can tell which. An insurer's lines are compared in ``insurer``."""
    measure, y = entry.get("measure", ""), entry.get("fiscal_year")
    if y is None or entry.get("value") is None or not off_scale(signed(entry), _tags_of(g, measure, y)):
        return None
    return f"{OFF_SCALE}:{measure}"


def against_tag(g: Grid, entry: Mapping[str, Any]) -> str | None:
    """A record of the other sign than every figure the filing tags for it: which of the two is right cannot
    be told, so neither is read."""
    if (key := SIGNED_TAGS.get(entry.get("measure", ""))) is None:
        return None
    figures = g.raw.get(entry["fiscal_year"], {})
    tags = [Decimal(value) for concept in banktags.TAGS[key]
            if (value := figures.get(concept)) not in (None, banktags.CONFLICT)]
    opposite = bool(tags) and all(tag * signed(entry) < 0 for tag in tags)
    return f"{AGAINST_TAG}:{entry['measure']}" if opposite else None


def unqualified(g: Grid, entry: Mapping[str, Any]) -> str | None:
    """Why a record is not read: it lacks a qualifier its kind asks of every record, or it says the opposite
    of its tag."""
    given = entry.get("qualifiers") or {}
    lacking = next((q for q in g.spec.qualifiers if q not in given), None)
    if lacking is not None:
        return f"{UNQUALIFIED}:{lacking}"
    if docmarks.PARENT_ONLY in entry.get("marks", ()) and entry.get("group_page") is None:
        return PARENT_UNPROVEN  # recorded before the document was said to hold the parent's accounts
    return against_tag(g, entry) or off_scale_of(g, entry)


def recorded(g: Grid, measure: str, y: int, reason: str) -> Val:
    """The figure ``valor printed-measure`` recorded for year ``y``, with the sign its effect gave it: read on
    a page and quoted by hand, so a half-checked figure (P½) and always a judgement (J). Without a record it
    is a gap with ``reason``."""
    name = f"{measure}@{y}"
    entry = g.recorded(measure, y)
    if entry is None:
        return missing(name, reason)
    if why := unqualified(g, entry):
        return missing(name, why)
    flags = {Flag.JUDGEMENT}
    if image := entry.get("image"):
        anchor = image["anchor"]
        # a later filing may have restated the figure the picture was tied to: then the tie is gone
        if anchor is not None and g.v(anchor["line"], y).value != Decimal(anchor["value"]):
            return missing(name, f"image_anchor_broken:{measure}")
        flags.add(Flag.IMAGE)
    return Val(name, signed(entry), Status.PDF_CHECKED_PARTIAL, flags=frozenset(flags),
               notes=(PRINTED_NOTE, *docmarks.notes_of(entry, measure, y)), inputs=(name,),
               detail={"printed_measure_id": entry["id"]},
               bases=g.bases(measure, y, entry.get("pdf_sha256")))


def financial_debt(g: Grid, y: int) -> Val:
    """The total debt recorded from the page, when there is one for the year, is the debt. It wins in any
    company, also over a figure the tags give and not only over a gap: it is a deliberate, cited reading,
    marked as one, and ``total_debt_below_tags`` warns when it falls short of the tags. A property owner or a
    mixed company has no other: its tagged lines may hold a part only, so without a record it is a gap, and
    the guard of the tagged lines is not asked.

    For any other company, the lines. A component the filer does not tag is taken as 0 with a judgement flag
    and a note; with no component tagged at all and interest expense on debt reported, it is a gap, not a
    zero; so it is, whatever else is read, when the long-term debt shows in a concept no line reads
    (``unread_debt``), or when short-term borrowings are not read (``unread_short_debt``)."""
    name = f"financial_debt@{y}"
    if not g.spec.tagged_debt or g.recorded(TOTAL_DEBT, y) is not None:
        return replace(recorded(g, TOTAL_DEBT, y, TOTAL_DEBT_NOT_RECORDED), name=name)
    if (unread := unread_debt(g, y) or unread_short_debt(g, y)) is not None:
        return missing(name, unread.reason)
    short, long_ = g.v("st_debt", y), g.v("lt_debt", y)
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                             "(not_tagged_but_interest_expense_reported)")
    if _no_balance_sheet(g, y):  # nothing to read the debt from: never a zero
        return missing(name, "no_balance_sheet_figures")
    _, by_leases, slight = _excess_over_read(g, y)
    notes = [note for note, said in (("debt_total_explained_by_leases", by_leases),
                                     ("debt_total_slightly_above", slight)) if said]
    return calc(name, lambda a, b: a + b, _judged(g.opt("st_debt", y)),
                _judged(g.opt("lt_debt", y)), flags=[Flag.JUDGEMENT] if notes else (), notes=notes)


def other_debt_concepts(g: Grid, y: int) -> list[dict[str, str]]:
    """The concepts left unread beside an override of a part of the long-term debt (debtsigns.py)."""
    detail = g.detail("lt_debt", y)
    return detail[DETAIL_KEY] if detail.get(NOTE_KEY) == OTHER_DEBT_NOTE else []


def _liquid_lines() -> tuple[str, ...]:
    return tuple(line.id for line in load_chart().lines if line.liquid)


def client_funds_lines() -> tuple[str, ...]:
    """The chart lines flagged ``client_funds`` (restricted cash, client funds, their obligations): the
    Ficha shows them, no EV or net debt ever subtracts them."""
    return tuple(line.id for line in load_chart().lines if line.client_funds)


def has_client_funds_in(g: Grid, year: int) -> bool:
    """Whether the company has a value on some client funds line in ``year``, or a conflict on the client
    money (``client_money_in``): the one rule of whether an own cash can exist for that year (the record is
    refused without it, and a record of a year without it is not read)."""
    return client_money_in(g, year) or any(g.v(line, year).value is not None for line in client_funds_lines())


_CLIENT_MONEY_LINES = ("client_funds_assets", "client_funds_obligations")


def client_money_in(g: Grid, year: int) -> bool:
    """Whether ``year`` has a figure, or two that disagree, for the money held for clients or what is owed
    to them: what makes the report speak of client funds. ``restricted_cash`` alone does not count: filers
    with no client money tag it too."""
    cells = (g.v(line, year) for line in _CLIENT_MONEY_LINES)
    return any(c.value is not None or str(c.reason or "").startswith("conflict:") for c in cells)


CASH = "cash"  # the one line of the cash the EV subtracts that must be tagged; the rest are the liquid ones


def ev_cash_lines() -> tuple[str, ...]:
    """The chart lines every EV and net debt subtract as cash: cash and the highly liquid ones (the
    Ficha lists these; client funds are never among them)."""
    return (CASH, *_liquid_lines())


def ev_cash_val(g: Grid, line: str, y: int) -> Val:
    """One term of the cash the EV subtracts, as the EV reads it: cash must be tagged (a gap is a gap),
    the highly liquid lines count as 0 when untagged (noted ``assumed_zero``)."""
    return g.v(line, y) if line == CASH else g.opt(line, y)


def liquid(g: Grid, y: int) -> Val:
    """Cash plus the lines the chart flags as highly liquid (absent ones count as 0, noted)."""
    return calc(f"liquid@{y}", lambda cash, *rest: cash + sum(rest, Decimal(0)),
                *(ev_cash_val(g, line, y) for line in ev_cash_lines()))


UNREAD_ASSETS_SHARE = Decimal("0.1")  # of ``liquid``: from here on the report says the line is there


def material_unread_assets(g: Grid, y: int) -> Val | None:
    """The other current financial assets of ``y`` when they are at least a tenth of the liquid assets: no
    EV or net debt subtracts them, so the report has to say they are there. None otherwise."""
    unread, cash = g.v("other_current_financial_assets", y), liquid(g, y)
    if unread.value is None or cash.value is None or unread.value <= 0:
        return None
    return unread if unread.value >= UNREAD_ASSETS_SHARE * cash.value else None


def net_debt(g: Grid, y: int) -> Val:
    return calc(f"net_debt@{y}", lambda debt, cash: debt - cash, financial_debt(g, y), liquid(g, y))


def net_debt_with_noncurrent_securities(g: Grid, y: int) -> Val:
    return calc(f"net_debt_with_noncurrent_securities@{y}", lambda nd, sec: nd - sec,
                net_debt(g, y), g.opt("marketable_noncurrent", y))


OWN_CASH_NOT_RECORDED = "own_cash_not_recorded"
OWN_CASH_NOTE = "own_cash"
OWN_CASH_EXCEEDS_NOTE = "own_cash_exceeds_liquid"


def own_cash(entries: Mapping[str, Mapping[str, Any]], y: int) -> Val:
    """The own cash recorded with ``valor own-cash`` for fiscal year ``y``: what the company's own report says
    it holds apart from its clients' money. Read from a PDF page and quoted by hand, so a half-checked
    figure (P½) and always a judgement (J); a year with no record is a gap that says so."""
    entry = entries.get(str(y))
    if entry is None:
        return missing(f"own_cash@{y}", OWN_CASH_NOT_RECORDED)
    notes = (OWN_CASH_NOTE, *((OWN_CASH_EXCEEDS_NOTE,) if entry.get("exceeds_liquid") else ()))
    return Val(f"own_cash@{y}", Decimal(entry["amount"]), Status.PDF_CHECKED_PARTIAL,
               flags=frozenset({Flag.JUDGEMENT}), notes=notes,
               detail={"own_cash_id": entry["id"], "pdf_page": entry["pdf_page"]})


def net_debt_own_cash(g: Grid, y: int, entries: Mapping[str, Mapping[str, Any]]) -> Val:
    """The financial debt less the company's own cash instead of all its cash (the cash it holds for its
    clients is not its own): the second basis of a company with client funds. A year with no record is a
    gap that says so, never the first basis."""
    cash = own_cash(entries, y)
    if cash.value is None:
        return missing(f"net_debt_own_cash@{y}", OWN_CASH_NOT_RECORDED)
    return calc(f"net_debt_own_cash@{y}", lambda debt, own: debt - own, financial_debt(g, y), cash)


def _leases_untagged(g: Grid, y: int) -> bool:
    return all(g.v(line, y).reason == NOT_TAGGED for line in _LEASE_LINES)


def at_most_line(g: Grid, y: int) -> Decimal | None:
    """The amount of the line that holds the leases, from an ``--at-most`` record, in a year where such a
    record stands: neither lease line has a figure of its own, untagged or not read in its PDF. With one,
    the report does print an amount, and the record says nothing."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is None or "at_most" not in entry:
        return None
    if any(g.v(line, y).reason not in (NOT_TAGGED, NOT_READ_IN_PDF) for line in _LEASE_LINES):
        return None
    return Decimal(entry["at_most"])


def leases_inside_debt(g: Grid, y: int) -> bool:
    """The debt of the year holds the finance leases. Never with a recorded total, which is financial debt
    without lease liabilities (``printed_measures.toml``); without one, what the tags say."""
    return g.recorded(TOTAL_DEBT, y) is None and _tags_hold_leases(g, y)


def _tags_hold_leases(g: Grid, y: int) -> bool:
    """The year's long-term or current debt is tagged with a concept that holds the finance leases,
    and the filer tags a lease line (so there is something to leave out).

    All or nothing, on purpose: either debt line holding leases takes BOTH lease lines out of
    ``leases``. A per-side guard would double count Micron, whose current debt is tagged plain
    ``DebtCurrent`` yet includes its current lease (equal to it to the dollar only in FY2021, 2022, 2025 and
    2026; the leases are inside only through
    the long-term concept); the filer that tags just one side as a combined concept and holds
    unrelated leases on the other loses those from ``leases`` (Plan 3 pointer)."""
    return (any(g.concept(line, y) in DEBT_WITH_LEASES for line in ("lt_debt", "lt_debt_current"))
            and not _leases_untagged(g, y))


def _leases_shown(g: Grid, y: int) -> bool:
    return any(g.v(line, y).value and g.concept(line, y) == concept for line, concept in _LEASE_EVIDENCE)


def unread_leases(g: Grid, y: int) -> Val | None:
    """The gap of a year under IFRS 16 whose filing shows leases and tags neither lease line, or None. Before
    IFRS 16 the finance leases (IAS 17) were tagged with the same names (Diageo, year to June 2019).

    A tagged total of the lease liabilities is the debt itself and has its own reason: it can be classified by
    hand. The other signs (``_LEASE_EVIDENCE``, property that includes the right-of-use assets) say that
    there are leases, not how much. They are silent where the right-of-use asset, and the lease payments and
    interest that are tagged, are all immaterial."""
    from valor.metrics.capex import IFRS16_FROM  # capex imports this module

    if carried := g.detail("lease_noncurrent", y).get(LEASE_CARRIED_KEY):  # the annual verdict (latest.py)
        return missing(f"leases@{y}", str(carried))
    if not _leases_untagged(g, y) or (g.period_end(y) or "") < IFRS16_FROM:
        return None
    signs = g.detail("lease_noncurrent", y).get(LEASE_KEY, ())
    totals = [Decimal(s["value"]) for s in signs if s["kind"] == LEASE_TOTAL]
    assets = g.v("total_assets", y).value
    floor = None if assets is None else assets * LEASES_NOT_MATERIAL
    asset = g.v("rou_assets", y).value
    tagged = [abs(v) for line, _ in _LEASE_EVIDENCE if (v := g.v(line, y).value) is not None]
    small = floor is not None and asset is not None and max(tagged) < floor
    if totals and not (small and max(totals) < floor):
        why = LEASES_TOTAL_ONLY
    elif not small and (signs or _leases_shown(g, y)):
        why = LEASES_NOT_TAGGED
    else:
        return None
    return missing(f"leases@{y}", f"missing_input:lease_noncurrent@{y}({why})")


def leases(g: Grid, y: int) -> Val:
    """Current + non-current lease liabilities. A filer that gives neither line gets 0, judged (J):
    the zero is ours, not the filer's. Unless the filing shows that it has IFRS 16 leases
    (``unread_leases``): then it is a gap.

    The finance leases that are NOT already inside the financial debt: Micron's long-term debt is
    tagged "and capital lease obligations" (its current debt includes its current lease, equal
    to it to the dollar only in FY2021, 2022, 2025 and 2026), so its lease lines are a
    disclosure of a part of the debt and adding them on top would count them twice. Then the
    figure is 0, judged (J) with the note ``leases_inside_debt``: the
    filer says so only through the concept."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is not None and "at_most" not in entry:  # an at-most record counts only in the parts
        return replace(recorded(g, TOTAL_LEASES, y, ""), name=f"leases@{y}")
    if _no_balance_sheet(g, y):
        return missing(f"leases@{y}", "no_balance_sheet_figures")
    if (unread := unread_leases(g, y)) is not None:
        return unread
    if at_most_line(g, y) is not None:  # there are leases, not how much
        return missing(f"leases@{y}", TOTAL_LEASES_NO_AMOUNT)
    current, noncurrent = g.opt("lease_current", y), g.opt("lease_noncurrent", y)
    if leases_inside_debt(g, y):
        return calc(f"leases@{y}", lambda cur, non: Decimal(0), current, noncurrent,
                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return calc(f"leases@{y}", lambda cur, non: cur + non, current, noncurrent,
                flags=[Flag.JUDGEMENT] if _leases_untagged(g, y) else ())


def total_equity(g: Grid, y: int) -> Val:
    """The tagged total equity, or (an accounting identity) the attributable plus the minorities."""
    tagged = g.v("total_equity", y)
    if tagged.value is not None or tagged.reason != NOT_TAGGED:
        return tagged
    return calc(f"total_equity@{y}", lambda attributable, minorities: attributable + minorities,
                g.v("equity_attrib", y), g.opt("minorities_bs", y),
                notes=["total_equity=equity_attrib+minorities_bs"])


def capital_employed(g: Grid, y: int) -> Val:
    return calc(f"capital_employed@{y}", lambda assets, current: assets - current,
                g.v("total_assets", y), g.v("total_current_liabilities", y))


def invested_capital(g: Grid, y: int, *, with_leases: bool = False) -> Val:
    """Equity + financial debt + temporary equity - liquid assets (+ leases in the variant).
    The variant is judged (J) when the filer gives neither lease line: it would be the headline
    in disguise."""
    name = f"invested_capital_with_leases@{y}" if with_leases else f"invested_capital@{y}"
    base = calc(name, lambda eq, debt, temp, cash: eq + debt + temp - cash, total_equity(g, y),
                financial_debt(g, y), g.opt("temporary_equity", y), liquid(g, y))
    if not with_leases:
        return base
    return calc(name, lambda cap, lease: cap + lease, base, leases(g, y))  # J: see ``leases``
