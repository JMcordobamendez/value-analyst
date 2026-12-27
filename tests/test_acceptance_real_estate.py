"""The acceptance criteria of the real-estate spec (section «Acceptance»), through the command line.

The records are typed as a person types them, against small PDFs made for the test that hold the passage of
the original at its page number. Criterion 1 runs on Merlin's frozen tagged reports (2020 to 2025).
Criterion 6 (the general companies do not move) is ``tests/test_report_baseline.py``.
"""

from __future__ import annotations

import json
import shutil
from decimal import Decimal

import pytest
from esef_support import LEI, fact
from pdf_support import Page, make_pdf
from test_kind_cli import run as kind_run
from test_realestate import (
    END,
    INSUR_LEI,
    IP,
    MERLIN_LEI,
    _cache,
    property_company,
)
from test_report_real_estate import TAGGED, done, run, shown_labels
from test_restated import AXIS, CLOSE, POLICY, company, detail, grid, value

D = Decimal
MERLIN = f"lei:{MERLIN_LEI}"
MIXED = ("--kind", "developer", "--also", "property_owner", "--kind-reason",
         "p. 13 and note 20: homes, premises and land are 47.7 % of the revenue")
SWAPPED = ("--kind", "property_owner", "--also", "developer", "--kind-reason", "by assets an owner")


def document(path, pages):
    """A PDF whose page N holds the lines of ``pages[N]``, the others only their number: the pages of the
    original."""
    note = "Consolidated annual figures of the group and of the companies it controls,"
    footer = "in thousands of euros unless the page says otherwise, as approved by the parent's directors."
    return make_pdf(path, [Page(title=f"Page {n}", years=None, note=note, footer=footer,
                                rows=tuple(line if isinstance(line, tuple) else (line, None, None)
                                      for line in pages.get(n, ())))
                           for n in range(1, max(pages) + 1)])


def record(root, company, pdfs, measure, year, *options, quotes=(), pdf="report", reason="read on the page"):
    argv = ["printed-measure", company, "--measure", measure, "--fiscal-year", str(year), "--pdf",
            str(pdfs[pdf]), "--reason", reason, *options]
    for quote in quotes:
        argv += ["--quote", quote]
    if "--definition" in options:  # a definition is text of its own, not the line of the figure
        definition = options[list(options).index("--definition") + 1]
        words = [word for word in definition.split() if any(c.isalpha() for c in word)]
        assert definition not in quotes and len(words) >= 5, definition
    return done(root, *argv)


def one(figure, page, scale="thousands"):
    return ["--value", figure, "--page", str(page), *(["--scale", scale] if scale else [])]


def parts(*placed):
    return [option for part in placed for option in ("--part", part)]


def defined(page, passage):
    return ["--definition", passage, "--definition-page", str(page)]


def figure(metrics, name, year="2025"):
    found = metrics["real_estate"]["series"][name][year]
    assert found["value"] is not None, (name, year, found)
    return D(found["value"])


def shows(found, expected, scale=1, places=1):
    assert (found * scale).quantize(D(1).scaleb(-places)) == D(expected), (found, expected)


def in_thousands(found, expected):
    assert abs(D(found) / 1000 - D(expected)) <= D(expected) * D("0.005"), (found, expected)


# ---- criterion 1: Merlin FY2025 -------------------------------------------------------------------

# the income statement (p. 9): the number of the note stands before the figure, «7 493,846», and no number of
# the page proves that its comma groups thousands; the shares issued, on another page (p. 60), do
GAIN = "Change in fair value of investment properties Note 7 493,846 (1,067)"
VENTURES_MERLIN = "Share of results of companies accounted for using the equity Note 9 28,036 14,073"
DISPOSALS_MERLIN = "Profit/(Loss) on derecognition and disposal of non-current assets Note 7 (9,313) (5,351)"
# the header of the table of maturities, then its rows: a row of numbers alone is no passage
LOAN_ROWS = ["loans and other Loans credit Total loans", "2026 - 42,462 - 42,462", "2027 - 1,313 - 1,313",
             "2028 725,000 1,500 - 726,500"]
LOANS = [" ".join(LOAN_ROWS[:n]) for n in (2, 3, 4)]
DEBT_POSITION = "Long term Short term Total Financial debt 4,125,081 842,462 4,967,543"
BONDS = ["nov-26 800 1.875 % MS +44 p.b. 2.64 % Luxemburg", "jul-27 500 2.375 % MS +36 p.b. 2.55 % Luxemburg"]
SHARES = "Weighted average number of shares outstanding 562,702 509,857 (thousands)"
TREASURY = "Balance at 31 December 2025 911,241 10,033"
# definitions: text of its own, from the results report (p. 31) and the accounts (p. 360)
COST = ("MERLIN’s debt as of 31st December has an average hedged cost of 2.69% "
        "(spot 2.56% plus derivatives cost).")
