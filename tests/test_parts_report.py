"""The table ``sum_of_parts`` (spec, E): what it prints for each block of ``metrics.parts.compute``."""

import re

import pytest
from test_parts_formulas import (
    CASH,
    GROUP,
    NONE,
    NOTHING_THERE,
    OWNER,
    SECOND,
    SUB,
    USD,
    at_most,
    at_most_world,
    entries,
    grid,
    part,
    world,
)
from test_pdfreport import RUN, note
from test_report import accounts_stub, full_analysis, graham_stub, latest_stub

from valor import pdfreport
from valor.marks import marks_in_table
from valor.metrics import parts
from valor.pdfmap import read_page_map
from valor.pdfreport import render_pdf
from valor.reasons import name_es
from valor.references import build_references
from valor.report import TABLE_ORDER, _parts_zero_note, parts_tables

SIGNS = {"ifrs-full:NoncurrentFinancialAssets": "220084000", "ifrs-full:InvestmentProperty": "49368000"}


def units(lines):
    return {name: None if value is None else value * 1000 for name, value in lines.items()}


OWNER_UNITS = units(OWNER) | {"associates_investments": 260_716_000}
NO_MINORITIES = {"minorities_bs": 0, "total_equity": 720_544_000}  # or their size leaves the rest unknown
CASH_UNITS = units(CASH)


def own(value=1_385_102_000, **more):
    return part("Prosegur", value, own=True, ident=1, **{"amounts": {"price": "2.60"}} | more)


def cash(name="Prosegur Cash", value=761_961_000, **more):
    more = {"amounts": {"price": "0.63"}, "created_by_group": "The group floated it"} | more
    return part(name, value, held="consolidated", share="0.8145", sub="lei:CASH", ident=2, **more)


TELEFONICA = part("Telefónica", 172_812_000, carrying=172_812_000, ident=3, share="0.0087")
BUENOS = part("Inmuebles de Buenos Aires", 67_759_000, method="appraised", held="property",
              carrying=49_368_000, ident=4)
ADJUSTED = dict(amounts={"price": "2.60", "adjusted": 356_700_000}, adjusted_name="EBITA ajustado")
ADJUSTED_CASH = dict(amounts={"price": "0.63", "adjusted": 238_200_000}, adjusted_name="EBITA ajustado")


def block_of(records, owner=None, cash_lines=None, fx=NONE, signs=SIGNS, printed=None):
    g = grid(printed=printed, **OWNER_UNITS | (owner or {}))
    subs = {"lei:CASH": grid("lei:CASH", **CASH_UNITS | (cash_lines or {}))}
    return parts.compute(g, 2025, records, subs, fx, "EUR", signs=signs, sub_signs=NOTHING_THERE)


def prosegur(**more):
    return block_of([own(**ADJUSTED), cash(**ADJUSTED_CASH), TELEFONICA, BUENOS], **more)


def table_of(block, company="Prosegur"):
    return parts_tables({"company": company, "fiscal_years": [2025], "parts": block})["sum_of_parts"]


def plain(text):
    """Without the marks and the numbers of the footnotes."""
    return re.sub(r" \[\d+\]|(?<=\d) (?:✓!?|P[½¹]?)[EJRGSNMC]*|(?<=x) (?:✓!?|P[½¹]?)[EJRGSNMC]*"
                  r"|(?<=%) (?:✓!?|P[½¹]?)[EJRGSNMC]*", "", text)


def rows_of(text):
    return [line for line in text.splitlines() if line.startswith("|")]


