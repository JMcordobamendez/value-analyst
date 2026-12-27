"""A bank from its stored figures to what ``valor metrics``, ``valor graham`` and the references give."""

from __future__ import annotations

from decimal import Decimal as D

from bank_support import BANK, YEARS, lines
from metric_support import facts_of
from test_bank_report import ACCOUNTS, TODAY, answers, company

from valor.analysis import analyse
from valor.calc import missing
from valor.fx import FxBook
from valor.latest import market_ltm
from valor.metrics.graham import graham
from valor.references import build_references
from valor.report import without_tagged_debt, without_tagged_identity
from valor.store import QuoteRow

QUOTE = QuoteRow("lei:BANK", "2026-12-27T09:00:00", "manual", D("10"), "EUR", "2026-12-23")


def test_graham_does_not_fail_a_bank_for_what_it_is_not_asked():
    _, checked = answers(company())
    verdicts = {c["id"]: c["verdict"] for c in checked["criteria"]}
    assert verdicts["size"] == verdicts["liquidity"] == "not_applicable" and checked["not_applicable"] == 2
    assert checked["of"] == 7


def test_the_market_ratios_of_a_bank_are_its_own():
    analysis, _ = answers(company())
    ratios = analysis["market"]["ratios"]
    assert ratios["per"]["reason"] != "bank_rule" and ratios["price_book"]["reason"] != "bank_rule"
    assert ratios["ev_ebit"]["reason"] == "bank_rule"
    assert {c["reason"] for c in analysis["market"]["ev"].values()} == {"bank_rule"}
    assert analysis["series"]["solidity"]["net_debt"]["2025"]["reason"] == "bank_rule"
    assert analysis["series"]["returns"]["roe"]["2025"].get("reason") != "bank_rule"


def test_what_graham_does_not_ask_of_a_bank_can_be_quoted():
    analysis, checked = answers(company())
    refs = build_references(analysis, ACCOUNTS, checked, {"available": False, "reason": "x"})
    assert {"metric.payout", "graham.not_applicable"} <= set(refs)


def test_the_market_ratios_are_over_the_profit_after_the_coupon_and_the_tangible_book():
    analysis, checked = priced(lines())
    ratios, block = analysis["market"]["ratios"], analysis["bank"]["market"]
    assert ratios["per"]["value"] == block["per"]["value"] is not None
    assert ratios["price_book"]["value"] == block["price_tbv"]["value"] is not None
    assert D(ratios["per"]["value"]).quantize(D("0.01")) == D("8.57")  # 10 x 898.866 M / 1,048,626 k
    asked = next(c for c in checked["criteria"] if c["id"] == "price_book")["figures"]["price_tbv"]
    assert asked["value"] == D(block["price_tbv"]["value"])


def test_the_accounts_of_a_bank_keep_their_tagged_lines():
    accounts, identity = {"fiscal_years": ["2025"]}, {"concept_changes": {"lt_debt": []}}
    assert without_tagged_debt(accounts, BANK, {}) is accounts
    assert without_tagged_identity(identity, BANK) is identity


def test_the_tagged_earnings_per_share_are_ruled_out():
    analysis, _ = answers(company())
    assert analysis["series"]["per_share"]["eps_diluted"]["2025"]["reason"] == "bank_rule"


def priced(chart_lines):
    """The company with a price that its figures per share can meet, through both commands."""
    firm, facts = company(), facts_of(chart_lines, years=YEARS)
    firm.detail["share_count_check"] = "ok"  # without it no figure per share meets a price
    return (analyse(firm, facts, QUOTE, FxBook({}), today=TODAY),
            graham(firm, facts, QUOTE, FxBook({}), today=TODAY))


def test_a_tagged_earnings_per_share_of_1050_reaches_no_figure():
    """Renta 4 tags 1,050.0 where its accounts print 1.050: the tag of a bank is never read."""
    tagged_eps = {**lines(), "eps_diluted": [D("1050")] * len(YEARS)}
    assert priced(tagged_eps) == priced(lines())


def test_graham_reads_the_dividends_a_bank_recorded_not_a_tag():
    _, checked = answers(company())
    paid = next(c for c in checked["criteria"] if c["id"] == "dividends")
    assert paid["series"]["2025"]["value"] == D("516717000")


def test_no_twelve_months_per_of_a_bank_without_the_coupon():
    nothing = {"net_profit_attrib": missing("net_profit_ltm", "no_interim"),
               "fcf_before_split": missing("fcf", "no_interim"), "ebit": missing("ebit", "no_interim")}
    out = market_ltm(company(), None, FxBook({}), TODAY, None, nothing)
    assert out["per_cap_ltm"]["reason"] == "ltm_coupon_unknown"
    assert out["adjusted_ev"]["reason"] == out["ev_with_leases"]["reason"] == "bank_rule"
