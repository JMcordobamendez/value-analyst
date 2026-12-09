from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal

import pytest
from test_pdf_labels import CONTINUING

from valor.chart import load_chart
from valor.model import Fact, Source, Status
from valor.overrides import (
    OverrideError,
    add_override,
    get_override,
    key_kind_of,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.store import Company, Store

NOW = datetime(2026, 10, 21, 12, 0, 0)


@pytest.fixture
def env():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "Acme"))
    yield s, load_chart()
    s.close()


def new(s, chart, **kw):
    args = dict(company_id="sec:1", key="acme:SubscriptionRevenue", line_item="revenue",
                from_period="2019-09-30", to_period="2023-09-30", reason="Tagged as extension",
                now=NOW)
    args.update(kw)
    return add_override(s, chart, **args)


def test_an_override_is_active_at_once_with_its_justification_and_no_semantic_flag(env):
    s, chart = env
    o = new(s, chart)
    assert (o.active, o.removed_at, o.key_kind, o.semantic) == (True, None, "concept", False)
    assert (o.reason, o.created_at, o.sign) == ("Tagged as extension", "2026-10-21T12:00:00", 1)
    assert o.covers(date(2021, 9, 30)) and not o.covers(date(2024, 9, 30))
    assert [x.id for x in overrides_for(s, "sec:1")] == [o.id]


def test_a_semantic_override_is_stored_as_such(env):
    s, chart = env
    assert new(s, chart, semantic=True).semantic is True


def test_the_sign_defaults_to_plus_one_and_only_plus_or_minus_one_is_accepted(env):
    s, chart = env
    assert new(s, chart).sign == 1
    assert new(s, chart, key="acme:Capex", line_item="capex_ppe", sign=-1).sign == -1
    with pytest.raises(OverrideError, match="sign"):
        new(s, chart, key="acme:Bad", sign=2)


def test_removing_keeps_the_row_marked_and_hides_it_from_the_active_list(env):
    s, chart = env
    o = new(s, chart)
    gone = remove_override(s, o.id, now=NOW)
    assert (gone.active, gone.removed_at) == (False, "2026-10-21T12:00:00")
    assert overrides_for(s, "sec:1") == []
    assert [x.id for x in overrides_for(s, "sec:1", include_removed=True)] == [o.id]
    assert get_override(s, o.id).removed_at is not None


def test_cannot_remove_twice_or_an_unknown_id(env):
    s, chart = env
    o = new(s, chart)
    remove_override(s, o.id)
    with pytest.raises(OverrideError, match="already removed"):
        remove_override(s, o.id)
    with pytest.raises(OverrideError, match="no override"):
        remove_override(s, 999)


@pytest.mark.parametrize("kw,msg", [
    (dict(line_item="nonsense"), "unknown chart line"),
    (dict(from_period="2024-01-01", to_period="2020-01-01"), "after"),
    (dict(reason="  "), "justification"),
])
def test_invalid_overrides_are_rejected(env, kw, msg):
    s, chart = env
    with pytest.raises(OverrideError, match=msg):
        new(s, chart, **kw)


def test_an_active_duplicate_is_rejected_but_a_removed_one_frees_its_key(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match="already exists"):
        new(s, chart)
    remove_override(s, first.id)
    again = new(s, chart)  # the same key and periods, applied afresh
    assert again.id != first.id and again.active


def test_key_kind():
    assert key_kind_of("aapl:Foo") == "concept"
    assert key_kind_of("Revenue from sales") == "label"
    assert key_kind_of("Ventas: netas") == "label"


def test_a_badly_written_date_is_an_override_error_not_a_traceback(env):
    s, chart = env
    with pytest.raises(OverrideError, match="dates like"):
        new(s, chart, from_period="2019/09/30")


def fact(override_id=None, **detail):
    d = dict(detail)
    if override_id is not None:
        d["override_id"] = override_id
    return Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(1), unit="USD",
                detail=d)


def test_effects_count_figures_and_say_why_when_there_are_none(env):
    s, chart = env
    used = new(s, chart)
    unused = new(s, chart, key="acme:Typo")
    label = new(s, chart, key="Revenue from sales")
    gone = new(s, chart, key="acme:Gone")
    gone = remove_override(s, gone.id)
    facts = [fact(used.id), fact(used.id), fact(None)]
    fx = override_effects([used, unused, label, gone], facts)
    assert fx[used.id] == {"figures": 2, "effect": "applied", "why": None}
    assert fx[unused.id]["effect"] == "no_effect" and fx[unused.id]["figures"] == 0
    assert "spelling" in fx[unused.id]["why"]
    assert fx[label.id]["effect"] == "no_effect" and "no PDF figure" in fx[label.id]["why"]
    assert fx[gone.id]["effect"] == "removed" and fx[gone.id]["figures"] == 0


def test_a_collision_conflict_that_lists_the_override_counts_as_a_figure_it_affected(env):
    s, chart = env
    first, second = new(s, chart), new(s, chart, key="acme:Other")
    collided = Fact("sec:1", "gross_profit", 2021, "2021-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    reason="conflict:concepts", detail={"override_ids": [first.id, second.id]})
    fx = override_effects([first, second], [collided])
    assert fx[first.id] == {"figures": 1, "effect": "applied", "why": None}
    assert fx[second.id]["figures"] == 1


@pytest.mark.parametrize("frm,to", [
    ("2022-01-01", "2024-01-01"),  # overlaps the end
    ("2017-01-01", "2019-09-30"),  # overlaps the start (touching day)
    ("2020-01-01", "2021-01-01"),  # contained
    ("2015-01-01", "2030-01-01"),  # containing
])
def test_an_overlapping_active_override_of_the_same_key_is_rejected(env, frm, to):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"overlaps override {first.id}"):
        new(s, chart, from_period=frm, to_period=to)


