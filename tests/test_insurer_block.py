"""The block of an insurer's analysis (spec of insurers, D and F)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from insurer_support import INSURER, YEARS, analysis, company, facts, record, records
from metric_support import facts_of
from realestate_support import printed

from valor import insurer as filed
from valor import latest
from valor.analysis import analyse
from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics import insurer
from valor.store import QuoteRow


def test_the_years_of_an_insurer_are_the_comparable_ones_and_its_ratios_replace_the_generic():
    found = analysis(price="10")
    block = found["insurer"]
    assert found["fiscal_years"] == [2022, 2023, 2024, 2025] and block["comparable_years"] == 4
    assert found["market"]["ratios"]["price_book"] == block["price"]["price_book"]
    assert found["market"]["ratios"]["per"] == block["price"]["per"]


def test_a_fall_of_the_confidence_level_is_kept_and_a_rise_is_not():
    def confidence(before, now):
        extra = [record("risk_adjustment_confidence", y, v) for y, v in ((2024, before), (2025, now))]
        return analysis(entries=records(extra=extra))["insurer"]["confidence_fall"]

    assert confidence("0.75", "0.65") == {"from": "0.75", "to": "0.65"}
    assert confidence("0.65", "0.75") is None and confidence("0.75", "0.75") is None
    assert analysis()["insurer"]["confidence_fall"] is None


def test_fewer_columns_do_not_shorten_the_years_of_the_mean_margin():
    found = analyse(company(), facts(), None, FxBook({}), today=date(2026, 12, 27), years=2)["insurer"]
    assert found["years"] == ["2024", "2025"]
    assert (found["span"]["first"], found["span"]["last"], found["comparable_years"]) == ("2022", "2025", 4)


@pytest.mark.parametrize("owners,said", [(100, False), (90, False), (89, True)])
def test_the_minorities_are_said_only_above_a_tenth_of_the_profit(owners, said):
    lines = {"net_profit": [60, -10, 80, 100], "net_profit_attrib": [60, -10, 80, owners]}
    assert analysis(lines=lines)["insurer"]["minorities"] is said


def test_assets_for_sale_that_two_filings_give_differently_are_not_a_zero():
    held = filed.ASSETS_HELD_FOR_SALE
    assert analysis(changed={held: {2025: None}})["insurer"]["assets_held_for_sale"] is True
    assert analysis(changed={held: {2025: 0}})["insurer"]["assets_held_for_sale"] is False


@pytest.mark.parametrize("accounts,read", [("ifrs4", True), ("local", True), ("ifrs17", False)])
def test_only_a_ratio_recorded_from_the_old_accounts_enters_the_old_table(accounts, read):
    years = [2021, *YEARS]
    ratio = record("combined_ratio", 2021, Decimal("0.95"), figure="95.0", accounts=accounts)
    g = Grid(facts_of({"total_equity": [350, 400, 450, 500, 550]}, years=years), (), printed=printed(ratio),
             kind=INSURER, insurance={"2021": {filed.OLD_PREMIUMS: "950"}})
    found = insurer._old_standard(g)["2021"]["combined_ratio"]
    assert (found["value"] is not None) is read
    assert read or found["reason"] == "combined_ratio_of_the_new_standard"  # it was recorded: say why not


def test_latest_builds_its_grid_with_the_kind_of_the_insurer(monkeypatch):
    """The breaks of a kind apply only where ``Grid`` is given it."""
    seen: list[dict] = []
    real = latest.Grid

    def spy(*args, **kwargs):
        seen.append(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(latest, "Grid", spy)
    latest.latest(company(), facts(), [], None, FxBook({}), None, None, today=date(2026, 12, 27))
    assert seen[0]["kind"] == INSURER


def test_an_old_year_with_equity_and_profit_is_printed_without_the_old_tags():
    years = [2021, *YEARS]
    lines = {"total_equity": [350, 400, 450, 500, 550], "net_profit": [40, 60, -10, 80, 90]}
    g = Grid(facts_of(lines, years=years), (), printed=printed(), kind=INSURER, insurance={})
    old = insurer._old_standard(g)["2021"]
    assert Decimal(old["equity"]["value"]) == 350 and Decimal(old["profit"]["value"]) == 40
    assert old["earned_premiums"]["value"] is None and old["earned_premiums"]["reason"]
    empty = Grid(facts_of({"revenue": [1, 1, 1, 1, 1]}, years=years), (), printed=printed(), kind=INSURER,
                 insurance={})
    assert insurer._old_standard(empty) == {}


def test_the_price_of_an_insurer_over_its_book_value():
    mine = company()
    mine = replace(mine, detail={**mine.detail, "share_count_check": "ok"})
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    found = analyse(mine, facts(), quote, FxBook({}), today=date(2026, 12, 27))
    price_book = found["market"]["ratios"]["price_book"]
    assert f"{Decimal(price_book['value']):.4f}" == "1.8364"  # 10 over a book value per share of 5.4455


def test_a_price_over_a_book_value_is_refused_where_a_split_is_not_ruled_out():
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", Decimal("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    found = analyse(company(), facts(), quote, FxBook({}), today=date(2026, 12, 27))
    price_book = found["insurer"]["price"]["price_book"]
    assert price_book["value"] is None and price_book["reason"].startswith("per_share_refused:")


def test_2022_is_a_comparable_year_and_no_row_of_the_old_table():
    assert analysis()["insurer"]["old_standard"] == {}


def test_two_different_figures_of_the_old_standard_are_a_conflict_and_not_untagged():
    found = analysis(changed={filed.OLD_PREMIUMS: {2022: 1}})  # only to have the year in the tags
    assert found["insurer"]["old_standard"] == {}
    g = Grid(facts_of({"revenue": [1, 1, 1, 1, 1]}, years=[2021, *YEARS]), (), printed=printed(),
             kind=INSURER, insurance={"2021": {filed.OLD_PREMIUMS: None, filed.OLD_PROVISIONS: "7"}})
    old = insurer._old_standard(g)["2021"]
    premiums = old["earned_premiums"]
    assert (premiums["value"], premiums["reason"], premiums["status"]) == (
        None, insurer.TAG_CONFLICT, "conflict")
    assert old["technical_provisions"]["value"] == 7
    alone = Grid(facts_of({"revenue": [1, 1, 1, 1, 1]}, years=[2021, *YEARS]), (), printed=printed(),
                 kind=INSURER, insurance={"2021": {filed.OLD_PREMIUMS: None}})
    assert "2021" in insurer._old_standard(alone)


def test_the_block_carries_the_solvency_checks_and_the_differences_with_the_tags():
    given = {"perimeter": "solo", "model": "standard", "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, figure="300", **given),
             record("solvency_requirement", 2025, 150, figure="150", **given),
             record("reinsurance_result", 2025, -25)]
    block = analysis(entries=records(extra=extra))["insurer"]
    assert block["solvency_checks"]["2025"]["agrees"] is True
    assert [(d["line"], d["year"]) for d in block["tag_differences"]] == [("reinsurance_result", "2025")]


def test_each_solvency_figure_says_its_perimeter_and_the_block_says_when_two_differ():
    solo = {"perimeter": "solo", "model": "standard", "as_of": "2025-12-31"}
    group = {**solo, "perimeter": "group"}
    extra = [record("own_funds", 2025, 300, **solo), record("solvency_requirement", 2025, 150, **solo),
             record("scr_deferred_tax_adjustment", 2025, 30),
             record("solvency_ratio", 2025, Decimal("2"), figure="200", **group)]
    block = analysis(entries=records(extra=extra))["insurer"]
    cell = block["series"]["solvency_without_deferred_tax"]["2025"]
    assert solo.items() <= cell["detail"].items()
    assert group.items() <= block["series"]["solvency_ratio"]["2025"]["detail"].items()
    assert block["solvency_basis_differs"] == {"2025": {"solvency_ratio": group,
                                                        "solvency_without_deferred_tax": solo}}
    same = analysis(entries=records(extra=extra[:3]))["insurer"]
    assert same["solvency_basis_differs"] == {}