LTV_MERLIN = "Loan to Value is calculated as net debt divided by the fair value of the company's assets"
NTA = "EPRA Net Tangible Assets (NTA): assumes that the companies buy and sell assets"
LTV_ROW = "Net debt Section 4 Results Report 3,743 3,347 D= N/C LTV 28.9% 28.3%"
NAV_ROW = "Real estate transfer tax 328.0 - - NAV 9,022 8,660 8,299"
PER_SHARE = "NAV per share 16.00 15.36 14.72"
# the results report (pp. 29, 31 and 35) and, apart, the consolidated accounts
RATE = "Av. Interest rate 2.69% 2.46%"
PAID = "DPS paid in 2025 0.42 236"
EARNED = "EPRA Earnings Earnings from core operational activities 297,235"
RESULTS = {29: [DEBT_POSITION], 31: [COST, RATE, PAID], 35: [EARNED]}
ACCOUNTS = {9: [GAIN, VENTURES_MERLIN], 12: [DISPOSALS_MERLIN],
            60: ["represented by 563,724,899 fully subscribed and paid shares of EUR 1 par value each"],
            63: [("Balance at 31 December 2025", "911,241", "10,033")],
            64: [SHARES], 70: LOAN_ROWS, 72: BONDS,
            360: [LTV_MERLIN, NTA], 363: [LTV_ROW], 364: [NAV_ROW, PER_SHARE]}


@pytest.fixture(scope="module")
def frozen_merlin(tmp_path_factory):
    """Merlin fetched once from the frozen tagged reports, 2020 to 2025: the store and the fetch answer."""
    root = tmp_path_factory.mktemp("merlin")
    shutil.copytree(_cache("MERLIN"), root / "cache")
    return root, done(root, "fetch", MERLIN_LEI)


@pytest.fixture
def merlin(frozen_merlin, tmp_path):
    """A copy of that store for one test to record on."""
    shutil.copytree(frozen_merlin[0], tmp_path, dirs_exist_ok=True)
    return tmp_path


def merlin_records(root, pdfs, without=()):
    """Every record of criterion 1, by the name of the measure."""
    both = {"report": pdfs["report"], "accounts": pdfs["accounts"]}
    records = {
        "total_debt": (one("4967543", 29), [DEBT_POSITION], "report"),
        "fair_value_change": ([*one("493846", 9), "--effect", "raises"], [GAIN], "accounts"),
        "jv_result_in_operating_result": (["--effect", "absent", "--page", "9"], [VENTURES_MERLIN],
                                          "accounts"),
        "disposal_and_bargain_gains": ([*one("9313", 12), "--effect", "raises"], [DISPOSALS_MERLIN],
                                       "accounts"),
        "debt_due_3y": (["--scale", "thousands", *parts("42462@70", "1313@70", "726500@70",
                                                        "800@72:millions", "500@72:millions")],
                        [*LOANS, *BONDS], "accounts"),
        "average_debt_cost": ([*one("2.69", 31, None), *defined(31, COST)], [RATE], "report"),
        "ltv": ([*one("28.9", 363, None), *defined(360, LTV_MERLIN)], [LTV_ROW], "accounts"),
        "diluted_shares": (one("562702", 64), [SHARES], "accounts"),
        "nav": ([*one("8660", 364, "millions"), "--basis", "nta", "--appraiser", "CBRE", "--holders",
                 "parent", *defined(360, NTA)], [NAV_ROW], "accounts"),
        "nav_per_share": ([*one("15.36", 364, None), "--basis", "nta", "--appraiser", "CBRE",
                           *defined(360, NTA)], [PER_SHARE], "accounts"),
        "shareholder_distributions": (one("236", 31, "millions"), [PAID], "report"),
        "epra_earnings": (one("297235", 35), [EARNED], "report"),
    }
    out = {}
    for measure, (options, quotes, pdf) in records.items():
        if measure not in without:
            out[measure] = record(root, MERLIN, both, measure, 2025, *options, quotes=quotes, pdf=pdf)
    out["diluted_shares_2024"] = record(root, MERLIN, both, "diluted_shares", 2024, *one("509857", 64),
                                        quotes=[SHARES], pdf="accounts")
    return out


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory):
    root = tmp_path_factory.mktemp("merlin_pdf")
    return {"report": document(root / "results.pdf", RESULTS),
            "accounts": document(root / "accounts.pdf", ACCOUNTS)}


def test_criterion_1_merlin_fy2025(frozen_merlin, merlin, pdfs):
    """Merlin Properties: the tagged annual reports, frozen; the results report FY2025 (pp. 29 «Financial
    debt», 31, 35) and the consolidated annual accounts 2025 (pp. 9, 12, 60, 64, 70, 72, 360, 363, 364)
    for what no tag carries."""
    kind = frozen_merlin[1]["kind"]
    assert (kind["kind"], kind["also"], kind["candidate"]) == ("property_owner", None, None)
    tmp_path = merlin
    recorded = merlin_records(tmp_path, pdfs)
    assert recorded["fair_value_change"]["checks"] == ["tag_sign_differs"]
    assert "checks" not in recorded["total_debt"]  # 4,967,543 against what the tagged debt lines add
    assert recorded["debt_due_3y"]["value"] == "2070275000"

    m = done(tmp_path, "metrics", MERLIN)
    in_thousands(m["series"]["solidity"]["net_debt"]["2025"]["value"], 3_752_598)
    in_thousands(m["real_estate"]["series"]["property_operating_result"]["2025"]["value"], 399_472)
    assert D(m["real_estate"]["series"]["property_operating_result"]["2025"]["value"]) == D(399_472_000)
    in_thousands(m["real_estate"]["series"]["property_operating_result"]["2025"]["value"], 399_395)  # p. 25
    shows(figure(m, "net_debt_operating_result"), "9.4")
    shows(figure(m, "interest_cover_property"), "2.8")
    shows(figure(m, "result_on_property"), "3.5", 100)
    shows(figure(m, "fair_value_share"), "60.7", 100)
    shows(figure(m, "debt_due_3y_share"), "41.7", 100)
    shows(figure(m, "diluted_shares_growth"), "10.4", 100)
    in_thousands(m["real_estate"]["series"]["distributions"]["2025"]["value"], 236_000)
    shows(figure(m, "payout_epra"), "79", 100, 0)
    held = m["recorded"]
    assert D(held["average_debt_cost"]["2025"]["value"]) == D("0.0269")
    assert D(held["ltv"]["2025"]["value"]) == D("0.289")
    assert D(held["nav"]["2025"]["value"]) == D(8_660_000_000)
    assert D(held["nav_per_share"]["2025"]["value"]) == D("15.36")
    entry = held["nav"]["2025"]["entry"]
    assert (entry["basis"], entry["holders"]) == ("nta", "parent")


