"""Thirty tables with their verdicts (fifteen that must not get in and fifteen of a real report's shape),
and the ways a year is written short. Every figure is made up."""

from datetime import date
from decimal import Decimal as D

import pytest

from valor.imagecheck import Asked, Check, check_blocks, check_year, judge
from valor.imageread import parse_reading, table_marks
from valor.imagetable import ImageError

CLOSE = date(2025, 12, 31)
TAG = {("cash", 2025): D("150000000"), ("cash", 2024): D("120000000")}


def R(rows, cols, title, unit=""):
    return parse_reading(
        {
            "title": title,
            "unit_text": unit,
            "columns": cols,
            "notes": [],
            "rows": [{"label": label, "cells": cells} for label, cells in rows],
        }
    )


def run(t, cell, checks, typed, anchor=None, scale=1, tagged=None):
    """``IN <value>`` or ``OUT <code>``."""
    want = Asked(cell, tuple(checks), anchor)
    try:
        check_year((t, t), want, 2025, CLOSE)
        check_blocks((t, t), want)
        found = judge(
            t,
            want,
            marks=table_marks(t),
            typed=D(typed),
            scale=scale,
            fiscal_year=2025,
            tagged=lambda line, year: (tagged or {}).get((line, year)),
        )
        return "IN " + str(found.value)
    except ImageError as exc:
        return "OUT " + exc.code


def ratio(a, b):
    return Check("ratio", f"{a} / {b}")


def col(spec):
    return Check("column", spec)


def row(spec):
    return Check("row", spec)


