"""An invented group (M EUR) for the findings of the final review of the sum of the parts: 80 M net shares
at 10, capitalisation 800; debt 500, cash 200, minorities 40; a subsidiary held at 80 % with a market value
of 1,000, equity 200, debt 100, cash 50 and an associate of 150 on its own balance sheet. The price pays 250
for the rest."""

import json
from datetime import date
from decimal import Decimal

import pytest
import test_parts_acceptance as prosegur
from pdf_support import make_pdf
from test_parts_acceptance import CASH, parts_of_prosegur
from test_parts_acceptance import run as acceptance_run
from test_parts_formulas import NONE, grid, part
from test_parts_rounds import written
from test_printed import LEI, page
from test_printed_cli import run

from valor import interrogation, parts, stakes
from valor.chart import load_ifrs, load_us_gaap
from valor.metrics import parts as metrics
from valor.model import Fact, Source, Status
from valor.realestate import GENERAL, Kind
from valor.report import parts_tables
from valor.sec.facts import RawFact
from valor.store import Company, Store

world = prosegur.world  # the fixture of the acceptance test
CLOSE = "at 31 December 2025"
FOUNDED = "The group founded the subsidiary itself"
NONE_LENDS = "The group lends nothing to customers"
PAGES = [
    page("Figures",
         (NONE_LENDS, None), (FOUNDED, None),
         (f"Subsidiary shares in issue {CLOSE}", "100,000,000"),
         (f"Subsidiary share price {CLOSE}", "10.00"),
         ("Owned of the subsidiary in per cent", "80"),
         (f"Associate stake value {CLOSE}", "400"),
         ("Associate carrying amount", "150"),
         (f"Liquid stake value {CLOSE}", "80"),
         ("Liquid stake carrying amount", "80")),
]
GROUP = dict(equity_attrib=600, minorities_bs=40, total_equity=640, cash=200, st_debt=0, lt_debt=500,
             lease_current=0, lease_noncurrent=0, ebit=100, associates_investments=150, total_assets=3000)
SUB = dict(equity_attrib=200, minorities_bs=0, total_equity=200, cash=50, st_debt=0, lt_debt=100,
           lease_current=0, lease_noncurrent=0, ebit=20, goodwill=0, associates_investments=150,
           total_assets=300)


def millions(lines):
    return {name: None if value is None else value * 10**6 for name, value in lines.items()}


def group_grid(**more):
    return grid(**millions(GROUP | more))


def sub_grid(**more):
    return grid("lei:SUB", **millions(SUB | more))


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Grupo", currency="EUR"))
    s.upsert_company(Company("lei:SUB", "Filial", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "group.pdf", PAGES)


def general():
    return Kind(kind=GENERAL, also=None, candidate=None, evidence={}, set_by_hand=None)


def subsidiary(signs=None, **more):
    return parts.Sub("lei:SUB", "EUR", "2025-12-31", "Filial", grid=sub_grid(**more), signs=signs or {})


def add(store, pdf, *, group=None, signs=None, **args):
    if parts.lender_for(store, LEI) is None:
        parts.set_lender(store, company_id=LEI, answer="none", pdf=pdf, page=1, quote=NONE_LENDS,
                         kind=general())
    base = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="the report", grid=group or group_grid(),
                signs=signs or {}, kind=general(), reporting_currency="EUR", page=1, scale="millions")
    return parts.add_group_part(store, **(base | args))


def add_sub(store, pdf, sub=None, **more):
    args = dict(name="Filial", method="market", held="consolidated", sub=sub or subsidiary(),
                issued="100,000,000", price="10.00", share="80", created_by_group=FOUNDED,
                created_by_group_page=1,
                quotes=[f"Subsidiary shares in issue {CLOSE} 100,000,000",
                        f"Subsidiary share price {CLOSE} 10.00", "Owned of the subsidiary in per cent 80"])
    return add(store, pdf, **(args | more))