def test_criterion_1_without_the_distributions_recorded_it_is_a_gap_and_not_the_dividends(merlin, pdfs):
    """Merlin's consolidated accounts 2025: 123,316 of dividends and 113,065 of returned share premium."""
    merlin_records(merlin, pdfs, without=("shareholder_distributions",))
    found = done(merlin, "metrics", MERLIN)["real_estate"]["series"]["distributions"]["2025"]
    assert found["value"] is None and found["reason"].startswith("other_distributions_tagged"), found


# ---- criterion 2: Grupo Insur FY2025 --------------------------------------------------------------

FAIR_VALUE = "Resultado por variación de valor de inversiones inmobiliarias Nota 10 14.322 8.587"
VENTURES = "Resultado de entidades valoradas por el método de la participación Nota 12.a 8.003 3.167"
DISPOSALS = "Resultados por ventas de Inversiones Inmob. 96 (406)"
# a table row of numbers alone is no passage: each is quoted with the words printed just above it
DEBT_ROWS = ["Intereses devengados no vencidos - 937 - 937",
             "Deudas entidades de crédito 249.301 19.980 38.792 115.402 174.174",
             "Total 329.301 19.980 94.172 120.958 235.110"]
DEBT = " ".join(DEBT_ROWS)
MATURITIES = ["No corriente largo plazo Total", "2027 16.488 470 16.958", "2028 10.153 1.794 11.947"]
DEBT_BOTH = "Total Deuda financiera 235.110 255.305"
NET = "Total Deuda financiera Neta 137.347 185.846"
BOND_ROWS = ["Pagarés (MARF) 50.000 - 27.070 5.556 32.626", "Bono (MARF) 30.000 - 28.310 - 28.310"]
BOND = " ".join(BOND_ROWS)
EXTENDED = ["Con fecha 4 de febrero de 2026 la Comisión aprobó",
            "la ampliación de la fecha del vencimiento de la emisión hasta el 10 de diciembre de 2030"]
LTV = "El LTV (Loan to Value) o relación entre deuda financiera neta y valor de los activos es del 31,5%"
LTV_BEFORE = "(40,3% en el ejercicio 2024)"
AVERAGE = "Número medio ponderado de acciones en circulación 18.335.482 18.420.963"
# definitions: text of its own (pp. 138, 141, 160-162, 164)
NET_MEANS = ("Para el cálculo del endeudamiento financiero neto se ha descontado del endeudamiento "
             "financiero bruto")
LTV_MEANS = "La ratio entre deuda financiera neta y el valor bruto de los activos, loan to value (LTV)"
RENT_MEANS = "El Ebitda ajustado no incluye los resultados de la venta de inversiones inmobiliarias"
DEVELOPMENT_MEANS = ("Para una mejor comprensión de la verdadera dimensión de la actividad de promoción "
                     "inmobiliaria")
LAND_MEANS = "Cifra de negocio por venta de suelo"
INVENTORY_MEANS = "como las desarrolladas a través de sociedades consideradas negocios conjuntos"
MARGIN_MEANS = "CUENTAS DE RESULTADOS SEGMENTO PROMOCIÓN"
NET_ASSET_MEANS = "el NAV, o valor bruto de los activos neto de deuda, asciende a 425.399 miles de euros"
LAND = "Contribución de la venta de suelo 6.194 22,4% 0"
PREMISES = "Contribución de la venta de local comercial 3.848 58,2%"
MARGIN_ROWS = ["Margen Bruto 33.933 23,7% 27.182 20,8%",
               "Gastos de comercialización y entrega (5.705) -5.400",
               "Margen neto 28.229 19,7% 21.782 16,6%"]
