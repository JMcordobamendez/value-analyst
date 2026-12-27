"""Graham's criteria for an insurer (spec of insurers, E)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal as D
from pathlib import Path

from insurer_support import analysis, company, facts, grid, record, records
from metric_support import facts_of
from test_references import stubs

from valor import keyfigures, report
from valor.fx import FxBook
from valor.interrogation import GRAHAM_COUNTS
from valor.metrics import insurer
from valor.metrics import market as mk
from valor.metrics.graham import graham
from valor.references import build_references
from valor.store import QuoteRow

TODAY = date(2026, 12, 27)


def answer(quote=None, **given):
    found = graham(company(**given), facts(), quote, FxBook({}), today=TODAY, min_revenue_eur=D("0.001"))
    return found, {c["id"]: c for c in found["criteria"]}


def test_financial_strength_is_not_applicable_and_is_not_a_fail():
    found, criteria = answer()
    assert criteria["liquidity"]["verdict"] == "not_applicable"
    assert criteria["liquidity"]["why"] == "insurer_liquidity_rule" and criteria["liquidity"]["figures"] == {}
    assert found["not_applicable"] == 1
    assert found["passed"] + found["covered"] + found["failed"] + found["unknown"] + 1 == found["of"]
    text = report.graham_table(found)
    assert "No aplicable" in text and "no aplicables 1" in text
    assert "el balance no separa lo corriente; mira la solvencia" in text and "Ratio corriente " not in text
    assert "no se muestra, por regla" not in text


def test_the_size_is_the_revenue_of_the_insurance_contracts():
    _, criteria = answer()
    figures = criteria["size"]["figures"]
    assert "insurance_revenue_eur" in figures and figures["insurance_revenue_eur"]["value"] is not None
    assert D(figures["insurance_revenue_eur"]["value"]) == 1300
    assert criteria["size"]["label"].startswith("Tamaño: ingresos por seguro")
    table = report.graham_table(answer()[0])
    assert "Ingresos por seguro (M EUR)" in table and "Ventas" not in table


def test_the_price_to_book_is_the_one_of_the_insurer():
    """Without the hybrid capital: the equity of the owners' shares, not the total."""
    hybrid = [record("hybrid_capital", 2025, 100)]
    kept = records(without=[("hybrid_capital", 2025)], extra=hybrid)
    quote = QuoteRow("t", "2026-12-21T10:00:00", "agreed", D("10"), "EUR", "2026-12-21", None,
                     {"reason": None})
    mine = company(entries=kept)
    mine.detail["share_count_check"] = "ok"
    found = graham(mine, facts(), quote, FxBook({}), today=TODAY)
    criteria = {c["id"]: c for c in found["criteria"]}
    market = mk.build_market(mine, quote, FxBook({}), TODAY)
    expected = insurer.price_book(grid(entries=kept), 2025, market)
    assert expected.value != mk.price_book(grid(entries=kept), 2025, market).value
    assert criteria["price_book"]["figures"]["price_book"]["value"] == expected.as_dict()["value"]


def test_growth_over_ten_years_is_unknown():
    _, criteria = answer()
    assert criteria["eps_growth"]["verdict"] == "unknown"


def test_growth_over_ten_years_is_unknown_because_of_the_change_of_standard():
    years = list(range(2014, 2026))
    lines = {"eps_diluted": [D(n) / 10 for n in range(10, 22)], "net_profit": [50] * 12,
             "total_equity": [400] * 12}
    # each figure read in a report of its own year; 2022 comes restated, in the report of 2023
    given = [replace(f, document=f"report{2023 if f.fiscal_year == 2022 else f.fiscal_year}")
             for f in facts_of(lines, years=years)]
    filer = company()
    filer.detail["filings"] = {f"report{y}": f"{y}-12-31" for y in years}
    found = graham(filer, given, None, FxBook({}), today=TODAY)
    criterion = {c["id"]: c for c in found["criteria"]}["eps_growth"]
    assert criterion["verdict"] == "unknown" and len(criterion["years"]) == 12
    assert criterion["why"].startswith("accounting_break_") and criterion["why"].endswith(":2022")


def test_the_note_can_quote_the_count_of_what_does_not_apply():
    analysis, accounts, _, latest = stubs()
    refs = build_references(analysis, accounts, answer()[0], latest)
    assert "graham.not_applicable" in refs
    assert refs["graham.not_applicable"]["values"]["current"]["value"] == "1"
    assert GRAHAM_COUNTS["not_applicable"] == "Criterios de Graham no aplicables"
    assert "graham.not_applicable" not in build_references(*stubs())


