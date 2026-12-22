import json
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import AnalysisError, analyse
from valor.compare import AMOUNTS, RATIOS, Entry, compare
from valor.fx import FxBook
from valor.quote import confirm_by_hand
from valor.store import Company, QuoteRow

D = Decimal
YEARS = [2021, 2022, 2023]
TODAY = date(2024, 1, 15)
COVER = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}


def alternating():
    """52 weekly rows from 4 January 2023, 1 and 2 USD per euro in turn: the average of 2023 is
    1.5, the rate on 20 December (row 50) is 1 and the closing rate of 31 December (row 51) is 2."""
    return FxBook({"USD": [(date(2023, 1, 4) + timedelta(days=7 * k), D(1 + k % 2))
                           for k in range(52)]})


def lines(scale):
    """Constant revenue, so no growth capex: maintenance capex is the capex itself (50). The normalised
    FCF of each year is 150 + 60 - 10 - 50 = 150."""
    flat = lambda value: [value] * 3  # noqa: E731
    return facts_of({
        "revenue": flat(1500 * scale), "gross_profit": flat(600 * scale),
        "ebit": flat(300 * scale), "net_profit_attrib": flat(150 * scale),
        "cfo": flat(200 * scale), "capex_ppe": flat(-50 * scale), "ppe_net": flat(500 * scale),
        "dep_ppe": flat(60 * scale), "cash": flat(50 * scale), "st_debt": flat(0),
        "lt_debt": flat(100 * scale), "equity_attrib": flat(900 * scale),
        "net_profit": flat(150 * scale), "da_total": flat(60 * scale),
        "lease_principal_paid": flat(-10 * scale)}, years=YEARS)


def entry(name, currency, scale=1, *, price="10", fx=None, facts=None):
    company = Company(name.lower(), name, ticker=name, currency=currency, fetched_on="2026-10-21",
                      detail={"cover_count": COVER, "share_count_check": "ok",
                              "last_annual": {"filed": "2024-02-15"}})
    quote = QuoteRow(name.lower(), "2024-01-15T10:00:00", "manual", D(price), currency,
                     "2023-12-20", None, {"reason": None})
    return Entry(company, lines(scale) if facts is None else facts, quote,
                 fx or alternating())


def table(**kw):
    out = compare([entry("AAA", "USD"), entry("BBB", "EUR", price="20")], [], today=TODAY, **kw)
    return out, {row["id"]: row["values"] for row in out["rows"]}


def test_every_row_has_one_cell_per_covered_company():
    out, rows = table()
    assert [c["name"] for c in out["companies"]] == ["AAA", "BBB"]
    assert [r["id"] for r in out["rows"]] == [k for k, _ in AMOUNTS] + [r[0] for r in RATIOS]
    assert all(len(cells) == 2 for cells in rows.values())


def test_flows_are_converted_at_the_average_rate_of_the_fiscal_year():
    _, rows = table()
    usd = {k: rows[k][0] for k in ("revenue", "ebit", "net_profit_attrib", "fcf_normalised")}
    assert [usd[k]["value"] for k in usd] == [D(1000), D(200), D(100), D(100)]  # USD / 1.5
    assert usd["revenue"]["mark"] == "Q"
    assert usd["revenue"]["notes"] == ["fx:USD:average 2023-01-01..2023-12-31"]
    assert usd["fcf_normalised"]["mark"] == "QE"  # an estimate, converted: the letters stay
    assert rows["revenue"][1]["value"] == D(1500) and rows["revenue"][1]["mark"] == "✓"


def test_balances_are_converted_at_the_closing_rate_of_the_balance_sheet_date():
    _, rows = table()
    assert rows["net_debt"][0]["value"] == D(25)  # (100 - 50) USD / 2, the rate of 27 December
    assert rows["net_debt"][0]["notes"][-1] == "fx:USD:closing 2023-12-27"
    assert rows["net_debt"][1]["value"] == D(50)


def test_market_amounts_are_converted_at_the_closing_rate_of_the_price_date():
    _, rows = table()
    assert rows["market_cap"][0]["value"] == D(1000)  # 10 USD x 100 shares, at 1 on 20 December
    assert rows["adjusted_ev"][0]["value"] == D(1050)  # + 100 of debt - 50 of cash
    assert rows["market_cap"][0]["mark"] == "Q"
    assert rows["market_cap"][1]["value"] == D(2000) and rows["market_cap"][1]["mark"] == "Q"


