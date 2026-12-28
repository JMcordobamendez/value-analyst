"""The formulas of the sum of the parts (spec, C), with the figures of Prosegur 2025 (thousands of euros)."""

from datetime import date
from decimal import Decimal

import pytest

from valor import stakes
from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics import parts
from valor.model import Fact, Source, Status
from valor.realestate import Kind
from valor.reasons import RAW_CODE, cell_sentence, explain
from valor.sec.facts import RawFact
from valor.stakes import OCI_EQUITY

NONE = FxBook({})
USD = FxBook({"USD": [(date(2025, 12, 31), Decimal("1.25"))]})


def grid(company="lei:G", printed=None, source=Source.ESEF_XBRL, status=Status.OFFICIAL, kind=None,
         unread=(), **lines):
    """``unread``: lines of a year read from a PDF that printed a row nobody read."""
    facts = [Fact(company, line, 2025, "2025-12-31", source, status, value=Decimal(v))
             for line, v in lines.items() if v is not None]
    facts += [Fact(company, line, 2025, "2025-12-31", Source.PDF, Status.MISSING, reason="not_read_in_pdf")
              for line in unread]
    return Grid(facts, printed=None if printed is None else {2025: printed}, kind=kind)


def printed_grid(recorded, **lines):
    return grid(printed=recorded, **lines)


def part(name, value=None, *, method="market", held="financial", carrying=None, share=None, sub=None,
         own=False, ident=1, currency="EUR", **more):
    amounts = {k: str(v) for k, v in (("carrying", carrying), ("share", share)) if v is not None}
    amounts |= {k: str(v) for k, v in more.pop("amounts", {}).items()}
    # where the balance sheet has it, asked of these two ways of holding only
    line = more.pop("line", None if own else {"financial": "noncurrent",
                                               "property": "investment_property"}.get(held))
    return {"id": ident, "fiscal_year": 2025, "name": name, "own": own, "method": method, "line": line,
            "held": None if own else held, "value": None if value is None else str(value),
            "currency": currency, "amounts": amounts, "from_company": sub, "created_by_group": None,
            "adjusted_name": None, "other_class": None, **more}


OWNER = dict(equity_attrib=720544, minorities_bs=81555, total_equity=802099, cash=1180348, st_debt=1217789,
             lt_debt=1429023, lease_current=47504, lease_noncurrent=88548, ebit=326722)
CASH = dict(equity_attrib=175806, minorities_bs=44298, total_equity=220104, cash=1019741, st_debt=1098651,
            lt_debt=705701, lease_current=34371, lease_noncurrent=64603, ebit=216236, goodwill=467840,
            associates_investments=0)
# the subsidiary says that it holds nothing in the lines a part may come from: what the engine keeps of it
NOTHING_THERE = {"lei:CASH": stakes.balance_signs(
    [RawFact(concept, "EUR", None, date(2025, 12, 31), Decimal(0), "a", "AFR", date(2026, 3, 1), None, None)
     for concept in stakes.WHOLE_LINES], "EUR", [date(2025, 12, 31)]).get("2025", {})}
PROSEGUR = [
    part("Prosegur", 1385102, own=True, ident=1),
    part("Prosegur Cash", 761961, held="consolidated", share="0.8145", sub="lei:CASH", ident=2,
         created_by_group="The group floated it"),
    part("Telefonica", 172812, carrying=172812, ident=3),
    part("Buenos Aires", 67759, method="appraised", held="property", carrying=49368, ident=4)]


def prosegur(entries=PROSEGUR, owner=OWNER, cash=CASH):
    return parts.compute(grid(**owner), 2025, entries, {"lei:CASH": grid("lei:CASH", **cash)}, NONE, "EUR")


def row(block, name):
    return block["rows"][name]["value"]


def why(block, name):
    assert block["rows"][name]["value"] is None, block["rows"][name]
    return block["rows"][name]["reason"]


def millions(value):
    return str((value / 1000).quantize(Decimal("0.1")))


# ---- Prosegur 2025 ----------------------------------------------------------------------------


def test_prosegur_2025():
    block = prosegur()
    assert round(row(block, "parts_value")) == 1002532
    assert round(row(block, "parts_book")) == 365374
    assert round(row(block, "sum")) == 1357702
    assert round(row(block, "debt_minorities")) == 723576
    assert round(row(block, "paid")) == 1106146
    assert round(row(block, "book_rest")) == 1078746
    assert row(block, "profit") == 110486
    assert round(row(block, "times"), 1) == Decimal("10.0")
    assert row(block, "discount") is None and not block["shows_discount"]
    assert [p["name"] for p in block["parts"]] == ["Prosegur Cash", "Telefonica", "Buenos Aires"]


def test_prosegur_2025_as_the_spec_prints_it_end_to_end():
    """Acceptance 1, in millions: from the lines of the two reports and the records, nothing else."""
    own = part("Prosegur", (545026866 - 12295374) * Decimal("2.60") / 1000, own=True, ident=1,
               amounts={"adjusted": 356700}, adjusted_name="EBITA ajustado")
    cash = part("Prosegur Cash", 1484913487 * Decimal("0.63") * Decimal("0.8145") / 1000,
                held="consolidated", share="0.8145", sub="lei:CASH", ident=2,
                created_by_group="The group floated it", amounts={"adjusted": 238200},
                adjusted_name="EBITA ajustado")
    block = prosegur([own, cash, *PROSEGUR[2:]])
    printed = {name: millions(row(block, name)) for name in
               ("parts_value", "parts_book", "cap", "debt_minorities", "paid", "book_rest", "profit", "sum")}
    assert printed == {"parts_value": "1002.5", "parts_book": "365.4", "cap": "1385.1",
                       "debt_minorities": "723.6", "paid": "1106.1", "book_rest": "1078.7",
                       "profit": "110.5", "sum": "1357.7"}
    assert [(millions(p["book"]["value"]), millions(p["value"]["value"])) for p in block["parts"]] == [
        ("143.2", "762.0"), ("172.8", "172.8"), ("49.4", "67.8")]
    assert str(row(block, "times").quantize(Decimal("0.1"))) == "10.0"
    assert millions(block["adjusted"]["value"]["value"]) == "118.5"
    assert block["adjusted"]["value"]["mark"] == "P½J"
    assert block["adjusted"]["name"] == "EBITA ajustado"
    # the rest is 79 % of the sum: no discount, and said why
    assert round(row(block, "book_rest") / row(block, "sum") * 100) == 79
    assert why(block, "discount") == "part_rest_not_small" and not block["shows_discount"]
    assert block["date"] == "2025-12-31" and block["currency"] == "EUR" and block["fiscal_year"] == 2025
    assert not block["equity_from_total"]


def test_the_parts_of_the_block_are_as_the_records_say():
    block = prosegur([PROSEGUR[0], PROSEGUR[1],
                      part("Telefonica", 172812, carrying=172812, ident=3, other_class="Ordinary shares",
                           amounts={"price": "3.488"})])
    first, second = block["parts"]
    assert first["id"] == 2 and first["method"] == "market" and first["held"] == "consolidated"
    assert first["share"] == "0.8145" and first["price"] is None and not first["other_class"]
    assert second["price"] == "3.488" and second["price_currency"] == "EUR" and second["other_class"]


def test_the_second_and_the_third_differ_by_cap_less_sum():
    block = prosegur()
    assert row(block, "paid") - row(block, "book_rest") == row(block, "cap") - row(block, "sum")


# ---- two subsidiaries and another currency ----------------------------------------------------

GROUP = dict(equity_attrib=1000, minorities_bs=30, total_equity=1030, cash=100, st_debt=150, lt_debt=250,
             lease_current=10, lease_noncurrent=40, ebit=80)
SUB = dict(equity_attrib=100, minorities_bs=5, total_equity=105, cash=20, st_debt=30, lt_debt=50,
           lease_current=2, lease_noncurrent=8, ebit=20, goodwill=10)
SECOND = dict(equity_attrib=40, minorities_bs=0, total_equity=40, cash=5, st_debt=0, lt_debt=15,
              lease_current=0, lease_noncurrent=0, ebit=6, goodwill=0)


def entries(*, own=1150, usd=1500, carrying=1175):
    """A group with a subsidiary (80 %, 40 of goodwill in the group) and a stake in dollars; with the figures
    above the book value of the rest is 0 and the sum 1115."""
    return [*([] if own is None else [part("Group", own, own=True, ident=1)]),
            part("Sub", 200, held="consolidated", share="0.8", sub="lei:S", ident=2,
                 amounts={"group_goodwill": 40}),
            part("Stake", usd, carrying=carrying, currency="USD", ident=3)]


