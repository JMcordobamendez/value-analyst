"""Tangible book value, PER and payout of the kinds valued on their equity, with hand-computed figures."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json
from metric_support import C, facts_of
from realestate_support import entry, printed
from test_kind_cli import run
from test_realestate import END, REGISTER, property_company

from valor import kinds
from valor.calc import Grid
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache
from valor.metrics import equity
from valor.metrics import market as mk
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Status
from valor.realestate import Kind
from valor.reasons import FAMILIES
from valor.stakes import INTANGIBLES_TOTAL
from valor.store import Store

YEAR = 2025
LINES = {"total_equity": [6000], "minorities_bs": [500], "goodwill": [300], "other_intangibles": [200],
         "net_profit_attrib": [900], "net_profit": [950], "minorities_pl": [50], "dividends_paid": [-280]}
RECORDS = {"hybrid_capital": 1000, "hybrid_coupon": 100, "shares_outstanding": 800, "dividends_paid": 300,
           "share_repurchases": 100}


def grid(*, kind="bank", without=(), lines=(), records=(), total=None, effects=()):
    given = {**LINES, **dict(lines)}
    kept = {**RECORDS, **dict(records)}
    said = {"hybrid_coupon": "raises", **dict(effects)}
    of = {"qualifiers": {"perimeter": "group"}} if kind == "bank" else {}  # a bank says it of every record
    entries = [{**entry(name, YEAR, value=value, effect="absent" if value is None else said.get(name)), **of}
               for name, value in kept.items() if name not in without]
    return Grid(facts_of({k: v for k, v in given.items() if v is not None}, years=[YEAR]),
                printed=printed(*entries), kind=Kind(kind, None, None, {}, None),
                raw=None if total is None else {str(YEAR): {INTANGIBLES_TOTAL: str(total)}})


def market(price=10, guard=None, lifted=False):
    value = mk.Val("price", D(price), Status.OFFICIAL)
    return mk.Market(value, value, value, guard, None, guard_lifted=lifted)


def test_the_five_figures_of_a_year():
    g = grid()
    assert equity.owners_equity(g, YEAR).value == D(5500)
    assert equity.tangible_equity(g, YEAR).value == D(4000)
    assert equity.tbv_per_share(g, YEAR).value == D(5)
    assert equity.price_tbv(g, YEAR, market()).value == D(2)
    assert equity.per(g, YEAR, market()).value == D(10)
    assert equity.payout(g, YEAR).value == D("0.5")
    assert "payout_dividends_only" not in equity.payout(g, YEAR).notes
    assert Flag.JUDGEMENT in equity.price_tbv(g, YEAR, market()).flags  # it rests on records


@pytest.mark.parametrize(("record", "gap", "blocked"), [
    ("hybrid_capital", "hybrid_capital_not_answered", ("tangible_equity", "tbv_per_share", "price_tbv")),
    ("hybrid_coupon", "hybrid_coupon_not_answered", ("per", "payout")),
    ("shares_outstanding", "shares_outstanding_not_answered", ("tbv_per_share", "price_tbv", "per")),
    ("dividends_paid", "dividends_paid_not_answered", ("payout",))])
def test_a_missing_record_is_a_gap_of_what_is_built_on_it(record, gap, blocked):
    g = grid(without=(record,))
    figures = {"tangible_equity": equity.tangible_equity(g, YEAR),
               "tbv_per_share": equity.tbv_per_share(g, YEAR),
               "price_tbv": equity.price_tbv(g, YEAR, market()), "per": equity.per(g, YEAR, market()),
               "payout": equity.payout(g, YEAR)}
    assert [name for name, val in figures.items() if val.value is None] == list(blocked)
    assert all(gap in figures[name].reason for name in blocked), {n: figures[n].reason for n in blocked}


def test_an_absent_record_counts_as_zero():
    assert equity.tangible_equity(grid(records={"hybrid_capital": None}), YEAR).value == D(5000)


@pytest.mark.parametrize(("gone", "expected", "note"), [
    ("goodwill", D(4300), "intangibles_without_goodwill"),
    ("other_intangibles", D(4200), "intangibles_without_other")])
def test_one_intangible_untagged_and_no_total_takes_off_the_other_and_says_so(gone, expected, note):
    g = grid(lines={gone: [C(None)]})
    found = equity.tangible_equity(g, YEAR)
    assert (found.value, said(found)) == (expected, (note,))
    assert note in equity.price_tbv(g, YEAR, market()).notes


def said(found):
    return tuple(note for note in found.notes if note != "printed_measure")


def company(owners, *, goodwill=None, other=None, total=None):
    """A grid with no minorities and no hybrid capital, the two intangible lines tagged only where given."""
    return grid(lines={"total_equity": [owners], "minorities_bs": [0], "goodwill": [C(goodwill)],
                       "other_intangibles": [C(other)]}, records={"hybrid_capital": None}, total=total)


@pytest.mark.parametrize(("given", "expected", "notes"), [
    # Revo 2025: goodwill and the total are tagged, not the rest; the total is what is taken off
    (dict(owners="263.9", goodwill="74.3", total="103.2"), D("160.7"), ()),
    # ING 2025 and 2024: the total alone
    (dict(owners="49698", total="1510"), D("48188"), ()),
    (dict(owners="50314", total="1334"), D("48980"), ()),
    # both lines, no total: made-up figures
    (dict(owners="196.5", goodwill="35", other="15"), D("146.5"), ()),
    # Línea Directa 2025, thousands: the rest of the intangibles alone, chosen to give 0.322 a share
    (dict(owners="404455", other="54366"), D("350089"), ("intangibles_without_goodwill",))])
def test_the_tangible_equity_of_the_four_ways_a_filing_tags_its_intangibles(given, expected, notes):
    found = equity.tangible_equity(company(**given), YEAR)
    assert (found.value, said(found)) == (expected, notes)


def test_parts_above_their_total_are_a_conflict_and_nothing_is_taken_off():
    found = equity.tangible_equity(company("263.9", goodwill="74.3", other="40", total="103.2"), YEAR)
    assert found.value is None and "(intangibles_conflict)" in found.reason


def test_parts_above_their_total_by_rounding_alone_are_no_conflict():
    found = equity.tangible_equity(
        company("263900000", goodwill="74300000", other="29000000", total="103200000"), YEAR)
    assert found.value == D("160700000")


def test_an_intangible_in_conflict_is_no_zero():
    conflicted = C(None, status=Status.CONFLICT, reason="conflicting_values")
    g = grid(lines={"goodwill": [conflicted], "other_intangibles": [C(200)]})
    assert equity.tangible_equity(g, YEAR).value is None
    assert equity.tangible_equity(grid(lines={"goodwill": [conflicted]}, total=500), YEAR).value == D(4000)


def test_a_coupon_with_the_opposite_effect_is_never_added_to_the_profit():
    g = grid(effects={"hybrid_coupon": "lowers"})
    for found in (equity.owners_profit_after_coupon(g, YEAR), equity.per(g, YEAR, market()),
                  equity.payout(g, YEAR)):
        assert found.value is None and "hybrid_coupon_negative" in found.reason


def test_neither_intangible_tagged_is_a_gap():
    g = grid(lines={"goodwill": [C(None)], "other_intangibles": [C(None)]})
    found = equity.tangible_equity(g, YEAR)
    assert found.value is None and "(intangibles_not_read)" in found.reason


def test_no_tangible_equity_gives_no_price_to_it():
    g = grid(records={"hybrid_capital": 6000})
    assert equity.tbv_per_share(g, YEAR).value == D("-1.25")
    found = equity.price_tbv(g, YEAR, market())
    assert (found.value, found.reason) == (None, "denominator<=0:tangible_equity")


def test_a_loss_year_has_no_per_and_no_payout():
    g = grid(records={"hybrid_coupon": 900})  # the coupon takes the whole profit
    for found in (equity.per(g, YEAR, market()), equity.payout(g, YEAR)):
        assert (found.value, found.reason) == (None, "denominator<=0:owners_profit_after_coupon")


def test_a_split_guard_refuses_both_figures_set_against_the_price():
    g = grid()
    for found in (equity.per(g, YEAR, market(guard="x")), equity.price_tbv(g, YEAR, market(guard="x"))):
        assert (found.value, found.reason) == (None, "per_share_refused:x")
    assert "split_check_by_official_count" in equity.per(g, YEAR, market(lifted=True)).notes


def test_without_a_tagged_owners_profit_it_is_the_profit_less_the_minorities():
    g = grid(lines={"net_profit_attrib": None})
    assert equity.owners_profit(g, YEAR).value == D(900)
    assert equity.owners_profit_after_coupon(g, YEAR).value == D(800)


def test_the_payout_without_a_repurchase_record_says_it_is_of_dividends_only():
    found = equity.payout(grid(without=("share_repurchases",)), YEAR)
    assert found.value == D("0.375") and found.notes[-1] == "payout_dividends_only"


def test_a_year_with_nothing_paid_is_a_payout_of_zero():
    found = equity.payout(grid(records={"dividends_paid": 0, "share_repurchases": None}), YEAR)
    assert (found.value, found.reason) == (D(0), None)


def test_an_insurer_without_the_record_takes_the_tagged_dividends_and_a_bank_does_not():
    assert equity.dividends(grid(kind="insurer", without=("dividends_paid",)), YEAR).value == D(280)
    assert equity.dividends(grid(without=("dividends_paid",)), YEAR).value is None
    assert equity.dividends(grid(kind="insurer"), YEAR).value == D(300)  # the record wins


def test_every_gap_of_the_module_has_its_words():
    heads = {family.prefix for family in FAMILIES}
    codes = [equity.HYBRID_CAPITAL_GAP, equity.HYBRID_COUPON_GAP, equity.SHARES_GAP, equity.DIVIDENDS_GAP,
             equity.INTANGIBLES_GAP, equity.ONLY_DIVIDENDS, equity.CONFLICT_GAP, equity.NEGATIVE_COUPON_GAP,
             equity.DISPUTED_GAP, equity.FROM_TAG, equity.OVER_PARTS, equity.MINORITIES_GAP,
             *equity.ONE_LINE.values()]
    assert set(codes) <= heads


def test_the_total_of_the_intangibles_is_kept_for_a_financial_company_alone(capsys, tmp_path, monkeypatch):
    total = fact(INTANGIBLES_TOTAL, 103_200_000, END)
    property_company(tmp_path, owned=5, inventories=0, extra=[total])

    def kept():
        store = Store(tmp_path / "valor.sqlite")
        try:
            return store.company(f"lei:{LEI}").detail
        finally:
            store.close()

    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert "intangibles_total" not in kept()  # a general company keeps what it kept before
    monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")  # as a candidate records
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert kept()["intangibles_total"] == {"2025": {INTANGIBLES_TOTAL: "103200000"}}
    assert equity.grid_raw(kept()) == kept()["intangibles_total"]


def test_a_total_two_versions_of_one_report_disagree_on_is_no_figure(capsys, tmp_path, monkeypatch):
    cache, items = tmp_path / "cache", [filing_item(END, variant=v) for v in (0, 1)]
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    for item, total in zip(items, (300_000_000, 900_000_000), strict=True):
        extra = [fact(INTANGIBLES_TOTAL, total, END)]
        body = xbrl_json(statements(2025, revenue=100, assets=1000, extra=extra))
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], body, "2026-10-31")
    monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    store = Store(tmp_path / "valor.sqlite")
    try:
        detail = store.company(f"lei:{LEI}").detail
    finally:
        store.close()
    found = equity.intangibles(Grid([], raw=equity.grid_raw(detail)), YEAR)
    assert (found.value, found.reason) == (None, "intangibles_total_disputed")


@pytest.mark.parametrize(("attrib", "expected"), [
    (5500, None),  # the accounts show minorities that no tag gives
    (6000, D(6000)), (C(None), D(6000))])  # no other owner, or no owners' equity to set against the total
def test_minorities_untagged_are_no_zero_when_the_owners_equity_is_not_the_total(attrib, expected):
    g = grid(lines={"minorities_bs": [C(None)], "equity_attrib": [attrib]})
    found = equity.owners_equity(g, YEAR)
    assert found.value == expected
    if expected is None:
        assert found.reason == "minorities_not_tagged"


def below_total(attrib, *, total=6000, why=NOT_TAGGED, **changes):
    """A company whose owners' equity is tagged below its total equity, with no minorities tagged."""
    return grid(lines={"total_equity": [total], "minorities_bs": [C(None, reason=why)],
                       "equity_attrib": [attrib]}, **changes)