def add_associate(store, pdf, **more):
    args = dict(name="Asociada", method="market", held="associate", value="400", carrying="150",
                quotes=[f"Associate stake value {CLOSE} 400", "Associate carrying amount 150"])
    return add(store, pdf, **(args | more))


AMPLE = dict(equity_attrib=960, total_equity=1000)  # or minorities of 40 are too large to say anything


def block_of(records, group=None, sub=None, signs=None, sub_signs=None):
    return metrics.compute(group or group_grid(), 2025, records, {"lei:SUB": sub or sub_grid()}, NONE, "EUR",
                           signs=signs or {}, sub_signs={"lei:SUB": sub_signs or {}})


def m(value):
    return value * 10**6


OWN = part("Grupo", m(800), own=True, ident=1)
FILIAL = part("Filial", m(800), held="consolidated", share="0.8", sub="lei:SUB", ident=2,
              created_by_group=FOUNDED)


def test_the_price_pays_250_for_the_rest():
    assert block_of([OWN, FILIAL])["rows"]["paid"]["value"] == m(250)


# ---- 1. what a subsidiary holds is no room for a part -----------------------------------------


def test_the_associate_of_a_subsidiary_is_not_recorded_again(store, pdf):
    add_sub(store, pdf)
    with pytest.raises(parts.PartError) as caught:  # accepted, the rest came out at -150
        add_associate(store, pdf, taken={"lei:SUB": subsidiary()})
    assert caught.value.code == "group_part_too_large", str(caught.value)


