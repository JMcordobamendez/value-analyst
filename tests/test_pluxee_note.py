"""Pluxee's frozen ESEF reports through the readable note (Plan 8, Task 16).

The expected figures are typed from the frozen accounts (millions of euros, fiscal year ending 31 August) with
the arithmetic in view, never copied from what the engine prints. The short-term debt of 137 is the override
of ``ST_DEBT`` (the report's current borrowings, which the chart does not map): without it the debt is 1,089.
"""

from dataclasses import replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pytest
from note_support import labels, note_lines, record_own_cash, refs, table_rows, values
from summary_support import with_marks
from test_analysis_own_cash import PLX_OWN, ST_DEBT
from test_pluxee_golden import FLOAT, OFFICIAL, QUOTE, Pluxee, run

import valor.keyfigures as kf
from valor.analysis import analyse
from valor.fx import FxBook
from valor.report import CLIENT_FUNDS_NOTE, OWN_CASH_HINT, market_table, metrics_tables, summary_figures

D = Decimal
M = 10**6
YEARS = (2024, 2025, 2026)
CFO = {2024: 438, 2025: 508, 2026: 439}       # net cash provided by operating activities
CAPEX = {2024: 116, 2025: 98, 2026: 99}       # PP&E, intangibles and other non-current assets (one tag)
PRINCIPAL = {2024: 10, 2025: 13, 2026: 16}    # principal of the lease liabilities paid
EBIT, INTEREST_PAID = 295, 46                 # 2026
DEBT, CASH, OWN_CASH = 137 + 1089, 1306, 548  # financial debt (137 + 1,089), all the cash, the own cash
CAP = D(137_640_289) * 20 / M                 # the report's shares x the price of 20 euros: 2,752.805780
MINORITIES, LIABILITIES, OWED_TO_CLIENTS = 104, 5938, 3906
REVENUE = {2023: 1052, 2026: 1302}
EPS = {2023: D("0.55"), 2026: D("1.21")}      # diluted earnings per share as the report prints them
ROCE_MEAN = "21,0 % ✓"                        # the engine's own (a Plan 7 figure this plan leaves as is)
TODAY = date(2026, 11, 19)

SIMPLE = {year: CFO[year] - CAPEX[year] - PRINCIPAL[year] for year in YEARS}  # 312, 397, 324
BEFORE_LEASES = {year: CFO[year] - CAPEX[year] for year in YEARS}             # 322, 410, 340
# The first page now shows the normalised FCF of the last year with the whole capex (A2, Task 13), by hand
# from the 2026 statements: profit 191, D&A 128 (it already holds the impairments), a gain on disposal of 2
# (the cash-flow adjustment is -2), lease principal 16, capex 99; the conservative EV pairs with the
# figure before leases.
FLOW = D(191 + 128 - 2 - PRINCIPAL[2026] - CAPEX[2026])  # 202
FLOW_BEFORE = FLOW + PRINCIPAL[2026]                     # 218
EV_ADJUSTED = {"whole": CAP + DEBT + MINORITIES - CASH, "own": CAP + DEBT + MINORITIES - OWN_CASH}
EV_CONSERVATIVE = {basis: CAP + LIABILITIES - OWED_TO_CLIENTS + MINORITIES - cash
                   for basis, cash in (("whole", CASH), ("own", OWN_CASH))}


def one_decimal(amount: Decimal) -> str:
    return str(amount.quantize(D("0.1"), ROUND_HALF_UP)).replace(".", ",")


def pct(ratio: Decimal) -> str:
    return one_decimal(ratio * 100) + " %"


def times(ratio: Decimal) -> str:
    return one_decimal(ratio) + "x"


def cagr(first: Decimal, last: Decimal, years: int) -> Decimal:
    return D(str((float(last) / float(first)) ** (1 / years) - 1))


CAGR_REVENUE = pct(cagr(D(REVENUE[2023]), D(REVENUE[2026]), 3))  # (1,302 / 1,052) ^ (1 / 3) - 1 = 7.4 %
CAGR_EPS = pct(cagr(EPS[2023], EPS[2026], 3))                    # (1.21 / 0.55) ^ (1 / 3) - 1 = 30.1 %
YIELD_ADJUSTED = {basis: pct(FLOW / ev) for basis, ev in EV_ADJUSTED.items()}
YIELD_CONSERVATIVE = {basis: pct(FLOW_BEFORE / ev) for basis, ev in EV_CONSERVATIVE.items()}
COVER = times(D(EBIT) / INTEREST_PAID)                           # 295 / 46 on the interest PAID

