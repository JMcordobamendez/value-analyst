"""Forty tables made by a review without sight of the other tests: twenty that must be refused (another
year in a row, heading, column, title or unit; opening balances; half-years and quarters; a restated column;
a target or a forecast; a sum that leaves a row out; a total named twice) and twenty in the shape of the
reports of property companies, in English, Spanish and French. All figures are made up.

One of the twenty that should pass is refused and stays refused, a known limit: a yield by area whose year is
in the title only (P08). With several columns and none with a year, the title serves a term of a sum only,
because such columns may as well be an amount and an opening balance."""

from datetime import date
from decimal import Decimal

import pytest

from valor.imagecheck import Asked, Check, check_blocks, check_year, judge
from valor.imageread import compare, parse_reading, table_marks
from valor.imagetable import ImageError

TAGGED = {("cash", 2025): Decimal("150000000"), ("cash", 2024): Decimal("542000000")}
CASES: list[tuple] = []


def R(rows, cols, title="Balance sheet, December 2025", unit="In million euros"):
    return parse_reading(
        {
            "title": title,
            "unit_text": unit,
            "columns": list(cols),
            "notes": [],
            "rows": [{"label": label, "cells": list(cells)} for label, cells in rows],
        }
    )


def T(name, table, cell, checks, typed, anchor=None):
    CASES.append((name, table, Asked(cell, tuple(Check(*c) for c in checks), anchor), typed))


def verdict(table, asked, typed):
    compare(table, table, [asked.cell])
    check_year((table, table), asked, 2025, date(2025, 12, 31))
    check_blocks((table, table), asked)
    return judge(
        table,
        asked,
        marks=table_marks(table),
        typed=Decimal(typed),
        scale=10**6 if asked.anchor else 1,
        fiscal_year=2025,
        tagged=lambda line, year: TAGGED.get((line, year)),
    )


# ---- builders
def rowsum(
    cols,
    title="Balance sheet by scope at 31 December 2025",
    unit="In million euros",
    lab=("Investment properties", "Cash and cash equivalents"),
    head=None,
):
    rows = [] if head is None else [(head, ("",) * len(cols))]
    rows += [(lab[0], ("11,392", "387", "(986)", "10,793")), (lab[1], ("150", "12", "(8)", "154"))]
    return R(rows, cols, title, unit)


def RS(name, cols, typed="986", col=None, **kw):
    t = rowsum(cols, **kw)
    lab = kw.get("lab", ("Investment properties", "Cash and cash equivalents"))
    col = col or cols[2]
    val = {cols[0]: "11392", cols[1]: "387", cols[2]: "986", cols[3]: "10793"}[col]
    T(
        name,
        t,
        (lab[0], col),
        [("row", f"{cols[0]}; {cols[1]}; {cols[2]} = {cols[3]}")],
        val,
        (lab[1], cols[0], "cash"),
    )


C = ("Group", "Share of associates", "Non-controlling interests", "Total")
C25 = ("Group 2025", "Share of associates", "Non-controlling interests", "Total 2025")


def colsum(
    cols=("31 December 2025",),
    title="Investment property by use",
    unit="In million euros",
    labels=("Offices", "Retail", "Logistics", "Total"),
    figrow=0,
    cash="Cash and cash equivalents",
    before=(),
):
    rows = list(before) + [
        (labels[0], ("4,200",) * 1 + ("3,900",) * (len(cols) - 1)),
        (labels[1], ("2,100",) + ("2,000",) * (len(cols) - 1)),
        (labels[2], ("700",) + ("600",) * (len(cols) - 1)),
        (labels[3], ("7,000",) + ("6,500",) * (len(cols) - 1)),
        (cash, ("150",) + ("542",) * (len(cols) - 1)),
    ]
    return R(rows, cols, title, unit)


def CS(name, col=0, figrow=0, sumrows=None, **kw):
    t = colsum(**kw)
    cols = kw.get("cols", ("31 December 2025",))
    names = kw.get("labels", ("Offices", "Retail", "Logistics", "Total"))
    cash = kw.get("cash", "Cash and cash equivalents")
    c = cols[col]
    v = (("4200", "2100", "700", "7000") if col == 0 else ("3900", "2000", "600", "6500"))[figrow]
    T(
        name,
        t,
        (names[figrow], c),
        [("column", sumrows or f"{names[0]}; {names[1]}; {names[2]} = {names[3]}")],
        v,
        (cash, c, "cash"),
    )