def test_the_command_hands_over_the_subsidiaries_already_recorded(tmp_path, pdf):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    detail = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
              "mapping_version": load_ifrs(chart)[1].version}
    for company, name, ticker, lines in ((LEI, "Grupo", "GRP", GROUP), ("lei:SUB", "Filial", "FIL", SUB)):
        s.upsert_company(Company(company, name, ticker=ticker, currency="EUR",
                                 accounting_standard="ifrs-full", detail=detail))
        s.replace_facts(company, Source.ESEF_XBRL, [
            Fact(company, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in millions(lines).items()])
    s.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    common = ["group-part", "GRP", "--fiscal-year", "2025", "--method", "market", "--pdf", str(pdf), "--page",
              "1", "--scale", "millions", "--reason", "the report"]
    assert run(env, "group-part", "GRP", "lender", "none", "--pdf", str(pdf), "--page", "1", "--quote",
               NONE_LENDS)[0] == 0
    code, out = run(env, *common, "--name", "Filial", "--held", "consolidated", "--from", "FIL", "--issued",
                    "100,000,000", "--price", "10.00", "--share", "80", "--created-by-group", FOUNDED,
                    "--created-by-group-page", "1", "--quote",
                    f"Subsidiary shares in issue {CLOSE} 100,000,000",
                    "--quote", f"Subsidiary share price {CLOSE} 10.00", "--quote",
                    "Owned of the subsidiary in per cent 80")
    assert code == 0, out
    code, out = run(env, *common, "--name", "Asociada", "--held", "associate", "--value", "400",
                    "--carrying", "150", "--quote", f"Associate stake value {CLOSE} 400", "--quote",
                    "Associate carrying amount 150")
    assert code != 0 and out["error"] == "group_part_too_large", out


def test_nor_in_the_other_order(store, pdf):
    add_associate(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add_sub(store, pdf, taken={})
    assert caught.value.code == "group_part_too_large", str(caught.value)


def test_an_associate_beyond_that_of_the_subsidiary_is_recorded(store, pdf):
    group = group_grid(associates_investments=300)
    add_sub(store, pdf, group=group)
    add_associate(store, pdf, group=group, taken={"lei:SUB": subsidiary()})


def test_a_subsidiary_kept_at_book_takes_no_room(store, pdf):
    add_sub(store, pdf, method="book", issued=None, price=None,
            quotes=["Owned of the subsidiary in per cent 80"])
    add_associate(store, pdf, taken={"lei:SUB": subsidiary()})


def test_with_no_figure_of_the_subsidiary_the_part_says_it_could_be_its_own(store, pdf):
    silent = subsidiary(associates_investments=None)
    add_sub(store, pdf, sub=silent)
    add_associate(store, pdf, taken={"lei:SUB": silent})
    stake = part("Asociada", m(400), held="associate", carrying=m(150), ident=3)
    block = block_of([OWN, FILIAL, stake], sub=sub_grid(associates_investments=None))
    assert block["maybe_theirs"] == [{"part": "Asociada", "of": ["Filial"]}]
    assert block_of([OWN, FILIAL, stake])["maybe_theirs"] == []


# ---- 2. what stays in the books of the rest ---------------------------------------------------


def test_the_lines_of_a_subsidiary_are_not_left_in_the_books_of_the_rest():
    assert block_of([OWN, FILIAL])["left"] == []  # it named the 150 of the subsidiary
    group = group_grid(associates_investments=210)
    assert block_of([OWN, FILIAL], group=group)["left"] == [{"line": "associates", "amount": str(m(60))}]


def test_a_line_the_subsidiary_gives_no_figure_for_may_include_its_own():
    block = block_of([OWN, FILIAL], sub=sub_grid(associates_investments=None))
    assert block["left"] == [{"line": "associates", "amount": str(m(150)), "of_subs": ["Filial"]}]


# ---- 3. a declared line with no figure --------------------------------------------------------


@pytest.mark.parametrize("line", ["current", "noncurrent", "unknown"])
def test_a_line_with_no_figure_is_not_taken_at_its_word(line):
    """A stake of 80 in deposits of 80: taken off there and as a part, the price paid 980 for 1,060."""
    stake = part("Cartera", m(80), carrying=m(80), ident=3, line=line)
    block = block_of([OWN, stake], group=group_grid(marketable_current=80, **AMPLE))
    paid = block["rows"]["paid"]
    assert paid["value"] is None and "part_liquid_may_hold" in paid["reason"], paid


@pytest.mark.parametrize(("line", "more", "signs"), [
    ("current", dict(other_current_financial_assets=80), {}),
    ("noncurrent", {}, {"ifrs-full:NoncurrentFinancialAssets": str(m(80))})])
def test_a_line_with_its_figure_is(line, more, signs):
    stake = part("Cartera", m(80), carrying=m(80), ident=3, line=line)
    block = block_of([OWN, stake], group=group_grid(marketable_current=80, **AMPLE, **more), signs=signs)
    assert block["rows"]["paid"]["value"] == m(980)


# ---- 4. treasury shares -----------------------------------------------------------------------


def own_record(**amounts):
    return part("Grupo", m(800), own=True, ident=1, amounts={"shares": "80000000", "price": "10"} | amounts)


def test_with_no_treasury_recorded_the_block_says_so():
    assert block_of([own_record(), FILIAL])["no_treasury"] is True
    assert block_of([own_record(treasury="0"), FILIAL])["no_treasury"] is False
    assert block_of([OWN, FILIAL])["no_treasury"] is False  # a printed value, no shares


def test_a_treasury_of_zero_is_recorded_with_its_passage(store, tmp_path):
    pdf = make_pdf(tmp_path / "own.pdf", [page(
        "Shares", (NONE_LENDS, None), (f"Shares issued {CLOSE}", "80,000,000"),
        (f"Treasury shares held {CLOSE}", "0"), (f"Share price {CLOSE}", "10.00"))])
    row = add(store, pdf, own=True, name="Grupo", method="market", shares="80,000,000", treasury="0",
              price="10.00",
              quotes=[f"Shares issued {CLOSE} 80,000,000", f"Treasury shares held {CLOSE} 0",
                      f"Share price {CLOSE} 10.00"])
    assert row.value == Decimal(m(800)) and row.as_entry()["amounts"]["treasury"] == "0"


# ---- 5. a price in another currency -----------------------------------------------------------


def priced(store, tmp_path, *rows, currency=None, price="20.00", quotes=None):
    pdf = make_pdf(tmp_path / "price.pdf", [page(
        "Price", (NONE_LENDS, None), (f"Shares issued {CLOSE}", "80,000,000"), *rows)])
    return add(store, pdf, own=True, name="Grupo", method="market", shares="80,000,000", price=price,
               currency=currency,
               quotes=[f"Shares issued {CLOSE} 80,000,000",
                       *(quotes or [" ".join(x for x in r if x) for r in rows])])


def refused_for_currency(store, tmp_path, *rows, **more):
    with pytest.raises(parts.PartError) as caught:
        priced(store, tmp_path, *rows, **more)
    assert caught.value.code == "group_part_price_currency", str(caught.value)


@pytest.mark.parametrize("label", [
    f"Closing price in USD {CLOSE}", f"Closing price {CLOSE} US$", f"Closing price {CLOSE} $",
    f"Closing price {CLOSE} £", f"Closing price {CLOSE} CHF", f"Closing price (GBP) {CLOSE}"])
def test_a_price_in_another_currency_does_not_pass_as_euros(store, tmp_path, label):
    refused_for_currency(store, tmp_path, (label, "20.00"))


def test_a_mark_after_the_price_is_read(store, tmp_path):
    refused_for_currency(store, tmp_path, (f"Closing price {CLOSE}", "20.00 USD"))


def test_euros_elsewhere_on_the_page_do_not_save_a_price_in_dollars(store, tmp_path):
    refused_for_currency(store, tmp_path, ("Dividend paid in EUR per share", "1.00"),
                         (f"Closing price {CLOSE} US$", "20.00"),
                         quotes=[f"Closing price {CLOSE} US$ 20.00"])


def test_nor_euros_in_the_quotation_of_the_price_itself(store, tmp_path):
    refused_for_currency(store, tmp_path, (f"Figures in EUR, closing price {CLOSE} US$", "20.00"))


def test_a_header_quoted_apart_says_the_currency_too(store, tmp_path):
    header = f"Figures in USD {CLOSE}"
    refused_for_currency(store, tmp_path, (header, None), ("Closing price of the share", "20.00"),
                         quotes=[header, "Closing price of the share 20.00"])


@pytest.mark.parametrize(("label", "figure", "currency"), [
    (f"Closing price in USD {CLOSE}", "20.00", "USD"), (f"Closing price {CLOSE} US$", "20.00", "USD"),
    (f"Closing price {CLOSE} $", "20.00", "HKD"), (f"Closing price {CLOSE} £", "20.00", "GBP"),
    (f"Closing price {CLOSE} CHF", "20.00", "CHF"), (f"Closing price {CLOSE} €", "20.00", None),
    (f"Closing price {CLOSE} EUR", "20.00 (USD 23.40)", None),
    (f"Closing price {CLOSE} €", "20.00 (USD 23.40)", None),
    (f"Closing price {CLOSE} in millions of euros", "20.00", None),
    (f"Closing price {CLOSE} US dollars", "20.00", "USD"), (f"Closing price {CLOSE}", "20.00 euros", None),
    (f"Closing price {CLOSE} in Hong Kong dollars", "20.00", "HKD")])
def test_a_price_in_the_currency_of_the_record_is_taken(store, tmp_path, label, figure, currency):
    priced(store, tmp_path, (label, figure), currency=currency)


# ---- 6. a figure that a removal took from the table -------------------------------------------


def gone(run, ref, folder, **asked):
    return interrogation._evidence_problem({"kind": "valor", "ref": ref}, run, folder, {}, **asked)


def test_the_figures_a_fallen_debt_took_still_back_an_answer(capsys, world):
    """The debt of the subsidiary falls and is removed: the price of the rest and its times go with it."""
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    before, _ = written(capsys, root)
    assert before["parts_shown"] == ["book_rest", "paid_rest", "times"]
    acceptance_run(capsys, root, "printed-measure", CASH, "remove", "2")
    made, _ = written(capsys, root)
    assert made["parts_shown"] == before["parts_shown"]
    for ref in ("parts.times", "parts.paid_rest"):
        assert gone(made, ref, root, asked_measures=frozenset({1, 2})) is None, ref
        assert gone(made, ref, root)  # the panel was not asked about that debt
    assert gone(made, "parts.discount", root, asked_measures=frozenset({1, 2}))  # never in a table
    again, _ = written(capsys, root)  # the run before this one had the figure with no value
    assert again["parts_shown"] == before["parts_shown"]


def test_a_run_that_does_not_say_what_it_printed_is_read_by_its_figures(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    before, _ = written(capsys, root)
    path = root / "analysis" / "run.json"
    path.write_text(json.dumps({k: v for k, v in before.items() if k != "parts_shown"}), encoding="utf-8")
    acceptance_run(capsys, root, "printed-measure", CASH, "remove", "2")
    assert written(capsys, root)[0]["parts_shown"] == before["parts_shown"]


@pytest.mark.parametrize("shown", [["book_rest", "paid_rest", "times"], ["discount", "paid_rest", "sum"]])
def test_only_what_a_table_printed_is_excused(tmp_path, shown):
    run = {"references": {}, "judgements": {}, "parts_shown": shown,
           "removed_group_parts": [{"id": 1}], "removed_measures": [{"id": 2, "measure": "total_leases"}]}
    for name in ("times", "discount", "paid_rest"):
        for asked in (dict(asked_parts=frozenset({1})), dict(asked_measures=frozenset({2}))):
            assert (gone(run, f"parts.{name}", tmp_path, **asked) is None) is (name in shown), (name, asked)


# ---- 7. goodwill the subsidiary had before it was bought --------------------------------------


def bought(share="0.8", goodwill=50, group_goodwill=120):
    filial = part("Filial", m(800), held="consolidated", share=share, sub="lei:SUB", ident=2,
                  amounts={"group_goodwill": m(group_goodwill)})
    return block_of([OWN, filial], sub=sub_grid(goodwill=goodwill))


def test_the_assumption_on_the_goodwill_of_a_subsidiary_is_said():
    block = bought(goodwill=100)  # 20 % of 100 is 20, over 1 % of the sum
    assert block["rows"]["sum"]["value"] == m(600 + 800 - (160 + 120 - 100))
    (said,) = block["own_goodwill"]
    assert said["of"] == "Filial" and Decimal(said["amount"]) == m(20)


@pytest.mark.parametrize("case", [dict(share="1", goodwill=100), dict(goodwill=0), dict(goodwill=50)])
def test_it_is_not_said_where_it_changes_little(case):
    assert bought(**case)["own_goodwill"] == []  # 20 % of 50 is 10, under 1 % of a sum of 1,170


def test_nor_of_a_subsidiary_the_group_created():
    assert block_of([OWN, FILIAL], sub=sub_grid(goodwill=100))["own_goodwill"] == []


# ---- re-review: a loan inside the group is no reason to refuse a part ---------------------------

LOAN = {"ifrs-full:NoncurrentFinancialAssets": "80000"}  # the subsidiary lends to its parent
OWN_STAKE = {"ifrs-full:NoncurrentFinancialAssets": "80000"}  # the parent's: the loan goes consolidating
ITS_STAKE = [("Own stake value at the year end of 31 December 2025", "90,000"),
             ("Own stake carrying amount", "80,000")]


def lending_sub():
    return subsidiary(signs=LOAN, associates_investments=None)


def add_own_stake(store, tmp_path, held="financial", line="noncurrent", **more):
    pdf = make_pdf(tmp_path / "stake.pdf", [page("Stake", (NONE_LENDS, None), *ITS_STAKE)])
    return add(store, pdf, name="Participada", held=held, line=line, method="market", value="90,000",
               carrying="80,000", scale="units", signs=OWN_STAKE,
               group=group_grid(investment_property=None, associates_investments=None),
               quotes=[" ".join(row) for row in ITS_STAKE], **more)


def test_a_loan_of_the_subsidiary_to_its_parent_does_not_refuse_a_stake(store, pdf, tmp_path):
    add_sub(store, pdf, sub=lending_sub())
    add_own_stake(store, tmp_path, taken={"lei:SUB": lending_sub()})  # refused: group_part_too_large


def test_nor_in_the_other_order_of_recording(store, pdf, tmp_path):
    add_own_stake(store, tmp_path)
    add_sub(store, pdf, sub=lending_sub(), signs=OWN_STAKE,
            group=group_grid(investment_property=None, associates_investments=None))


def test_what_does_not_fit_in_the_group_line_alone_is_still_refused(store, tmp_path):
    with pytest.raises(parts.PartError) as caught:
        pdf = make_pdf(tmp_path / "stake.pdf", [page("Stake", (NONE_LENDS, None), *ITS_STAKE)])
        add(store, pdf, name="Participada", held="financial", line="noncurrent", method="market",
            value="90,000", carrying="80,000", scale="units",
            signs={"ifrs-full:NoncurrentFinancialAssets": "70000"},
            quotes=[" ".join(row) for row in ITS_STAKE])
    assert caught.value.code == "group_part_too_large"


def test_a_part_that_only_fits_with_the_subsidiary_counted_gets_a_closing_line():
    stake = part("Participada", 90000, held="financial", carrying=80000, ident=3, line="noncurrent")
    block = block_of([OWN, FILIAL, stake], signs=OWN_STAKE, sub_signs=LOAN)
    assert block["crowded"] == [{"part": "Participada", "of": ["Filial"]}]
    silent = block_of([OWN, FILIAL, stake], signs={"ifrs-full:NoncurrentFinancialAssets": "300000"},
                      sub_signs=LOAN)
    assert silent["crowded"] == []


@pytest.mark.parametrize(("label", "figure", "price"), [
    (f"Closing price {CLOSE}", "23.50 USD 20.00 EUR", "23.50"),
    (f"Closing price {CLOSE}", "(USD) 23.50 (EUR) 20.00", "23.50"),
    (f"Closing price {CLOSE} in US dollars", "23.50", "23.50"),
    (f"Closing price {CLOSE} en dólares", "23.50", "23.50"),
    (f"Closing price {CLOSE} in pounds sterling", "23.50", "23.50"),
    (f"Closing price in EUR, not USD, {CLOSE}", "20.00", "20.00"),
    (f"Closing price in EUR {CLOSE} per share", "20.00 (USD 23.40)", "20.00")])
def test_several_currencies_or_one_in_words_do_not_pass_as_euros(store, tmp_path, label, figure, price):
    refused_for_currency(store, tmp_path, (label, figure), price=price)


@pytest.mark.parametrize("figure", ["23.50 USD 20.00 EUR", "(USD) 23.50 (EUR) 20.00"])
def test_of_two_columns_the_one_of_the_record_is_taken(store, tmp_path, figure):
    priced(store, tmp_path, (f"Closing price {CLOSE}", figure))


def valued_at(store, tmp_path, label, figure, value, **more):
    rows = [(label, figure), ("Stake carrying amount in EUR", "150")]
    pdf = make_pdf(tmp_path / "value.pdf", [page("Value", (NONE_LENDS, None), *rows)])
    return add(store, pdf, name="Participada", held="associate", method="market", value=value, carrying="150",
               quotes=[" ".join(row) for row in rows], **more)


@pytest.mark.parametrize(("label", "figure", "value"), [
    (f"Stake value {CLOSE}", "$300,000", "300,000"), (f"Stake value {CLOSE} in US dollars", "400", "400"),
    (f"Stake value {CLOSE}", "400 millones de dólares", "400")])
def test_a_value_in_another_currency_is_refused_as_a_price_is(store, tmp_path, label, figure, value):
    with pytest.raises(parts.PartError) as caught:
        valued_at(store, tmp_path, label, figure, value)
    assert caught.value.code == "group_part_price_currency", str(caught.value)
    assert "--value" in str(caught.value)


def test_a_value_with_its_currency_is_taken(store, tmp_path):
    valued_at(store, tmp_path, f"Stake value {CLOSE}", "$300,000", "300,000", currency="USD")


# ---- re-review: what a goodwill of before would change, by the arithmetic ----------------------


def of_before():
    """A subsidiary at 80 % bought for 120: 30 of net assets and 90 of goodwill it already had, its minorities
    at their share of the net assets (6). The group carries 96 above them; its other minorities are 18."""
    group = group_grid(equity_attrib=102, minorities_bs=24, total_equity=126, cash=0, lt_debt=0,
                       associates_investments=0)
    sub = sub_grid(equity_attrib=120, total_equity=120, goodwill=90, cash=0, lt_debt=0,
                   associates_investments=0, total_assets=120)
    value = part("Filial", m(114), held="consolidated", share="0.8", sub="lei:SUB", ident=2,
                 amounts={"group_goodwill": m(96)})
    return block_of([part("Grupo", m(96), own=True, ident=1), value], group=group, sub=sub)


def test_the_goodwill_line_says_what_the_arithmetic_changes():
    block = of_before()
    [entry] = block["own_goodwill"]
    paid = Decimal(block["rows"]["paid"]["value"])
    assert Decimal(entry["amount"]) == m(18)
    # by hand, with the 90 where they belong: the part is in the books at the 120 paid (the table says 102)
    # and the others' 18 of them are minorities outside: the book value of the rest is 0 both ways, and the
    # price pays 0 for it, where the table says -18
    assert Decimal(block["rows"]["book_rest"]["value"]) == 0 == (102 + 18) - 120
    assert paid == -m(18) and paid + Decimal(entry["amount"]) == 0
    line = next(line for line in table_of_block(block).split("\n") if "fondo de comercio" in line)
    assert "su valor en libros y lo que el precio paga por el resto serían mayores, en hasta 18,0." in line
    assert "menor" not in line


def table_of_block(block):
    return parts_tables({"company": "Grupo", "fiscal_years": [2025], "parts": block})["sum_of_parts"]


# ---- re-review: a declared zero is not an absent line -----------------------------------------

PROPERTY_TAG, TOTAL_TAG = "ifrs-full:InvestmentProperty", "ifrs-full:NoncurrentFinancialAssets"
FAIR_VALUE_TAG = stakes.OCI_EQUITY


def engine_signs(**values):
    """What the engine keeps of the balance sheet of a report that tags these figures."""
    tags = {"property_": PROPERTY_TAG, "total": TOTAL_TAG, "fair": FAIR_VALUE_TAG}
    facts = [RawFact(tags[name], "EUR", None, date(2025, 12, 31), Decimal(value), "a", "AFR",
                     date(2026, 3, 1), None, None) for name, value in values.items()]
    return stakes.balance_signs(facts, "EUR", [date(2025, 12, 31)]).get("2025", {})


@pytest.mark.parametrize(("held", "name"), [("property", "property_"), ("financial", "total")])
def test_a_subsidiary_that_declares_none_is_not_said_not_to_say(held, name):
    line = {"property": "investment_property", "financial": "noncurrent"}[held]
    stake = part("Participada", m(90), held=held, carrying=m(80), ident=3, line=line)
    sub = sub_grid(associates_investments=0)
    declared = block_of([OWN, FILIAL, stake], sub=sub, sub_signs=engine_signs(**{name: 0}))
    assert declared["maybe_theirs"] == [] and declared["crowded"] == []
    absent = block_of([OWN, FILIAL, stake], sub=sub, sub_signs=engine_signs())
    assert absent["maybe_theirs"] == [{"part": "Participada", "of": ["Filial"]}]


def test_the_zero_of_one_tag_of_several_says_nothing_of_the_line():
    assert engine_signs(fair=0) == {}
    assert engine_signs(total=0, property_=0) == {TOTAL_TAG: "0", PROPERTY_TAG: "0"}


# ---- re-review: many names in one closing line -------------------------------------------------


@pytest.mark.parametrize(("count", "said"), [
    (1, "P1"), (3, "P1, P2 y P3"), (4, "P1, P2, P3 y 1 más"), (11, "P1, P2, P3 y 8 más")])
def test_from_the_fourth_name_on_a_closing_line_counts_them(count, said):
    names = [f"P{i}" for i in range(1, count + 1)]
    block = block_of([OWN, FILIAL]) | {"unchecked": names, "maybe_theirs": [
        {"part": name, "of": ["Filial"]} for name in names]}
    lines = table_of_block(block).split("\n")
    assert any(line.startswith(f"- En {said} no hay un número de acciones") for line in lines)
    assert any(line.startswith(f"- {said} {'puede' if count == 1 else 'pueden'} ser de Filial")
               for line in lines)


def test_the_subsidiaries_are_not_listed_twice_in_one_line():
    block = block_of([OWN, FILIAL]) | {"maybe_theirs": [{"part": "Uno", "of": ["A", "B", "C", "D", "E"]}]}
    [line] = [line for line in table_of_block(block).split("\n") if line.startswith("- Uno puede ser")]
    assert line == ("- Uno puede ser de A, B, C y 2 más y estar ya en su valor: las cuentas de esas filiales "
                    "no dicen cuánto tienen en esa línea del balance.")


# ---- re-review: a zero of the subsidiary, a sale's tax, and a loan inside the group ------------


def net_debt_said(group=None, sub=None):
    block = block_of([OWN, FILIAL], group=group, sub=sub)
    return block, [line for line in table_of_block(block).split("\n") if "no etiquetan" in line]


def test_a_zero_of_the_subsidiary_says_the_net_debt_could_be_different():
    deposits = dict(liquid_investments=None)
    block, [said] = net_debt_said(sub=sub_grid(**deposits))
    assert said.endswith("la deuda neta podría ser distinta"), said
    # with 100 of deposits of its own, the net debt left outside it is higher, not lower
    with_them, _ = net_debt_said(sub=sub_grid(liquid_investments=m(100) // 10**6))
    assert Decimal(with_them["rows"]["debt_minorities"]["value"]) > Decimal(
        block["rows"]["debt_minorities"]["value"])


def test_a_zero_of_the_group_alone_says_the_net_debt_could_be_lower():
    tagged = dict(liquid_investments=0, marketable_current=0)
    _, [said] = net_debt_said(group=group_grid(liquid_investments=None, marketable_current=0),
                              sub=sub_grid(**tagged))
    assert said.endswith("la deuda neta podría ser menor"), said


def test_the_tax_of_a_sale_is_not_said_to_be_sure():
    table = table_of_block(block_of([OWN, FILIAL]))
    assert "al vender podría haber que pagar impuestos" in table
    assert "habría que pagar" not in table


@pytest.mark.parametrize(("held", "line", "tag"), [
    ("financial", "noncurrent", TOTAL_TAG), ("property", "investment_property", PROPERTY_TAG)])
def test_what_stays_in_the_books_is_named_beside_a_loan_inside_the_group(held, line, tag):
    stake = part("Participada", m(90), held=held, carrying=m(80), ident=3, line=line)
    block = block_of([OWN, FILIAL, stake], signs={tag: str(m(160))}, sub_signs={tag: str(m(80))})
    [left] = [entry for entry in block["left"] if entry["line"] == held]
    assert left["amount"] == str(m(80)) and left["of_subs"] == ["Filial"]
