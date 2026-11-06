"""A tagged capex of 0 that the same filing's other figures contradict is no figure (t18-capex-zero)."""

import json
import sqlite3
from datetime import date
from decimal import Decimal

import pytest

from valor.capexzero import (
    CAPEX_ZERO_AGAINST_INVESTING,
    CAPEX_ZERO_FROM_WIDE,
    refuse_contradicted_zero_capex,
)
from valor.cli import main
from valor.model import Fact, Flag, Source, Status
from valor.overrides import Override, override_effects
from valor.precedence import merge
from valor.report import unknowns_tables
from valor.store import Company, Store

from factories import seed_acme

D = Decimal
PLAIN = "us-gaap:PaymentsToAcquirePropertyPlantAndEquipment"
WIDE = "us-gaap:PaymentsToAcquireProductiveAssets"


def fact(line, value, *, year=2023, concept=None, start="2023-01-01", end="2023-12-31",
         flags=(), detail=None):
    return Fact("sec:1", line, year, end, Source.SEC_XBRL, Status.OFFICIAL, period_start=start,
                value=None if value is None else D(value), unit="USD", currency="USD",
                document="0000000001-24-000001", concept=concept, flags=flags, detail=detail or {})


def year(capex, cfi, revenue=1000, concept=PLAIN, **kw):
    own = {**kw, "flags": (Flag.JUDGEMENT, *kw.get("flags", ()))}
    out = [fact("capex_ppe", capex, concept=concept, **own)]
    if cfi is not None:
        out.append(fact("cfi", cfi, **kw))
    if revenue is not None:
        out.append(fact("revenue", revenue, **kw))
    return out


def capex_of(facts):
    return next(f for f in refuse_contradicted_zero_capex(facts) if f.line_item == "capex_ppe")


def test_a_zero_capex_against_a_materially_negative_investing_flow_becomes_a_gap():
    out = capex_of(year(0, -300))
    assert out.status == Status.MISSING and out.value is None
    assert out.reason == CAPEX_ZERO_AGAINST_INVESTING == "capex_zero_against_investing_outflow"
    assert out.concept is None and out.period_end == "2023-12-31" and out.fiscal_year == 2023
    assert out.detail["refused"] == {"value": "0", "concept": PLAIN, "document": "0000000001-24-000001"}


def test_a_genuine_zero_capex_stays_a_figure_when_the_investing_flow_is_quiet():
    for cfi in (0, -10, 25, None):  # nothing, 1 % of revenue, an inflow, no flow to judge by
        out = capex_of(year(0, cfi))
        assert out.value == 0 and out.status == Status.OFFICIAL, cfi


def test_the_investing_outflow_is_material_above_five_percent_of_revenue_and_not_at_it():
    assert capex_of(year(0, -50)).value == 0  # exactly 5 % of 1000
    assert capex_of(year(0, -51)).reason == CAPEX_ZERO_AGAINST_INVESTING


def test_without_a_revenue_to_size_it_any_investing_outflow_makes_the_zero_a_gap():
    assert capex_of(year(0, -1, revenue=None)).reason == CAPEX_ZERO_AGAINST_INVESTING
    assert capex_of(year(0, 0, revenue=None)).value == 0


def test_only_a_zero_capex_is_contradicted():
    assert capex_of(year(-100, -900)).value == -100


def test_a_zero_from_the_wide_concept_is_a_gap_even_with_a_quiet_investing_flow():
    out = capex_of(year(0, 4, concept=WIDE))  # Golar 2016
    assert out.reason == CAPEX_ZERO_FROM_WIDE == "capex_zero_from_wide_concept"
    assert capex_of(year(0, None, revenue=None, concept=WIDE)).reason == CAPEX_ZERO_FROM_WIDE
    assert capex_of(year(-5, 4, concept=WIDE)).value == -5  # a wide figure that is not zero stands


