from datetime import date, datetime
from decimal import Decimal

import pytest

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
    facts = [fact(used.id), fact(used.id), fact(None), fact(gone.id, removed=True)]
    fx = override_effects([used, unused, label, gone], facts)
    assert fx[used.id] == {"figures": 2, "effect": "applied", "why": None}
    assert fx[unused.id]["effect"] == "no_effect" and fx[unused.id]["figures"] == 0
    assert "spelling" in fx[unused.id]["why"]
    assert fx[label.id]["effect"] == "inactive" and "plan 6" in fx[label.id]["why"]
    assert fx[gone.id]["effect"] == "removed" and fx[gone.id]["figures"] == 0
