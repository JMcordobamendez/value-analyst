"""Whether a candidate is a bank this version answers (spec of banks, A): what ``cli.KIND_CHECKS`` asks
before any figure is computed. A figure that is not there is named as missing: never taken as zero, never as
passed."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, Val
from valor.metrics.bank import NO_TAG_GAP, figure
from valor.reasons import explain

LOANS_SHARE = Decimal("0.40")  # of total assets
INTEREST_SHARE = Decimal("0.50")  # of gross income, the mean of the two years
INSURANCE_LATER = Decimal("0.03")
INSURANCE_NEVER = Decimal("0.15")
NOT_READY_CODE = "kind_not_ready"
INSURER_CODE = "bank_with_insurer"

# what is asked, and how a person answers it and from where
RECORD = "con printed-measure, medida {measure}, --perimeter group"
INCOME = "desde la cuenta de pérdidas y ganancias consolidada de las cuentas anuales de {year}"
WANTED = {
    "customer_loans": ("los préstamos a clientes netos y sin bonos de {year}",
                       "desde el balance consolidado de las cuentas anuales de {year} o su nota de préstamos "
                       "a la clientela; la etiqueta no vale"),
    "net_interest_income": ("el margen de intereses de {year}", INCOME),
    "gross_income": ("el margen bruto de {year}", INCOME),
    "insurance_liabilities": ("los pasivos por seguros de {year} (o que no los hay)",
                              "desde el balance consolidado de las cuentas anuales de {year}; si no los hay, "
                              "con --absent, la página y el pasaje que lo muestra")}
# the gaps that only say that nobody has answered yet: any other says why what there is does not count
UNANSWERED = ("measure_not_recorded", "customer_loans_not_answered", NO_TAG_GAP)
TOTAL_ASSETS_MISSING = ("el activo total de {year} (sale del balance de las cuentas descargadas: vuelve a "
                        "descargarlas y, si sigue faltando, asigna con override el concepto que lo etiqueta)")
TWO_YEARS_MISSING = ("dos ejercicios de cuentas (vuelve a descargarlas cuando estén publicados los informes "
                     "anuales de dos ejercicios)")


class Refused(Exception):
    """A company the four figures say is not a bank this version answers."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _not_ready(message: str) -> Refused:
    return Refused(NOT_READY_CODE, message)


def _percent(share: Decimal) -> str:
    return f"{share * 100:.1f}".replace(".", ",") + " %"


def _asked(measure: str, value: Val, year: int) -> str:
    what, where = (text.format(year=year) for text in WANTED[measure])
    why = None if value.reason.startswith(UNANSWERED) else explain(value.reason)
    said = "" if why is None else f"; lo que hay no vale: {why}"
    return f"{what} ({RECORD.format(measure=measure)}, {where}{said})"


def check(g: Grid) -> list[str]:
    """What is missing, as Spanish phrases; empty when the company is a bank. Raises ``Refused``."""
    if len(g.years) < 2:
        return [TWO_YEARS_MISSING]
    before, last = g.years[-2], g.years[-1]
    wanted = [("customer_loans", before), ("customer_loans", last), ("net_interest_income", before),
              ("net_interest_income", last), ("gross_income", before), ("gross_income", last),
              ("insurance_liabilities", last)]
    found = {(m, y): figure(g, m, y) for m, y in wanted}
    values = {key: value.value for key, value in found.items()}
    missing = [_asked(m, value, y) for (m, y), value in found.items() if value.value is None]
    assets = g.v("total_assets", last).value
    if assets is None or assets <= 0:
        missing.append(TOTAL_ASSETS_MISSING.format(year=last))
    if missing:
        return missing
    insurance = values["insurance_liabilities", last] / assets
    said = _percent(insurance)
    if insurance > INSURANCE_NEVER:
        raise Refused(INSURER_CODE, f"Banco con aseguradora: los pasivos por seguros son el {said} del "
                                    "activo (más del 15 %), y el programa no lo analiza.")
    if insurance > INSURANCE_LATER:
        raise _not_ready(f"Banco con aseguradora dentro: los pasivos por seguros son el {said} del activo "
                         "(más del 3 %), y el programa todavía no lo responde.")
    loans = values["customer_loans", last] / assets
    if loans < LOANS_SHARE:
        raise _not_ready(f"Los préstamos a clientes son el {_percent(loans)} del activo (se piden al menos "
                         "el 40 %): el programa todavía no responde un banco que no vive de prestar.")
    if min(values["gross_income", y] for y in (before, last)) <= 0:
        raise _not_ready("El margen bruto no es positivo: el programa no puede comprobar que sea un banco "
                         "que vive del margen de intereses.")
    shares = [values["net_interest_income", y] / values["gross_income", y] for y in (before, last)]
    if (interest := sum(shares) / 2) < INTEREST_SHARE:
        raise _not_ready(f"El margen de intereses es el {_percent(interest)} del margen bruto (media de dos "
                         "ejercicios; se pide al menos el 50 %): el programa todavía no responde un banco "
                         "que vive de las comisiones.")
    return []