def test_adjacent_ranges_and_removed_overrides_do_not_block(env):
    s, chart = env
    first = new(s, chart)
    assert new(s, chart, from_period="2023-10-01", to_period="2025-09-30").active
    assert new(s, chart, from_period="2010-01-01", to_period="2019-09-29").active
    remove_override(s, first.id)
    assert new(s, chart, from_period="2020-01-01", to_period="2021-01-01").active


def test_the_duplicate_message_names_the_existing_override(env):
    s, chart = env
    first = new(s, chart)
    with pytest.raises(OverrideError, match=f"override {first.id}"):
        new(s, chart)


def test_an_unknown_company_is_not_reported_as_a_duplicate(env):
    s, chart = env
    with pytest.raises(OverrideError, match="unknown company"):
        new(s, chart, company_id="sec:999")


def test_the_key_is_stripped_and_an_empty_key_is_rejected(env):
    s, chart = env
    o = new(s, chart, key=" acme:Y ")
    assert (o.key, o.key_kind) == ("acme:Y", "concept")
    with pytest.raises(OverrideError, match="key"):
        new(s, chart, key="   ")


def test_covers_is_inclusive_at_both_ends_and_a_one_day_range_is_accepted(env):
    s, chart = env
    o = new(s, chart)
    assert o.covers(date(2019, 9, 30)) and o.covers(date(2023, 9, 30))
    assert not o.covers(date(2019, 9, 29)) and not o.covers(date(2023, 10, 1))
    one = new(s, chart, key="acme:One", from_period="2021-09-30", to_period="2021-09-30")
    assert one.covers(date(2021, 9, 30))


def test_the_reason_is_stored_stripped(env):
    s, chart = env
    assert new(s, chart, reason="  because  ").reason == "because"


def test_a_removed_label_override_reports_removed_not_inactive(env):
    s, chart = env
    o = remove_override(s, new(s, chart, key="Revenue from sales").id)
    assert override_effects([o], [])[o.id]["effect"] == "removed"
    assert "revert" in override_effects([o], [])[o.id]["why"]


def test_a_label_override_that_a_pdf_figure_uses_is_applied_not_inactive(env):
    s, chart = env
    o = new(s, chart, key="Revenue from sales")
    fx = override_effects([o], [fact(o.id), fact(o.id)])
    assert fx[o.id] == {"figures": 2, "effect": "applied", "why": None}


def test_a_label_override_no_figure_uses_says_no_effect_with_the_reason(env):
    s, chart = env
    o = new(s, chart, key="Revenue from sales")
    got = override_effects([o], [fact(None)])[o.id]
    assert got["effect"] == "no_effect" and got["figures"] == 0
    assert "spelling" in got["why"] and "--from/--to" in got["why"] and "imported" in got["why"]


def test_only_a_prefixed_name_without_spaces_is_a_concept_key():
    for key in ("us-gaap:Revenues", "ifrs-full:Revenue", "acme:SubscriptionRevenue"):
        assert key_kind_of(key) == "concept"
    for key in ("Revenue:", ":Revenue", ":", "Revenue", "Net profit: total"):
        assert key_kind_of(key) == "label"


@pytest.mark.parametrize("label", [label for label, _ in CONTINUING])
@pytest.mark.parametrize("line", ["net_profit", "net_profit_attrib", "minorities_pl"])
def test_a_label_override_of_a_continuing_only_profit_to_the_profit_for_the_year_is_refused(env, line, label):
    s, chart = env
    with pytest.raises(OverrideError, match="continuing"):
        new(s, chart, key=label, line_item=line)
    assert overrides_for(s, "sec:1") == []
    # the same label to another line, and a concept that says continuing, are the judgement's own
    assert new(s, chart, key=label, line_item="ebit").active
    assert new(s, chart, key="acme:ProfitFromContinuingOperations", line_item=line).active


def test_a_gap_left_by_a_removed_override_is_not_a_figure_carrying_it(env):
    s, chart = env
    live = new(s, chart)
    gone = remove_override(s, new(s, chart, key="acme:Gone").id)
    gap = fact(gone.id, removed=True, concept="acme:Gone")
    assert override_effects([gone], [gap])[gone.id] == override_effects([gone], [])[gone.id]
    assert override_effects([replace(gone, removed_at=None)], [gap])[gone.id]["figures"] == 0
    assert override_effects([live], [fact(live.id, removed=True)])[live.id]["figures"] == 0
    still = override_effects([replace(gone, removed_at=None)], [fact(gone.id), gap])
    assert still[gone.id]["figures"] == 1  # a figure that still carries it counts; the gap does not


class _Ctx:
    def __init__(self, store, chart):
        self.store, self.chart = store, chart


def _rows(s, chart, facts):
    from valor.cli import _overrides_in_force
    return _overrides_in_force(_Ctx(s, chart), s.company("sec:1"), facts)


def test_a_removed_override_is_listed_until_the_fetch_and_not_after_it(env):
    s, chart = env
    o = remove_override(s, new(s, chart).id)
    carried = [fact(o.id), fact(o.id)]  # removed, not fetched again: the figures keep its value
    [row] = _rows(s, chart, carried)
    assert (row["id"], row["effect"], row["figures"]) == (o.id, "removed", 2)
    from valor.cli import RETIRED_WHY
    assert row["why"] == RETIRED_WHY
    gaps = [fact(o.id, removed=True, concept=o.key)] * 2  # fetched again: the figures are gaps
    assert _rows(s, chart, gaps) == []