MARGIN = " ".join(MARGIN_ROWS)
RENT_ROWS = ["Ebitda 15.746 13.785", "Ebitda ajustado1 15.651 80,7% 14.191 76,8%"]
RENT = " ".join(RENT_ROWS)
DEVELOPMENT = "Resultado de explotación* 29.919 22.529 33% 38.648 23.491 65%"
INVENTORY = "Las existencias del Grupo presentan un valor neto contable de 160.842 miles de euros (229.101"
NET_ASSET = "NAV o valor bruto activos netos de deuda* 425.399 399.969 6,4%"
PARENT = "el NAV atribuible a la sociedad dominante asciende a 421.206 miles de euros"
ISSUED = "El capital social está compuesto por 18.669.031 acciones de 2 euros de valor nominal"
OWN_SHARES = "Acciones propias al cierre del ejercicio 2025 379.093"
INSUR_PAGES = {13: [FAIR_VALUE, VENTURES], 53: [AVERAGE], 85: [ISSUED], 86: [OWN_SHARES],
               91: [*BOND_ROWS, *DEBT_ROWS], 93: EXTENDED,
               95: MATURITIES, 117: [LTV, LTV_BEFORE],
               138: [NET_MEANS],
               139: [DEBT_BOTH, NET], 141: [NET_ASSET, PARENT, LTV_MEANS, NET_ASSET_MEANS],
               160: [MARGIN_MEANS, *MARGIN_ROWS, LAND, PREMISES],
               161: [DISPOSALS, *RENT_ROWS, DEVELOPMENT, RENT_MEANS],
               162: [DEVELOPMENT_MEANS, INVENTORY_MEANS], 164: [LAND_MEANS], 165: [INVENTORY]}
INSUR_BEFORE = {51: ["Número medio ponderado de acciones en circulación 18.484.456"]}  # accounts 2024


def insur_records(root, pdfs):
    """Every record of the table of criterion 2, as a person types it."""

    def put(measure, year, *options, quotes, pdf="report"):
        record(root, INSUR_LEI, pdfs, measure, year, *options, quotes=quotes, pdf=pdf)

    for year, figure_ in ((2025, "14322"), (2024, "8587")):
        put("fair_value_change", year, *one(figure_, 13), "--effect", "raises", quotes=[FAIR_VALUE])
    for year, figure_ in ((2025, "8003"), (2024, "3167")):
        put("jv_result_in_operating_result", year, *one(figure_, 13), "--effect", "raises",
            quotes=[VENTURES])
    put("disposal_and_bargain_gains", 2025, *one("96", 161), "--effect", "raises", quotes=[DISPOSALS])
    put("disposal_and_bargain_gains", 2024, *one("406", 161), "--effect", "lowers", quotes=[DISPOSALS])
    put("total_debt", 2025, *one("235110", 91), quotes=[DEBT])
    put("total_debt", 2024, *one("255305", 139), quotes=[DEBT_BOTH])
    put("debt_due_3y", 2025, "--scale", "thousands", *parts("94172@91", "16958@95", "11947@95"),
        "--later", "28310@91", "--later-quote", EXTENDED[1], "--later-page", "93", "--later-until", "2030",
        quotes=[DEBT, " ".join(MATURITIES[:2]), " ".join(MATURITIES), BOND])
    for year, figure_ in ((2025, "137347"), (2024, "185846")):
        put("company_net_debt", year, *one(figure_, 139), *defined(138, NET_MEANS), quotes=[NET])
    put("ltv", 2025, *one("31.5", 117, None), *defined(141, LTV_MEANS), quotes=[LTV])
    put("ltv", 2024, *one("40.3", 117, None), *defined(141, LTV_MEANS), quotes=[LTV_BEFORE])
    put("diluted_shares", 2023, *one("18484456", 51, "units"), quotes=INSUR_BEFORE[51], pdf="before")
    for year, figure_ in ((2025, "18335482"), (2024, "18420963")):
        put("diluted_shares", year, *one(figure_, 53, "units"), quotes=[AVERAGE])
    put("rent_result", 2025, *one("15651", 161), *defined(161, RENT_MEANS), quotes=[RENT])
    put("development_result", 2025, *one("38648", 161), *defined(162, DEVELOPMENT_MEANS),
        quotes=[DEVELOPMENT])
    put("development_one_off_sales", 2025, "--effect", "raises", "--scale", "thousands",
        *parts("6194@160", "3848@160"), *defined(164, LAND_MEANS), quotes=[LAND, PREMISES])
    put("development_one_off_sales", 2024, "--effect", "absent", "--page", "160", quotes=[LAND])
    for year, figure_ in ((2025, "160842"), (2024, "229101")):
        put("development_inventory", year, *one(figure_, 165), *defined(162, INVENTORY_MEANS),
            quotes=[INVENTORY])
    for year, figure_ in ((2025, "19.7"), (2024, "16.6")):
        put("development_margin", year, *one(figure_, 160, None), *defined(160, MARGIN_MEANS),
            quotes=[MARGIN])
    nav = ["--basis", "assets_less_debt", "--appraiser", "CBRE", *defined(141, NET_ASSET_MEANS)]
    put("nav", 2025, *one("421206", 141), "--holders", "parent", *nav, quotes=[PARENT])
    put("nav", 2024, *one("399969", 141), "--holders", "all", *nav, quotes=[NET_ASSET])


@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    """Grupo Insur fetched with no kind, then answered, then every record of the table."""
    root = tmp_path_factory.mktemp("insur")
    shutil.copytree(_cache("INSUR"), root / "cache")
    first = done(root, "fetch", INSUR_LEI)
    refused = run(root, "report-tables", INSUR_LEI, "--run", str(root / "early.json"))
    done(root, "fetch", INSUR_LEI, *MIXED)
    pdfs = {"report": document(root / "annual2025.pdf", INSUR_PAGES),
            "before": document(root / "annual2024.pdf", INSUR_BEFORE)}
    insur_records(root, pdfs)
    return root, first, refused


