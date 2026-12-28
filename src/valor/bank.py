"""Whether a candidate is a bank this version answers (spec of banks, A): what ``cli.KIND_CHECKS`` asks
before any figure is computed. A figure that is not there is named as missing: never taken as zero, never as
passed. Figures that do not fit together (a wrong scale, a wrong line) are named too, to be looked at: a real
bank can have them, so a person may say they were looked at, and that lifts those figures and no others."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from valor.calc import Grid, Val, signed
from valor.metrics.bank import CONFLICT_GAP, NO_TAG_GAP, SIGN_GAP, figure, tag
from valor.metrics.blocks import OFF_SCALE
from valor.printed import names_debt_securities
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
UNITS = Decimal(1000)  # a figure still within what it may be after times a thousand may be in another scale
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


@dataclass(frozen=True)
class Look:
    """One limit passed by the figures of a year: asked to be looked at, until a person says it was."""

    limit: str
    year: int
    figures: tuple[tuple[str, str], ...]  # (measure@year, amount): a figure that changes is asked again
    what: str  # the figures in words, for the report
    said: str  # what is asked

    def key(self) -> tuple[str, int, tuple[tuple[str, str], ...]]:
        return self.limit, self.year, self.figures

    def as_item(self) -> dict[str, Any]:
        return {"limit": self.limit, "year": self.year, "figures": dict(self.figures), "what": self.what}


def _key(item: Mapping[str, Any]) -> tuple[str, int, tuple[tuple[str, str], ...]]:
    return item["limit"], item["year"], tuple(sorted(item["figures"].items()))


def still_holds(g: Grid, looked: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Of what was looked at, what is still so: an entry whose figures all changed says nothing."""
    held = {look.key() for look in looks(g)}
    out = [{**entry, "items": [i for i in entry["items"] if _key(i) in held]} for entry in looked]
    return [entry for entry in out if entry["items"]]


ANSWER = ("si está bien así, dilo con tus palabras: `valor fetch` con --kind bank, --kind-reason y "
          "--checked")


def _look(limit: str, year: int, parts: list[tuple[str, str, int, Decimal]], said: str | None = None) -> Look:
    """``parts`` are (words, measure, year, amount); ``said`` is what is asked, when not that two figures do
    not fit."""
    what = " y ".join(f"{words} de {y} ({_millions(amount)})" for words, _, y, amount in parts)
    if said is None:
        said = f"{what} no encajan: mira la escala y la línea y corrige lo que esté mal"
    figures = tuple(sorted((f"{measure}@{y}", f"{amount.normalize():f}") for _, measure, y, amount in parts))
    return Look(limit, year, figures, what, f"{said}; {ANSWER}")


LOANS = "los préstamos a clientes"
ASSETS = "el activo total"
INTEREST = "el margen de intereses"
GROSS = "el margen bruto"
INSURANCE = "los pasivos por seguros"


def _does_not_fit(g: Grid, values: dict[tuple[str, int], Decimal]) -> list[Look]:
    """What passes a limit: two figures that do not fit, a figure that may be in another scale, a negative
    margin of interest."""
    closes, out = g.years[-3:], []
    loans = {y: values.get(("customer_loans", y)) for y in closes}
    if len(closes) == 3:
        loans[closes[0]] = _noted(g, "customer_loans", closes[0]).value
    assets = {y: g.v("total_assets", y).value for y in closes[-2:]}
    for limit, words, measure, held in (("close_to_close_loans", LOANS, "customer_loans", loans),
                                        ("close_to_close_assets", ASSETS, "total_assets", assets)):
        for before, after in zip(list(held), list(held)[1:], strict=False):
            one, other = held[before], held[after]
            if one is None or other is None:
                continue
            if max(one, other) > CLOSE_TO_CLOSE * min(one, other):
                pair = [(words, measure, before, one), (words, measure, after, other)]
                out.append(_look(limit, after, pair))
    for y, total in assets.items():
        if total is None or total <= 0:
            continue
        lent, interest, gross = (values[m, y] for m in ("customer_loans", "net_interest_income",
                                                        "gross_income"))
        of_loans = (LOANS, "customer_loans", y, lent)
        of_interest = (INTEREST, "net_interest_income", y, interest)
        of_gross, of_assets = (GROSS, "gross_income", y, gross), (ASSETS, "total_assets", y, total)
        if lent > total:
            out.append(_look("loans_over_assets", y, [of_loans, of_assets]))
        if 0 < lent * UNITS <= total:
            out.append(_look("loans_scale", y, [of_loans, of_assets]))
        if interest < 0:
            out.append(_look("negative_interest", y, [of_interest],
                             f"{INTEREST} de {y} es negativo: mira su signo y, si está mal, anótalo "
                             f"({RECORD.format(measure='net_interest_income')})"))
        if gross > 0:
            if interest > INTEREST_OVER_GROSS * gross:
                out.append(_look("interest_over_gross", y, [of_interest, of_gross]))
            if 0 < interest * UNITS <= INTEREST_OVER_GROSS * gross:
                out.append(_look("interest_scale", y, [of_interest, of_gross]))
            if not GROSS_ON_ASSETS[0] * total <= gross <= GROSS_ON_ASSETS[1] * total:
                out.append(_look("gross_on_assets", y, [of_gross, of_assets]))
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