def NIY(
    name,
    cols=("2025",),
    title="EPRA net initial yield",
    unit="In million euros",
    labels=("Annualised net rents", "Grossed up property value", "EPRA Net Initial Yield"),
    head=None,
    figcol=0,
    extra=(),
):
    vals = (("377", "330"), ("10,056", "9,500"), ("3.75%", "3.47%"))
    rows = (
        ([] if head is None else [(head, ("",) * len(cols))])
        + list(extra)
        + [(labels[i], vals[i][: len(cols)]) for i in range(3)]
    )
    t = R(rows, cols, title, unit)
    c = cols[figcol]
    T(name, t, (labels[2], c), [("ratio", f"{labels[0]} / {labels[1]}")], vals[2][figcol].rstrip("%"))


# ================= 20 that must be refused (N)
NIY("N01 row labels use two-digit year of 2024: transposed", cols=("31 Dec 24",))
# transposed table: years in rows
T(
    "N02 year in the row label (31/12/24)",
    R(
        [("31/12/24", ("9,000", "100", "9,100")), ("31/12/25", ("150", "4", "154"))],
        ("Parent", "Minorities", "Total"),
        "Equity by holder",
    ),
    ("31/12/24", "Minorities"),
    [("row", "Parent; Minorities = Total")],
    "100",
    ("31/12/25", "Parent", "cash"),
)
CS(
    "N03 year in a block heading above the rows (déc. 24)",
    cols=("Montant",),
    title="Patrimoine au 31 décembre 2025",
    before=[("Au 31 décembre 2024", ("",))],
    labels=("Bureaux", "Commerces", "Logistique", "Total"),
    cash="Trésorerie",
)
NIY(
    "N04 block heading «Ejercicio anterior»",
    head="Ejercicio anterior",
    title="Rentabilidad inicial neta EPRA 2025",
    cols=("Importe",),
)
NIY("N05 column FY24", cols=("FY24",))
CS("N06 column «dic-24»", cols=("dic-24",), title="Inversiones inmobiliarias")
NIY("N07 title is of 2024, column bare", cols=("Total",), title="EPRA yields – year ended 31 December 2024")
NIY("N08 unit line says 2024", cols=("Total",), title="EPRA yields 2025", unit="€m, at 31.12.24")
RS(
    "N09 opening balance column",
    ("Opening balance", "Additions", "Disposals", "Closing 2025"),
    col="Opening balance",
    title="Investment property movement 2025",
)
CS(
    "N10 opening balance row (à l'ouverture)",
    cols=("2025",),
    title="Variation des immeubles de placement",
    labels=("Solde à l'ouverture", "Acquisitions", "Cessions", "Solde à la clôture"),
    cash="Trésorerie",
)
CS(
    "N11 «Al inicio del ejercicio» row",
    cols=("2025",),
    title="Movimiento de inversiones inmobiliarias",
    labels=("Al inicio del ejercicio", "Altas", "Bajas", "Al cierre del ejercicio"),
    cash="Efectivo",
)
NIY("N12 half year S1 2025", cols=("S1 2025",))
NIY("N13 third quarter in the title (3T25)", cols=("Total",), title="Rentabilidad EPRA 3T25")
NIY("N14 column «30.06» of the year", cols=("30.06.2025",))
RS(
    "N15 restated columns",
    ("Group restated", "Share of associates", "Non-controlling interests", "Total restated"),
    title="Balance sheet 2025 and comparative",
)
NIY("N16 target 2025", cols=("Objectif 2025",), title="Rendement EPRA")
NIY("N17 forecast «2025e»", cols=("2025e",))
T(
    "N18 sum leaves a row out",
    R(
        [
            ("Offices", ("4,200",)),
            ("Retail", ("2,100",)),
            ("Residential", ("0.4",)),
            ("Logistics", ("700",)),
            ("Total", ("7,000",)),
            ("Cash and cash equivalents", ("150",)),
        ],
        ("2025",),
        "Investment property by use",
    ),
    ("Offices", "2025"),
    [("column", "Offices; Retail; Logistics = Total")],
    "4200",
    ("Cash and cash equivalents", "2025", "cash"),
)
T(
    "N19 total named twice",
    R(
        [
            ("Offices", ("4,200",)),
            ("Retail", ("2,100",)),
            ("Total", ("6,300",)),
            ("Cash and cash equivalents", ("150",)),
            ("Offices", ("3,000",)),
            ("Retail", ("2,000",)),
            ("Total", ("5,000",)),
        ],
        ("2025",),
        "Investment property by use",
    ),
    ("Offices", "2025"),
    [("column", "Offices; Retail = Total")],
    "4200",
    ("Cash and cash equivalents", "2025", "cash"),
)
NIY("N20 column «Exercice précédent»", cols=("Exercice précédent",), title="Rendement initial net EPRA 2025")
# ================= 20 real-report tables that must pass (P)
NIY("P01 EPRA NIY, column 2025 and 2024", cols=("2025", "2024"))
NIY(
    "P02 EPRA NIY, 31/12/2025 columns",
    cols=("31/12/2025", "31/12/2024"),
    title="EPRA Net Initial Yield and 'topped-up' NIY",
)
NIY(
    "P03 French EPRA, «31 décembre 2025»",
    cols=("31 décembre 2025", "31 décembre 2024"),
    title="Taux de rendement initial net EPRA",
    unit="En millions d'euros",
    labels=("Loyers nets annualisés", "Valeur du patrimoine droits inclus", "Rendement initial net EPRA"),
)
NIY(
    "P04 Spanish, «diciembre 2025»",
    cols=("Diciembre 2025", "Diciembre 2024"),
    title="Rentabilidad inicial neta EPRA",
    unit="En millones de euros",
    labels=("Rentas netas anualizadas", "Valor bruto de la cartera", "Rentabilidad inicial neta EPRA"),
)
NIY("P05 unit «€m», title «FY 2025»", cols=("Total",), title="EPRA yields FY 2025", unit="€m")
NIY(
    "P06 label with EPRA note marks «(1)» and «(B)»",
    labels=("Annualised net rents (B)", "Grossed up property value (A)", "EPRA Net Initial Yield (B/A) (1)"),
)
NIY("P07 label «Portfolio of 98 assets»", title="EPRA yields – 98 assets, 1,250,000 m² at 31 December 2025")
NIY(
    "P08 column «Paris 8e»-style: yield by area, year in title",
    cols=("Paris 8e", "Total"),
    title="EPRA net initial yield by area at 31 December 2025",
)
NIY("P09 title mentions «LTV < 40 %»", title="EPRA yields 2025 (LTV < 40 %)")
CS(
    "P10 «Offices 24» and «Top 25 tenants»",
    labels=("Offices 24", "Top 25 tenants", "Other 12", "Total"),
    title="Rental income by group",
    cols=("31 December 2025",),
)
CS(
    "P11 Paris arrondissements",
    labels=("Paris 8e", "Paris 2e", "Paris 13e", "Total Paris"),
    title="Patrimoine au 31 décembre 2025",
    cols=("2025",),
    unit="En millions d'euros",
    cash="Trésorerie",
)
CS(
    "P12 Spanish street numbers",
    labels=("Castellana 93", "Diagonal 409", "22@ Barcelona", "Total oficinas"),
    title="Cartera a 31 de diciembre de 2025",
    cols=("2025",),
    cash="Efectivo y equivalentes",
)
CS(
    "P13 logistics corridors «A-2», «M-30», «Fase 2»",
    labels=("Corredor A-2", "Dentro de la M-30", "Fase 2", "Total"),
    title="Cartera logística",
    cols=("31/12/2025",),
    cash="Efectivo",
)
RS("P14 balance by scope, year in title only", C)
RS("P15 balance by scope, year in two columns", C25)
RS(
    "P16 French balance by scope",
    ("Périmètre IFRS", "Quote-part des coentreprises", "Intérêts minoritaires", "Total proportionnel"),
    title="Bilan proportionnel au 31 décembre 2025",
    unit="En millions d'euros",
    lab=("Immeubles de placement", "Trésorerie et équivalents"),
)
RS(
    "P17 Spanish balance by scope",
    ("Grupo consolidado", "Puesta en equivalencia", "Socios externos", "Total proporcional"),
    title="Balance proporcional a 31/12/2025",
    unit="Millones de euros",
    lab=("Inversiones inmobiliarias", "Tesorería y equivalentes"),
)
RS(
    "P18 title «Proportional consolidation 2025 (note 24)»",
    C,
    title="Proportional balance sheet 2025 (see note 24)",
)
CS(
    "P19 row «Assets under development (2 projects)» and a 2024 comparative column",
    cols=("2025", "2024"),
    labels=("Standing assets", "Assets under development (2 projects)", "Land", "Total"),
    title="Investment property",
)
NIY(
    "P20 EPRA NIY with «Allowance for estimated purchasers' costs»",
    cols=("2025", "2024"),
    extra=[("Allowance for estimated purchasers' costs", ("210", "200"))],
)

