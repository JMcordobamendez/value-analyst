"""The three cross-checks of a recorded measure against what the filing tags (spec of real estate, C8). None
blocks: they are said."""

from __future__ import annotations

import pytest
from metric_support import C, facts_of
from realestate_support import entry
from test_realestate import INSUR_LEI, _frozen

from valor.calc import Grid
from valor.debtsigns import DETAIL_KEY
from valor.printed import cross_checks

FAIR_VALUE_TAG = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"


@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    store, _, _ = _frozen("INSUR", INSUR_LEI, tmp_path_factory.mktemp("insur"))
    cid = f"lei:{INSUR_LEI}"
    return store.company(cid), store.facts(cid)


def insur_grid(insur):
    stored, facts = insur
    return Grid(facts, raw=stored.detail["real_estate"])


@pytest.mark.parametrize(("thousands", "codes"), [(61_000, ["total_debt_below_tags"]), (255_305, [])])
def test_a_total_debt_below_what_the_filing_tags(insur, thousands, codes):
    assert cross_checks(entry("total_debt", 2024, thousands), insur_grid(insur)) == codes


@pytest.mark.parametrize(("thousands", "codes"), [(4_967_543, []), (4_900_000, ["total_debt_below_tags"])])
def test_the_total_of_merlin_is_within_the_tolerance_of_its_tags(thousands, codes):
    g = Grid(facts_of({"st_debt": {2025: 200_000_000}, "lt_debt": {2025: 4_772_361_000}}))  # 4,972,361
    assert cross_checks(entry("total_debt", 2025, thousands), g) == codes


def test_the_borrowings_tag_counts_when_no_line_reads_it():
    signs = [{"concept": "ifrs-full:Borrowings", "value": "1000000", "kind": "balance"}]
    g = Grid(facts_of({"lt_debt": {2025: C(None, detail={DETAIL_KEY: signs})}}))
    assert cross_checks(entry("total_debt", 2025, 900), g) == ["total_debt_below_tags"]


@pytest.mark.parametrize(("thousands", "codes"), [(994, ["total_debt_below_tags"]), (996, [])])
def test_the_tolerance_over_the_lines_is_half_a_percent(thousands, codes):
    g = Grid(facts_of({"st_debt": {2025: 400_000}, "lt_debt": {2025: 600_000}}))
    assert cross_checks(entry("total_debt", 2025, thousands), g) == codes


@pytest.mark.parametrize(("tag", "thousands", "effect", "codes"), [
    ("-493846000", 493_846, "raises", ["tag_sign_differs"]),  # Merlin: a gain tagged with the sign of a loss
    ("493846000", 493_846, "raises", []),
    ("503723000", 493_846, "raises", ["tag_amount_differs"]),
    ("-503723000", 493_846, "raises", ["tag_sign_differs", "tag_amount_differs"]),
    ("493846000", None, "absent", ["tag_amount_differs"])])
def test_the_change_of_value_against_its_tag(tag, thousands, effect, codes):
    g = Grid(facts_of({"ebit": {2025: 1}}), raw={"2025": {FAIR_VALUE_TAG: tag}})
    assert cross_checks(entry("fair_value_change", 2025, thousands, effect=effect), g) == codes


def test_no_tag_no_check(insur):
    g = insur_grid(insur)
    assert cross_checks(entry("fair_value_change", 2025, 14_322, effect="raises"), g) == []
    assert cross_checks(entry("total_debt", 2025, 235_110), g) == []  # 2025 tags no debt line
    assert cross_checks(entry("epra_earnings", 2025, 1), g) == []
