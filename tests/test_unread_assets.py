"""Plan 10, part A: the other current financial assets are a line of the balance that no EV subtracts, and
the report says so when they are material."""

from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of
from test_analysis import YEARS, company, facts, quote
from test_analysis_fcf_yields import ENTRY
from test_pluxee_golden import FLOAT, M, Pluxee, run

from valor.analysis import analyse
from valor.chart import load_ifrs, load_us_gaap
from valor.fx import FxBook
from valor.labels import label_es
from valor.metrics import blocks
from valor.model import Source
from valor.normalise import normalise
from valor.overrides import Override
from valor.report import market_table, market_tables, summary_figures, unread_assets_note
from valor.sec.facts import RawFact

D = Decimal
LINE = "other_current_financial_assets"
SENTENCE = ("El balance tiene {} de otros activos financieros corrientes que no se restan como caja: la "
            "deuda neta y el VE con toda la caja salen más altos de lo que saldrían con ellos")


def analysed(amount=None, **detail):
    """The synthetic company of ``test_analysis`` (50 of cash, the only liquid line) with ``amount`` of other
    current financial assets in its last year, and restricted cash so that an own cash is read."""
    extra = {"restricted_cash": {y: 20 for y in YEARS}}
    if amount is not None:
        extra[LINE] = {2023: amount}
    return analyse(company(**detail), [*facts(), *facts_of(extra, years=YEARS)], quote(), FxBook({}),
                   today=date(2024, 4, 5))


def test_the_line_is_a_balance_instant_that_is_neither_liquid_nor_client_funds():
    chart, us = load_us_gaap()
    ids = [line.id for line in chart.lines]
    assert ids[ids.index("marketable_noncurrent") + 1] == LINE
    line = chart.line(LINE)
    assert (line.statement, line.kind, line.unit) == ("bs", "instant", "currency")
    assert not line.liquid and not line.client_funds
    assert LINE not in blocks.ev_cash_lines()
    assert us.for_line(LINE) == ()
    assert label_es(LINE, line.label) == "Otros activos financieros corrientes (no restados como caja)"


def test_the_ifrs_candidates_are_the_narrow_concept_and_then_the_wide_total_as_a_judgement():
    _, ifrs = load_ifrs()
    assert [(c.concept, c.sign, c.judgement) for c in ifrs.for_line(LINE)] == [
        ("ifrs-full:OtherCurrentFinancialAssets", 1, False),
        ("ifrs-full:CurrentFinancialAssets", 1, True)]


def test_no_ev_net_debt_or_invested_capital_reads_the_line():
    without, with_them = analysed(), analysed("1000")
    assert with_them["series"] == without["series"]
    assert with_them["market"] == without["market"]


def test_the_engine_reports_the_line_only_from_a_tenth_of_the_liquid_assets_of_the_last_year():
    tenth = analysed("5")  # exactly 10 % of 50
    assert "unread_financial_assets" in tenth and D(tenth["unread_financial_assets"]["value"]) == 5
    assert "unread_financial_assets" not in analysed("4.99")
    assert "unread_financial_assets" not in analysed("0")
    assert "unread_financial_assets" not in analysed()


def test_the_sentence_has_the_figure_of_the_engine_and_its_mark():
    assert unread_assets_note(analysed("2500000")) == SENTENCE.format("2,5 M USD ✓")
    assert unread_assets_note(analysed()) is None


def test_the_key_figures_and_the_market_table_say_it_when_there_is_no_own_cash():
    out = analysed("2500000")
    line = "- " + SENTENCE.format("2,5 M USD ✓")
    assert line in summary_figures(out).splitlines()
    assert line in market_table(out).splitlines()
    assert "otros activos financieros" not in summary_figures(analysed()) + market_table(analysed())


def test_with_an_own_cash_of_the_last_year_only_the_market_table_says_it():
    out = analysed("2500000", own_cash={"2023": ENTRY})
    assert "own_cash" in out["market"]
    assert "otros activos financieros" not in summary_figures(out)
    assert "- " + SENTENCE.format("2,5 M USD ✓") in market_table(out).splitlines()
    old = analysed("2500000", own_cash={"2022": ENTRY})  # a record of an earlier year changes nothing
    assert SENTENCE.format("2,5 M USD ✓") in summary_figures(old)


