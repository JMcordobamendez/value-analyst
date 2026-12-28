"""Whether a candidate is a bank this version answers (spec of banks, A): what ``cli.KIND_CHECKS`` asks
before any figure is computed. A figure that is not there is named as missing: never taken as zero, never as
passed. Figures that do not fit together (a wrong scale, a wrong line) are named too, to be looked at."""

from __future__ import annotations

from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal

from valor.calc import Grid, Val, signed
from valor.metrics.bank import NO_TAG_GAP, figure, tag
from valor.metrics.blocks import OFF_SCALE
from valor.reasons import explain

LOANS_SHARE = Decimal("0.40")  # of total assets
INTEREST_SHARE = Decimal("0.50")  # of gross income, the mean of the two years
INSURANCE_LATER = Decimal("0.03")
INSURANCE_NEVER = Decimal("0.15")
# Figures that fit together. No bank of the sample comes near these: past them the likeliest thing is a figure
# in another scale or from another line, so it is looked at before the company is judged by it.
INTEREST_OVER_GROSS = Decimal(2)  # the margin of interest is most of the gross margin, never twice it
CLOSE_TO_CLOSE = Decimal(5)  # no bank grows or shrinks its loans or its assets five times in a year
GROSS_ON_ASSETS = (Decimal("0.002"), Decimal("0.20"))  # banks earn a few per cent of their assets a year
# loans are never more than the assets: no constant is needed for that one
ROUNDING = Decimal("0.005")  # a record this close to the tag says the same, rounded (the spec's tolerance)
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
TOTAL_ASSETS_MISSING = ("el activo total de {year} (sale del balance de las cuentas descargadas: vuelve "
                        "a descargarlas y, si sigue faltando, asigna con override el concepto que lo "
                        "etiqueta)")
TWO_YEARS_MISSING = ("dos ejercicios de cuentas seguidos (vuelve a descargarlas cuando estén "
                     "publicados los informes anuales de dos ejercicios)")


