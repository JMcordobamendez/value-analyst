"""Honest markers against real reports: each is a figure the source prints, written as a careful analyst
writes it, and all pass. Where the first try does not, the source does not say the currency or the scale near
the number, or the marker lacks a word; the refusal leads to the form that passes (decision 0019). The
extracts are not in git (decision 0011): a test whose extract is absent skips, or fails under
``VALOR_REQUIRE_PDF_GOLDEN=1``."""

import hashlib
import re
from functools import cache

import pytest
from test_notecheck import run
from test_pdf_check0_real import _extract

from valor.notecheck import check_note
from valor.snapshots import _pdf_text

ITX24, ITX18 = "INDITEX/2024-annual", "INDITEX/2018-annual"
PLX, DGE = "PLUXEE/2024-annual", "DIAGEO/2025-financial-statements"
NES24, NES22 = "NESTLE/2024-consolidated-fs", "NESTLE/2022-consolidated-fs"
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

HONEST = [
    (ITX24, 3, "38.632 M EUR", "Net sales (4) 38,632", "38,632", "millones"),
    (ITX24, 3, "38,6 mil M EUR", "Net sales (4) 38,632 35,947", "38,632", "millones"),
    (ITX24, 3, "57,8 %", "GROSS PROFIT 22,343 20,762 57.8%", "57.8", "%"),
    (ITX24, 3, "1,884 EUR", "EARNINGS PER SHARE, euros (10) 1.884", "1.884", "unidades"),
    (ITX24, 3, "-1.700 M EUR", "Income tax (25) (1,700)", "1,700", "millones"),
    (ITX24, 3, "-77 M EUR", "Financial results (9) (77)", "(77)", "millones"),
    (ITX24, 5, "196 M EUR", "Goodwill (17) 196 197 Property, plant and equipment", "196", "millones"),
    (ITX24, 5, "6.382 M EUR", "Cash and cash equivalents (21) 6,382 7,007", "6,382", "millones"),
    (ITX24, 5, "4.180 millones de euros", "Non-current lease liability (16) 4,180", "4,180", "millones"),
    (ITX24, 11, "359 M EUR", "The Group capitalised 359 million euros in 2024", "359", "millones"),
    (ITX24, 11, "358 M EUR", "359 million euros in 2024 (358 million euros in 2023)", "358", "millones"),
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
]


@cache
def text_of(name):
    return TEXT if name == SPANISH else _pdf_text(_extract(f"{name}.pdf").read_bytes()).text


def codes(tmp_path, name, page, figure, passage, printed, scale):
    data = text_of(name).encode()
    path = tmp_path / "report.txt"
    path.write_bytes(data)
    world = {**run(), "documents": [{"id": "doc-report", "kind": "pdf_report", "text_path": str(path),
                                     "text_sha256": hashlib.sha256(data).hexdigest()}]}
    marker = f"[dato: doc-report, p. {page}; «{passage}»; {printed}; {scale}]"
    return [f.code for f in check_note(f"El dato fue {figure} {marker}.", world).findings]


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", HONEST)
def test_an_honest_figure_of_a_real_report_passes(tmp_path, name, page, figure, passage, printed, scale):
    assert codes(tmp_path, name, page, figure, passage, printed, scale) == []


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", HONEST)
def test_the_same_figure_in_another_scale_or_currency_does_not(tmp_path, name, page, figure, passage,
                                                               printed, scale):
    other = re.sub("USD|CHF", "MXN", re.sub("EUR|euros", "GBP", figure))
    if other == figure:
        return  # no money
    assert "passage_currency" in codes(tmp_path, name, page, other, passage, printed, scale)
    wrong = {"millones": "miles", "miles": "millones"}.get(scale)
    if wrong:
        assert "passage_source_unit" in codes(tmp_path, name, page, figure, passage, printed, wrong)


# (the refused try, its code, the form it leads to)
LED = [
    # a note of the report that says no currency: the marker names the page of the statement
    (ITX18, 5, "24.025 M EUR", "Net sales in company-managed stores and online 24,025", "24,025", "millones",
     "passage_currency", {"scale": "millones, p. 3"}),
    # a row of one word
    (ITX24, 5, "196 M EUR", "Goodwill (17) 196 197", "196", "millones", "passage_too_short",
     {"passage": "Goodwill (17) 196 197 Property, plant and equipment"}),
    (NES24, 2, "91.354 M CHF", "Sales 3 91 354 92 998", "91 354", "millones", "passage_too_short",
     {"passage": "Notes 2024 2023 Sales 3 91 354 92 998"}),
    # Diageo gives its earnings per share in cents, under headings in dollars and in cents
    (DGE, 2, "105,9 centavos", "Basic earnings per share 105.9", "105.9", "unidades", "passage_currency",
     {"passage": "cents cents cents Basic earnings per share 105.9"}),
    # 1.234 rounded to 1,2 is 2.8 % less
    (SPANISH, 1, "-1,2 M EUR", "Resultado del ejercicio (1.234)", "1.234", "miles", "passage_value",
     {"figure": "-1,23 M EUR"}),
]


@pytest.mark.parametrize("name,page,figure,passage,printed,scale,code,change", LED)
def test_a_refused_try_has_a_form_that_passes(tmp_path, name, page, figure, passage, printed, scale, code,
                                              change):
    given = dict(figure=figure, passage=passage, printed=printed, scale=scale)
    assert code in codes(tmp_path, name, page, **given)
    assert codes(tmp_path, name, page, **{**given, **change}) == []


@pytest.mark.parametrize("name,page,figure,passage,printed,scale", [
    (DGE, 2, "105,9 USD", "cents cents cents Basic earnings per share 105.9", "105.9", "unidades"),
    (ITX24, 3, "22.343 %", "GROSS PROFIT 22,343 20,762 57.8%", "22,343", "%"),
    (ITX24, 3, "57,8 M EUR", "GROSS PROFIT 22,343 20,762 57.8%", "57.8", "millones"),
    (NES24, 2, "354 M CHF", "Notes 2024 2023 Sales 3 91 354 92 998", "354", "millones"),
    (NES24, 3, "816 M CHF", "Cash and cash equivalents 12/16 5 556 4 816", "816", "millones"),
])
def test_a_false_figure_of_a_real_report_does_not(tmp_path, name, page, figure, passage, printed, scale):
    assert codes(tmp_path, name, page, figure, passage, printed, scale) != []