WHOLE = " (toda la caja)"
OWN = " (solo caja propia)"
WHOLE_ROWS = [
    ("ROCE medio (3 años)", ROCE_MEAN),
    ("ROIC medio (5 años)" + WHOLE, "—"),
    ("Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2026)" + WHOLE,
     YIELD_ADJUSTED["whole"]),
    ("Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2026)" + WHOLE,
     YIELD_CONSERVATIVE["whole"]),
    ("Deuda financiera neta / EBIT" + WHOLE, "Caja neta " + times(D(CASH - DEBT) / EBIT)),
    ("Cobertura de intereses (sobre intereses pagados)", COVER),
    ("Ventas, CAGR 3 años", CAGR_REVENUE + " ✓"),
    ("BPA diluido, CAGR 3 años", CAGR_EPS + " ✓"),
]
OWN_ROWS = [  # own cash leads: the rows that depend on the cash show that basis only
    WHOLE_ROWS[0], WHOLE_ROWS[1],
    ("Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2026)" + OWN, YIELD_ADJUSTED["own"]),
    ("Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2026)" + OWN,
     YIELD_CONSERVATIVE["own"]),
    ("Deuda financiera neta / EBIT" + OWN, times(D(DEBT - OWN_CASH) / EBIT)),
    *WHOLE_ROWS[5:],
]
SOURCE_LINE = ("Caja propia: 548,0 M EUR, cifra del ejercicio 2026 del informe anual (PDF, p. 4; registro 1 "
               "de `valor own-cash`, juicio J)")