def test_ratios_are_never_converted():
    _, rows = table()
    assert rows["gross_margin"][0]["value"] == rows["gross_margin"][1]["value"] == D("0.4")
    assert rows["net_debt_ebit"][0]["value"] == D("50") / D(300)
    assert rows["price_book"][0]["value"] == D(1000) / D(900)  # in USD, as reported
    assert rows["price_book"][1]["value"] == D(2000) / D(900)


def test_each_company_is_shown_at_its_own_period_end_with_its_coverage():
    out, _ = table()
    first = out["companies"][0]
    assert first["last_fiscal_year"] == 2023 and first["period_end"] == "2023-12-31"
    assert (first["first_year"], first["years_with_data"]) == (2021, 3)
    assert first["lines_with_value"] == 15 and first["currency"] == "USD"
    assert first["quote"] == {"status": "manual", "price_date": "2023-12-20"}


def test_a_company_that_cannot_be_analysed_is_listed_as_not_covered():
    empty = Entry(Company("z", "ZZZ", currency="USD", detail={}), [], None, FxBook({}))
    peer = {"company": "MISSING", "reason": "not_fetched: run `valor fetch MISSING`"}
    out = compare([entry("AAA", "USD"), empty], [peer], today=TODAY)
    assert [c["name"] for c in out["companies"]] == ["AAA"]
    assert out["not_covered"][0] == peer
    assert out["not_covered"][1]["company"] == "ZZZ"
    assert out["not_covered"][1]["reason"].startswith("no_data:")
    assert all(len(row["values"]) == 1 for row in out["rows"])


def test_without_exchange_rates_the_amounts_say_so_and_the_ratios_stay():
    out = compare([entry("AAA", "USD", fx=FxBook({}))], [], today=TODAY)
    rows = {row["id"]: row["values"][0] for row in out["rows"]}
    assert rows["revenue"]["value"] is None
    assert rows["revenue"]["reason"].startswith("fx_unavailable:USD@2023-01-01")
    assert rows["net_debt"]["reason"].startswith("fx_unavailable:USD@2023-12-31")
    assert rows["gross_margin"]["value"] == D("0.4")


def test_a_gap_in_one_company_stays_a_gap_with_its_reason_and_is_never_filled():
    """The peer does not tag its cash: its net debt, EV and the ratios built on them are gaps that
    carry the reason, while the other company keeps its figures."""
    untagged = lines(1)
    untagged = [f for f in untagged if f.line_item != "cash"]
    out = compare([entry("AAA", "USD"), entry("BBB", "EUR", price="20", facts=untagged)], [],
                  today=TODAY)
    rows = {row["id"]: row["values"] for row in out["rows"]}
    for key in ("net_debt", "adjusted_ev"):
        gap = rows[key][1]
        assert gap["value"] is None and gap["reason"], key
        assert rows[key][0]["value"] is not None
    assert rows["net_debt_ebit"][1]["value"] is None and rows["net_debt_ebit"][1]["reason"]
    assert rows["market_cap"][1]["value"] == D(2000)  # what does not depend on the gap stays
    assert rows["gross_margin"][1]["value"] == D("0.4")


AV_CLOSE, TYPED_CLOSE = "1234.56", "1357.91"


def disputed_quote():
    """A real ``disagree`` row, built the way ``valor quote --price`` builds it."""
    seen = {"price": AV_CLOSE, "currency": "EUR", "price_date": "2023-12-20"}
    decision, check = confirm_by_hand(D(TYPED_CLOSE), date(2023, 12, 20), "EUR", "Google Finance",
                                      seen)
    assert decision.status == "disagree" and AV_CLOSE in decision.reason
    return QuoteRow("bbb", "2024-01-15T10:00:00", "disagree", None, None, None, None,
                    {"reason": decision.reason, "errors": {}, "notes": [],
                     "sources": {"alphavantage": seen}, "given_by": "Josemi",
                     "confirmation": check})