def test_criterion_2_insur_is_a_candidate_and_no_tables_come_until_it_is_answered(insur):
    """Grupo Insur, annual report 2025 (p. 13 and note 20)."""
    root, first, (code, refused) = insur
    assert first["kind"]["kind"] == "property_owner" and first["kind"]["candidate"] == {"also": "developer"}
    assert code == 1 and refused["error"] == "kind_undecided", refused
    assert not (root / "early.json").exists()


@pytest.mark.parametrize(("year", "result", "net", "times", "cover", "share"), [
    ("2025", 34_058, 151_315, "4.4", "2.6", "28.7"),
    ("2024", 27_406, 199_915, "7.3", "1.7", "27.1")])
def test_criterion_2_the_figures_of_both_years(insur, year, result, net, times, cover, share):
    """Grupo Insur, annual report 2025: income statement (p. 13), debt (pp. 91-95, note 18)."""
    m = done(insur[0], "metrics", INSUR_LEI)
    in_thousands(m["real_estate"]["series"]["property_operating_result"][year]["value"], result)
    in_thousands(m["series"]["solidity"]["net_debt"][year]["value"], net)
    shows(figure(m, "net_debt_operating_result", year), times)
    shows(figure(m, "interest_cover_property", year), cover)
    shows(figure(m, "fair_value_share", year), share, 100)


def test_criterion_2_the_tagged_figures_under_them(insur):
    """Grupo Insur, annual report 2025: cash and finance costs of the tagged statements."""
    accounts = done(insur[0], "accounts", INSUR_LEI, "--years", "2")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    for year, cash, costs in (("2025", 83_795, 13_136), ("2024", 55_390, 15_966)):
        in_thousands(lines["cash"][year]["value"], cash)
        in_thousands(lines["interest_expense_debt"][year]["value"], costs)


def test_criterion_2_the_debt_the_assets_and_the_shares(insur):
    """Grupo Insur, annual report 2025 (pp. 53, 91-95, 117, 139, 141) and 2024 (p. 51)."""
    m = done(insur[0], "metrics", INSUR_LEI)
    series = m["real_estate"]["series"]
    shows(figure(m, "debt_cost"), "5.4", 100)
    gap_2024 = series["debt_cost"]["2024"]  # no total copied for 2023: no mean
    assert gap_2024["value"] is None and "total_debt_not_recorded" in gap_2024["reason"], gap_2024
    shows(figure(m, "debt_due_3y_share"), "52", 100, 0)
    held = m["recorded"]
    assert held["debt_due_3y"]["2025"]["value"] == "123077000"
    later = D(held["debt_due_3y"]["2025"]["entry"]["later"]["amount"])
    assert (D(123_077_000) - later, later) == (D(94_767_000), D(28_310_000))
    assert [D(held["company_net_debt"][y]["value"]) for y in ("2025", "2024")] == [137_347_000, 185_846_000]
    assert [D(held["ltv"][y]["value"]) for y in ("2025", "2024")] == [D("0.315"), D("0.403")]
    nav = {y: (D(c["value"]), c["entry"]["holders"], c["entry"]["basis"]) for y, c in held["nav"].items()}
    assert nav == {"2025": (421_206_000, "parent", "assets_less_debt"),
                   "2024": (399_969_000, "all", "assets_less_debt")}
    shows(figure(m, "diluted_shares_growth"), "-0.4", 100)


def test_criterion_2_the_two_businesses(insur):
    """Grupo Insur, annual report 2025: segments and management report (pp. 160, 161, 165)."""
    m = done(insur[0], "metrics", INSUR_LEI)
    shows(figure(m, "rent_yield"), "4.5", 100)
    shows(figure(m, "development_return"), "14.7", 100)
    held = m["recorded"]
    assert D(held["development_one_off_sales"]["2025"]["value"]) == 10_042_000
    assert held["development_one_off_sales"]["2024"]["entry"]["effect"] == "absent"
    assert [D(held["development_margin"][y]["value"]) for y in ("2025", "2024")] == [D("0.197"), D("0.166")]


def test_criterion_2_the_first_page_says_the_extended_debt_and_no_epra(insur):
    """Grupo Insur, annual report 2025 (p. 93): 94,767, 40 %, without the bond extended to December 2030;
    it prints no EPRA figure, so that row is «no lo sé»."""
    done(insur[0], "report-tables", INSUR_LEI, "--run", str(insur[0] / "insur.json"))
    tables = json.loads((insur[0] / "insur.json").read_text(encoding="utf-8"))["tables"]
    page = tables["summary_figures"]
    assert "40" in page and "2030" in page and "EPRA" not in page


def test_criterion_2_swapping_kind_and_also_moves_no_figure(insur):
    """Grupo Insur, annual report 2025: which business is named first changes nothing."""
    before = done(insur[0], "metrics", INSUR_LEI)
    done(insur[0], "fetch", INSUR_LEI, *SWAPPED)
    after = done(insur[0], "metrics", INSUR_LEI)
    done(insur[0], "fetch", INSUR_LEI, *MIXED)
    assert after == before


# ---- criterion 3: the debt of a property company ---------------------------------------------------

GUARD = ("not_tagged_but_debt_concept_unread", "not_tagged_but_debt_interest_unread",
         "debt_total_above_debt_read")