def test_each_period_is_judged_with_the_investing_flow_of_its_own_period():
    other = year(0, -900, year=2022, start="2022-01-01", end="2022-12-31")
    mine = year(0, 0)
    out = {f.fiscal_year: f for f in refuse_contradicted_zero_capex([*other, *mine])
           if f.line_item == "capex_ppe"}
    assert out[2022].reason == CAPEX_ZERO_AGAINST_INVESTING and out[2023].value == 0


def test_an_interim_zero_keeps_its_period_detail_and_flag_and_is_judged_by_its_own_months():
    d = {"months": 9, "filing_fp": "Q3", "form": "10-Q", "filed": "2024-11-01", "gate": "x"}
    ytd = year(0, -300, start="2024-01-01", end="2024-09-30", flags=(Flag.INTERIM,), detail=d)
    quarter = year(0, 0, start="2024-07-01", end="2024-09-30", flags=(Flag.INTERIM,),
                   detail={**d, "months": 3})
    out = [f for f in refuse_contradicted_zero_capex([*ytd, *quarter]) if f.line_item == "capex_ppe"]
    gap = next(f for f in out if f.detail["months"] == 9)
    assert gap.reason == CAPEX_ZERO_AGAINST_INVESTING and gap.flags == (Flag.INTERIM,)
    assert gap.detail["filing_fp"] == "Q3" and "gate" not in gap.detail
    assert next(f for f in out if f.detail["months"] == 3).value == 0


def test_the_other_lines_and_their_order_are_untouched():
    facts = year(0, -300)
    out = refuse_contradicted_zero_capex(facts)
    assert [f.line_item for f in out] == ["capex_ppe", "cfi", "revenue"]
    assert out[1:] == facts[1:]


def test_the_store_hands_out_the_gap_not_the_stored_zero():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "Golar", ticker="GLNG", cik="1"))
    s.replace_facts("sec:1", Source.SEC_XBRL, year(0, -300))
    got = {f.line_item: f for f in s.facts("sec:1")}
    assert got["capex_ppe"].reason == CAPEX_ZERO_AGAINST_INVESTING and got["capex_ppe"].value is None
    assert got["cfi"].value == -300
    s.close()


def test_a_conflicting_investing_flow_in_the_period_cannot_judge_the_zero_and_does_not_break_the_read():
    facts = year(0, None)
    facts.append(Fact("sec:1", "cfi", 2023, "2023-12-31", Source.SEC_XBRL, Status.CONFLICT,
                      period_start="2023-01-01", reason="conflict:concepts"))
    facts.append(fact("revenue", 1000))
    assert capex_of(facts).value == 0


def test_a_conflicting_revenue_cannot_size_the_outflow_so_any_outflow_counts():
    facts = year(0, -1, revenue=None)
    facts.append(Fact("sec:1", "revenue", 2023, "2023-12-31", Source.SEC_XBRL, Status.CONFLICT,
                      period_start="2023-01-01", reason="conflict:concepts"))
    assert capex_of(facts).reason == CAPEX_ZERO_AGAINST_INVESTING


def test_the_gap_keeps_the_override_that_produced_the_zero_so_the_override_is_not_a_no_op():
    zero = year(0, -300, detail={"override_id": 1, "override_semantic": False})
    gap = capex_of(zero)
    assert gap.detail["override_id"] == 1 and gap.detail["override_semantic"] is False
    override = Override(1, "sec:1", "concept", "acme:AdditionsToVessels", "capex_ppe", date(2023, 1, 1),
                        date(2023, 12, 31), "the vessels row", "2026-11-01")
    effect = override_effects([override], refuse_contradicted_zero_capex(zero))[1]
    assert effect["effect"] == "applied"  # (the helper gives the same detail to cfi and revenue)
    only_capex = [f for f in refuse_contradicted_zero_capex(zero) if f.line_item == "capex_ppe"]
    assert override_effects([override], only_capex)[1]["figures"] == 1
    two = year(0, -300, detail={"override_ids": [1, 2]})
    assert capex_of(two).detail["override_ids"] == [1, 2]