def world(*, group=None, sub=None, records=None, fx=USD, group_printed=None, sub_printed=None):
    """The block of the group above; a line given as None is not tagged."""
    owner = GROUP | (group or {})
    inside = SUB | (sub or {})
    return parts.compute(grid(printed=group_printed, **owner), 2025,
                         entries() if records is None else records,
                         {"lei:S": grid("lei:S", printed=sub_printed, **inside)}, fx, "EUR")


def test_the_block_with_every_figure():
    block = world()
    assert row(block, "parts_value") == 1400 and row(block, "parts_book") == 1285
    assert row(block, "debt_minorities") == 285 and row(block, "sum") == 1115
    assert row(block, "paid") == 35 and row(block, "book_rest") == 0 and row(block, "profit") == 60
    assert row(block, "times") == Decimal(35) / 60 and row(block, "discount") == Decimal(1150) / 1115 - 1
    assert block["shows_discount"] and not block["equity_from_total"]


@pytest.mark.parametrize("second", [False, True])
def test_the_identity_holds_with_two_subsidiaries_and_another_currency(second):
    records = entries(own=900)
    if second:
        records.append(part("Second", 70, held="consolidated", share="0.6", sub="lei:T", ident=4,
                            created_by_group="The group created it"))
    subs = {"lei:S": grid("lei:S", **SUB), "lei:T": grid("lei:T", **SECOND)}
    block = parts.compute(grid(**GROUP), 2025, records, subs, USD, "EUR")
    assert row(block, "paid") - row(block, "book_rest") == row(block, "cap") - row(block, "sum")
    if second:
        # D: 280 less the 10 of the second; M: 5 less the 40 % of its 40; EBIT: 60 less 6
        assert row(block, "debt_minorities") == 270 - 11 and row(block, "profit") == 54
        assert row(block, "parts_book") == 1285 + Decimal("24") and row(block, "parts_value") == 1470
        assert row(block, "sum") == 1000 + 1470 - 1309


def test_a_whole_subsidiary_leaves_no_minority_of_its_own():
    records = [part("Sub", 200, held="consolidated", share="1", sub="lei:S",
                    created_by_group="The group created it")]
    block = world(records=records, group={"minorities_bs": 30}, sub={"minorities_bs": 5})
    assert block["parts"][0]["book"]["value"] == 100
    assert row(block, "debt_minorities") == 280 + 25


# ---- goodwill ---------------------------------------------------------------------------------


def test_a_subsidiary_bought_dearer_than_its_books_does_not_move_the_sum():
    owner = dict(equity_attrib=500, minorities_bs=0, total_equity=500, cash=0, st_debt=0, lt_debt=0,
                 lease_current=0, lease_noncurrent=0, ebit=50)
    sub = dict(equity_attrib=100, minorities_bs=0, total_equity=100, cash=0, st_debt=0, lt_debt=0,
               lease_current=0, lease_noncurrent=0, ebit=10, goodwill=0)
    bought = part("Sub", 150, held="consolidated", share="1", sub="lei:S", amounts={"group_goodwill": 50})
    block = parts.compute(grid(**owner), 2025, [bought], {"lei:S": grid("lei:S", **sub)}, NONE, "EUR")
    assert block["parts"][0]["book"]["value"] == 150 and row(block, "sum") == 500
    bare = part("Sub", 150, held="consolidated", share="1", sub="lei:S")
    block = parts.compute(grid(**owner), 2025, [bare], {"lei:S": grid("lei:S", **sub)}, NONE, "EUR")
    assert block["rows"]["sum"]["value"] is None
    assert "part_goodwill_not_known" in block["rows"]["sum"]["reason"]


def test_the_goodwill_the_subsidiary_has_already_is_not_added_again():
    # the group's 468.2 on top of an equity that holds 467.84 already: only the difference is new
    cash_part = part("Prosegur Cash", 761961, held="consolidated", share="0.8145", sub="lei:CASH", ident=2,
                     amounts={"group_goodwill": 468200})
    block = prosegur([cash_part])
    assert round(block["parts"][0]["book"]["value"]) == 143554
    cash = dict(CASH)
    del cash["goodwill"]
    book = prosegur([cash_part], cash=cash)["parts"][0]["book"]
    assert book["value"] is None and "part_goodwill_not_known" in book["reason"]


# ---- the rest: discount -----------------------------------------------------------------------


def small(rest, **lines):
    """Parts of 100 (value and books), a debt of 50 and a book value of the rest of ``rest``."""
    owner = dict(equity_attrib=50 + rest, minorities_bs=0, total_equity=50 + rest, cash=0, st_debt=0,
                 lt_debt=50, lease_current=0, lease_noncurrent=0, ebit=1) | lines
    return [grid(**{k: v for k, v in owner.items() if v is not None}), 2025,
            [part("Own", 40, own=True), part("P", 100, carrying=100, ident=2)], {}, NONE, "EUR"]


def test_the_limit_of_the_discount_is_of_the_sum_not_of_the_parts():
    block = parts.compute(*small(4))  # 4 of a sum of 54: 7.4 %
    assert row(block, "sum") == 54 and row(block, "discount") is None
    block = parts.compute(*small(0))
    assert row(block, "discount") == Decimal(40) / 50 - 1 and block["shows_discount"]


def limit(rest):
    """Parts of 100 with no debt: the sum is 100 + ``rest`` less nothing, and ``rest`` is the book rest."""
    owner = dict(equity_attrib=rest, minorities_bs=0, total_equity=rest, cash=0, st_debt=0, lt_debt=0,
                 lease_current=0, lease_noncurrent=0, ebit=1)
    records = [part("Own", 40, own=True), part("P", 100 - rest, carrying=0, ident=2)]
    return parts.compute(grid(**owner), 2025, records, {}, NONE, "EUR")


@pytest.mark.parametrize(("rest", "printed"), [("5", True), ("5.01", False), ("-5", True), ("-5.01", False)])
def test_five_per_cent_of_the_sum_is_still_small(rest, printed):
    block = limit(Decimal(rest))
    assert row(block, "sum") == 100 and row(block, "book_rest") == Decimal(rest)
    assert block["shows_discount"] is printed
    if printed:
        assert row(block, "discount") == Decimal("-0.6")  # a discount is negative
    else:
        assert why(block, "discount") == "part_rest_not_small"


def industrivarden():
    owner = dict(equity_attrib=191018, minorities_bs=0, total_equity=191018, cash=1343, st_debt=5000,
                 lt_debt=2284, ebit=1)
    records = [part("Industrivärden", 179325, own=True), part("Listed", 197473, carrying=197473, ident=2)]
    return owner, records


def test_a_negative_rest_that_is_small_prints_the_discount():
    owner, records = industrivarden()
    block = parts.compute(grid(lease_current=0, lease_noncurrent=0, **owner), 2025, records, {}, NONE, "EUR")
    assert row(block, "book_rest") == -514 and row(block, "sum") == 191018
    assert str(row(block, "discount").quantize(Decimal("0.001"))) == "-0.061" and block["shows_discount"]


def test_a_discount_depends_on_the_liquid_lines():
    """Acceptance 4, Porsche SE: without its deposits and securities the rest is too large."""
    owner = dict(equity_attrib=37817, minorities_bs=0, total_equity=37817, cash=1038, st_debt=0, lt_debt=7033,
                 lease_current=1, lease_noncurrent=0, ebit=1, liquid_investments=599, marketable_current=298)
    records = [part("Porsche SE", "12225.5", own=True), part("Volkswagen", 16825, carrying=36633, ident=2),
               part("Porsche AG", 5585, method="stated", carrying=5634, ident=3)]
    block = parts.compute(grid(**owner), 2025, records, {}, NONE, "EUR")
    assert row(block, "sum") == 17960 and row(block, "book_rest") == 649
    assert str(row(block, "discount").quantize(Decimal("0.001"))) == "-0.319"
    for line in ("liquid_investments", "marketable_current"):
        del owner[line]
    block = parts.compute(grid(**owner), 2025, records, {}, NONE, "EUR")
    assert row(block, "book_rest") == 1546 and why(block, "discount") == "part_rest_not_small"


