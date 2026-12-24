"""Honest markers against real reports: each is a figure the source prints, written as a careful analyst
writes it, and all pass. Where the first try does not, the source does not say the currency or the scale near
the number, or the marker lacks a word; the refusal leads to the form that passes (decision 0019). The
extracts are not in git (decision 0011): a test whose extract is absent skips, or fails under
``VALOR_REQUIRE_PDF_GOLDEN=1``."""

import hashlib
import re
from functools import cache
from pathlib import Path

import pytest
from test_notecheck import run
from test_pdf_check0_real import _extract

from valor.citations import printed_places, sources_of
from valor.documents import html_to_text
from valor.notecheck import check_note
from valor.snapshots import _pdf_text

HERE = Path(__file__).parent
ITX24, ITX18 = "INDITEX/2024-annual", "INDITEX/2018-annual"
PLX, DGE = "PLUXEE/2024-annual", "DIAGEO/2025-financial-statements"
NES24, NES22 = "NESTLE/2024-consolidated-fs", "NESTLE/2022-consolidated-fs"
ITX25, ITX19 = "INDITEX/2025-annual", "INDITEX/2019-annual"
PLX26, DGE26, NES23 = "PLUXEE/2026-annual", "DIAGEO/2026-financial-statements", "NESTLE/2023-consolidated-fs"
# Two reports of property companies, whole and in git: their places are the titles of their sections.
ESEF = {"MERLIN": "53e526fd5a7308e08807a0d61f969853837a3abd",
        "INSUR": "15f3f310aca734a6e29aff5bb0fdb58ed44084a5"}
MRL, INS = ESEF
MRL_INCOME = "CONSOLIDATED INCOME STATEMENT FOR 2025"
MRL_CASH = "CONSOLIDATED STATEMENT OF CASH FLOWS"
MRL_AREAS = "c) Geographical segment reporting"
MRL_BASIS = "2. Basis of presentation of the consolidated financial statements"
SPANISH = "spanish"  # a statement and its prose as a Spanish property company writes them
TEXT = """INMOBILIARIA EJEMPLO, S.A. Y SOCIEDADES DEPENDIENTES
CUENTA DE PÉRDIDAS Y GANANCIAS CONSOLIDADA DEL EJERCICIO 2024 (Miles de euros)
Notas 2024 2023
Importe neto de la cifra de negocios 23 148.012 117.334
Aprovisionamientos 23 (98.765) (77.123)
Gastos de personal 24 (9.876) (9.123)
Resultado de explotación 21.345 18.210
Beneficio por acción (euros) 8 0,98 0,71
La tasa de ocupación se situó en el 91,5 % a cierre y la renta media fue de 12,5 euros/m²/mes.
La superficie alquilable asciende a 152.345 m² y el Grupo cuenta con 1.204 viviendas en cartera.
El coste medio de la deuda fue del 4,35% y el LTV del 37,9%.
Se han vendido 245 viviendas por importe de 72,3 millones de euros.
Resultado del ejercicio (1.234) 5.678
\fNota 1. Bases de presentación."""