def html_rows(text):
    """The cells of each row of the body as the PDF reads them."""
    rendered = pdfreport._md().render(text)
    return [[re.sub(r"<[^>]*>", "", cell) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", rendered, re.S) if "<td" in row]


def footnotes(text):
    return {int(m[1]): m[2] for m in re.finditer(r"^- \[(\d+)\] (.*)$", text, re.M)}


def reasons_of(text, label):
    """The footnotes of the cells of the row ``label``."""
    row = next(line for line in rows_of(text) if label in line)
    return [footnotes(text)[int(n)] for n in re.findall(r"— \[(\d+)\]", row)]


# ---- Prosegur 2025 ----------------------------------------------------------------------------


def test_the_table_of_prosegur_2025():
    text = table_of(prosegur())
    assert plain("\n".join(rows_of(text))).replace("**", "") == "\n".join([
        "| 31-12-2025, M EUR | Cómo se valora | En libros | Valor o precio |",
        "|---|---|---:|---:|",
        "| Prosegur Cash (81,45 %) | Precio de cierre, 0,63 € | 143,2 | 762,0 |",
        "| Telefónica (0,87 %) | Valor a precio de cierre | 172,8 | 172,8 |",
        "| Inmuebles de Buenos Aires | Tasación independiente | 49,4 | 67,8 |",
        "| Partes con un valor de fuera |  | 365,4 | 1.002,5 |",
        "| Capitalización de Prosegur | Precio de cierre, 2,60 € |  | 1.385,1 |",
        "| Más deuda neta y minoritarios fuera de Prosegur Cash | Balance |  | 723,6 |",
        "| Lo que el precio paga por el resto del grupo | Resta | 1.078,7 | 1.106,1 |",
        "| Resultado de explotación del resto | Cuentas de los dos |  | 110,5 |",
        "| Veces ese resultado |  |  | 10,0x |"])
    assert "**La cuenta, parte a parte**" in text
    assert "762,0 P½J" in text and "10,0x P½J" in text  # the marks, as in the other tables
    assert "| **Lo que el precio paga por el resto del grupo** | Resta | **1.078,7" in text


def test_the_closing_lines_of_prosegur_2025():
    text = table_of(prosegur())
    said = plain(text)
    for line in (
            "- Es una cuenta con cifras publicadas y precios del día del cierre. No dice lo que vale la "
            "acción ni lo que debería valer.",
            "- De las partes, el 93 % se valora con precio de mercado y el 7 % con tasación.",
            "- Siguen en libros, dentro del resto: participaciones por puesta en equivalencia, 260,7; otros "
            "activos financieros, 47,3.",
            "- No se descuentan los impuestos de vender: la diferencia entre valor y libros es de 637,2 M "
            "EUR, y al vender podría haber que pagar impuestos sobre ella.",
            "- Resultado del resto: las cifras de los dos informes, antes de eliminar las operaciones entre "
            "ellos. Con el resultado ajustado de la empresa (EBITA ajustado) sería de 118,5."):
        assert line in said, line
    assert "sería de 118,5 P½J" in text  # a figure like any other, with its mark
    for absent in ("Descuento (", "otra clase", "no se puede nombrar", "arrendamientos", "préstamo",
                   "Las partes asociadas", "cotejado", "El patrimonio es el total"):
        assert absent not in text, absent


def test_no_table_without_a_block():
    assert parts_tables({}) == {}
    assert parts_tables({"parts": None}) == {}


def test_the_table_stands_after_what_the_price_discounts():
    assert TABLE_ORDER.index("sum_of_parts") == TABLE_ORDER.index("price_discount") + 1


# ---- the discount -----------------------------------------------------------------------------


def test_with_a_small_rest_the_table_ends_in_the_discount():
    block = world(group=dict(associates_share=3, associates_investments=50))
    text = table_of(block, "Group")
    labels = [line.split("|")[1].strip() for line in rows_of(text)[2:]]
    assert labels[-3:] == ["Suma de las partes", "Capitalización", "Descuento (−) o prima (+) del precio"]
    assert "Veces ese resultado" not in text and "Resultado de explotación del resto" not in text
    # nothing is said of a figure the table does not print
    assert "Resultado del resto" not in text and "Las partes asociadas" not in text
    assert re.search(r"precio \|  \|  \| \+\d+,\d % ", text)  # a premium has its sign


def test_the_associates_are_mentioned_beside_the_profit_of_the_rest():
    stake = part("Stake", 300_000_000, held="associate", carrying=260_000_000, ident=5)
    text = table_of(block_of([own(), stake], owner={"associates_share": 13_000_000}))
    assert ("- Las partes asociadas se restan del precio; su resultado puede seguir en el resultado de "
            "explotación del resto, si las cuentas lo incluyen en él.") in text


# ---- gaps, and figures that cannot be -----------------------------------------------------------

LABELS = ("Partes con un valor", "Capitalización de", "Más deuda", "Lo que el precio", "Resultado de expl",
          "Veces ese")


def gaps():
    """A block for each way a row of the table may have no figure."""
    abroad = part("Abroad", 5_000_000, carrying=1_000_000, ident=3, currency="USD")
    return {
        "value": block_of([own(), abroad]),
        "book": block_of([own(), cash(created_by_group=None), TELEFONICA]),
        "cap": block_of([cash(), TELEFONICA]),
        "debt": block_of([own(), TELEFONICA], owner={"st_debt": None}),
        "subsidiary": block_of([own(), cash()], cash_lines={"cash": None}),
        "equity": block_of([own(), TELEFONICA], owner={"equity_attrib": None}),
        "profit": block_of([own(), TELEFONICA], owner={"ebit": None}),
        "loss": block_of([own(), TELEFONICA], owner=NO_MINORITIES | {"ebit": -1_000_000}),
        "negative price": block_of([own(1_000_000), cash(), TELEFONICA, BUENOS]),
        "discount": world(records=entries(own=None)),
    }


@pytest.mark.parametrize("case", gaps())
def test_no_cell_of_a_figure_is_empty_without_a_reason(case):
    text = table_of(gaps()[case])
    notes = footnotes(text)
    rows = html_rows(text)
    assert all(len(row) == 4 for row in rows)
    for label, _, book, value in rows:
        of_book = not label.startswith(("Capitalización", "Más deuda", "Resultado de expl", "Veces",
                                        "Suma de las", "Descuento"))
        for cell, wanted in ((book, of_book), (value, True)):
            assert bool(cell) is wanted, (label, cell)
            if cell.startswith("—"):
                assert notes[int(re.fullmatch(r"— \[(\d+)\]", cell)[1])].strip()
            elif wanted:
                assert re.search(r"\d", cell), (label, cell)
    assert "—" in text


def test_the_table_says_which_of_the_two_reasons_leaves_no_times():
    found = gaps()
    assert reasons_of(table_of(found["loss"]), "Veces ese resultado") == [
        "no aplicable: el resto no tiene resultado de explotación positivo"]
    assert reasons_of(table_of(found["negative price"]), "Veces ese resultado") == [
        "no aplicable: el precio paga menos que nada por el resto"]
    assert re.search(r"\| \*\*-[\d.,]+ ", table_of(found["negative price"]))  # the price itself is printed
    assert re.search(r"Resultado de explotación del resto \| Cuentas \|  \| -1,0 ",
                     table_of(found["loss"]))


# ---- the rows -----------------------------------------------------------------------------------


def many(count, name="Participación número {} en una sociedad de nombre muy largo, S.A."):
    return [own(), *(part(name.format(i), (10 + i) * 1_000_000, carrying=(1 + i) * 1_000_000, ident=i + 2)
                     for i in range(count))]


def test_past_twelve_parts_the_smallest_are_one_row():
    text = table_of(block_of(many(14, "P{}")))
    assert "| Otras partes (3) | Valor a precio de cierre | 6,0 " in text
    assert len(html_rows(text)) == 12 + 6
    records = many(14, "P{}")
    records[1] = records[1] | {"method": "appraised"}
    assert "| Otras partes (3) | Varias | " in table_of(block_of(records))


def test_a_price_keeps_its_decimals_and_its_currency():
    fine = part("Telefónica", 172_812_000, carrying=172_812_000, ident=3, amounts={"price": "3.488"})
    text = table_of(block_of([own(currency="USD"), fine], fx=USD))
    assert "| Telefónica | Precio de cierre, 3,488 € |" in text
    assert "| Capitalización de Prosegur | Precio de cierre, 2,60 USD |" in text


def test_shares_of_another_class_are_said():
    a = part("A", 30_000_000, carrying=30_000_000, ident=2, other_class="B shares")
    b = part("B", 30_000_000, carrying=30_000_000, ident=3)
    text = table_of(block_of([own(other_class="B shares"), a, b]))
    assert "- El 50 % del valor de las partes descansa en el precio de otra clase de acción." in text
    assert "- La capitalización de la sociedad usa el precio de otra clase de acción." in text


def test_a_share_of_the_value_is_never_rounded_to_none_or_to_all():
    block = prosegur() | {"by_method": {"market": "0.996", "appraised": "0.004", "stated": "0"},
                          "other_class_share": "0.0004"}
    text = table_of(block)
    assert "- De las partes, el 99,6 % se valora con precio de mercado y el 0,4 % con tasación." in text
    assert "- Menos del 0,1 % del valor de las partes descansa" in text


def test_the_parts_whose_shares_were_not_checked_against_other_names_are_named():
    text = table_of(prosegur() | {"unchecked": ["Prosegur Cash", "Telefónica", "Otra"]})
    # a part recorded by its value has no number of shares: the line does not say it has one
    assert ("- En Prosegur Cash, Telefónica y Otra no hay un número de acciones cotejado con otros "
            "nombres de la página: queda sin comprobar que las cifras copiadas sean suyas y no de otra "
            "sociedad.") in text


def test_what_cannot_be_named_and_what_is_not_known_of_the_group_are_said():
    text = table_of(block_of([own(), TELEFONICA], signs={}) | {"lender": "unknown"})
    assert "lo que quede de ellas dentro del resto no se puede nombrar." in text
    assert "- No se sabe si el grupo consolida un negocio de préstamo de importancia." in text
    assert "préstamo" not in table_of(prosegur() | {"lender": "none"})


def test_an_equity_that_is_the_total_is_said():
    block = block_of([own(), TELEFONICA], owner={"equity_attrib": None, "minorities_bs": None})
    assert "- El patrimonio es el total: la empresa no etiqueta minoritarios (criterio)." in table_of(block)


def test_the_adjusted_result_without_a_subsidiary_says_of_what_it_is():
    text = plain(table_of(block_of([own(**ADJUSTED), TELEFONICA])))
    assert ("- El resultado del resto, con el resultado ajustado de la empresa (EBITA ajustado), sería de "
            "356,7.") in text
    assert "Resultado del resto: las cifras" not in text


def test_two_subsidiaries_are_both_named_and_are_not_two_reports():
    group = GROUP | {"equity_attrib": 5000}
    records = [*entries(), part("Second", 70, held="consolidated", share="1", sub="lei:T", ident=4,
                                created_by_group="The group created it")]
    subs = {"lei:S": grid("lei:S", **SUB), "lei:T": grid("lei:T", **SECOND)}
    text = table_of(parts.compute(grid(**group), 2025, records, subs, USD, "EUR"))
    assert "| Más deuda neta y minoritarios fuera de Sub y Second | Balance |" in text
    assert "| Resultado de explotación del resto | Cuentas de todos |" in text
    assert ("- Resultado del resto: las cifras de los informes de la sociedad y de sus filiales, antes de "
            "eliminar las operaciones entre ellos.") in text


# ---- leases nobody printed ------------------------------------------------------------------------

NO_LEASES = {"lease_current": None, "lease_noncurrent": None}


def test_the_line_of_leases_says_the_amount_and_that_it_does_not_decide():
    block = block_of([own(), TELEFONICA], owner=NO_LEASES | NO_MINORITIES, printed=at_most(136_052_000))
    assert ("- Los arrendamientos no tienen un importe propio en las cuentas y aquí cuentan como cero; la "
            "línea del balance que los contiene es de 136,1. Aun contando esa línea entera, no cambiaría que "
            "haya o no descuento.") in table_of(block)


def test_the_line_of_leases_of_a_subsidiary_names_it():
    block = block_of([own(), cash()]) | {"at_most": {"lines": [{"of": "Prosegur Cash", "amount": "98974000"}],
                                                     "decided": True}}
    assert "- Los arrendamientos de Prosegur Cash no tienen un importe propio" in table_of(block)
    assert at_most_world(sub=55)["at_most"]["lines"] == [{"of": "Sub", "amount": "55"}]


def test_with_a_book_value_unknown_the_leases_line_claims_nothing_of_the_discount():
    block = block_of([own(), TELEFONICA], owner=NO_LEASES | {"equity_attrib": None},
                     printed=at_most(136_052_000))
    text = table_of(block)
    assert "cuentan como cero; la línea del balance que los contiene es de 136,1." in text
    assert "descuento o no" not in text and "no cambiaría" not in text


def test_the_lines_of_leases_of_several_subsidiaries_are_each_given():
    block = prosegur() | {"at_most": {"lines": [{"of": "Uno", "amount": "1000000"},
                                                {"of": "Dos", "amount": "2500000"}], "decided": True}}
    assert ("- Los arrendamientos de varias filiales no tienen un importe propio en sus cuentas y aquí "
            "cuentan como cero; las líneas del balance que los contienen son de: Uno, 1,0; Dos, 2,5. Aun "
            "contando esas líneas enteras, no cambiaría que haya o no descuento.") in table_of(block)


# ---- names a person typed -------------------------------------------------------------------------

NASTY = "A|B *C* [dato:x] _d_ `e`\n~~f~~ {years} <!-- g \\h"
SHOWN = "A/B *C* (dato:x) _d_ `e` ~~f~~ (years) ‹!-- g \\h"


def nasty_table(name):
    records = [own(**ADJUSTED | {"adjusted_name": name}),
               cash(name, **ADJUSTED_CASH | {"adjusted_name": name}),
               part(name, 172_812_000, carrying=172_812_000, ident=3)]
    block = block_of(records, cash_lines={"cash": None}) | {"unchecked": [name], "at_most": {
        "lines": [{"of": name, "amount": "1000000"}], "decided": False}}
    return table_of(block, name)


def test_a_typed_name_breaks_neither_the_table_nor_the_notes():
    text = nasty_table(NASTY)
    rows = html_rows(text)
    assert all(len(row) == 4 for row in rows)
    entities = str.maketrans({"<": "&lt;", ">": "&gt;"})
    shown = SHOWN.translate(entities)
    assert [row[0] for row in rows][:2] == [f"{shown} (81,45 %)", shown]
    assert rows[3][0] == f"Capitalización de {shown}"
    assert rows[4][0] == f"Más deuda neta y minoritarios fuera de {shown}"
    rendered = pdfreport._md().render(text)
    assert "<em>" not in rendered and "<code>" not in rendered and "<s>" not in rendered
    listed = [re.sub(r"<[^>]*>", "", item) for item in re.findall(r"<li>(.*?)</li>", rendered, re.S)]
    # the footnote of the gap of the subsidiary, and the three lines that name it
    assert any(f"en la filial «{shown}», falta «Efectivo y equivalentes»" in item for item in listed)
    assert sum(shown in item for item in listed) >= 3
    assert not re.search(r"[\[\]]dato|<!-- g", text)
    assert marks_in_table(text) == marks_in_table(nasty_table("Sub"))


def test_a_name_with_brackets_of_its_own_reads_as_it_is():
    text = table_of(block_of([own(), cash("Acme (Holdings)")], cash_lines={"cash": None}))
    assert any("en la filial «Acme (Holdings)», falta" in note_ for note_ in footnotes(text).values())


# ---- what the note quotes -------------------------------------------------------------------------


@pytest.mark.parametrize(("block", "discount"), [(prosegur(), False), (world(), True)])
def test_the_figures_of_the_table_are_quotable(block, discount):
    analysis = full_analysis() | {"parts": block}
    refs = build_references(analysis, accounts_stub(), graham_stub(), latest_stub())
    # only what the table prints: the sum and the discount, or the times of the profit
    wanted = ["parts.book_rest", "parts.paid_rest",
              *(["parts.discount", "parts.sum"] if discount else ["parts.times"])]
    assert sorted(k for k in refs if k.startswith("parts.")) == sorted(wanted)
    assert refs["parts.paid_rest"]["values"]["current"]["value"] is not None


# ---- in the PDF -----------------------------------------------------------------------------------


@pytest.mark.parametrize("block", [prosegur(), block_of(many(14))], ids=["prosegur", "twelve rows"])
def test_the_table_stays_on_one_page_of_the_pdf(block):
    pages = read_page_map(render_pdf(note(table_of(block)), RUN))
    start = pages.page_of("T", "sum_of_parts", "start")
    assert start and pages.page_of("T", "sum_of_parts", "end") == start
    assert not pages.landscape


# ---- where the parts sit in the balance sheet -------------------------------------------------

LEFT = "- Siguen en libros, dentro del resto: "


def left_line(block):
    return next((line[len(LEFT):] for line in plain(table_of(block)).splitlines() if line.startswith(LEFT)),
                None)


NOT_READ = ("- No se ha leído cuánto suman las participaciones por puesta en equivalencia: no se sabe cuánto "
            "queda de ellas dentro del resto.")
INCLUDES = "la línea puede incluir las participaciones por puesta en equivalencia"


def test_a_line_something_was_taken_off_is_not_said_to_be_the_whole_of_it():
    other_one = part("Other", 1_000_000, carrying=1_000_000, ident=9, line="unknown")
    said = left_line(block_of([own(), cash(), TELEFONICA, other_one, BUENOS]))
    assert ("; otros activos financieros, 47,3, descontado lo valorado que está en esa línea (otra parte "
            "valorada puede estar dentro)") in said
    assert "en balance" not in said


@pytest.mark.parametrize(("records", "said"), [
    ([TELEFONICA | {"line": "unknown"}],
     f"otros activos financieros, 220,1 en balance (parte de lo valorado puede estar dentro y {INCLUDES})"),
    ([TELEFONICA, part("Other", 1_000_000, carrying=1_000_000, ident=9, line="unknown")],
     "otros activos financieros, 47,3, descontado lo valorado que está en esa línea (otra parte valorada "
     f"puede estar dentro y {INCLUDES})")])
def test_the_two_things_said_of_a_line_share_one_bracket(records, said):
    line = left_line(block_of([own(), *records], owner={"associates_investments": 30_000_000}))
    assert said in line and ") (" not in line


def test_a_line_that_may_hold_a_part_is_given_whole():
    unknown = [own(), cash(), TELEFONICA | {"line": "unknown"}, BUENOS | {"line": "unknown"}]
    assert left_line(block_of(unknown)) == (
        "participaciones por puesta en equivalencia, 260,7; otros activos financieros, 220,1 en balance "
        "(parte de lo valorado puede estar dentro); inversiones inmobiliarias, 49,4 en balance (parte de lo "
        "valorado puede estar dentro).")


def test_a_total_that_may_hold_the_associates_says_so():
    block = block_of([own(), cash(), TELEFONICA], owner={"associates_investments": 100_000_000})
    assert ("otros activos financieros, 47,3 (esta línea puede incluir las participaciones por puesta en "
            "equivalencia)") in left_line(block)


def test_a_remainder_that_prints_as_nothing_is_not_listed():
    small = part("Stake", 1_000_000, carrying=1_000_000, ident=5)
    block = block_of([own(), small], owner={"associates_investments": 40_000},
                     signs={"ifrs-full:InvestmentProperty": "30000"})
    assert block["left"] and left_line(block) is None
    # what prints as 0,1 is listed
    block = block_of([own(), TELEFONICA], owner={"associates_investments": 60_000},
                     signs={"ifrs-full:NoncurrentFinancialAssets": "172852000"})
    assert left_line(block) == "participaciones por puesta en equivalencia, 0,1."


def test_associates_nobody_read_are_named_as_unknown():
    block = prosegur() | {"left": [{"line": "associates", "amount": None},
                                   {"line": "financial", "amount": "47272000"}]}
    assert left_line(block) == "otros activos financieros, 47,3."
    assert NOT_READ in plain(table_of(block)).splitlines()
    block["left"] = block["left"][:1]  # nothing else stays: no empty list, and the sentence all the same
    assert left_line(block) is None and NOT_READ in plain(table_of(block)).splitlines()
    assert NOT_READ not in plain(table_of(prosegur()))


def test_the_gap_of_a_stake_of_no_known_line_says_why():
    block = block_of([own(), TELEFONICA | {"line": "unknown"}], owner={"marketable_current": 172_812_000})
    text = table_of(block)
    [why] = reasons_of(text, "Más deuda")
    assert ("no se sabe si una participación está entre los activos que ya se restan como liquidez, y se "
            "restaría dos veces") in why


# ---- the closing lines say no more than is so -------------------------------------------------


def methods_line(**by_method):
    given = {"market": "0", "appraised": "0", "stated": "0"} | by_method
    text = table_of(prosegur() | {"by_method": given})
    return next((line for line in text.splitlines() if line.startswith("- De las partes")), None)


@pytest.mark.parametrize(("given", "said"), [
    (dict(market="1"), "- De las partes, el 100 % se valora con precio de mercado."),
    (dict(appraised="0.4", stated="0.6"), "- De las partes, el 40 % se valora con tasación y el 60 % con "
                                          "valor declarado por la empresa."),
    (dict(market="0.5", appraised="0.3", stated="0.2"),
     "- De las partes, el 50 % se valora con precio de mercado y el 30 % con tasación; el 20 % con valor "
     "declarado por la empresa."),
    (dict(market="0.9996", appraised="0.0004"), "- De las partes, más del 99,9 % se valora con precio de "
                                                "mercado y menos del 0,1 % con tasación."),
    # whole percentages that would not add up to 100 take one decimal
    (dict(market="0.335", appraised="0.335", stated="0.33"),
     "- De las partes, el 33,5 % se valora con precio de mercado y el 33,5 % con tasación; el 33,0 % con "
     "valor declarado por la empresa.")])
def test_the_line_of_the_methods(given, said):
    assert methods_line(**given) == said


@pytest.mark.parametrize(("value", "book", "said"), [
    ("100000000", "100000000", None),
    ("100000000", "100040000", None),
    ("150000000", "100000000",
     "- No se descuentan los impuestos de vender: la diferencia entre valor y libros es de 50,0 M EUR, "
     "y al vender podría haber que pagar impuestos sobre ella."),
    ("100000000", "112300000",
      "- El valor de las partes queda 12,3 M EUR por debajo de su importe en libros.")])
def test_the_line_of_value_against_books(value, book, said):
    block = prosegur()
    block["rows"] |= {"parts_value": block["rows"]["parts_value"] | {"value": value},
                      "parts_book": block["rows"]["parts_book"] | {"value": book}}
    lines = [line for line in table_of(block).splitlines()
             if "impuestos" in line or "por debajo de su importe" in line]
    assert lines == ([] if said is None else [said])


SUM_LINE = ("- La suma es el valor de las partes, menos la deuda neta y los minoritarios, más el resto a su "
            "valor en libros.")


def test_a_table_with_a_discount_says_what_the_sum_is():
    assert SUM_LINE in table_of(world(), "Group")
    assert "La suma es" not in table_of(prosegur())


def test_without_a_total_the_parts_of_another_class_are_named():
    a = part("A", 30_000_000, carrying=30_000_000, ident=2, other_class="B shares")
    b = part("B", 30_000_000, carrying=30_000_000, ident=5, other_class="B shares")
    abroad = part("Abroad", 5_000_000, carrying=1_000_000, ident=3, currency="USD", other_class="B shares")
    assert "descansa en el precio" not in table_of(block_of([own(), TELEFONICA, abroad]))
    text = table_of(block_of([own(), a, abroad]))
    assert "- El valor de A descansa en el precio de otra clase de acción." in text
    text = table_of(block_of([own(), a, b, abroad]))
    assert "- El valor de A y B descansa en el precio de otra clase de acción." in text


@pytest.mark.parametrize(("currency", "price", "said"), [
    ("KRW", "71500", "71.500 KRW"), ("JPY", "3150", "3.150 JPY"), ("JPY", "3150.5", "3.150,5 JPY"),
    ("SEK", "245", "245,00 SEK")])
def test_a_price_of_a_currency_with_no_decimals_has_none(currency, price, said):
    block = prosegur() | {"own_price": price, "own_currency": currency}
    assert f"| Precio de cierre, {said} |" in table_of(block)


def test_a_market_value_recorded_by_its_amount_says_so():
    text = table_of(block_of([own(amounts={}), TELEFONICA]))
    assert "| Telefónica (0,87 %) | Valor a precio de cierre |" in text
    assert "| Capitalización de Prosegur | Valor a precio de cierre |" in text


def test_the_footnotes_count_the_years_from_the_first_stored_one():
    block = prosegur()
    block["rows"]["profit"] = block["rows"]["profit"] | {
        "value": None, "reason": "insufficient_history:ebit@2023"}
    analysis = {"company": "Prosegur", "fiscal_years": [2025], "history": {"first_year": 2021},
                "parts": block}
    text = parts_tables(analysis)["sum_of_parts"]
    assert "no están guardadas todas las líneas de 2023: la historia guardada es más corta" in text


HOLDING_SENTENCE = "El descuento de una sociedad de cartera puede durar siempre."


def test_the_holding_discount_is_spoken_of_only_beside_a_discount():
    assert HOLDING_SENTENCE not in table_of(prosegur())
    assert HOLDING_SENTENCE in table_of(world())


def test_a_line_counted_as_zero_says_which_way_the_net_debt_would_move():
    text = table_of(prosegur(owner={"marketable_current": None}))
    [said] = [note_ for note_ in footnotes(text).values() if "no etiquetan" in note_]
    assert f"«{name_es('marketable_current')}»" in said and said.endswith("la deuda neta podría ser distinta")
    assert "tratada como 0" not in text  # «distinta»: the subsidiary tags no deposits either


@pytest.mark.parametrize(("lines", "end"), [
    (["marketable_current"], "aquí cuenta como 0, y la deuda neta podría ser menor"),
    (["st_debt"], "aquí cuenta como 0, y la deuda neta podría ser mayor"),
    (["minorities_bs", "temporary_equity"], "aquí cuentan como 0, y la deuda neta podría ser mayor"),
    (["st_debt", "marketable_current"], "aquí cuentan como 0, y la deuda neta podría ser distinta"),
    (["ebit"], "aquí cuenta como 0")])
def test_the_words_of_a_zero_of_the_parts(lines, end):
    said = _parts_zero_note(lines)
    assert said.startswith("las cuentas no etiquetan «") and said.endswith(end)