def test_criterion_3_with_no_total_debt_the_gap_is_one_and_the_guard_says_nothing(tmp_path):
    """Grupo Insur, tagged reports 2021 to 2025."""
    shutil.copytree(_cache("INSUR"), tmp_path / "cache")
    done(tmp_path, "fetch", INSUR_LEI, *MIXED)
    debt = done(tmp_path, "metrics", INSUR_LEI)["series"]["solidity"]["net_debt"]
    assert len(debt) >= 3
    for year, found in debt.items():
        assert found["value"] is None and "total_debt_not_recorded" in found["reason"], (year, found)
        assert not [code for code in GUARD if code in found["reason"]], (year, found)


def test_criterion_3_no_tagged_debt_line_is_shown_and_the_general_company_has_them(insur, tmp_path):
    """Grupo Insur, annual report 2025 (note 18): its tagged debt lines hold part of the debt."""
    done(insur[0], "report-tables", INSUR_LEI, "--run", str(insur[0] / "insur.json"))
    owner = json.loads((insur[0] / "insur.json").read_text(encoding="utf-8"))
    shutil.copytree(_cache("INSUR"), tmp_path / "cache")
    done(tmp_path, "fetch", INSUR_LEI, "--kind", "general", "--kind-reason", "control")
    done(tmp_path, "report-tables", INSUR_LEI, "--run", str(tmp_path / "insur.json"))
    general = json.loads((tmp_path / "insur.json").read_text(encoding="utf-8"))

    def shown(report):
        return ([i for i in TAGGED if f"line.{i}" in report["references"]], shown_labels(report["tables"]),
                [r["line_item"] for r in report["judgements"]["restatements"] if r["line_item"] in TAGGED])

    assert shown(owner) == ([], [], [])
    references, rows, restated = shown(general)
    assert references and rows  # without this control the check above proves nothing


# ---- criterion 4: the restated balances ------------------------------------------------------------

def test_criterion_4_the_balances_of_insur_add_up_and_no_figure_crosses_the_change(insur):
    """Grupo Insur, annual report 2025: the change to fair value of 28 March 2025."""
    lines = {line["line_item"]: line["values"]
             for line in done(insur[0], "accounts", INSUR_LEI, "--years", "3")["lines"]}
    for year in ("2023", "2024", "2025"):
        total, equity, owed = (D(lines[i][year]["value"])
                               for i in ("total_assets", "total_equity", "total_liabilities"))
        assert total == equity + owed, year
    series = done(insur[0], "metrics", INSUR_LEI)["series"]
    # the change of an EBIT that holds the appraisals is refused by rule, before any question of basis
    assert series["growth"]["ebit_yoy"]["2024"]["reason"] == "kind_rule"
    assert "restated_basis:2023" in series["returns"]["roe"]["2023"]["reason"]  # a mean of 2022 and 2023


def test_criterion_4_a_column_of_adjustments_that_balances_is_not_read(tmp_path):
    """A synthetic report: the member of the axis holds adjustments that add up, not a balance. The year
    it speaks of is then a gap, neither the column nor the figure published before it."""
    column = {"CurrentLiabilities": 10, "NoncurrentLiabilities": 15, "Equity": 75, "Assets": 100,
              "InvestmentProperty": 100}
    adjustments = [fact(f"ifrs-full:{name}", v * 10**6, CLOSE, **{AXIS: POLICY})
                   for name, v in column.items()]
    store = company(tmp_path, restates=False, extra=adjustments)
    found = grid(store).v("total_assets", 2024)
    assert (found.value, found.reason) == (None, "not_in_restated_balance")
    assert value(grid(store), "total_assets", 2023) == 750
    assert detail(store)["real_estate"]["2024"][IP] != str(100 * 10**6)


def test_criterion_4_insur_stored_as_general_recovers_nothing(tmp_path):
    """Grupo Insur, the same file of 2025, read as an ordinary company: 2024 stays at cost."""
    shutil.copytree(_cache("INSUR"), tmp_path / "cache")
    done(tmp_path, "fetch", INSUR_LEI, "--kind", "general", "--kind-reason", "for the test")
    lines = {line["line_item"]: line["values"]
             for line in done(tmp_path, "accounts", INSUR_LEI, "--years", "3")["lines"]}
    assert D(lines["total_assets"]["2024"]["value"]) == D(507_793_000)


# ---- criterion 5: an item of the result -----------------------------------------------------------

@pytest.mark.parametrize("item", ["fair_value_change", "jv_result_in_operating_result",
                                  "disposal_and_bargain_gains"])
def test_criterion_5_an_item_neither_recorded_nor_absent_is_a_gap_that_names_it(merlin, pdfs, item):
    """Merlin, the frozen reports and the accounts FY2025, with one of the three items left out."""
    merlin_records(merlin, pdfs, without=(item,))
    found = done(merlin, "metrics", MERLIN)["real_estate"]["series"]["property_operating_result"]["2025"]
    assert found["value"] is None and f"item_not_recorded:{item}" in found["reason"], found


# ---- criterion 7: what stays out ------------------------------------------------------------------