SCALES = ("unidades", "miles", "millones", "miles de millones")
HONEST = [
    (ITX24, 3, "38.632 M EUR", "Net sales (4) 38,632", "38,632", "millones"),
    (ITX24, 3, "38,6 mil M EUR", "Net sales (4) 38,632 35,947", "38,632", "millones"),
    (ITX24, 3, "57,8 %", "GROSS PROFIT 22,343 20,762 57.8%", "57.8", "%"),
    (ITX24, 3, "1,884 EUR", "EARNINGS PER SHARE, euros (10) 1.884", "1.884", "unidades"),
    (ITX24, 3, "-1.700 M EUR", "Income tax (25) (1,700)", "1,700", "millones"),
    (ITX24, 3, "-77 M EUR", "Financial results (9) (77)", "(77)", "millones"),
    (ITX24, 5, "196 M EUR", "Goodwill (17) 196 197 Property, plant and equipment", "196", "millones"),
    (ITX24, 5, "196 M EUR", "Goodwill (17) 196 197", "196", "millones"),
    (ITX24, 5, "6.382 M EUR", "Cash and cash equivalents (21) 6,382 7,007", "6,382", "millones"),
    (ITX24, 5, "4.180 millones de euros", "Non-current lease liability (16) 4,180", "4,180", "millones"),
    (ITX24, 11, "359 M EUR", "The Group capitalised 359 million euros in 2024", "359", "millones"),
    (ITX24, 11, "358 M EUR", "The Group capitalised 359 million euros in 2024 (358 million "
     "euros in 2023)", "358", "millones"),
    (ITX18, 3, "8.339 M EUR", "Property, plant and equipment (13) 8,339 7,644", "8,339", "millones"),
    (ITX18, 5, "24.025 M EUR", "Net sales in company-managed stores and online 24,025", "24,025",
     "millones, p. 3"),
    (PLX, 1, "250 M EUR", "Operating profit (EBIT) 250 135", "250", "millones"),
    (PLX, 1, "341 M EUR", "Recurring operating profit (Recurring EBIT) 341", "341", "millones"),
    (PLX, 1, "1.210 M EUR", "Total Revenues 5.1 1,210", "1,210", "millones"),
    (PLX, 1, "0,91 EUR", "Basic earnings per share (in euro) 11.2 0.91", "0.91", "unidades"),
    (PLX, 3, "-116 M EUR", "property, plant and equipment and intangible assets (116) (116)", "116",
     "millones"),
    (PLX, 3, "-57 M EUR", "Change in restricted cash related to the float 12.3 (57) (6)", "57", "millones"),
    (DGE, 2, "20.245 M USD", "Net sales 2 20,245", "20,245", "millones"),
    (DGE, 2, "20,2 mil M USD", "Net sales 2 20,245", "20,245", "millones"),
    (DGE, 2, "480 M USD", "Finance income 5 480 400", "480", "millones"),
    (DGE, 4, "2.538 M USD", "Profit for the year 2,538 4,166 4,479", "2,538", "millones"),
    (DGE, 4, "-1.114 M USD", "Taxation paid (1,114) (1,099) (1,443)", "1,114", "millones"),
    (NES24, 2, "91.354 M CHF", "Notes 2024 2023 Sales 3 91 354 92 998", "91 354", "millones"),
    (NES24, 2, "91.354 M CHF", "Sales 3 91 354 92 998", "91 354", "millones"),
    (NES24, 2, "366 M CHF", "Other revenue 366 353", "366", "millones"),
    (NES24, 2, "4,19 CHF", "Basic earnings per share 15 4.19", "4.19", "unidades"),
    (NES24, 2, "16,0 %", "Trading operating profit 16.0%", "16.0", "%"),
    (NES24, 3, "5.556 M CHF", "Cash and cash equivalents 12/16 5 556 4 816", "5 556", "millones"),
    (NES24, 3, "1.475 M CHF", "Employee benefits assets and reimbursement rights 10 1 475 962", "1 475",
     "millones"),
    (NES22, 2, "-51,7 mil M CHF", "Cost of goods sold (51 745) (45 468)", "51 745", "millones"),
    (NES22, 2, "9.270 M CHF", "shareholders of the parent (Net profit) 9 270", "9 270", "millones"),
    (SPANISH, 1, "148,0 M EUR", "Importe neto de la cifra de negocios 23 148.012", "148.012", "miles"),
    (SPANISH, 1, "-98,8 M EUR", "2024 2023 Importe neto de la cifra de negocios 23 148.012 117.334 "
     "Aprovisionamientos 23 (98.765)", "98.765", "miles"),
    (SPANISH, 1, "-9,9 M EUR", "Gastos de personal 24 (9.876)", "9.876", "miles"),
    (SPANISH, 1, "21.345 mil EUR", "Resultado de explotación 21.345", "21.345", "miles"),
    (SPANISH, 1, "0,98 EUR", "Beneficio por acción (euros) 8 0,98", "0,98", "unidades"),
    (SPANISH, 1, "91,5 %", "La tasa de ocupación se situó en el 91,5 %", "91,5", "%"),
    (SPANISH, 1, "12,5 EUR", "renta media fue de 12,5 euros/m²/mes", "12,5", "unidades"),
    (SPANISH, 1, "152.345 m²", "La superficie alquilable asciende a 152.345 m²", "152.345", "unidades"),
    (SPANISH, 1, "1.204 viviendas", "cuenta con 1.204 viviendas", "1.204", "unidades"),
    (SPANISH, 1, "4,35 %", "El coste medio de la deuda fue del 4,35%", "4,35", "%"),
    (SPANISH, 1, "72,3 M EUR", "por importe de 72,3 millones de euros", "72,3", "millones"),
    (SPANISH, 1, "245 viviendas", "Se han vendido 245 viviendas", "245", "unidades"),
    (SPANISH, 1, "-1,23 M EUR", "Resultado del ejercicio (1.234)", "1.234", "miles"),
    (ITX25, 3, "58,3 %", "Gross profit percentage - 58.3% 57.8%", "58.3", "%"),
    (ITX25, 3, "1,996 EUR", "EARNINGS PER SHARE, euros (10) 1.996 1.884", "1.996", "unidades"),
    (ITX25, 3, "6.220 M EUR", "NET PROFIT - 6,220 5,877", "6,220", "millones"),
    (ITX25, 9, "3.028 M EUR", "Indirect selling expenses 3,028 3,031", "3,028", "millones, p. 3"),
    (ITX25, 11, "1.707 M EUR", "amounts to 1,707 million euros at 31 January 2026", "1,707", "millones"),
    (ITX19, 9, "140 M EUR", "The Group capitalized EUR 140 million in 2019", "140", "millones"),
    (DGE26, 1, "19.643 M USD", "Net sales 2 19,643 20,245", "19,643", "millones"),
    (DGE26, 1, "-606 M USD", "Taxation 7 (606) (999)", "606", "millones"),
    (ITX25, 9, "162.083 empleados", "Total 118,698 42,554 28 803 162,083", "162,083", "unidades"),
    (DGE26, 1, "2.224 M de acciones", "Shares in issue excluding own shares 2,224 2,222", "2,224",
     "millones"),
    (NES23, 7, "27.888 M CHF", "Property, plant and equipment - owned 8.1 27 888", "27 888", "millones"),
    (NES23, 9, "0,9 mil millones de CHF", "would amount to CHF 0.9 billion (undiscounted)", "0.9",
     "miles de millones"),
    (PLX26, 1, "1.302 M EUR", "Total Revenues 5.1 1,302 1,287", "1,302", "millones"),
    (PLX26, 1, "360 M EUR", "Recurring operating profit (Recurring EBIT) 360 361", "360", "millones"),
    (PLX26, 1, "1,21 EUR", "Diluted earnings per share (in euro) 11.2 1.21", "1.21", "unidades"),
    (PLX26, 4, "67.933.248 acciones", "Bellon S.A.⁽¹⁾ 67,933,248 48.07 %", "67,933,248", "unidades"),
    (PLX26, 4, "48,07 %", "Bellon S.A.⁽¹⁾ 67,933,248 48.07 %", "48.07", "%"),
    (PLX, 4, "-62 M EUR", "Spin-off and rebranding costs⁽¹⁾ (62) (20)", "62", "millones"),
    (MRL, "CONSOLIDATED INCOME STATEMENT", "539,0 M EUR", "Revenue Notes 6 y 18 538,963 494,572", "538,963",
     "miles"),
    (MRL, MRL_INCOME, "539,0 M EUR", "Revenue Notes 6 y 18 538,963 494,572", "538,963", "miles"),
    (MRL, MRL_INCOME, "-55,2 M EUR", "Staff costs Note 18.c (55,243)", "55,243", "miles"),
    (MRL, MRL_INCOME, "493,8 M EUR", "Change in fair value of investment properties Note 7 493,846",
     "493,846", "miles"),
    (MRL, MRL_INCOME, "1,40 EUR",
     "EARNINGS PER SHARE FROM CONTINUING OPERATIONS (in €): Note 13.6 Basic 1.40", "1.40", "unidades"),
    (MRL, "8. Operating leases", "94,2 %", "% occupancy 2025 2024 Offices 94.2", "94.2", "%"),
    (MRL, MRL_BASIS, "28,9 %", "the Group had a leverage ratio of 28.9%", "28.9", "%"),
    (MRL, MRL_BASIS, "800 M EUR", "the maturity of a bond amounting to EUR 800 million", "800", "millones"),
    (MRL, MRL_CASH, "113,5 M EUR", "Changes in working capital- 113,519 31,825 Inventories (1,625) (3,029)",
     "113,519", "miles"),
    (MRL, "13. Equity", "9,80 EUR", "Issue price: EUR 9.80 per share", "9.80", "unidades"),
    (MRL, MRL_AREAS, "247,6 M EUR", "Madrid 247,639 46% 6,153,629 51%", "247,639", "miles"),
    (MRL, MRL_AREAS, "98,2 M EUR", "Catalonia 98,238 18%", "98,238", "miles"),
    (MRL, "7. Investment property", "403 M EUR", "Barcelona, Bilbao and Lisbon for EUR 403 million", "403",
     "millones"),
    (INS, "19. Administraciones Públicas y situación fiscal", "-45,7 M EUR",
     "Pasivos por impuestos diferidos - (45.661)", "45.661", "miles"),
    (INS, "18. Pasivos financieros", "110 M EUR",
     "un préstamo sindicado por un importe de 110 millones de euros", "110", "millones"),
    (INS, "16. Patrimonio neto", "5 M EUR", "se asigna un máximo de 5 millones de euros", "5", "millones"),
]