def thirty():
    """(verdicts of the tables to refuse, verdicts of the tables to pass)."""
    NO, OK = {}, {}

    def blocks(a, b):
        return R(
            [
                ("Net rents " + a, ["377"]),
                ("Property " + a, ["10,056"]),
                ("Yield " + a, ["3.75%"]),
                ("Net rents " + b, ["400"]),
                ("Property " + b, ["10,000"]),
                ("Yield " + b, ["4.00%"]),
            ],
            ["Portfolio"],
            "EPRA yields, December 2025",
            "In million euros",
        )

    def y(t, a):
        return run(t, ("Yield " + a, "Portfolio"), [ratio("Net rents " + a, "Property " + a)], "3.75")

    NO["N01 rows dated 31-12-24 (yield)"] = y(blocks("31-12-24", "31-12-25"), "31-12-24")
    minor = R(
        [
            ("Owners' property 31-12-24", ["9,000"]),
            ("Minority property 31-12-24", ["986"]),
            ("Total property 31-12-24", ["9,986"]),
            ("Cash 31-12-25", ["150"]),
        ],
        ["€m"],
        "Property by owner, December 2025",
        "In million euros",
    )
    NO["N02 rows 31-12-24 (minority, anchor 2025)"] = run(
        minor,
        ("Minority property 31-12-24", "€m"),
        [col("Owners' property 31-12-24; Minority property 31-12-24 = Total property 31-12-24")],
        "986",
        ("Cash 31-12-25", "€m", "cash"),
        10**6,
        TAG,
    )
    one = R(
        [("Net rents", ["377"]), ("Property", ["10,056"]), ("Yield", ["3.75%"])],
        ["FY-24"],
        "EPRA yields, annual report 2025",
    )
    NO["N03 only column FY-24, title 2025"] = run(
        one, ("Yield", "FY-24"), [ratio("Net rents", "Property")], "3.75"
    )
    NO["N04 rows 31/Dec/24"] = y(blocks("31/Dec/24", "31/Dec/25"), "31/Dec/24")
    NO["N05 rows 31 Dec 24"] = y(blocks("31 Dec 24", "31 Dec 25"), "31 Dec 24")
    NO["N06 rows 12/24"] = y(blocks("12/24", "12/25"), "12/24")

    def two(cols, title="EPRA yields", unit=""):
        return R(
            [("Net rents", ["377", "330"]), ("Property", ["10,056", "9,500"]), ("Yield", ["3.75%", "3.47%"])],
            cols,
            title,
            unit,
        )

    NO["N07 column of 2024"] = run(
        two(["2025", "2024"]), ("Yield", "2024"), [ratio("Net rents", "Property")], "3.47"
    )
    op = R(
        [("Property", ["986", "14", "1,000"]), ("Cash", ["120", "30", "150"])],
        ["Opening balance", "Movements", "2025"],
        "Property roll-forward 2025",
        "€m",
    )
    NO["N08 opening balance column"] = run(
        op,
        ("Property", "Opening balance"),
        [row("Opening balance; Movements = 2025")],
        "986",
        ("Cash", "2025", "cash"),
        10**6,
        TAG,
    )
    tot = R(
        [
            ("Paris", ["100"]),
            ("Madrid", ["5"]),
            ("Berlin", ["200"]),
            ("Total (1)", ["305"]),
            ("Total (2)", ["300"]),
        ],
        ["2025"],
        "Portfolio 2025",
        "€m",
    )
    NO["N09 two totals, a city skipped"] = run(tot, ("Paris", "2025"), [col("Paris; Berlin = Total")], "100")
    NO["N10 unit says December 2024"] = run(
        R(
            [("Net rents", ["377"]), ("Property", ["10,056"]), ("Yield", ["3.75%"])],
            ["Amount"],
            "Yields 2025",
            "€m at 31 December 2024",
        ),
        ("Yield", "Amount"),
        [ratio("Net rents", "Property")],
        "3.75",
    )
    NO["N11 title H1 2025"] = run(
        two(["2025", "2024"], "EPRA yields H1 2025"),
        ("Yield", "2025"),
        [ratio("Net rents", "Property")],
        "3.75",
    )
    NO["N12 forecast column 2025E"] = run(
        two(["2025E", "2024"]), ("Yield", "2025E"), [ratio("Net rents", "Property")], "3.75"
    )
    bal = R(
        [("Property", ["11,392", "387", "(986)", "10,739"]), ("Cash", ["150", "12", "(8)", "154"])],
        ["Group 2025", "Associates", "Minorities", "Combined 2025"],
        "Balance sheet",
        "€m",
    )
    CH = row("Group 2025; Associates; Minorities = Combined 2025")
    NO["N13 a digit misread, sum off"] = run(
        bal, ("Property", "Minorities"), [CH], "986", ("Cash", "Group 2025", "cash"), 10**6, TAG
    )
    good = R(
        [("Property", ["11,392", "387", "(986)", "10,793"]), ("Cash", ["150", "12", "(8)", "154"])],
        ["Group 2025", "Associates", "Minorities", "Combined 2025"],
        "Balance sheet",
        "€m",
    )
    NO["N14 anchor same both years"] = run(
        good,
        ("Property", "Minorities"),
        [CH],
        "986",
        ("Cash", "Group 2025", "cash"),
        10**6,
        {("cash", 2025): D("150000000"), ("cash", 2024): D("150200000")},
    )
    NO["N15 block headed December 2024"] = run(
        R(
            [("December 2024", [""]), ("Net rents", ["377"]), ("Property", ["10,056"]), ("Yield", ["3.75%"])],
            ["Amount"],
            "EPRA yields, December 2025",
        ),
        ("Yield", "Amount"),
        [ratio("Net rents", "Property")],
        "3.75",
    )

    # ---- must pass
    def epra(cols, extra=None, title="EPRA Net Initial Yield", unit="£m"):
        rows = [
            ("Investment property – wholly owned", ["9,120", "8,800"]),
            ("Less: developments", ["(410)", "(380)"]),
            ("Completed property portfolio", ["8,710", "8,420"]),
            ("Allowance for estimated purchasers' costs", ["592", "573"]),
            ("Gross up completed property portfolio valuation (B)", ["9,302", "8,993"]),
            ("Annualised cash passing rental income", ["402", "371"]),
            ("Property outgoings", ["(12)", "(11)"]),
            ("Annualised net rents (A)", ["390", "360"]),
            ("Rent-free periods (including pre-lets)", ["31", "29"]),
            ("Topped-up net annualised rent (C)", ["421", "389"]),
            ("EPRA NIY (A/B)", ["4.19%", "4.00%"]),
            ("EPRA 'topped-up' NIY (C/B)", ["4.53%", "4.33%"]),
        ]
        if extra:
            rows = [(name, c + [extra[n % len(extra)]]) for n, (name, c) in enumerate(rows)]
            cols = cols + ["% change"]
        return R(rows, cols, title, unit)

    def E(t, c, typed="4.19"):
        return run(
            t,
            ("EPRA NIY (A/B)", c),
            [ratio("Annualised net rents (A)", "Gross up completed property portfolio valuation (B)")],
            typed,
        )

    OK["P01 EPRA, dd/mm/yyyy columns"] = E(epra(["31/12/2025", "31/12/2024"]), "31/12/2025")
    OK["P02 EPRA with % change column"] = E(epra(["2025", "2024"], ["3.6%", "n.s.", "-"]), "2025")
    OK["P03 EPRA, Dec-25 columns"] = E(epra(["Dec-25", "Dec-24"]), "Dec-25")
    OK["P04 EPRA, FY2025 columns"] = E(epra(["FY2025", "FY2024"]), "FY2025")
    OK["P05 EPRA, published date in title"] = E(
        epra(["31 December 2025", "31 December 2024"], title="EPRA NIY (published 12 February 2026)"),
        "31 December 2025",
    )
    es = R(
        [
            ("Inversiones inmobiliarias", ["10.400", "9.900"]),
            ("Costes de adquisición estimados", ["260", "248"]),
            ("Valor bruto de la cartera (B)", ["10.660", "10.148"]),
            ("Rentas netas anualizadas (A)", ["439", "401"]),
            ("Rentabilidad inicial neta EPRA", ["4,12%", "3,95%"]),
        ],
        ["2025", "2024"],
        "Rentabilidad EPRA",
        "En millones de euros",
    )
    OK["P06 Spanish, comma decimals"] = run(
        es,
        ("Rentabilidad inicial neta EPRA", "2025"),
        [ratio("Rentas netas anualizadas (A)", "Valor bruto de la cartera (B)")],
        "4.12",
    )
    fr = R(
        [
            ("Loyers nets annualisés", ["212,4", "198,0"]),
            ("Valeur du patrimoine droits inclus", ["4 850,0", "4 610,0"]),
            ("Taux de rendement initial net EPRA", ["4,4%", "4,3%"]),
        ],
        ["31.12.2025", "31.12.2024"],
        "Rendements EPRA",
        "M€",
    )
    OK["P07 French, blank thousands"] = run(
        fr,
        ("Taux de rendement initial net EPRA", "31.12.2025"),
        [ratio("Loyers nets annualisés", "Valeur du patrimoine droits inclus")],
        "4.4",
    )
    sec = R(
        [
            ("Annualised net rents", ["180", "210", "390"]),
            ("Grossed up property", ["4,000", "5,302", "9,302"]),
            ("EPRA NIY", ["4.50%", "3.96%", "4.19%"]),
        ],
        ["Offices", "Retail", "Total"],
        "EPRA NIY at 31 December 2025",
        "£m",
    )
    OK["P08 by sector, year in title only"] = run(
        sec, ("EPRA NIY", "Total"), [ratio("Annualised net rents", "Grossed up property")], "4.19"
    )
    city = R(
        [
            ("Net rents", ["96", "54"]),
            ("Gross value", ["2,400", "1,200"]),
            ("Net initial yield", ["4.0%", "4.5%"]),
        ],
        ["Paris", "Madrid"],
        "Yields by city, 2025",
        "€m",
    )
    OK["P09 by city, year in title only"] = run(
        city, ("Net initial yield", "Madrid"), [ratio("Net rents", "Gross value")], "4.5"
    )
    nd = R(
        [("Net rents", ["377", "n.d."]), ("Property", ["10,056", "n.d."]), ("Yield", ["3.75%", "n.d."])],
        ["2025", "2024"],
        "Yields",
        "€m",
    )
    OK["P10 comparative column n.d."] = run(nd, ("Yield", "2025"), [ratio("Net rents", "Property")], "3.75")
    CASH = ("Cash", "Group 2025", "cash")
    OK["P11 minorities across columns"] = run(good, ("Property", "Minorities"), [CH], "986", CASH, 10**6, TAG)
    jv = R(
        [
            ("Investment properties", ["23,110", "1,204", "(2,315)", "21,999"]),
            ("Cash and cash equivalents", ["150", "-", "(8)", "142"]),
            ("Borrowings", ["(8,400)", "(310)", "402", "(8,308)"]),
        ],
        ["IFRS", "Share of joint ventures", "Non-controlling interests", "EPRA proportionate"],
        "Proportionate balance sheet at 31 December 2025",
        "€ million",
    )
    OK["P12 NCI, year in title, anchor"] = run(
        jv,
        ("Investment properties", "Non-controlling interests"),
        [row("IFRS; Share of joint ventures; Non-controlling interests = EPRA proportionate")],
        "2315",
        ("Cash and cash equivalents", "IFRS", "cash"),
        10**6,
        TAG,
    )
    down = R(
        [
            ("Group share", ["9,014", "8,700"]),
            ("Minority interests", ["986", "900"]),
            ("Total portfolio", ["10,000", "9,600"]),
            ("Cash", ["150", "120"]),
        ],
        ["31 December 2025", "31 December 2024"],
        "Portfolio by ownership",
        "€m",
    )
    OK["P13 minorities down a column"] = run(
        down,
        ("Minority interests", "31 December 2025"),
        [col("Group share; Minority interests = Total portfolio")],
        "986",
        ("Cash", "31 December 2025", "cash"),
        10**6,
        TAG,
    )
    OK["P14 'and outlook' in title"] = run(
        two(["2025", "2024"], "2025 yields and outlook", "€m"),
        ("Yield", "2025"),
        [ratio("Net rents", "Property")],
        "3.75",
    )
    note = R(
        [
            ("Net annualised rents (1)", ["377", "330"]),
            ("Portfolio value incl. duties (2)", ["10,056", "9,500"]),
            ("EPRA Net Initial Yield", ["3.75% (3)", "3.47%"]),
        ],
        ["2025", "2024"],
        "EPRA yields (in %)",
        "In € million",
    )
    OK["P15 note marks"] = run(
        note,
        ("EPRA Net Initial Yield", "2025"),
        [ratio("Net annualised rents", "Portfolio value incl. duties")],
        "3.75",
    )
    return NO, OK