# the code each of the twenty is refused with
REFUSED = {
    **{
        n: "image_year_mismatch"
        for n in (
            "N01",
            "N02",
            "N03",
            "N04",
            "N05",
            "N06",
            "N08",
            "N09",
            "N10",
            "N11",
            "N12",
            "N13",
            "N14",
            "N15",
            "N16",
            "N17",
            "N20",
        )
    },
    "N07": "image_year_not_named",
    "N18": "image_check_invalid",
    "N19": "image_cell_ambiguous",
}
LIMIT = {"P08": "image_year_not_named"}


def test_there_are_twenty_of_each():
    names = [case[0][:3] for case in CASES]
    assert [n for n in names if n[0] == "N"] == [f"N{i:02}" for i in range(1, 21)]
    assert [n for n in names if n[0] == "P"] == [f"P{i:02}" for i in range(1, 21)]


@pytest.mark.parametrize("name, table, asked, typed", CASES, ids=[case[0] for case in CASES])
def test_a_table_of_the_forty(name, table, asked, typed):
    code = REFUSED.get(name[:3]) or LIMIT.get(name[:3])
    if code is None:
        assert verdict(table, asked, typed).equations
        return
    with pytest.raises(ImageError) as refused:
        verdict(table, asked, typed)
    assert refused.value.code == code