@cache
def text_of(name):
    if name in ESEF:
        return html_to_text((HERE / f"golden/esef/{name}/cache/{ESEF[name]}.body").read_bytes())
    return TEXT if name == SPANISH else _pdf_text(_extract(f"{name}.pdf").read_bytes()).text


def world_of(tmp_path, name):
    data = text_of(name).encode()
    path = tmp_path / "report.txt"
    path.write_bytes(data)
    return {**run(), "documents": [{"id": "doc-report",
                                    "kind": "esef_report" if name in ESEF else "pdf_report",
                                    "text_path": str(path), "text_sha256": hashlib.sha256(data).hexdigest()}]}


def place_of(page):
    return f"p. {page}" if isinstance(page, int) else page


def mark(page, passage, printed, scale):
    return f"[dato: doc-report, {place_of(page)}; «{passage}»; {printed}; {scale}]"


def codes(tmp_path, name, page, figure, passage, printed, scale):
    note = f"El dato fue {figure} {mark(page, passage, printed, scale)}."
    return [f.code for f in check_note(note, world_of(tmp_path, name)).findings]


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", HONEST)
def test_an_honest_figure_of_a_real_report_passes(tmp_path, name, page, figure, passage, printed, scale):
    assert codes(tmp_path, name, page, figure, passage, printed, scale) == []


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", HONEST)
def test_the_same_figure_in_another_scale_or_currency_does_not(tmp_path, name, page, figure, passage,
                                                               printed, scale):
    other = re.sub("USD|CHF", "MXN", re.sub("EUR|euros", "GBP", figure))
    if other != figure:
        assert "passage_currency" in codes(tmp_path, name, page, other, passage, printed, scale)
    scale, comma, where = scale.partition(",")
    if scale not in SCALES or figure.endswith("m²") or "viviendas" in figure:
        return  # a ratio; a count that the source prints in full
    for wrong in SCALES:
        if wrong != scale:
            found = codes(tmp_path, name, page, figure, passage, printed, wrong + comma + where)
            assert {"passage_source_unit", "passage_currency"} & {*found}, wrong  # Diageo has cents too