def test_a_peer_with_a_disputed_price_has_no_market_amounts_and_neither_close_leaves_the_table():
    bare = entry("BBB", "EUR", price="20")
    out = compare([entry("AAA", "USD"), Entry(bare.company, bare.facts, disputed_quote(), bare.fx)],
                  [], today=TODAY)
    rows = {row["id"]: row["values"][1] for row in out["rows"]}
    why = "missing_input:price(quote_disagree:price_mismatch)"
    assert rows["market_cap"]["value"] is None and rows["market_cap"]["reason"] == why
    assert rows["adjusted_ev"]["value"] is None and rows["adjusted_ev"]["reason"] == why
    assert rows["revenue"]["value"] == D(1500) and rows["gross_margin"]["value"] == D("0.4")
    assert rows["price_book"]["value"] is None and rows["per"]["value"] is None
    text = json.dumps(out, default=str)
    assert AV_CLOSE not in text and TYPED_CLOSE not in text
    assert out["companies"][1]["quote"] == {"status": "disagree", "price_date": None}


def test_the_company_under_study_without_annual_data_is_an_error_not_a_peer():
    empty = Entry(Company("z", "ZZZ", currency="USD", detail={}), [], None, FxBook({}))
    with pytest.raises(AnalysisError) as raised:
        compare([empty, entry("AAA", "USD")], [], today=TODAY)
    assert raised.value.code == "no_data" and "ZZZ" in str(raised.value)


def test_lines_with_value_counts_the_lines_the_last_year_gives_not_the_ones_it_lost():
    spec = {"revenue": [1, 2, 3], "ebit": [1, 2, 3], "cash": [1, 2, None], "equity_attrib": [1, 2, 3]}
    facts = facts_of(spec, years=YEARS)
    out = compare([entry("AAA", "USD", facts=facts)], [], today=TODAY)
    # cash is a null fact in 2023 (the filer stopped tagging it): three lines left, not four
    assert out["companies"][0]["lines_with_value"] == 3


# --- the table is pinned cell by cell ---------------------------------------------------------
def pin_facts():
    """2017-2023, one year per value: revenue is 32 times higher in five years (the 5-year CAGR is exactly 1;
    the 3-year one is not), no PP&E (no growth capex: the maintenance capex is the capex, 500), EBIT and cash
    from operations of the first years differ so that the means cannot equal the last year."""
    flat = lambda value: [value] * 7  # noqa: E731
    return facts_of({
        "revenue": [500, 1000, 2000, 3000, 8000, 16000, 32000],
        "gross_profit": flat(12800), "ebit": [1000, 1000, 1000, 2000, 2000, 2000, 2000],
        "net_profit_attrib": flat(1500), "income_tax": flat(400), "pretax_profit": flat(2000),
        "eps_diluted": flat("2.5"), "interest_expense_debt": flat(250),
        "cfo": [2500, 2500, 1500, 1500, 1500, 1500, 1500], "capex_ppe": flat(-500),
        "ppe_net": flat(0), "dep_ppe": flat(600), "lease_principal_paid": flat(-100),
        "cash": flat(1000), "st_debt": flat(0), "lt_debt": flat(4000),
        "lease_current": flat(200), "lease_noncurrent": flat(300), "net_profit": flat(1500),
        "da_total": flat(600),
        "equity_attrib": flat(5000), "total_assets": flat(20000),
        "total_current_assets": flat(5000), "total_current_liabilities": flat(4000),
        "total_liabilities": flat(11000)}, years=list(range(2017, 2024)))


def pin_entry():
    company = Company("pin", "PIN", ticker="PIN", currency="USD", fetched_on="2026-10-21",
                      detail={"cover_count": {"status": "ok", "shares": "120",
                                              "as_of": "2023-12-15"},
                              "share_count_check": "ok"})
    quote = QuoteRow("pin", "2024-01-15T10:00:00", "manual", D(10), "USD", "2023-12-20", None,
                     {"reason": None})
    return Entry(company, pin_facts(), quote, alternating())