@pytest.mark.parametrize("why", [NOT_TAGGED, NO_FILING_FOR_YEAR])
@pytest.mark.parametrize(("hybrid", "expected"), [(1000, D(6000)), (900, None)])
def test_the_recorded_hybrid_capital_explains_an_owners_equity_below_the_total(why, hybrid, expected):
    """Alm. Brand: its equity of the owners is below the total by its hybrid capital, and it tags no
    minorities. There are none: the difference is the recorded figure, taken off once."""
    g = below_total(5000, why=why, records={"hybrid_capital": hybrid})
    assert equity.owners_equity(g, YEAR).value == expected
    if expected is not None:
        assert equity.tangible_equity(g, YEAR).value == D(4500)  # 6000 - 1000 - 500
        assert Flag.JUDGEMENT in equity.owners_equity(g, YEAR).flags  # it rests on the record


def test_hybrid_capital_and_minorities_at_once_are_told_apart_or_not_at_all():
    both = below_total(4800, records={"hybrid_capital": 1000})  # 1,000 of hybrid and 200 of others
    assert equity.owners_equity(both, YEAR).reason == "minorities_not_tagged"
    tagged = grid(lines={"total_equity": [6000], "minorities_bs": [200], "equity_attrib": [4800]},
                  records={"hybrid_capital": 1000})
    assert equity.owners_equity(tagged, YEAR).value == D(5800)
    assert equity.tangible_equity(tagged, YEAR).value == D(4300)  # 6000 - 200 - 1000 - 500