# (the refused try, its code, the form it leads to)
LED = [
    # a note of the report that says no currency: the marker names the page of the statement
    (ITX18, 5, "24.025 M EUR", "Net sales in company-managed stores and online 24,025", "24,025", "millones",
     "passage_currency", {"scale": "millones, p. 3"}),
    # a row with no word
    (ITX24, 5, "196 M EUR", "(17) 196 197", "196", "millones", "passage_too_short",
     {"passage": "Goodwill (17) 196 197"}),
    (ITX24, 11, "358 M EUR", "359 million euros in 2024 (358 million euros in 2023)", "358", "millones",
     "passage_too_short",
     {"passage": "The Group capitalised 359 million euros in 2024 (358 million euros in 2023)"}),
    # Diageo gives its earnings per share in cents, under headings in dollars and in cents
    (DGE, 2, "105,9 centavos", "Basic earnings per share 105.9", "105.9", "unidades", "passage_currency",
     {"passage": "cents cents cents Basic earnings per share 105.9"}),
    # 1.234 rounded to 1,2 is 2.8 % less
    (SPANISH, 1, "-1,2 M EUR", "Resultado del ejercicio (1.234)", "1.234", "miles", "passage_value",
     {"figure": "-1,23 M EUR"}),
    (ITX25, 9, "3.028 M EUR", "Indirect selling expenses 3,028 3,031", "3,028", "millones",
     "passage_currency", {"scale": "millones, p. 3"}),
    (DGE26, 1, "78,1 centavos", "Basic earnings per share 78.1 105.9", "78.1", "unidades", "passage_currency",
     {"passage": "cents cents cents Basic earnings per share 78.1 105.9"}),
    (MRL, "8. Operating leases", "97,0 %", "Shopping centers 97.0 96.5", "97.0", "%", "passage_source_unit",
     {"passage": "% occupancy 2025 2024 Offices 94.2 93.7 Shopping centers 97.0"}),
    (MRL, "2. Basis of presentation", "28,9 %", "the Group had a leverage ratio of 28.9%", "28.9", "%",
     "citation_section_missing", {"page": MRL_BASIS}),
    (INS, "19. Administraciones Públicas", "-45,7 M EUR", "Pasivos por impuestos diferidos - (45.661)",
     "45.661", "miles", "citation_section_missing",
     {"page": "19. Administraciones Públicas y situación fiscal"}),
    # a note with tables in thousands and in millions
    (MRL, "14. Current and non-current financial liabilities", "8,3 M EUR", "Liability interest rate 8,260",
     "8,260", "miles", "passage_source_unit", {"scale": f"miles, {MRL_INCOME}"}),
]