# Worked by hand. Invested capital 5000 + 4000 - 1000 = 8000, tax 400 / 2000 = 0.2, so ROIC is
# 2000 x 0.8 / 8000 = 0.2 (0.1 in the two years of EBIT 1000: the 5-year mean (0.1 + 4 x 0.2) / 5
# = 0.18, the full one (2 x 0.1 + 4 x 0.2) / 6). Capital employed 20000 - 4000 = 16000. Net
# debt 4000 - 1000 = 3000. FCF = 1500 - 100 - 500 = 900 over the last five years (1900 in 2018);
# before leases 1000. Market cap 10 x 120 = 1200; adjusted EV 1200 + 4000 - 1000 = 4200; with the
# leases (500) 4700; conservative 1200 + 11000 - 1000 = 11200. The normalised FCF is 1500 + 600 - 100 - 500
# = 1500 (maintenance capex 500: no PP&E, so no growth capex, and a floor of 300); before leases 1600.
PINNED_RATIOS = {
    "roic": "0.2", "roce": "0.125", "roic_avg_last5": "0.18", "gross_margin": "0.4",
    "ebit_margin": "0.0625", "net_margin": "0.046875", "revenue_cagr5": "1",
    "net_debt_ebit": "1.5", "interest_cover": "8", "current_ratio": "1.25",
    "cash_conversion": "0.6", "per": "4", "ev_ebit": "2.1", "price_book": "0.24",
    "fcf_normalised_yield_adjusted": "0.357143",  # 1500 / 4200
    "fcf_normalised_yield_adjusted_with_leases": "0.340426",  # 1600 / 4700
    "fcf_normalised_yield_conservative": "0.142857"}  # 1600 / 11200


def test_every_ratio_row_is_the_metric_it_names_with_the_value_worked_by_hand():
    out = compare([pin_entry()], [], today=TODAY)
    assert [r[0] for r in RATIOS] == list(PINNED_RATIOS)  # the table has no row without a pin
    cells = {row["id"]: row["values"][0] for row in out["rows"]}
    for key, expected in PINNED_RATIOS.items():
        assert cells[key]["value"].quantize(D("0.000001")) == D(expected).quantize(D("0.000001")), key
    assert len(set(PINNED_RATIOS.values())) == len(PINNED_RATIOS)  # no two rows can be swapped


def test_the_normalised_fcf_row_is_the_figure_of_the_last_year_in_euros():
    out = compare([pin_entry()], [], today=TODAY)
    cell = next(row for row in out["rows"] if row["id"] == "fcf_normalised")["values"][0]
    assert cell["value"] == D(1000)  # 1500 dollars at the average rate of 2023, 1.5
    assert cell["mark"] == "QE" and cell["notes"][-1] == "fx:USD:average 2023-01-01..2023-12-31"


def test_every_row_says_whether_it_is_an_amount_or_a_ratio_and_the_table_is_in_euros():
    out = compare([pin_entry()], [], today=TODAY)
    assert out["currency"] == "EUR"
    kinds = {row["id"]: row["kind"] for row in out["rows"]}
    assert kinds == {**{key: "amount" for key, _ in AMOUNTS}, **{r[0]: "ratio" for r in RATIOS}}
    assert {row["id"]: row["label"] for row in out["rows"]}["roic"] == "ROIC"


# --- each company at its own last fiscal year ----------------------------------------------------
def by_year(rev, ebit, profit, cfo, debt, cash, equity, gross):
    flat = lambda value, n: [value] * n  # noqa: E731
    n = len(rev)
    return {"revenue": rev, "ebit": ebit, "net_profit_attrib": profit, "cfo": cfo,
            "net_profit": profit, "da_total": flat(60, n),
            "capex_ppe": flat(-50, n), "ppe_net": flat(0, n), "dep_ppe": flat(60, n),
            "cash": cash, "st_debt": flat(0, n), "lt_debt": debt, "equity_attrib": equity,
            "gross_profit": gross}


def september(facts):
    return [replace(f, period_end=f"{f.fiscal_year}-09-30") for f in facts]


def daily_rate(first, weeks, rate):
    return FxBook({"USD": [(first + timedelta(days=7 * k), D(rate)) for k in range(weeks)]})


def two_ends():
    a = entry("AAA", "EUR", fx=FxBook({}), facts=facts_of(by_year(
        [1000, 1100, 1200], [100, 110, 120], [60, 70, 80], [200, 210, 220], [300, 320, 350],
        [50, 60, 70], [500, 520, 540], [400, 420, 440]), years=YEARS))
    b = entry("BBB", "USD", price="20", fx=daily_rate(date(2021, 9, 1), 110, 2),
              facts=september(facts_of(by_year(
                  [2000, 3000, 4000], [200, 300, 400], [100, 150, 200], [400, 500, 600],
                  [700, 850, 900], [100, 200, 300], [1000, 1100, 1200], [800, 900, 1000]),
                  years=[2020, 2021, 2022])))
    quote = QuoteRow("bbb", "2023-01-10T10:00:00", "manual", D(20), "USD", "2022-12-20", None,
                     {"reason": None})
    return compare([a, replace(b, quote=quote)], [], today=date(2023, 1, 15))