@pytest.mark.parametrize("records", [{}, {"hybrid_capital": None}])
def test_without_a_hybrid_that_year_the_difference_stays_a_gap(records):
    """Not answered (the record of another year says nothing of this one), or answered that there is none."""
    g = below_total(5000, without=("hybrid_capital",))
    if records:
        g = below_total(5000, records=records)
    else:
        other = {**entry("hybrid_capital", YEAR - 1, value=1000), "qualifiers": {"perimeter": "group"}}
        g = Grid(facts_of({"total_equity": [6000], "equity_attrib": [5000]}, years=[YEAR]),
                 printed=printed(other), kind=Kind("bank", None, None, {}, None))
    assert equity.owners_equity(g, YEAR).reason == "minorities_not_tagged"


M = 10**6


@pytest.mark.parametrize(("hybrid", "explained"), [
    (397 * M, True), (397_400_000, True),
    (396 * M, True),   # the two tags and the record are each rounded on their own: a million apart
    (398 * M, True), (395 * M, False), (399 * M, False), (300 * M, False)])
def test_the_difference_is_compared_up_to_the_rounding_of_the_three_figures(hybrid, explained):
    g = below_total(13_006 * M, total=13_403 * M, records={"hybrid_capital": hybrid})
    assert (equity.owners_equity(g, YEAR).value == D(13_403 * M)) is explained


@pytest.mark.parametrize(("total", "said_too"), [
    (500, ("intangibles_total_over_parts",)), (50, ())])
def test_a_total_far_over_the_sum_of_its_two_parts_is_taken_and_said(total, said_too):
    g = grid(lines={"goodwill": [35], "other_intangibles": [15]}, total=total)
    found = equity.intangibles(g, YEAR)
    assert (found.value, found.notes) == (D(total), said_too)


def test_the_payout_says_when_its_dividend_comes_from_the_tag():
    tagged = equity.payout(grid(kind="insurer", without=("dividends_paid",)), YEAR)
    assert tagged.value is not None and "payout_dividends_from_tag" in tagged.notes
    assert "payout_dividends_from_tag" not in equity.payout(grid(kind="insurer"), YEAR).notes