# the verdict of each: the four that got in as 2025 are refused; a yield by city or sector with the year in
# the title alone stays out (docs/PENDIENTES.md); P12 names an anchor that does not decide the decimal mark
WANTED = {
    "N01": "OUT image_year_mismatch",
    "N02": "OUT image_year_mismatch",
    "N03": "OUT image_year_mismatch",
    "N04": "OUT image_year_mismatch",
    "N05": "OUT image_year_mismatch",
    "N06": "OUT image_year_mismatch",
    "N07": "OUT image_year_mismatch",
    "N08": "OUT image_year_mismatch",
    "N09": "OUT image_cell_ambiguous",
    "N10": "OUT image_year_mismatch",
    "N11": "OUT image_year_mismatch",
    "N12": "OUT image_year_mismatch",
    "N13": "OUT image_check_fails",
    "N14": "OUT image_anchor_ambiguous_year",
    "N15": "OUT image_year_mismatch",
    "P01": "IN 4.19",
    "P02": "IN 4.19",
    "P03": "IN 4.19",
    "P04": "IN 4.19",
    "P05": "IN 4.19",
    "P06": "IN 4.12",
    "P07": "IN 4.4",
    "P08": "OUT image_year_not_named",
    "P09": "OUT image_year_not_named",
    "P10": "IN 3.75",
    "P11": "IN 986",
    "P12": "OUT image_figure_two_ways",
    "P13": "IN 986",
    "P14": "IN 3.75",
    "P15": "IN 3.75",
}