def test_the_gap_keeps_the_presentation_flag_and_the_shadowed_values_for_valor_gaps():
    detail = {"latest_presentation": "0001-19-000008", "filed": "2019-03-29",
              "shadowed": [{"concept": "x:Wide", "value": "-234"}]}
    out = capex_of(year(0, -300, flags=(Flag.NOT_IN_LATEST_PRESENTATION,), detail=detail))
    assert Flag.NOT_IN_LATEST_PRESENTATION in out.flags and Flag.JUDGEMENT not in out.flags
    for key, kept in detail.items():
        assert out.detail[key] == kept, key


# --- the cross-check of an ESEF filer with its 20-F: a refused zero is a gap on its side ---

def _esef(fact_):
    from dataclasses import replace
    return replace(fact_, source=Source.ESEF_XBRL, company_id="lei:X")


def _cross(esef_capex, sec_capex):
    # as the CLI reads them: each source through Store.facts, so the refusal is already done
    esef = refuse_contradicted_zero_capex([_esef(f) for f in year(esef_capex, -300)])
    merged, summary = merge(esef, refuse_contradicted_zero_capex(year(sec_capex, -300)))
    return {(f.line_item, f.fiscal_year): f for f in merged}, summary


def test_a_refused_zero_of_the_primary_is_a_gap_the_other_source_does_not_fill_nor_contradict():
    merged, summary = _cross(0, -250)  # a gap on the primary stays (the rule for a missing value)
    capex = merged["capex_ppe", 2023]
    assert capex.value is None and capex.reason == CAPEX_ZERO_AGAINST_INVESTING
    assert capex.detail["refused"]["value"] == "0" and "cross_check" not in capex.detail
    assert summary["conflicts"] == [] and summary["agreed"] == 2  # cfi and revenue agree


def test_a_refused_zero_of_the_cross_check_leaves_the_primary_figure_and_is_noted():
    merged, summary = _cross(-250, 0)
    capex = merged["capex_ppe", 2023]
    assert capex.value == -250 and capex.status == Status.OFFICIAL
    assert capex.detail["refused_twin"] == {"source": "sec_xbrl", "value": "0", "concept": PLAIN,
                                            "document": "0000000001-24-000001"}
    assert summary["conflicts"] == [] and summary["agreed"] == 2  # not counted as an agreement either


def test_two_refused_zeros_are_one_gap_with_the_other_noted_and_no_conflict():
    merged, summary = _cross(0, 0)
    capex = merged["capex_ppe", 2023]
    assert capex.value is None and capex.reason == CAPEX_ZERO_AGAINST_INVESTING
    assert capex.detail["refused_twin"]["source"] == "sec_xbrl" and "cross_check" not in capex.detail
    assert summary["conflicts"] == []


def test_in_a_comparative_only_year_the_primarys_refused_zero_is_a_note_not_a_conflict():
    esef = refuse_contradicted_zero_capex([_esef(f) for f in year(0, -300, year=2022, start="2022-01-01",
                                                                  end="2022-12-31")])
    esef += [_esef(f) for f in year(-10, -300)]
    sec = refuse_contradicted_zero_capex(year(-250, -300, year=2022, start="2022-01-01", end="2022-12-31"))
    sec += year(-10, -300)
    merged, summary = merge(esef, sec, [2023])
    capex = next(f for f in merged if f.line_item == "capex_ppe" and f.fiscal_year == 2022)
    assert capex.value == -250 and capex.source == Source.SEC_XBRL
    assert capex.detail["refused_twin"]["source"] == "esef_xbrl" and summary["conflicts"] == []
    assert capex.detail["refused_twin"]["value"] == "0"