def test_every_part_of_a_cut_market_table_says_it():
    parts = market_tables(analysed("2500000"), budget=24)
    assert len(parts) > 1
    assert all(SENTENCE.format("2,5 M USD ✓") in text for text in parts.values())


def normalised(*overridden, target="liquid_investments"):
    """An IFRS year that tags both the narrow concept (971) and the wide total (1,000), with an override of
    each concept of ``overridden`` onto ``target``."""
    end = date(2025, 12, 31)
    raw = [RawFact(f"ifrs-full:{concept}", "EUR", None, end, D(value), "R", "ESEF", date(2026, 3, 1), 2025,
                   "FY") for concept, value in (("OtherCurrentFinancialAssets", 971),
                                                ("CurrentFinancialAssets", 1000))]
    raw.append(RawFact("ifrs-full:Revenue", "EUR", date(2025, 1, 1), end, D(1), "R", "ESEF",
                       date(2026, 3, 1), 2025, "FY"))
    overrides = [Override(i, "lei:X", "concept", f"ifrs-full:{concept}", target, end, end, "r", "now")
                 for i, concept in enumerate(overridden, 1)]
    result = normalise("lei:X", raw, *load_ifrs(), overrides=overrides, source=Source.ESEF_XBRL)
    return {f.line_item: f.value for f in result.facts if f.fiscal_year == 2025}


@pytest.mark.parametrize("target", ["liquid_investments", "marketable_current"])
@pytest.mark.parametrize("concept", ["OtherCurrentFinancialAssets", "CurrentFinancialAssets"])
def test_a_concept_an_override_moves_empties_the_line_and_no_other_of_its_concepts_stands_in(concept, target):
    assert normalised()[LINE] == 971
    moved = normalised(concept, target=target)
    assert moved[LINE] is None
    assert moved[target] == (971 if concept == "OtherCurrentFinancialAssets" else 1000)


def test_a_removed_override_leaves_the_line_as_it_was():
    end = date(2025, 12, 31)
    raw = [RawFact("ifrs-full:OtherCurrentFinancialAssets", "EUR", None, end, D(971), "R", "ESEF",
                   date(2026, 3, 1), 2025, "FY"),
           RawFact("ifrs-full:Revenue", "EUR", date(2025, 1, 1), end, D(1), "R", "ESEF", date(2026, 3, 1),
                   2025, "FY")]
    gone = Override(1, "lei:X", "concept", "ifrs-full:OtherCurrentFinancialAssets", "liquid_investments", end,
                    end, "r", "now", removed_at="later")
    result = normalise("lei:X", raw, *load_ifrs(), overrides=[gone], source=Source.ESEF_XBRL)
    [line] = [f for f in result.facts if f.line_item == LINE and f.fiscal_year == 2025]
    assert line.value == 971


def test_pluxee_reads_the_line_and_an_override_onto_liquid_investments_moves_it_and_counts_it_once(
        tmp_path_factory):
    plain = Pluxee(tmp_path_factory.mktemp("unread"))
    assert [plain.facts[(LINE, y)].value for y in (2025, 2026)] == [971 * M, 1320 * M]
    override = ["override", "PLX", "ifrs-full:OtherCurrentFinancialAssets", "liquid_investments", "--from",
                "2023-08-31", "--to", "2026-08-31", "--semantic", "--reason", "term deposits and bonds"]
    moved = Pluxee(tmp_path_factory.mktemp("unread-moved"), [override])
    for year, amount in ((2025, 971), (2026, 1320)):
        fact = moved.facts.get((LINE, year))
        assert fact is None or fact.value is None
        before, after = blocks.liquid(plain.grid, year), blocks.liquid(moved.grid, year)
        assert after.value - before.value == amount * M


def test_pluxee_prints_the_sentence_with_its_1320_millions(tmp_path_factory):
    firm = Pluxee(tmp_path_factory.mktemp("unread-report"), FLOAT)
    code, out = run(firm.env, "metrics", "PLX")
    assert code == 0, out
    assert D(out["unread_financial_assets"]["value"]) == 1320 * M
    assert unread_assets_note(out).startswith("El balance tiene 1.320,0 M EUR ✓ de otros activos")
