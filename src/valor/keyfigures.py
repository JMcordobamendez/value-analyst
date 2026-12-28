"""The key figures of the summary: for each row an ordered list of measures, the preferred one and
its fallbacks, and the rule that picks which is shown.

A fallback is used only when the preferred measure is ``missing`` (a gap), never when it is
``not_meaningful`` (a rule: no figure is the answer). A fallback is refused when its mark carries C
(a combined, carve-out year) or when it is the single-year ROIC of a company with client funds; the
row then shows «—» and its footnote says why the preferred is missing and which fallback was not
used. Pure: it reads the analysis dict and imports nothing of the report."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from valor import docmarks, reasons
from valor.calc import missing
from valor.marks import split_mark
from valor.metrics.equity import ONLY_DIVIDENDS
from valor.model import Status
from valor.printed import qualifier_defs, qualifiers_es
from valor.reasons import year_ranges

FALLBACK_NOTE = "{preferred} no está disponible ({why}): se muestra {shown}"
REFUSAL_COMBINED = ("su cifra incluye un año de cuentas combinadas, anterior a la separación de la "
                    "empresa (marca C)")
REFUSAL_COMBINED_FROM = ("su cifra incluye {year}, un ejercicio de cuentas combinadas, anterior a la "
                         "separación de la empresa (marca C)")
REFUSAL_COMBINED_CAGR = ("el crecimiento a {n} años partiría de {year}, un ejercicio de cuentas combinadas, "
                         "anterior a la separación de la empresa (marca C)")
REFUSAL_CLIENT_FUNDS_ROIC = ("la empresa guarda dinero de clientes y el ROIC de un solo año da saltos con "
                             "ese dinero: sin media no es una cifra fiable")
SIMPLE_FCF_NOTE = ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
                   "estimar el capex de mantenimiento: se muestra porque el FCF de caja no está disponible "
                   "({why})")
SIMPLE_FCF_BEFORE_LEASES_NOTE = ("FCF simple antes de arrendamientos = caja de las operaciones − capex "
                                 "total, sin estimar el capex de mantenimiento: se muestra porque el FCF de "
                                 "caja no está disponible ({why})")
# The same two figures as the third link of the yields of the first page: there they stand in for the
# normalised FCF, not for the cash one
SIMPLE_YEAR_NOTE = ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
                    "estimar el capex de mantenimiento: se muestra porque el FCF normalizado no está "
                    "disponible ({why})")
SIMPLE_YEAR_BEFORE_LEASES_NOTE = ("FCF simple antes de arrendamientos = caja de las operaciones − capex "
                                  "total, sin estimar el capex de mantenimiento: se muestra porque el FCF "
                                  "normalizado no está disponible ({why})")
TOTAL_CAPEX_NOTE = ("FCF normalizado con todo el capex = el mismo cálculo restando todo el capex en lugar "
                    "del de mantenimiento, que no se puede estimar ({why}): es una cifra más baja que el "
                    "FCF normalizado.")
CYCLICAL_NOTE = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango "
                 "cubre los {n} últimos.")
# The names a reason gives to the first figure that is not meaningful when the maintenance capex is the one:
# the estimate itself, its floor (a depreciation that is not positive) and its two growth parts
YIELD_ROW = "Rentabilidad FCF normalizado"
MAINTENANCE_CHAIN = ("maintenance_capex", "capex_floor", "growth_capex", "growth_capex_intangibles")
CFO_CLIENT_FUNDS_NOTE = "La caja de las operaciones incluye la variación de los fondos de clientes"
INTEREST_PAID_BASE = ("Cobertura sobre intereses pagados: los intereses pagados son caja del estado de "
                      "flujos de efectivo y pueden incluir intereses de arrendamientos y de deudas que no "
                      "son la financiera")
INTEREST_PAID_NOTE = (INTEREST_PAID_BASE
                      + "; la cobertura sobre el gasto financiero no está disponible ({why})")
FEWER_YEARS_NOTE = ("Crecimiento anual compuesto sobre {n} años, no sobre 10: {preferred} no está "
                    "disponible ({why})")

WHOLE_CASH = " (toda la caja)"      # the label says the basis: the cash the engine subtracts is all of it
OWN_CASH_ONLY = " (solo caja propia)"  # the second basis, with the company's own cash
# Under the key figures when own cash leads them: where the rows on all the cash went
OWN_CASH_HEADLINE_NOTE = ("Las rentabilidades sobre el VE y la deuda neta usan solo la caja propia; con "
                          "toda la caja, que incluye dinero ligado a los vales o fondos de clientes, están "
                          "en la sección 4")
WINDOW_NOMINAL = {"last5": "5 años", "full": "periodo completo", "judgement": "ventana por criterio"}


def years_text(n: int) -> str:
    return f"{n} año" if n == 1 else f"{n} años"


def window_label(base: str, window: str, cell: dict[str, Any] | None) -> str:
    """The label of a mean or a yield over a window, with the years it actually used: the last five
    of a four-year history are four. A figure that is not there (or has no trace of its years)
    shows the window by name."""
    used = ((cell or {}).get("detail") or {}).get("years_used") if (
        cell and cell.get("value") is not None) else None
    if used is None:
        return f"{base} ({WINDOW_NOMINAL[window]})"
    span = years_text(len(used)) if used else "sin años"  # a figure with a value and no years
    if window == "last5":
        return f"{base} ({span})"
    return f"{base} ({WINDOW_NOMINAL[window]}, {span})"


def _float_cells(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    cells = ((analysis.get("series") or {}).get("solidity") or {}).get("client_float") or {}
    return [c or {} for c in cells.values()]


def _holds_own_cash(analysis: dict[str, Any], year: int | str | None) -> bool:
    """An own cash says that there were client funds in its year, and nothing of another. With no ``year``,
    that of any year does (the series of the second basis is there only when there is a record)."""
    own = (analysis.get("market") or {}).get("own_cash")
    if year is not None:
        return bool(own) and str(own.get("fiscal_year")) == str(year)
    return bool(own) or "net_debt_own_cash" in ((analysis.get("series") or {}).get("solidity") or {})


def has_client_funds(analysis: dict[str, Any], year: int | str | None = None) -> bool:
    """The one rule of the report for «this company has client funds» (in ``year`` when given): it has an
    own cash, or the year has money on a client funds line (``client_funds_years`` of the analysis). An
    analysis without that list is read by its float variant: a figure, or only the obligations missing
    (the calculation names the first missing line, the assets)."""
    if _holds_own_cash(analysis, year) or any(
            year is None or str(y) == str(year) for y in analysis.get("client_funds_years", ())):
        return True
    cells = ((analysis.get("series") or {}).get("solidity") or {}).get("client_float") or {}
    return any(c.get("value") is not None
               or str(c.get("reason") or "").startswith("missing_input:client_funds_obligations")
               for key, c in ((k, v or {}) for k, v in cells.items()) if year is None or key == str(year))


@dataclass(frozen=True)
class Measure:
    label: str                      # the row label when this is the measure shown
    cell: dict[str, Any] | None
    kind: str                       # how ``report.figure`` formats it
    note: str | None = None         # the footnote when it is a fallback that is shown (default FALLBACK_NOTE)
    extra: tuple[str, ...] = ()     # fixed footnotes that go with it when shown
    n: int | None = None            # the years of a CAGR, for FEWER_YEARS_NOTE
    refuse_with_funds: bool = False  # the single-year ROIC of a company with client funds
    ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None  # the range: (low, high)


@dataclass(frozen=True)
class Choice:
    label: str
    kind: str
    cell: dict[str, Any] | None     # None: the row shows «—»
    footnotes: tuple[tuple[str, tuple[int, ...]], ...] = ()  # (template with {years}, years)
    ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None = None  # the range of the cell shown
    short: str = ""  # the row in a few words, for the line of quality marks: no comma and no semicolon
    then: tuple[str, dict[str, Any], str] | None = None  # (text with {x}, a second cell, its format)


def has_value(cell: dict[str, Any] | None) -> bool:
    return cell is not None and cell.get("value") is not None


def _fill(template: str, **parts: str) -> str:
    for key, text in parts.items():
        template = template.replace("{" + key + "}", text)
    return template


def _combined_text(measure: Measure) -> str:
    """Why a figure with mark C is refused, naming the year of combined accounts it starts from (a
    growth) or includes (a mean or a single year): the earliest year of its trace."""
    cell = measure.cell or {}
    years = {int(y) for y in (cell.get("detail") or {}).get("years_used", ())}
    for text in cell.get("inputs", ()):
        years.update(int(y) for y in re.findall(r"@(\d{4})", text))
    if not years:
        return REFUSAL_COMBINED
    return _fill(REFUSAL_COMBINED_CAGR if measure.n else REFUSAL_COMBINED_FROM,
                 year=str(min(years)), n=str(measure.n or ""))


def _empty_sentence(fallback: Measure, preferred: Measure, why: str, years: tuple[int, ...],
                    first_year: int | None = None) -> str | None:
    """What the note says of a fallback with no value. The preferred's reason already covers one that
    fails for the same reason (said once, so two rows can share a note); the same reason in other years
    says so; a different one is said in full."""
    template, own_years = reasons.cell_text(str((fallback.cell or {}).get("reason") or "not_computed"),
                                            first_year=first_year)
    if template == why:
        if own_years == years:
            return None
        return f"no se usa {fallback.label}, por el mismo motivo en {year_ranges(own_years)}"
    said = _fill(template, years=year_ranges(own_years))
    # «no significativa: …» is a sentence of its own, not a cause that «porque» can introduce
    return f"no se usa {fallback.label}" + (": " if said.startswith("no signific") else " porque ") + said


def _refusal(measure: Measure, client_funds: bool) -> str | None:
    if "C" in split_mark(str((measure.cell or {}).get("mark") or "")):
        return _combined_text(measure)
    if measure.refuse_with_funds and client_funds:
        return REFUSAL_CLIENT_FUNDS_ROIC
    return None


def is_rule(cell: dict[str, Any] | None) -> bool:
    """A figure that is not meaningful by a rule of its own: it has no fallback. One that is not
    meaningful only because the maintenance capex is (its reason names the first figure that was not
    meaningful) is a gap of the estimate, and the twin with the whole capex may have a figure."""
    if (cell or {}).get("status") != Status.NOT_MEANINGFUL.value:
        return False
    culprit = re.match(r"input_not_meaningful:([a-z_]+)", str((cell or {}).get("reason") or ""))
    return culprit is None or culprit.group(1) not in MAINTENANCE_CHAIN


def choose(measures: Sequence[Measure], *, client_funds: bool, first_year: int | None = None) -> Choice:
    first, *fallbacks = measures
    if has_value(first.cell):
        return Choice(first.label, first.kind, first.cell, ends=first.ends)
    why, years = reasons.cell_text(str((first.cell or {}).get("reason") or "not_computed"),
                                  first_year=first_year)
    if is_rule(first.cell):  # a rule, not a gap
        return Choice(first.label, first.kind, None, ((why, years),))
    unused: list[tuple[str, bool]] = []  # (the sentence, whether the figure was merely missing)
    for fallback in fallbacks:
        if fallback.cell is None:
            continue
        if not has_value(fallback.cell):
            merely_missing = fallback.cell.get("status") != Status.NOT_MEANINGFUL.value
            if sentence := _empty_sentence(fallback, first, why, years, first_year):
                unused.append((sentence, merely_missing))
            continue
        if (refusal := _refusal(fallback, client_funds)) is not None:
            unused.append((f"no se usa {fallback.label} porque {refusal}", False))
            continue
        template = fallback.note or FALLBACK_NOTE
        text = _fill(template, preferred=first.label, why=why, shown=fallback.label,
                     n=str(fallback.n or ""))
        text = "; ".join([text, *(sentence for sentence, missing in unused if not missing)])
        notes = [(text, years)]
        notes += [(extra, ()) for extra in fallback.extra]
        return Choice(fallback.label, fallback.kind, fallback.cell, tuple(notes), fallback.ends)
    return Choice(first.label, first.kind, None,
                  (("; ".join([why, *(sentence for sentence, _ in unused)]), years),))


def first_stored_year(analysis: dict[str, Any]) -> int | None:
    """The first year with stored accounts, or None when the analysis does not say."""
    return (analysis.get("history") or {}).get("first_year")


# The first page of a property owner or a mixed company (spec of real estate, E1)
BASIS_NAMES = {"nta": "NTA", "nrv": "NRV", "ndv": "NDV", "assets_less_debt": "activos menos deuda"}
MINORITIES_NOTE = "incluye la parte de los socios minoritarios"
# price over net asset value, and the two dates it may set against each other
PER_SHARE_PRICE_NOTE = "calculado con el precio y el valor neto de los activos por acción a {nav_date}"
# arithmetic only: the engine does not know why the two count different shares
TOTAL_QUOTED = "con el valor neto total saldría"
TOTAL_NOTE = ("; " + TOTAL_QUOTED + " {other}: ese total equivale a {implied} M de acciones y la "
              "capitalización usa {used} M{dated}")
NEW_SHARES_CAUTION = ". Si entre medias hubo acciones liberadas o una partición, la buena es la del total"
UNUSED_NOTE = "el valor por acción registrado no se usa: {causes}"
UNUSED_CAUSES = {"basis": "está calculado con otra base que el total",
                 "appraiser": "su tasador no es el del total",
                 "minorities": "el total incluye a los socios minoritarios",
                 "split": "el recuento de acciones da un salto, quizá una partición, que el motor no ajusta"}
# the shares of a recorded count against the debt of an earlier balance: said, never corrected
EV_DATES_NOTE = ("acciones a {count_date} con deuda a {debt_date}: si entre medias entró dinero por acciones "
                 "nuevas, el VE lo exagera")
MIXED_DATES_NOTE = ("capitalización con las acciones a {count_date} entre el valor neto de los activos a "
                    "{nav_date}: si entre medias cambió el número de acciones, la cifra mezcla dos fechas")
DUE_NOTE = ("{due} de una deuda financiera total de {total}: la parte que vence en los tres años siguientes "
            "al cierre")
DEBT_COST_NOTE = ("calculado: gastos financieros entre la deuda financiera media; no se ha copiado del "
                  "informe un coste medio")
COMPANY_COST_NOTE = "según la empresa"
OCCUPANCY_NOTE = "así la mide la empresa: «{definition}»"
DEVELOPMENT_LABEL = "Rentabilidad de la promoción, sin ventas de suelo ni locales"
DEVELOPMENT_NOTE = ("el resultado de la promoción entre sus existencias, media del cierre y del cierre "
                    "anterior")
PER_SHARE_NOTE = "en {currency} por acción"
ADJUSTED_SHORT, CONSERVATIVE_SHORT = "FCF sobre VE ajustado", "FCF sobre VE conservador"
NET_DEBT_SHORT = "Deuda neta / EBIT"
AMOUNT_KIND = "amount"  # millions, with «M» and the currency in the cell: the table mixes units
SHARES_GROWTH = "Acciones diluidas, variación anual"


def shares_growth_label(cells: Iterable[dict[str, Any] | None]) -> str:
    """«media» only when some figure covers more than one year of change."""
    spans = [detail["last_year"] - detail["first_year"]
             for cell in cells if has_value(cell) and (detail := cell.get("detail"))]
    return SHARES_GROWTH if spans and max(spans) == 1 else f"{SHARES_GROWTH} media"


def _recorded(analysis: dict[str, Any], measure: str, year: str) -> dict[str, Any] | None:
    return ((analysis.get("recorded") or {}).get(measure) or {}).get(year)


def _mark_footnotes(*cells: dict[str, Any] | None) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """What a footnote that quotes these figures says of the documents they were copied from."""
    return tuple(reasons.cell_text(code) for cell in cells if cell for code in cell.get("notes", ())
                 if code.startswith(docmarks.NOTE))


def _said(label: str, short: str, kind: str, cell: dict[str, Any] | None, *footnotes: str) -> Choice:
    """A row with its footnotes; they are said only beside a figure, a gap says its own reason."""
    notes = footnotes if has_value(cell) else ()
    return Choice(label, kind, cell, tuple((note, ()) for note in notes), short=short)


def _price_nav_notes(cell: dict[str, Any], year: str, ratio: Callable[[Any], str],
                     shares: Callable[[Any], str]) -> list[str]:
    """The notes under the price over the net asset value: which value it is set against and from what date,
    what the other one would give when it would read differently on the page, and why a recorded value per
    share was left aside."""
    detail = cell.get("detail") or {}
    nav_date = detail.get("nav_date") or f"cierre de {year}"
    count_date = detail.get("count_date")
    later = bool(count_date and detail.get("nav_date") and count_date > nav_date)
    dates = {"nav_date": nav_date, "count_date": count_date}
    if not detail.get("per_share"):
        unused = detail.get("per_share_unused") or []
        causes = "; ".join(UNUSED_CAUSES[cause] for cause in unused)
        # after a split the total is the right one: it is not said to mix anything
        mixed = [MIXED_DATES_NOTE.format(**dates)] if later and "split" not in unused else []
        return [*([UNUSED_NOTE.format(causes=causes)] if unused else []), *mixed]
    note = PER_SHARE_PRICE_NOTE.format(**dates)
    total = detail.get("total")
    if total and ratio(total["value"]) != ratio(cell["value"]):
        note += TOTAL_NOTE.format(other=f"{ratio(total['value'])} {total['mark']}",
                                  implied=shares(total["shares"]), used=shares(detail["count"]),
                                  dated=f", a {count_date}" if count_date else "")
        if later and Decimal(detail["count"]) > Decimal(total["shares"]):
            note += NEW_SHARES_CAUTION
    return [note]


def ev_dates_note(analysis: dict[str, Any], debt_date: str | None = None) -> str | None:
    """What a figure on the enterprise value must say when its shares are of a recorded count dated after the
    balance its debt comes from. The cover's count is not said: it is always a little later than the balance,
    and the recorded one may follow an issue of new shares months on. ``debt_date`` is the balance of the
    figure when it is not the last annual one."""
    detail = (((analysis.get("market") or {}).get("shares") or {}).get("detail")) or {}
    if detail.get("source") != "annual_report_pdf":
        return None
    count = detail.get("as_of")
    debt = debt_date or (analysis.get("latest_balance") or {}).get("period_end")
    if not (count and debt and count > debt):
        return None
    return EV_DATES_NOTE.format(count_date=count, debt_date=debt)


FFO_NOTE = "FFO de {year}, calculado: {ffo}"
FFO_EPRA_NOTE = "; EPRA Earnings según la empresa: {epra}"
FFO_LIKE_EPRA_NOTE = "El FFO calculado sigue un criterio cercano al del EPRA Earnings"


def real_estate_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str],
                     ratio: Callable[[Any], str], shares: Callable[[Any], str]) -> list[Choice]:
    """The first page of a property company: what it records and what the engine computes on it, every
    row there whatever is missing, but the net asset value per share. ``money`` writes an amount,
    ``ratio`` a number of times and ``shares`` a number of shares in millions."""
    last = str(analysis["latest_balance"]["fiscal_year"])
    block, currency = analysis["real_estate"], analysis["currency"]
    series, market = block["series"], block["market"]
    mixed = block["mixed"]

    def printed(measure: str) -> dict[str, Any]:
        return _recorded(analysis, measure, last) or missing(
            f"{measure}@{last}", f"measure_not_recorded:{measure}").as_dict()

    def computed(name: str) -> dict[str, Any]:
        return series[name][last]

    price_nav = market["price_nav"]
    per_share = bool((price_nav.get("detail") or {}).get("per_share"))
    nav = (_recorded(analysis, "nav", last) or {}).get("entry")
    if nav is None and per_share:  # the label says the measure the figure is made of
        nav = (_recorded(analysis, "nav_per_share", last) or {}).get("entry")
    label = "Precio / valor neto de los activos, según la empresa"
    if nav:
        appraised = f"; tasación de {nav['appraiser']}" if nav.get("appraiser") else ""
        label += f" ({BASIS_NAMES[nav['basis']]}{appraised})"
    all_holders = nav is not None and nav["holders"] == "all"

    cost = _recorded(analysis, "average_debt_cost", last)
    due = _recorded(analysis, "debt_due_3y", last)
    total = _recorded(analysis, "total_debt", last)
    known = has_value(due) and has_value(total)
    due_note = [DUE_NOTE.format(due=money(due), total=money(total))] if known else []
    rows = [
        _said(label, "Precio / valor neto", "times_two", price_nav,
              *([MINORITIES_NOTE] if all_holders else []),
              *(_price_nav_notes(price_nav, last, ratio, shares) if has_value(price_nav) else [])),
        _said("Deuda neta / valor de los inmuebles, según la empresa", "Deuda / inmuebles", "pct",
              printed("ltv")),
        _said("Deuda neta / resultado operativo sin tasaciones, negocios conjuntos ni ventas de "
              "inmovilizado", "Deuda / resultado operativo", "net_times",
              computed("net_debt_operating_result")),
        _said("Cobertura de intereses, con ese resultado", "Cobertura de intereses", "times",
              computed("interest_cover_property")),
        _said("Deuda que vence en tres años", "Deuda a tres años", "pct", computed("debt_due_3y_share"),
              *due_note),
        _said("Coste medio de la deuda", "Coste de la deuda", "pct", cost or computed("debt_cost"),
              COMPANY_COST_NOTE if cost else DEBT_COST_NOTE),
    ]
    if mixed:
        rows += [
            _said("Rentabilidad de los inmuebles alquilados", "Rentabilidad de alquileres", "pct",
                  computed("rent_yield")),
            _said(DEVELOPMENT_LABEL, "Rentabilidad de la promoción", "pct", computed("development_return"),
                  DEVELOPMENT_NOTE),
            _said("Margen de promoción, según la empresa", "Margen de promoción", "pct",
                  printed("development_margin")),
            _said("Deuda de los negocios conjuntos, parte de la empresa", "Deuda de negocios conjuntos",
                  AMOUNT_KIND, printed("jv_net_debt_share")),
        ]
    else:
        occupancy = printed("occupancy")
        definition = (occupancy.get("entry") or {}).get("definition")
        rows += [
            _said("Rentabilidad operativa sobre VE (tras gastos generales)", "Rentabilidad sobre VE",
                  "pct", market["operating_yield"], *([dates] if (dates := ev_dates_note(analysis)) else [])),
            _said("Resultado operativo / inmuebles", "Resultado / inmuebles", "pct",
                  computed("result_on_property")),
            _said("Reparto / FFO, calculado", "Reparto / FFO", "pct", block["ffo"]["market"]["payout_ffo"]),
            _said("Ocupación", "Ocupación", "pct", occupancy,
                  *([OCCUPANCY_NOTE.format(definition=definition)] if definition else [])),
        ]
    if not mixed:  # beside the other price ratio; the payout over the EPRA Earnings stays in its table
        ffo, epra = block["ffo"]["series"]["ffo"][last], printed("epra_earnings")
        said = []
        if has_value(ffo):
            def signed(cell: dict[str, Any]) -> str:  # ``money`` leaves the sign to the sentence
                return ("-" if Decimal(str(cell["value"])) < 0 else "") + money(cell)

            figures, beside = FFO_NOTE.format(year=last, ffo=signed(ffo)), has_value(epra)
            said = [figures + (FFO_EPRA_NOTE.format(epra=signed(epra)) if beside else ""),
                    *([FFO_LIKE_EPRA_NOTE] if beside else [])]
        # said whenever there is an FFO: a negative one has no multiple, and then its amount is all there is
        rows.insert(1, Choice("Precio / FFO, calculado", "times", block["ffo"]["market"]["price_ffo"],
                              (*((note, ()) for note in said),
                               *(_mark_footnotes(epra) if said and has_value(epra) else ())),
                              short="Precio / FFO"))
    if nav and per_share and TOTAL_QUOTED in "".join(text for text, _ in rows[0].footnotes):
        rows[0] = replace(rows[0], footnotes=(*rows[0].footnotes,
                                              *_mark_footnotes(_recorded(analysis, "nav", last))))
    growth = computed("diluted_shares_growth")
    span = (growth.get("detail") or {}) if has_value(growth) else {}
    years = f" ({span['first_year']}-{span['last_year']})" if span else ""
    rows.append(_said(f"{shares_growth_label([growth])}{years}", "Acciones diluidas", "pct", growth))
    if per_share := _recorded(analysis, "nav_per_share", last):
        entry = per_share["entry"]
        parts = [PER_SHARE_NOTE.format(currency=currency)]
        if entry.get("basis"):
            parts.append(f"base {BASIS_NAMES[entry['basis']]}")
        if entry.get("appraiser"):
            parts.append(f"tasador {entry['appraiser']}")
        rows.append(_said("Valor neto de los activos por acción, según la empresa", "Valor neto por acción",
                          "plain", per_share, ", ".join(parts)))
    return rows


def _percent(value: str, places: int = 1) -> str:
    return f"{Decimal(value) * 100:.{places}f}".replace(".", ",") + " %"


# the lines of the income statement an insurer does not have: named here only to be left out
SALES_LINES = ("revenue", "cost_of_sales", "gross_profit", "ebit")


def basis_es(analysis: dict[str, Any], measure: str, given: dict[str, str]) -> str:
    """The qualifiers of a record as they are printed. A solo figure names the company it is of: the listed
    one, never a subsidiary."""
    said = qualifiers_es({"measure": measure, "qualifiers": given})
    solo = qualifier_defs()["perimeter"].choices["solo"]
    return said.replace(solo, f"{solo}, de {analysis['company']}")


def _said_so(analysis: dict[str, Any], measure: str, year: str) -> str:
    """The qualifiers of a record as they are printed, in brackets; nothing without a record."""
    given = analysis["insurer"]["qualifiers"].get(measure, {}).get(year) or {}
    said = basis_es(analysis, measure, given) if given else ""
    return f" ({said})" if said else ""


# said after a figure on the equity of an insurer when there is hybrid capital to leave out
WITHOUT_HYBRID = " (sin el capital híbrido)"


def without_hybrid(analysis: dict[str, Any], years: Iterable[str]) -> str:
    """``WITHOUT_HYBRID`` when the hybrid capital recorded for any of ``years`` is not zero."""
    cells = (analysis.get("recorded") or {}).get("hybrid_capital") or {}
    amounts = ((cells.get(year) or {}).get("value") for year in years)
    return WITHOUT_HYBRID if any(Decimal(str(amount or 0)) != 0 for amount in amounts) else ""


def insurer_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str],
                 ratio: Callable[[Any], str], shares: Callable[[Any], str]) -> list[Choice]:
    """The first page of an insurer (spec of insurers, D): every row there, whatever is missing."""
    block, last = analysis["insurer"], str(analysis["latest_balance"]["fiscal_year"])

    def cell(name: str) -> dict[str, Any] | None:
        return block["series"][name].get(last)

    span, price = block["span"], block["price"]
    if span["worst_year"] is not None:
        span_label = (f"Margen técnico medio de {span['first']}–{span['last']} (el peor año, "
                      f"{span['worst_year']}: {_percent(span['worst']['value'])})")
    else:
        span_label = "Margen técnico medio de los años comparables, y el peor"
    payout = cell("insurer_payout")
    only = payout is not None and ONLY_DIVIDENDS in payout.get("notes", ())
    rows = [
        Choice("Precio / valor contable" + without_hybrid(analysis, [last]), "times", price["price_book"],
               short="precio / valor contable"),
        Choice("Rentabilidad sobre el patrimonio" + without_hybrid(analysis, [str(int(last) - 1), last]),
               "pct", cell("insurer_roe"), short="ROE"),
        Choice("PER, con el beneficio entre las acciones", "times", price["per"], short="PER"),
        Choice("Margen técnico, neto de reaseguro", "pct", cell("underwriting_margin"),
               short="margen técnico"),
    ]
    after = cell("underwriting_margin_after_other")
    if after is not None and after.get("reason") != "non_attributable_absent":
        rows.append(Choice("Margen técnico, tras los gastos de asegurar de fuera del servicio", "pct", after,
                           short="margen tras otros gastos"))
    rows += [
        Choice(span_label, "pct", span["margin"], short="margen de los años comparables"),
        Choice("Ratio combinado, según la empresa" + _said_so(analysis, "combined_ratio", last), "pct",
               cell("combined_ratio"), short="ratio combinado"),
        Choice("Coste del dinero de los asegurados", "pct", cell("float_cost"), short="coste del dinero"),
        Choice("Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos"
               + _said_so(analysis, "past_claims_estimate", last), "pct", cell("past_claims_points"),
               short="siniestros de años anteriores"),
        Choice("Rentabilidad de las inversiones", "pct", cell("investment_yield"), short="inversiones"),
        Choice("Ratio de solvencia" + _said_so(analysis, "solvency_ratio", last), "pct",
               cell("solvency_ratio"), short="solvencia"),
        Choice("Pagado en el año / beneficio" + (" (solo dividendos)" if only else ""), "pct", payout,
               short="reparto"),
        Choice("Acciones en circulación, variación anual", "pct", cell("shares_outstanding_growth"),
               short="acciones"),
    ]
    return rows


# what the printed bases are called, and the two readings of an LCR (``data/printed_measures.toml``)
BASE_NAMES = {"loans": "sobre los préstamos", "loans_and_guarantees": "sobre préstamos y garantías",
              "all_exposures": "sobre toda la exposición"}
RULES_NAMES = {"transitional": "reglas transitorias", "full": "reglas completas"}
AVERAGE_NAMES = {"closing": "al cierre", "twelve_months": "media de doce meses"}
def bank_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str],
              ratio: Callable[[Any], str], shares: Callable[[Any], str]) -> list[Choice]:
    """The first page of a bank (banks design, E): thirteen rows, every one there whatever is missing."""
    last = str(analysis["latest_balance"]["fiscal_year"])
    block = analysis["bank"]
    series, facts = block["series"], block["sentences"]

    def cell(name: str, year: str = last) -> dict[str, Any]:
        return series[name][year]

    def row(label: str, short: str, kind: str, figure: dict[str, Any], **more: Any) -> Choice:
        return Choice(label, kind, figure, short=short, **more)

    def said(table: dict[str, str], key: str) -> str:
        return f" ({table[facts[key]]})" if facts[key] in table else ""

    # the worst year goes in the name of the row, as in an insurer: the headline of its card is one figure
    found, worst = block["worst_cost_of_risk"], ""
    if found["year"]:
        since = f"desde {found['since']}" if found["since"] else "de la serie"
        if found["years"] == "1":
            label = f"un solo año comparable {since}"
        else:
            label = f"peor de {found['years']} años {since}"
        worst = (f" ({label}: {found['year']}, "
                 f"{_percent(series['cost_of_risk'][found['year']]['value'], 2)})")
    capital = [w for w in (RULES_NAMES.get(facts["rules"]), facts["capital_date"]) if w]
    return [
        row("Precio / valor contable tangible", "precio / valor tangible", "times_two",
            block["market"]["price_tbv"]),
        row("ROTE, tras el cupón de los AT1", "ROTE", "pct", cell("rote")),
        row("…de dónde sale: rentabilidad de los activos × apalancamiento", "activos por apalancamiento",
            "pct_two", cell("return_on_assets"), then=(" × {x}", cell("asset_leverage"), "times")),
        row("PER, con el beneficio del accionista", "PER", "times", block["market"]["per"]),
        row("Margen de intereses / activos medios", "margen de intereses", "pct_two",
            cell("net_interest_on_assets")),
        row("Eficiencia, con tasas y fondos de garantía", "eficiencia", "pct", cell("efficiency")),
        row(f"Coste del riesgo{worst}", "coste del riesgo", "pct_two", cell("cost_of_risk")),
        row(f"Morosidad, según el banco{said(BASE_NAMES, 'base')}", "morosidad", "pct_two",
            cell("bad_loan_ratio")),
        row("CET1 y margen sobre lo exigido" + (f" ({', '.join(capital)})" if capital else ""), "CET1",
            "pct", cell("cet1_ratio"), then=("; margen {x}", cell("cet1_headroom"), "points")),
        row(f"Liquidez: LCR{said(AVERAGE_NAMES, 'average')} y créditos / depósitos", "liquidez", "pct",
            cell("lcr"), then=(" y {x}", cell("loans_to_deposits"), "pct")),
        row("Ganancia (+) o pérdida (−) latente en bonos / CET1", "bonos / CET1", "pct", cell("bond_gap")),
        row("Valor contable tangible por acción más dividendos", "valor tangible más dividendos", "pct",
            cell("tbv_growth_with_dividends")),
        row("Pagado en el año / beneficio", "pagado / beneficio", "pct", cell("payout")),
    ]


# a kind with a first page of its own: the key of its block in the analysis -> the rows of that page
FIRST_PAGES: dict[str, Callable[..., list[Choice]]] = {"real_estate": real_estate_rows, "bank": bank_rows,
                                                        "insurer": insurer_rows}


def key_rows(analysis: dict[str, Any], money: Callable[[dict[str, Any]], str] | None = None,
             ratio: Callable[[Any], str] | None = None,
             shares: Callable[[Any], str] | None = None) -> list[Choice]:
    """The rows of the key-figures table, in order, each one chosen from its measures. A company of some
    kinds has a first page of its own (``FIRST_PAGES``), whose footnotes need ``money``, ``ratio`` and
    ``shares``."""
    for block, rows in FIRST_PAGES.items():
        if analysis.get(block):
            return rows(analysis, money or (lambda cell: str(cell["value"])),
                        ratio or (lambda value: f"{value}x"), shares or str)
    last = str(analysis["latest_balance"]["fiscal_year"])
    series, avg = analysis.get("series") or {}, analysis.get("averages") or {}
    yields = (analysis.get("market") or {}).get("yields") or {}
    funds = has_client_funds(analysis)
    funds_last = has_client_funds(analysis, last)

    simple = (CFO_CLIENT_FUNDS_NOTE,) if funds else ()
    own = (analysis.get("market") or {}).get("own_cash") or {}
    whole = WHOLE_CASH if funds else ""
    own_yields = own.get("yields") or {}

    def year(group: str, key: str) -> dict[str, Any] | None:
        return ((series.get(group) or {}).get(key) or {}).get(last)

    def mean(name: str, base: str) -> Measure:
        cell = (avg.get(name) or {}).get("last5")
        return Measure(window_label(base, "last5", cell), cell, "pct")

    def yield_(key: str, base: str, source: dict[str, Any] = yields, **more: Any) -> Measure:
        """A yield of the last fiscal year, with the fiscal year in its label and its range beside it."""
        cell = source.get(key)
        fiscal = ((cell or {}).get("detail") or {}).get("fiscal_year") if has_value(cell) else None
        low, high = source.get(f"{key}_range_low"), source.get(f"{key}_range_high")
        return Measure(f"{base} ({fiscal or last})", cell, "pct", ends=(low, high), **more)

    def chain(source: dict[str, Any], tag: str, ev: str, suffix: str = "") -> list[Measure]:
        """The three links of a yield row: the normalised FCF, the same with the whole capex, the simple
        FCF of the year. ``tag`` is the EV in the key, ``ev`` its name in the label."""
        simple_note = SIMPLE_YEAR_NOTE if tag == "adjusted" else SIMPLE_YEAR_BEFORE_LEASES_NOTE
        return [yield_(f"fcf_normalised_yield_{tag}{suffix}", f"Rentabilidad FCF normalizado sobre VE {ev}",
                       source),
                yield_(f"fcf_normalised_total_capex_yield_{tag}{suffix}",
                       f"Rentabilidad FCF normalizado con todo el capex sobre VE {ev}", source,
                       note=TOTAL_CAPEX_NOTE),
                yield_(f"fcf_simple_yield_{tag}{suffix}_year", f"Rentabilidad FCF simple sobre VE {ev}",
                       source, note=simple_note, extra=simple)]

    def growth(name: str, base: str) -> list[Measure]:
        return [Measure(f"{base}, CAGR {n} años", year("growth", f"{name}_cagr{n}"), "pct",
                        note=FEWER_YEARS_NOTE if n != 10 else None, n=n) for n in (10, 5, 3)]

    plan: list[tuple[str, list[Measure], str]] = [  # (short label, measures, the basis said after the label)
        ("ROCE", [mean("roce", "ROCE medio"),
                  Measure(f"ROCE (ejercicio {last})", year("returns", "roce"), "pct")], ""),
        ("ROIC", [mean("roic", "ROIC medio"),
                  Measure(f"ROIC (ejercicio {last})", year("returns", "roic"), "pct",
                          refuse_with_funds=True)], whole),
        (ADJUSTED_SHORT, chain(yields, "adjusted", "ajustado"), whole),
        (CONSERVATIVE_SHORT, chain(yields, "conservative", "conservador"), whole),
        (NET_DEBT_SHORT, [Measure("Deuda financiera neta / EBIT", year("solidity", "net_debt_ebit"),
                                  "net_times")], whole),
        ("Cobertura de intereses", [
            Measure("Cobertura de intereses", year("solidity", "interest_cover"), "times"),
            Measure("Cobertura de intereses (sobre intereses pagados)",
                    year("solidity", "interest_cover_paid"), "times", note=INTEREST_PAID_NOTE)], ""),
        ("Crecimiento de ventas", growth("revenue", "Ventas"), ""),
        ("Crecimiento del BPA", growth("eps_diluted", "BPA diluido"), ""),
    ]
    if own:  # own cash leads: it takes the place of the rows that depend on the cash, figure or no figure
        plan[2:5] = [
            (ADJUSTED_SHORT, chain(own_yields, "adjusted", "ajustado", "_own_cash"), OWN_CASH_ONLY),
            (CONSERVATIVE_SHORT, chain(own_yields, "conservative", "conservador", "_own_cash"),
             OWN_CASH_ONLY),
            (NET_DEBT_SHORT, [Measure("Deuda financiera neta / EBIT",
                                      year("solidity", "net_debt_own_cash_ebit"), "net_times")],
             OWN_CASH_ONLY)]
    first_year = first_stored_year(analysis)
    judged = (analysis.get("fcf_cash_means") or {}).get("judgement") or {}
    window = judged.get("window")  # a cyclical: the range runs over the last N years
    two_dates = ev_dates_note(analysis)
    rows = []
    for short, measures, suffix in plan:
        choice = choose(measures, client_funds=funds_last, first_year=first_year)
        if window and has_value(choice.cell) and measures[0].label.startswith(YIELD_ROW):
            shown = ((choice.ends or (None, None))[0] or {}).get("detail") or {}
            years_used = len(shown.get("years_used") or ()) or window  # the years of the range shown
            choice = replace(choice, footnotes=(*choice.footnotes, (CYCLICAL_NOTE.format(n=years_used), ())))
        if two_dates and has_value(choice.cell) and measures[0].label.startswith(YIELD_ROW):  # on the EV
            choice = replace(choice, footnotes=(*choice.footnotes, (two_dates, ())))
        rows.append(replace(choice, label=choice.label + suffix, short=short))
    return rows