def test_thirty_tables_with_their_verdicts():
    no, ok = thirty()
    assert len(no) == len(ok) == 15
    assert {name[:3]: got for name, got in {**no, **ok}.items()} == WANTED


def stacked(before, now="of the period"):
    """A one-column yield table with the two years one over the other: only the row names say which."""
    return R(
        [
            (f"Net rents {before}", ["377"]),
            (f"Property {before}", ["10,056"]),
            (f"Yield {before}", ["3.75%"]),
            (f"Net rents {now}", ["400"]),
            (f"Property {now}", ["10,000"]),
            (f"Yield {now}", ["4.00%"]),
        ],
        ["Portfolio"],
        "EPRA yields, December 2025",
    )


def of(name):
    return run(
        stacked(name),
        (f"Yield {name}", "Portfolio"),
        [ratio(f"Net rents {name}", f"Property {name}")],
        "3.75",
    )


@pytest.mark.parametrize(
    "written",
    [
        "31-12-24",
        "31/12/24",
        "31.12.24",
        "31 12 24",
        "31 - 12 - 24",
        "31-XII-24",
        "31.XII.24",
        "31 XII 24",
        "XII-24",
        "XII/24",
        "31/Dec/24",
        "31-Dec-24",
        "31 Dec 24",
        "31 December, 24",
        "Dec/24",
        "Dec-24",
        "Dec.24",
        "Dec'24",
        "Dec24",
        "December-24",
        "Dez 24",
        "31 Dez 24",
        "31 décembre 24",
        "12/24",
        "12-24",
        "12.24",
        "FY24",
        "FY-24",
        "FY.24",
        "FY 24",
        "FY'24",
        "FY/24",
        "CY24",
        "YE24",
        "YE 24",
        "F24",
        "H2 24",
        "H2-24",
        "2H24",
        "Q4-24",
        "Q4 24",
        "9M24",
        "'24",
        "24A",
        "24E",
        "24F",
        "24/25",
        "Year 24",
        "Ejercicio 24",
        "Exercice 24",
        "31 12 1999",
        "FY99",
        "12 31 24",
        "12.31.24",
        "12/05",
    ],
)
def test_a_year_written_short_in_any_way_is_a_year(written):
    assert of(written).startswith("OUT image_year_")


