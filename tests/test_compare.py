from datetime import date, timedelta
from decimal import Decimal

from metric_support import facts_of

from valor.compare import AMOUNTS, RATIOS, Entry, compare
from valor.fx import FxBook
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
    """Constant revenue, so no growth capex: maintenance capex is the capex itself (50)."""
    flat = lambda value: [value] * 3  # noqa: E731
    return facts_of({
        "revenue": flat(1500 * scale), "gross_profit": flat(600 * scale),
        "ebit": flat(300 * scale), "net_profit_attrib": flat(150 * scale),
        "cfo": flat(200 * scale), "capex_ppe": flat(-50 * scale), "ppe_net": flat(500 * scale),
        "dep_ppe": flat(60 * scale), "cash": flat(50 * scale), "st_debt": flat(0),
        "lt_debt": flat(100 * scale), "equity_attrib": flat(900 * scale)}, years=YEARS)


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
    usd = {k: rows[k][0] for k in ("revenue", "ebit", "net_profit_attrib", "fcf")}
    assert [usd[k]["value"] for k in usd] == [D(1000), D(200), D(100), D(100)]  # USD / 1.5
    assert usd["revenue"]["mark"] == "Q"
    assert usd["revenue"]["notes"] == ["fx:USD:average 2023-01-01..2023-12-31"]
    assert usd["fcf"]["mark"] == "QE"  # an estimate, converted: the letters stay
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
    assert first["lines_with_value"] == 12 and first["currency"] == "USD"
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


def test_a_peer_with_an_unconfirmed_price_has_no_market_amounts_but_keeps_the_rest():
    bare = entry("BBB", "EUR", price="20")
    quote = QuoteRow("bbb", "2024-01-15T10:00:00", "alphavantage", None, "EUR", "2023-12-20",
                     None, {"reason": "price_mismatch:alphavantage=1,manual=2"})
    out = compare([entry("AAA", "USD"), Entry(bare.company, bare.facts, quote, bare.fx)], [],
                  today=TODAY)
    rows = {row["id"]: row["values"][1] for row in out["rows"]}
    assert rows["market_cap"]["value"] is None and rows["market_cap"]["reason"]
    assert rows["adjusted_ev"]["value"] is None
    assert rows["revenue"]["value"] == D(1500)
