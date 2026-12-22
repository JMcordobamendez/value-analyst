"""Balance-sheet building blocks shared by the metrics: debt, liquidity, capital.

Financial debt is short-term plus long-term loans and bonds. Lease liabilities and the
obligations for client funds are NOT in it (they have their own lines). The liquid assets are
cash plus the lines the chart marks as highly liquid; the non-current marketable securities are
a variant, never the headline; restricted cash and client funds are never subtracted.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing
from valor.chart import load_chart
from valor.debtsigns import CARRIED_KEY, DETAIL_KEY, INTEREST, TOTALS_KEY
from valor.model import NOT_TAGGED, Flag, Status
from valor.numbers import unit_of

_LEASE_LINES = ("lease_current", "lease_noncurrent")
# Debt concepts that already contain the finance leases (see ``leases``).
DEBT_WITH_LEASES = frozenset({"us-gaap:LongTermDebtAndCapitalLeaseObligations",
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


def totals_above_read(g: Grid, y: int) -> list[str]:
    """The totals of debt the filing tags that the lines read do not reach: the long-term debt is partial.
    The lease lines count as read, for a total may hold them. Nothing is said once an override wrote the
    long-term line, or while the debt is a gap for a reason of its own."""
    detail = g.detail("lt_debt", y)
    if "override_id" in detail or any(g.v(line, y).value is None and g.v(line, y).reason != NOT_TAGGED
                                      for line in ("st_debt", "lt_debt")):
        return []
    if CARRIED_KEY in detail:
        return list(detail[CARRIED_KEY])
    lines = ("st_debt", "lt_debt", "lease_current", "lease_noncurrent")
    read = [v for line in lines if (v := g.v(line, y).value) is not None]
    found = []
    for total in detail.get(TOTALS_KEY, ()):
        value = Decimal(total["value"])
        if value - sum(read) > sum(unit_of(x) / 2 for x in (value, *read)):
            found.append(total["concept"])
    return found


def unread_debt(g: Grid, y: int) -> Val | None:
    """The gap of a year whose filing shows debt the lines do not hold, or None: a long-term debt that is not
    tagged beside debt in concepts no line reads (``detail.debt_signs``, set at ingestion), or one that is
    below a total the filing tags (``totals_above_read``). Interest explains nothing only while no
    short-term debt is read; with some, it is that debt's. A debt repaid during the year, with its interest
    and no debt line at all, is a gap too: from here it cannot be told from a debt that is not read."""
    if above := totals_above_read(g, y):
        return missing(f"lt_debt@{y}",
                       f"missing_input:lt_debt@{y}(debt_total_above_debt_read:{'+'.join(above)})")
    if g.v("lt_debt", y).reason != NOT_TAGGED:
        return None
    short = g.v("st_debt", y)
    no_short = short.value == 0 or short.reason == NOT_TAGGED
    concepts = [s["concept"] for s in g.detail("lt_debt", y).get(DETAIL_KEY, ())
                if s["kind"] != INTEREST or no_short]
    if not concepts:
        return None
    return missing(f"lt_debt@{y}", f"missing_input:lt_debt@{y}"
                                   f"(not_tagged_but_debt_concept_unread:{'+'.join(concepts)})")


def financial_debt(g: Grid, y: int) -> Val:
    """A component the filer does not tag is taken as 0 with a judgement flag and a note; with
    no component tagged at all and interest expense on debt reported, it is a gap, not a zero; so it is,
    whatever else is read, when the long-term debt shows in a concept no line reads (``unread_debt``)."""
    name = f"financial_debt@{y}"
    if (unread := unread_debt(g, y)) is not None:
        return missing(name, unread.reason)
    short, long_ = g.v("st_debt", y), g.v("lt_debt", y)
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED and debt_interest_reported(g, y):
        return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                             "(not_tagged_but_interest_expense_reported)")
    return calc(name, lambda a, b: a + b, _judged(g.opt("st_debt", y)),
                _judged(g.opt("lt_debt", y)))


def _liquid_lines() -> tuple[str, ...]:
    return tuple(line.id for line in load_chart().lines if line.liquid)


def client_funds_lines() -> tuple[str, ...]:
    """The chart lines flagged ``client_funds`` (restricted cash, client funds, their obligations): the
    Ficha shows them, no EV or net debt ever subtracts them."""
    return tuple(line.id for line in load_chart().lines if line.client_funds)


def has_client_funds_in(g: Grid, year: int) -> bool:
    """Whether the company has a value on some client funds line in ``year``: the one rule of whether an own
    cash can exist for that year (the record is refused without it, and a record of a year without it is
    not read)."""
    return any(g.v(line, year).value is not None for line in client_funds_lines())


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


def leases_inside_debt(g: Grid, y: int) -> bool:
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


def leases(g: Grid, y: int) -> Val:
    """Current + non-current lease liabilities. A filer that gives neither line gets 0, judged (J):
    the zero is ours, not the filer's.

    The finance leases that are NOT already inside the financial debt: Micron's long-term debt is
    tagged "and capital lease obligations" (its current debt includes its current lease, equal
    to it to the dollar only in FY2021, 2022, 2025 and 2026), so its lease lines are a
    disclosure of a part of the debt and adding them on top would count them twice. Then the
    figure is 0, judged (J) with the note ``leases_inside_debt``: the
    filer says so only through the concept."""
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