@pytest.fixture(scope="module")
def pluxee(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee-note"), [*FLOAT, ST_DEBT])


def analysed(world: Pluxee, **detail):
    detail = {**(world.company.detail or {}), "official_count": OFFICIAL, **detail}
    company = replace(world.company, detail=detail)
    return analyse(company, world.all_facts, QUOTE, FxBook({}), today=TODAY)


def test_the_hand_arithmetic_of_the_pins_is_what_the_comments_say():
    assert (SIMPLE, BEFORE_LEASES) == ({2024: 312, 2025: 397, 2026: 324}, {2024: 322, 2025: 410, 2026: 340})
    assert CAP == D("2752.80578") and EV_ADJUSTED == {"whole": D("2776.80578"), "own": D("3534.80578")}
    assert EV_CONSERVATIVE == {"whole": D("3582.80578"), "own": D("4340.80578")}
    assert (YIELD_ADJUSTED, YIELD_CONSERVATIVE) == ({"whole": "7,3 %", "own": "5,7 %"},
                                                    {"whole": "6,1 %", "own": "5,0 %"})
    assert (COVER, CAGR_REVENUE, CAGR_EPS) == ("6,4x", "7,4 %", "30,1 %")


def test_the_summary_of_a_company_with_client_funds_and_no_own_cash(pluxee):
    text = summary_figures(analysed(pluxee))
    assert labels(text) == [label for label, _ in WHOLE_ROWS]
    shown = with_marks(text)
    for label, start in WHOLE_ROWS:
        assert shown[label].startswith(start), (label, shown[label])
    notes = [note for _, note in note_lines(text)]
    refused = "no se usa ROIC (ejercicio 2026) porque " + kf.REFUSAL_CLIENT_FUNDS_ROIC
    assert any(refused in note for note in notes)  # the single-year ROIC is 70.6 %: the float moves it
    assert "70,6" not in text
    # the contrast warning says what the cash from operations holds (C2)
    assert sum(kf.CFO_CLIENT_FUNDS_NOTE in note for note in notes) == 1
    assert any(note.startswith("FCF normalizado con todo el capex = el mismo cálculo restando todo el capex "
                               "en lugar del de mantenimiento, que no se puede estimar (") for note in notes)
    assert any(kf.INTEREST_PAID_BASE in note for note in notes)
    assert CLIENT_FUNDS_NOTE in notes and OWN_CASH_HINT in notes  # today's caveat stays, and the hint comes


def test_the_summary_with_an_own_cash_shows_that_basis_only_and_says_where_the_other_is(pluxee):
    text = summary_figures(analysed(pluxee, own_cash=PLX_OWN))
    assert labels(text) == [label for label, _ in OWN_ROWS]
    shown = with_marks(text)
    for label, start in OWN_ROWS:
        assert shown[label].startswith(start), (label, shown[label])
    notes = [note for _, note in note_lines(text)]
    assert SOURCE_LINE in notes and OWN_CASH_HINT not in notes
    # no row on the engine's basis is left for today's caveat to describe
    assert kf.OWN_CASH_HEADLINE_NOTE in notes and CLIENT_FUNDS_NOTE not in notes
    # the contrast warning says what the cash from operations holds (C2)
    assert sum(kf.CFO_CLIENT_FUNDS_NOTE in note for note in notes) == 1
    assert any(note.startswith("FCF normalizado con todo el capex = el mismo cálculo restando todo el capex "
                               "en lugar del de mantenimiento, que no se puede estimar (") for note in notes)


def test_an_own_cash_of_an_older_year_only_leaves_the_first_page_as_it_is(pluxee):
    older = summary_figures(analysed(pluxee, own_cash={"2025": PLX_OWN["2026"]}))
    plain = summary_figures(analysed(pluxee))
    # as before: the same rows and footnotes, less the hint, since a figure is recorded
    assert older == plain.replace(f"- {OWN_CASH_HINT}\n", "")
    assert older != plain and kf.OWN_CASH_HEADLINE_NOTE not in older


def test_an_own_cash_row_without_a_price_shows_a_dash_and_the_whole_cash_row_does_not_come_back(pluxee):
    detail = {**(pluxee.company.detail or {}), "official_count": OFFICIAL, "own_cash": PLX_OWN}
    company = replace(pluxee.company, detail=detail)
    text = summary_figures(analyse(company, pluxee.all_facts, None, FxBook({}), today=TODAY))
    yields = [label for label in labels(text) if label.startswith("Rentabilidad")]
    assert len(yields) == 2 and all(label.endswith(OWN) for label in yields), yields
    shown = values(text)
    numbered = {number: note for number, note in note_lines(text) if number is not None}
    for label in yields:
        assert shown[label].startswith("— ["), shown[label]
        assert "precio" in numbered[refs(shown[label])[0]].lower(), (shown[label], numbered)
    assert not [label for label in labels(text) if label.endswith(WHOLE) and "ROIC" not in label]


def test_the_own_cash_rows_come_before_their_twins_in_the_market_and_solidity_tables(pluxee):
    world = analysed(pluxee, own_cash=PLX_OWN)
    market, solidity = market_table(world), metrics_tables(world)["metrics_solidity"]
    checked = 0
    for text in (market, solidity):
        names = labels(text)
        for index, name in enumerate(names):
            if name.endswith(OWN) and not name.startswith("Rango"):
                after = [n for n in names[index + 1:] if not n.startswith("Rango")]
                assert after and after[0] == name.removesuffix(OWN) + WHOLE, (name, after[:1])
                checked += 1
    assert checked >= 9  # two EVs, VE / EBIT, the yields and the two solidity rows


def test_the_market_table_names_the_cash_of_every_ev_and_ratio(pluxee):
    shown = values(market_table(analysed(pluxee, own_cash=PLX_OWN)))
    assert shown["VE ajustado (M)" + WHOLE].startswith("2.776,8")
    assert shown["VE ajustado (M)" + OWN].startswith("3.534,8")
    assert shown["VE conservador (M)" + WHOLE].startswith("3.582,8")
    assert shown["VE conservador (M)" + OWN].startswith("4.340,8")
    assert shown["VE / EBIT (2026)" + WHOLE].startswith(times((EV_ADJUSTED["whole"]) / EBIT))
    assert shown["VE / EBIT (2026)" + OWN].startswith(times(EV_ADJUSTED["own"] / EBIT))
    assert shown["Capitalización (M)"].startswith("2.752,8")  # the market cap is no cash: no suffix


# The rows of the two cash tables that carry no basis: nothing in them depends on which cash is taken.
NO_BASIS = {
    "Precio", "Capitalización (M)", "PER (BPA 2026)", "Precio / valor contable (2026)",
    "Deuda financiera", "Arrendamientos", "Cobertura de intereses",
    "Cobertura de intereses (sobre intereses pagados)", "Ratio corriente", "Fondo de comercio / patrimonio",
    "Fondo de comercio / activos", "Float neto (fondos de clientes − obligaciones)",
}


def test_every_cash_row_of_the_market_and_solidity_tables_names_its_basis(pluxee):
    world = analysed(pluxee, own_cash=PLX_OWN)
    market, solidity = market_table(world), metrics_tables(world)["metrics_solidity"]
    simple = [label for label in labels(market) if "FCF simple" in label]
    assert len(simple) == 4, simple  # both simple yields are drawn, on both bases
    for text in (market, solidity):
        for label in labels(text):
            assert label in NO_BASIS or label.endswith((WHOLE, OWN)), label
    named = [name for line in solidity.splitlines() if line.startswith("- Sin dato en ningún año (")
             for name in line.partition("): ")[2].split("; ")]  # a row with no figure leaves the table
    assert {label for label in labels(market) + labels(solidity) + named if label in NO_BASIS} == NO_BASIS


def test_the_solidity_table_has_the_own_cash_twins_only_in_the_year_it_was_recorded(pluxee):
    text = metrics_tables(analysed(pluxee, own_cash=PLX_OWN))["metrics_solidity"]
    rows = dict(table_rows(text))
    for label in ("Liquidez" + WHOLE, "Deuda financiera neta" + WHOLE, "Deuda neta / EBIT" + WHOLE):
        assert label in rows, label
    debt, ratio = rows["Deuda financiera neta" + OWN], rows["Deuda neta / EBIT" + OWN]
    # 2023 to 2025: nothing recorded, and the gap says so
    numbered = {number: note for number, note in note_lines(text) if number is not None}
    cells = [*debt[:3], *ratio[:3]]
    assert all(len(refs(cell)) == 1 and cell == f"— [{refs(cell)[0]}]" for cell in cells), cells
    assert len({refs(cell)[0] for cell in cells}) == 1, cells
    gap = numbered.get(refs(cells[0])[0])
    assert gap == "sin cifra de caja propia registrada para ese año", (gap, numbered)
    assert debt[3].startswith(one_decimal(D(DEBT - OWN_CASH)))  # 1,226 - 548 = 678
    assert ratio[3].startswith(times(D(DEBT - OWN_CASH) / EBIT))  # 678 / 295
    assert rows["Deuda financiera neta" + WHOLE][3].startswith("Caja neta 80,0")  # 1,226 - 1,306
    plain = metrics_tables(analysed(pluxee))["metrics_solidity"]
    assert not [label for label in labels(plain) if OWN in label]


def test_the_own_cash_recorded_by_the_command_reaches_the_tables_and_leaves_with_it(
        tmp_path_factory):
    world = Pluxee(tmp_path_factory.mktemp("pluxee-own-cash"), [*FLOAT, ST_DEBT])
    recorded = record_own_cash(world, tmp_path_factory.mktemp("own-cash-pdf"))
    assert recorded["amount"] == "548000000" and recorded["cross_check"]["exceeds_liquid"] is False
    code, metrics = run(world.env, "metrics", "PLX", "--years", "4")
    assert code == 0, metrics
    solidity = metrics["series"]["solidity"]
    assert D(solidity["net_debt_own_cash"]["2026"]["value"]) == (DEBT - OWN_CASH) * M
    assert solidity["net_debt_own_cash"]["2026"]["mark"] == "P½J"
    assert solidity["net_debt_own_cash"]["2025"]["reason"] == "own_cash_not_recorded"
    assert D(solidity["net_debt"]["2026"]["value"]) == (DEBT - CASH) * M  # the first basis did not move
    code, out = run(world.env, "report-tables", "PLX")
    assert code == 0, out
    shown = values(out["tables"]["summary_figures"])
    assert shown["Deuda financiera neta / EBIT" + OWN].startswith(times(D(DEBT - OWN_CASH) / EBIT))
    assert "Deuda financiera neta / EBIT" + WHOLE not in shown  # own cash leads the first page
    assert "Deuda financiera neta" + OWN in labels(out["tables"]["metrics_solidity"])
    code, removed = run(world.env, "own-cash", "PLX", "remove", str(recorded["id"]))
    assert code == 0, removed
    code, again = run(world.env, "metrics", "PLX", "--years", "4")
    assert code == 0 and not [key for key in again["series"]["solidity"] if "own_cash" in key]
    code, out = run(world.env, "report-tables", "PLX")
    assert code == 0 and len(labels(out["tables"]["summary_figures"])) == 8
    assert OWN_CASH_HINT in [note for _, note in note_lines(out["tables"]["summary_figures"])]