@pytest.mark.parametrize("name,page,figure,passage,printed,scale,code,change", LED)
def test_a_refused_try_has_a_form_that_passes(tmp_path, name, page, figure, passage, printed, scale, code,
                                              change):
    given = dict(page=page, figure=figure, passage=passage, printed=printed, scale=scale)
    assert code in codes(tmp_path, name, **given)
    assert codes(tmp_path, name, **{**given, **change}) == []


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", [
    (DGE, 2, "105,9 USD", "cents cents cents Basic earnings per share 105.9", "105.9", "unidades"),
    (ITX24, 3, "22.343 %", "GROSS PROFIT 22,343 20,762 57.8%", "22,343", "%"),
    (ITX24, 3, "57,8 M EUR", "GROSS PROFIT 22,343 20,762 57.8%", "57.8", "millones"),
    (NES24, 2, "354 M CHF", "Notes 2024 2023 Sales 3 91 354 92 998", "354", "millones"),
    (DGE26, 1, "2.224 M USD", "Shares in issue excluding own shares 2,224 2,222", "2,224", "millones"),
    (NES24, 3, "816 M CHF", "Cash and cash equivalents 12/16 5 556 4 816", "816", "millones"),
])
def test_a_false_figure_of_a_real_report_does_not(tmp_path, name, page, figure, passage, printed, scale):
    assert codes(tmp_path, name, page, figure, passage, printed, scale) != []