def test_each_company_is_shown_at_its_own_last_fiscal_year_not_a_common_one():
    out = two_ends()
    first, second = out["companies"]
    assert (first["last_fiscal_year"], first["period_end"], first["first_year"]) == (
        2023, "2023-12-31", 2021)
    assert (second["last_fiscal_year"], second["period_end"], second["first_year"]) == (
        2022, "2022-09-30", 2020)
    assert second["years_with_data"] == 3 and second["quote"]["price_date"] == "2022-12-20"


def test_the_amounts_of_each_company_are_those_of_its_last_year_in_euros():
    rows = {row["id"]: row["values"] for row in two_ends()["rows"]}
    # AAA (euros, 2023): normalised FCF 80 + 60 - 50 (no growth capex, a floor of 30); net debt 350 - 70;
    # cap 10 x 100; EV 1000 + 350 - 70
    # BBB (dollars at 2 per euro, year to 30 September 2022): normalised FCF (200 + 60 - 50) / 2; net debt
    # (900 - 300) / 2; cap 20 x 100 / 2; EV (2000 + 900 - 300) / 2
    assert [rows["revenue"][i]["value"] for i in (0, 1)] == [D(1200), D(2000)]
    assert [rows["ebit"][i]["value"] for i in (0, 1)] == [D(120), D(200)]
    assert [rows["net_profit_attrib"][i]["value"] for i in (0, 1)] == [D(80), D(100)]
    assert [rows["fcf_normalised"][i]["value"] for i in (0, 1)] == [D(90), D(105)]
    assert [rows["net_debt"][i]["value"] for i in (0, 1)] == [D(280), D(300)]
    assert [rows["market_cap"][i]["value"] for i in (0, 1)] == [D(1000), D(1000)]
    assert [rows["adjusted_ev"][i]["value"] for i in (0, 1)] == [D(1280), D(1300)]
    assert rows["revenue"][1]["notes"] == ["fx:USD:average 2021-10-01..2022-09-30"]
    assert rows["net_debt"][1]["notes"][-1] == "fx:USD:closing 2022-09-28"


def test_the_ratios_of_each_company_are_those_of_its_last_year():
    rows = {row["id"]: row["values"] for row in two_ends()["rows"]}
    q6 = lambda cell: cell["value"].quantize(D("0.000001"))  # noqa: E731
    assert [q6(rows["gross_margin"][0]), q6(rows["gross_margin"][1])] == [
        D("0.366667"), D("0.25")]  # 440 / 1200 and 1000 / 4000
    assert [q6(rows["ebit_margin"][0]), q6(rows["ebit_margin"][1])] == [D("0.1"), D("0.1")]
    assert [q6(rows["net_debt_ebit"][0]), q6(rows["net_debt_ebit"][1])] == [
        D("2.333333"), D("1.5")]  # 280 / 120 and 600 / 400
    assert [q6(rows["price_book"][0]), q6(rows["price_book"][1])] == [
        D("1.851852"), D("1.666667")]  # 1000 / 540 and 2000 / 1200


LABELS = {
    "revenue": "Ventas", "ebit": "EBIT", "net_profit_attrib": "Beneficio atribuible",
    "fcf_normalised": "FCF normalizado del año", "net_debt": "Deuda financiera neta",
    "market_cap": "Capitalización",
    "adjusted_ev": "VE ajustado", "roic": "ROIC", "roce": "ROCE",
    "roic_avg_last5": "ROIC medio", "gross_margin": "Margen bruto",
    "ebit_margin": "Margen EBIT", "net_margin": "Margen neto",
    "revenue_cagr5": "Ventas CAGR 5 años", "net_debt_ebit": "Deuda neta / EBIT",
    "interest_cover": "Cobertura de intereses", "current_ratio": "Ratio corriente",
    "cash_conversion": "Conversión en caja", "per": "PER", "ev_ebit": "VE / EBIT",
    "price_book": "Precio / valor contable",
    "fcf_normalised_yield_adjusted": "Rentabilidad FCF normalizado sobre VE ajustado",
    "fcf_normalised_yield_adjusted_with_leases":
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
    "fcf_normalised_yield_conservative": "Rentabilidad FCF normalizado sobre VE conservador"}