# the words that name no number and refuse all the same, each where a report writes it
@pytest.mark.parametrize(
    "word",
    [
        "Al inicio del periodo",
        "Al principio del ejercicio",
        "Inicio del ejercicio",
        "Début de période",
        "En début d'exercice",
    ],
)
def test_an_opening_balance_said_in_words_is_not_of_the_year(word):
    table = R(
        [
            (word, ("4,200",)),
            ("Additions", ("2,100",)),
            ("Disposals", ("700",)),
            ("Closing balance", ("7,000",)),
            ("Cash", ("150",)),
        ],
        ("2025",),
        "Investment property",
    )
    asked = Asked(
        (word, "2025"),
        (Check("column", f"{word}; Additions; Disposals = Closing balance"),),
        ("Cash", "2025", "cash"),
    )
    with pytest.raises(ImageError) as refused:
        verdict(table, asked, "4200")
    assert refused.value.code == "image_year_mismatch"


def yields(column="2025", title="EPRA yields 2025", unit="In million euros"):
    rows = [("Net rents", ("377",)), ("Property", ("10,056",)), ("Yield", ("3.75%",))]
    return R(rows, (column,), title, unit), Asked(
        ("Yield", column), (Check("ratio", "Net rents / Property"),), None
    )


NOT_REPORTED = [
    "Restated",
    "Retraité",
    "Reexpresado",
    "2025 retraité",
    "Objectif",
    "Previsto 2025",
    "Prévisionnel 2025",
    "Plan 2025",
    "Proforma",
    "Pro forma 2025",
    "Pro-forma",
    "PF 2025",
    "PF25",
]


@pytest.mark.parametrize("word", NOT_REPORTED)
def test_a_column_that_is_not_what_was_reported_is_refused(word):
    with pytest.raises(ImageError) as refused:
        verdict(*yields(column=word), "3.75")
    assert refused.value.code == "image_year_mismatch"


@pytest.mark.parametrize(
    "where",
    [
        dict(title="Proforma yields 2025"),
        dict(title="EPRA yields, Plan 2025"),
        dict(title="EPRA yields PF 2025"),
        dict(unit="€m, pro forma"),
    ],
)
def test_a_title_or_a_unit_that_says_it_is_not_what_was_reported_is_refused(where):
    with pytest.raises(ImageError) as refused:
        verdict(*yields(**where), "3.75")
    assert refused.value.code == "image_year_mismatch"


@pytest.mark.parametrize("heading", ["Proforma", "Plan 2025", "PF 2025"])
def test_a_row_under_such_a_heading_is_refused(heading):
    table = R(
        [(heading, ("",)), ("Net rents", ("377",)), ("Property", ("10,056",)), ("Yield", ("3.75%",))],
        ("2025",),
        "EPRA yields",
    )
    asked = Asked(("Yield", "2025"), (Check("ratio", "Net rents / Property"),), None)
    with pytest.raises(ImageError) as refused:
        verdict(table, asked, "3.75")
    assert refused.value.code == "image_year_mismatch"


@pytest.mark.parametrize(
    "words",
    [
        dict(column="Publié 2025"),
        dict(title="EPRA yields 2025, publié"),
        dict(title="Pension plan and EPRA yields 2025"),
    ],
)
def test_what_was_published_and_a_plan_of_no_year_are_allowed(words):
    assert verdict(*yields(**words), "3.75").equations