def test_a_sum_of_zero_or_less_has_no_discount():
    owner = dict(equity_attrib=-10, minorities_bs=0, total_equity=-10, cash=0, st_debt=0, lt_debt=50,
                 lease_current=0, lease_noncurrent=0, ebit=1)
    block = parts.compute(grid(**owner), 2025,
                          [part("Own", 40, own=True), part("P", 5, carrying=5, ident=2)], {}, NONE, "EUR")
    assert block["rows"]["discount"]["reason"] == "part_sum_not_positive"
    assert not block["shows_discount"]  # the rows of the rest are printed: it is all there is to read


def test_a_sum_of_exactly_zero_has_no_discount():
    owner = dict(equity_attrib=0, minorities_bs=0, total_equity=0, cash=0, st_debt=0, lt_debt=0,
                 lease_current=0, lease_noncurrent=0, ebit=1)
    block = parts.compute(grid(**owner), 2025,
                          [part("Own", 40, own=True), part("P", 5, carrying=5, ident=2)], {}, NONE, "EUR")
    assert row(block, "sum") == 0 and why(block, "discount") == "part_sum_not_positive"
    assert not block["shows_discount"]


# ---- times ------------------------------------------------------------------------------------


@pytest.mark.parametrize("ebit", [20, 5])  # less the 20 of the subsidiary: nothing, and a loss
def test_a_rest_with_no_profit_has_no_times(ebit):
    block = world(group={"ebit": ebit})
    assert row(block, "profit") == ebit - 20
    assert why(block, "times") == "part_rest_profit_not_positive"
    assert row(block, "paid") == 35


def test_a_price_that_pays_less_than_nothing_for_the_rest_has_no_times():
    block = world(records=entries(own=1000))
    assert row(block, "paid") == -115 and row(block, "profit") == 60
    assert why(block, "times") == "part_rest_price_negative"
    assert cell_sentence(why(block, "times")) == "no aplicable: el precio paga menos que nada por el resto"


# ---- gaps: each one in the figures that depend on it, and in no other -------------------------

ROWS = ("parts_value", "parts_book", "cap", "debt_minorities", "paid", "book_rest", "profit", "times", "sum",
        "discount")
OF_THE_DEBT = ("debt_minorities", "paid", "book_rest", "times", "discount")


def no_goodwill():
    records = entries()
    del records[1]["amounts"]["group_goodwill"]
    return records


def own_in_dollars():
    """The same group, whose only figure in another currency is its own value."""
    return [part("Group", 1150, own=True, currency="USD"), entries(own=None)[0],
            part("Stake", 1200, carrying=1175, ident=3)]


GAPS = {
    "owner debt": (dict(group={"st_debt": None}), OF_THE_DEBT, "part_debt_not_tagged:st_debt"),
    "owner long debt": (dict(group={"lt_debt": None}), OF_THE_DEBT, "part_debt_not_tagged:lt_debt"),
    "sub debt": (dict(sub={"lt_debt": None}), OF_THE_DEBT, "part_debt_not_tagged:lt_debt"),
    "owner lease": (dict(group={"lease_current": None}), OF_THE_DEBT, "part_leases_not_tagged:lease_current"),
    "sub lease": (dict(sub={"lease_noncurrent": None}), OF_THE_DEBT,
                  "part_leases_not_tagged:lease_noncurrent"),
    "owner cash": (dict(group={"cash": None}), OF_THE_DEBT, "cash@2025"),
    "sub cash": (dict(sub={"cash": None}), OF_THE_DEBT, "cash@2025"),
    "owner equity": (dict(group={"equity_attrib": None}), ("book_rest", "sum", "discount"),
                     "part_equity_not_tagged"),
    "sub equity": (dict(sub={"equity_attrib": None}),
                   ("parts_book", "debt_minorities", "paid", "book_rest", "times", "sum", "discount"),
                   "part_equity_not_tagged"),
    "owner minorities": (dict(group={"minorities_bs": None, "total_equity": None}), OF_THE_DEBT,
                         "part_minorities_unknown"),
    "sub minorities": (dict(sub={"minorities_bs": None, "total_equity": None}), OF_THE_DEBT,
                       "part_minorities_unknown"),
    "sub goodwill": (dict(sub={"goodwill": None}), ("parts_book", "book_rest", "sum", "discount"),
                     "part_goodwill_not_known"),
    "group goodwill": (dict(records=no_goodwill()), ("parts_book", "book_rest", "sum", "discount"),
                       "part_goodwill_not_known"),
    "exchange rate of the own value": (
        dict(records=own_in_dollars(), fx=NONE),
        ("cap", "paid", "times", "discount"), "fx_unavailable:USD"),
    "exchange rate": (dict(fx=NONE), ("parts_value", "paid", "times", "sum", "discount"),
                      "fx_unavailable:USD"),
    "own value": (dict(records=entries(own=None)), ("cap", "paid", "times", "discount"),
                  "part_own_value_missing"),
    "owner profit": (dict(group={"ebit": None}), ("profit", "times"), "ebit@2025"),
    "sub profit": (dict(sub={"ebit": None}), ("profit", "times"), "ebit@2025"),
}


@pytest.mark.parametrize("case", GAPS)
def test_a_gap_reaches_what_depends_on_it_and_nothing_else(case):
    given, gaps, fragment = GAPS[case]
    block = world(**given)
    assert {name for name in ROWS if row(block, name) is None} == set(gaps)
    for name in gaps:
        reason = why(block, name)
        assert fragment in reason, (name, reason)
        sentence = cell_sentence(reason)
        assert "motivo del motor" not in sentence and not RAW_CODE.search(sentence), sentence
    for found in block["parts"]:  # nor does a gap read as zero in the row of a part
        assert found["value"]["value"] != 0 and found["book"]["value"] != 0


def test_half_a_debt_is_a_gap():
    owner = dict(OWNER)
    del owner["st_debt"]
    assert prosegur(owner=owner)["rows"]["paid"]["value"] is None


@pytest.mark.parametrize("who", ["owner", "sub"])
def test_a_lease_nobody_tagged_is_a_gap_never_zero(who):
    owner, cash = dict(OWNER), dict(CASH)
    del (owner if who == "owner" else cash)["lease_current"]
    block = prosegur(owner=owner, cash=cash)
    assert block["rows"]["paid"]["value"] is None
    assert "part_leases_not_tagged" in block["rows"]["paid"]["reason"]


def test_recorded_debt_and_leases_take_the_place_of_the_lines_nobody_tagged():
    record = {"effect": None, "id": 9}
    block = world(group={"st_debt": None, "lt_debt": None, "lease_current": None, "lease_noncurrent": None},
                  group_printed={"total_debt": record | {"value": "400"},
                                 "total_leases": record | {"value": "50"}})
    assert row(block, "debt_minorities") == 285 and "J" in block["rows"]["debt_minorities"]["mark"]
    block = world(sub={"st_debt": None, "lt_debt": None, "lease_current": None, "lease_noncurrent": None},
                  sub_printed={"total_debt": record | {"value": "80"},
                               "total_leases": record | {"value": "10"}})
    assert row(block, "debt_minorities") == 285


@pytest.mark.parametrize(("lines", "said"), [
    (dict(st_debt=None), "falta parte de la deuda"), (dict(lease_current=None), "faltan los arrendamientos"),
    (dict(cash=None), "Efectivo")])
def test_a_gap_of_the_net_debt_of_a_subsidiary_says_of_which(lines, said):
    records = entries()
    records[1]["name"] = "Sub (Cash) Group"
    block = world(records=records, sub=lines)
    for name in ("debt_minorities", "paid", "book_rest", "discount"):
        sentence = cell_sentence(why(block, name))
        assert "en la filial «Sub (Cash) Group», " in sentence and said in sentence, sentence
        assert "motivo del motor" not in sentence and not RAW_CODE.search(sentence), sentence
    assert "filial" not in cell_sentence(why(world(group=lines), "paid"))


def test_a_property_company_as_subsidiary_gives_its_recorded_debt_or_none():
    kind = Kind("property_owner", None, None, {}, None)
    block = parts.compute(grid(**GROUP), 2025, entries(), {"lei:S": grid("lei:S", kind=kind, **SUB)}, USD,
                          "EUR")
    assert "total_debt_not_recorded" in why(block, "paid")  # its tagged lines are not read
    record = {"total_debt": {"value": "90", "effect": None, "id": 1}}
    block = parts.compute(grid(**GROUP), 2025, entries(),
                          {"lei:S": grid("lei:S", kind=kind, printed=record, **SUB)}, USD, "EUR")
    assert row(block, "debt_minorities") == 285 + 80 - 90