@pytest.mark.parametrize("concept", ["DepositsFromCustomers", "InsuranceRevenue"])
@pytest.mark.parametrize("options", [(), ("--kind", "property_owner", "--kind-reason", "r")])
def test_criterion_7_a_bank_and_an_insurer_are_refused_with_and_without_the_kind(capsys, tmp_path, concept,
                                                                                 options):
    """A synthetic ESEF company whose balance holds property and a bank or insurer element."""
    property_company(tmp_path, extra=[fact(f"ifrs-full:{concept}", 5 * 10**6, END)])
    code, out = kind_run(capsys, tmp_path, "fetch", LEI, *options)
    assert code == 3 and out["error"] == "out_of_scope", out


def test_criterion_7_a_developer_alone_is_not_ready(capsys, tmp_path):
    """A synthetic ESEF company: the phase takes a developer only where it also lets property."""
    property_company(tmp_path)
    code, out = kind_run(capsys, tmp_path, "fetch", LEI, "--kind", "developer", "--kind-reason", "r")
    assert code == 1 and out["error"] == "kind_not_ready", out


# ---- criterion 8: the first page ------------------------------------------------------------------

def first_page_of(root, company_id):
    done(root, "report-tables", company_id, "--run", str(root / "run.json"))
    return json.loads((root / "run.json").read_text(encoding="utf-8"))["tables"]["summary_figures"]


def test_criterion_8_no_first_page_shows_a_fcf_yield_or_a_roce_and_only_an_owner_an_ffo(insur, merlin, pdfs):
    """The first pages of Grupo Insur (both businesses) and of Merlin (owner), FY2025. As amended by the
    spec of 2026-12-27: the FFO the engine computes is on the page of an owner that does not develop."""
    merlin_records(merlin, pdfs)
    mixed, owner = first_page_of(insur[0], INSUR_LEI), first_page_of(merlin, MERLIN)
    for page in (mixed, owner):
        assert "Deuda que vence en tres años" in page  # it is the page of a property company
        for word in ("FCF", "ROCE", "flujo de caja libre"):
            assert word not in page, word
    assert "FFO" not in mixed
    assert "Precio / FFO, calculado" in owner and "Reparto / FFO, calculado" in owner


# ---- the FFO (spec of 2026-12-27) -----------------------------------------------------------------

# the passages of the annex, at their pages of Merlin's consolidated accounts and directors' report 2025; the
# row of the company's FFO with the line above it, as the command asks for three words
INSTRUMENTS = "Changes in the fair value of financial instruments- Note 10 y 14 (7,264) (1,076)"
GOODWILL = "(v) Negative goodwill / goodwill impairment n.a. -"
DEFERRED = "(x) Deferred tax in respect of EPRA adjustments n.a. (19,806)"
VENTURE_ITEMS = "(xii) Non-controlling interests in respect of the above90 12,147"
TRADING = "sales of of trading trading properties properties. including -"
THEIR_FFO = "Current taxes (2) n.a (7,316) (6,288) FFO 326,677 310,833"
HYBRIDS = "i) Hybrid instruments - - -"
FFO_MEANS = "FFO is calculated by deducting the company's non-overhead expenses from the accounting FFO"
FFO_PAGES = {**ACCOUNTS, 9: [*ACCOUNTS[9], INSTRUMENTS], 360: [*ACCOUNTS[360], FFO_MEANS], 362: [THEIR_FFO],
             364: [*ACCOUNTS[364], HYBRIDS], 368: [GOODWILL, DEFERRED, VENTURE_ITEMS, TRADING]}


def merlin_ffo_records(root, pdfs, accounts):
    """The terms of the FFO of 2025, on top of the records of criterion 1."""
    merlin_records(root, pdfs)
    both = {"accounts": accounts}

    def absent(page):
        return ["--effect", "absent", "--page", str(page)]

    for measure, options, quote in (
            ("impairments", absent(368), GOODWILL),
            ("financial_value_change", [*one("7264", 9), "--effect", "lowers"], INSTRUMENTS),
            ("tax_on_adjustments", [*one("19806", 368), "--effect", "lowers"], DEFERRED),
            ("jv_adjustments", [*one("12147", 368), "--effect", "raises"], VENTURE_ITEMS),
            ("hybrid_coupon", absent(364), HYBRIDS),
            ("trading_margin", absent(368), TRADING),
            ("company_ffo", [*one("326677", 362), *defined(360, FFO_MEANS)], THEIR_FFO)):
        record(root, MERLIN, both, measure, 2025, *options, quotes=[quote], pdf="accounts")


def test_the_ffo_of_merlin_fy2025_from_its_pages(merlin, pdfs, tmp_path_factory):
    accounts = document(tmp_path_factory.mktemp("ffo_pdf") / "accounts.pdf", FFO_PAGES)
    merlin_ffo_records(merlin, pdfs, accounts)
    m = done(merlin, "metrics", MERLIN)
    found = m["real_estate"]["ffo"]
    held = {name: series["2025"]["value"] for name, series in found["series"].items()}
    assert D(held["ffo"]) == D(297_893_000)
    assert D(held["vs_epra"]) == D(658_000) and D(held["vs_company"]) == D(-28_784_000)
    assert D(held["ffo_per_share"]).quantize(D("0.01")) == D("0.53")
    shows(figure(m, "payout_epra"), "79", 100, 0)  # it stays in its table
    page = first_page_of(merlin, MERLIN)
    assert "Precio / FFO, calculado" in page and "Reparto / FFO, calculado" in page
    assert "Reparto / beneficio EPRA" not in page


