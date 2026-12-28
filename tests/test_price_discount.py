"""The table «Qué descuenta el precio» of a property owner (spec of 2026-12-26, A1): arithmetic on the net
asset value of the company, the property of its balance, its net initial yield and a price."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of
from realestate_support import GENERAL, MIXED, MIXED_SWAPPED, OWNER, entry, with_entry
from test_keyfigures_real_estate import merlin_company
from test_real_estate_metrics import MERLIN_LINES, MERLIN_RAW
from test_realestate import IP

from valor.analysis import analyse
from valor.fx import FxBook
from valor.reasons import RAW_CODE, cell_sentence, name_es
from valor.references import build_references
from valor.report import TABLE_ORDER, price_discount_tables, printed_tables, unknowns_tables
from valor.store import QuoteRow

D = Decimal
TODAY = date(2026, 12, 22)
FIVE = ("paid_over_property", "implied_yield", "nav_yield_up_025", "nav_yield_up_050", "nav_yield_up_100")
NAV_ROWS = FIVE[2:]


def niy(value="0.045"):
    return with_entry(entry("net_initial_yield", 2025, value=value), definition="EPRA Net Initial Yield")


def nav_entries(nav="1000", per_share="10", basis="nta", holders="parent", share_basis="nta",
                appraiser="CBRE"):
    return [with_entry(entry("nav", 2025, value=nav, holders=holders), basis=basis),
            with_entry(entry("nav_per_share", 2025, value=per_share), basis=share_basis,
                       appraiser=appraiser)]


M = 1_000_000


def equity(total=1000 * M, attrib=1000 * M, minorities=None):
    """The equity lines of the two balances; a line left out with ``None`` is not tagged."""
    given = {"total_equity": total, "equity_attrib": attrib, "minorities_bs": minorities}
    return {line: {2024: figure, 2025: figure} for line, figure in given.items() if figure is not None}


def minority(value="400"):
    return entry("minority_property", 2025, value=value)


def count(shares):
    return {"cover_count": {"status": "ok", "shares": shares, "as_of": "2026-12-15"}}


def analysis(entries=None, *, price="8", currency="EUR", value="2000", kind=OWNER, detail=None, lines=None,
             today=TODAY):
    """100 shares of the company's count (1000 / 10) and 2000 of property: 20 of property a share. With no
    ``lines`` of equity, a balance with no minorities."""
    entries = [*nav_entries(), niy()] if entries is None else entries
    raw = {"2024": MERLIN_RAW["2024"], "2025": {IP: value} if value is not None else {}}
    company = merlin_company(entries, kind, raw)
    company.detail.update({**count("100"), **(detail or {})})
    quote = None if price is None else QuoteRow(
        "m", "2026-12-21T10:00:00", "agreed", D(price), currency, "2026-12-21", None, {"reason": None})
    lines = equity() if lines is None else lines
    return analyse(company, facts_of({**MERLIN_LINES, **lines}), quote, FxBook({}), today=today)


def cells(found):
    return found["real_estate"]["discount"]["cells"]


def values(found, places=6):
    return {name: None if cell["value"] is None else D(str(cell["value"])).quantize(D(1).scaleb(-places))
            for name, cell in cells(found).items()}


def six(number):
    return D(number).quantize(D("0.000001"))


# ---- the arithmetic -------------------------------------------------------------------------------

def test_the_five_figures_of_a_price_under_net_asset_value():
    found = values(analysis())
    assert found["paid_over_property"] == six("-0.1")  # (8 - 10) / 20
    assert found["implied_yield"] == six("0.05")  # 0.045 / 0.9
    assert found["nav_yield_up_025"] == six(D(10) - D(20) / 19)  # 20 * (1 - 4.5/4.75)
    assert found["nav_yield_up_050"] == six("8")  # 20 * (1 - 4.5/5)
    assert found["nav_yield_up_100"] == six(D(10) - D(40) / 11)  # 20 * (1 - 4.5/5.5)


def test_above_net_asset_value_the_price_pays_more_than_the_balance_and_yields_less():
    found = values(analysis(price="12"))
    assert found["paid_over_property"] == six("0.1")
    assert found["implied_yield"] == six(D("0.045") / D("1.1"))


def test_the_worked_example():
    found = analysis([*nav_entries("1536", "15.36"), niy("0.046")], price="11.30", value="2118")
    got = values(found, 4)
    assert got["paid_over_property"] == D("-0.1917")
    assert got["implied_yield"] == D("0.0569")
    assert got["nav_yield_up_100"].quantize(D("0.01")) == D("11.58")


def test_the_count_of_shares_is_the_companys_and_never_todays():
    assert values(analysis(detail=count("110"))) == values(analysis())  # it only checks the scale


def test_the_marks_are_those_of_a_calculation():
    found = cells(analysis())
    assert found["paid_over_property"]["mark"] == found["implied_yield"]["mark"] == "QP½J"
    assert found["nav_yield_up_100"]["mark"] == "P½J"


# ---- what is refused ------------------------------------------------------------------------------

@pytest.mark.parametrize("price, currency, reason", [
    (None, "EUR", "quote_not_stored"), ("8", "GBP", "fx_")])
def test_without_a_price_in_the_currency_of_the_accounts_only_what_needs_it_is_a_gap(price, currency,
                                                                                    reason):
    found = cells(analysis(price=price, currency=currency))
    for name in ("paid_over_property", "implied_yield"):
        assert found[name]["value"] is None and reason in found[name]["reason"], name
    assert all(found[name]["value"] is not None for name in NAV_ROWS)


def test_a_discount_of_all_the_property_leaves_no_implied_yield():
    for price in ("10", "8"):  # (10 - 30) / 20 = -1 and (8 - 30) / 20 = -1.1
        found = cells(analysis([*nav_entries("3000", "30"), niy()], price=price))
        assert found["paid_over_property"]["value"] is not None
        assert (found["implied_yield"]["value"], found["implied_yield"]["status"]) == (None,
                                                                                    "not_meaningful")
        assert found["implied_yield"]["reason"] == "price_leaves_no_property"
        assert found["nav_yield_up_050"]["value"] is not None


@pytest.mark.parametrize("y0", ["0", "-0.01"])
def test_a_yield_that_is_not_positive_gives_no_yield_and_no_sensitivity(y0):
    found = cells(analysis([*nav_entries(), niy(y0)]))
    assert found["net_initial_yield"]["value"] is not None
    assert found["paid_over_property"]["value"] is not None
    for name in ("implied_yield", *NAV_ROWS):
        assert (found[name]["value"], found[name]["reason"]) == (None, "yield_not_positive"), name


@pytest.mark.parametrize("given, causes", [
    ({"basis": "nrv"}, "basis"), ({"holders": "all"}, "minorities"), ({"appraiser": "JLL"}, "appraiser")])
def test_two_values_that_are_not_one_measure_give_no_count_of_shares(given, causes):
    found = cells(analysis([*nav_entries(**given), niy()]))
    for name in FIVE:
        assert (found[name]["value"], found[name]["reason"]) == (None, f"nav_measures_differ:{causes}")


@pytest.mark.parametrize("without", ["nav", "nav_per_share"])
def test_without_both_values_nothing_is_computed(without):
    entries = [e for e in [*nav_entries(), niy()] if e["measure"] != without]
    found = cells(analysis(entries))
    for name in FIVE:
        assert found[name]["value"] is None and f"measure_not_recorded:{without}" in found[name]["reason"]


def test_without_the_yield_or_the_property_the_figures_that_need_it_are_gaps():
    found = cells(analysis(nav_entries()))
    assert found["paid_over_property"]["value"] is not None
    for name in ("implied_yield", *NAV_ROWS):
        assert "measure_not_recorded:net_initial_yield" in found[name]["reason"], name
    found = cells(analysis(value=None))
    assert all(found[name]["value"] is None and "not_tagged" in found[name]["reason"] for name in FIVE)
    found = cells(analysis(value="0"))
    assert all(found[name]["value"] is None and found[name]["status"] == "not_meaningful" for name in FIVE)


def test_a_jump_of_the_share_count_refuses_every_figure_per_share():
    found = analysis(detail={"share_count_check": "jump"})
    for name in FIVE:
        assert cells(found)[name]["reason"] == "per_share_refused:share_count_check:jump", name
    assert price_discount_tables(found) == {}


@pytest.mark.parametrize("cover, reason", [
    ({"status": "unresolved_classes"}, "unresolved_share_classes"),
    ({"status": "not_available"}, "cover_share_count_not_available")])
def test_a_price_that_no_count_of_shares_covers_is_not_set_against_a_value_per_share(cover, reason):
    """As the price over net asset value: with several classes the price is one class's, and with no count
    nothing says the price and the value per share are of the same shares."""
    found = cells(analysis(detail={"cover_count": cover, "share_count_check": "not_available"}))
    for name in ("paid_over_property", "implied_yield"):
        assert (found[name]["value"], found[name]["reason"]) == (None, reason), name
    assert all(found[name]["value"] is not None for name in NAV_ROWS)


@pytest.mark.parametrize("given", [
    {"price": None}, {"currency": "GBP"}, {"value": None}, {"value": "0"}, {"entries": [niy()]},
    {"entries": nav_entries()}, {"entries": [nav_entries()[0], niy()]},
    {"entries": [*nav_entries("3000", "30"), niy()]}, {"entries": [*nav_entries(basis="nrv"), niy()]},
    {"detail": {"share_count_check": "jump"}}])
def test_no_gap_of_the_table_is_said_with_a_name_of_the_engine(given):
    found = analysis(**given)
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    said = [line for block in price_discount_tables(found).values() for line in block.splitlines()
            if line.startswith("- ")]
    said += [line.split(" | ")[0] for block in unknowns_tables(found, accounts).values()
             for line in block.splitlines() if line.startswith("| ")]
    assert not [line for line in said if RAW_CODE.search(line)]


@pytest.mark.parametrize("code", [
    "missing_input:property_per_share@2025(missing_input:nav@2025(measure_not_recorded:nav))",
    "input_not_meaningful:property_per_share@2025(denominator<=0:property_per_share)"])
def test_a_reason_that_names_the_property_of_a_share_is_said_in_spanish(code):
    said = cell_sentence(code)
    assert "Inmuebles por acción" in said and not RAW_CODE.search(said), said


@pytest.mark.parametrize("kind", [MIXED, MIXED_SWAPPED, GENERAL])
def test_only_an_owner_that_does_not_develop_has_the_table(kind):
    found = analysis(kind=kind)
    assert "discount" not in found.get("real_estate", {})
    assert price_discount_tables(found) == {}


# ---- the scale of the total ------------------------------------------------------------------------

def diluted(value):
    return entry("diluted_shares", 2025, value=value)


def refused_for_scale(found):
    said = [cells(found)[name] for name in FIVE]
    return all(c["value"] is None and c["reason"] == "nav_scale_against_shares" for c in said)


@pytest.mark.parametrize("given", [
    {"detail": count("141")}, {"detail": count("71")},
    {"entries": [*nav_entries(nav="1"), niy()]}, {"entries": [*nav_entries(nav="1000000"), niy()]}])
def test_a_total_that_gives_another_order_of_shares_than_the_company_has_is_refused(given):
    found = analysis(**given)
    assert refused_for_scale(found)
    assert price_discount_tables(found) == {}
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    assert "otra escala" in "\n".join(unknowns_tables(found, accounts).values())


@pytest.mark.parametrize("shares", ["139", "72"])
def test_a_count_within_the_step_of_the_share_guard_is_computed(shares):
    assert values(analysis(detail=count(shares)))["nav_yield_up_050"] == six("8")


def test_merlin_counts_less_shares_today_than_its_values_and_is_computed():
    total = str(D("619200000") * 15)
    found = analysis([*nav_entries(nav=total, per_share="15"), niy()], value=str(D("619200000") * 30),
                     detail=count("563800000"), price="12")
    assert values(found)["paid_over_property"] == six("-0.1")


@pytest.mark.parametrize("shares, computed", [("100", True), ("1000", False), ("10", False)])
def test_with_no_count_of_shares_the_diluted_shares_check_the_scale(shares, computed):
    none = {"cover_count": {"status": "not_available"}, "share_count_check": "not_available"}
    found = analysis([*nav_entries(), niy(), diluted(shares)], detail=none)
    if computed:
        assert values(found)["nav_yield_up_050"] == six("8")
    else:
        assert refused_for_scale(found)


def test_with_a_count_of_shares_the_diluted_shares_are_not_asked():
    assert values(analysis([*nav_entries(), niy(), diluted("7")])) == values(analysis())


# ---- the property of the other shareholders --------------------------------------------------------

def test_the_property_of_the_minorities_is_not_the_shares():
    given = equity(1000, 800)  # in the units of the property: 400 of it is theirs, 200 of the equity
    found = values(analysis([*nav_entries(), niy(), minority()], lines=given))
    assert found["paid_over_property"] == six("-0.125")  # (8 - 10) / ((2000 - 400) / 100)
    assert found["implied_yield"] == six(D("0.045") / D("0.875"))
    assert found["nav_yield_up_100"] == six(D(10) - D(32) / 11)  # 16 * (1 - 4.5/5.5)
    block = table_of(analysis([*nav_entries(), niy(), minority()], lines=given))
    assert len(lines(block)) == 4, "what was taken out is said, and nothing else"


NONE_OF_COUNT = {"cover_count": {"status": "not_available"}, "share_count_check": "not_available"}


def big(minority_property, equity_lines=None):
    """15000 M of property, net asset value 9000 M or 9.00 a share (1000 M shares), a price of 6, a yield of
    4 %, and minorities with 1800 M of 10000 M of equity."""
    entries = [*nav_entries(str(9000 * M), "9"), niy("0.04"), minority(str(minority_property))]
    given = equity(10000 * M, 8200 * M) if equity_lines is None else equity_lines
    return analysis(entries, price="6", value=str(15000 * M), detail=count(str(1000 * M)), lines=given)


def removed(amount, share):
    return (f"De los inmuebles del balance se han quitado {amount} millones de EUR ({share} %), la parte de "
            "los socios minoritarios")


def test_the_property_of_the_minorities_taken_out_is_said_under_the_table():
    found = big(3000 * M)
    got = values(found)
    assert got["paid_over_property"] == six("-0.25")
    assert got["implied_yield"] == six(D("0.04") / D("0.75"))
    assert got["nav_yield_up_100"] == six("6.6")
    assert lines(table_of(found))[-1] == removed("3.000,0", "20,0")


@pytest.mark.parametrize("minority_property, given", [
    (3 * M, None),  # the right figure, 1000 times too small
    (180 * M - 1, None),
    (180 * M - 1, equity(10000 * M, 11800 * M)),  # minorities below zero count by their size
])
def test_a_property_of_the_minorities_under_a_tenth_of_their_equity_is_refused(minority_property, given):
    found = big(minority_property, given)
    for name in FIVE:
        cell = cells(found)[name]
        assert cell["value"] is None and cell["reason"] == "minority_property_scale", name
    assert price_discount_tables(found) == {}
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    assert "comprobar la escala" in "\n".join(unknowns_tables(found, accounts).values())


@pytest.mark.parametrize("minority_property, given", [
    (180 * M, None),  # a tenth of their equity
    (3 * M, {}),  # nothing says what their equity is
])
def test_a_property_of_the_minorities_that_cannot_be_called_too_small_is_taken_out(minority_property, given):
    found = big(minority_property, given)
    assert values(found)["paid_over_property"] is not None
    assert lines(table_of(found))[-1].startswith("De los inmuebles del balance se han quitado ")


def test_the_minorities_are_those_of_the_year_of_the_table():
    given = {"total_equity": {2024: 1000 * M, 2025: 1000 * M},
             "equity_attrib": {2024: 600 * M, 2025: 950 * M}}
    found = analysis(lines=given)
    assert values(found)["nav_yield_up_050"] == six("8")
    assert "50,0 millones de EUR del patrimonio (5,0 %)" in lines(table_of(found))[-1]


def test_the_total_equity_is_the_sum_of_its_parts_when_it_is_not_tagged():
    found = analysis(lines=equity(None, 980 * M, 20 * M))
    assert values(found)["nav_yield_up_050"] == six("8")
    assert lines(table_of(found))[-1].startswith(
        "Los socios minoritarios tienen 20,0 millones de EUR del patrimonio (2,0 %) y ")


UNCHECKED = ("La escala del valor neto de los activos no se ha podido comprobar: no consta el número de "
             "acciones con el que compararlo")


def test_with_nothing_to_set_the_total_against_the_table_says_the_scale_was_not_checked():
    found = analysis(detail=NONE_OF_COUNT)
    assert values(found)["nav_yield_up_050"] == six("8")
    assert lines(table_of(found))[-1] == UNCHECKED


@pytest.mark.parametrize("given", [
    {}, {"detail": NONE_OF_COUNT, "entries": [*nav_entries(), niy(), diluted("100")]}])
def test_a_scale_that_was_checked_is_not_said_to_be_unchecked(given):
    assert UNCHECKED not in lines(table_of(analysis(**given)))


@pytest.mark.parametrize("label, said", [
    ("Valor de los inmuebles que paga el precio",
     "faltan «Valor neto de los activos» y «Valor neto de los activos por acción»"),
    ("Rentabilidad que sale a ese precio",
     "faltan «Valor neto de los activos», «Valor neto de los activos por acción» y «Rentabilidad inicial "
     "neta»"),
])
def test_what_is_not_known_names_every_figure_that_was_not_copied(label, said):
    found = analysis([])
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    rows_ = [line for block in unknowns_tables(found, accounts).values() for line in block.splitlines()
             if label in line]
    assert [line.split(" | ")[0] for line in rows_] == [f"| {said}, sin copiar del informe anual"]


@pytest.mark.parametrize("value", ["2000", "2500"])
def test_minorities_that_hold_all_the_property_or_more_leave_no_figure(value):
    found = analysis([*nav_entries(), niy(), minority(value)])
    for name in FIVE:
        cell = cells(found)[name]
        assert cell["value"] is None and "minority_property_not_below_property" in cell["reason"], name
    assert price_discount_tables(found) == {}


BELOW = "el descuento y la rentabilidad que sale son menores que los reales, y las caídas mayores"
ABOVE = "la prima es menor que la real, la rentabilidad que sale mayor, y las caídas mayores"


@pytest.mark.parametrize("price, direction", [
    ("8", BELOW), ("12", ABOVE), ("10", "las caídas salen mayores que las reales"),
    (None, "las caídas salen mayores que las reales")])
def test_small_minorities_with_no_figure_of_their_property_are_said_with_the_direction(price, direction):
    found = analysis(price=price, lines=equity(1000 * M, 950 * M))  # 5 % of the equity: not above it
    assert values(found)["nav_yield_up_050"] == six("8")
    said = lines(table_of(found))[-1]
    assert said.startswith("Los socios minoritarios tienen 50,0 millones de EUR del patrimonio (5,0 %) y "
                           "no consta qué inmuebles les corresponden: "), said
    assert said.endswith(direction), said


@pytest.mark.parametrize("given", [
    equity(1000 * M, 949 * M), equity(1000 * M, 1100 * M), equity(1000 * M, None, 60 * M),
    equity(None, 900 * M, 100 * M), equity(1000 * M, 1000 * M, 60 * M), equity(-100 * M, -150 * M),
    equity(0, -150 * M), equity(None, None, 100 * M)])
def test_large_minorities_with_no_figure_of_their_property_refuse_every_computed_row(given):
    found = analysis(lines=given)
    for name in FIVE:
        cell = cells(found)[name]
        assert cell["value"] is None and "minority_property_not_recorded" in cell["reason"], name
    assert price_discount_tables(found) == {}
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    said = "\n".join(unknowns_tables(found, accounts).values())
    assert "«Inmuebles que corresponden a los socios minoritarios»" in said


def test_the_name_of_the_implied_yield_says_of_that_price_and_not_of_today():
    assert name_es("implied_yield") == "Rentabilidad que sale a ese precio"


@pytest.mark.parametrize("given", [{}, equity(1000 * M, None), equity(None, 1000 * M)])
def test_minorities_that_nothing_says_are_said_not_to_be_known(given):
    found = analysis(lines=given)
    assert values(found)["paid_over_property"] == six("-0.1")
    assert lines(table_of(found))[-1] == (
        "No consta si hay socios minoritarios: si los hay, sus inmuebles van contados como de la acción")


@pytest.mark.parametrize("given", [equity(), equity(None, 1000 * M, 0), equity(1000 * M, None, 0)])
def test_no_minorities_known_to_be_zero_adds_no_line(given):
    assert len(lines(table_of(analysis(lines=given)))) == 3


# ---- the table ------------------------------------------------------------------------------------

def table_of(found):
    return price_discount_tables(found)["price_discount"]


def rows(block):
    return [[c.strip() for c in line.strip("|").split(" | ")]
            for line in block.splitlines() if line.startswith("| ")][1:]


def lines(block):
    return [line[2:] for line in block.splitlines() if line.startswith("- ")]


ARITHMETIC = ("Es aritmética sobre cifras de la empresa y un precio: ninguna fila es lo que vale la acción, "
              "ni un precio objetivo, ni una recomendación. Las subidas de la rentabilidad exigida son tres "
              "pasos fijos, no una previsión del motor")
ASSUMED = ("Toda la diferencia entre el precio y el valor neto de los activos se pone en los inmuebles; las "
           "obras y el suelo se mueven como los inmuebles alquilados; las rentas, la deuda y los impuestos "
           "se quedan como están")


def test_the_table_has_its_rows_and_closing_lines():
    block = table_of(analysis())
    assert block.startswith("<!-- valor-table:price_discount -->\n**Qué descuenta el precio (importes por "
                            "acción en EUR)**")
    assert rows(block) == [
        ["Valor neto de los activos por acción, según la empresa", "10,00 P½J"],
        ["Precio", "8,00 Q"],
        ["Valor de los inmuebles que paga el precio, frente al del balance", "-10,0 % QP½J"],
        ["Rentabilidad inicial neta, según la empresa", "4,50 % P½J"],
        ["Rentabilidad que sale a ese precio", "5,00 % QP½J"],
        ["Valor neto por acción si la rentabilidad exigida sube 0,25 puntos", "8,95 P½J"],
        ["Valor neto por acción si la rentabilidad exigida sube 0,5 puntos", "8,00 P½J"],
        ["Valor neto por acción si la rentabilidad exigida sube 1 punto", "6,36 P½J"]]
    assert lines(block) == [
        ARITHMETIC, ASSUMED,
        "El precio y el balance son de fechas distintas: cotización del 2026-12-21; balance a 2025-12-31"]


def test_a_price_with_sessions_after_it_is_dated_with_its_age():
    block = table_of(analysis(today=date(2026, 12, 31)))
    assert lines(block)[-1] == ("El precio y el balance son de fechas distintas: cotización del 2026-12-21 "
                                "(de hace 10 días; ha habido sesiones después); balance a 2025-12-31")


@pytest.mark.parametrize("nav, falls", [("100", 1), ("1000", 0)])
def test_a_value_per_share_below_zero_says_that_the_fall_takes_all_of_it(nav, falls):
    """Property of 2000 and a net asset value of 1 a share: a rise of the yield leaves it below zero."""
    block = table_of(analysis([*nav_entries(nav, str(int(nav) // 100)), niy()], price="1"))
    note = "la caída se lleva todo el valor neto"
    assert lines(block).count(note) == 0  # a footnote, not a closing line
    assert block.count(f"] {note}") == falls
    negative = [row for row in rows(block) if row[1].startswith("-") and "Valor neto" in row[0]]
    assert len(negative) == 3 * falls and all("[1]" in row[1] for row in negative)


def test_a_gap_in_the_table_has_its_reason_and_no_price_says_so():
    block = table_of(analysis(price=None))
    assert rows(block)[1] == ["Precio", "— [1]"]
    assert lines(block)[-1] == "Sin precio; balance a 2025-12-31"


def test_without_a_single_computed_figure_there_is_no_table_and_the_reason_is_not_known():
    found = analysis([niy()])
    assert price_discount_tables(found) == {}
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    said = "\n".join(unknowns_tables(found, accounts).values())
    assert "Rentabilidad que sale a ese precio" in said
    assert "Valor neto por acción si la rentabilidad exigida sube 1 punto" in said


@pytest.mark.parametrize("without, named", [
    ("nav", "Valor neto de los activos"), ("nav_per_share", "Valor neto de los activos por acción"),
    ("net_initial_yield", "Rentabilidad inicial neta")])
def test_what_is_not_known_names_the_figure_that_was_not_copied(without, named):
    found = analysis([e for e in [*nav_entries(), niy()] if e["measure"] != without])
    accounts = {"currency": "EUR", "fiscal_years": [], "lines": []}
    said = [line for block in unknowns_tables(found, accounts).values() for line in block.splitlines()
            if "Rentabilidad que sale a ese precio" in line]
    assert [line.split(" | ")[0] for line in said] == [f"| falta «{named}», sin copiar del informe anual"]


def test_the_five_figures_can_be_cited_from_the_prose():
    found = analysis()
    refs = build_references(found, {"currency": "EUR", "fiscal_years": [], "lines": []},
                            dict.fromkeys(("passed", "covered", "failed", "unknown", "of"), 0),
                            {"available": False})
    assert refs["market.paid_over_property"]["values"]["current"]["text"] == "-10,0 % QP½J"
    assert refs["market.implied_yield"]["values"]["current"]["text"] == "5,00 % QP½J"
    assert refs["market.nav_yield_up_050"]["values"]["current"]["text"] == "8,00 EUR P½J"
    assert refs["printed.net_initial_yield"]["values"]["2025"]["text"] == "4,50 % P½J"


def test_a_yield_of_the_properties_is_shown_with_two_decimals():
    """The yield asked moves in steps of 0,25 points: with one decimal 3,75 % reads as 3,8 %."""
    found = analysis([*nav_entries(), niy("0.0375"), with_entry(entry("ltv", 2025, value="0.3125"))])
    shown = {row[0]: row[1] for row in rows(table_of(found))}
    assert shown["Rentabilidad inicial neta, según la empresa"].startswith("3,75 % ")
    assert shown["Rentabilidad que sale a ese precio"].startswith("4,17 % ")  # 0.0375 / 0.9
    # nothing else moves: the other percentage of the same table keeps one decimal
    assert shown["Valor de los inmuebles que paga el precio, frente al del balance"].startswith("-10,0 % ")
    printed = {row[0]: row[2] for row in rows(printed_tables(found)["printed_measures"])}
    assert printed["Rentabilidad inicial neta de los inmuebles, según la empresa"].startswith("3,75 % ")
    other = next(value for label, value in printed.items() if label.startswith("Deuda"))
    assert other.startswith("31,2 % ") or other.startswith("31,3 % ")
    refs = build_references(found, {"currency": "EUR", "fiscal_years": [], "lines": []},
                            dict.fromkeys(("passed", "covered", "failed", "unknown", "of"), 0),
                            {"available": False})
    assert refs["printed.net_initial_yield"]["values"]["2025"]["text"].startswith("3,75 % ")
    assert refs["market.implied_yield"]["values"]["current"]["text"].startswith("4,17 % ")
    assert refs["market.paid_over_property"]["values"]["current"]["text"].startswith("-10,0 % ")


def test_the_table_goes_after_the_recorded_figures():
    assert TABLE_ORDER[TABLE_ORDER.index("printed_measures") + 1] == "price_discount"