@pytest.mark.parametrize(
    "written",
    [
        "31-12-25",
        "31 12 25",
        "31.XII.25",
        "31/Dec/25",
        "Dec-25",
        "Dec25",
        "FY-25",
        "YE25",
        "25A",
        "'25",
        "31 December 2025",
        "31 December",
        "December 31, 2025",
        "31/12/2025",
        "31/12",
        "2025-12-31",
        "YE 31/12",
    ],
)
def test_the_year_asked_and_its_close_pass_however_they_are_written(written):
    assert of(written) == "IN 3.75"


@pytest.mark.parametrize("written", ["(24)", "[24]", "²⁴", "Dec 24"])
def test_a_number_that_may_be_a_year_or_a_note_is_refused_and_says_what_to_do(written):
    table = stacked(written)
    want = Asked((f"Yield {written}", "Portfolio"), (), None)
    with pytest.raises(ImageError) as said:
        check_year((table, table), want, 2025, CLOSE)
    assert said.value.code == "image_year_not_named" and "gap" in str(said.value)


@pytest.mark.parametrize(
    "label",
    [
        "Offices 24",
        "Top 25 tenants",
        "22 Bishopsgate",
        "Units let to 18 occupiers",
        "Retail parks (24 assets)",
        "Assets (1)",
        "Portfolio (12)",
        "Ten largest of 31 buildings",
    ],
)
def test_a_number_that_nothing_joins_to_a_date_is_no_year(label):
    assert of(label) == "IN 3.75"


@pytest.mark.parametrize("where", ["column", "title", "unit", "heading", "anchor"])
def test_a_short_year_is_read_wherever_it_stands(where):
    rows = [("Net rents", ["377"]), ("Property", ["10,056"]), ("Yield", ["3.75%"])]
    title, column, unit = "Yields, December 2025", "Portfolio", ""
    if where == "column":
        column = "31-12-24"
    elif where == "title":
        title = "Yields at 31-12-24"
    elif where == "unit":
        unit = "€m at 31-12-24"
    elif where == "heading":
        rows = [("31-12-24", [""]), *rows]
    else:
        rows = [*rows, ("Cash 31-12-24", ["150"])]
    table = R(rows, [column], title, unit)
    anchor = ("Cash 31-12-24", column, "cash") if where == "anchor" else None
    with pytest.raises(ImageError) as said:
        check_year(
            (table, table), Asked(("Yield", column), (ratio("Net rents", "Property"),), anchor), 2025, CLOSE
        )
    assert said.value.code == "image_year_mismatch"


@pytest.mark.parametrize(
    "written",
    [
        "Vorjahr",
        "Vorjahreswert",
        "Vorperiode",
        "Exercice précédent",
        "Année précédente",
        "Exercice antérieur",
        "Balance forward",
        "Balance at start",
        "Initial balance",
        "Solde initial",
        "Last FY",
        "Last financial year",
        "Last period",
        "Year before",
        "Earlier year",
        "Earlier period",
    ],
)
def test_the_words_of_another_year_in_other_languages_and_forms(written):
    assert of(written) == "OUT image_year_mismatch"


@pytest.mark.parametrize("written", ["30 juin 2025", "30. Juni 2025", "30 giugno 2025"])
def test_a_date_that_is_not_the_close_is_read_in_other_languages(written):
    assert of(written).startswith("OUT image_year_")


@pytest.mark.parametrize("written", ["30/06", "30.06", "30/6"])
def test_a_day_and_a_month_that_are_not_the_close_are_read_with_no_year(written):
    assert of(written) == "OUT image_year_mismatch"