# ---- equity and minorities --------------------------------------------------------------------


def test_equity_without_minorities_is_the_total_with_a_judgement():
    owner = dict(total_equity=500, cash=0, st_debt=0, lt_debt=0, lease_current=0, lease_noncurrent=0, ebit=1)
    records = [part("P", 100, carrying=100)]
    block = parts.compute(grid(**owner), 2025, records, {}, NONE, "EUR")
    assert block["equity_from_total"] and row(block, "sum") == 500 and "J" in block["rows"]["sum"]["mark"]
    assert row(block, "debt_minorities") == 0 and "J" in block["rows"]["debt_minorities"]["mark"]
    block = parts.compute(grid(**owner, minorities_bs=30), 2025, records, {}, NONE, "EUR")
    assert "part_equity_not_tagged" in block["rows"]["sum"]["reason"]
    # minorities only in the income statement are minorities too
    block = parts.compute(grid(**owner, minorities_pl=3), 2025, records, {}, NONE, "EUR")
    assert "part_equity_not_tagged" in why(block, "sum") and not block["equity_from_total"]


def test_the_equity_taken_from_the_total_carries_its_own_judgement():
    found, from_total = parts._equity(grid(total_equity=500), 2025)
    assert from_total and found.value == 500 and found.mark == "✓J"


TOTAL_ONLY = {"equity_attrib": None, "minorities_bs": None, "total_equity": 1000}
NONE_OF_OTHERS = {"minorities_bs": 0, "total_equity": 100}


def whole(share="1", *more):
    return [part("Group", 1150, own=True),
            part("Sub", 200, held="consolidated", share=share, sub="lei:S", ident=2,
                 created_by_group="The group created it"), *more]


def kept(share, sub="lei:T"):
    return part("Kept", method="book", held="consolidated", share=share, sub=sub, ident=9, carrying=40)


@pytest.mark.parametrize("case", [
    dict(records=whole("0.8"), sub=NONE_OF_OTHERS),  # a fifth of the subsidiary is of others
    dict(records=whole("0.999"), sub=NONE_OF_OTHERS),
    dict(records=whole(), sub={"minorities_bs": 5}),  # the subsidiary's own minorities
    dict(records=whole(), sub={"minorities_bs": None, "total_equity": None}),  # that cannot be told
    dict(records=whole("1", kept("0.5")), sub=NONE_OF_OTHERS),  # a subsidiary kept at book
    dict(records=whole("1", kept("1", "lei:unknown")), sub=NONE_OF_OTHERS)])
def test_a_total_equity_with_others_inside_it_is_not_that_of_the_owners(case):
    subs = {"lei:S": grid("lei:S", **SUB | case["sub"]), "lei:T": grid("lei:T", **SECOND)}
    block = parts.compute(grid(**GROUP | TOTAL_ONLY), 2025, case["records"], subs, NONE, "EUR")
    assert not block["equity_from_total"]
    for name in ("debt_minorities", "paid", "book_rest", "times", "sum", "discount"):
        assert why(block, name), name
    assert "part_equity_not_tagged" in why(block, "sum")
    assert "part_minorities_unknown" in why(block, "debt_minorities")
    assert not block["shows_discount"] and row(block, "cap") == 1150
    assert row(block, "parts_value") is not None and row(block, "parts_book") is not None


def test_a_total_equity_over_whole_subsidiaries_with_no_others_is_taken():
    subs = {"lei:S": grid("lei:S", **SUB | NONE_OF_OTHERS), "lei:T": grid("lei:T", **SECOND)}
    block = parts.compute(grid(**GROUP | TOTAL_ONLY), 2025, whole("1", kept("1")), subs, NONE, "EUR")
    assert block["equity_from_total"] and row(block, "sum") == 1000 + 200 - 100
    assert row(block, "debt_minorities") == 280


def test_the_gap_of_the_equity_does_not_say_that_there_are_minorities():
    sentence = explain("part_equity_not_tagged")
    assert "puede llevar" in sentence and "hay minoritarios" not in sentence