class Refused(Exception):
    """A company the four figures say is not a bank this version answers."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _not_ready(message: str) -> Refused:
    return Refused(NOT_READY_CODE, message)


def _percent(share: Decimal, limit: Decimal) -> str:
    """``share`` in per cent, with one decimal, or with as many as it takes not to read as ``limit``."""
    for places in range(1, 9):
        step = Decimal(1).scaleb(-places)
        said = (share * 100).quantize(step, ROUND_HALF_UP)
        if said != limit * 100 or share == limit:
            break
    return f"{said:f}".replace(".", ",") + " %"


def _millions(value: Decimal) -> str:
    return f"{value / 1_000_000:,.1f}".replace(",", " ").replace(".", ",") + " millones"


def _unfit(first: str, one: Decimal, second: str, other: Decimal) -> str:
    return (f"{first} ({_millions(one)}) y {second} ({_millions(other)}) no encajan: mira la escala y la "
            "línea de los dos y corrige el que esté mal")


def _does_not_fit(g: Grid, values: dict[tuple[str, int], Decimal]) -> list[str]:
    """The pairs of figures that do not fit together, as Spanish phrases."""
    closes, out = g.years[-3:], []
    loans = {y: values.get(("customer_loans", y)) for y in closes}
    if len(closes) == 3:
        loans[closes[0]] = _noted(g, "customer_loans", closes[0]).value
    assets = {y: g.v("total_assets", y).value for y in closes[-2:]}
    for name, held in (("los préstamos a clientes", loans), ("el activo total", assets)):
        for before, after in zip(list(held), list(held)[1:], strict=False):
            one, other = held[before], held[after]
            if one is None or other is None:
                continue
            if max(one, other) > CLOSE_TO_CLOSE * min(one, other):
                out.append(_unfit(f"{name} de {before}", one, f"{name} de {after}", other))
    for y, total in assets.items():
        if total is None or total <= 0:
            continue
        lent, interest, gross = (values.get((m, y)) for m in ("customer_loans", "net_interest_income",
                                                              "gross_income"))
        if lent > total:
            out.append(_unfit(f"los préstamos a clientes de {y}", lent, f"el activo total de {y}", total))
        if gross > 0:
            if interest > INTEREST_OVER_GROSS * gross:
                out.append(_unfit(f"el margen de intereses de {y}", interest, f"el margen bruto de {y}",
                                  gross))
            if not GROSS_ON_ASSETS[0] * total <= gross <= GROSS_ON_ASSETS[1] * total:
                out.append(_unfit(f"el margen bruto de {y}", gross, f"el activo total de {y}", total))
    return out


def _noted(g: Grid, measure: str, y: int) -> Val:
    """The figure as noted, for the door: a record at another scale than its tag is no figure of any ratio,
    and the door still judges by it, or a year nobody asks again would let the company in."""
    found = figure(g, measure, y)
    if found.value is None and str(found.reason).startswith(OFF_SCALE):
        return replace(found, value=signed(g.recorded(measure, y)), reason=None)
    return found


def _insurance(g: Grid, y: int, found: Val) -> tuple[Decimal, str]:
    """The liabilities of insurance the check judges by, and what is said of them: a record does not beat a
    tag it does not round to; the larger of the two is taken, so that neither lets an insurer in."""
    tagged = tag(g, "insurance_liabilities", y).value
    if tagged is None or found.value is None or g.recorded("insurance_liabilities", y) is None:
        return found.value, ""
    if abs(found.value - tagged) <= ROUNDING * max(abs(found.value), abs(tagged)):
        return found.value, ""
    return max(found.value, tagged), (f" (la etiqueta y lo anotado no coinciden: se toma la mayor; la "
                                      f"etiqueta dice {_millions(tagged)} y lo anotado "
                                      f"{_millions(found.value)})")


def _asked(measure: str, value: Val, year: int) -> str:
    what, where = (text.format(year=year) for text in WANTED[measure])
    why = None if value.reason.startswith(UNANSWERED) else explain(value.reason)
    said = "" if why is None else f"; lo que hay no vale: {why}"
    return f"{what} ({RECORD.format(measure=measure)}, {where}{said})"


def check(g: Grid) -> list[str]:
    """What is missing, as Spanish phrases; empty when the company is a bank. Raises ``Refused``."""
    if len(g.years) < 2 or g.years[-1] - g.years[-2] != 1:
        return [TWO_YEARS_MISSING]
    before, last = g.years[-2], g.years[-1]
    wanted = [("customer_loans", before), ("customer_loans", last), ("net_interest_income", before),
              ("net_interest_income", last), ("gross_income", before), ("gross_income", last),
              ("insurance_liabilities", last)]
    found = {(m, y): _noted(g, m, y) for m, y in wanted}
    values = {key: value.value for key, value in found.items()}
    missing = [_asked(m, value, y) for (m, y), value in found.items() if value.value is None]
    assets = g.v("total_assets", last).value
    if assets is None or assets <= 0:
        missing.append(TOTAL_ASSETS_MISSING.format(year=last))
    if missing:
        return missing
    negative = [y for y in (before, last) if values["net_interest_income", y] < 0]
    if negative:
        return [f"el margen de intereses de {y} es negativo: mira su signo y, si está mal, anótalo "
                f"({RECORD.format(measure='net_interest_income')})" for y in negative]
    if unfit := _does_not_fit(g, values):
        return unfit
    liabilities, both = _insurance(g, last, found["insurance_liabilities", last])
    insurance = liabilities / assets
    if insurance > INSURANCE_NEVER:
        raise Refused(INSURER_CODE, "Banco con aseguradora: los pasivos por seguros son el "
                                    f"{_percent(insurance, INSURANCE_NEVER)} del activo (más del 15 %), y el "
                                    f"programa no lo analiza{both}.")
    if insurance > INSURANCE_LATER:
        raise _not_ready("Banco con aseguradora dentro: los pasivos por seguros son el "
                         f"{_percent(insurance, INSURANCE_LATER)} del activo (más del 3 %), y el programa "
                         f"todavía no lo responde{both}.")
    loans = values["customer_loans", last] / assets
    if loans < LOANS_SHARE:
        raise _not_ready(f"Los préstamos a clientes son el {_percent(loans, LOANS_SHARE)} del activo (se "
                         "piden al menos el 40 %): el programa todavía no responde un banco que no vive de "
                         "prestar.")
    if min(values["gross_income", y] for y in (before, last)) <= 0:
        raise _not_ready("El margen bruto no es positivo: el programa no puede comprobar que sea un banco "
                         "que vive del margen de intereses.")
    shares = [values["net_interest_income", y] / values["gross_income", y] for y in (before, last)]
    if (interest := sum(shares) / 2) < INTEREST_SHARE:
        raise _not_ready(f"El margen de intereses es el {_percent(interest, INTEREST_SHARE)} del margen "
                         "bruto (media de dos ejercicios; se pide al menos el 50 %): el programa todavía no "
                         "responde un banco que vive de las comisiones.")
    return []