def test_the_reader_text_says_why_the_capex_is_missing():
    for reason, words in ((CAPEX_ZERO_FROM_WIDE, "concepto amplio"),
                          (CAPEX_ZERO_AGAINST_INVESTING, "salidas de inversión")):
        accounts = {"lines": [{"label": "Inversión en inmovilizado material", "values": {
            "2016": {"value": None, "reason": reason, "notes": [], "mark": "—"}}}]}
        (block,) = unknowns_tables({"series": {}, "averages": {}}, accounts).values()
        assert words in block and "sin valor" not in block, block


# --- the consumers: the accounts table and `valor latest` (end to end on the synthetic company) ---

def _plant_zero_capex(data_dir, concept, *, cfi="0"):
    """Make every stored annual capex_ppe a zero from ``concept`` and give the nine-month interim
    columns (this year and the last) a zero capex of the same concept."""
    db = sqlite3.connect(data_dir / "valor.sqlite")
    db.row_factory = sqlite3.Row
    db.execute("UPDATE fact SET status='official', value='0', reason=NULL, concept=?, "
               "flags='[\"judgement\"]' WHERE line_item='capex_ppe'", (concept,))
    db.execute("UPDATE fact SET value=? WHERE line_item='cfi' AND value IS NOT NULL", (cfi,))
    for row in db.execute("SELECT * FROM fact WHERE line_item='revenue' AND interim=1 "
                          "AND period_start IS NOT NULL").fetchall():
        if json.loads(row["detail"]).get("months") == 9:
            cols = dict(row) | {"line_item": "capex_ppe", "value": "0", "concept": concept,
                                "flags": '["interim", "judgement"]'}
            db.execute(f"INSERT INTO fact ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                       list(cols.values()))
    db.commit()
    db.close()


def _run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


@pytest.fixture
def acme(tmp_path, capsys):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    _run(capsys, env, "fetch", "ACME", "--years", "3")
    return env, tmp_path / "data"


def test_the_accounts_table_shows_the_refused_capex_as_a_gap_with_its_reason(acme, capsys):
    env, data = acme
    _plant_zero_capex(data, WIDE)
    _, out = _run(capsys, env, "accounts", "ACME", "--years", "3")
    capex = next(line for line in out["lines"] if line["line_item"] == "capex_ppe")
    for cell in capex["values"].values():
        assert cell["value"] is None and cell["reason"] == CAPEX_ZERO_FROM_WIDE


def test_the_accounts_table_refuses_a_plain_zero_against_the_stored_investing_outflow(acme, capsys):
    env, data = acme
    _plant_zero_capex(data, PLAIN, cfi="-50000000")  # Acme's revenue is about 100 M a year
    _, out = _run(capsys, env, "accounts", "ACME", "--years", "3")
    capex = next(line for line in out["lines"] if line["line_item"] == "capex_ppe")
    assert {c["reason"] for c in capex["values"].values()} == {CAPEX_ZERO_AGAINST_INVESTING}


def test_latest_reads_the_refused_capex_as_a_gap_in_the_last_twelve_months(acme, capsys):
    env, data = acme
    _plant_zero_capex(data, WIDE)
    _, out = _run(capsys, env, "latest", "ACME")
    ltm = out["ltm"]["lines"]
    assert CAPEX_ZERO_FROM_WIDE in ltm["capex"]["reason"]
    assert ltm["capex"]["value"] is None and ltm["fcf_before_split"]["value"] is None
    for column in ("quarter", "year_to_date"):  # the interim columns do not show the 0 either
        capex = out[column]["lines"]["capex"]
        assert capex["current"]["value"] is None and capex["prior"]["value"] is None, column


def test_latest_keeps_the_same_zero_as_a_figure_when_nothing_contradicts_it(acme, capsys):
    env, data = acme
    _plant_zero_capex(data, PLAIN)  # the stored investing flow is made 0 as well
    _, out = _run(capsys, env, "latest", "ACME")
    assert Decimal(out["ltm"]["lines"]["capex"]["value"]) == 0