# A share beside a total: the source does not say in one place which scale is of the number, so none passes.
@pytest.mark.parametrize("name,page,passage,printed,figures", [
    (MRL, "13. Equity", "The disposals of 417,456 treasury shares", "417,456",
     {"unidades": "417.456 acciones", "miles": "417.456 miles de acciones"}),
    (INS, "16. Patrimonio neto", "Acciones propias al cierre del ejercicio 2025 379.093 2 9,64 3.656", "9,64",
     {"unidades": "9,64 EUR", "miles": "9,64 miles de EUR"}),
    (INS, "16. Patrimonio neto", "Valor nominal (euros) Precio medio de adquisición (euros) Coste total de "
     "adquisición (miles de euros) Acciones propias al cierre del ejercicio 2025 379.093 2 9,64", "9,64",
     {"unidades": "9,64 EUR", "miles": "9,64 miles de EUR"})])
def test_a_row_of_a_share_and_a_total_proves_neither(tmp_path, name, page, passage, printed, figures):
    for scale, figure in figures.items():
        assert codes(tmp_path, name, page, figure, passage, printed, scale) == ["passage_source_unit"]


# ---- the sweep -----------------------------------------------------------------------------------------

UNIT_OF = {"unidades": "", "miles": "miles de ", "millones": "M ", "miles de millones": "mil M "}
# Statements whose every row but those per share is in one scale, which was read by eye.
SWEPT = [(ITX24, (3, 5), "millones", "EUR", 30), (ITX18, (3,), "millones", "EUR", 20),
         (ITX25, (3,), "millones", "EUR", 5),
         (PLX, (1, 3), "millones", "EUR", 20), (PLX26, (1,), "millones", "EUR", 10),
         (DGE, (2, 4), "millones", "USD", 35), (DGE26, (1,), "millones", "USD", 8),
         (NES24, (2, 3), "millones", "CHF", 15), (NES23, (2,), "millones", "CHF", 10),
         (NES22, (2,), "millones", "CHF", 10),
         (MRL, (MRL_INCOME, "8. Operating leases", "14. Current and non-current financial liabilities"),
          "miles", "EUR", 50),
         (INS, ("10. Inversiones inmobiliarias", "18. Pasivos financieros", "20. Ingresos y gastos"),
          "miles", "EUR", 50)]


def rows_of(source, page, sep):
    """The rows of a statement as a writer copies them: the label, any note number, and the first figure."""
    text = max(printed_places(source, place_of(page), {}), key=len)
    number = rf"[0-9]{{1,3}}(?:{re.escape(sep)}[0-9]{{3}})+|[0-9]{{3}}"
    row = re.compile(r"(?m)^([^\W\d_][^\n\d«»\[\]]{9,70})\s"
                     rf"((?:\([0-9]{{1,2}}\)\s)?\(?)({number})(?=(\)?)(?:\n| [(0-9]))")
    for m in row.finditer(text):
        if len(re.findall(r"[^\W\d_]{2,}", m[1])) > 1 and "..." not in m[1]:
            minus = "-" if m[2].endswith("(") and m[4] else ""
            yield " ".join(f"{m[1]} {m[2]}{m[3]}{m[4]}".split()), m[3], minus + m[3].replace(sep, ".")


@pytest.mark.parametrize("name,pages,scale,currency,least", SWEPT)
def test_no_row_of_a_statement_passes_in_another_scale(tmp_path, name, pages, scale, currency, least):
    """Every row of a statement, written in each scale: the true one passes and no other does."""
    world = world_of(tmp_path, name)
    source, = sources_of(world).values()
    sep = " " if name.startswith("NESTLE") else "." if name == INS else ","
    rows = [(page, *row) for page in pages for row in dict.fromkeys(rows_of(source, page, sep))]
    assert len(rows) >= least
    for tried, unit in UNIT_OF.items():
        note = "\n\n".join(f"Son {figure} {unit}{currency} {mark(page, passage, printed, tried)}."
                           for page, passage, printed, figure in rows)
        refused = {f.line // 2: f.code for f in check_note(note,
                                                           world).findings if f.code != "uncited_number"}
        passed = [row for i, row in enumerate(rows) if i not in refused]
        if tried != scale:
            assert passed == [], tried
        else:  # some rows of a real report do need a longer passage
            assert len(passed) >= 0.85 * len(rows), [(rows[i][1], code) for i, code in refused.items()]