def test_every_row_has_its_exact_label_and_the_table_its_note():
    out, _ = table()
    assert {row["id"]: row["label"] for row in out["rows"]} == LABELS
    assert out["notes"] == [
        "Amounts in euros: flows at the average rate of each fiscal year, balances at the closing "
        "rate of the balance sheet date, market data at the price date. Ratios are not converted. "
        "Each company is at its own last fiscal year; the average ROIC uses the last-5-years window "
        "and each cell says the years it actually used; the normalised FCF and its yields are those "
        "of the last fiscal year."]


def test_only_the_average_roic_is_a_window_row_and_no_label_says_five_years():
    out, _ = table()
    windowed = [row for row in out["rows"] if row.get("window")]
    assert [(row["id"], row["window"]) for row in windowed] == [("roic_avg_last5", "last5")]
    assert not any("5 años" in row["label"] for row in windowed)


def test_the_rendered_yield_cells_say_their_fiscal_year_and_the_window_cell_does_not():
    from valor.report import compare_tables

    out, rows = table()
    assert rows["fcf_normalised_yield_adjusted"][0]["detail"]["fiscal_year"] == 2023
    lines = "\n".join(compare_tables(out).values()).splitlines()  # a tall table comes in parts
    adjusted = next(x for x in lines if x.startswith("| Rentabilidad FCF normalizado sobre VE ajustado |"))
    assert adjusted.count("(ejercicio 2023)") == 2 and "años" not in adjusted
    leases = next(x for x in lines if x.startswith("| Rentabilidad FCF normalizado antes de arrendamientos"))
    assert leases.count("(ejercicio 2023)") == 2
    roic = next(x for x in lines if x.startswith("| ROIC medio |"))
    assert "(" not in roic  # a gap has no years to say


def test_a_company_without_the_figure_shows_a_gap_with_its_reason_and_never_a_twin():
    untagged = [f for f in lines(1) if f.line_item != "net_profit"]  # the consolidated profit is not tagged
    liabilities = facts_of({"total_liabilities": [1000] * 3}, years=YEARS)  # the conservative EV needs them
    out = compare([entry("AAA", "USD", facts=[*lines(1), *liabilities]),
                   entry("BBB", "EUR", price="20", facts=[*untagged, *liabilities])], [], today=TODAY)
    rows = {row["id"]: row["values"] for row in out["rows"]}
    for key in ("fcf_normalised", "fcf_normalised_yield_adjusted",
                "fcf_normalised_yield_adjusted_with_leases",
                "fcf_normalised_yield_conservative"):
        assert rows[key][1]["value"] is None and rows[key][1]["reason"], key
        assert rows[key][0]["value"] is not None, key
    assert "net_profit" in rows["fcf_normalised"][1]["reason"]
    assert not any("total_capex" in row["id"] or "simple" in row["id"] for row in out["rows"])
    assert rows["gross_margin"][1]["value"] == D("0.4")  # what does not depend on it stays


# ---- what the brief's tests leave open -----------------------------------------------------------------

def test_the_rows_are_these_in_this_order():
    out, _ = table()
    assert [row["id"] for row in out["rows"]] == [
        "revenue", "ebit", "net_profit_attrib", "fcf_normalised", "net_debt", "market_cap", "adjusted_ev",
        "roic", "roce", "roic_avg_last5", "gross_margin", "ebit_margin", "net_margin", "revenue_cagr5",
        "net_debt_ebit", "interest_cover", "current_ratio", "cash_conversion", "per", "ev_ebit",
        "price_book", "fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
        "fcf_normalised_yield_conservative"]
    assert [row["kind"] for row in out["rows"]][3] == "amount"


def test_a_negative_normalised_fcf_keeps_its_sign_in_the_amount_and_in_the_yield():
    losses = entry("NEG", "EUR", fx=FxBook({}), facts=facts_of(by_year(
        [1000, 1100, 1200], [100, 110, 120], [-300, -300, -300], [200, 210, 220], [300, 320, 350],
        [50, 60, 70], [500, 520, 540], [400, 420, 440]), years=YEARS))
    out = compare([losses], [], today=TODAY)
    rows = {row["id"]: row["values"][0] for row in out["rows"]}
    assert rows["fcf_normalised"]["value"] == D(-290)  # -300 + 60 - 50
    # the EV is 10 x 100 + 350 - 70 = 1280
    assert abs(rows["fcf_normalised_yield_adjusted"]["value"] - D(-290) / D(1280)) < D("0.000001")
    assert rows["fcf_normalised_yield_adjusted"]["detail"]["fiscal_year"] == 2023


