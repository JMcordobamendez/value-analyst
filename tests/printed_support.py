"""A made-up measure of the catalogue recorded on a one-page PDF, for the tests of the machinery."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pdf_support import NOTE, Page, make_pdf

from valor import printed
from valor.model import Fact, Source, Status
from valor.store import Company, Store

LINES = ("Cargos regulatorios en ingresos 29,5 millones",
         "Cargos regulatorios en gastos 4,0 millones",
         "Acciones emitidas 1.000 y en autocartera (20)",
         "Resultado de cobertura 30 y (12) millones",
         "Ratio de cobertura 243,5 %",
         "Importe bruto 203, reaseguro (46), y 46 del año anterior",
         "Resultado de cobertura 12 y (30) millones",
         "Resultado de cobertura 30, (10) y (20) millones",
         "Importe de 5 y en autocartera 20 millones",
         "Ajuste de 30, (10) y (20) millones",
         "Ajuste de 20 millones y en autocartera 20 millones")


def page_of(lines):
    return Page(title="Cifras", years=None, note=NOTE, rows=tuple((line, None, None) for line in lines))
PAGE = page_of(LINES)
INCOME, COSTS = "Cargos regulatorios en ingresos 29,5", "Cargos regulatorios en gastos 4,0"


def recording(tmp_path, monkeypatch):
    """Yields ``run(definition, quotes, **given)``, which records that measure; wrap it in a fixture."""
    pdf = make_pdf(tmp_path / "informe.pdf", [PAGE])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))
    facts = [Fact("lei:X", "revenue", 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                  value=Decimal(1), unit="EUR", currency="EUR")]

    def run(definition, quotes, **given):
        monkeypatch.setitem(printed.catalogue(), definition.id, definition)
        return printed.add_printed_measure(
            store, company_id="lei:X", measure=definition.id, fiscal_year=2025, pdf=pdf, quotes=quotes,
            reason="read on the page", facts=facts, today=date(2026, 12, 27), reporting_currency="EUR",
            **given)

    yield run
    store.close()


def measure(ident="made_up", unit="money", **given):
    return printed.MeasureDef(ident, "Inventada", unit, "value", False, False, "test", **given)