def _with_bonds(g: Grid) -> list[str]:
    """The records of loans whose quotation names debt securities: the line with bonds is not the loans."""
    out = []
    for y in g.years[-3:]:
        entry = g.recorded("customer_loans", y)
        if entry is not None and names_debt_securities(
                [*entry.get("quotes", ()), *([entry["definition"]] if entry.get("definition") else [])]):
            out.append(f"los préstamos a clientes de {y}: lo anotado incluye valores representativos de "
                       "deuda; quítalo y anota la línea sin bonos (la nota de préstamos a la clientela la "
                       "trae)")
    return out


def _refuse_insurer(liabilities: Decimal, assets: Decimal, both: str) -> None:
    insurance = liabilities / assets
    if insurance > INSURANCE_NEVER:
        raise Refused(INSURER_CODE, "Banco con aseguradora: los pasivos por seguros son el "
                                    f"{_percent(insurance, INSURANCE_NEVER)} del activo (más del 15 %), y el "
                                    f"programa no lo analiza{both}.")
    if insurance > INSURANCE_LATER:
        raise _not_ready("Banco con aseguradora dentro: los pasivos por seguros son el "
                         f"{_percent(insurance, INSURANCE_LATER)} del activo (más del 3 %), y el programa "
                         f"todavía no lo responde{both}.")


def _insurer_by_tag(g: Grid) -> None:
    """The tag alone refuses an insurer inside, before anything is asked: no record beats it downwards."""
    if not g.years:
        return
    last = g.years[-1]
    tagged, assets = tag(g, "insurance_liabilities", last).value, g.v("total_assets", last).value
    if tagged is None or assets is None or assets <= 0 or tagged / assets <= INSURANCE_LATER:
        return
    liabilities, both = _insurance(g, last, _noted(g, "insurance_liabilities", last))
    _refuse_insurer(tagged if liabilities is None else liabilities, assets, both)


def _asks(g: Grid) -> tuple[list[str], dict[str, Any]]:
    """What is still missing, as Spanish phrases, and the figures read."""
    if len(g.years) < 2 or g.years[-1] - g.years[-2] != 1:
        return [TWO_YEARS_MISSING], {}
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
    insurance = found["insurance_liabilities", last]
    contradicted = tag(g, "insurance_liabilities", last).reason or ""
    if insurance.value == 0 and contradicted.startswith((CONFLICT_GAP, SIGN_GAP)):
        missing.append(f"los pasivos por seguros de {last}: un «no los hay» no vale, porque "
                       f"{explain(contradicted)}; anota la cifra del balance "
                       f"({RECORD.format(measure='insurance_liabilities')})")
    return missing, {"found": found, "values": values, "assets": assets}


def _all_looks(g: Grid, read: Mapping[str, Any]) -> list[Look]:
    last, assets = g.years[-1], read["assets"]
    out = _does_not_fit(g, read["values"])
    liabilities = read["values"]["insurance_liabilities", last]
    if (tag(g, "insurance_liabilities", last).value is None
            and g.recorded("insurance_liabilities", last) is not None and 0 < liabilities * UNITS <= assets):
        out.append(_look("insurance_scale", last, [(INSURANCE, "insurance_liabilities", last, liabilities),
                                                   (ASSETS, "total_assets", last, assets)]))
    return out


def looks(g: Grid) -> list[Look]:
    """Every limit the figures pass, looked at or not; none while a figure is still missing."""
    missing, read = _asks(g)
    return [] if missing else _all_looks(g, read)


def check(g: Grid, looked: Iterable[Mapping[str, Any]] = ()) -> list[str]:
    """What is missing, as Spanish phrases; empty when the company is a bank. ``looked`` is what a person said
    was looked at (``Look.as_item`` under ``items``). Raises ``Refused``."""
    _insurer_by_tag(g)
    missing, read = _asks(g)
    if missing := [*_with_bonds(g), *missing]:
        return missing
    lifted = {_key(item) for entry in looked for item in entry["items"]}
    if unfit := [look.said for look in _all_looks(g, read) if look.key() not in lifted]:
        return unfit
    before, last = g.years[-2], g.years[-1]
    found, values, assets = read["found"], read["values"], read["assets"]
    liabilities, both = _insurance(g, last, found["insurance_liabilities", last])
    _refuse_insurer(liabilities, assets, both)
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