def test_each_yield_says_the_fiscal_year_of_its_own_company_and_the_amount_is_its_own_too():
    from valor.report import compare_tables

    out = two_ends()
    rows = {row["id"]: row["values"] for row in out["rows"]}
    assert [rows["fcf_normalised_yield_adjusted"][i]["detail"]["fiscal_year"] for i in (0, 1)] == [2023, 2022]
    # AAA 90 / 1280; BBB (200 + 60 - 50 = 210 dollars) / (2000 + 900 - 300 = 2600 dollars)
    assert [rows["fcf_normalised_yield_adjusted"][i]["value"].quantize(D("0.0001")) for i in (0, 1)] == [
        D("0.0703"), D("0.0808")]
    lines = "\n".join(compare_tables(out).values()).splitlines()
    adjusted = next(x for x in lines if x.startswith("| Rentabilidad FCF normalizado sobre VE ajustado |"))
    first, second = [c.strip() for c in adjusted.split("|")[2:-1]]
    assert first.startswith("7,0 %") and first.endswith("(ejercicio 2023)")
    assert second.startswith("8,1 %") and second.endswith("(ejercicio 2022)")


def test_the_with_leases_row_reads_the_flow_before_leases_over_the_ev_with_leases():
    paying = [replace(f, value=D(-10)) if f.line_item == "lease_principal_paid" else f for f in lines(1)]
    out = compare([entry("AAA", "USD", facts=paying)], [], today=TODAY)
    rows = {row["id"]: row["values"][0] for row in out["rows"]}
    # with 10 of lease principal: the figure is 150 (in dollars) and the one before leases is 160
    assert rows["fcf_normalised"]["value"] == D(100)  # 150 dollars at 1.5
    assert rows["fcf_normalised_yield_adjusted_with_leases"]["value"] != rows[
        "fcf_normalised_yield_adjusted"]["value"]


KEYS = ("fcf_normalised", "fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
        "fcf_normalised_yield_conservative")


def test_a_gap_of_the_maintenance_capex_is_a_gap_in_the_row_and_never_the_whole_capex_twin():
    no_ppe = [f for f in lines(1) if f.line_item != "ppe_net"]
    out = compare([entry("AAA", "USD", facts=no_ppe)], [], today=TODAY)
    rows = {row["id"]: row["values"][0] for row in out["rows"]}
    for key in KEYS:
        assert rows[key]["value"] is None and "ppe_net" in rows[key]["reason"], key


OWN_CASH = {"id": 4, "amount": "30", "printed": "30", "scale": "units", "pdf_sha256": "ab" * 32,
            "pdf_page": 3, "exceeds_liquid": False}


def test_a_client_funds_company_is_compared_on_its_whole_cash_even_with_an_own_cash_recorded():
    base = entry("AAA", "USD")
    firm = replace(base.company, detail={**base.company.detail, "own_cash": {"2023": OWN_CASH}})
    facts = [*lines(1), *facts_of({"restricted_cash": [20] * 3}, years=YEARS)]
    out = compare([Entry(firm, facts, base.quote, base.fx)], [], today=TODAY)
    market = analyse(firm, facts, base.quote, base.fx, today=TODAY)["market"]
    key = "fcf_normalised_yield_adjusted"
    whole, own = market["yields"][key]["value"], market["own_cash"]["yields"][f"{key}_own_cash"]["value"]
    assert whole != own
    assert next(row for row in out["rows"] if row["id"] == key)["values"][0]["value"] == whole


def test_a_general_company_with_a_recorded_total_debt_is_compared_on_it():
    recorded = entry("AAA", "USD")
    debt = {"id": 1, "measure": "total_debt", "fiscal_year": 2023, "value": "800", "effect": None}
    company = replace(recorded.company, detail={**recorded.company.detail,
                                                "printed_measures": {"2023": {"total_debt": debt}}})
    out = compare([replace(recorded, company=company), entry("BBB", "EUR")], [], today=TODAY)
    rows = {row["id"]: row["values"] for row in out["rows"]}
    assert rows["net_debt"][0]["value"] == D(375)  # (800 recorded - 50) USD / 2, not the 100 of the line
    assert rows["net_debt"][1]["value"] == D(50)