def dividend_years(entries=None, lines=None):
    found = graham(company(entries=entries), facts(lines), None, FxBook({}), today=TODAY)
    return found, {c["id"]: c for c in found["criteria"]}["dividends"]


def test_dividends_read_on_the_page_answer_the_years_and_show_their_mark():
    paid = [record("dividends_paid", y, 30) for y in (2023,)]
    found, criterion = dividend_years(records(extra=paid))
    assert criterion["figures"]["holds_in_available_years"] is True
    assert [str(c["value"]) for c in criterion["series"].values()] == ["30", "30", "40", "45"]
    mark = criterion["series"]["2025"]["mark"]
    row = next(line for line in report.graham_table(found).splitlines() if "20 años" in line)
    assert "Dividendos pagados, leídos de la página (M EUR)" in row
    assert all(f"{y}: " in row for y in (2022, 2023, 2024, 2025)) and f" {mark}" in row


def test_a_year_with_neither_a_record_nor_a_tag_is_unknown():
    _, criterion = dividend_years(records(without=[("dividends_paid", 2022), ("dividends_paid", 2023)],
                                          extra=[record("dividends_paid", 2023, 30)]))
    assert criterion["verdict"] == "unknown" and criterion["series"]["2022"]["value"] is None
    assert "dividends_not_tagged:[2022]" in criterion["why"]


def test_a_recorded_year_without_dividends_fails_and_a_tagged_year_carries_no_record():
    found, criterion = dividend_years()  # the record of 2023 says nothing was paid
    assert criterion["verdict"] == "fail" and "fails_in:[2023]" in criterion["why"]
    none = records(without=[("dividends_paid", y) for y in (2022, 2023, 2024, 2025)])
    found, criterion = dividend_years(none, {"dividends_paid": [-30, -31, -40, -45]})
    assert [str(c["value"]) for c in criterion["series"].values()] == ["30", "31", "40", "45"]
    assert "leídos de la página" not in report.graham_table(found)


def test_what_does_not_apply_takes_the_reason_of_the_rule_of_its_kind():
    from valor.metrics.graham import _not_applicable

    g = grid()
    criterion = _not_applicable(g, "size", "Tamaño", 2025)
    assert (criterion["verdict"], criterion["why"]) == ("not_applicable", g.spec.rule_out.reason)
    assert criterion["years"] == [2025] and criterion["figures"] == {}


NO_HYBRID = "(sin el capital híbrido)"


def labelled(*amounts):
    """What the first page, the tables and Graham call the figures that leave the hybrid capital out."""
    hybrid = [record("hybrid_capital", y, v) for y, v in amounts]
    kept = records(without=[("hybrid_capital", y) for y, _ in amounts], extra=hybrid)
    found = analysis(entries=kept, price="10")
    page = {c.short: c.label for c in keyfigures.key_rows(found)}
    table = "\n".join(report.metrics_tables(found).values())
    market = "\n".join(report.market_tables(found).values())
    checked = graham(company(entries=kept), facts(), None, FxBook({}), today=TODAY)
    criterion = {c["id"]: c for c in checked["criteria"]}["price_book"]["label"]
    return {"page_price_book": page["precio / valor contable"], "page_roe": page["ROE"],
            "table_roe": next(r for r in table.splitlines() if "Rentabilidad sobre el patrimonio" in r),
            "market": next(r for r in market.splitlines() if "Precio / valor contable" in r),
            "graham": criterion}


def test_the_labels_say_that_the_hybrid_capital_is_left_out():
    said = labelled((2025, 100))
    assert all(NO_HYBRID in text for text in said.values()), said


def test_with_no_hybrid_capital_the_labels_say_nothing_of_it():
    said = labelled()
    assert not any(NO_HYBRID in text for text in said.values()), said


def test_the_return_on_equity_says_it_for_either_year_of_its_mean_and_the_price_only_for_the_last():
    said = labelled((2024, 100))
    assert NO_HYBRID in said["page_roe"] and NO_HYBRID in said["table_roe"]
    assert not any(NO_HYBRID in said[key] for key in ("page_price_book", "market", "graham"))


def test_the_template_counts_the_criteria_that_do_not_apply():
    templates = Path(__file__).parents[1] / "plugin/skills/value-analyst/templates"
    template = (templates / "note.md").read_text("utf-8")
    line = next(row for row in template.splitlines() if "de 7 criterios" in row)
    assert "de 7 criterios <<" in line and "{{valor:graham.not_applicable}} no aplicable" in line