# The share count of a property company (final review, I1): its tagged accounts print neither the weighted
# average shares nor the basic EPS, so the count is checked against the diluted shares recorded for the year.
def merlin_count(root, pdfs):
    return run(root, "share-count", MERLIN, "--pdf", str(pdfs["accounts"]), "--page", "60",
               "--treasury-page", "63", "--ordinary", "563724899", "--treasury", "911241", "--as-of",
               "2025-12-31", "--quote", "represented by 563,724,899 fully subscribed and paid shares",
               "--quote", TREASURY, "--reason", "r")


def priced(root, company_id, price):
    done(root, "quote", company_id, "--price", price, "--date", "2026-12-22", "--currency", "EUR",
         "--source", "the price the test gives")
    page = first_page_of(root, company_id)
    rows = [line for line in page.splitlines() if line.startswith("| Precio / valor neto de los activos")]
    assert len(rows) == 1, page
    return rows[0].rsplit(" | ", 1)[1].rstrip(" |")


def test_a_merlin_count_is_checked_against_its_recorded_diluted_shares_and_prices_the_nav(merlin, pdfs):
    records = merlin_records(merlin, pdfs)
    code, count = merlin_count(merlin, pdfs)
    assert code == 0, count
    assert count["outstanding"] == 562_813_658
    assert count["cross_check"] == {"basis": "printed:diluted_shares", "fiscal_year": 2025,
                                    "reference": "562702000", "ratio": "1.000", "tolerance": "0.15"}
    assert priced(merlin, MERLIN, "12").startswith("0,78x")  # 562,813,658 x 12 / 8,660 M
    quoted = json.loads((merlin / "run.json").read_text(encoding="utf-8"))["references"]
    assert quoted["market.price_nav"]["values"]["current"]["text"].startswith("0,78x")  # in the prose too
    # the count rests on that measure: it cannot be taken away from under it
    ident = str(records["diluted_shares"]["id"])
    code, refused = run(merlin, "printed-measure", MERLIN, "remove", ident)
    assert code != 0 and refused["error"] == "printed_measure_backs_share_count", refused
    assert f"share-count remove {count['id']}" in refused["message"]
    other = str(records["nav"]["id"])
    done(merlin, "printed-measure", MERLIN, "remove", other)  # any other measure goes as before
    done(merlin, "printed-measure", MERLIN, "remove", str(records["diluted_shares_2024"]["id"]))
    done(merlin, "share-count", "remove", str(count["id"]))
    done(merlin, "printed-measure", MERLIN, "remove", ident)


def test_a_removed_count_that_rested_on_the_diluted_shares_is_named_in_the_run(merlin, pdfs):
    records = merlin_records(merlin, pdfs)
    count = merlin_count(merlin, pdfs)[1]
    done(merlin, "share-count", "remove", str(count["id"]))
    done(merlin, "printed-measure", MERLIN, "remove", str(records["diluted_shares"]["id"]))
    first_page_of(merlin, MERLIN)
    held = json.loads((merlin / "run.json").read_text(encoding="utf-8"))
    assert held.get("removed_share_counts") == [{"id": count["id"], "cross_check": count["cross_check"]}]
    assert [m["id"] for m in held["removed_measures"]] == [records["diluted_shares"]["id"]]
    record(merlin, MERLIN, pdfs, "diluted_shares", 2025, *one("562702", 64), quotes=[SHARES], pdf="accounts")
    again = merlin_count(merlin, pdfs)[1]
    first_page_of(merlin, MERLIN)
    held = json.loads((merlin / "run.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in held["judgements"]["share_counts"]] == [again["id"]]
    assert [c["id"] for c in held["removed_share_counts"]] == [count["id"]]


def test_without_the_diluted_shares_of_that_year_the_refusal_says_to_record_them(merlin, pdfs):
    merlin_records(merlin, pdfs, without=["diluted_shares"])  # those of 2024 are recorded all the same
    code, refused = merlin_count(merlin, pdfs)
    assert code != 0 and refused["error"] == "share_count_not_cross_checked", refused
    assert "record diluted_shares of 2025" in refused["message"]


def test_diluted_shares_taken_back_check_no_count(merlin, pdfs):
    records = merlin_records(merlin, pdfs)
    done(merlin, "printed-measure", MERLIN, "remove", str(records["diluted_shares"]["id"]))
    code, refused = merlin_count(merlin, pdfs)
    assert code != 0 and refused["error"] == "share_count_not_cross_checked", refused


def test_an_insur_count_is_checked_against_its_recorded_diluted_shares_and_prices_the_nav(insur, tmp_path):
    shutil.copytree(insur[0], tmp_path, dirs_exist_ok=True)
    pdf = document(tmp_path / "count.pdf", INSUR_PAGES)
    count = done(tmp_path, "share-count", INSUR_LEI, "--pdf", str(pdf), "--page", "85", "--treasury-page",
                 "86", "--ordinary", "18669031", "--treasury", "379093", "--as-of", "2025-12-31", "--quote",
                 "está compuesto por 18.669.031 acciones de 2 euros de valor nominal", "--quote",
                 OWN_SHARES, "--reason", "r")
    assert count["cross_check"]["basis"] == "printed:diluted_shares"
    assert count["cross_check"]["ratio"] == "0.998"
    assert priced(tmp_path, INSUR_LEI, "20").startswith("0,87x")  # 18,289,938 x 20 / 421,206 thousand