@pytest.mark.parametrize("case", [{"minorities_bs": None, "equity_attrib": None}, {}])
def test_minorities_tagged_in_another_year_only_are_minorities_too(case):
    lines = dict(total_equity=500, cash=0, st_debt=0, lt_debt=0, lease_current=0, lease_noncurrent=0, ebit=1)
    facts = [Fact("lei:G", line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
             for line, v in lines.items()]
    facts.append(Fact("lei:G", "minorities_bs", 2024, "2024-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                      value=Decimal(30)))
    block = parts.compute(Grid(facts), 2025, [part("P", 100, carrying=100)], {}, NONE, "EUR")
    assert "part_equity_not_tagged" in why(block, "sum") and not block["equity_from_total"]


def test_a_subsidiary_with_the_total_equity_only_is_taken_with_a_judgement():
    block = world(sub={"equity_attrib": None, "minorities_bs": None, "total_equity": 100})
    assert block["parts"][0]["book"]["value"] == 110 and "J" in block["parts"][0]["book"]["mark"]
    assert row(block, "debt_minorities") == 280 + 10
    assert not block["equity_from_total"]  # it is of the group's equity


def test_large_minorities_outside_leave_the_rest_as_a_gap():
    owner = dict(OWNER, minorities_bs=200000, total_equity=920544)
    block = prosegur(owner=owner)
    assert block["rows"]["paid"]["reason"] == "rest_minorities_too_large"
    assert block["rows"]["sum"]["value"] is not None


@pytest.mark.parametrize(("minorities", "gap"), [(75, False), (76, True), (-26, True)])
def test_the_limit_of_the_minorities_is_five_per_cent_of_total_equity(minorities, gap):
    # 25 of them are inside the subsidiary's own equity and in the part of others: M is minorities - 25
    block = world(group={"minorities_bs": minorities, "total_equity": 1000})
    if not gap:
        assert row(block, "paid") == 35 + 45
        return
    for name in ("paid", "book_rest"):
        assert why(block, name) == "rest_minorities_too_large"
    assert "rest_minorities_too_large" in why(block, "times")
    assert why(block, "discount") == "rest_minorities_too_large"  # not «the rest is large»
    assert not block["shows_discount"] and row(block, "sum") == 1115


def test_a_total_of_equity_nobody_tagged_is_the_sum_of_its_two_lines():
    block = world(group={"total_equity": None})
    assert row(block, "paid") == 35 and row(block, "discount") is not None


def test_minorities_with_no_equity_to_set_them_against_say_that_the_equity_is_missing():
    block = world(group={"total_equity": None, "equity_attrib": None})
    for name in ("paid", "book_rest", "sum"):
        assert "part_equity_not_tagged" in why(block, name), name


# ---- leases recorded with --at-most -----------------------------------------------------------


def at_most(bound):
    return {"total_leases": {"value": "0", "effect": None, "at_most": str(bound), "id": 1}}


@pytest.mark.parametrize(("bound", "gap"), [(1, False), (10, True)])
def test_an_at_most_record_counts_as_zero_only_when_it_changes_nothing(bound, gap):
    owner = dict(equity_attrib=50, minorities_bs=0, total_equity=50, cash=0, st_debt=0, lt_debt=50, ebit=1)
    block = parts.compute(printed_grid(at_most(bound), **owner), 2025,
                          [part("Own", 40, own=True), part("P", 100, carrying=100, ident=2)], {}, NONE, "EUR")
    if gap:
        assert block["rows"]["paid"]["reason"] == "total_leases_at_most_decides"
    else:
        assert block["rows"]["paid"]["value"] == 40 + 50 - 100


NO_LEASES = {"lease_current": None, "lease_noncurrent": None}


def shift(group, sub):
    """What the net debt outside moves against the tagged case (285). With the group's leases unknown none is
    counted outside: -40, its 50 less the 10 of the subsidiary. With only the subsidiary's, its 10 stay."""
    if group is not None:
        return -40
    return 0 if sub is None else 10


def at_most_world(*, rest=0, group=None, sub=None):
    """The group above with those leases unknown (``group``, ``sub``: the line that holds them), and an equity
    that leaves a book value of the rest of ``rest`` with them counted as zero: the sum is 1115 + rest -
    shift, and the limit 5 % of it."""
    return world(group=(NO_LEASES if group is not None else {})
                 | {"equity_attrib": 1000 + rest - shift(group, sub)},
                 sub=NO_LEASES if sub is not None else {},
                 group_printed=None if group is None else at_most(group),
                 sub_printed=None if sub is None else at_most(sub))


@pytest.mark.parametrize(("case", "gap"), [
    # the group's: outside lies from 0 to its line less the 10 the subsidiary tags
    (dict(group=65), False), (dict(group=75), True),
    (dict(sub=55), False), (dict(sub=60), True),  # the subsidiary's: outside may be its line lower
    # both: from 0 to the group's line, the subsidiary's widens nothing
    (dict(group=55, sub=55), False), (dict(group=55, sub=60), False), (dict(group=60, sub=55), True),
    (dict(rest=100, sub=35), False), (dict(rest=100, sub=50), True),  # large whatever they are, or not
    (dict(rest=100, group=500), False),
    (dict(rest=-100, group=50), False), (dict(rest=-100, group=60), True)])
def test_the_two_ends_of_the_unknown_leases_must_decide_the_same(case, gap):
    block = at_most_world(**case)
    # the sum holds no debt: the record never moves it
    assert row(block, "sum") == 1115 + case.get("rest", 0) - shift(case.get("group"), case.get("sub"))
    assert row(block, "book_rest") is None if gap else row(block, "book_rest") == case.get("rest", 0)
    if not gap:
        assert row(block, "paid") is not None and row(block, "debt_minorities") is not None
        assert block["shows_discount"] is ("rest" not in case)
        return
    for name in ("debt_minorities", "paid", "book_rest"):  # D is unknown: no row prints it with a zero
        assert why(block, name) == "total_leases_at_most_decides"
    assert why(block, "discount") == "total_leases_at_most_decides" and not block["shows_discount"]
    assert "total_leases_at_most_decides" in why(block, "times")
    assert "descuento" in cell_sentence(why(block, "paid"))


@pytest.mark.parametrize("sub", [None, 7])
def test_leases_of_a_subsidiary_are_never_taken_off_a_line_of_unknown_content(sub):
    # by hand: (400 of debt - 100 of cash) less (80 - 20) of the subsidiary = 240, and 5 of minorities
    block = at_most_world(group=55, sub=sub)
    assert row(block, "debt_minorities") == 245
    assert row(block, "paid") == 1150 + 245 - 1400


@pytest.mark.parametrize(("line", "gap"), [(10, False), (9, True)])
def test_a_line_of_the_group_below_the_leases_of_its_subsidiaries_does_not_fit(line, gap):
    block = at_most_world(group=line)
    if not gap:
        assert row(block, "debt_minorities") == 245
        return
    for name in OF_THE_DEBT:
        assert "part_leases_below_subsidiaries" in why(block, name), name
        assert "no encajan" in cell_sentence(why(block, name))
    assert row(block, "sum") is not None and not block["shows_discount"]


@pytest.mark.parametrize(("line", "gap"), [(15, False), (14, True)])
def test_the_line_of_the_group_holds_the_leases_of_every_subsidiary(line, gap):
    records = [*entries(), part("Second", 70, held="consolidated", share="1", sub="lei:T", ident=4,
                                created_by_group="The group created it")]
    subs = {"lei:S": grid("lei:S", **SUB),
            "lei:T": grid("lei:T", **SECOND | dict(lease_current=3, lease_noncurrent=2))}
    block = parts.compute(grid(printed=at_most(line), **GROUP | NO_LEASES), 2025, records, subs, USD, "EUR")
    assert (row(block, "debt_minorities") is None) is gap


def test_a_line_that_does_not_fit_leaves_a_debt_that_is_missing_with_its_own_reason():
    block = world(group=NO_LEASES | {"st_debt": None}, group_printed=at_most(5))
    assert "part_debt_not_tagged:st_debt" in why(block, "paid")


@pytest.mark.parametrize("equity", [0, -10])
def test_over_a_sum_of_zero_or_less_an_unknown_lease_decides_nothing(equity):
    # book value of the rest: -2, and up to 3 with the leases; there is no discount to give either way
    owner = dict(equity_attrib=equity, minorities_bs=0, total_equity=equity, cash=0, st_debt=0,
                 lt_debt=98 - equity, ebit=1)
    records = [part("Own", 40, own=True), part("P", 100, carrying=100, ident=2)]
    block = parts.compute(printed_grid(at_most(5), **owner), 2025, records, {}, NONE, "EUR")
    assert row(block, "sum") == equity and row(block, "book_rest") == -2
    assert row(block, "paid") is not None
    assert why(block, "discount") == "part_sum_not_positive" and not block["shows_discount"]


def test_an_at_most_record_stands_in_a_year_whose_pdf_did_not_read_the_lease_lines():
    owner = {k: v for k, v in GROUP.items() if k not in NO_LEASES}
    g = grid(printed=at_most(55), unread=("lease_current", "lease_noncurrent"), **owner)
    block = parts.compute(g, 2025, entries(), {"lei:S": grid("lei:S", **SUB)}, USD, "EUR")
    assert row(block, "debt_minorities") == 245 and "J" in block["rows"]["debt_minorities"]["mark"]
    # one line read: the report prints an amount, and the other is a gap as ever
    g = grid(printed=at_most(55), unread=("lease_noncurrent",), lease_current=10, **owner)
    block = parts.compute(g, 2025, entries(), {"lei:S": grid("lei:S", **SUB)}, USD, "EUR")
    assert "not_read_in_pdf" in why(block, "paid")


@pytest.mark.parametrize("who", ["group", "sub"])
def test_an_at_most_record_never_takes_the_place_of_tagged_leases(who):
    record = {f"{who}_printed": at_most(1000)}
    block = world(**record)
    assert row(block, "debt_minorities") == 285 and row(block, "paid") == 35
    line = "group" if who == "group" else "sub"
    block = world(**record, **{line: {"lease_current": None}})  # half a lease is a gap all the same
    assert "part_leases_not_tagged" in why(block, "paid")


# ---- the records ------------------------------------------------------------------------------


def test_a_value_in_another_currency_is_converted_at_the_close():
    fx = FxBook({"USD": [(date(2025, 12, 31), Decimal("1.25"))]})
    records = [part("P", 125, carrying=80, currency="USD")]
    block = parts.compute(grid(**OWNER), 2025, records, {}, fx, "EUR")
    assert block["parts"][0]["value"]["value"] == 100 and block["parts"][0]["book"]["value"] == 80


def test_the_own_value_in_another_currency_is_converted_too():
    fx = FxBook({"USD": [(date(2025, 12, 31), Decimal("1.25"))]})
    records = [part("Own", 125, own=True, currency="USD"), part("P", 100, carrying=80, ident=2)]
    block = parts.compute(grid(**OWNER), 2025, records, {}, fx, "EUR")
    assert row(block, "cap") == 100


def test_a_figure_with_no_rate_is_named_for_what_it_is():
    own = world(records=own_in_dollars(), fx=NONE)
    assert "parts_cap(" in why(own, "paid")
    assert "«Capitalización al cierre»" in cell_sentence(why(own, "paid"))
    assert "«Valor de la parte»" in cell_sentence(why(world(fx=NONE), "sum"))


KRONOR = FxBook({"USD": [(date(2025, 12, 31), Decimal("1.25"))],
                 "SEK": [(date(2025, 12, 31), Decimal("10"))]})


def test_accounts_in_kronor_take_the_rates_of_both_currencies():
    records = [part("Own", 125, own=True, currency="USD"), part("P", 100, carrying=80, ident=2),
               part("Q", 7, carrying=1, ident=3, currency="SEK")]
    block = parts.compute(grid(**OWNER), 2025, records, {}, KRONOR, "SEK")
    assert row(block, "cap") == 1000
    assert [p["value"]["value"] for p in block["parts"]] == [1000, 7]


def test_a_missing_rate_of_the_currency_of_the_accounts_is_named():
    records = [part("P", 125, carrying=80, currency="USD")]
    block = parts.compute(grid(**OWNER), 2025, records, {}, USD, "SEK")
    assert "fx_unavailable:SEK" in why(block, "parts_value")


def test_something_taken_off_the_carrying_amount():
    records = [part("P", 100, carrying=80, held="associate", amounts={"less": 30})]
    assert prosegur(records)["parts"][0]["book"]["value"] == 50


def test_without_a_valued_part_there_is_no_block():
    assert prosegur([part("Own", 1, own=True), part("P", method="book", carrying=1, ident=2)]) is None
    assert prosegur([]) is None
    assert prosegur([part("P", 1, carrying=1) | {"fiscal_year": 2024}]) is None


def test_a_part_recorded_at_book_enters_nothing():
    plain = world()
    named = world(records=[*entries(), part("Kept", method="book", carrying=500, ident=9),
                           part("Other sub", method="book", held="consolidated", share="1", sub="lei:T",
                                ident=10)])
    assert named["rows"] == plain["rows"] and len(named["parts"]) == 2  # its debt stays in the rest


def test_the_records_of_another_year_are_not_read():
    other = part("Old", 999, carrying=1, ident=8) | {"fiscal_year": 2024}
    own = part("Old own", 999, own=True, ident=7) | {"fiscal_year": 2024}
    assert world(records=[own, *entries(), other])["rows"] == world()["rows"]


# ---- the adjusted profit ----------------------------------------------------------------------


def adjusted(own=("EBITA", 90), sub=("EBITA", 25)):
    records = entries()
    for index, found in ((0, own), (1, sub)):
        if found is not None:
            records[index] |= {"adjusted_name": found[0],
                               "amounts": records[index]["amounts"] | {"adjusted": str(found[1])}}
    return world(records=records)["adjusted"]


def test_the_adjusted_profit_of_the_rest_is_of_one_name_in_every_company():
    found = adjusted()
    assert found["name"] == "EBITA" and found["value"]["value"] == 65
    assert adjusted(sub=("EBITDA", 25)) is None
    assert adjusted(sub=None) is None
    assert adjusted(own=None) is None
    assert world(records=entries(own=None))["adjusted"] is None
    assert world()["adjusted"] is None


def test_the_adjusted_profit_is_a_cell_marked_as_copied():
    value = adjusted()["value"]
    assert value["mark"] == "P½J" and value["status"] == "pdf_checked_partial"
    assert value["notes"] == ["group_part"] or tuple(value["notes"]) == ("group_part",)


def test_a_subsidiary_kept_at_book_needs_no_adjusted_profit():
    records = entries()
    for index, value in ((0, 90), (1, 25)):
        records[index] |= {"adjusted_name": "EBITA",
                           "amounts": records[index]["amounts"] | {"adjusted": str(value)}}
    records.append(part("Kept", method="book", held="consolidated", share="1", sub="lei:T", ident=9,
                        carrying=40))
    subs = {"lei:S": grid("lei:S", **SUB), "lei:T": grid("lei:T", **SECOND)}
    block = parts.compute(grid(**GROUP), 2025, records, subs, USD, "EUR")
    assert block["adjusted"]["value"]["value"] == 65


# ---- the marks --------------------------------------------------------------------------------


def test_what_was_copied_by_hand_is_marked_in_every_figure_that_uses_it():
    block = world()
    mark = {name: block["rows"][name]["mark"] for name in ROWS}
    assert all(mark[name] == "P½J" for name in ROWS if name != "profit"), mark
    assert block["parts"][1]["value"]["mark"] == block["parts"][1]["book"]["mark"] == "P½J"
    assert block["parts"][0]["book"]["mark"] == "P½J"  # computed, with the goodwill of a note: a judgement
    assert "group_part" in block["rows"]["sum"]["notes"]
    # with no subsidiary, the net debt and the minorities are of tagged lines only
    assert world(records=[part("P", 100, carrying=100)])["rows"]["debt_minorities"]["mark"] == "✓"


def test_the_share_and_the_goodwill_of_a_subsidiary_were_copied_by_hand():
    created = [part("Sub", 200, held="consolidated", share="0.8", sub="lei:S",
                    created_by_group="The group created it")]
    for block in (world(), world(records=created)):
        assert block["parts"][0]["book"]["mark"] == "P½J"
        assert block["rows"]["debt_minorities"]["mark"] == "P½J"  # the part of others is by that share


def test_a_weak_figure_of_a_report_stays_weak_in_the_result():
    owner = {k: v for k, v in GROUP.items() if k not in ("minorities_bs", "total_equity", "equity_attrib")}
    weak = [Fact("lei:G", line, 2025, "2025-12-31", Source.PDF, Status.PDF_SINGLE, value=Decimal(v))
            for line, v in (("minorities_bs", 30), ("equity_attrib", 1000), ("total_equity", 1030))]
    strong = list(Grid([Fact("lei:G", line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                             value=Decimal(v)) for line, v in owner.items()])._facts.values())
    subs = {"lei:S": grid("lei:S", **SUB)}
    block = parts.compute(Grid([*strong, *weak]), 2025, entries(), subs, USD, "EUR")
    assert block["rows"]["debt_minorities"]["mark"].startswith("P¹")
    # without the line of the minorities, they are the total less the owners': as weak as both
    block = parts.compute(Grid([*strong, *weak[1:]]), 2025, entries(), subs, USD, "EUR")
    assert row(block, "debt_minorities") == 285
    assert block["rows"]["debt_minorities"]["mark"].startswith("P¹")


def test_a_zero_of_an_at_most_record_is_marked_as_a_judgement():
    block = at_most_world(group=11)
    assert "J" in block["rows"]["paid"]["mark"] and "printed_measure" in block["rows"]["paid"]["notes"]


# ---- what the closing lines say ---------------------------------------------------------------

SIGNS = {"ifrs-full:NoncurrentFinancialAssets": "220084", "ifrs-full:InvestmentProperty": "49368"}


def closing(entries=PROSEGUR, signs=SIGNS, owner=OWNER | dict(associates_investments=260716), cash=CASH):
    return parts.compute(grid(**owner), 2025, entries, {"lei:CASH": grid("lei:CASH", **cash)}, NONE, "EUR",
                         signs=signs, sub_signs=NOTHING_THERE)


def test_what_stays_in_the_books_of_the_rest_is_named():
    block = closing()
    # the Telefonica part covers its 172812 of the financial line, Buenos Aires the whole of its property
    assert block["left"] == [{"line": "associates", "amount": "260716"},
                             {"line": "financial", "amount": "47272"}]
    assert block["unnamed"] is False
    assert block["outside"] == ["Prosegur Cash"]
    assert round(Decimal(block["by_method"]["market"]), 2) == Decimal("0.93")
    assert round(Decimal(block["by_method"]["appraised"]), 2) == Decimal("0.07")
    assert Decimal(block["by_method"]["stated"]) == 0


def test_a_part_kept_at_book_stays_in_what_is_left_in_the_books():
    book = part("Other stake", method="book", carrying=30000, ident=5)
    assert closing([*PROSEGUR, book])["left"] == closing()["left"]
    assert [p["name"] for p in closing([*PROSEGUR, book])["parts"]] == [
        "Prosegur Cash", "Telefonica", "Buenos Aires"]


def test_what_a_part_takes_off_its_line_stays_in_the_books():
    netted = part("Telefonica", 172812, carrying=172812, ident=3, amounts={"less": "2812"})
    signs = {"ifrs-full:NoncurrentFinancialAssets": "220084"}
    left = closing([PROSEGUR[0], netted], signs=signs, owner=OWNER)
    assert left["left"] == [{"line": "financial", "amount": "50084"}]


def test_a_stake_kept_at_fair_value_is_in_the_named_line():
    signs = {"ifrs-full:OtherNoncurrentFinancialAssets": "5000", OCI_EQUITY: "172800"}
    block = closing([PROSEGUR[0], PROSEGUR[2]], signs=signs, owner=OWNER)
    assert block["left"] == [{"line": "financial", "amount": "4988"}]
    assert block["unnamed"] is False


@pytest.mark.parametrize(("signs", "unnamed"), [
    ({}, True),
    ({"ifrs-full:InvestmentAccountedForUsingEquityMethod": "9"}, True),
    ({"ifrs-full:InvestmentProperty": "9"}, False),
    ({"ifrs-full:NoncurrentFinancialAssets": "9"}, False)])
def test_lines_the_accounts_do_not_give_cannot_be_named(signs, unnamed):
    assert closing(signs=signs)["unnamed"] is unnamed


def test_the_signs_may_be_left_out():
    block = prosegur()
    assert block["unnamed"] is True and block["left"] == []


def test_the_result_of_the_associates_is_mentioned_only_with_an_associate_part():
    owner = OWNER | dict(associates_share=13000, associates_investments=260716)
    stake = part("Stake", 300000, held="associate", carrying=260000, ident=5)
    assert closing([PROSEGUR[0], stake], owner=owner)["associates_in_rest"] is True
    assert closing(owner=owner)["associates_in_rest"] is False
    # an income statement that gives none says nothing of where their result is; a result of 0 does
    assert closing([PROSEGUR[0], stake])["associates_in_rest"] is True
    none = closing([PROSEGUR[0], stake], owner=owner | dict(associates_share=0))
    assert none["associates_in_rest"] is False


def test_another_class_of_share_in_a_part_and_in_the_company_itself():
    own = part("Prosegur", 100, own=True, other_class="B shares", amounts={"price": "2.60"}, currency="USD")
    a = part("A", 30, carrying=30, ident=2, other_class="B shares")
    b = part("B", 30, carrying=30, ident=3)
    block = parts.compute(grid(**OWNER), 2025, [own, a, b], {}, USD, "EUR")
    assert Decimal(block["other_class_share"]) == Decimal("0.5") and block["own_other_class"] is True
    assert block["own_price"] == "2.60" and block["own_currency"] == "USD"


def test_shares_of_the_class_that_is_quoted_say_nothing():
    block = prosegur()
    assert block["other_class_share"] is None and block["own_other_class"] is False
    assert block["own_price"] is None and block["own_currency"] == "EUR"
    without = prosegur(PROSEGUR[1:])
    assert without["own_price"] is None and without["own_currency"] is None


def test_no_more_than_twelve_rows():
    records = [part(f"P{i}", 10 + i, carrying=1 + i, ident=i + 2, other_class="B" if i == 0 else None)
               for i in range(14)]
    block = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")
    rows = block["parts"]
    assert len(rows) == 12 and [r["name"] for r in rows[:-1]] == [f"P{i}" for i in range(3, 14)]
    last = rows[-1]
    assert last["name"] == "Otras partes (3)" and last["id"] is None and last["method"] == "market"
    assert last["value"]["value"] == 33 and last["book"]["value"] == 6
    assert last["share"] is None and last["price"] is None and last["other_class"] is True
    assert sum(r["value"]["value"] for r in rows) == row(block, "parts_value")


def test_twelve_parts_are_all_listed():
    records = [part(f"P{i}", 10 + i, carrying=1, ident=i + 2) for i in range(12)]
    block = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")
    assert [r["name"] for r in block["parts"]] == [f"P{i}" for i in range(12)]


def test_the_other_parts_row_says_the_method_they_share():
    records = [part(f"P{i}", 10 + i, carrying=1, ident=i + 2, method="appraised" if i < 3 else "market")
               for i in range(14)]
    last = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")["parts"][-1]
    assert last["method"] == "appraised"
    records[0] = part("P0", 10, carrying=1, ident=2, method="stated")
    last = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")["parts"][-1]
    assert last["method"] == "several"


def test_a_part_of_unknown_value_keeps_its_own_row():
    records = [part(f"P{i}", 10 + i, carrying=1, ident=i + 2) for i in range(12)]
    records.append(part("Abroad", 5, carrying=1, ident=30, currency="USD"))
    block = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")
    rows = block["parts"]
    assert [r["name"] for r in rows] == [*(f"P{i}" for i in range(2, 12)), "Abroad", "Otras partes (2)"]
    assert "fx_unavailable" in rows[-2]["value"]["reason"] and rows[-1]["value"]["value"] == 21
    assert block["by_method"] is None and block["other_class_share"] is None


def test_parts_of_unknown_value_are_all_listed_even_beyond_twelve_rows():
    records = [part(f"U{i}", 5, carrying=1, ident=i + 30, currency="USD") for i in range(12)]
    known = [part(f"P{i}", 10 + i, carrying=1, ident=i + 2) for i in range(2)]
    rows = parts.compute(grid(**OWNER), 2025, records + known, {}, NONE, "EUR")["parts"]
    assert [r["name"] for r in rows] == [*(f"U{i}" for i in range(12)), "Otras partes (2)"]
    # one part is no sum of others: it keeps its name
    rows = parts.compute(grid(**OWNER), 2025, records + known[:1], {}, NONE, "EUR")["parts"]
    assert rows[-1]["name"] == "P0" and len(rows) == 13


def test_a_part_with_no_book_value_keeps_its_own_row():
    sub_lines = dict(equity_attrib=100, minorities_bs=0, total_equity=100, cash=0, st_debt=0, lt_debt=0,
                     lease_current=0, lease_noncurrent=0, ebit=10, goodwill=0)
    bare = part("Sub", 1, held="consolidated", share="1", sub="lei:S")  # the goodwill is not known
    records = [bare, *(part(f"P{i}", 10 + i, carrying=1, ident=i + 2) for i in range(12))]
    rows = parts.compute(grid(**OWNER), 2025, records, {"lei:S": grid("lei:S", **sub_lines)}, NONE,
                         "EUR")["parts"]
    assert [r["name"] for r in rows] == ["Sub", *(f"P{i}" for i in range(2, 12)), "Otras partes (2)"]
    assert rows[0]["book"]["value"] is None and rows[-1]["book"]["value"] == 2


def test_without_a_total_the_parts_at_the_price_of_another_class_are_named():
    records = [part("A", 30, carrying=1, ident=2, other_class="B shares"),
               part("Abroad", 5, carrying=1, ident=3, currency="USD", other_class="B shares")]
    block = parts.compute(grid(**OWNER), 2025, records, {}, NONE, "EUR")
    # Abroad has no value in the table: no sentence on what its value rests on
    assert block["other_class_share"] is None and block["other_class_parts"] == ["A"]
    assert parts.compute(grid(**OWNER), 2025, records[:1], {}, NONE, "EUR")["other_class_parts"] == []


def test_an_equity_with_no_figure_is_not_said_to_be_the_total():
    block = prosegur([PROSEGUR[0], PROSEGUR[2]], OWNER | dict(equity_attrib=None, total_equity=None,
                                                             minorities_bs=None))
    assert why(block, "sum") and not block["equity_from_total"]


def standing(block):
    return block["at_most"] and (block["at_most"]["lines"], block["at_most"]["decided"])


def test_the_line_that_holds_leases_nobody_printed_is_given_with_its_amount():
    group, sub = [{"of": None, "amount": "55"}], [{"of": "Sub", "amount": "55"}]
    assert standing(at_most_world(group=55)) == (group, True)
    assert standing(at_most_world(sub=55)) == (sub, True)
    # the line of the group holds those of every subsidiary: it is the one to give
    assert standing(at_most_world(group=55, sub=60)) == (group, True)
    assert standing(at_most_world(rest=100, sub=35)) == ([{"of": "Sub", "amount": "35"}], True)


@pytest.mark.parametrize("case", [dict(group=75), dict(sub=60), dict(group=9)])
def test_nothing_is_said_of_leases_that_leave_the_price_unknown(case):
    block = at_most_world(**case)
    assert why(block, "paid") and block["at_most"] is None


def test_nothing_is_said_of_leases_that_are_tagged_or_of_a_debt_that_is_missing():
    assert prosegur()["at_most"] is None
    assert world(group_printed=at_most(1000), sub_printed=at_most(1000))["at_most"] is None
    block = world(group=NO_LEASES | {"st_debt": None}, group_printed=at_most(5))
    assert block["at_most"] is None


def test_with_a_book_value_of_the_rest_unknown_the_line_claims_nothing_of_the_discount():
    block = world(group=NO_LEASES | {"equity_attrib": None}, group_printed=at_most(55))
    assert why(block, "book_rest") and row(block, "debt_minorities") is not None
    assert standing(block) == ([{"of": None, "amount": "55"}], False)



# ---- a part is in one line of the balance sheet -------------------------------------------------


def telefonica(line="liquid", ident=3, **more):
    return part("Telefonica", 172812, carrying=172812, ident=ident, line=line, **more)


def alone(records=None, signs=SIGNS, **owner):
    """No subsidiary: the own value and the stake; debt and minorities 1.684.071 with no liquid line."""
    records = [PROSEGUR[0], telefonica()] if records is None else records
    return parts.compute(grid(**OWNER | owner), 2025, records, {}, NONE, "EUR", signs=signs)


@pytest.mark.parametrize("line", ["marketable_current", "liquid_investments"])
@pytest.mark.parametrize("held", [172812, 100000])  # the liquid line holds it whole, or a piece of it
def test_a_stake_among_the_liquid_assets_is_not_counted_twice(line, held):
    block = alone(**{line: held})
    assert row(block, "debt_minorities") == 1684071
    assert millions(row(block, "debt_minorities")) == "1684.1"
    assert row(block, "sum") == 720544


def test_what_the_liquid_line_holds_beyond_the_stake_stays_liquid():
    block = alone(marketable_current=500000, minorities_bs=0, total_equity=720544)
    assert row(block, "debt_minorities") == 1684071 - 81555 - 500000 + 172812
    assert row(block, "paid") == row(block, "cap") + row(block, "debt_minorities") - 172812
    assert row(block, "book_rest") == 720544 + row(block, "debt_minorities") - 172812


def test_only_what_the_record_has_in_books_leaves_the_liquid_assets():
    netted = telefonica(amounts={"less": "2812"})
    assert row(alone([PROSEGUR[0], netted], marketable_current=500000), "debt_minorities") == (
        1684071 - 500000 + 170000)
    two = [PROSEGUR[0], telefonica(), part("Other", 100000, carrying=100000, ident=5, line="liquid")]
    assert row(alone(two, marketable_current=250000), "debt_minorities") == 1684071


def test_a_stake_that_is_in_no_liquid_line_changes_nothing():
    block = alone([PROSEGUR[0], telefonica("noncurrent")], marketable_current=172812)
    assert row(block, "debt_minorities") == 1684071 - 172812
    # a part kept at book is taken off nothing else
    kept = [PROSEGUR[0], PROSEGUR[3], telefonica(method="book")]
    assert row(alone(kept, marketable_current=172812), "debt_minorities") == 1684071 - 172812


def test_a_stake_of_no_known_line_leaves_the_net_debt_unknown_beside_a_liquid_line():
    block = alone([PROSEGUR[0], telefonica("unknown")], marketable_current=172812, minorities_bs=0,
                  total_equity=720544)
    for name in ("debt_minorities", "paid", "book_rest", "times", "discount"):
        assert "part_liquid_may_hold" in why(block, name), name
    assert row(block, "sum") == 720544 and row(block, "parts_value") == 172812
    # with no liquid line that could hold it there is nothing to take twice
    assert row(alone([PROSEGUR[0], telefonica("unknown")]), "debt_minorities") == 1684071
    assert row(alone([PROSEGUR[0], telefonica("unknown")], marketable_current=0),
               "debt_minorities") == 1684071
    # a debt that is already unknown keeps its own reason
    block = alone([PROSEGUR[0], telefonica("unknown")], marketable_current=172812, st_debt=None)
    assert "part_debt_not_tagged" in why(block, "debt_minorities")


def test_a_stake_among_the_other_current_assets_takes_nothing_back_into_the_net_debt():
    """They were never taken off: 172,8 of them beside 500 of deposits."""
    held = dict(other_current_financial_assets=172812, liquid_investments=500000)
    block = alone([PROSEGUR[0], telefonica("current")], **held)
    assert millions(row(block, "debt_minorities")) == "1184.1"
    block = alone([PROSEGUR[0], telefonica("liquid")], **held)
    assert millions(row(block, "debt_minorities")) == "1356.9"


@pytest.mark.parametrize(("deposits", "debt"), [
    (1000, 1684071 - 1000),  # 1,0 of deposits cannot hold 172,8
    (171952, 1684071 - 171952),  # nor can a shade less than it, beyond the rounding of printed figures
    (171953, None), (172812, None), (500000, None)])
def test_an_unknown_line_is_a_gap_only_if_the_liquid_lines_could_hold_the_part_whole(deposits, debt):
    block = alone([PROSEGUR[0], telefonica("unknown")], liquid_investments=deposits)
    if debt is None:
        assert "part_liquid_may_hold" in why(block, "debt_minorities")
    else:
        assert row(block, "debt_minorities") == debt


def test_a_property_of_no_known_line_is_in_no_liquid_line():
    block = alone([PROSEGUR[0], PROSEGUR[3] | {"line": "unknown"}], liquid_investments=500000)
    assert row(block, "debt_minorities") == 1684071 - 500000


def test_one_unknown_part_that_fits_is_enough_for_the_gap():
    small = part("Small", 1000, carrying=1000, ident=5, line="unknown")
    for two in ([small, telefonica("unknown")], [telefonica("unknown"), small]):
        block = alone([PROSEGUR[0], *two], liquid_investments=5000)
        assert "part_liquid_may_hold" in why(block, "debt_minorities")


def test_a_part_said_to_be_liquid_still_goes_back_beside_an_unknown_one_that_cannot_be_there():
    two = [PROSEGUR[0], telefonica("unknown"), part("Fund", 100000, carrying=100000, ident=5, line="liquid")]
    assert row(alone(two, marketable_current=150000), "debt_minorities") == 1684071 - 150000 + 100000


@pytest.mark.parametrize("line", ["liquid", "unknown"])
def test_what_a_subsidiary_holds_among_its_liquid_assets_is_out_already(line):
    """The debt of the rest is that of the group less the subsidiary's: its liquid assets are in neither."""
    held = dict(marketable_current=172812)
    block = prosegur([PROSEGUR[0], PROSEGUR[1], telefonica(line)], OWNER | held, CASH | held)
    plain = prosegur([PROSEGUR[0], PROSEGUR[1], telefonica("noncurrent")])
    assert row(block, "debt_minorities") == row(plain, "debt_minorities")


def test_a_part_is_taken_off_only_the_line_it_is_said_to_be_in():
    elsewhere = [PROSEGUR[0], PROSEGUR[1], telefonica(), PROSEGUR[3] | {"line": "plant"}]
    assert closing(elsewhere)["left"] == [{"line": "associates", "amount": "260716"},
                                          {"line": "financial", "amount": "220084"},
                                          {"line": "property", "amount": "49368"}]


def test_a_line_that_may_hold_some_of_the_parts_is_given_whole_and_says_so():
    unknown = [PROSEGUR[0], PROSEGUR[1], telefonica("unknown"), PROSEGUR[3] | {"line": "unknown"}]
    assert closing(unknown)["left"] == [{"line": "associates", "amount": "260716"},
                                        {"line": "financial", "amount": "220084", "maybe": True},
                                        {"line": "property", "amount": "49368", "maybe": True}]
    mixed = [*PROSEGUR, part("Other", 5, carrying=5, ident=6, line="unknown")]
    # something was taken off it, so it is not the whole line
    assert closing(mixed)["left"][1] == {"line": "financial", "amount": "47272", "maybe": True, "taken": True}


@pytest.mark.parametrize(("associates", "signs", "may"), [
    (200000, SIGNS, True), (220084, SIGNS, True), (260716, SIGNS, False), (0, SIGNS, False),
    # the line named is that of the stakes and the others, not the total
    (1000, {"ifrs-full:OtherNoncurrentFinancialAssets": "5000", OCI_EQUITY: "172800"}, False),
    # the stakes at fair value are more than the total says
    (1000, SIGNS | {OCI_EQUITY: "300000"}, False)])
def test_the_total_of_the_financial_assets_may_hold_the_associates(associates, signs, may):
    block = closing(signs=signs, owner=OWNER | dict(associates_investments=associates))
    financial = next(x for x in block["left"] if x["line"] == "financial")
    assert financial.get("with_associates", False) is may


@pytest.mark.parametrize(("total", "left"), [("172812", None), ("173676", None), ("173677", "865"),
                                             ("172000", None)])
def test_a_remainder_that_is_only_rounding_is_not_listed(total, left):
    signs = {"ifrs-full:NoncurrentFinancialAssets": total}
    found = closing([PROSEGUR[0], PROSEGUR[2]], signs=signs, owner=OWNER)["left"]
    assert found == ([] if left is None else [{"line": "financial", "amount": left}])


@pytest.mark.parametrize("reason", ["not_read_in_pdf", "conflict:pdf_vs_xbrl"])
def test_a_line_nobody_read_is_named_as_unknown(reason):
    facts = [Fact("lei:G", line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
             for line, v in OWNER.items()]
    facts.append(Fact("lei:G", "associates_investments", 2025, "2025-12-31", Source.PDF, Status.MISSING,
                      reason=reason))
    unread = Grid(facts)
    block = parts.compute(unread, 2025, [PROSEGUR[0], PROSEGUR[2]], {}, NONE, "EUR", signs=SIGNS)
    assert block["left"][0] == {"line": "associates", "amount": None}
    # a line nobody tagged says nothing
    assert [x["line"] for x in closing([PROSEGUR[0], PROSEGUR[2]], owner=OWNER)["left"]] == ["financial",
                                                                                            "property"]
