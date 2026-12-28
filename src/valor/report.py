"""The tables of the report as Markdown, deterministic and in Spanish formatting.

Everything here is a pure function of the engine's own answers (``analyse``, ``graham``,
``latest``, ``compare`` and the accounts), so the same stored data always gives the same bytes:
``check-note`` (Plan 3) compares the tables of a note against this output byte for byte. A
table is wrapped in two HTML comments naming it (the anchors), carries its caption with the
units, shows a mark beside every figure and a numbered footnote for every figure that is not
there (``—``), with the reason.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from decimal import ROUND_HALF_UP, Context, Decimal
from functools import partial
from typing import Any

from valor import docmarks, reasons
from valor.breaks import PERIMETER, between
from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM, derived_note, signed
from valor.chart import RENTS_NOTE, load_chart
from valor.debtsigns import TAGGED_DEBT
from valor.imagecheck import spanish_printed
from valor.insurer import FIRST_COMPARABLE_YEAR
from valor.keyfigures import (  # noqa: F401  (re-exported)
    AMOUNT_KIND,
    AVERAGE_NAMES,
    BASE_NAMES,
    BASIS_NAMES,
    CFO_CLIENT_FUNDS_NOTE,
    DEVELOPMENT_LABEL,
    INTEREST_PAID_BASE,
    OWN_CASH_HEADLINE_NOTE,
    OWN_CASH_ONLY,
    RULES_NAMES,
    SALES_LINES,
    SHARES_GROWTH,
    SIMPLE_FCF_BEFORE_LEASES_NOTE,
    SIMPLE_FCF_NOTE,
    SIMPLE_YEAR_BEFORE_LEASES_NOTE,
    SIMPLE_YEAR_NOTE,
    WHOLE_CASH,
    WINDOW_NOMINAL,
    _float_cells,
    basis_es,
    ev_dates_note,
    first_stored_year,
    has_client_funds,
    has_value,
    is_rule,
    key_rows,
    shares_growth_label,
    window_label,
    without_hybrid,
    years_text,
)
from valor.kinds import SPECS
from valor.kinds import spec as kind_spec
from valor.labels import label_es, labels_es  # noqa: F401  (re-exported)
from valor.marks import BASIS_UNKNOWN, QUALITY_LINE, mark_of, split_mark
from valor.metrics.blocks import (
    AGAINST_TAG,
    DEBT_LINES,
    PRINTED_NOTE,
    TOTAL_DEBT,
    UNQUALIFIED,
    ev_cash_lines,
)
from valor.metrics.normalised import ADJUSTMENT_LINES
from valor.metrics.parts import ZERO_OF_SUBSIDIARY
from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS, KIND_RULE
from valor.model import INSUFFICIENT_HISTORY, Flag, Status
from valor.printed import MeasureDef, bound_of, catalogue, crossing_notes, qualifiers_es, typed_value
from valor.realestate import INVESTMENT_PROPERTY, Kind
from valor.reasons import (  # noqa: F401  (re-exported)
    GAP_TEXT,
    JUDGEMENT_TEXT,
    PDF_CHECK_TEXT,
    name_es,
    year_ranges,
)
from valor.tablesyntax import close_tag, open_tag

MILLION = Decimal(1_000_000)
PERCENT = Decimal("0.01")  # a fraction is shown as a percentage by dividing by it
NO_VALUE = "—"

# ``overrides``, ``restatements``, ``latest_*`` and ``compare`` exist only when there is something
# to show.
TABLE_ORDER = (
    "summary_figures", "overrides", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_bank",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
    "metrics_real_estate", "ffo", "metrics_insurer", "old_standard", "printed_measures", "price_discount",
    "sum_of_parts",
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
    "latest_market", "graham", "compare", "fcf_bridge", "unknowns")
# The tables of the run file that ``report_tables`` does not make: who the company is and where its
# figures come from (Plan 5, the Ficha, after the overrides that open it), the sources the note may cite
# (the run knows its snapshots, the report does not) and the interrogation (``valor interrogation``).
RUN_ORDER = (*TABLE_ORDER[:2], "identity", *TABLE_ORDER[2:], "interrogation", "sources")

ASC606_YEAR = 2018
ASC606_LATEST_YEAR = 2019  # a fiscal year that starts in 2018 and ends in 2019 adopts it then
ASC606_NOTE = ("ASC 606 (ingresos de contratos con clientes; obligatoria desde los ejercicios que empiezan "
               "después del 15 de diciembre de 2017, y el ejercicio en que la adoptó esta empresa no se ha "
               "leído): los años pueden cruzar esa adopción; las cifras de ingresos, y las que se calculan "
               "con ellas, pueden no ser comparables entre antes y después")
# The same warning beside a reading, which says the year: nothing is left unread.
ASC606_WITH_READING = ("ASC 606 (ingresos de contratos con clientes): los años cruzan esa adopción; "
                       "las cifras de ingresos, y las que se calculan con ellas, pueden no ser comparables "
                       "entre antes y después")
STDEV_NOTE = ("Desviación típica muestral (n − 1), no poblacional: de 3 a 10 ejercicios son una "
              "muestra de la historia de la empresa")
YEAR_IN_INPUT = re.compile(r"@(\d{4})")
# Reasons that say a year is not there, not why a whole line is: left out of the omitted-line note.
PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year", "not_read_in_pdf", "own_cash_not_recorded")


def clean(text: str) -> str:
    """A reason or a name from the engine as one line of Markdown that cannot close an anchor."""
    return " ".join(str(text).split()).replace("<!--", "&lt;!--")


def spanish(value: Decimal, places: int) -> str:
    """1234567.891 with one place is ``1.234.567,9``: decimal comma, dot for thousands, ties up.
    A value that is not zero but rounds to it is ``<0,1`` (``-<0,1``), never a false ``0,0``."""
    quantum = Decimal(1).scaleb(-places)
    rounded = value.quantize(quantum, rounding=ROUND_HALF_UP,
                             context=Context(prec=max(28, value.adjusted() + places + 2)))
    if value != 0 and rounded == 0:
        return ("-" if value < 0 else "") + "<" + spanish(quantum, places)
    sign = "-" if rounded < 0 else ""
    digits = "".join(map(str, rounded.as_tuple().digits)).rjust(places + 1, "0")
    whole, fraction = (digits[:-places], digits[-places:]) if places else (digits, "")
    grouped = f"{int(whole):,}".replace(",", ".")  # exact for any size, unlike Decimal's formatting
    return sign + grouped + ("," + fraction if places else "")


def crosses_asc606(years: Iterable[int], first: int = ASC606_YEAR) -> bool:
    """True if the years start before the first year of ASC 606 (2018, or the year the company's
    reading gives) and reach it; a window that starts in that year is already all on the new basis."""
    found = list(years)
    return bool(found) and min(found) < first <= max(found)


def may_cross_asc606(years: Iterable[int]) -> bool:
    """True if the years may cross the adoption when nothing says which year this company adopted ASC 606:
    the first year on the new basis is 2018 for a calendar fiscal year, 2019 for one that starts in 2018,
    so the window needs a year before the latest possible one and a year at or after the earliest."""
    found = list(years)
    return bool(found) and min(found) < ASC606_LATEST_YEAR and max(found) >= ASC606_YEAR


# What the line says once the skill has read the company's accounting policy (``valor basis-reading``).
ASC606_READ = {
    "modified_retrospective": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year} por el método retrospectivo "
        "modificado ({document}, {section}): los años anteriores no se reexpresaron, así que las cifras de "
        "ingresos, y las que se calculan con ellas, no son comparables entre antes y después"),
    "full_retrospective": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year} por el método retrospectivo "
        "completo ({document}, {section}): el informe de adopción reexpresó sus años comparativos (R "
        "donde cambiaron); los anteriores a ellos siguen en la base antigua"),
    "not_material": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year}; según el informe de adopción "
        "({document}, {section}) su efecto no fue material"),
}


def asc606_extra(years: Iterable[int], reading: dict[str, Any] | None = None) -> list[str]:
    """The ASC 606 line of a table whose years cross the adoption: the generic warning, or, when the
    skill has read the company's policy (``reading``, an entry of ``judgements.basis_readings``), what
    it read, with the filing and the section it was read in."""
    if reading is None:
        return [ASC606_NOTE] if may_cross_asc606(years) else []
    if not crosses_asc606(years, int(reading["first_fiscal_year"])):
        return []
    read = ASC606_READ[reading["method"]].format(year=reading["first_fiscal_year"],
                                                 document=clean(reading["document"]),
                                                 section=clean(reading["section"]))
    # no reading silences the generic warning: the engine only checked the words of the quotation, and
    # the interrogation (its mandatory question on readings) is where the reading is supported
    return [ASC606_WITH_READING, read]


# The basis notes of an IFRS filer (Plan 5): IFRS 15 and IFRS 9 came in 2018, IFRS 16 when the tags
# show it (``basis.py``).
IFRS_2018_NOTE = ("NIIF 15 (ingresos de contratos con clientes) y NIIF 9 (instrumentos financieros), 2018: "
                  "los años cruzan esas adopciones; los ingresos, las cuentas a cobrar y el patrimonio, y lo "
                  "que se calcula con ellos, pueden no ser comparables entre antes y después")
IFRS16_NOTE = ("NIIF 16 (arrendamientos) desde FY{year} ({evidence}): los años cruzan esa adopción; el EBIT, "
               "los gastos financieros, los flujos de explotación y de financiación y la deuda con "
               "arrendamientos no son comparables entre antes y después")
IFRS_NAMES = {"ifrs15": "NIIF 15 (ingresos de contratos con clientes)",
              "ifrs9": "NIIF 9 (instrumentos financieros)"}
IFRS_READ = {
    "modified_retrospective": ("{name} adoptada en FY{year} sin reexpresar los años comparativos "
                               "({document}, {section}): el efecto acumulado fue al patrimonio de apertura, "
                               "así que las cifras anteriores no son comparables con las posteriores"),
    "full_retrospective": ("{name} adoptada en FY{year} por el método retrospectivo completo ({document}, "
                           "{section}): el informe de adopción reexpresó sus años comparativos (R donde "
                           "cambiaron); los anteriores a ellos siguen en la base antigua"),
    "not_material": ("{name} adoptada en FY{year}; según el informe de adopción ({document}, {section}) su "
                     "efecto no fue material"),
}


# What the engine writes in English as the evidence of a change of basis (``basis.py``,
# ``esef/restated.py``, ``readings.py``). Anything else is a reference and prints as it is.
EVIDENCE_ES = (
    (re.compile(r"^(\S+) first tagged at (\S+) in (.+)$"), r"\1, etiquetado por primera vez a \2 en \3"),
    (re.compile(r"^restated in (.+)$"), r"cifras reexpresadas en \1"),
    (re.compile(r"^basis reading \d+: (.+)$"), r"lectura de las cuentas: \1"),
)


def basis_evidence(evidence: str) -> str:
    """The evidence of a change of basis in Spanish."""
    return next((found.expand(said) for pattern, said in EVIDENCE_ES if (found := pattern.match(evidence))),
                evidence)


def ifrs_extra(years: Iterable[int], basis: dict[str, Any]) -> list[str]:
    """The basis lines of an IFRS filer's table whose years cross a change: IFRS 15 and IFRS 9 (2018,
    and what the skill read of each), and IFRS 16 from the register."""
    found = list(years)
    out = [IFRS_2018_NOTE] if crosses_asc606(found) else []
    for event in ("ifrs15", "ifrs9"):
        reading = (basis.get("readings") or {}).get(event)
        if reading is not None and crosses_asc606(found, int(reading["first_fiscal_year"])):
            out.append(IFRS_READ[reading["method"]].format(
                name=IFRS_NAMES[event], year=reading["first_fiscal_year"],
                document=clean(reading["document"]), section=clean(reading["section"])))
    for event in basis.get("events") or ():
        if event.get("id") == "ifrs16" and crosses_asc606(found, int(event["first_fiscal_year"])):
            out.append(IFRS16_NOTE.format(year=event["first_fiscal_year"],
                                          evidence=clean(basis_evidence(event.get("evidence", "")))))
    return out


PERIMETER_NOTE = ("Cambio de perímetro en FY{year}: {name} ({document}, {section}). Los totales de ese año "
                  "no se comparan con los de antes ni con los de después")


def perimeter_extra(years: Iterable[int], data: dict[str, Any],
                    cells: Iterable[dict[str, Any] | None] = ()) -> list[str]:
    """Which merger, purchase or sale the series of a table cross: by its years or, where a figure is a gap
    and has none, by the reason of the gap."""
    found = list(years)
    said = " ".join(str(c.get("reason")) for c in cells if c)
    return [PERIMETER_NOTE.format(year=r["first_fiscal_year"], name=clean(r["name"]),
                                  document=clean(r["document"]), section=clean(r["section"]))
            for r in ((data.get("basis") or {}).get("readings") or {}).get(PERIMETER, ())
            if (found and between({"id": PERIMETER, **r}, min(found), max(found)))
            or f"accounting_break_{PERIMETER}:{r['first_fiscal_year']}" in said]


def basis_extra(years: Iterable[int], data: dict[str, Any],
                cells: Iterable[dict[str, Any] | None] = ()) -> list[str]:
    """The basis lines of a table: a US GAAP filer's are the ASC 606 ones (unchanged), an IFRS filer's
    are ``ifrs_extra``; and those of a change of perimeter (``perimeter_extra``). ``data`` is ``analysis`` or
    ``accounts``, with ``basis`` set by report-tables."""
    found = list(years)
    basis, merged = data.get("basis") or {}, perimeter_extra(found, data, cells)
    if basis.get("standard", "us-gaap") == "us-gaap":
        return asc606_extra(found, data.get("asc606")) + merged
    if basis["standard"] == "ifrs-full":
        return ifrs_extra(found, basis) + merged
    return merged  # a standard this report knows no basis notes of: neither the IFRS ones nor ASC 606


def cell_years(cell: dict[str, Any] | None) -> set[int]:
    """The fiscal years a figure draws on: its window (``detail.years_used``) and the ``@year`` of
    the inputs it was computed from. A figure with no year in its trace (the price, the market
    cap) or with no value has none."""
    if cell is None or cell.get("value") is None:
        return set()
    years = {int(y) for y in (cell.get("detail") or {}).get("years_used", ())}
    for text in cell.get("inputs", ()):
        years.update(int(y) for y in YEAR_IN_INPUT.findall(text))
    return years


# How a figure is shown: (scale applied to the value, decimals, suffix).
KINDS: dict[str, tuple[Decimal, int, str]] = {
    "millions": (MILLION, 1, ""), "pct": (PERCENT, 1, " %"), "times": (Decimal(1), 1, "x"),
    "plain": (Decimal(1), 2, ""), "int": (Decimal(1), 0, ""),
    # price over net asset value: one decimal would show a discount of 0,86 as 0,9
    "times_two": (Decimal(1), 2, "x"),
    # a bank: a cost of risk or a return on assets needs two decimals; a headroom is in points. So does a
    # yield of the properties: the yield asked moves in steps of 0,25 points, so 3,75 is not 3,8
    "pct_two": (PERCENT, 2, " %"), "points": (PERCENT, 1, " puntos"),
    # a negative net debt is net cash: shown as such, with its absolute value
    "net_millions": (MILLION, 1, ""), "net_times": (Decimal(1), 1, "x")}
NET_CASH = "Caja neta"
DIFFERENCE = re.compile(r"derived:(\d+)m-(\d+)m")  # a quarter as one year-to-date less another
NO_PRINCIPAL = "lease_principal_not_tagged"  # the note of ``capex.lease_principal``
NO_PRINCIPAL_TEXT = ("principal de arrendamientos financieros sin etiquetar: el balance tiene "
                     "arrendamientos financieros y se toma como 0")
DEBT_NOTES = ("total_less_current_debt", "total_without_current_debt", "debt_total_explained_by_leases",
              "debt_total_slightly_above", "debt_other_concepts_unread")
# what the engine noted on a figure of a bank («al menos», «sin comprobar»): said wherever it is printed
BANK_NOTES = ("bank_charges_at_least", "bank_charges_at_most", "bank_charges_not_added",
              "bank_refunds_not_added", "bank_ratio_unchecked", "bank_coverage_computed", "bank_base_changed",
              "bank_rules_changed", "bank_across_perimeter", "bank_two_perimeters", "bank_tag_part_only",
              "payout_dividends_only", "payout_dividends_from_tag")
BY_IDENTITY = "calculada por identidad contable"
BY_SUM = "calculada como suma de filas del balance"
USES = "usa una cifra "  # a metric that rests on a derived line is not itself derived
UNIT_KIND = {"currency": "millions", "per_share": "plain", "shares": "millions"}


class Notes:
    """The numbered footnotes of one table: one per distinct sentence, in order of appearance. A
    sentence with ``{years}`` gathers the years of every note that differs from it only in them."""

    def __init__(self, first_year: int | None = None) -> None:
        self.first_year = first_year  # the first stored year: ``reasons.cell_text`` says «cuentas» before it
        self._order: list[str] = []
        self._years: dict[str, set[int]] = {}

    @property
    def items(self) -> list[str]:
        return [text.replace("{years}", year_ranges(sorted(self._years[text]))) if "{years}" in text
                else text for text in self._order]

    def ref(self, text: str | None, years: Iterable[int] = ()) -> int:
        template = clean(text or "no_reason")
        if template not in self._years:
            self._order.append(template)
            self._years[template] = set()
        self._years[template].update(years)
        return self._order.index(template) + 1

    def reason(self, code: str | None) -> int:
        """The footnote of a code of the engine, in the words of ``valor.reasons``."""
        template, years = reasons.cell_text(code or "not_computed", first_year=self.first_year)
        return self.ref(template, years)


def _computed(cell: dict[str, Any]) -> list[str]:
    """What the engine itself computed in a figure that would otherwise look filed: a quarter taken
    as a year-to-date less the previous one, or a line the filer does not print that its other
    lines imply (an accounting identity, a sum of rows). Each kind once."""
    texts = []
    how = (cell.get("detail") or {}).get("derived")
    own = derived_note(str(how)) if how else None  # the derived line itself
    for note in cell.get("notes", ()):
        if difference := DIFFERENCE.fullmatch(note):
            texts.append(f"calculada: {difference[1]}M − {difference[2]}M")
        elif note == DERIVED_IDENTITY and note != own:
            texts.append(USES + BY_IDENTITY)
        elif note == DERIVED_SUM and note != own:
            texts.append(USES + BY_SUM)
    if own:
        texts.append(BY_IDENTITY if own == DERIVED_IDENTITY else BY_SUM)
    return list(dict.fromkeys(texts))


BEFORE_FX_TEXT = ("antes del efecto del cambio: el informe PDF la imprime así y no se leyó el efecto "
                  "de la moneda para pasarla a la forma del plan")
AFTER_FX_NOTE = ("La variación neta de la caja va después del efecto del cambio en todos los años; un "
                 "año de PDF que la imprime antes lo suma, y si no se leyó ese efecto se queda como se "
                 "imprimió y lo dice")


BRIDGE_ZEROS_NOTE = ("ajustes que la empresa no etiqueta, tomados como 0: la tabla «Del beneficio al FCF "
                     "normalizado» del anexo dice cuáles, año a año")
NORMALISED_CASH_ROWS = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                        "fcf_normalised_total_capex_before_leases")


INTERIM_PERIOD = "interim"  # ``latest.INTERIM_LABEL``: the year of the interim balance
LEASE_LINES = ("lease_current", "lease_noncurrent")
# what the engine read, not what the company tags: under US GAAP only the finance leases are read, and a
# concept of debt may hold them already. It names the debt, so that a landlord's rents are not meant
NO_LEASES_NOTE = ("en {period} el motor no lee aparte la deuda por arrendamientos (lo que la empresa debe "
                  "por lo que toma en alquiler): aquí suma 0, aunque puede existir o ir ya dentro de la "
                  "deuda financiera")


def _no_lease_line(cell: dict[str, Any]) -> tuple[set[str], set[str]]:
    """The periods of the figure (a year, or ``interim``) with neither lease line read, where the zero may
    hide real leases, and the lease lines those periods account for. A line also missing in another period
    keeps its name in «tratada como 0». None when the debt already holds the leases."""
    found: dict[str, set[str]] = {}  # line -> periods
    for note in cell.get("notes", ()):
        if note.startswith(ASSUMED_ZERO):
            line, _, period = note[len(ASSUMED_ZERO):].partition("@")
            if line in LEASE_LINES:
                found.setdefault(line, set()).add(period)
    if "leases_inside_debt" in cell.get("notes", ()) or len(found) < len(LEASE_LINES):
        return set(), set()
    neither = set.intersection(*found.values())
    return neither, {line for line, periods in found.items() if periods <= neither}


def _no_leases_ref(periods: set[str], notes: Notes) -> int:
    """The footnote of the periods with no lease line, its years gathered over the cells of the table."""
    if years := [int(p) for p in periods if p.isdigit()]:
        return notes.ref(NO_LEASES_NOTE.replace("{period}", "{years}"), years)
    said = "el balance intermedio" if INTERIM_PERIOD in periods else "el periodo de esta cifra"
    return notes.ref(NO_LEASES_NOTE.format(period=said))


def figure(cell: dict[str, Any] | None, kind: str, notes: Notes, *, bridge: bool = False,
           unit: str = "", marked: bool = True,
           zero_note: Callable[[list[str]], str] | None = None) -> str:
    """One cell: the number in Spanish format and its mark (``marked`` false: the table says it apart), or
    ``—`` and a footnote. A value the engine completed with an assumed zero carries a footnote too (``[n]``
    after the mark), and so does one the engine computed (a difference of year-to-date figures, an identity,
    a sum)."""
    if cell is None or cell.get("value") is None:
        return f"{NO_VALUE} [{notes.reason(cell.get('reason') if cell else 'not_computed')}]"
    scale, places, suffix = KINDS[kind]
    value, prefix = Decimal(str(cell["value"])) / scale, ""
    if kind.startswith("net_") and value < 0:
        value, prefix = -value, f"{NET_CASH} "
    text = f"{prefix}{spanish(value, places)}{suffix}{unit}"
    if marked:
        text += f" {cell['mark']}"
    lines = list(dict.fromkeys(note[len(ASSUMED_ZERO):].split("@")[0]
                               for note in cell.get("notes", ()) if note.startswith(ASSUMED_ZERO)))
    if bridge and any(line in ADJUSTMENT_LINES for line in lines):  # the terms of the bridge: said once
        text += f" [{notes.ref(BRIDGE_ZEROS_NOTE)}]"
        lines = [line for line in lines if line not in ADJUSTMENT_LINES]
    untagged, said = _no_lease_line(cell)
    lines = [line for line in lines if line not in said]
    zeros = list(dict.fromkeys(name_es(line) for line in lines))  # two ids of one line are named once
    if zeros:  # a zero the engine put in where the filer gave nothing: said, never plain
        said = zero_note(lines) if zero_note else "tratada como 0: " + "; ".join(zeros)  # labels carry commas
        text += f" [{notes.ref(said)}]"
    if untagged:
        text += f" [{_no_leases_ref(untagged, notes)}]"
    if NO_PRINCIPAL in cell.get("notes", ()):  # a zero that hides a payment: judged, and said
        text += f" [{notes.ref(NO_PRINCIPAL_TEXT)}]"
    if computed := _computed(cell):  # computed by the engine: not an official figure as printed
        text += f" [{notes.ref('; '.join(computed))}]"
    # a stored line of the accounts carries its note in its detail, a computed figure in its notes
    said = (*cell.get("notes", ()), (cell.get("detail") or {}).get("candidate_note"))
    for code in (*DEBT_NOTES, *BANK_NOTES, RENTS_NOTE):  # not the whole or the usual figure
        if code in said:
            text += f" [{notes.reason(code)}]"
    for code in cell.get("notes", ()):  # a figure it stands on was copied from a marked document
        if code.startswith(docmarks.NOTE):
            text += f" [{notes.reason(code)}]"
    if (cell.get("detail") or {}).get("not_converted"):  # a PDF net change the engine could not convert
        text += f" [{notes.ref(BEFORE_FX_TEXT)}]"
    return text


def table(name: str, caption: str, header: Sequence[str], rows: Iterable[Sequence[str]],
          notes: Notes, extra: Sequence[str] = (), text_columns: Collection[int] = ()) -> str:
    """The first column and the ``text_columns`` (by index) are left-aligned (``---``); every
    other column holds figures and is right-aligned (``---:``). With no row there is no header either:
    the title and the lines under it say what is missing."""
    aligns = ["---" if i == 0 or i in text_columns else "---:" for i in range(len(header))]
    out = [open_tag(name), f"**{caption}**"]
    if body := ["| " + " | ".join(row) + " |" for row in rows]:
        out += ["", "| " + " | ".join(header) + " |", "|" + "|".join(aligns) + "|", *body]
    if notes.items or extra:
        out.append("")
        out += [f"- [{i}] {text}" for i, text in enumerate(notes.items, start=1)]
        out += [f"- {text}" for text in extra]
    out.append(close_tag(name))
    return "\n".join(out)


# ---- the summary figures ---------------------------------------------------------------------

CONTRAST_WARNING = ("Aviso: {line} El FCF normalizado parte del beneficio contable; una diferencia así pide "
                    "mirar el capital circulante, la retribución en acciones y los impuestos diferidos.")


def contrast_warning(analysis: dict[str, Any]) -> list[str]:
    """Under the key figures, when the cash FCF and the normalised FCF are apart: the line of the contrast
    (on the window it says to show) and what to look at. A company with client funds adds that the cash
    from operations holds their change."""
    block = analysis.get("fcf_contrast")
    if not block or not block.get("apart"):
        return []
    line = contrast_line(analysis)[0]
    text = CONTRAST_WARNING.format(line=line[0].lower() + line[1:])
    return [f"{text} {CFO_CLIENT_FUNDS_NOTE}."] if has_client_funds(analysis) else [text]


def _bare_pct(cell: dict[str, Any]) -> str:
    """A percentage as the first page prints the ends of a range: the number alone, with no mark and no
    footnote (the market table prints the ends in full, with both)."""
    scale, places, suffix = KINDS["pct"]
    return f"{spanish(Decimal(str(cell['value'])) / scale, places)}{suffix}"


def range_suffix(ends: tuple[dict[str, Any] | None, dict[str, Any] | None] | None, notes: Notes) -> str:
    """«(entre 3,9 % y 7,2 % en 2019-2023)» after the yield of the last year, the ends bare; nothing when
    the range has no two ends with a figure. ``notes`` is kept for the callers: the ends number nothing."""
    low, high = ends or (None, None)
    if not (has_value(low) and has_value(high)):
        return ""
    years = year_ranges((low.get("detail") or {}).get("years_used") or [])
    return f" (entre {_bare_pct(low)} y {_bare_pct(high)} en {years})"


UNREAD_ASSETS_NOTE = ("El balance tiene {amount} de otros activos financieros corrientes que no se restan "
                      "como caja: la deuda neta y el VE con toda la caja salen más altos de lo que saldrían "
                      "con ellos")


def unread_assets_note(analysis: dict[str, Any]) -> str | None:
    """The sentence on the other current financial assets the engine does not subtract, with its figure and
    mark, when the analysis says they are material; None otherwise."""
    cell = analysis.get("unread_financial_assets")
    if not cell:
        return None
    amount = f"{_million_text(cell['value'], analysis['currency'])} {cell['mark']}"
    return UNREAD_ASSETS_NOTE.format(amount=amount)


# The fixed sentences of the first page of a property company (spec of real estate, E2), each only when true
CASH_SENTENCE = ("De {pretax} de beneficio antes de impuestos, {fv} son cambios de valor de los inmuebles: "
                 "no han entrado en caja")
WITHOUT_CHANGES_SENTENCE = ("Sin los {fv} de cambios de valor de los inmuebles, que no han entrado en caja, "
                            "el resultado antes de impuestos{pretax} sería una pérdida de {left}")
VENTURES_SENTENCE = "{jv} del resultado operativo son de negocios conjuntos"
MIXED_SENTENCE = ("La empresa es promotora y patrimonialista: los inmuebles en alquiler son el {share} de su "
                  "activo")
RESTATED_SENTENCE = "Los balances de {years} están reexpresados; los anteriores, como se publicaron"
HALF_WAY_SENTENCE = ("En {years} solo el balance está reexpresado: resultados y flujos de caja, como se "
                     "publicaron")
ONE_OFF_SENTENCE = ("El resultado de promoción incluye {x} ganados vendiendo suelo y locales completos, que "
                    "no se repiten cada año{return_}; el resultado operativo conserva los del grupo")
ONE_OFF_RETURN = ": la rentabilidad de la promoción los quita"  # only when there is one
EXTENDED_SENTENCE = ("Después del cierre se ha alargado hasta {year} el vencimiento de {later}: sin esa "
                     "deuda, lo que vence en tres años es el {share}")
NET_DEBT_SENTENCE = "La empresa da {theirs}; estas tablas usan {ours} (deuda menos caja{liquid})"
AND_LIQUID = " e inversiones líquidas"
COMPANY_ROW_SENTENCE = ". La fila «Deuda neta / valor de los inmuebles, según la empresa» usa la suya"


def _amount(cell: Mapping[str, Any], currency: str) -> str:
    """An amount inside a sentence, with its mark and without its sign, which the sentence says."""
    return f"{_million_text(abs(Decimal(str(cell['value']))), currency)} {cell['mark']}"


def _net_amount(cell: Mapping[str, Any], currency: str) -> str:
    """A net debt inside a sentence; a negative one is net cash."""
    word = "caja" if Decimal(str(cell["value"])) < 0 else "deuda"
    return f"una {word} neta de {_amount(cell, currency)}"


def _percent_text(share: Decimal) -> str:
    return f"{spanish(share * 100, 1)} %"


def _real_estate_sentences(analysis: dict[str, Any], notes: Notes) -> list[str]:
    block = analysis.get("real_estate")
    if not block:
        return []
    last, currency = str(analysis["latest_balance"]["fiscal_year"]), analysis["currency"]
    mixed = block["mixed"]

    def recorded(measure: str) -> dict[str, Any] | None:
        cell = ((analysis.get("recorded") or {}).get(measure) or {}).get(last)
        return cell if cell and cell["value"] is not None else None  # one left out is no figure to say

    def positive(measure: str) -> dict[str, Any] | None:
        cell = recorded(measure)
        return cell if cell and Decimal(cell["value"]) > 0 else None

    said = []

    def marks(*cells: dict[str, Any] | None) -> str:
        return _marks(notes, *cells)

    fv, pretax = positive("fair_value_change"), block["pretax_profit"]
    if fv and pretax.get("value") is not None:
        left = Decimal(pretax["value"]) - Decimal(fv["value"])
        if left >= 0:
            said.append(CASH_SENTENCE.format(pretax=_amount(pretax, currency), fv=_amount(fv, currency))
                        + marks(fv))
        else:  # there would be a loss without them: the case the sentence matters most
            of = f" de {_amount(pretax, currency)}"
            if Decimal(pretax["value"]) < 0:
                of = f", una pérdida de {_amount(pretax, currency)},"
            said.append(WITHOUT_CHANGES_SENTENCE.format(
                fv=_amount(fv, currency), pretax=of,
                left=f"{_million_text(-left, currency)} {fv['mark']}") + marks(fv))
    ebit = block["ebit"].get("value")
    ventures = positive("jv_result_in_operating_result")
    if ventures and ebit is not None and Decimal(ventures["value"]) <= Decimal(ebit):
        said.append(VENTURES_SENTENCE.format(jv=_amount(ventures, currency)) + marks(ventures))
    owned = block["owned"]
    if mixed and owned is not None:
        said.append(MIXED_SENTENCE.format(share=_percent_text(Decimal(owned))))
    years, half_way = _restated_years(block["restated"])
    if years:
        said.append(RESTATED_SENTENCE.format(years=year_ranges(years)))
    if half_way:
        said.append(HALF_WAY_SENTENCE.format(years=year_ranges(half_way)))
    if mixed and (sales := positive("development_one_off_sales")):
        shown = block["series"]["development_return"][last]["value"] is not None
        said.append(ONE_OFF_SENTENCE.format(x=_amount(sales, currency),
                                            return_=ONE_OFF_RETURN if shown else "") + marks(sales))
    due, total = recorded("debt_due_3y"), recorded("total_debt")
    if due and total and Decimal(total["value"]) > 0 and (later := due["entry"].get("later")):
        amount = Decimal(later["amount"])
        share = (Decimal(due["value"]) - amount) / Decimal(total["value"])
        said.append(EXTENDED_SENTENCE.format(
            year=later["until"], later=f"{_million_text(amount, currency)} {due['mark']}",
            share=f"{_percent_text(share)} {due['mark']}") + marks(due, total))
    theirs = recorded("company_net_debt")
    ours = ((analysis["series"].get("solidity") or {}).get("net_debt") or {}).get(last)
    if theirs and ours and ours.get("value") is not None:
        theirs_text, ours_text = _net_amount(theirs, currency), _net_amount(ours, currency)
        if theirs_text.rsplit(" ", 1)[0] != ours_text.rsplit(" ", 1)[0]:  # the marks apart
            sentence = NET_DEBT_SENTENCE.format(theirs=theirs_text, ours=ours_text,
                                                liquid=AND_LIQUID if block["liquid_investments"] else "")
            said.append(sentence + (COMPANY_ROW_SENTENCE if recorded("ltv") else "") + marks(theirs, ours))
    return said


def _restated_years(events: Iterable[Mapping[str, Any]]) -> tuple[list[int], list[int]]:
    """The years whose balances stand on a restated basis, from the first one of the event to the one before
    the report that restated them; and those of them whose results and flows were not restated: the ones
    before the first year of the event of the flows. An event of the flows alone restated no balance."""
    balance = {line.id for line in load_chart().lines if line.statement == "bs"} | {INVESTMENT_PROPERTY}
    years: set[int] = set()
    flows: list[int] = []
    for event in events:
        restating = re.search(r"-(\d{4})-\d{2}-\d{2}-", event["evidence"])
        if not balance & set(event["lines"]):
            flows.append(event["first_fiscal_year"])
        elif restating:
            years.update(range(event["first_fiscal_year"], int(restating.group(1))))
    return sorted(years), sorted(y for y in years if flows and y < min(flows))


# The table of the recorded figures (spec of real estate, E3)
SCALE_NAMES = {"units": "", "thousands": " miles", "millions": " millones", "billions": " miles de millones"}
HOLDERS_NAMES = {"parent": "parte de los accionistas de la dominante",
                 "all": "con la parte de los socios minoritarios"}
NOTE_MEASURES = ("occupancy", "order_book")  # of a mixed company: prose of section 4, not the first page
SECTION_4_NOTE = "se comenta en la sección 4 de la nota"
LATER_NOTE = "después del cierre, {amount} pasa a vencer en {until} (p. {page})"
AT_MOST_NOTE = ("el informe no imprime su importe: la línea que los contiene es de {amount}; solo cuentan "
                "como cero en la suma de las partes, y cuando esa cifra entera no cambia nada")
ABSENT = "no hay"
NOT_USED = "no se usa"  # a record the engine leaves out; its footnote says why
NO_AMOUNT = "sin importe"  # an at-most record: its footnote says what is known of it
ABSENT_ITEM = "no está en el resultado operativo"
REFUND = "devolución"  # a charge the value subtracts
BLANK_PLACE = "sin importe propio"  # a place that holds part of the figure and prints none
PRINTED_WRAP = 30  # as the other tables of long text: a definition wraps
# unit of the catalogue -> (kind that formats it, unit of a reference)
PRINTED_KINDS = {"money": ("millions", "currency"), "fraction": ("pct", ""), "shares": ("millions", "shares"),
                 "per_share": ("plain", "per_share")}


def printed_kind(definition: MeasureDef) -> tuple[str, str]:
    """The kind and the unit a recorded figure is shown with: that of its unit, and two decimals for the
    yield of the properties."""
    kind, unit = PRINTED_KINDS[definition.unit]
    return ("pct_two" if definition.id == "net_initial_yield" else kind), unit


def _typed(figure: str) -> str:
    """A figure as it was typed, with the separators of Spanish."""
    value = typed_value(figure)
    return spanish(value, max(0, -value.as_tuple().exponent))


# A figure read in a picture: the note says so, shows the sum that holds it and what the sum lets through
IMAGE_NOTE = ("Leída en una imagen (p. {page}). Cuadra con su tabla: {equations}. "
              "La cuenta admite de {low} a {high}")
IMAGE_NO_ANCHOR = "Sin contraste con las cuentas"
IMAGE_NOTES = "Notas de la imagen: {notes}"


def image_note(entry: Mapping[str, Any], label: str | None = None) -> str:
    """The footnote of a record read in a picture: ``label`` names the figure where no row of its own does."""
    image = entry["image"]
    fraction = catalogue()[entry["measure"]].unit == "fraction"
    low, high = (spanish_printed(Decimal(v)) for v in image["range"])
    said = IMAGE_NOTE.format(page=image["page"], equations="; ".join(image["equations"]), low=low,
                             high=high + (" %" if fraction else SCALE_NAMES.get(image.get("scale"), "")))
    if image["anchor"] is None:
        said += f". {IMAGE_NO_ANCHOR}"
    if image["notes"]:
        said += ". " + IMAGE_NOTES.format(notes="; ".join(f"«{cell_text(n)}»" for n in image["notes"]))
    return said if label is None else f"{label}: {said[0].lower()}{said[1:]}"


def typed_signs_es(entry: Mapping[str, Any]) -> str:
    """The signs whoever recorded the figure typed, which the page alone did not give; "" with none."""
    typed = [f"{'−' if p['typed_sign'] == '-' else '+'}{_typed(p['figure'])}{SCALE_NAMES.get(p['scale'], '')}"
             for p in entry["printed"] if p.get("typed_sign")]
    return f"signo puesto a mano al registrar: {', '.join(typed)}" if typed else ""


def document_notes(entry: Mapping[str, Any]) -> list[str]:
    """What is said of the document a record was read in."""
    return [docmarks.said(mark, entry.get("group_page") is not None) for mark in entry.get("marks", ())]


def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
                 cell: Mapping[str, Any], crossing: Sequence[str] = ()) -> Row:
    entry, currency = cell["entry"], analysis["currency"]
    kind, unit = printed_kind(definition)
    scale, places, suffix = KINDS[kind]
    left_out = str(cell.get("reason") or "").startswith((UNQUALIFIED, AGAINST_TAG))
    if left_out:
        value = NOT_USED
    elif entry["effect"] == "absent":  # of an item of the operating result: it may be printed below it
        value = f"{ABSENT_ITEM if definition.id in ITEMS else ABSENT} {cell['mark']}"
    elif cell["value"] is None:
        value = NO_AMOUNT
    else:
        value = f"{spanish(Decimal(cell['value']) / scale, places)}{suffix}"
        value += f" {currency}" if unit == "per_share" else " M acc." if unit == "shares" else ""
        value += f" {cell['mark']}"
    parts = entry["printed"]
    places = definition.place_labels
    typed, blank = "", []
    for p in parts:
        if p["figure"] is not None:
            less = p.get("subtracted")
            sign = (" − " if less else " + ") if typed else "−" if less else ""
            typed += f"{sign}{_typed(p['figure'])}{SCALE_NAMES.get(p['scale'], '')}"
            if places and p.get("place"):
                typed += f" ({f'{REFUND}, ' if less else ''}{places[p['place']]})"
        elif places and p.get("place"):
            blank.append(places[p["place"]])
    typed = typed or NO_VALUE
    if blank:  # something is not in the sum: the value is a floor
        typed += f"; {BLANK_PLACE}: {', '.join(dict.fromkeys(blank))}"
        value = value if left_out else f"{bound_of(entry)} {value}"
    if entry["effect"] == "lowers" and typed != NO_VALUE:  # the page prints no sign
        typed += " (resta)"
    pages = ", ".join(str(page) for page in dict.fromkeys(p["page"] for p in parts)) or NO_VALUE
    definition_said = entry["definition"]
    said = f"«{cell_text(definition_said)}» (p. {entry['definition_page']})" if definition_said else NO_VALUE

    footnotes = [reasons.cell_sentence(cell["reason"])] if left_out else []
    if entry.get("image") and not left_out:  # how it was read, or why it no longer counts
        footnotes = [image_note(entry) if cell["value"] is not None
                     else _explained(str(cell.get("reason")), GAP_TEXT)]
    if by_hand := typed_signs_es(entry):
        footnotes.append(by_hand)
    if later := entry.get("later"):
        footnotes.append(LATER_NOTE.format(amount=_million_text(Decimal(later["amount"]), currency),
                                           until=later["until"], page=later["page"]))
    basis = [f"base {BASIS_NAMES[entry['basis']]}" if entry["basis"] else "",
             f"tasador {clean(entry['appraiser'])}" if entry["appraiser"] else "",
             HOLDERS_NAMES.get(entry["holders"] or "", "")]
    if any(basis):
        footnotes.append(", ".join(x for x in basis if x))
    if bound := entry.get("at_most"):
        footnotes.append(AT_MOST_NOTE.format(amount=_million_text(Decimal(bound), currency)))
    footnotes += [reasons.cell_sentence(code) for code in cell["checks"]]
    footnotes += document_notes(entry)
    if said_of_it := qualifiers_es(entry):
        footnotes.append(clean(said_of_it))
    block = analysis.get(REAL_ESTATE)
    if block and block["mixed"] and definition.id in NOTE_MEASURES:
        footnotes.append(SECTION_4_NOTE)
    footnotes += crossing

    def row(notes: Notes) -> list[str]:
        marked = value + "".join(f" [{notes.ref(text)}]" for text in footnotes)
        return [definition.label_es, year, marked, typed, said, pages]

    return row


def _without_definition(row: Row) -> Row:
    return lambda notes: [cell for i, cell in enumerate(row(notes)) if i != 4]


def printed_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """Every recorded figure of a property company, an insurer or a bank with what the page prints, in the
    order of the catalogue. A general company has no such table."""
    if not (analysis.get(REAL_ESTATE) or analysis.get(INSURER_BLOCK) or analysis.get(BANK_BLOCK)):
        return {}
    recorded = analysis.get("recorded") or {}
    crossed = {measure: crossing_notes(measure, recorded) for measure in catalogue()}
    rows = [_printed_row(analysis, definition, year, cell, crossed[measure].get(year, ()))
            for measure, definition in catalogue().items()
            for year, cell in sorted((recorded.get(measure) or {}).items())]
    if not rows:
        return {}
    header, words = ["Cifra", "Año", "Valor", "En el informe", "Definición", "Página"], (3, 4, 5)
    # a bank or an insurer quotes few definitions, and an empty column takes the width of the others
    defined = any(cell["entry"]["definition"] for years in recorded.values() for cell in years.values())
    if not analysis.get(REAL_ESTATE) and not defined:
        header, words = [*header[:4], header[5]], (3, 4)
        rows = [_without_definition(row) for row in rows]
    return paged("printed_measures",
                 f"Cifras copiadas del informe anual (importes en millones de {analysis['currency']})",
                 header, rows, text_columns=words, wrap=PRINTED_WRAP)


CYCLE_SENTENCE = "Con menos de cinco años comparables no se puede hablar de un ciclo."
NEGATIVE_COST_SENTENCE = ("Un coste negativo quiere decir que la empresa ganó dinero asegurando, además de "
                          "tener el dinero de los asegurados.")
CONFIDENCE_SENTENCE = ("El nivel de confianza de las provisiones bajó del {before} % al {after} %. El "
                       "informe no dice cuánto del resultado viene de ahí.")
OLD_STANDARD_SENTENCE = ("Las cifras de 2022 y anteriores publicadas con la norma antigua no se comparan con "
                         "estas.")
# a solvency sentence names its basis, so that it can be copied alone and is never a ratio of no known basis
TRANSITIONALS_SENTENCE = ("El ratio de solvencia usa medidas transitorias o de ajuste; sin ellas sería del "
                          "{ratio} % ({basis}).")
MINORITIES_SENTENCE = ("El margen y el dinero de los asegurados son de todo el grupo; el beneficio, el "
                       "patrimonio y el precio, de los accionistas de la dominante. Los minoritarios se "
                       "llevan más del 10 % del beneficio: no son de la misma gente.")
FOR_SALE_SENTENCE = ("Hay activos mantenidos para la venta: el inmovilizado intangible que haya dentro de "
                     "ellos no se resta del valor contable tangible.")
DEFERRED_TAX_SENTENCE = ("Sin el ajuste por impuestos diferidos el ratio de solvencia sería del {ratio} % "
                         "({basis}).")
UNREALISED_SENTENCE = ("Ganancias o pérdidas todavía sin pasar por resultados, dentro del patrimonio: "
                       "{amount} millones de {currency}.")


def _marks(notes: Notes, *cells: dict[str, Any] | None) -> str:
    """The footnotes of the marked documents a sentence reads its figures from."""
    codes = [code for cell in cells if cell for code in cell.get("notes", ())
             if code.startswith(docmarks.NOTE)]
    return "".join(f" [{notes.reason(code)}]" for code in dict.fromkeys(codes))


def _insurer_sentences(analysis: dict[str, Any], notes: Notes) -> list[str]:
    """The fixed sentences of the first page of an insurer (spec D), each only when it is true."""
    block = analysis.get(INSURER_BLOCK)
    if not block:
        return []
    last = str(analysis["latest_balance"]["fiscal_year"])

    def marks(name: str) -> str:
        return _marks(notes, block["series"][name].get(last))

    def number(name: str) -> Decimal | None:
        value = (block["series"][name].get(last) or {}).get("value")
        return None if value is None else Decimal(value)

    out = []
    if block["comparable_years"] < 5:
        out.append(CYCLE_SENTENCE)
    cost, result = number("float_cost"), number("underwriting_result")
    if cost is not None and cost < 0 and result is not None and result > 0:
        out.append(NEGATIVE_COST_SENTENCE)
    if fall := block["confidence_fall"]:
        held = (analysis.get("recorded") or {}).get("risk_adjustment_confidence") or {}
        out.append(CONFIDENCE_SENTENCE.format(before=spanish(Decimal(fall["from"]) * 100, 0),
                                              after=spanish(Decimal(fall["to"]) * 100, 0))
                   + _marks(notes, held.get(str(int(last) - 1)), held.get(last)))
    if block["old_standard"]:
        out.append(OLD_STANDARD_SENTENCE)
    ratio, without = number("solvency_ratio"), number("solvency_ratio_unadjusted")

    def same_basis(measure: str) -> bool:
        """The perimeter, the model and the date of ``measure`` are those of the ratio of the page."""
        said = block["qualifiers"]
        return ratio is not None and said[measure].get(last) == said["solvency_ratio"].get(last)

    def basis() -> str:
        return basis_es(analysis, "solvency_ratio", block["qualifiers"]["solvency_ratio"][last])

    if without is not None and same_basis("solvency_ratio_unadjusted") and without != ratio:
        out.append(TRANSITIONALS_SENTENCE.format(ratio=spanish(without * 100, 0), basis=basis())
                   + marks("solvency_ratio_unadjusted"))
    if block["minorities"]:
        out.append(MINORITIES_SENTENCE)
    if block["assets_held_for_sale"] and number("tbv_per_share") is not None:
        out.append(FOR_SALE_SENTENCE)
    if (taxed := number("solvency_without_deferred_tax")) is not None and same_basis("own_funds"):
        out.append(DEFERRED_TAX_SENTENCE.format(ratio=spanish(taxed * 100, 0), basis=basis())
                   + marks("solvency_without_deferred_tax"))
    if (unrealised := number("valuation_adjustments")) is not None:
        out.append(UNREALISED_SENTENCE.format(amount=spanish(unrealised / 1_000_000, 1),
                                              currency=analysis["currency"])
                   + marks("valuation_adjustments"))
    return out


PAST_CLAIMS_SIGN = ("positivo: se había reservado de más y suma al resultado; negativo: se reservó de menos "
                    "y resta")
RISK_ADJUSTMENT_SIGN = "Ajuste por riesgo, positivo: suma al resultado; negativo: resta."
# what a reader who does not know insurance needs under each figure of the first page: no verdict in them
MARGIN_GLOSS = ("Margen técnico: lo que queda de cada 100 de ingresos por seguro después de los siniestros, "
                "los gastos del servicio y el reaseguro, sin contar las inversiones; el medio divide el "
                "resultado de todos esos años entre sus ingresos.")
# the two glosses of a ratio do not spell its name: copied into a note, «ratio combinado» and «ratio de
# solvencia» ask for the basis beside them, which is in the label of the row and not here
COMBINED_GLOSS = ("Combinado: siniestros y gastos por cada 100 de ingresos, con la definición de la "
                  "empresa; por debajo del 100 %, asegurar deja margen antes de las inversiones.")
NET_GLOSS = ("«Neto de reaseguro en los dos lados»: la parte del reaseguro se descuenta de los ingresos y de "
             "los siniestros.")
SOLVENCY_GLOSS = ("Solvencia: fondos propios entre el capital que exige la norma; el 100 % es el "
                  "mínimo.")


def _insurer_glosses(analysis: dict[str, Any]) -> list[str]:
    """What the words of the first page of an insurer mean, each only when its figure is there."""
    block = analysis.get(INSURER_BLOCK)
    if not block:
        return []
    last = str(analysis["latest_balance"]["fiscal_year"])

    def there(name: str) -> bool:
        return (block["series"][name].get(last) or {}).get("value") is not None

    out = []
    if there("underwriting_margin") or block["span"]["margin"].get("value") is not None:
        out.append(MARGIN_GLOSS)
    if there("combined_ratio"):
        out.append(COMBINED_GLOSS)
        if block["qualifiers"]["combined_ratio"].get(last, {}).get("reinsurance") == "net":
            out.append(NET_GLOSS)
    if there("past_claims_points"):
        out.append(f"Siniestros de años anteriores, {PAST_CLAIMS_SIGN}.")
    if there("solvency_ratio"):
        out.append(SOLVENCY_GLOSS)
    return out


BANK_PRINTED_ROTE = "El banco publica un ROTE del {theirs}; aquí es del {ours}."
BANK_ROTE_DEFINITION = " Su definición: «{words}»."
BANK_EFFICIENCY = "Sin tasas ni aportaciones a fondos, la eficiencia pasa {without}; con ellas, {with_}."
BANK_EQUITY_CHARGES = "Además, {amount} se cargaron directamente al patrimonio, fuera del beneficio."
BANK_FOR_SALE = ("El ROTE incluye el resultado del negocio en venta{amount}; los créditos y depósitos de la "
                 "tabla no lo incluyen, el capital sí.")
BANK_FOR_SALE_UNKNOWN = "No se sabe si hay un negocio en venta de más del 1 % del activo: {why}."
BANK_DISCONTINUED = "El ROTE incluye {result} de {amount} de negocios vendidos o en venta."
BANK_HEDGES = ("El valor en libros de los bonos ya recoge {amount} de coberturas: que baje la pérdida "
               "latente no indica por sí solo que los bonos se hayan recuperado.")
BANK_NO_CYCLE = ("La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo "
                 "completo.")
BANK_TRANSITIONAL = "El CET1 aplica reglas transitorias."
BANK_CLOSING_LCR = "El LCR es del día de cierre, no la media de doce meses."
BANK_YEAR_END_SHARES = ("El valor contable tangible por acción y el PER usan las acciones en circulación "
                        "al cierre del ejercicio, no la media del año.")
ROTE_APART = Decimal("0.001")  # 0,1 points
EFFICIENCY_APART = Decimal("0.005")  # 0,5 points
CYCLE_FROM = 2015  # a series that starts from here on has seen no credit crisis


def _bank_efficiency(series: Mapping[str, Any], before: str, last: str) -> list[str]:
    """Both ratios, both years, and only when their changes differ: no cause is named."""
    with_, without = series["efficiency"], series["efficiency_without_charges"]
    cells = [with_.get(before), with_.get(last), without.get(before), without.get(last)]
    if not all(has_value(c) for c in cells):
        return []
    old, new, old_without, new_without = (Decimal(c["value"]) for c in cells)
    if abs((new - old) - (new_without - old_without)) < EFFICIENCY_APART:
        return []

    def pair(first: Mapping[str, Any], second: Mapping[str, Any], note: str, words: str) -> str:
        # one year may have a charge with no amount and the other not: then each says it of itself
        bound = [note in cell.get("notes", ()) for cell in (first, second)]
        own = f" ({words})" if any(bound) and not all(bound) else ""
        old_, new_ = (_percent_text(Decimal(cell["value"])) + (own if said else "")
                      for cell, said in zip((first, second), bound, strict=True))
        return f"{f'{words} ' if all(bound) else ''}del {old_} al {new_}"

    return [BANK_EFFICIENCY.format(
        without=pair(cells[2], cells[3], "bank_charges_at_most", "como mucho"),
        with_=pair(cells[0], cells[1], "bank_charges_at_least", "al menos"))]


def _bank_sentences(analysis: dict[str, Any], notes: Notes) -> list[str]:
    """The fixed sentences under the key figures of a bank: each printed if and only if it is true."""
    block = analysis.get(BANK_BLOCK)
    if not block:
        return []
    last = str(analysis["latest_balance"]["fiscal_year"])
    before, currency = str(int(last) - 1), analysis["currency"]
    series, facts = block["series"], block["sentences"]

    def recorded(measure: str, year: str = last) -> dict[str, Any] | None:
        cell = ((analysis.get("recorded") or {}).get(measure) or {}).get(year)
        return cell if has_value(cell) else None

    def marks(*cells: dict[str, Any] | None) -> str:
        return _marks(notes, *cells)

    said = [BANK_YEAR_END_SHARES]
    theirs, ours = recorded("rote_printed"), series["rote"][last]
    if theirs and has_value(ours):
        a, b = Decimal(theirs["value"]), Decimal(ours["value"])
        if abs(a - b) > ROTE_APART:
            words = theirs["entry"].get("definition")
            said.append(BANK_PRINTED_ROTE.format(theirs=_percent_text(a), ours=_percent_text(b))
                        + (BANK_ROTE_DEFINITION.format(words=clean(words)) if words else "")
                        + marks(theirs, ours))
    if facts["compares_years"]:
        ratios = (series[name].get(year) for name in ("efficiency", "efficiency_without_charges")
                  for year in (before, last))
        said += [sentence + marks(*ratios) for sentence in _bank_efficiency(series, before, last)]
    if facts["equity_charges"] is not None:
        said.append(BANK_EQUITY_CHARGES.format(amount=_million_text(facts["equity_charges"], currency))
                    + marks(((analysis.get("recorded") or {}).get("regulatory_charges") or {}).get(last)))
    discontinued = Decimal(facts["discontinued"] or 0)
    if facts["held_over_limit"] is None:
        why = reasons.cell_sentence(facts["held_over_limit_reason"])
        said.append(BANK_FOR_SALE_UNKNOWN.format(why=why))
    if has_value(ours):  # «El ROTE incluye» is true only of a ROTE that is there
        if facts["held_over_limit"]:  # the amount keeps its sign
            said.append(BANK_FOR_SALE.format(
                amount=f" ({_million_text(discontinued, currency)})" if discontinued else ""))
        elif discontinued:
            said.append(BANK_DISCONTINUED.format(
                result="un beneficio" if discontinued > 0 else "una pérdida",
                amount=_million_text(abs(discontinued), currency)))
    hedges = recorded("bond_hedges")
    books = [recorded(m, y) for y in (before, last) for m in ("bonds_book", "bonds_fair_value")]
    if facts["compares_years"] and facts["hedges"] and hedges and all(books):
        old_book, old_fair, book, fair = (Decimal(c["value"]) for c in books)
        if old_book > old_fair and book - fair < old_book - old_fair:  # a latent loss, now smaller
            said.append(BANK_HEDGES.format(amount=_amount(hedges, currency)) + marks(hedges, *books))
    if block["first_year"] >= CYCLE_FROM:
        said.append(BANK_NO_CYCLE)
    if facts["rules"] == "transitional":
        said.append(BANK_TRANSITIONAL)
    if facts["average"] == "closing":
        said.append(BANK_CLOSING_LCR)
    return said


def summary_figures(analysis: dict[str, Any]) -> str:
    last = str(analysis["latest_balance"]["fiscal_year"])
    choices = key_rows(analysis, lambda cell: _amount(cell, analysis["currency"]),
                       lambda value: spanish(Decimal(str(value)), 2) + "x",
                       lambda value: spanish(Decimal(str(value)) / MILLION, 1))
    notes = Notes(first_stored_year(analysis))
    rows = []
    marked: dict[str, list[str]] = {}  # mark -> the rows whose figure carries it, as they come
    for choice in choices:
        amount = choice.kind == AMOUNT_KIND
        if has_value(choice.cell):
            marked.setdefault(choice.cell["mark"], []).append(choice.short)
        text = (figure(choice.cell, "millions" if amount else choice.kind, notes,
                       unit=f" M {analysis['currency']}" if amount else "", marked=False)
                if choice.cell is not None else NO_VALUE)
        if choice.then:
            template, second, kind = choice.then
            text += template.replace("{x}", figure(second, kind, notes, marked=False))
        text += range_suffix(choice.ends, notes)
        text += "".join(f" [{notes.ref(template, years)}]" for template, years in choice.footnotes)
        rows.append([cell_text(choice.label), text])  # a label may name the appraiser, typed by hand
    years = set().union(*(cell_years(c.cell) | cell_years((c.ends or (None, None))[0])
                          | cell_years(c.then[1] if c.then else None) for c in choices))
    quality = "; ".join(f"{', '.join(labels)}, {mark}" for mark, labels in marked.items())
    extra = [*([QUALITY_LINE + quality] if quality else []),
             *([clean(analysis["small_activity"])] if "small_activity" in analysis else []),
             *_short_price_line(analysis), *_pending_line(analysis), *contrast_warning(analysis),
             *basis_extra(years, analysis, (c.cell for c in choices)),
             *_summary_funds_notes(analysis), *_real_estate_sentences(analysis, notes),
             *_insurer_sentences(analysis, notes), *_insurer_glosses(analysis),
             *_bank_sentences(analysis, notes)]
    return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                 notes, extra)


def _summary_funds_notes(analysis: dict[str, Any]) -> list[str]:
    """What the key figures say of client funds: with an own cash no row is left on the engine's net debt,
    so its caveat gives way to where the figures on all the cash are."""
    if (analysis.get("market") or {}).get("own_cash"):
        return [OWN_CASH_HEADLINE_NOTE, *_own_cash_line(analysis)]
    unread = unread_assets_note(analysis)  # own cash is not affected by it
    return [*client_funds_notes(analysis), *([unread] if unread else [])]


# What follows the date of a price with sessions after it; the PDF footer reads it back from the run's tables
OLD_PRICE_ES = "cotización del {date} (de hace {days} {unit}; ha habido sesiones después)"
OLD_PRICE = re.compile(r"cotización del (\d{4}-\d{2}-\d{2}) "
                       r"\(de hace -?\d+ días?; ha habido sesiones después\)")


def _quoted_on(price: dict[str, Any], date_: str) -> str:
    """«cotización del D», with its age when there are sessions after that day."""
    detail = price.get("detail") or {}
    if not detail.get("later_sessions"):
        return f"cotización del {date_}"
    days = detail["days_old"]
    return OLD_PRICE_ES.format(date=date_, days=days, unit="día" if days == 1 else "días")


def _ratios_title(market: dict[str, Any], tail: str = "") -> str:
    """«a precio de hoy» only while no session has followed that of the price."""
    detail = (market.get("price") or {}).get("detail") or {}
    at = f"al precio del {detail['price_date']}" if detail.get("later_sessions") else "a precio de hoy"
    return f"Ratios {at}{tail}"


def _short_price_line(analysis: dict[str, Any]) -> list[str]:
    """The one price line of the summary: the price, its date and the two doubts worth the words."""
    market = analysis["market"]
    price, quote = market.get("price") or {}, market.get("quote") or {}
    if price.get("value") is None:
        return []
    notes = set(price.get("notes", ()))
    doubts = [text for code, text in (("price_given_by_hand", "precio dado a mano"),
                                      ("price_not_checked", "sin contrastar")) if code in notes]
    currency = (price.get("detail") or {}).get("currency") or analysis["currency"]  # the engine converts
    line = f"Precio: {spanish(Decimal(str(price['value'])), 2)} {currency}"
    if quote.get("price_date"):
        line += f", {_quoted_on(price, quote['price_date'])}"
    return [f"{line}; {', '.join(doubts)}" if doubts else line]


def _pending_line(analysis: dict[str, Any]) -> list[str]:
    return [line for line in _price_line(analysis, []) if line.startswith("Datos pendientes")]


# ---- what the price discounts ----------------------------------------------------------------

# (id in the ``discount`` of the block, label, how it is shown), in the order of the rows
DISCOUNT_ROWS = (
    ("nav_per_share", "Valor neto de los activos por acción, según la empresa", "plain"),
    ("price", "Precio", "plain"),
    ("paid_over_property", "Valor de los inmuebles que paga el precio, frente al del balance", "pct"),
    ("net_initial_yield", "Rentabilidad inicial neta, según la empresa", "pct_two"),
    ("implied_yield", "Rentabilidad que sale a ese precio", "pct_two"),
    ("nav_yield_up_025", "Valor neto por acción si la rentabilidad exigida sube 0,25 puntos", "plain"),
    ("nav_yield_up_050", "Valor neto por acción si la rentabilidad exigida sube 0,5 puntos", "plain"),
    ("nav_yield_up_100", "Valor neto por acción si la rentabilidad exigida sube 1 punto", "plain"),
)
DISCOUNT_ARITHMETIC = ("Es aritmética sobre cifras de la empresa y un precio: ninguna fila es lo que vale la "
                       "acción, ni un precio objetivo, ni una recomendación. Las subidas de la rentabilidad "
                       "exigida son tres pasos fijos, no una previsión del motor")
DISCOUNT_ASSUMPTIONS = ("Toda la diferencia entre el precio y el valor neto de los activos se pone en los "
                        "inmuebles; las obras y el suelo se mueven como los inmuebles alquilados; las "
                        "rentas, la deuda y los impuestos se quedan como están")
DISCOUNT_DATES = "El precio y el balance son de fechas distintas: {quoted}; balance a {balance}"
DISCOUNT_NO_PRICE = "Sin precio; balance a {balance}"
DISCOUNT_ALL_GONE = "la caída se lleva todo el valor neto"  # under a value per share below zero
DISCOUNT_MINORITIES = ("Los socios minoritarios tienen {amount} millones de {currency} del patrimonio "
                       "({share} %) y no consta qué inmuebles les corresponden: {direction}")
# which way the figures err with the property of the minorities inside, by the side of the price
DISCOUNT_UNDER = "el descuento y la rentabilidad que sale son menores que los reales, y las caídas mayores"
DISCOUNT_OVER = "la prima es menor que la real, la rentabilidad que sale mayor, y las caídas mayores"
DISCOUNT_FALLS = "las caídas salen mayores que las reales"
DISCOUNT_UNKNOWN_MINORITIES = ("No consta si hay socios minoritarios: si los hay, sus inmuebles van contados "
                               "como de la acción")


DISCOUNT_TAKEN_OUT = ("De los inmuebles del balance se han quitado {amount} millones de {currency} "
                      "({share} %){read}, la parte de los socios minoritarios")
DISCOUNT_UNCHECKED = ("La escala del valor neto de los activos no se ha podido comprobar: no consta el "
                      "número de acciones con el que compararlo")


def _discount_dates(analysis: Mapping[str, Any], balance: str) -> str:
    market = analysis["market"]
    price, quoted = market.get("price") or {}, (market.get("quote") or {}).get("price_date")
    if price.get("value") is None or not quoted:
        return DISCOUNT_NO_PRICE.format(balance=balance)
    return DISCOUNT_DATES.format(quoted=_quoted_on(price, quoted), balance=balance)


def _discount_minorities(found: Mapping[str, Any], currency: str) -> list[str]:
    """What the table says when it could not take the property of the minorities out of that of the shares."""
    minorities = found.get("minorities")
    if minorities is None:
        return []
    if minorities["amount"] is None:
        return [DISCOUNT_UNKNOWN_MINORITIES]
    paid = found["cells"]["paid_over_property"].get("value")
    side = 0 if paid is None else Decimal(str(paid)).compare(Decimal(0))
    direction = DISCOUNT_UNDER if side < 0 else DISCOUNT_OVER if side > 0 else DISCOUNT_FALLS
    return [DISCOUNT_MINORITIES.format(
        amount=spanish(Decimal(minorities["amount"]) / MILLION, 1), currency=currency, direction=direction,
        share=spanish(Decimal(minorities["share"]) / PERCENT, 1))]


def _discount_checks(found: Mapping[str, Any], currency: str) -> list[str]:
    """What the table took out of the property, and whether the scale of the values could be checked."""
    said = []
    if taken := found.get("minorities_removed"):
        said.append(DISCOUNT_TAKEN_OUT.format(
            amount=spanish(Decimal(taken["amount"]) / MILLION, 1), currency=currency,
            share=spanish(Decimal(taken["share"]) / PERCENT, 1),
            read=" (leído en una imagen)" if taken.get("image") else ""))
    if found.get("scale_unchecked"):
        said.append(DISCOUNT_UNCHECKED)
    return said


def _discount_images(analysis: Mapping[str, Any]) -> list[str]:
    """What the table took from a picture: the yield and the property of the minorities of the balance's
    year, this one in no row of its own."""
    recorded = analysis.get("recorded") or {}
    last = str(analysis["latest_balance"]["fiscal_year"])  # the year of the table
    out = []
    for measure in ("net_initial_yield", "minority_property"):
        cell = (recorded.get(measure) or {}).get(last)
        if cell and cell["value"] is not None and cell["entry"].get("image"):
            out.append(image_note(cell["entry"], catalogue()[measure].label_es))
    return out


def price_discount_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """«Qué descuenta el precio», for an owner that does not develop. No table when not one of its computed
    figures exists: each gap is then in «Lo que no sé»."""
    found = (analysis.get(REAL_ESTATE) or {}).get("discount")
    if not found or not any(has_value(found["cells"][name]) for name in DISCOUNT_FIGURES):
        return {}
    notes = Notes(first_stored_year(analysis))
    rows = []
    for key, label, kind in DISCOUNT_ROWS:
        cell = found["cells"][key]
        text = figure(cell, kind, notes)
        if key.startswith("nav_yield_") and has_value(cell) and Decimal(str(cell["value"])) < 0:
            text += f" [{notes.ref(DISCOUNT_ALL_GONE)}]"
        rows.append([label, text])
    extra = [DISCOUNT_ARITHMETIC, DISCOUNT_ASSUMPTIONS, _discount_dates(analysis, found["balance_date"]),
             *_discount_images(analysis),
             *_discount_minorities(found, analysis["currency"]),
             *_discount_checks(found, analysis["currency"])]
    title = f"Qué descuenta el precio (importes por acción en {analysis['currency']})"
    return {"price_discount": table("price_discount", title, ["Cifra", "Valor"], rows, notes, extra)}


# ---- from the profit to the FFO (spec of 2026-12-27) -----------------------------------------

# each term as what it adds to the profit, in the order of the table
FFO_TERM_ROWS = (
    ("fair_value_change", "Cambios de valor de los inmuebles"),
    ("disposal_and_bargain_gains", "Ventas de inmovilizado y compras ventajosas"),
    ("impairments", "Deterioros y otros cambios de valor"),
    ("financial_value_change", "Instrumentos financieros y coste de cancelar deuda"),
    ("tax_on_adjustments", "Impuestos ligados a esas partidas"),
    ("jv_adjustments", "Las mismas partidas en los negocios conjuntos"),
    ("minority_adjustments", "Parte de los socios minoritarios en esas partidas"),
    ("hybrid_coupon", "Cupón de los híbridos"),
    ("trading_margin", "Margen de los edificios vendidos desde existencias"))
FFO_MULTIPLES = (("price_ffo", "Precio / FFO, calculado", "times"),
                 ("payout_ffo", "Reparto / FFO, calculado", "pct"))
# a comparison is one row: its amount and what it is of the other figure
FFO_PAIRS = {"vs_epra": "vs_epra_pct", "vs_company": "vs_company_pct"}
FFO_TOTALS = ("ffo", "ffo_per_share")  # in bold, under a rule in the PDF
# why a term is 0 without a record (``metrics.ffo``): the cell says it is not asked
FFO_NOT_ASKED = ("ffo_minorities_in_parent", "ffo_no_associates", "ffo_no_trading")
FFO_SENTENCE = ("{subject} el beneficio de los accionistas de la matriz sin tasaciones, ventas de "
                "inmuebles ni otros cambios de valor, y sin los impuestos y la parte de los socios "
                "minoritarios que van con ellos{development}. No es caja: no descuenta las obras en los "
                "edificios.")
FFO_COPIED = ("Los impuestos, los negocios conjuntos y los minoritarios de esos ajustes se copian del "
              "informe: un parecido no prueba ese reparto.")
FFO_THEIRS = "{pair} miden cosas distintas: ella elige qué partidas deja fuera"
FFO_NOTHING = "No se ha anotado ninguna cifra de la empresa con la que compararlo"
FFO_LAST_ONLY = "solo del último ejercicio, con la cotización de hoy"
FFO_SKIPPED = "No se {verb} {years}: falta alguna cifra para calcularlo."


def ffo_rows(mixed: bool) -> dict[str, tuple[str, str]]:
    """``series -> (label, kind)`` of the figures that stand under the terms. A mixed company's table has
    its development inside and is never called an FFO."""
    ours = "Beneficio sin tasaciones ni ventas, calculado" if mixed else "FFO, calculado"
    theirs = "Resultado recurrente" if mixed else "FFO o resultado recurrente"
    return {
        "ffo": (ours, "millions"), "ffo_per_share": ("Por acción (diluida)", "plain"),
        "ffo_tax_inside": ("Impuesto sobre beneficios que queda dentro (gasto en positivo)", "millions"),
        "epra_earnings": ("EPRA Earnings, según la empresa", "millions"),
        "vs_epra": ("El calculado menos el EPRA Earnings", "millions"),
        "vs_epra_pct": ("El calculado menos el EPRA Earnings, en porcentaje", "pct"),
        "company_ffo": (f"{theirs}, según la empresa", "millions"),
        "vs_company": ("El calculado menos el de la empresa", "millions"),
        "vs_company_pct": ("El calculado menos el de la empresa, en porcentaje", "pct"),
        "company_over_epra": ("Lo que la empresa añade: su cifra menos el EPRA Earnings", "millions")}


def _ffo_term(label: str, cells: Sequence[dict[str, Any]], records: Sequence[dict[str, Any] | None]) -> Row:
    def row(notes: Notes) -> list[str]:
        texts = []
        for cell, record in zip(cells, records, strict=True):
            codes = cell.get("notes", ())
            if why := next((code for code in codes if code.split(":")[0] in FFO_NOT_ASKED), None):
                texts.append(f"no se pide [{notes.reason(why)}]")
            elif not has_value(cell):
                texts.append(figure(cell, "millions", notes))
            elif "printed_measure" not in codes:  # the balance shows no minorities
                texts.append("no hay")
            elif record and record["entry"]["effect"] == "absent":
                texts.append(f"no hay {cell['mark']}")
            else:
                texts.append(figure(cell, "millions", notes))
        return [label, *texts]

    return row


def _ffo_row(label: str, kind: str, cells: Sequence[dict[str, Any]]) -> Row:
    return lambda notes: [label, *(figure(cell, kind, notes) for cell in cells)]


def _ffo_pair(label: str, amounts: Sequence[dict[str, Any]], shares: Sequence[dict[str, Any]]) -> Row:
    def row(notes: Notes) -> list[str]:
        texts = []
        for amount, share in zip(amounts, shares, strict=True):
            if not has_value(amount):  # one gap: the percentage hangs on it
                texts.append(figure(amount, "millions", notes))
                continue
            first = figure(amount, "millions", notes, marked=not has_value(share))
            texts.append(f"{first}; {figure(share, 'pct', notes)}")
        return [label, *texts]

    return row


def _ffo_last(label: str, kind: str, cell: dict[str, Any], columns: int) -> Row:
    def row(notes: Notes) -> list[str]:
        before = [f"{NO_VALUE} [{notes.ref(FFO_LAST_ONLY)}]" for _ in range(columns - 1)]
        return [label, *before, figure(cell, kind, notes)]

    return row


def ffo_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """«Del beneficio al FFO» of a property company: the terms, the figure and what the company publishes
    beside it. An owner that does not develop has its two multiples too, in the last year."""
    block = analysis.get(REAL_ESTATE)
    if not block or not (found := block.get("ffo")):
        return {}
    mixed, years, series = block["mixed"], found["years"], found["series"]
    recorded = analysis.get("recorded") or {}

    def cells(name: str) -> list[dict[str, Any]]:
        return [series[name][year] for year in years]

    theirs = {name: any(map(has_value, cells(name))) for name in ("epra_earnings", "company_ffo")}
    left_out = set()
    if not theirs["epra_earnings"]:
        left_out |= {"epra_earnings", "vs_epra", "vs_epra_pct", "company_over_epra"}
    if not theirs["company_ffo"]:
        left_out |= {"company_ffo", "vs_company", "vs_company_pct", "company_over_epra"}
    rows = [_ffo_row("Beneficio de los accionistas de la matriz", "millions", cells("profit"))]
    rows += [_ffo_term(label, cells(key), [(recorded.get(key) or {}).get(year) for year in years])
             for key, label in FFO_TERM_ROWS if key in series]
    ends: set[int] = set()  # a table too long for a page is cut before what is compared with the FFO
    for key, (label, kind) in ffo_rows(mixed).items():
        if key in left_out or key in FFO_PAIRS.values():
            continue
        if key in ("epra_earnings", "company_ffo"):
            ends = ends or {len(rows)}
        if key in FFO_PAIRS:
            rows.append(_ffo_pair(label, cells(key), cells(FFO_PAIRS[key])))
        else:
            rows.append(_ffo_row(f"**{label}**" if key in FFO_TOTALS else label, kind, cells(key)))
    rows += [_ffo_last(label, kind, found["market"][key], len(years))
             for key, label, kind in FFO_MULTIPLES if key in found["market"]]

    subject, development = ("Es", "; incluye la promoción") if mixed else ("El FFO es", "")
    closing = [FFO_SENTENCE.format(subject=subject, development=development), FFO_COPIED]
    if theirs["company_ffo"]:
        pair = "La cifra de la empresa y esta" if mixed else "El FFO de la empresa y el nuestro"
        closing.append(FFO_THEIRS.format(pair=pair))
    elif not theirs["epra_earnings"]:
        closing.append(FFO_NOTHING)
    extra = []
    if skipped := found["skipped"]:  # under every part: it is about the columns
        verb = "muestra" if len(skipped) == 1 else "muestran"
        extra.append(FFO_SKIPPED.format(verb=verb, years=year_ranges(skipped)))
    currency = analysis["currency"]
    title = ("Beneficio sin tasaciones ni ventas de inmovilizado (incluye la promoción)" if mixed
             else "Del beneficio al FFO")
    return paged("ffo", f"{title} (millones de {currency}; por acción en {currency})", ["Término", *years],
                 rows, extra, ends=ends, first_year=first_stored_year(analysis),
                 row_extra=[*([] for _ in rows[1:]), closing])  # once, under the part with the last row


# ---- the sum of the parts -------------------------------------------------------------------

PARTS_NOTICE = ("Es una cuenta con cifras publicadas y precios del día del cierre. No dice lo que vale "
                "la acción ni lo que debería valer.")
HOLDING_DISCOUNT = "El descuento de una sociedad de cartera puede durar siempre."  # beside a discount only
PART_METHODS = {"market": "Precio de cierre", "appraised": "Tasación independiente",
                "stated": "Valor declarado por la empresa", "several": "Varias"}
METHOD_WORDS = {"market": "con precio de mercado", "appraised": "con tasación",
                "stated": "con valor declarado por la empresa"}
NO_DECIMALS = ("JPY", "KRW")  # currencies whose prices have none
PART_LINES = {"associates": "participaciones por puesta en equivalencia",
              "financial": "otros activos financieros", "property": "inversiones inmobiliarias"}
UNNAMED_LINES = ("Las cuentas leídas no dan las líneas de activos financieros ni de inversiones "
                 "inmobiliarias: lo que quede de ellas dentro del resto no se puede nombrar.")
ASSOCIATES_UNREAD = ("No se ha leído cuánto suman las participaciones por puesta en equivalencia: no se sabe "
                     "cuánto queda de ellas dentro del resto.")
ASSOCIATES_LINE = ("Las partes asociadas se restan del precio; su resultado puede seguir en el resultado de "
                   "explotación del resto, si las cuentas lo incluyen en él.")
NO_TREASURY = ("No se han anotado las acciones propias: la capitalización las cuenta como las demás. Si las "
               "hay, sería menor.")
# What would be read as Markdown, as a column of the table, as a mark or a citation of the note, or as the
# place of the years in a footnote
_NOT_IN_A_NAME = str.maketrans("[]<>⟦⟧{}|", "()‹›()()/")


def _typed_name(text: str) -> str:
    """A name a person typed, as it stands in a cell, in a footnote or in a line under the table: one line,
    with nothing in it that would be read as anything but the letters of a name."""
    shown = "".join(c for c in " ".join(text.split()) if unicodedata.category(c) not in ("Cc", "Cf"))
    return cell_text(re.sub(r"([\\*_`~])", r"\\\1", shown.translate(_NOT_IN_A_NAME)))


def _listed(names: Sequence[str]) -> str:
    """«A», «A y B», «A, B y C»."""
    shown = [_typed_name(name) for name in names]
    return shown[0] if len(shown) == 1 else f"{', '.join(shown[:-1])} y {shown[-1]}"


NAMES_SHOWN = 3


def _some(names: Sequence[str]) -> str:
    """``_listed``, and from the fourth name on how many more: a closing line is no inventory."""
    if len(names) <= NAMES_SHOWN:
        return _listed(names)
    first = ", ".join(_typed_name(name) for name in names[:NAMES_SHOWN])
    return f"{first} y {len(names) - NAMES_SHOWN} más"


def _share_said(value: Decimal, places: int) -> str:
    """«el 93 %»; one that would round to all of it, or to none, says which side of that it is."""
    shown = spanish(value, places)
    if value < 100 and shown == "100,0":
        return "más del 99,9 %"
    return "menos del 0,1 %" if shown.startswith("<") else f"el {shown} %"


def _places(value: Decimal) -> int:
    """No decimals, unless a percentage is near to none or to all of it without being so."""
    return 1 if 0 < value < 1 or 99 < value < 100 else 0


def _methods_line(by_method: Mapping[str, str]) -> str:
    """The share of the value that rests on each method; one that nothing rests on is not named. Whole
    percentages that would not add up to 100 take one decimal."""
    given = [(Decimal(by_method[method]) * 100, how) for method, how in METHOD_WORDS.items()
             if Decimal(by_method[method])]
    places = max(_places(value) for value, _ in given)
    if not places and sum(Decimal(spanish(value, 0)) for value, _ in given) != 100:
        places = 1
    said = [f"{_share_said(value, places)}{' se valora' if not i else ''} {how}"
            for i, (value, how) in enumerate(given)]
    joined = " y ".join(said[:2]) + "".join(f"; {more}" for more in said[2:])
    return f"De las partes, {joined}."


def _closing_price(price: str | None, currency: str) -> str:
    """The method of a value at market, with the price of the share and every decimal it was recorded with."""
    if not price:
        return "Valor a precio de cierre"
    value = Decimal(price).normalize()
    places = max(0 if currency in NO_DECIMALS else 2, -value.as_tuple().exponent)
    return f"{PART_METHODS['market']}, {spanish(value, places)} {'€' if currency == 'EUR' else currency}"


def _parts_zero_note(lines: list[str], theirs: Collection[str] = ()) -> str:
    """The footnote of a zero in the table of the parts, for a reader with no experience: which lines the
    accounts do not tag, and which way the net debt would move if they held something. ``theirs``: the lines
    a subsidiary does not tag, where that way is the other one."""
    named = _listed(list(dict.fromkeys(f"«{name_es(line)}»" for line in lines)))
    cash = {*ev_cash_lines(), "marketable_noncurrent"}
    owed = {*DEBT_LINES, "minorities_bs", "temporary_equity"}
    said = f"las cuentas no etiquetan {named}: aquí cuenta{'n' if len(lines) > 1 else ''} como 0"
    if set(lines) & set(theirs) & (cash | owed):
        return f"{said}, y la deuda neta podría ser distinta"
    if all(line in cash for line in lines):
        return f"{said}, y la deuda neta podría ser menor"
    if all(line in owed for line in lines):
        return f"{said}, y la deuda neta podría ser mayor"
    if all(line in cash | owed for line in lines):
        return f"{said}, y la deuda neta podría ser distinta"
    return said


def parts_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """``sum_of_parts``, for a company with a valued part in its latest year; nothing for any other."""
    block = analysis.get("parts")
    if not block:
        return {}
    notes = Notes(first_stored_year(analysis))
    currency, outside = block["currency"], block["outside"]

    def printable(cell: dict[str, Any]) -> dict[str, Any]:
        """The cell, with the name of a subsidiary inside its reason fit to be printed."""
        reason = cell.get("reason")
        for name in outside if reason else ():
            reason = reason.replace(f"||{name}", f"||{_typed_name(name)}")
        return {**cell, "reason": reason}

    def money(cell: dict[str, Any], kind: str = "millions") -> str:
        theirs = {note.removeprefix(ZERO_OF_SUBSIDIARY) for note in cell.get("notes", ())
                  if note.startswith(ZERO_OF_SUBSIDIARY)}
        return figure(printable(cell), kind, notes, zero_note=partial(_parts_zero_note, theirs=theirs))

    def bold(cell: dict[str, Any]) -> str:
        return f"**{money(cell)}**"

    cells = block["rows"]
    rows = []
    for part in block["parts"]:
        name = _typed_name(part["name"])
        if part["share"]:
            name += f" ({spanish(Decimal(part['share']) * 100, 2)} %)"
        how = (_closing_price(part["price"], part["price_currency"])  # a sum of parts has no price
               if part["method"] == "market" else PART_METHODS[part["method"]])
        rows.append([name, how, money(part["book"]), money(part["value"])])
    own = _closing_price(block["own_price"], block["own_currency"])
    debt = "Más deuda neta y minoritarios" + (f" fuera de {_listed(outside)}" if outside else "")
    rows += [["**Partes con un valor de fuera**", "", bold(cells["parts_book"]), bold(cells["parts_value"])],
             [f"Capitalización de {_typed_name(analysis['company'])}", own, "", money(cells["cap"])],
             [debt, "Balance", "", money(cells["debt_minorities"])],
             ["**Lo que el precio paga por el resto del grupo**", "Resta", bold(cells["book_rest"]),
              bold(cells["paid"])]]
    if block["shows_discount"]:
        premium = Decimal(str(cells["discount"]["value"] or 0)) > 0
        rows += [["Suma de las partes", "", "", money(cells["sum"])],
                 ["Capitalización", "", "", money(cells["cap"])],
                 ["Descuento (−) o prima (+) del precio", "", "",
                  ("+" if premium else "") + money(cells["discount"], "pct")]]
    else:
        read = "Cuentas" if not outside else "Cuentas de los dos" if len(outside) == 1 else "Cuentas de todos"
        rows += [["Resultado de explotación del resto", read, "", money(cells["profit"])],
                 ["Veces ese resultado", "", "", money(cells["times"], "times")]]
    closing = _parts_lines(block, notes)  # before the table: its figures may add footnotes
    day = "-".join(reversed(block["date"].split("-")))
    return {"sum_of_parts": table(
        "sum_of_parts", "La cuenta, parte a parte",  # the section has the question as its title
        [f"{day}, M {currency}", "Cómo se valora", "En libros", "Valor o precio"], rows, notes,
        extra=closing, text_columns=(1,))}


def _rest_profit_lines(block: dict[str, Any], notes: Notes) -> list[str]:
    """What the profit of the rest is and is not; said only where the table prints it (no discount)."""
    said = []
    if len(block["outside"]) == 1:
        said.append("Resultado del resto: las cifras de los dos informes, antes de eliminar las operaciones "
                    "entre ellos.")
    elif block["outside"]:
        said.append("Resultado del resto: las cifras de los informes de la sociedad y de sus filiales, antes "
                    "de eliminar las operaciones entre ellos.")
    if adjusted := block["adjusted"]:
        lead = "Con" if said else "El resultado del resto, con"
        verb = " sería" if said else ", sería"
        said.append(f"{lead} el resultado ajustado de la empresa ({_typed_name(adjusted['name'])}){verb} de "
                    f"{figure(adjusted['value'], 'millions', notes)}.")
    lines = [" ".join(said)] if said else []
    if block["associates_in_rest"]:
        lines.append(ASSOCIATES_LINE)
    return lines


def _leases_line(at_most: Mapping[str, Any]) -> str:
    """The leases no report prints an amount of: the line that holds them, its amount, that they count as
    zero and, where the book value of the rest is known, that the zero does not decide the discount."""
    lines = at_most["lines"]
    amounts = [(spanish(Decimal(x["amount"]) / MILLION, 1), x["of"]) for x in lines]
    if len(lines) == 1:
        amount, of = amounts[0]
        whose = f" de {_typed_name(of)}" if of else ""
        said = (f"Los arrendamientos{whose} no tienen un importe propio en las cuentas y aquí cuentan como "
                f"cero; la línea del balance que los contiene es de {amount}.")
        whole = "esa línea entera"
    else:
        each = "; ".join(f"{_typed_name(of)}, {amount}" for amount, of in amounts)
        said = ("Los arrendamientos de varias filiales no tienen un importe propio en sus cuentas y aquí "
                f"cuentan como cero; las líneas del balance que los contienen son de: {each}.")
        whole = "esas líneas enteras"
    if at_most["decided"]:
        said += f" Aun contando {whole}, no cambiaría que haya o no descuento."
    return said


def _left_line(line: Mapping[str, Any]) -> str | None:
    """A line of the balance sheet that stays in the rest, with what may be inside it in one bracket;
    ``None`` for one that would print as nothing or whose amount nobody read."""
    if line["amount"] is None:
        return None
    amount = spanish(Decimal(line["amount"]) / MILLION, 1)
    if amount.startswith("<"):
        return None
    said = f"{PART_LINES[line['line']]}, {amount}"
    inside = []
    if line.get("taken"):
        said += ", descontado lo valorado que está en esa línea"
        inside.append("otra parte valorada puede estar dentro")
    elif line.get("maybe"):
        said += " en balance"
        inside.append("parte de lo valorado puede estar dentro")
    if line.get("with_associates"):
        whose = "la línea" if inside else "esta línea"
        inside.append(f"{whose} puede incluir las participaciones por puesta en equivalencia")
    if of := line.get("of_subs"):
        those = "los" if line["line"] == "financial" else "las"
        inside.append(f"puede incluir {those} de {_some([_typed_name(name) for name in of])}")
    return f"{said} ({' y '.join(inside)})" if inside else said


def _by_subsidiaries(maybe: Sequence[Mapping[str, Any]]) -> list[tuple[str, bool, list[str]]]:
    """The parts that may be inside the same subsidiaries, under their names: the subsidiaries as said,
    whether there are several (a line does not list them twice) and the parts."""
    found: dict[tuple[str, ...], list[str]] = {}
    for entry in maybe:
        found.setdefault(tuple(entry["of"]), []).append(_typed_name(entry["part"]))
    return [(_some([_typed_name(name) for name in of]), len(of) > 1, names) for of, names in found.items()]


def _parts_lines(block: dict[str, Any], notes: Notes) -> list[str]:
    """The closing lines, written by the engine."""
    lines = [f"{PARTS_NOTICE} {HOLDING_DISCOUNT}" if block["shows_discount"] else PARTS_NOTICE]
    if block["by_method"]:
        lines.append(_methods_line(block["by_method"]))
    if left := [said for said in map(_left_line, block["left"]) if said]:
        lines.append(f"Siguen en libros, dentro del resto: {'; '.join(left)}.")
    if any(line["amount"] is None for line in block["left"]):  # only the associates can be so
        lines.append(ASSOCIATES_UNREAD)
    value, book = (block["rows"][name]["value"] for name in ("parts_value", "parts_book"))
    if value is not None and book is not None:
        gap = (Decimal(str(value)) - Decimal(str(book))) / MILLION
        if spanish(abs(gap), 1) not in ("0,0", "<0,1"):  # equal as printed: nothing to say
            unit = f"M {block['currency']}"
            lines.append("No se descuentan los impuestos de vender: la diferencia entre valor y libros es "
                         f"de {spanish(gap, 1)} {unit}, y al vender podría haber que pagar impuestos sobre "
                         "ella." if gap > 0 else
                         f"El valor de las partes queda {spanish(-gap, 1)} {unit} por debajo de su importe "
                         "en libros.")
    if block["shows_discount"]:
        lines.append("La suma es el valor de las partes, menos la deuda neta y los minoritarios, más el "
                     "resto a su valor en libros.")
    else:
        lines += _rest_profit_lines(block, notes)
    for entry in block.get("own_goodwill", ()):
        amount = spanish(Decimal(entry["amount"]) / MILLION, 1)
        lines.append(f"En {_typed_name(entry['of'])} se supone que su fondo de comercio está entero en el "
                     "que el grupo declara por ella. Si ya lo tenía antes de la compra, su valor en libros y "
                     f"lo que el precio paga por el resto serían mayores, en hasta {amount}.")
    for of, several, names in _by_subsidiaries(block.get("maybe_theirs", ())):
        are = "puede ser" if len(names) == 1 else "pueden ser"
        theirs = "esas filiales no dicen cuánto tienen" if several else f"{of} no dicen cuánto tiene"
        lines.append(f"{_some(names)} {are} de {of} y estar ya en su valor: las cuentas de {theirs} en esa "
                     "línea del balance.")
    for of, several, names in _by_subsidiaries(block.get("crowded", ())):
        are = "puede ser" if len(names) == 1 else "pueden ser"
        have, theirs = ("esas filiales tienen", "ellas") if several else (f"{of} tiene", of)
        lines.append(f"{_some(names)} {are} de {of} y estar ya en su valor: con lo que {have} en esa línea "
                     f"del balance no cabe en la del grupo. Si lo de {theirs} es con otra empresa del grupo, "
                     "como un préstamo a la matriz, no se cuenta dos veces.")
    if block["unnamed"]:
        lines.append(UNNAMED_LINES)
    if block["other_class_share"]:
        share = Decimal(block["other_class_share"]) * 100
        said = _share_said(share, _places(share))
        lines.append(f"{said[0].upper()}{said[1:]} del valor de las partes descansa en el precio de otra "
                     "clase de acción.")
    elif block["other_class_parts"]:
        lines.append(f"El valor de {_some(block['other_class_parts'])} descansa en el precio de otra clase "
                     "de acción.")
    if block["own_other_class"]:
        lines.append("La capitalización de la sociedad usa el precio de otra clase de acción.")
    if block.get("no_treasury"):
        lines.append(NO_TREASURY)
    if block.get("unchecked"):
        lines.append(f"En {_some(block['unchecked'])} no hay un número de acciones cotejado con "
                     "otros nombres de la página: queda sin comprobar que las cifras copiadas sean suyas y "
                     "no de otra sociedad.")
    if block["equity_from_total"]:
        lines.append("El patrimonio es el total: la empresa no etiqueta minoritarios (criterio).")
    if block["at_most"]:
        lines.append(_leases_line(block["at_most"]))
    if block.get("lender") == "unknown":
        lines.append("No se sabe si el grupo consolida un negocio de préstamo de importancia.")
    return lines


# ---- tables that fit one page ----------------------------------------------------------------

Row = Callable[[Notes], list[str]]  # a row of a table, given the footnotes of the part it lands in
# A table is cut when its block takes more lines than this. A landscape A4 page holds 43 lines of the
# size the PDF prints tables at (measured: 37 rows with 3 notes, 31 rows with 10), so 40 leaves a
# margin for a note that wraps.
BLOCK_BUDGET = 40
# The market table is printed on a portrait page under its heading, and holds more rows than the other
# tables. Measured on 2026-12-08 by rendering a table of the market table's rows (with 0, 8 and 16
# notes of 108 characters) after a heading and a paragraph, and running ``check-pdf``: heading and table
# stay together on a page up to 57 lines with no note, 59 with 8 and 62 with 16 as ``block_lines``
# counts them; one line more and the heading is left alone at the foot of the page. 56 keeps six
# lines for a row or a note that wraps more than counted.
MARKET_BUDGET = 56
BLOCK_OVERHEAD = 2  # the caption, and the gap before the notes
NOTE_CHARS = 110  # characters of a note per printed line
# The lines after which an accounting statement may be cut: the balance into assets and the rest, the
# cash flow into operating, investing and financing, the income statement at EBIT and at the profit.
SECTION_ENDS: dict[str, tuple[str, ...]] = {
    "accounts_is": ("ebit", "net_profit_attrib"), "accounts_bs": ("total_assets",),
    "accounts_cf": ("sbc", "cfi", "cff")}


def table_base(name: str) -> str:
    """``accounts_bs_2`` is the second part of ``accounts_bs``: the name the order is kept by."""
    return re.sub(r"_\d+$", "", name)


def text_lines(text: str) -> int:
    return max(1, -(-len(text) // NOTE_CHARS))


def row_lines(row: str, wrap: int | None) -> int:
    """The lines a table row takes: one, or with ``wrap`` (the characters of a cell per printed line)
    as many as its longest cell needs. Only a table that holds free text asks for it."""
    if wrap is None:
        return 1
    cells = re.split(r"(?<!\\)\|", row)[1:-1]
    return max([1, *(-(-len(cell.strip()) // wrap) for cell in cells)])


def block_lines(block: str, wrap: int | None = None) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row (more if its
    text wraps, see ``row_lines``), and each note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(row_lines(line, wrap) if line.startswith("| ")
                                else text_lines(line) if line.startswith("- ") else 0
                                for line in block.splitlines())


def paged(name: str, caption: str, header: Sequence[str], rows: Sequence[Row],
          extra: Sequence[str] = (), ends: Collection[int] = (),
          text_columns: Collection[int] = (), wrap: int | None = None,
          row_extra: Sequence[Sequence[str]] = (), budget: int = BLOCK_BUDGET,
          first_year: int | None = None,
          prepare: Callable[[Notes, Sequence[int]], None] | None = None) -> dict[str, str]:
    """The table, or its parts when it would not fit one page: each part a complete table with its
    caption (``— parte i de n``), header and its own footnotes, numbered again. ``ends`` are the
    numbers of rows after which a fixed boundary falls: the parts are cut there if they can be, by
    rows if a section alone is too long. ``extra`` closes every part, so each reads alone; if it
    alone fills a page the table is left whole (``check-pdf`` rejects it). ``row_extra`` holds one
    list of closing lines per row (a row without one has none): a part is closed by ``extra`` and
    then by the lines of the rows it holds, in row order, and ``fits`` counts exactly that. A row
    whose own lines do not fit a page sits alone in its part (``check-pdf`` rejects it). Parts are
    named ``<name>_1``, ``<name>_2``... ``budget`` is the lines a part may take: a table printed on
    other pages than the landscape ones gives its own. ``prepare`` is called with the footnotes of a
    part and the indexes of its rows before the rows are drawn: a row whose footnotes have to be
    numbered ahead of the others takes them there."""

    if len(row_extra) > len(rows):
        raise ValueError(f"row_extra has lines for {len(row_extra)} rows and the table has {len(rows)}")
    own = [list(lines) for lines in row_extra] + [[] for _ in range(len(rows) - len(row_extra))]

    def render(part: Sequence[int], label: str, text: str) -> str:  # a part is the indexes of its rows
        notes = Notes(first_year)
        if prepare:
            prepare(notes, part)
        cells = [rows[i](notes) for i in part]
        closing = [*extra, *(line for i in part for line in own[i])]
        return table(label, text, header, cells, notes, closing, text_columns)

    def fits(part: Sequence[int]) -> bool:  # everything the part prints, as the part prints it
        return block_lines(render(part, name, caption), wrap) <= budget

    everything = range(len(rows))
    if not fits(()):  # the common lines alone fill a page
        return {name: render(everything, name, caption)}
    units, start = [], 0
    for stop in sorted({*ends, len(rows)}):
        if stop > start:
            units.append(list(range(start, stop)))
            start = stop
    parts: list[list[int]] = []
    current: list[int] = []
    for unit in units:
        if fits([*current, *unit]):
            current += unit
            continue
        if current:
            parts.append(current)
            current = []
        if fits(unit):
            current = list(unit)
            continue
        for row in unit:  # a section too long on its own is cut by rows
            if current and not fits([*current, row]):
                parts.append(current)
                current = []
            current.append(row)
    if current:
        parts.append(current)
    if len(parts) <= 1:
        return {name: render(everything, name, caption)}
    return {f"{name}_{i}": render(part, f"{name}_{i}", f"{caption} — parte {i} de {len(parts)}")
            for i, part in enumerate(parts, start=1)}


# ---- the accounts and the metrics, line by years ---------------------------------------------

STATEMENTS = (("accounts_is", "is", "Cuenta de resultados"), ("accounts_bs", "bs", "Balance"),
              ("accounts_cf", "cf", "Flujo de caja"))
SPLIT_WARNING_ES = "Cifras por acción: {why}"
SPLIT_WARNING = ("Per-share lines: split check {check} (the cover-page share count cannot rule out "
                 "a split after the last annual report)")  # the line `valor accounts --table` prints


def in_spanish(accounts: dict[str, Any]) -> dict[str, Any]:
    """The accounts as the report prints them: the Spanish label of each line, and without the
    ``reasons.UNPRINTED_LINES`` (``report-tables`` calls it, so its tables, references and restatements
    never see them; the tables themselves print whatever a line holds)."""
    lines = [line for line in accounts["lines"] if line["line_item"] not in reasons.UNPRINTED_LINES]
    return {**accounts, "lines": [{**line, "label": label_es(line["line_item"], line["label"])}
                                  for line in lines]}


TAGGED_DEBT_NOTE = ("No se muestran las líneas de deuda de las cuentas: en una {kind} pueden recoger solo "
                    "una parte. La deuda financiera total {totals}")


def without_tagged_debt(accounts: dict[str, Any], kind: Kind,
                        printed: Mapping[str, Mapping[str, Mapping[str, Any]]]) -> dict[str, Any]:
    """The accounts of a property owner or a mixed company without the tagged lines of its debt, and with
    the note that the balance sheet carries in their place: the recorded total of each year
    (``detail.printed_measures``). A general company's come back as they are."""
    if not kind_spec(kind.kind).debt_lines_hidden:
        return accounts
    copied, lacking = [], []
    for year in sorted(accounts["fiscal_years"], key=int, reverse=True):
        if (entry := printed.get(str(year), {}).get(TOTAL_DEBT)) is None:
            lacking.append(int(year))
        else:
            value = signed(entry)
            copied.append(f"{spanish(value / MILLION, 1)} "
                          f"{mark_of(value, Status.PDF_CHECKED_PARTIAL, (Flag.JUDGEMENT,))} ({year})")
    if copied:
        totals = f"se copia del informe: {', '.join(copied)}"
        if lacking:
            totals += f"; sin copiar: {year_ranges(sorted(lacking))}"
    else:
        totals = f"se copia del informe y no está copiada: {year_ranges(sorted(lacking))}"
    return {**accounts, "lines": [line for line in accounts["lines"] if line["line_item"] not in TAGGED_DEBT],
            "tagged_debt_note": TAGGED_DEBT_NOTE.format(
                kind="aseguradora" if kind_spec(kind.kind).insurance else "inmobiliaria", totals=totals)}


# what a bank calls the lines of the chart that are named after an ordinary business
# «Margen bruto» alone is the name of the ratio, which a bank is not shown
BANK_LINE_NAMES = {"gross_profit": "Margen bruto (ingresos netos totales)",
                   "interest_expense_debt": "Gasto por intereses (depósitos y demás)"}


def bank_accounts(accounts: dict[str, Any], analysis: Mapping[str, Any]) -> dict[str, Any]:
    """The accounts of a bank: its own names, and the interest margin at the head of its income statement
    (the figure of its block). Those of another kind come back as they are."""
    block = analysis.get(BANK_BLOCK)
    if not block:
        return accounts
    margin = {"line_item": "net_interest_income", "label": "Margen de intereses", "statement": "is",
              "unit": "currency", "values": block["accounts"]["net_interest_income"]}
    named = [{**line, "label": BANK_LINE_NAMES.get(line["line_item"], line["label"])}
             for line in accounts["lines"] if line["line_item"] != margin["line_item"]]
    return {**accounts, "lines": [margin, *named]}


def without_tagged_identity(identity: dict[str, Any], kind: Kind) -> dict[str, Any]:
    """The Ficha of those companies without what it says of the debt lines: their concepts by year and the
    other measures of them, which carry figures."""
    ruled = kind_spec(kind.kind).rule_out
    if ruled is not None and ruled.evs and "ev_cash" in identity:  # no EV, so no cash is taken from it
        identity = {key: value for key, value in identity.items() if key != "ev_cash"}
    if not kind_spec(kind.kind).debt_lines_hidden:
        return identity
    return {**identity, **{key: {line: v for line, v in identity[key].items() if line not in TAGGED_DEBT}
                           for key in ("concept_changes", "also_reported") if key in identity}}


def _omitted_name(item: str, cells: Sequence[dict[str, Any] | None]) -> str:
    """The line named in the note of omitted lines; when the engine gave a reason other than a plain
    absence (an ambiguous concept, say) the reason goes with it, so the gap is not silent."""
    found: dict[str, set[int]] = {}  # the sentence with ``{years}``, and the years of its reasons (C2)
    for c in cells:
        if c and c.get("reason") and c["reason"] not in PLAIN_ABSENCE:
            template, years = reasons.cell_text(c["reason"])
            found.setdefault(clean(template), set()).update(years)
    sentences = [text.replace("{years}", year_ranges(sorted(years))) if "{years}" in text else text
                 for text, years in found.items()]
    return f"{item} ({'; '.join(sentences)})" if sentences else item


def _units(accounts: dict[str, Any], lines: Iterable[dict[str, Any]]) -> str:
    unit = f"millones de {accounts['currency']}, salvo por acción"
    if any(line["unit"] == "shares" for line in lines):  # the shares are counted in millions too
        unit += "; acciones en millones"
    return unit


def _line_row(label: str, cells: Sequence[dict[str, Any] | None], kind: str, bridge: bool = False) -> Row:
    return lambda notes: [label, *(figure(c, kind, notes, bridge=bridge) for c in cells)]


def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    out = {}
    for name, statement, title in STATEMENTS:
        rows, ends, omitted = [], [], []
        shown = [line for line in accounts["lines"] if line["statement"] == statement]
        for line in shown:
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["label"], cells))
                continue
            rows.append(_line_row(line["label"], cells, UNIT_KIND[line["unit"]]))
            if line.get("line_item") in SECTION_ENDS[name]:
                ends.append(len(rows))
        extra = [NO_FIGURE_LINE.format(rows="; ".join(omitted))] if omitted else []
        if any("net_change_includes_fx" in ((c or {}).get("detail") or {})  # only a net change has it
               for line in shown for c in line["values"].values()):
            extra.append(AFTER_FX_NOTE)  # only where a PDF year had to be put on that form
        if statement == "is":  # the balance and the cash flow do not measure revenue
            check = accounts.get("share_count_check", "ok")
            if check != "ok":  # the ✓ of a per-share line would overstate it
                extra.append(SPLIT_WARNING_ES.format(
                    why=clean(reasons.cell_sentence(f"share_count_check:{check}"))))
            extra += basis_extra((int(y) for y in years), accounts)
        else:
            extra += perimeter_extra((int(y) for y in years), accounts)
        if statement == "is" and accounts.get("no_sales_note"):
            extra.append(accounts["no_sales_note"])
        if statement == "bs" and accounts.get("tagged_debt_note"):
            extra.append(accounts["tagged_debt_note"])
        out |= paged(name, f"{title} ({_units(accounts, shown)})", ["Línea", *years], rows, extra,
                     ends)
    return out


def _restated_row(line: dict[str, Any], year: str, cell: dict[str, Any]) -> Row:
    def row(notes: Notes) -> list[str]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        detail = cell.get("detail") or {}
        original = detail.get("original_value")
        as_printed = detail.get("original_as_printed")
        if original is None and detail.get("original_basis_unknown") and as_printed is not None:
            # the engine could not tell the per-share basis: the figure as the old report printed it
            value = Decimal(str(as_printed))
            original_text = (f"{spanish(value / scale, places)} "
                             f"{mark_of(value, Status.OFFICIAL, (BASIS_UNKNOWN,))} "
                             f"[{notes.reason('original_basis_unknown')}]")
        elif original is None:
            original_text = f"{NO_VALUE} [{notes.reason('original_value_not_recorded')}]"
        else:
            value = Decimal(str(original))
            original_text = f"{spanish(value / scale, places)} {mark_of(value, Status.OFFICIAL, ())}"
        return [
            line["label"], year, original_text, figure(cell, kind, notes),
            clean(detail["original_document"]) if detail.get("original_document")
            else f"{NO_VALUE} [{notes.reason('original_document_not_recorded')}]",
            clean(detail["restated_in"]) if detail.get("restated_in")
            else f"{NO_VALUE} [{notes.reason('restated_in_not_recorded')}]"]
    return row


def restatements_tables(accounts: dict[str, Any]) -> dict[str, str]:
    """One row per restated figure, with the original value and the two reports; nothing if no
    figure was restated. What the record does not give is ``—`` with a footnote, like anywhere. A
    long list is cut between lines (never inside the years of one line) into parts that fit a page."""
    rows, ends, shown = [], [], []
    for line in accounts["lines"]:
        before = len(rows)
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            shown.append(line)
            rows.append(_restated_row(line, year, cell))
        if len(rows) > before:
            ends.append(len(rows))
    if not rows:
        return {}
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return paged("restatements", f"Cifras reexpresadas ({_units(accounts, shown)})",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, extra, ends, text_columns=(4, 5))


# ---- the overrides in use, for the sheet of the note ------------------------------------------

# What the engine says in English about an override that did nothing or was undone (``overrides.py``,
# ``cli.py``): by its opening, in the Spanish of the report.
OVERRIDE_WHY_ES = (
    ("undone: its figures revert", "deshecho: sus cifras vuelven al valor mapeado, o quedan sin cifra "
                                   "si ningún concepto mapeado se informa"),
    ("undone, but the stored figures keep", "deshecho, pero las cifras guardadas conservan el valor que "
                                            "dio: hay que volver a descargar las cuentas antes de imprimir "
                                            "el informe"),
    ("undone, but the stored PDF figures keep", "deshecho, pero las cifras de PDF guardadas conservan la "
                                                "línea que dio: hay que volver a comprobarlas antes de "
                                                "imprimir el informe"),
    ("no figure uses it", "ninguna cifra lo usa: el concepto no figura en el informe para esta línea, "
                          "unidad y rango de años (revisa su ortografía y los años que abarca), o la "
                          "empresa no se ha descargado desde entonces"),
    ("refused: the concept is below", "rechazado: el concepto es menor que la deuda a corto plazo de su "
                                      "fecha, así que no es un total que la contenga"),
    ("no PDF figure uses this label", "ninguna cifra de PDF usa esta etiqueta: revisa su ortografía, el "
                                      "idioma y los años que abarca, o que el informe esté importado"),
)


def override_why(why: str) -> str:
    """The sentence of an override's ``why`` in Spanish; one the engine adds later prints as unknown."""
    return next((text for opening, text in OVERRIDE_WHY_ES if why.startswith(opening)),
                reasons.UNTRANSLATED.format(code=why))


EFFECT_TEXT = {"applied": "aplicado", "no_effect": "sin efecto", "inactive": "inactivo",
               "removed": "retirado"}
# Characters of a justification per printed line of its column, measured on the portrait page (30):
# the table is cut by the lines the text takes, not by the rows, or a long justification overflows.
OVERRIDE_WRAP = 28


def cell_text(text: str) -> str:
    """Free text (a justification the person typed) as one cell: a ``|`` would add a column."""
    return clean(text).replace("|", "\\|")


def _override_row(number: int, item: dict[str, Any], whose: bool = False,
                  property_company: bool = False) -> Row:
    def row(notes: Notes) -> list[str]:
        effect = EFFECT_TEXT.get(item["effect"], cell_text(item["effect"]))
        count = f"{item['figures']} {'cifra' if item['figures'] == 1 else 'cifras'}"
        if item["effect"] == "applied":
            effect = f"{effect} en {count}"
        elif item["effect"] == "removed":  # taken back, but figures not fetched again still carry it
            carry = "lo lleva" if item["figures"] == 1 else "lo llevan"
            effect = f"{effect}: {count} {carry} aún [{notes.ref(override_why(item['why']))}]"
        elif item.get("why"):
            effect = f"{effect} [{notes.ref(override_why(item['why']))}]"
        if property_company and item["line_item"] in TAGGED_DEBT:
            effect = f"{effect}; {UNUSED_OVERRIDE}"
        cells = [str(number), cell_text(item["key"]), cell_text(item["line"]),
                 f"{item['from']} a {item['to']}", "sí" if item["semantic"] else "no", effect,
                 cell_text(item["reason"])]
        if whose:  # the company comes second, after the number
            cells.insert(1, cell_text(item.get("company") or ""))
        return cells
    return row


def overrides_tables(overrides: Sequence[dict[str, Any]],
                     property_company: bool = False) -> dict[str, str]:
    """The mapping overrides in force (a judgement, J), one row each with its key, line, range of
    periods, whether it changes what the figure means, what it did to the stored figures and the
    justification the person gave; and a retired one while the stored figures still carry it (it
    stops mattering at the next ``fetch``). Nothing if there are none. A long list is cut between rows."""
    if not overrides:
        return {}
    extra = ["Las clasificaciones vigentes y, hasta que se vuelvan a descargar las cuentas, las retiradas "
             "cuyas cifras aún las llevan; «semántico» es la que cambia lo que significa la cifra, no solo "
             "su nombre; el veredicto del interrogatorio va en la nota, no aquí"]
    whose = len({item.get("company") for item in overrides}) > 1  # a peer's override: say whose
    heads = ["N.º", "Clave", "Línea", "Periodo", "Semántico", "Efecto", "Justificación"]
    if whose:
        heads.insert(1, "Empresa")
    return paged("overrides", "Clasificación de partidas de las cuentas hecha a mano (J)", heads,
                 [_override_row(number, item, whose, property_company)
                  for number, item in enumerate(overrides, 1)], extra,
                 text_columns=range(1, len(heads)), wrap=OVERRIDE_WRAP)


# said of an override on a tagged line of the debt, in the report of a company that does not read them
UNUSED_OVERRIDE = "no se usa en una inmobiliaria"


# (id in the answer of ``analyse``, label, how it is shown)
REAL_ESTATE = "real_estate"
INSURER_BLOCK = "insurer"
BANK_BLOCK = "bank"
# the rows of the table of a bank, over the series of its block; the prefix keeps their references apart
BANK_COVERAGE_PUBLISHED = "Cobertura, según el banco"
BANK_COVERAGE_OURS = "Cobertura, calculada con las provisiones y los dudosos"
BANK_COVERAGE_BOTH = "Cobertura, según el banco salvo donde se dice"
BANK_ROWS = [(f"bank_{key}", label, kind) for key, label, kind in (
    ("tangible_equity", "Patrimonio tangible", "millions"),
    ("tbv_per_share", "Valor contable tangible por acción", "plain"),
    ("rote", "ROTE, tras el cupón de los AT1", "pct"),
    ("return_on_assets", "Rentabilidad de los activos", "pct_two"),
    ("asset_leverage", "Activos / patrimonio tangible", "times"),
    ("net_interest_on_assets", "Margen de intereses / activos medios", "pct_two"),
    ("efficiency", "Eficiencia, con tasas y fondos de garantía", "pct"),
    ("efficiency_without_charges", "Eficiencia sin tasas ni aportaciones a fondos", "pct"),
    ("cost_of_risk", "Coste del riesgo", "pct_two"),
    ("losses_over_margin", "Pérdidas por crédito / margen antes de pérdidas", "pct"),
    ("bad_loan_ratio", "Morosidad, según el banco", "pct_two"),
    ("coverage", BANK_COVERAGE_PUBLISHED, "pct"),
    ("uncovered_bad_loans", "Dudosos menos todas las provisiones, más adjudicados / patrimonio tangible",
     "pct"),
    ("cet1_ratio", "Ratio CET1", "pct"),
    ("cet1_headroom", "Margen sobre el CET1 exigido", "points"),
    ("cet1_headroom_amount", "Margen sobre el CET1 exigido, en importe", "millions"),
    ("rwa_density", "Activos ponderados por riesgo / activo total (dos perímetros)", "pct"),
    ("lcr", "LCR", "pct"),
    ("loans_to_deposits", "Créditos / depósitos", "pct"),
    ("bond_gap", "Ganancia (+) o pérdida (−) latente en bonos / CET1", "pct"),
    ("tbv_growth_with_dividends", "Valor contable tangible por acción más dividendos", "pct"),
    ("payout", "Pagado en el año / beneficio", "pct"))]
BANK_BY_YEAR = (("bad_loan_base", "Base de la morosidad", BASE_NAMES),
                ("coverage_base", "Base de la cobertura", BASE_NAMES),
                ("cet1_rules", "Reglas del CET1", RULES_NAMES),
                ("lcr_average", "Tipo de LCR", AVERAGE_NAMES))
BANK_ROE = ("El ROE de la tabla «Rentabilidad» es antes del cupón de los AT1 y con los AT1 dentro del "
            "patrimonio.")
BANK_RULED_WHY = (
    "En un banco no se calculan, porque no significan nada: el FCF, su rentabilidad y los devengos "
    "(prestar y captar depósitos son la caja de explotación); el valor de empresa y sus múltiplos, la "
    "deuda neta y sus ratios (los depósitos son materia prima, no financiación, y la caja no sobra); el "
    "EBIT, el EBITDA, los márgenes, la cobertura de intereses, el ROCE y el ROIC (el interés es el coste "
    "de las ventas y no hay capital empleado aparte de la financiación); el ratio corriente y el "
    "circulante (el balance no tiene parte corriente); la caja neta de Lynch; y el capex (la caja es de "
    "los depositantes: lo que limita el crecimiento es el capital, no las fábricas).")
OWNER_RETURNS = ("result_on_property",)
MIXED_RETURNS = ("rent_yield", "development_return")
# the two figures of the block at today's price
PROPERTY_MARKET_ROWS = (("price_nav", "Precio / valor neto de los activos", "times_two"),
                        ("operating_yield", "Rentabilidad operativa sobre VE (tras gastos generales)", "pct"))
METRIC_GROUPS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    "metrics_bank": ("El banco, año a año", BANK_BLOCK, BANK_ROWS),
    "metrics_returns": ("Rentabilidad", "returns", [
        ("roe", "ROE", "pct"), ("roce", "ROCE", "pct"), ("roic", "ROIC", "pct"),
        ("roic_with_leases", "ROIC con arrendamientos", "pct"), ("tax_rate", "Tasa impositiva", "pct"),
        ("gross_margin", "Margen bruto", "pct"), ("ebit_margin", "Margen EBIT", "pct"),
        ("net_margin", "Margen neto", "pct")]),
    "metrics_cash": ("Caja", "cash", [
        ("fcf_normalised", "FCF normalizado", "millions"),
        ("fcf_normalised_before_leases", "FCF normalizado antes de arrendamientos", "millions"),
        ("fcf_normalised_total_capex", "FCF normalizado con todo el capex", "millions"),
        ("fcf_normalised_total_capex_before_leases",
         "FCF normalizado con todo el capex, antes de arrendamientos", "millions"),
        ("capex", "Capex", "millions"), ("maintenance_capex", "Capex de mantenimiento", "millions"),
        ("fcf", "FCF de caja", "millions"),
        ("fcf_before_leases", "FCF de caja antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"),
        ("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions"),
        ("wc_change", "Variación del circulante (entrada de caja +)", "millions"),
        ("fcf_simple_ex_wc", "FCF simple sin la variación del circulante", "millions"),
        ("fcf_minus_sbc", "FCF de caja menos SBC", "millions"),
        ("cash_conversion", "Conversión en caja", "pct"), ("accruals", "Devengos", "millions"),
        ("capex_revenue", "Capex / ventas", "pct"), ("sbc_revenue", "SBC / ventas", "pct")]),
    "metrics_solidity": ("Solidez", "solidity", [
        ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
        ("net_debt", "Deuda financiera neta", "net_millions"), ("leases", "Arrendamientos", "millions"),
        ("net_debt_ebit", "Deuda neta / EBIT", "net_times"),
        ("net_debt_leases_ebit", "(Deuda neta + arrendamientos) / EBIT", "net_times"),
        ("interest_cover", "Cobertura de intereses", "times"),
        ("current_ratio", "Ratio corriente", "times"),
        ("goodwill_equity", "Fondo de comercio / patrimonio", "pct"),
        ("goodwill_assets", "Fondo de comercio / activos", "pct")]),
    "metrics_growth": ("Crecimiento", "growth", [
        ("revenue_yoy", "Ventas, variación anual", "pct"), ("ebit_yoy", "EBIT, variación anual", "pct"),
        ("eps_diluted_yoy", "BPA, variación anual", "pct"),
        ("fcf_normalised_yoy", "FCF normalizado, variación anual", "pct"),
        ("revenue_cagr3", "Ventas, CAGR 3 años", "pct"),
        ("revenue_cagr5", "Ventas, CAGR 5 años", "pct"), ("revenue_cagr10", "Ventas, CAGR 10 años", "pct"),
        ("eps_diluted_cagr3", "BPA diluido, CAGR 3 años", "pct"),
        ("eps_diluted_cagr5", "BPA diluido, CAGR 5 años", "pct"),
        ("eps_diluted_cagr10", "BPA diluido, CAGR 10 años", "pct")]),
    "metrics_per_share": ("Por acción", "per_share", [
        ("eps_diluted", "BPA diluido", "plain"), ("shares_diluted", "Acciones diluidas (M)", "millions"),
        ("shares_change", "Variación de acciones", "pct"), ("dps", "Dividendo por acción", "plain"),
        ("payout", "Payout", "pct"), ("dps_over_eps", "Dividendo / BPA", "pct")]),
    "metrics_real_estate": ("Inmuebles y su deuda", "real_estate", [
        ("property_operating_result",
         "Resultado operativo sin tasaciones, negocios conjuntos ni ventas de inmovilizado", "millions"),
        ("net_debt_operating_result", "Deuda neta / ese resultado operativo", "net_times"),
        ("interest_cover_property", "Cobertura de intereses, con ese resultado", "times"),
        ("debt_cost", "Coste de la deuda, calculado", "pct"),
        ("debt_due_3y_share", "Deuda que vence en tres años, sobre la deuda total", "pct"),
        ("fair_value_share", "Cambios de valor de los inmuebles sobre el beneficio antes de impuestos",
         "pct"),
        ("diluted_shares_growth", "Acciones diluidas, variación anual media", "pct"),
        ("distributions", "Repartido a los accionistas", "millions"),
        ("payout_epra", "Reparto / beneficio EPRA", "pct"),
        ("result_on_property", "Resultado operativo / inmuebles", "pct"),
        ("rent_yield", "Rentabilidad de los inmuebles alquilados", "pct"),
        ("development_return", DEVELOPMENT_LABEL, "pct")]),
}
# The rows of the working capital: they are part of the report only when some year has a figure (few filers
# tag the lines they are read from).
WORKING_CAPITAL_ROWS = ("wc_change", "fcf_simple_ex_wc")
# The tables with a row that is revenue (margins, capex or SBC over sales, sales growth): the others
# measure no revenue, so ASC 606 does not touch them.
REVENUE_TABLES = ("metrics_returns", "metrics_cash", "metrics_growth")
SHARES_WARNING = ("Por acción: {guard}; las cifras por acción de los informes no se mezclan con el "
                  "precio y el PER se rechaza")


CLIENT_FUNDS_NOTE = ("Deuda neta y VE: los fondos de clientes restringidos quedan fuera de la caja; el "
                     "motor no separa la caja ligada al float pero no restringida, así que la caja que "
                     "se resta puede incluirla")
NO_OBLIGATIONS_NOTE = ("Float neto: las obligaciones con clientes no constan: el float neto es «no lo sé»")
FLOAT_VARIANT = ("client_float", "Float neto (fondos de clientes − obligaciones)", "millions")


def with_float(analysis: dict[str, Any], group: str,
               rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The rows of a metrics group, with the net float variant at the end of the solidity ones when the
    company has client funds."""
    return [*rows, FLOAT_VARIANT] if group == "solidity" and has_client_funds(analysis) else rows


def _obligations_missing(analysis: dict[str, Any]) -> bool:
    """The net float has no figure in any year, and in some year it is the obligations that are missing
    (two figures that disagree are not missing)."""
    cells = _float_cells(analysis)
    reasons_ = [str(c.get("reason") or "") for c in cells]
    return all(c.get("value") is None for c in cells) and any(
        r.startswith("missing_input:client_funds_obligations") and "(conflict:" not in r for r in reasons_)


OWN_CASH_HINT = ("No se ha anotado la caja propia, la que no es de los clientes. Si el informe anual la "
                 "separa, con la del último ejercicio la primera página usaría solo esa, y las tablas "
                 "enseñarían las dos bases («toda la caja» y «solo caja propia»)")
OWN_CASH_EXCEEDS_TEXT = "la cifra supera la caja que muestra el balance y se aceptó con la cita del informe"
COMPARE_FUNDS_LINE = ("Con fondos de clientes: {names}; su caja incluye dinero de clientes, y la deuda neta, "
                      "el VE y el ROIC de esta tabla se calculan con toda ella (el ROIC de un solo año da "
                      "saltos con ese dinero)")
# the rows of the solidity table computed with the cash the engine subtracts, and the own-cash twin of
# each one
WHOLE_CASH_KEYS = ("liquid", "net_debt", "net_debt_ebit", "net_debt_leases_ebit")
OWN_CASH_TWINS = (
    ("net_debt", ("net_debt_own_cash", "Deuda financiera neta" + OWN_CASH_ONLY, "net_millions")),
    ("net_debt_ebit", ("net_debt_own_cash_ebit", "Deuda neta / EBIT" + OWN_CASH_ONLY, "net_times")))


def with_basis(analysis: dict[str, Any], group: str,
               rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The rows of a metrics group with the net float variant (``with_float``), and, in the solidity
    group, the basis said in the label (a company with client funds) and the own-cash
    twins right above their rows (only when the analysis holds their series). In the cash group, the rows
    of the working capital are dropped when no year has a figure for either."""
    rows = with_float(analysis, group, rows)
    if group == INSURER_BLOCK:  # the mean of its equity takes the year before too
        years = [int(y) for y in analysis["fiscal_years"]]
        hybrid = without_hybrid(analysis, [str(y) for y in (min(years) - 1, *years)])
        rows = [(key, label + hybrid if key == "insurer_roe" else label, kind) for key, label, kind in rows]
    if group == "cash":
        cash = (analysis.get("series") or {}).get("cash") or {}
        found = (cell for key in WORKING_CAPITAL_ROWS for cell in (cash.get(key) or {}).values())
        if not any(map(has_value, found)):
            return [row for row in rows if row[0] not in WORKING_CAPITAL_ROWS]
    if group != "solidity":
        return rows
    solidity = (analysis.get("series") or {}).get("solidity") or {}
    named = has_client_funds(analysis)
    out: list[tuple[str, str, str]] = []
    for key, label, kind in rows:
        out += [twin for twin_of, twin in OWN_CASH_TWINS if twin_of == key and twin[0] in solidity]
        out.append((key, label + WHOLE_CASH if named and key in WHOLE_CASH_KEYS else label, kind))
    return out


def _own_cash_line(analysis: dict[str, Any]) -> list[str]:
    """Where the own cash comes from: the year, the page, the record and that it is a judgement."""
    own = (analysis.get("market") or {}).get("own_cash")
    if not own:
        return []
    entry = own["entry"]
    text = (f"Caja propia: {_million_text(entry['amount'], analysis['currency'])}, cifra del ejercicio "
            f"{own['fiscal_year']} del informe anual (PDF, p. {entry['pdf_page']}; leída por el "
            "analista, juicio J)")
    return [f"{text}; {OWN_CASH_EXCEEDS_TEXT}" if entry.get("exceeds_liquid") else text]


def client_funds_notes(analysis: dict[str, Any]) -> list[str]:
    """The caveat on client funds and after it the second basis: its source when an own cash is recorded
    for the latest year, what to do when none is recorded for any year. An own cash is enough for the
    caveat: its record needs client funds, on whichever line they were read."""
    if (analysis.get("market") or {}).get("own_cash"):
        return [CLIENT_FUNDS_NOTE, *_own_cash_line(analysis)]
    if ((analysis.get("series") or {}).get("solidity") or {}).get("net_debt_own_cash"):
        return [CLIENT_FUNDS_NOTE]
    return [CLIENT_FUNDS_NOTE, OWN_CASH_HINT] if has_client_funds(analysis) else []


def _own_key(key: str) -> str:
    """The key of the own-cash twin of a yield: ``fcf_yield_adjusted_last5`` ->
    ``fcf_yield_adjusted_own_cash_last5``."""
    head, window = key.rsplit("_", 1)
    return f"{head}_own_cash_{window}"


def own_cash_rows(own: dict[str, Any]) -> list[tuple[str, str, str, str, dict[str, Any] | None]]:
    """The figures of the second basis a note can quote, as the rows ``references.py`` builds ``market.*``
    from: ``(key, label, kind, unit, cell)``. They are written here, not in ``references.py``, because
    this module is one of the readers of the chart (``test_chart_closure``) and may name the cash line."""
    return [("own_cash", "Caja propia", "millions", "currency", own["cash"]),
            *[(f"ev_{k}_own_cash", f"VE {k}{OWN_CASH_ONLY}", "millions", "currency", c)
              for k, c in own["ev"].items()],
            *[(f"{k}_own_cash", f"{k}{OWN_CASH_ONLY}", "times", "", c)
              for k, c in own["ratios"].items()],
            *[(k, k, "pct", "", c) for k, c in note_yields(own["yields"]).items()]]


def _latest_label(label: str, key: str, funds: bool, keys: Sequence[str]) -> str:
    return label + WHOLE_CASH if funds and key in keys else label


# Rows that appear only when the figure they back up has no value in some year shown: the detail
# table does not carry two almost equal measures. (table, (twin key, (key, label, kind)))
BACKUP_ROWS = {
    "metrics_solidity": (("interest_cover", ("interest_cover_paid",
                                             "Cobertura de intereses (sobre intereses pagados)", "times")),),
}
BACKUP_NOTES = {"interest_cover_paid": INTEREST_PAID_BASE}


def with_backup(analysis: dict[str, Any], name: str, group: str, years: Sequence[str],
                rows: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    """The rows of a metrics table plus the backup rows whose twin lacks a value in a year shown.
    A series the analysis does not hold adds nothing. The notes of the rows (``BACKUP_NOTES``) are
    added by the caller once the short-history rule has kept the row."""
    series = (analysis.get("series") or {}).get(group) or {}
    out = list(rows)
    for twin, row in BACKUP_ROWS.get(name, ()):
        if row[0] in series and any(not has_value(series[twin].get(y)) for y in years):
            out.insert(next(i for i, r in enumerate(out) if r[0] == twin) + 1, row)
    return out


SHORT_HISTORY_LINE = "Sin datos por historia corta ({years}): {rows}"


def short_history(cells: Iterable[dict[str, Any] | None]) -> bool:
    """Every cell of a row is empty because the stored history is shorter than the figure asks for.
    A cell that is not there says nothing about why, so it never counts, and neither does
    ``needs_N_meaningful_*``: those years exist, too few of them mean anything, and the row says so."""
    found = list(cells)
    return bool(found) and all(
        c is not None and c.get("value") is None
        and str(c.get("reason") or "").startswith(INSUFFICIENT_HISTORY)
        and "_meaningful_" not in str(c.get("reason")) for c in found)


def history_years_text(analysis: dict[str, Any]) -> str:
    n = (analysis.get("history") or {}).get("years_with_data") or len(analysis["fiscal_years"])
    return f"{n} ejercicio guardado" if n == 1 else f"{n} ejercicios guardados"


Entry = tuple[str, list[dict[str, Any] | None], str]  # the label of a row, its cells, its kind


def _without_short_rows(entries: list[Entry], analysis: dict[str, Any]) -> tuple[list[Entry], list[str]]:
    """The rows of a metrics table without the ones that are empty for short history, and the closing
    line that names them (joined by «; »: a label may carry commas)."""
    kept = [e for e in entries if not short_history(e[1])]
    if len(kept) == len(entries):
        return entries, []
    dropped = [label for label, cells, _ in entries if short_history(cells)]
    return kept, [SHORT_HISTORY_LINE.format(years=history_years_text(analysis), rows="; ".join(dropped))]


NO_FIGURE_LINE = "Sin dato en ningún año: {rows}"
NO_FIGURE_WHY_LINE = "Sin dato en ningún año ({why}): {rows}"  # the reason first: labels carry «;» and «()»


def _why_no_figure(cells: Sequence[dict[str, Any] | None], years: Sequence[str],
                   first_year: int | None) -> str:
    """Every reason of a row with no figure, the plain absences too: the row is gone, so nothing else says
    it. With more than one, each says the years of its cells, when the row's cells are years."""
    found: dict[str, tuple[set[int], set[int]]] = {}  # sentence -> years of its reasons, years of its cells
    for position, c in enumerate(cells):
        if c and c.get("reason"):
            template, named = reasons.cell_text(c["reason"], first_year=first_year)
            own, held = found.setdefault(clean(template), (set(), set()))
            own.update(named)
            held.update([int(years[position])] if years else [])
    sentences = []
    for template, (own, held) in found.items():
        if "{years}" in template:
            sentences.append(template.replace("{years}", year_ranges(sorted(own))))
        elif len(found) > 1 and held:
            sentences.append(f"en {year_ranges(sorted(held))}, {template}")
        else:
            sentences.append(template)
    return "; ".join(sentences)


def _without_empty_rows(entries: list[Entry], years: Sequence[str],
                        first_year: int | None) -> tuple[list[Entry], list[str]]:
    """The rows with a figure in some year, and the closing lines that name the others, one for each reason:
    a row of dashes says no more than that."""
    kept, omitted = [], {}
    for entry in entries:
        label, cells, _ = entry
        if any(c and c.get("value") is not None for c in cells):
            kept.append(entry)
        else:
            omitted.setdefault(_why_no_figure(cells, years, first_year), []).append(label)
    return kept, [(NO_FIGURE_WHY_LINE if why else NO_FIGURE_LINE).format(why=why, rows="; ".join(labels))
                  for why, labels in omitted.items()]


BY_RULE_LINE = "No se muestran, por regla, en una empresa inmobiliaria: {rows}"
BANK_BY_RULE = ("en una empresa inmobiliaria:", "en un banco:")  # what ``by_rule`` says, and of a bank


def ruled_row(cells: Iterable[dict[str, Any] | None]) -> bool:
    """The kind of the company refuses the row in every year or figure it has (``real_estate.rule_out``): it
    is not printed as a row of dashes, and a line below the table names it."""
    found = list(cells)
    return bool(found) and all(c is not None and c.get("reason") in RULE_REASONS for c in found)


def by_rule(labels: Sequence[str]) -> list[str]:
    return [BY_RULE_LINE.format(rows="; ".join(labels))] if labels else []


CONTRAST_NAMES = {"cash_vs_normalised": ("el FCF de caja", "el FCF normalizado"),
                  "simple_vs_total_capex": ("el FCF simple", "el FCF normalizado con todo el capex")}
CONTRAST_LINE = "En {years} {cash_name} suma {cash} y {normalised_name} {normalised}{ratio}."


def contrast_line(analysis: dict[str, Any]) -> list[str]:
    """Under the cash table, always: the sums of the two figures of the contrast over the window it says to
    show, and their ratio when it means something. Nothing when the analysis has no contrast."""
    block = analysis.get("fcf_contrast")
    if not block:
        return []
    window, currency = block[block["shown"]], analysis.get("currency")
    cash_name, normalised_name = CONTRAST_NAMES[block["pair"]]
    ratio = (window.get("ratio") or {}).get("value")
    percent = f" ({spanish(Decimal(str(ratio)) / PERCENT, 0)} %)" if ratio is not None else ""
    return [CONTRAST_LINE.format(
        years=year_ranges(window["years"]), cash_name=cash_name, normalised_name=normalised_name,
        cash=_million_text(window["cash"]["value"], currency),
        normalised=_million_text(window["normalised"]["value"], currency), ratio=percent)]


def _coverage_labelled(rows: list[tuple[str, str, str]],
                       cells: Mapping[str, Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    """The rows of the table of a bank, the one of the coverage saying whose its figures are."""
    computed = ["bank_coverage_computed" in c.get("notes", ()) for c in cells.values()
                if c.get("value") is not None]
    if not any(computed):
        return rows
    label = BANK_COVERAGE_OURS if all(computed) else BANK_COVERAGE_BOTH
    return [(key, label if key == "bank_coverage" else said, kind) for key, said, kind in rows]


def metric_groups(analysis: Mapping[str, Any]
                  ) -> Iterator[tuple[str, str, str, list[tuple[str, str, str]], Mapping[str, Any]]]:
    """``(name, title, group, rows, series)`` of the metric tables this company has. The table of the
    ``real_estate`` block is a property company's only, with the returns of its kind."""
    for name, (title, group, rows) in METRIC_GROUPS.items():
        if group == INSURER_BLOCK:
            if block := analysis.get(INSURER_BLOCK):
                yield name, title, group, rows, block["series"]
        elif group == BANK_BLOCK:
            if block := analysis.get(BANK_BLOCK):
                series = {f"bank_{key}": cells for key, cells in block["series"].items()}
                yield name, title, group, _coverage_labelled(rows, series["bank_coverage"]), series
        elif group != REAL_ESTATE:
            yield name, title, group, rows, (analysis.get("series") or {}).get(group, {})
        elif block := analysis.get(REAL_ESTATE):
            not_its = OWNER_RETURNS if block["mixed"] else MIXED_RETURNS
            series = block["series"]
            yield name, title, group, [
                (key, shares_growth_label(series.get(key, {}).values()) if label.startswith(SHARES_GROWTH)
                 else label, kind) for key, label, kind in rows if key not in not_its], series


def _bank_under_table(analysis: Mapping[str, Any], years: Sequence[str]) -> list[str]:
    """What the figures of the table of a bank are measured on, year by year only when it changes, and what
    the ROE of the table of returns is beside the ROTE."""
    lines = []
    for key, label, names in BANK_BY_YEAR:
        by_year = analysis[BANK_BLOCK]["by_year"][key]
        said = [(y, names[value]) for y in years if (value := by_year.get(y)) in names]
        if found := list(dict.fromkeys(name for _, name in said)):
            each = "; ".join(f"{y}, {name}" for y, name in said)
            lines.append(f"{label}: {found[0] if len(found) == 1 else each}")
    roe = ((analysis.get("series") or {}).get("returns") or {}).get("roe") or {}
    if any(has_value(cell) for cell in roe.values()):
        lines.append(BANK_ROE)
    return lines


def metrics_tables(analysis: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in analysis["fiscal_years"]]
    unit = f"millones de {analysis['currency']}, salvo ratios y por acción"
    guard = (analysis.get("market") or {}).get("per_share_guard")
    out = {}
    for name, title, group, rows_def, series in metric_groups(analysis):
        rows_def = with_basis(analysis, group, rows_def)  # the spec's variant and the basis, labelled
        rows_def = with_backup(analysis, name, group, years, rows_def)
        entries = [(label, [series[key].get(y) for y in years], kind)
                   for key, label, kind in rows_def]
        refused = [label for label, cells, _ in entries if ruled_row(cells)]
        entries = [e for e in entries if not ruled_row(e[1])]
        entries, closing = _without_short_rows(entries, analysis)
        entries, without = _without_empty_rows(entries, years, first_stored_year(analysis))
        normalised = {label for key, label, _ in rows_def
                      if name == "metrics_cash" and key in NORMALISED_CASH_ROWS}
        rows = [_line_row(label, cells, kind, label in normalised) for label, cells, kind in entries]
        shown = {label for label, _, _ in entries}
        backup_notes = [BACKUP_NOTES[row[0]] for _, row in BACKUP_ROWS.get(name, ()) if row[1] in shown]
        extra = [*backup_notes,
                 *(client_funds_notes(analysis) if name == "metrics_solidity" else [])]
        row_extra: list[list[str]] = []  # the lines that go only with the part that holds their row
        if name == "metrics_solidity" and _obligations_missing(analysis):
            extra.append(NO_OBLIGATIONS_NOTE)
        if name == "metrics_per_share" and guard:
            extra.append(SHARES_WARNING.format(guard=clean(reasons.cell_sentence(guard))))
        if name in REVENUE_TABLES and analysis.get(INSURER_BLOCK):
            extra.append(NO_SALES_NOTE)
        extra += by_rule(refused) + closing + without
        if name == "metrics_cash":
            extra += contrast_line(analysis)
        if group == BANK_BLOCK:
            extra += _bank_under_table(analysis, years)
        if name in REVENUE_TABLES or group == BANK_BLOCK:
            extra += basis_extra((int(y) for y in years), analysis)
        elif name != "metrics_per_share":  # no figure per share is cut
            extra += perimeter_extra((int(y) for y in years), analysis)
        ends: list[int] = []
        if name == "metrics_insurer" and entries:  # the notes on a column stay under every part
            tail = [*by_rule(refused), *closing, *without]
            row_extra, column = insurer_table_lines(analysis, rows_def, [e[0] for e in entries], years, tail)
            extra = [*column, *(line for line in extra if line not in tail)]
            keys = {label: key for key, label, _ in rows_def}
            shown = [keys[entry[0]] for entry in entries]
            ends = [i for i in range(1, len(shown)) if (shown[i - 1], shown[i]) not in KEPT_TOGETHER]
        out |= paged(name, f"{title} ({unit})", ["Métrica", *years], rows, extra,
                     ends=ends, row_extra=row_extra, first_year=first_stored_year(analysis))
    return out


# ---- the tables of an insurer ------------------------------------------------------------------------------

PAST_CLAIMS_SIGN = ("positivo: se había reservado de más y suma al resultado; negativo: se reservó de menos "
                    "y resta")
RISK_ADJUSTMENT_SIGN = "Ajuste por riesgo, positivo: suma al resultado; negativo: resta."
OLD_STANDARD_ROWS = (("earned_premiums", "Primas imputadas netas de reaseguro", "millions"),
                     ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
                     ("technical_provisions", "Provisiones técnicas", "millions"),
                     ("equity", "Patrimonio total", "millions"),
                     ("profit", "Beneficio consolidado", "millions"))
OLD_STANDARD_NOTE = ("Norma antigua (NIIF 4): estas cifras no se comparan con las de las otras tablas y no "
                     "entran en ninguna media ni en ningún crecimiento")


def _old_ratio_line(analysis: Mapping[str, Any], year: str, record: Mapping[str, Any]) -> str:
    """The basis of a combined ratio of the old standard, its definition and the pages that print them."""
    parts = [clean(basis_es(analysis, "combined_ratio", record["qualifiers"]))]
    if record["definition"]:
        page = f" (página {record['definition_page']})" if record["definition_page"] else ""
        parts.append(f"definición: «{clean(record['definition'])}»{page}")
    if record["page"]:
        parts.append(f"la cifra está en la página {record['page']}")
    return f"Ratio combinado {year}: {'; '.join(parts)}."


def old_standard_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """The years of an insurer before the new standard, each figure as it was published (spec F)."""
    found = (analysis.get(INSURER_BLOCK) or {}).get("old_standard") or {}
    if not found:
        return {}
    years = sorted(found, key=int)
    notes = Notes(first_stored_year(analysis))
    rows = [[label, *(figure(found[y][key], kind, notes, marked=False) for y in years)]
            for key, label, kind in OLD_STANDARD_ROWS]
    said = [OLD_STANDARD_NOTE]
    for year in years:
        if record := found[year].get("combined_ratio_record"):
            said.append(_old_ratio_line(analysis, year, record))
    return {"old_standard": table("old_standard", f"Norma antigua (millones de {analysis['currency']}, salvo "
                                  "ratios)", ["Cifra", *years], rows, notes, said)}


BASIS_ROWS = (("combined_ratio", "combined_ratio", "Ratio combinado"),
              ("loss_ratio", "loss_ratio", "Siniestralidad, según la empresa"),
              ("expense_ratio", "expense_ratio", "Gastos, según la empresa"),
              ("past_claims_estimate", "past_claims_estimate", "Siniestros de años anteriores"),
              ("solvency_ratio", "solvency_ratio", "Ratio de solvencia"),
              ("solvency_without_deferred_tax", "own_funds",
               "Solvencia sin el ajuste por impuestos diferidos"),
              ("solvency_ratio_unadjusted", "solvency_ratio_unadjusted",
               "Solvencia sin medidas transitorias ni de ajuste"))
# the two parts of the combined ratio, and the rows that a cut of a long table does not part
PARTS = (("loss_ratio", "Siniestralidad"), ("expense_ratio", "Gastos"))
KEPT_TOGETHER = (("loss_ratio", "expense_ratio"), ("past_claims_estimate", "past_claims_points"))
FIRST_YEAR_NOTE = ("2022 sale de las cifras comparativas del informe de 2023. La norma de instrumentos "
                   "financieros (NIIF 9) no obliga a rehacerlas: las cifras de inversiones de 2022 pueden no "
                   "llevar la provisión por pérdidas esperadas.")


def _parts_with_no_basis(block: Mapping[str, Any], years: Sequence[str],
                         has: Callable[[str, str], bool]) -> list[tuple[str, str]]:
    """The line of the loss and expense ratios recorded without a basis: they are parts of the combined
    ratio and carry its basis, where that year has one."""
    found: dict[bool, dict[str, list[int]]] = {}
    for year in years:
        based = has("combined_ratio", year) and bool(block["qualifiers"]["combined_ratio"].get(year))
        for row, label in PARTS:
            if has(row, year) and not block["qualifiers"][row].get(year):
                found.setdefault(based, {}).setdefault(year, []).append(label)
    said: dict[tuple[bool, str, str], list[int]] = {}
    for based, by_year in found.items():
        for year, labels in by_year.items():
            row = "loss_ratio" if labels[0] == PARTS[0][1] else "expense_ratio"
            label = " y ".join([labels[0], *(x.lower() for x in labels[1:])])
            said.setdefault((based, row, label), []).append(int(year))
    out = []
    for (based, row, label), of in said.items():
        what = "son partes del ratio combinado y llevan su base" if based else "sin base anotada"
        out.append((row, f"{label}, {year_ranges(sorted(of))}: {what}."))
    return out


def insurer_row_lines(analysis: dict[str, Any], years: Sequence[str]) -> dict[str, list[str]]:
    """What a row of the table says of itself, under the part that holds it: its basis year by year, and
    what the sign of the risk adjustment means (spec of insurers, B and F)."""
    block = analysis[INSURER_BLOCK]
    series = block["series"]

    def has(name: str, year: str) -> bool:
        return (series[name].get(year) or {}).get("value") is not None

    out: dict[str, list[str]] = {}
    for row, measure, label in BASIS_ROWS:
        by_basis: dict[str, list[int]] = {}
        for year in years:
            given = dict(block["qualifiers"][measure].get(year) or {})
            if given.get("as_of") == block["closes"].get(year):
                del given["as_of"]  # the close of the year: the column says it
            if given and has(row, year):
                by_basis.setdefault(basis_es(analysis, measure, given), []).append(int(year))
        found = [f"{year_ranges(found_years)}: {clean(said)}" for said, found_years in by_basis.items()]
        if len(found) == 1:
            out[row] = [f"{label}, {found[0]}."]
        elif found:
            out[row] = [f"{label} cambia de base y las cifras de bases distintas no se comparan. "
                        + ". ".join(found) + "."]
    for key, said in _parts_with_no_basis(block, years, has):
        out.setdefault(key, []).append(said)
    if any(has("risk_adjustment_service_change", y) for y in years):
        out["risk_adjustment_service_change"] = [RISK_ADJUSTMENT_SIGN]
    return out


def insurer_check_lines(analysis: dict[str, Any]) -> dict[str, list[str]]:
    """What the arithmetic says of the printed ratios, under the row it is about, and under "" where a record
    replaced a tag (spec B)."""
    block = analysis[INSURER_BLOCK]
    out, combined, solvency, unproven = [], [], [], []
    for item in block["tag_differences"]:
        recorded, tagged = (spanish(Decimal(item[k]) / MILLION, 1) for k in ("recorded", "tagged"))
        label = catalogue()[item["line"]].label_es
        out.append(f"{label} {item['year']}: cuenta la cifra anotada, {recorded} millones de "
                   f"{analysis['currency']}; la etiqueta del informe dice {tagged}.")
    said: dict[str, list[int]] = {}  # what was found -> the years it was found in
    differs = []
    for year, check in sorted(block["combined_checks"].items()):
        if check["reproduce"]:
            found = f"la cifra sale con: {'; '.join(check['reproduce'])}"
        elif check["tried"]:
            found = "ninguna de las fórmulas probadas da la cifra"
        else:
            found = "no se puede probar ninguna fórmula"
        untried = f" (sin probar: {'; '.join(check['untried'])})" if check["untried"] else ""
        said.setdefault(f"{found}{untried}", []).append(int(year))
        if check["declared_differs"]:
            differs.append(f"Ratio combinado {year}: la definición anotada no es la que da la cifra.")
        if not check["proven"]:
            unproven.append(int(year))
    combined += [f"Ratio combinado {year_ranges(years)}: {found}." for found, years in said.items()]
    combined += differs
    if unproven:
        years = year_ranges(unproven)
        combined.append(f"La aritmética no demuestra qué definición usa la empresa ({years}).")
    for year, check in sorted(block["parts_checks"].items()):
        if not check["agrees"]:
            combined.append(f"La siniestralidad y los gastos de {year} suman "
                       f"{spanish(Decimal(check['sum']) * 100, 1)} % y el ratio combinado impreso es "
                       f"{spanish(Decimal(check['printed']) * 100, 1)} %: no cuadran.")
    for year, check in sorted(block["solvency_checks"].items()):
        if not check["agrees"]:
            solvency.append(f"El ratio de solvencia de {year} no sale de los fondos propios entre el capital "
                       f"obligatorio: impreso {spanish(Decimal(check['printed']) * 100, 0)} %, calculado "
                       f"{spanish(Decimal(check['computed']) * 100, 0)} %.")
    return {"combined_ratio": combined, "solvency_ratio": solvency, "": out}


def insurer_table_lines(analysis: Mapping[str, Any], rows_def: Sequence[tuple[str, str, str]],
                        labels: Sequence[str], years: Sequence[str],
                        tail: Sequence[str]) -> tuple[list[list[str]], list[str]]:
    """What goes under the table of the insurer, each line once: under the part that holds its row, or, for
    those of the whole table (``tail``, and those of a row that is not printed), under the last one. The
    second value goes under every part: it is about a column."""
    keys = {label: key for key, label, _ in rows_def}
    shown = [keys[label] for label in labels]
    said = insurer_row_lines(analysis, years)
    for key, lines in insurer_check_lines(analysis).items():
        said.setdefault(key, []).extend(lines)
    claims = next((key for key in shown if key in ("past_claims_estimate", "past_claims_points")), None)
    if claims:
        said.setdefault(claims, []).append(f"Siniestros de años anteriores, {PAST_CLAIMS_SIGN}.")
    under = [said.pop(key, []) for key in shown]
    rest = [line for lines in said.values() for line in lines]
    if under:
        under[-1] = [*under[-1], *rest, *tail]
    return under, [FIRST_YEAR_NOTE] if str(FIRST_COMPARABLE_YEAR) in years else []


NO_SALES_NOTE = ("Una aseguradora no tiene ventas: sus ingresos por seguro y su crecimiento están en "
                 "la tabla «Asegurar, reservas, inversiones y solvencia».")


def without_sales_lines(accounts: dict[str, Any], kind: Kind) -> dict[str, Any]:
    """The income statement of an insurer without the lines that read the sales of a company that sells:
    neither their figures nor «sin dato», and a note that says where its revenue is."""
    if not kind_spec(kind.kind).insurance:
        return accounts
    return {**accounts, "lines": [line for line in accounts["lines"] if line["line_item"] not in SALES_LINES],
            "no_sales_note": NO_SALES_NOTE}


RULE_REASONS = frozenset({KIND_RULE, *(s.rule_out.reason for s in SPECS.values() if s.rule_out)})
INSURER_RULE_LINE = "No se muestran, por regla, en una aseguradora: {rows}"


def named_by_kind(tables: dict[str, str], analysis: Mapping[str, Any]) -> dict[str, str]:
    """The line under a table that says what is not shown by rule names the kind of the company it is of. The
    tables of the latest period do not take the analysis, so it is done once here, over all of them."""
    if not analysis.get(INSURER_BLOCK):
        return tables
    property_line, insurer_line = (line.format(rows="") for line in (BY_RULE_LINE, INSURER_RULE_LINE))
    return {name: text.replace(property_line, insurer_line) for name, text in tables.items()}


METRIC_GROUPS["metrics_insurer"] = ("Asegurar, reservas, inversiones y solvencia", "insurer", [
        ("insurance_revenue", "Ingresos por contratos de seguro", "millions"),
        ("insurance_revenue_growth", "Crecimiento de los ingresos por seguro", "pct"),
        ("gross_written_premiums", "Primas devengadas brutas", "millions"),
        ("written_premiums_growth", "Crecimiento de las primas", "pct"),
        ("underwriting_result", "Resultado técnico, neto de reaseguro", "millions"),
        ("underwriting_margin", "Margen técnico", "pct"),
        ("underwriting_margin_after_other", "Margen técnico tras los gastos de fuera del servicio", "pct"),
        ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
        ("loss_ratio", "Siniestralidad, según la empresa", "pct"),
        ("expense_ratio", "Gastos, según la empresa", "pct"),
        ("float", "Dinero de los asegurados", "millions"),
        ("float_cost", "Coste de ese dinero", "pct"),
        ("past_claims_estimate", "Siniestros de años anteriores: cambio de la estimación", "millions"),
        ("past_claims_points", "Cambio de siniestros anteriores, en puntos de los ingresos", "pct"),
        ("risk_adjustment_service_change", "Ajuste por riesgo: cambio en el resultado", "millions"),
        ("investment_yield", "Rentabilidad de las inversiones", "pct"),
        ("valuation_adjustments",
         "Plusvalías y minusvalías no llevadas a resultados dentro del patrimonio", "millions"),
        ("owners_equity", "Patrimonio de los accionistas", "millions"),
        ("insurer_roe", "Rentabilidad sobre el patrimonio", "pct"),
        ("book_per_share", "Valor contable por acción", "plain"),
        ("tbv_per_share", "Valor contable tangible por acción", "plain"),
        ("insurer_dividends", "Dividendos pagados", "millions"),
        ("insurer_payout", "Pagado en el año / beneficio", "pct"),
        ("shares_outstanding_growth", "Acciones en circulación, variación anual", "pct"),
        ("book_growth_with_dividends", "Valor contable por acción más dividendos, crecimiento", "pct"),
        ("revenue_to_equity", "Ingresos por seguro / patrimonio", "times"),
        ("solvency_ratio", "Ratio de solvencia", "pct"),
        ("solvency_without_deferred_tax", "Solvencia sin el ajuste por impuestos diferidos", "pct"),
        ("solvency_ratio_unadjusted", "Solvencia sin medidas transitorias ni de ajuste", "pct")])


STABILITY_ROWS = (("revenue_growth", "Crecimiento de ventas"), ("ebit_margin", "Margen EBIT"),
                  ("roic", "ROIC"))


def stability_table(analysis: dict[str, Any]) -> str:
    notes, rows, cells = Notes(first_stored_year(analysis)), [], []
    entries = [(label, [analysis["stability"][key][part] for part in ("stdev", "min", "max")], "pct")
               for key, label in STABILITY_ROWS]
    refused = [label for label, parts, _ in entries if ruled_row(parts)]
    entries, closing = _without_short_rows([e for e in entries if not ruled_row(e[1])], analysis)
    gaps = [c for _, parts, _ in entries for c in parts]
    entries, without = _without_empty_rows(entries, (), first_stored_year(analysis))  # its cells are no year
    for label, parts, _ in entries:
        cells += parts
        rows.append([label, *(figure(c, "pct", notes) for c in parts)])
    years = set().union(*(cell_years(c) for c in cells))
    return table("metrics_stability", "Estabilidad (sobre los años que se muestran)",
                 ["Métrica", "Desviación típica", "Mínimo", "Máximo"], rows, notes,
                 [*by_rule(refused), *closing, *without, *([STDEV_NOTE] if rows else []),
                  *basis_extra(years, analysis, gaps),
                  *([NO_SALES_NOTE] if analysis.get(INSURER_BLOCK) else [])])


EV_ES = {"adjusted": "ajustado", "with_leases": "con arrendamientos",
         "pension_associates": "con pensiones y asociadas", "conservative": "conservador"}
YIELD_KIND_ES = {"adjusted": "ajustado", "adjusted_with_leases": "ajustado con arrendamientos",
                 "conservative": "conservador"}
PRICE_NOTES_ES = {
    "price_given_by_hand": "precio dado a mano",
    "price_checked": "contrastado con otra fuente",
    "price_check_date_inferred": "contrastado con otra fuente, con la fecha inferida",
    "price_not_checked": "sin contrastar con otra fuente",
    "price_before_balance": "el precio es anterior al balance"}


SIMPLE_YIELD_KIND_ES = {"adjusted": "ajustado", "conservative": "conservador"}


NORMALISED_YIELDS = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
                     "fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_adjusted",
                     "fcf_normalised_total_capex_yield_conservative")
NORMALISED_YIELD_ES = {
    "fcf_normalised_yield_adjusted": "Rentabilidad FCF normalizado sobre VE ajustado",
    "fcf_normalised_yield_adjusted_with_leases":
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
    "fcf_normalised_yield_conservative": "Rentabilidad FCF normalizado sobre VE conservador",
    "fcf_normalised_total_capex_yield_adjusted":
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado",
    "fcf_normalised_total_capex_yield_conservative":
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador"}
RANGE_SIDES = {"_range_low": "extremo bajo del rango", "_range_high": "extremo alto del rango"}


def _yield_label(key: str, cell: dict[str, Any] | None, last: int | str | None = None) -> str:
    """The row label of any yield the engine writes: ``fcf_yield_<kind>_<window>``, the simple
    ``fcf_simple_yield_<kind>_<window>`` and the own-cash twins of both (``<kind>_own_cash``, which
    have the label of their row: the caller adds the basis)."""
    for suffix, side in RANGE_SIDES.items():
        if key.endswith(suffix):
            return f"{_yield_label(key.removesuffix(suffix), cell, last)}: {side}"
    if key.startswith("fcf_normalised_"):
        year = ((cell or {}).get("detail") or {}).get("fiscal_year") or last or "último ejercicio"
        return f"{NORMALISED_YIELD_ES[key.removesuffix('_own_cash')]} ({year})"
    simple = key.startswith("fcf_simple_yield_")
    kind, window = key.removeprefix("fcf_simple_yield_" if simple else "fcf_yield_").rsplit("_", 1)
    kind = kind.removesuffix("_own_cash")
    if simple and window == "year":  # the simple FCF of the last fiscal year, as the first page shows it
        year = ((cell or {}).get("detail") or {}).get("fiscal_year") or last or "último ejercicio"
        return f"Rentabilidad FCF simple sobre VE {SIMPLE_YIELD_KIND_ES[kind]} ({year})"
    if simple:
        return window_label(f"Rentabilidad FCF simple sobre VE {SIMPLE_YIELD_KIND_ES[kind]}", window, cell)
    return window_label(f"Rentabilidad FCF de caja sobre VE {YIELD_KIND_ES[kind]}", window, cell)


def range_label(low: dict[str, Any] | None) -> str:
    """«Rango en 5 ejercicios», with the size of the window when it was judged."""
    detail = (low or {}).get("detail") or {}
    used = detail.get("years_used")
    text = f"Rango en {len(used)} ejercicios" if used else "Rango en los últimos ejercicios"
    return f"{text} (ventana por criterio)" if detail.get("window") else text


def range_text(low: dict[str, Any] | None, high: dict[str, Any] | None, notes: Notes) -> str:
    """The two ends with the year of each and their marks; the cell of a gap end, with its reason, when
    there is no range."""
    if not has_value(low) or not has_value(high):
        return figure(low if not has_value(low) else high, "pct", notes)
    return (f"{figure(low, 'pct', notes)} ({low['detail']['fiscal_year']}) – "
            f"{figure(high, 'pct', notes)} ({high['detail']['fiscal_year']})")


# The two simple yields and the yield of today each one stands in for: (twin, key, label, note)
SIMPLE_YIELDS = (
    ("fcf_yield_adjusted_last5", "fcf_simple_yield_adjusted_last5",
     "Rentabilidad FCF simple sobre VE ajustado", SIMPLE_FCF_NOTE),
    ("fcf_yield_conservative_last5", "fcf_simple_yield_conservative_last5",
     "Rentabilidad FCF simple sobre VE conservador", SIMPLE_FCF_BEFORE_LEASES_NOTE))


YEAR_SIMPLE = re.compile(r"fcf_simple_yield_(adjusted|conservative)(_own_cash)?_year")


def _third_link(yields: dict[str, Any], key: str) -> bool:
    """Whether the first page shows ``key``, a simple yield of the year, as the third link of its row: it has
    a figure and neither the normalised yield nor the same with the whole capex does (a normalised one that
    is not meaningful by a rule has no fallback, and a second link with a combined-accounts mark is
    refused)."""
    found = YEAR_SIMPLE.fullmatch(key)
    if not found or not has_value(yields[key]):
        return False
    tag, own = found[1], found[2] or ""
    first = yields.get(f"fcf_normalised_yield_{tag}{own}")
    second = yields.get(f"fcf_normalised_total_capex_yield_{tag}{own}")
    return (first is not None and not has_value(first) and not is_rule(first)  # an old analysis has none
            and not (has_value(second) and "C" not in split_mark(str((second or {}).get("mark") or "")))
            and "C" not in split_mark(str(yields[key].get("mark") or "")))  # as the first page refuses it


def drawn_simple(yields: dict[str, Any]) -> set[str]:
    """The simple yields of ``yields`` the tables draw: the ones that have a value where the yield of today
    they stand in for (the same key without ``simple_``; the own-cash ones too) has none, and the simple
    yields of the year the first page shows as the third link of its row. The one rule of the market table,
    the list of unknowns and the references (via ``note_yields``)."""
    return {key for key, cell in yields.items()
            if key.startswith("fcf_simple_yield_") and has_value(cell)
            and (key.endswith("_last5")
                 and not has_value(yields.get(key.replace("fcf_simple_yield_", "fcf_yield_", 1)))
                 or _third_link(yields, key))}


def note_yields(yields: dict[str, Any]) -> dict[str, Any]:
    """The yields of ``market.yields`` (or of ``market.own_cash.yields``) that are part of the note: the
    table, the list of unknowns and the references read this one helper, so what the note can quote is
    what a table prints. A simple yield is part of it only when ``drawn_simple`` says a table draws it,
    and the two ends of the range of a simple yield of the year only when both have a figure (the row the
    table draws under it)."""
    drawn = drawn_simple(yields)
    for key in [k for k in drawn if YEAR_SIMPLE.fullmatch(k)]:
        if has_value(yields.get(f"{key}_range_low")) and has_value(yields.get(f"{key}_range_high")):
            drawn |= {f"{key}_range_low", f"{key}_range_high"}
    return {key: cell for key, cell in yields.items()
            if not key.startswith("fcf_simple_yield_") or key in drawn}


def _price_line(analysis: dict[str, Any], cells: Iterable[dict[str, Any] | None]) -> list[str]:
    """How the price was obtained and checked, the date of the quote and, if the latest filing is
    not in the facts yet, that it is not."""
    market = analysis["market"]
    price, quote = market.get("price") or {}, market.get("quote") or {}
    codes = [n for n in price.get("notes", ()) if n in PRICE_NOTES_ES]
    if any("price_before_balance" in (c or {}).get("notes", ()) for c in cells):
        codes.append("price_before_balance")
    parts = [PRICE_NOTES_ES[n] for n in codes]
    if "price_given_by_hand" in codes and (read_from := (price.get("detail") or {}).get("read_from")):
        parts.append(f"fuente indicada al darlo: {clean(str(read_from))}")  # where he says he read it
    if quote.get("price_date"):
        parts.insert(0, _quoted_on(price, quote["price_date"]))
    out = [f"Precio: {'; '.join(parts)}"] if parts else []
    lag = analysis.get("xbrl_lag")
    if lag:
        out.append(f"Datos pendientes: el {clean(lag['form'])} presentado el {clean(lag['filed'])} "
                   "aún no está en los datos XBRL; las cifras "
                   "de esta tabla parten del último informe cargado, anterior a ese")
    return out


def _balance_lines(ev_rows: Iterable[tuple[str, dict[str, Any] | None]]) -> list[str]:
    """For each balance sheet date, the EV-based rows built on it and the lag in months between it
    and the date of the quote."""
    groups: dict[tuple[str, str | None], list[str]] = {}
    for label, cell in ev_rows:
        detail = (cell or {}).get("detail") or {}
        if cell and cell.get("value") is not None and detail.get("balance_sheet_date"):
            groups.setdefault((detail["balance_sheet_date"], detail.get("lag_months")),
                              []).append(label)
    out = []
    for (date, lag), labels in groups.items():
        lag_text = (f"desfase de {spanish(Decimal(lag), 1)} meses respecto al precio" if lag
                    else "desfase respecto al precio no calculado")
        out.append(f"Balance del {date} ({lag_text}): {'; '.join(labels)}")
    return out


def _ev_dates_line(analysis: dict[str, Any],
                   ev_rows: Iterable[tuple[str, dict[str, Any] | None]],
                   debt_date: str | None = None) -> list[str]:
    """Said once, under the rows on EV that have a figure: ``keyfigures.ev_dates_note``."""
    note = ev_dates_note(analysis, debt_date)
    if note is None or not any(cell and cell.get("value") is not None for _, cell in ev_rows):
        return []
    return [note[0].upper() + note[1:]]


def _official_count_line(market: dict[str, Any]) -> list[str]:
    """Where the shares come from when a count recorded by the skill stands in for a cover one. It may have
    been read in an interim report (the stored ``annual_report_pdf`` does not say), so the line says only
    what the engine knows: the company published it."""
    count = (market.get("shares") or {}).get("detail") or {}
    if count.get("source") != "annual_report_pdf":
        return []
    treasury = count.get("treasury_page")
    second = "" if treasury is None else f", y la autocartera en la p. {treasury}"
    return [f"Acciones: recuento a {clean(count['as_of'])}, leído en el informe publicado por la empresa "
            f"(PDF, p. {count['pdf_page']}{second}; número de "
            "acciones leído por el analista, juicio J)"]


def market_tables(analysis: dict[str, Any], budget: int | None = None) -> dict[str, str]:
    """The market table, or its parts when it would not fit a page (``MARKET_BUDGET``). The cuts fall
    between the groups of rows that belong together: a yield with its range and its own-cash twin, a
    value with its own-cash twin; in each group the own-cash row comes first. What closes the table (the
    price line, the count of shares, the balance dates, the notes of the basis and of the client funds) is
    ``paged``'s ``extra``: it closes every part, so each reads alone, and names what the whole table draws."""
    market, first_year = analysis["market"], first_stored_year(analysis)
    last = analysis["latest_balance"]["fiscal_year"]
    own = market.get("own_cash") or {}
    whole = WHOLE_CASH if has_client_funds(analysis) else ""
    own_yields = own.get("yields") or {}
    rows: list[Row] = []
    ends: list[int] = []  # the rows after which a group closes: the parts are cut only there
    cells: list[dict[str, Any] | None] = []  # what the table paints: its marks and the years of its notes
    ev_based: list[tuple[str, dict[str, Any] | None]] = []
    ahead: dict[int, Callable[[Notes], list[int]]] = {}  # row -> its footnotes, numbered before the rest
    taken: dict[int, list[int]] = {}  # row -> the numbers of those footnotes in the part being drawn
    refused: list[str] = []  # the rows the kind of the company refuses, named below the table

    def add(label: str, cell: dict[str, Any] | None, kind: str, *, ev: bool = False,
            footnotes: Callable[[Notes], list[int]] | None = None) -> None:
        if ruled_row([cell]):
            refused.append(label)
            return
        index = len(rows)
        if footnotes:
            ahead[index] = footnotes
        rows.append(lambda notes: [label, figure(cell, kind, notes)
                                   + "".join(f" [{n}]" for n in taken.get(index, ()))])
        cells.append(cell)
        if ev:
            ev_based.append((label, cell))

    def add_range(key: str, yields: dict[str, Any], suffix: str) -> None:
        low, high = yields.get(f"{key}_range_low"), yields.get(f"{key}_range_high")
        if low is None or high is None or ruled_row([low, high]):
            return  # a range the rule refuses goes with its yield, which is named
        label = range_label(low) + suffix
        rows.append(lambda notes: [label, range_text(low, high, notes)])
        cells.extend([low, high])

    def close() -> None:
        ends.append(len(rows))

    def simple(yields: dict[str, Any], twin: str, key: str, label: str, template: str, suffix: str,
               opens: bool = False) -> list[Callable[[], None]]:
        """The row of a simple yield, drawn only when it has a value and the yield it stands in for has
        none. Its footnotes are taken before any other row's, as the table always numbered them; the
        row itself is added later, after the yields. ``opens`` leaves the group open: the row of the other
        basis comes next."""
        if key not in drawn_simple(yields):
            return []
        cell = yields[key]
        why, years = reasons.cell_text(str((yields.get(twin) or {}).get("reason") or "not_computed"),
                                       first_year=first_year)

        def refs(notes: Notes) -> list[int]:
            found = [notes.ref(template.replace("{why}", why), years)]
            if has_client_funds(analysis):
                found.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))
            return found

        def draw() -> None:
            add(window_label(label, "last5", cell) + suffix, cell, "pct", ev=True, footnotes=refs)
            if not opens:
                close()

        return [draw]

    def simple_year(yields: dict[str, Any], key: str, template: str, suffix: str,
                    opens: bool = False) -> list[Callable[[], None]]:
        """The row of a simple yield of the year, drawn when the first page shows it as the third link of its
        row, with its range row when both ends have a figure. Its footnotes are taken first, like the
        others'. ``opens`` leaves the group open, as in ``simple``."""
        if key not in drawn_simple(yields):
            return []
        cell = yields[key]
        found = YEAR_SIMPLE.fullmatch(key)
        first = f"fcf_normalised_yield_{found[1]}{found[2] or ''}"
        why, years = reasons.cell_text(str((yields.get(first) or {}).get("reason") or "not_computed"),
                                       first_year=first_year)

        def refs(notes: Notes) -> list[int]:
            found = [notes.ref(template.replace("{why}", why), years)]
            if has_client_funds(analysis):
                found.append(notes.ref(CFO_CLIENT_FUNDS_NOTE))
            return found

        def draw() -> None:
            add(_yield_label(key, cell, last) + suffix, cell, "pct", ev=True, footnotes=refs)
            low, high = yields.get(f"{key}_range_low"), yields.get(f"{key}_range_high")
            if has_value(low) and has_value(high):
                add_range(key, yields, suffix)
            if not opens:
                close()

        return [draw]

    drawn: list[Callable[[], None]] = []
    for twin, key, label, template in SIMPLE_YIELDS:
        drawn += simple(own_yields, _own_key(twin), _own_key(key), label, template, OWN_CASH_ONLY,
                        opens=key in drawn_simple(market["yields"]))
        drawn += simple(market["yields"], twin, key, label, template, whole)
    for tag, template in (("adjusted", SIMPLE_YEAR_NOTE), ("conservative", SIMPLE_YEAR_BEFORE_LEASES_NOTE)):
        key = f"fcf_simple_yield_{tag}_year"
        drawn += simple_year(own_yields, f"fcf_simple_yield_{tag}_own_cash_year", template, OWN_CASH_ONLY,
                             opens=key in drawn_simple(market["yields"]))
        drawn += simple_year(market["yields"], key, template, whole)

    add("Precio", market["price"], "plain")
    close()
    add("Capitalización (M)", market["market_cap"], "millions")
    close()
    for key, cell in market["ev"].items():
        if key in (own.get("ev") or {}):
            add(f"VE {EV_ES[key]} (M){OWN_CASH_ONLY}", own["ev"][key], "millions", ev=True)
        add(f"VE {EV_ES[key]} (M){whole}", cell, "millions", ev=True)
        close()
    bank = bool(analysis.get(BANK_BLOCK))
    after = bank or bool(analysis.get(INSURER_BLOCK))  # their PER is over the profit after the coupon
    add(f"PER (beneficio tras el cupón, {last})" if after else f"PER (BPA {last})", market["ratios"]["per"],
        "times")
    close()
    if "ev_ebit" in (own.get("ratios") or {}):
        add(f"VE / EBIT ({last}){OWN_CASH_ONLY}", own["ratios"]["ev_ebit"], "times", ev=True)
    add(f"VE / EBIT ({last}){whole}", market["ratios"]["ev_ebit"], "times", ev=True)
    close()
    hybrid = without_hybrid(analysis, [str(last)]) if analysis.get(INSURER_BLOCK) else ""
    book = "Precio / valor contable tangible" if bank else f"Precio / valor contable{hybrid}"
    add(f"{book} ({last})", market["ratios"]["price_book"], "times")
    close()
    for key in NORMALISED_YIELDS:
        if key not in market["yields"]:  # an analysis that predates the figure has none of these rows
            continue
        cell = market["yields"][key]
        if (twin := own_yields.get(f"{key}_own_cash")) is not None:
            add(_yield_label(f"{key}_own_cash", twin, last) + OWN_CASH_ONLY, twin, "pct", ev=True)
            add_range(f"{key}_own_cash", own_yields, OWN_CASH_ONLY)
        add(_yield_label(key, cell, last) + whole, cell, "pct", ev=True)
        add_range(key, market["yields"], whole)
        close()
    for key, cell in market["yields"].items():
        if not key.startswith("fcf_yield_"):
            continue
        if (twin := own_yields.get(_own_key(key))) is not None:
            add(_yield_label(_own_key(key), twin) + OWN_CASH_ONLY, twin, "pct", ev=True)
        add(_yield_label(key, cell) + whole, cell, "pct", ev=True)
        close()
    for add_simple in drawn:
        add_simple()

    def prepare(notes: Notes, part: Sequence[int]) -> None:
        taken.clear()
        taken.update({i: ahead[i](notes) for i in part if i in ahead})

    years = set().union(*(cell_years(c) for c in cells))
    extra = [*_price_line(analysis, [cell for _, cell in ev_based]), *_official_count_line(market),
             *_balance_lines(ev_based),
             *_ev_dates_line(analysis, ev_based), *basis_extra(years, analysis, cells),
             *client_funds_notes(analysis),
             *by_rule(refused), *([BANK_RULED_WHY] if bank else [])]
    if unread := unread_assets_note(analysis):
        extra.append(unread)
    title = f"{_ratios_title(market)} ({analysis['currency']})"
    return paged("market", title, ["Ratio", "Valor"], rows, extra, ends,
                 budget=MARKET_BUDGET if budget is None else budget, first_year=first_year, prepare=prepare)


def market_table(analysis: dict[str, Any]) -> str:
    """The whole market table in one block, however long (``market_tables`` pages it)."""
    return market_tables(analysis, budget=10**9)["market"]


# ---- the latest period -----------------------------------------------------------------------

LATEST_ROWS = (
    ("revenue", "Ventas", "millions"), ("gross_profit", "Beneficio bruto", "millions"),
    ("ebit", "EBIT", "millions"), ("net_profit_attrib", "Beneficio atribuible", "millions"),
    ("cfo", "Caja operativa", "millions"), ("capex", "Capex", "millions"),
    ("fcf_before_split", "FCF antes de la separación", "millions"),
    ("gross_profit_margin", "Margen bruto", "pct"), ("ebit_margin", "Margen EBIT", "pct"),
    ("net_profit_attrib_margin", "Margen neto", "pct"))
LTM_ROWS = 7  # the amounts: a margin is not built over the last twelve months


def _span(period: dict[str, Any]) -> str:
    return f"{period.get('start') or '?'}..{period.get('end') or '?'}"


def _field(report: dict[str, Any], key: str) -> str:
    """A datum of the interim report, or ``—`` if the record does not give it."""
    return clean(report.get(key) or NO_VALUE)


def _latest_comparison(name: str, title: str, block: dict[str, Any], report: dict[str, Any]) -> str:
    notes = Notes()
    rows = []
    refused = []
    for key, label, kind in LATEST_ROWS:
        cells = block["lines"][key]
        if ruled_row(cells.values()):
            refused.append(label)
            continue
        change = cells.get("change")
        rows.append([label, figure(cells["current"], kind, notes), figure(cells["prior"], kind, notes),
                     figure(change, "pct", notes) if change else ""])
    caption = (f"{title} {_span(block['period'])} frente a {_span(block['prior_period'])} "
               f"(informe {_field(report, 'form')} {_field(report, 'filing_fp')}, presentado "
               f"{_field(report, 'filed')}; cifras intermedias no auditadas)")
    return table(name, caption, ["Línea", "Actual", "Año anterior", "Variación"], rows, notes,
                 by_rule(refused))


def latest_tables(latest: dict[str, Any]) -> dict[str, str]:
    """The quarter, the year to date (if the report is not the first quarter) and the last twelve
    months; none when there is no interim report."""
    if not latest.get("available"):
        return {}
    report, notes = latest["report"], Notes()
    out = {"latest_quarter": _latest_comparison("latest_quarter", "Trimestre",
                                                latest["quarter"], report)}
    if latest["year_to_date"]:
        out["latest_ytd"] = _latest_comparison("latest_ytd", "Acumulado", latest["year_to_date"],
                                               report)
    ltm = latest["ltm"]
    lines = [(label, ltm["lines"][key], kind) for key, label, kind in LATEST_ROWS[:LTM_ROWS]]
    rows = [[label, figure(cell, kind, notes)] for label, cell, kind in lines if not ruled_row([cell])]
    out["latest_ltm"] = table(
        "latest_ltm", f"Últimos doce meses {_span(ltm['period'])} (millones de {latest['currency']})",
        ["Línea", "LTM"], rows, notes, by_rule([label for label, cell, _ in lines if ruled_row([cell])]))
    return out


BALANCE_WHOLE = ("liquid", "net_debt")
BALANCE_ROWS = (
    ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
    ("net_debt", "Deuda financiera neta", "net_millions"), ("current_ratio", "Ratio corriente", "times"),
    ("total_assets", "Activo total", "millions"))
LATEST_MARKET_ROWS = (
    ("shares", "Acciones (M)", "millions"), ("market_cap", "Capitalización (M)", "millions"),
    ("per_cap_ltm", "PER (últimos doce meses)", "times"),
    ("adjusted_ev", "VE ajustado, balance intermedio (M)", "millions"),
    ("ev_ebit_ltm", "VE / EBIT (últimos doce meses)", "times"),
    ("ev_with_leases", "VE con arrendamientos, balance intermedio (M)", "millions"),
    ("fcf_yield_ltm",
     "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)", "pct"))
EV_BASED_LATEST = ("adjusted_ev", "ev_ebit_ltm", "ev_with_leases", "fcf_yield_ltm")


def _gap(reason: str) -> dict[str, Any]:
    return {"value": None, "reason": reason}


def latest_balance_table(latest: dict[str, Any], funds: bool = False) -> str:
    """The interim balance sheet: debt, liquidity and assets at the date of the report. When the
    record has no balance sheet of that date, every row is a gap with the one reason."""
    balance, notes = latest["balance_sheet"], Notes()
    refused = [label for key, label, _ in BALANCE_ROWS if ruled_row([balance.get(key)])]
    rows = [[_latest_label(label, key, funds, BALANCE_WHOLE),
             figure(balance.get(key) or _gap(balance.get("reason", "not_computed")), kind,
                    notes)] for key, label, kind in BALANCE_ROWS if not ruled_row([balance.get(key)])]
    return table("latest_balance",
                 f"Balance intermedio del {clean(balance['date'])} (millones de {latest['currency']}; "
                 "cifras intermedias no auditadas)", ["Línea", "Valor"], rows, notes, by_rule(refused))


def latest_market_table(latest: dict[str, Any], analysis: dict[str, Any]) -> str:
    """The current-price ratios on the last twelve months, the variant of the ``market`` table
    (which is on the last fiscal year); the price is the one of ``analysis``, the same quote. The
    per-share guard is not repeated: it refuses the PER of the reports, and this one is built over
    the market capitalization."""
    market, notes = latest["market"], Notes()
    funds = has_client_funds(analysis)
    shown = [row for row in LATEST_MARKET_ROWS if not ruled_row([market[row[0]]])]
    refused = [label for key, label, _ in LATEST_MARKET_ROWS if ruled_row([market[key]])]
    rows = [[_latest_label(label, key, funds, EV_BASED_LATEST), figure(market[key], kind, notes)]
            for key, label, kind in shown]
    ev_based = [(_latest_label(label, key, funds, EV_BASED_LATEST), market[key])
                for key, label, _ in shown if key in EV_BASED_LATEST]
    count_date = ((market["shares"].get("detail") or {}).get("as_of"))
    extra = [*_price_line({"market": analysis["market"], "xbrl_lag": latest.get("xbrl_lag")},
                          [cell for _, cell in ev_based]),
             *(_official_count_line(market) if (market["shares"].get("detail") or {}).get("source")
               else [f"Acciones: recuento de la portada del {clean(count_date)}"] if count_date else []),
             *_ev_dates_line({"market": market}, ev_based, latest["balance_sheet"]["date"]),
             *_balance_lines(ev_based), *by_rule(refused)]
    title = _ratios_title(analysis["market"], " sobre los últimos doce meses")
    return table("latest_market", f"{title} ({latest['currency']})", ["Ratio", "Valor"], rows, notes, extra)


def latest_market_tables(latest: dict[str, Any], analysis: dict[str, Any]) -> dict[str, str]:
    """The interim balance sheet and the LTM ratios; none when there is no interim report."""
    if not latest.get("available"):
        return {}
    return {"latest_balance": latest_balance_table(latest, has_client_funds(analysis)),
            "latest_market": latest_market_table(latest, analysis)}


# ---- Graham and the competition --------------------------------------------------------------

VERDICTS = {"pass": "Cumple", "fail": "No cumple", "unknown": "Desconocido",
            "not_applicable": "No aplicable"}
COVERED_VERDICT = "Cumple (cubierto)"
# the figures each criterion rests on: (key in ``figures``, label, how it is shown); ``{c}`` is the
# reporting currency
GRAHAM_FIGURES: dict[str, tuple[tuple[str, str, str], ...]] = {
    "size": (("revenue_eur", "Ventas (M EUR)", "millions"),
             ("insurance_revenue_eur", "Ingresos por seguro (M EUR)", "millions")),
    "liquidity": (("current_ratio", "Ratio corriente", "times"),
                  ("long_term_debt", "Deuda a largo plazo (M {c})", "millions"),
                  ("net_current_assets", "Activo corriente neto (M {c})", "millions")),
    "eps_growth": (("eps_avg_start", "BPA medio inicial", "plain"),
                   ("eps_avg_end", "BPA medio final", "plain")),
    "per": (("per3", "PER sobre el BPA medio de 3 años", "times"),),
    "price_book": (("price_book", "Precio / valor contable", "times"),
                   ("price_tbv", "Precio / valor contable tangible", "times"),
                   ("per3", "PER sobre el BPA medio de 3 años", "times"))}
PRICE_CRITERIA = ("per", "price_book")  # the verdicts that depend on the stored price
PER_X_PB = re.compile(r"per_x_pb=(-?\d+(?:\.\d+)?)")


def _verdict_text(criterion: dict[str, Any]) -> str:
    """A criterion that asks for more years than there are and holds in all of those we have is
    ``unknown`` for the engine and *covered* for the reader; it is not a pass."""
    if criterion["verdict"] == "unknown" and (
            criterion.get("figures") or {}).get("holds_in_available_years") is True:
        return COVERED_VERDICT
    return VERDICTS[criterion["verdict"]]


def _years_text(years: Sequence[int]) -> str:
    if not years:
        return NO_VALUE
    span = str(years[0]) if years[0] == years[-1] else f"{years[0]}-{years[-1]}"
    return f"{span} ({len(years)})"


def _read_on_the_page(criterion: dict[str, Any], notes: Notes) -> str | None:
    """The dividends of the series of a criterion that were read on a page, each year with its mark."""
    if criterion["id"] != "dividends":
        return None
    years = [f"{year}: {figure(cell, 'millions', notes)}"
             for year, cell in (criterion.get("series") or {}).items()
             if PRINTED_NOTE in cell.get("notes", ())]
    return f"Dividendos pagados, leídos de la página (M EUR) {'; '.join(years)}" if years else None


def graham_table(result: dict[str, Any]) -> str:
    notes, rows, price_valued = Notes(), [], False
    for criterion in result["criteria"]:
        shown = []
        for key, label, kind in GRAHAM_FIGURES.get(criterion["id"], ()):
            cell = (criterion.get("figures") or {}).get(key)
            if cell is None:
                continue
            price_valued |= criterion["id"] in PRICE_CRITERIA and cell.get("value") is not None
            shown.append(f"{label.format(c=result.get('currency'))} {figure(cell, kind, notes)}")
        if read := _read_on_the_page(criterion, notes):
            shown.append(read)
        why = PER_X_PB.sub(lambda m: "per_x_pb=" + spanish(Decimal(m.group(1)), 1),
                           criterion["why"] or "")  # the product, in Spanish format
        rows.append([clean(criterion["label"]), _verdict_text(criterion),
                     "; ".join(shown) or NO_VALUE, clean(reasons.explain_graham(why)) or NO_VALUE,
                     _years_text(criterion["years"])])
    extra = [f"Superados {result['passed']} de {result['of']}; cubiertos {result['covered']}; "
             f"no superados {result['failed']}; desconocidos {result['unknown']}"]
    if skipped := result.get("not_applicable"):
        extra = [f"{extra[0]}; no aplicables {skipped}"]
    lag = result.get("xbrl_lag")
    if price_valued or lag:  # PER and P/B rest on the stored price: say how it was obtained
        price = result.get("price") or {}
        quote = {"price_date": (price.get("detail") or {}).get("price_date")}
        extra = [*_price_line({"market": {"price": price, "quote": quote}, "xbrl_lag": lag}, []),
                 *extra]
    return table("graham", "Criterios defensivos de Graham",
                 ["Criterio", "Resultado", "Cifras", "Motivo", "Años"], rows, notes, extra,
                 text_columns=(1, 2, 3, 4))


COMPARE_KINDS = {"net_debt_ebit": "net_times", "interest_cover": "times", "current_ratio": "times",
                 "per": "times", "ev_ebit": "times", "price_book": "times"}  # the rest: pct


COMPARE_YIELD_ROWS = ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
                      "fcf_normalised_yield_conservative")
COMPARE_EV_ROWS = ("ev_ebit", *COMPARE_YIELD_ROWS)
COMPARE_AMOUNTS = {"net_debt": "net_millions"}  # a negative net debt is net cash


def _window_cell(text: str, row: dict[str, Any], cell: dict[str, Any] | None) -> str:
    """The figure of a window row followed by the years that company actually used: the label of a
    row cannot say it, because each column can have used a different number."""
    if cell is None or cell.get("value") is None:
        return text
    return f"{text} {window_label('', row['window'], cell).strip()}"


def _compare_lines(result: dict[str, Any]) -> list[str]:
    """For each company, the date of its quote and, for each balance sheet date, the EV-based rows
    built on it with the lag between that date and the quote."""
    ev_rows = [row for row in result["rows"] if row["id"] in COMPARE_EV_ROWS]
    quotes = [f"Cotización de {clean(c['name'])}: {clean(c['quote']['price_date'])}"
              for c in result["companies"] if (c.get("quote") or {}).get("price_date")]
    balances = []
    for i, company in enumerate(result["companies"]):
        balances += [f"{clean(company['name'])}: {line}" for line in _balance_lines(
            (row["label"], row["values"][i]) for row in ev_rows)]
    funds = [clean(c["name"]) for c in result["companies"] if c.get("client_funds")]
    lines = [*quotes, *balances]
    return [*lines, COMPARE_FUNDS_LINE.format(names=", ".join(funds))] if funds else lines


def _not_covered(reason: str) -> str:
    """Why a peer is not in the comparison, in the words of ``valor.reasons``. The command that solves it
    stays in the answer of ``compare``: it is not printed."""
    return clean(reasons.cell_sentence(reason))


def compare_tables(result: dict[str, Any]) -> dict[str, str]:
    companies = result["companies"]
    heads = [f"{clean(c['name'])} ({c['period_end']}; {years_text(c['years_with_data'])})"
             for c in companies]
    rows = [_compare_row(result, row) for row in result["rows"]]
    extra = [*_compare_lines(result),
             *(f"No cubierta: {clean(skipped['company'])} ({_not_covered(skipped['reason'])})"
               for skipped in result["not_covered"])]
    return paged("compare", "Competencia (importes en millones de euros)", ["Cifra", *heads], rows,
                 extra)


def _compare_row(result: dict[str, Any], row: dict[str, Any]) -> Row:
    companies = result["companies"]

    def build(notes: Notes) -> list[str]:
        kind = (COMPARE_AMOUNTS.get(row["id"], "millions") if row["kind"] == "amount"
                else COMPARE_KINDS.get(row["id"], "pct"))
        shown = []
        for company, cell in zip(companies, row["values"], strict=True):
            text = figure(cell, kind, notes)
            if row.get("window"):
                text = _window_cell(text, row, cell)
            elif row["id"] == "per" and company.get("last_fiscal_year") and cell.get("value") is not None:
                text += f" (BPA FY{company['last_fiscal_year']})"  # spec: PER "on EPS FY<year>"
            elif row["id"] in COMPARE_YIELD_ROWS and cell.get("value") is not None:
                year = (cell.get("detail") or {}).get("fiscal_year")
                text += f" (ejercicio {year})" if year else ""
            shown.append(text)
        return [row["label"], *shown]
    return build


def restrict_years(accounts: dict[str, Any], years: Iterable[int | str]) -> dict[str, Any]:
    """The accounts cut to the given fiscal years, so that the accounts tables and the metrics
    tables of one report have the same columns: a year that only appears as a comparative figure
    of the next report has accounts but no metrics (``Grid.years`` leaves it out)."""
    keep = {str(y) for y in years}
    return {**accounts,
            "fiscal_years": [y for y in accounts["fiscal_years"] if str(y) in keep],
            "lines": [{**line, "values": {y: v for y, v in line["values"].items() if y in keep}}
                      for line in accounts["lines"]]}


BRIDGE_LABELS = (
    ("net_profit", "Beneficio neto consolidado"), ("da", "Amortizaciones y depreciaciones"),
    ("impairments", "Deterioros"), ("disposal_gains", "Plusvalías por ventas"),
    ("discontinued_ops", "Operaciones interrumpidas"), ("associates", "Asociadas"),
    ("lease_principal", "Principal de arrendamientos"), ("capex", "Capex de mantenimiento"),
    ("result", "FCF normalizado"))
NOT_TAGGED_TEXT = "no etiquetado"
OPERATING_LEASES_TEXT = ("arrendamientos operativos (US GAAP): su coste ya resta en el beneficio y no hay "
                         "principal que quitar")
WHOLE_CAPEX_TEXT = "este año, todo el capex"  # the capex row of a year whose figure is a whole-capex twin
WHOLE_CAPEX_WHICH = ("fcf_normalised_total_capex", "fcf_normalised_total_capex_before_leases")
WHICH_TEXT = "este año la cifra es «{name}»: las anteriores de la lista no tienen cifra"
BRIDGE_TEXT = (
    "El FCF normalizado parte del beneficio contable y se fía de él: no corrige provisiones, cambios de"
    " valor razonable, reestructuraciones ni rebajas de existencias o de clientes, ni el efecto fiscal "
    "de lo que quita (un deterioro deducible deja su ahorro fiscal en la cifra). Solo quita lo que la "
    "empresa etiqueta con un concepto estándar: una plusvalía sin esa etiqueta se queda dentro. Va "
    "después de intereses y se compara con un valor de empresa neto de deuda y de caja: con deuda la "
    "rentabilidad sale algo más baja que sin ella, y con caja neta algo más alta, porque cuenta "
    "intereses de una caja ya descontada. El capex de mantenimiento es una estimación. El contraste es "
    "el FCF de caja, del estado de flujos de efectivo. Cada fila lleva el signo con el que entra en la "
    "suma: una plusvalía resta y una pérdida por una venta suma.")


BRIDGE_NOTES = ("impairments_inside_da", "leases_inside_debt")  # the engine's own zeros: said under the table


def _bridge_row(label: str, key: str, cells: Sequence[dict[str, Any] | None],
                whole_capex: Sequence[bool] = (), us_gaap: bool = False) -> Row:
    def row(notes: Notes) -> list[str]:
        texts = []
        for i, cell in enumerate(cells):
            value = None if cell is None else cell.get("value")
            cell_notes = [] if cell is None else cell.get("notes", ())
            if key != "result" and value is not None and Decimal(str(value)) == 0 and any(
                    str(n).startswith(ASSUMED_ZERO) for n in cell_notes):
                text = NOT_TAGGED_TEXT  # the filer tags nothing of it: a zero put in, not a zero found
                if NO_PRINCIPAL in cell_notes:
                    text += f" [{notes.ref(NO_PRINCIPAL_TEXT)}]"
                elif key == "lease_principal" and us_gaap:  # operating leases only: nothing to take out
                    text += f" [{notes.ref(OPERATING_LEASES_TEXT)}]"
                texts.append(text)
                continue
            shown = cell
            if key == "result" and cell is not None:  # the rows above already say which terms are untagged
                shown = {**cell, "notes": [n for n in cell_notes if not str(n).startswith(ASSUMED_ZERO)]}
            text = figure(shown, "millions", notes)
            for code in BRIDGE_NOTES:
                if code in cell_notes:
                    text += f" [{notes.reason(code)}]"
            if key == "capex" and value is not None and i < len(whole_capex) and whole_capex[i]:
                text += f" [{notes.ref(WHOLE_CAPEX_TEXT)}]"
            which = ((cell or {}).get("detail") or {}).get("which")
            if key == "result" and value is not None and which and which != "fcf_normalised":
                text += f" [{notes.ref(WHICH_TEXT.format(name=name_es(which)))}]"
            texts.append(text)
        return [label, *texts]

    return row


def bridge_tables(analysis: dict[str, Any]) -> dict[str, str]:
    """The annex table that follows the normalised FCF from the profit, year by year, and the fixed text of
    what the engine cannot see. Nothing when the analysis has no bridge."""
    group = (analysis.get("series") or {}).get("fcf_bridge")
    if not group or all(ruled_row(by_year.values()) for by_year in group.values()):
        return {}
    years = [str(y) for y in analysis["fiscal_years"]]
    whole = [((group["result"].get(y) or {}).get("detail") or {}).get("which") in WHOLE_CAPEX_WHICH
             for y in years]  # the capex of the figure the year prints is the whole capex
    us_gaap = (analysis.get("basis") or {}).get("standard") == "us-gaap"  # no default: absent is not US
    rows = [_bridge_row(label, key, [group[key].get(y) for y in years], whole, us_gaap)
            for key, label in BRIDGE_LABELS]
    unit = f"millones de {analysis['currency']}"
    return paged("fcf_bridge", f"Del beneficio al FCF normalizado ({unit})", ["Término", *years], rows,
                 [BRIDGE_TEXT], first_year=first_stored_year(analysis))


def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None,
                  overrides: Sequence[dict[str, Any]] = ()) -> dict[str, str]:
    """Every table of the report by name, in report order."""
    built: dict[str, str] = {"summary_figures": summary_figures(analysis),
                             **accounts_tables(accounts), **metrics_tables(analysis),
                             **ffo_tables(analysis), **old_standard_tables(analysis),
                             **printed_tables(analysis),
                             **price_discount_tables(analysis), **parts_tables(analysis),
                             **bridge_tables(analysis), "metrics_stability": stability_table(analysis),
                             **market_tables(analysis),
                             **latest_tables(latest),
                             **latest_market_tables(latest, analysis),
                             "graham": graham_table(graham)}
    built.update(restatements_tables(accounts))
    built.update(overrides_tables(overrides, property_company=bool(analysis.get(REAL_ESTATE))))
    built.update(unknowns_tables(analysis, accounts, graham, latest))
    if comparison is not None:
        built.update(compare_tables(comparison))
    built = named_by_kind(built, analysis)
    if analysis.get(BANK_BLOCK):
        built = {name: text.replace(f"por regla, {BANK_BY_RULE[0]}", f"por regla, {BANK_BY_RULE[1]}")
                 for name, text in built.items()}
    rank = {base: i for i, base in enumerate(TABLE_ORDER)}
    return dict(sorted(built.items(), key=lambda item: rank[table_base(item[0])]))


# ---- the sources a note may cite (the run file's, Plan 4) -----------------------------------------

SOURCE_KIND = {"sec_filing": "informe SEC", "esef_report": "informe ESEF", "html": "web", "pdf": "PDF web",
               "pdf_report": "informe PDF"}
SOURCES_WRAP = 30


def _host_of(url: str | None) -> str:
    from urllib.parse import urlsplit  # only here: the rest of the module needs no URL

    try:
        host = (urlsplit(url or "").hostname or "").lower()
    except ValueError:  # an address that does not parse is never shown as it was written
        return NO_VALUE
    return host[4:] if host.startswith("www.") else host or NO_VALUE


def _age(entry: dict[str, Any]) -> str:
    if entry.get("stale") is True:
        return "más de 3 años"
    if entry.get("stale") is None:
        return "sin fecha"
    return "reciente"


def _document_row(d: dict[str, Any]) -> Row:
    kind = SOURCE_KIND.get(d.get("kind"), cell_text(d.get("kind") or NO_VALUE))
    # a filing whose text is not on disk cannot be quoted: the table does not call it citable
    age = "texto no guardado" if "text_sha256" in d and d["text_sha256"] is None else "oficial"
    return lambda notes: [cell_text(d["id"]), "A", kind,
                          cell_text(_host_of(d.get("address") or d.get("url"))),
                          cell_text(d.get("filed") or NO_VALUE),
                          cell_text(d.get("fetched_on") or NO_VALUE), age]


def _snapshot_row(s: dict[str, Any]) -> Row:
    hosts = list(dict.fromkeys(_host_of(u) for u in s.get("urls") or [s.get("url")]))
    return lambda notes: [cell_text(s["id"]), cell_text(s.get("tier") or NO_VALUE),
                          SOURCE_KIND.get(s.get("kind"), "web"), cell_text("; ".join(hosts)),
                          cell_text(s.get("published") or "sin fecha"),
                          cell_text(s.get("fetched_on") or NO_VALUE), _age(s)]


def sources_tables(documents: Sequence[dict[str, Any]],
                   snapshots: Sequence[dict[str, Any]]) -> dict[str, str]:
    """Every source a note may cite, with its tier (spec: "Source tiers, shown with every citation"): a
    citation names the id, and this table says what the id is, its tier, its date and whether it is
    older than three years. A stored filing is tier A. Nothing if the run has no source at all."""
    rows = [*map(_document_row, documents), *map(_snapshot_row, snapshots)]
    if not rows:
        return {}
    extra = ["Niveles: A oficial (informes, reguladores, tribunales, registros); B la empresa, sin auditar; "
             "C independiente; D voz de clientes y empleados, opinión y nunca un hecho. Una cita "
             "[cita: <id>, <lugar>] se lee con esta tabla"]
    if any(d.get("kind") == "pdf_report" for d in documents):
        extra.append("«Descargada» de un informe PDF es la fecha de su importación y su dirección es la que "
                     "se declaró al importarlo")
    return paged("sources", "Fuentes citables",
                 ["Id", "Nivel", "Tipo", "Dirección", "Publicada", "Descargada", "Antigüedad"],
                 rows, extra, text_columns=range(1, 7), wrap=SOURCES_WRAP)


# ---- who the company is and where its figures come from: the Ficha (Plan 5) -----------------------

STANDARD_NAME = {"us-gaap": "US GAAP", "ifrs-full": "NIIF (IFRS)"}
SOURCE_NAME = {"sec_xbrl": "SEC (XBRL de los informes anuales)",
               "esef_xbrl": "ESEF/UKSEF (filings.xbrl.org)", "pdf": "informe PDF"}


NOT_LOOKED_TEXT = {"not_compared": "no comparada", "other_layout": "otro diseño",
                   "esef_year": "año del informe ESEF"}
PDF_STATE_TEXT = (("pdf_checked", "comprobados (P)"), ("pdf_checked_partial", "parciales (P½)"),
                  ("pdf_single", "únicos (P¹)"))


def _by_line(entries: Sequence[dict[str, Any]]) -> str:
    """``Línea 2016-2017, Otra 2018``: the years of each line as runs (a gap between them is never hidden)."""
    years: dict[str, list[int]] = {}
    for e in entries:
        years.setdefault(label_es(e["line_item"], e["line_item"]), []).append(int(e["fiscal_year"]))
    return ", ".join(f"{label} {year_ranges(found)}" for label, found in sorted(years.items()))


def _carve_out_rows(years: Sequence[int]) -> tuple[list[list[str]], list[str]]:
    """The row and the note of the years of combined (carve-out) statements, from either path."""
    if not years:
        return [], []
    return ([["Años con carve-out", year_ranges(years)]],
            ["carve-out: cuentas combinadas de un negocio segregado, marca C en sus cifras"])


# Why ``pdf.merge`` left a year of a PDF out, which it writes in English, in the Spanish of the report.
PDF_WHY_ES = (
    (r"mislabelled: a period that ends on (\S+) is fiscal year (\d+), not (\d+)",
     r"mal etiquetado: un periodo que termina el \1 es del ejercicio \2, no de \3"),
    (r"no figure with a value in the PDF", "el PDF no da ninguna cifra con valor"),
    (r"the primary's labels collide there",
     "dos ejercicios de la fuente principal caen ahí en la misma etiqueta"),
    (r"the primary's currency is not one, so no currency can be matched; never converted",
     "la fuente principal no tiene una sola moneda con la que comparar; nunca se convierten"),
    (r"another currency: (.+), not (\w+); never converted",
     r"cifras en otra moneda (\1, no \2); nunca se convierten"),
    (r"figures in more than one currency", "cifras en más de una moneda"),
    (r"the primary's currency of the year is not one: none",
     "la fuente principal no tiene una sola moneda ese año: ninguna"),
    (r"the primary's currency of the year is not one: (.+)",
     r"la fuente principal no tiene una sola moneda ese año: \1"),
    (r"another currency: (.+), not (\w+)", r"cifras en otra moneda (\1, no \2)"),
    (r"another period end", "otra fecha de cierre"),
)


def pdf_why(why: str) -> str:
    """The sentence of a left-out year's ``why``; one the engine adds later prints as unknown."""
    return next((found.expand(said) for pattern, said in PDF_WHY_ES if (found := re.fullmatch(pattern, why))),
                reasons.UNTRANSLATED.format(code=why))


def _pdf_ficha(pdf: dict[str, Any], carve_out: Sequence[int] = ()) -> tuple[list[list[str]], list[str]]:
    """The rows and notes the Ficha adds for the figures read from PDF reports: the years by state,
    what check 3 did not look at, and the rulings of the merge that a reader needs to weigh them. A row
    with nothing to say is not there."""
    rows: list[list[str]] = []
    extra: list[str] = []
    states = "; ".join(f"{text}: {year_ranges(pdf['years'][key])}" for key, text in PDF_STATE_TEXT
                       if pdf.get("years", {}).get(key))
    if states:
        rows.append(["Años en PDF por estado", states])
    if overlap := pdf.get("esef_overlap"):
        rows.append(["Solapamiento con ESEF", f"{overlap['year']}, "
                                              f"{'directo' if overlap['direct'] else 'por diseño'}"])
        extra.append("una pasada del solapamiento con ESEF avala directamente un solo año; los demás "
                     "años de su diseño lo heredan")
    looked = "; ".join(f"{NOT_LOOKED_TEXT[why]}: {_by_line(found)}"
                       for why in NOT_LOOKED_TEXT
                       if (found := [e for e in pdf.get("not_looked", ()) if e["why"] == why]))
    if looked:
        rows.append(["Cifras que la comparación con ESEF no miró", looked])
    carve_rows, carve_extra = _carve_out_rows(carve_out)
    rows += carve_rows
    extra += carve_extra
    if pdf.get("short_periods"):
        rows.append(["Periodos cortos fuera de la serie",
                     "; ".join(f"{s['fiscal_year']}: {s['months']} meses" for s in pdf["short_periods"])])
        extra.append("un periodo corto (año de transición) no entra en la serie, en las medias ni en un "
                     "relleno, y no se anualiza")
    left_out = [e for e in pdf.get("left_out", ()) if e.get("why") != "short_period"]
    if left_out:
        rows.append(["Años de PDF dejados fuera", "; ".join(
            f"{e['fiscal_year']}: {clean(pdf_why(str(e['why'])))}"
            + (f" ({label_es(e['line_item'], e['line_item'])})" if e.get("line_item") else "")
            for e in left_out)])
    filled = pdf.get("filled") or {}
    for key, name in (
            ("note_only", "Huecos de cifras que ESEF solo da en las notas, rellenados desde el PDF"),
            ("comparative", "Huecos de un año solo comparativo rellenados desde el PDF")):
        if filled.get(key):
            rows.append([name, _by_line(filled[key])])
    if pdf.get("derived"):
        extra.append("las líneas derivadas (total pasivo, beneficio bruto, beneficio neto, deuda a corto "
                     "plazo) de un año PDF llevan el estado de su entrada más débil y la nota «calculada»")
    if pdf.get("check2_is_check3"):
        years = year_ranges(pdf["check2_is_check3"])
        extra.append(f"en {years}, último año anterior a ESEF, la comprobación con el informe siguiente y la "
                     "comprobación con ESEF son una sola comparación: el comparativo del primer informe ESEF")
    if pdf.get("interim"):
        extra.append("un informe intermedio se avala solo por su comparativo del año anterior: no pasa de "
                     "P½; los doce meses que mezclan piezas de ESEF y de PDF lo dicen")
    extra.append("una fila de PDF solo da una línea del estado que su tabla presenta (balance, cuenta de "
                 "resultados o flujo de caja); solo pasan de un estado a otro la depreciación y amortización "
                 "de una cuenta de resultados por naturaleza y el beneficio con que abre el flujo de caja; "
                 "una fila de una nota solo da ciertas líneas, las que una nota imprime, y el total de "
                 "depreciación y amortización de una nota solo vale si casa con el del estado o con la cifra "
                 "oficial")
    return rows, extra


CONCEPT_ROWS = 5  # the concept changes the Ficha details; the others are only named
ALSO_ROWS = 3  # the lines with another measure the Ficha details; the others are only named
YEARS_PER_ROW = 2  # the years a Ficha row details (the latest); the older ones are counted, not listed


ALSO_ITEMS = 1  # the year-concept-value entries an also-reported row details (the latest)


def _latest_years(by_year: dict[Any, Any]) -> tuple[list[Any], list[str]]:
    """The latest ``YEARS_PER_ROW`` years of a row, and ``… y N años más`` for the rest (never for one: a
    year that would fold alone is shown): a row that lists every year of the history is taller than a page
    when the table has several of them."""
    years = sorted(by_year)
    if len(years) <= YEARS_PER_ROW + 1:
        return years, []
    older = years[:-YEARS_PER_ROW]
    return years[-YEARS_PER_ROW:], [f"… y {len(older)} años más"]


def _also_reported_rows(also: dict[str, Any], currency: str | None) -> list[list[str]]:
    """One row per line whose filing tags another measure of it that the figure does not use: the
    year, the other concept and the value the engine holds, in the format of the metrics tables. Past the
    cap (two or more lines left) the rest are named: the table is not paged."""
    lines = list(also.items())
    if len(lines) > ALSO_ROWS + 1:
        hidden = [label_es(line, line).lower() for line, _ in lines[ALSO_ROWS:]]
        lines = lines[:ALSO_ROWS]
    else:
        hidden = []
    rows = []
    for line, found in lines:
        kind = UNIT_KIND[found["unit"]]
        scale, places, _ = KINDS[kind]
        unit = (f" M {currency}" if currency else " M") if kind == "millions" else ""
        if found["unit"] == "shares":
            unit = " M"
        texts: list[str] = []
        for item in sorted(found["items"], key=lambda i: (i["year"], i["concept"])):
            number = ("" if item["value"] is None  # the basis is unknown: no value, never a guess
                      else f" {spanish(Decimal(str(item['value'])) / scale, places)}{unit}")
            name = cell_text(item["concept"])
            texts.append(f"{item['year']}: {name}{number}")
        if len(texts) > ALSO_ITEMS + 1:  # a row is as tall as its entries: the latest, the rest counted
            texts = [*texts[-ALSO_ITEMS:], f"… y {len(texts) - ALSO_ITEMS} cifras más"]
        rows.append([f"Otra medida etiquetada, no usada: {label_es(line, line).lower()}", "; ".join(texts)])
    if hidden:
        rows.append(["Otra medida etiquetada, no usada",
                     f"… y {len(hidden)} líneas más con otra medida etiquetada: {'; '.join(hidden)}"])
    return rows


def _million_text(amount: Any, currency: str | None) -> str:
    """«12,3 M EUR» as the other Ficha rows print an amount; «—» for a figure the engine does not hold."""
    if amount is None:
        return NO_VALUE
    return f"{spanish(Decimal(str(amount)) / MILLION, 1)} M{f' {currency}' if currency else ''}"


def _cash_rows(identity: dict[str, Any]) -> list[list[str]]:
    """The client funds with their obligations (a row only when the company has either), and the lines the
    headline EV subtracts as cash (the engine's own list, ``ev_cash_lines``) with the latest amount of
    each; the closing sentence about client funds only when the company has them (spec: the Ficha shows
    both amounts and lists which lines were subtracted)."""
    currency = identity.get("currency")
    rows: list[list[str]] = []
    funds = identity.get("client_funds")
    if funds:
        rows.append([f"Fondos de clientes y efectivo restringido, {funds['year']}",
                     "; ".join(f"{label_es(line, line)}: {_million_text(amount, currency)}"
                               for line, amount in funds["lines"])])
    cash = identity.get("ev_cash")
    if cash:
        # an untagged line the EV counts as 0 and a gap that stops the EV are opposite cases: said apart
        text = "; ".join(f"{label_es(line, line)}: " + (
            _million_text(amount, currency) if how is None
            else "sin cifra, cuenta 0" if how == "assumed_zero" else f"{NO_VALUE} (el VE no se calcula)")
            for line, amount, how in cash["lines"])
        if funds:
            text += (". Los fondos de clientes restringidos no se restan; la caja ligada al float sin "
                     "restricción no se separa, así que la caja restada puede incluirla")
        if own := identity.get("own_cash"):
            text += (f". Caja propia registrada: {_million_text(own['amount'], currency)} (informe anual, "
                     f"PDF p. {own['pdf_page']}; leída por el analista, juicio J)")
        rows.append([f"Restado del VE como caja, {cash['year']}", text])
    return rows


HOLDING_AS_GENERAL = ("Las participaciones son, o pueden ser, el {share} del activo; se analiza como una "
                      "empresa corriente: {reason}")


def _kind_rows(kind: Kind | None) -> list[list[str]]:
    """The kind of the company, when it is not an ordinary one or a person answered it; a judgement (J) in
    the second case (spec of real estate, B3)."""
    if kind is None or (kind_spec(kind.kind).plain and not kind.set_by_hand):
        return []
    names = [reasons.KIND_NAMES_ES[found] for found in (kind.kind, kind.also) if found]
    said = " y ".join(names)
    if kind.set_by_hand:
        said += f" J (respondido a mano: {cell_text(kind.set_by_hand['reason'])})"
        for entry in kind.set_by_hand.get("looked_at", ()):
            what = "; ".join(item["what"] for item in entry["items"])
            said += f"; comprobado a mano: {cell_text(entry['reason'])} ({entry['at']}: {cell_text(what)})"
    return [["Tipo de empresa", said]]


def identity_tables(identity: dict[str, Any], kind: Kind | None = None) -> dict[str, str]:
    """The identifiers of the company (decision 0008 left ISIN and LEI to Plan 5) and the source of
    every year: the primary one, the cross-check and what their comparison gave. Digits here are the
    engine's, in a table ``check-note`` compares byte for byte, never typed in the prose."""
    def code(key: str) -> str:
        return cell_text(identity.get(key) or NO_VALUE)

    years = identity.get("years") or {}
    by_source = "; ".join(f"{SOURCE_NAME.get(source, source)}: {year_ranges(found)}"
                          for source, found in sorted(years.items()) if found) or NO_VALUE
    rows = [["Norma contable", STANDARD_NAME.get(identity.get("standard") or "", NO_VALUE)],
            *_kind_rows(kind),
            ["LEI", code("lei")], ["ISIN", code("isin")], ["CIK", code("cik")],
            ["Código de sector", code("sector_code")], ["Datos descargados", code("fetched_on")],
            ["Fuente principal", SOURCE_NAME.get(identity.get("source") or "", NO_VALUE)]]
    check = identity.get("cross_check")
    if check:
        summary = check.get("summary") or {}
        rows += [["Fuente de contraste", f"{SOURCE_NAME.get(check['source'], check['source'])}, "
                                         f"{cell_text(check['company_id'])}"],
                 ["Contraste", f"{len(summary.get('compared_years', []))} años comparados, "
                               f"{summary.get('agreed', 0)} cifras iguales, "
                               f"{len(summary.get('conflicts', []))} en conflicto"]]
    else:
        rows.append(["Fuente de contraste", NO_VALUE])
    rows.append(["Años por fuente", by_source])
    changes = list((identity.get("concept_changes") or {}).items())
    # a long table splits across pages: past the cap the rest (two or more) are named, not detailed
    if len(changes) > CONCEPT_ROWS + 1:
        hidden = [label_es(line, line).lower() for line, _ in changes[CONCEPT_ROWS:]]
        changes = changes[:CONCEPT_ROWS]
    else:
        hidden = []
    for line, by_year in changes:
        shown, older = _latest_years(by_year)
        concepts: dict[str, list[int]] = {}
        for year in shown:
            concepts.setdefault(by_year[year], []).append(year)
        rows.append([f"Concepto por año: {label_es(line, line).lower()}",
                     "; ".join([*(f"{year_ranges(found)}: {cell_text(concept)}"
                                  for concept, found in sorted(concepts.items(), key=lambda c: min(c[1]))),
                                *older])])
    if hidden:
        rows.append(["Concepto por año", f"… y {len(hidden)} métricas más con cambio de concepto: "
                                          f"{'; '.join(hidden)}"])
    rows += _also_reported_rows(identity.get("also_reported") or {}, identity.get("currency"))
    rows += _cash_rows(identity)
    if identity.get("discontinued"):
        unit = f" M {identity['currency']}" if identity.get("currency") else " M"
        rows.append(["Años con actividades interrumpidas",
                     "; ".join(f"{year}: {spanish(amount / MILLION, 1)}{unit}"
                               for year, amount in sorted(identity["discontinued"].items()))])
    extra = (["Una cifra en conflicto entre las dos fuentes sale «—» con sus dos valores en su nota"]
             if check else [])
    if kind is not None and kind_spec(kind.kind).plain and kind.set_by_hand and "stakes" in kind.evidence:
        extra.append(HOLDING_AS_GENERAL.format(share=reasons.percent_of_share(kind.evidence["stakes"]),
                                               reason=cell_text(kind.set_by_hand["reason"])))
    # always: the absence of the row is when the reader needs it, the engine says nothing of a year
    # whose line is not tagged
    extra.append("El motor solo ve las actividades interrumpidas que la empresa etiqueta en su "
                 "cuenta de resultados")
    carve_years = sorted({*identity.get("esef_carve_out", ()),
                          *(identity.get("pdf") or {}).get("carve_out", ())})
    if identity.get("pdf"):
        pdf_rows, pdf_extra = _pdf_ficha(identity["pdf"], carve_years)
        rows += pdf_rows
        extra += pdf_extra
    else:
        carve_rows, carve_extra = _carve_out_rows(carve_years)
        rows += carve_rows
        extra += carve_extra
    return {"identity": table("identity", "Identificación y fuentes de las cifras", ["Dato", "Valor"], rows,
                              Notes(), extra, text_columns=(1,))}


def with_sources(tables: dict[str, str], documents: Sequence[dict[str, Any]],
                 snapshots: Sequence[dict[str, Any]]) -> dict[str, str]:
    """The tables of a run with its ``sources`` made again (the old parts dropped), in run order."""
    kept = {name: block for name, block in tables.items() if table_base(name) != "sources"}
    kept.update(sources_tables(documents, snapshots))
    rank = {base: i for i, base in enumerate(RUN_ORDER)}
    return dict(sorted(kept.items(), key=lambda item: rank.get(table_base(item[0]), len(rank))))


# ---- what the engine does not know: the first part of «Lo que no sé» (Plan 4) ---------------------

UNKNOWNS_WRAP = 20  # characters of a cell per printed line: a list of figures wraps in a narrow column


def _explained(code: str, texts: tuple[tuple[str, str], ...]) -> str | None:
    return next((text for prefix, text in texts if code.startswith(prefix)), None)


COVERED_TEXT = "criterio cubierto, no superado: cumple en los años que hay y el criterio pide más"
STABILITY_PARTS = (("stdev", "desviación típica"), ("min", "mínimo"), ("max", "máximo"))
LEFT_OUT_YEAR = re.compile(r"^left_out:(\d{4})$")
MISSING_MEASURE = re.compile(r"measure_not_recorded:([a-z0-9_]+)")
MISSING_MEASURE_ES = "falta «{name}», sin copiar del informe anual"
MISSING_MEASURES_ES = "faltan {names}, sin copiar del informe anual"
BROKEN_PICTURE = re.compile(r"image_anchor_broken:[a-z0-9_]+")


def _not_copied(key: str, named: str, not_recorded: Sequence[str]) -> str:
    """Every figure the row ``key`` of the discount takes that was not copied; ``named``, the one of its
    reason, for a run stored without the list."""
    missing = [name for name in not_recorded
               if not (name == "net_initial_yield" and key == "paid_over_property")]
    if len(missing) < 2:
        return MISSING_MEASURE_ES.format(name=name_es(named))
    *first, last = [f"«{name_es(name)}»" for name in missing]
    return MISSING_MEASURES_ES.format(names=f"{', '.join(first)} y {last}")


def _read_yields(yields: dict[str, Any], last: int | str | None, suffix: str,
                 read: Callable[[str, str | None, dict[str, Any] | None], None]) -> None:
    """Read the yields the note holds, one label each. The two ends of a range that are gaps for the same
    reason are one label (the yield's, then «: rango»), not two that say the same."""
    drawn = note_yields(yields)

    def paired_gap(key: str, side: str, other: str) -> bool:
        mate = drawn.get(key.removesuffix(side) + other)
        return (mate is not None and not has_value(mate) and not has_value(drawn[key])
                and str(mate.get("reason")) == str(drawn[key].get("reason")))

    for key, cell in drawn.items():
        if key.endswith("_range_high") and paired_gap(key, "_range_high", "_range_low"):
            continue  # said with its low end
        if key.endswith("_range_low") and paired_gap(key, "_range_low", "_range_high"):
            base = key.removesuffix("_range_low")
            read(f"{_yield_label(base, drawn.get(base), last)}: rango{suffix}", None, cell)
            continue
        read(_yield_label(key, cell, last) + suffix, None, cell)


def unknowns_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any] | None = None,
                    latest: dict[str, Any] | None = None) -> dict[str, str]:
    """Every figure of the report the engine could not give or gave by a rule it applied for the
    reader: the accounts and the metrics, the stability, the price-dependent ratios, the criteria of
    Graham (unknown or only covered) and the latest period. A figure without a value for a reason other
    than a plain absence, and every note of judgement on a figure that has one, grouped by figure and
    explanation with the years they touch. It is what the engine does not know or decided by rule; the
    note adds below it what the analysis does not know. Nothing if there is nothing to say."""
    found: dict[tuple[str, str], list[str]] = {}  # label and explanation: the years they touch

    def add(label: str, key: str | None, text: str) -> None:
        years = found.setdefault((label, text), [])
        if key is not None and key not in years:
            years.append(key)

    def read(label: str, key: str | None, cell: dict[str, Any] | None) -> None:
        if cell is None:
            return
        if cell.get("value") is None:
            reason = str(cell.get("reason") or "not_computed")
            if reason not in PLAIN_ABSENCE:
                add(label, key, _explained(reason, GAP_TEXT) or "sin valor")
            return
        for note in cell.get("notes", ()):
            if text := reasons.judgement_sentence(str(note)) or _explained(str(note), JUDGEMENT_TEXT):
                left_out = LEFT_OUT_YEAR.match(str(note))
                add(label, key or (left_out[1] if left_out else None), text)

    for line in accounts.get("lines", []):
        for year in sorted(line["values"], key=int):
            read(line["label"], year, line["values"][year])
    for name, _, group, rows, series in metric_groups(analysis):
        shown = [str(y) for y in analysis.get("fiscal_years", ())]
        for key, label, _ in with_backup(analysis, name, group, shown, with_basis(analysis, group, rows)):
            for year, cell in sorted((series.get(key) or {}).items()):
                read(label, year, cell)
    for key, label, _ in PROPERTY_MARKET_ROWS if analysis.get(REAL_ESTATE) else ():
        read(label, None, analysis[REAL_ESTATE]["market"][key])
    if ffo := (analysis.get(REAL_ESTATE) or {}).get("ffo"):
        labels = ffo_rows(analysis[REAL_ESTATE]["mixed"])
        for year in ffo["years"]:
            for key, label in FFO_TERM_ROWS:  # a term says only what is missing of it
                cell = (ffo["series"].get(key) or {}).get(year)
                if not has_value(cell):
                    read(label, year, cell)
            read(labels["ffo"][0], year, ffo["series"]["ffo"][year])
        for key, label, _ in FFO_MULTIPLES:
            read(label, None, ffo["market"].get(key))
    discount = (analysis.get(REAL_ESTATE) or {}).get("discount") or {}
    for key, label, _ in DISCOUNT_ROWS:
        if key not in DISCOUNT_FIGURES:
            continue
        cell = discount.get("cells", {}).get(key)
        # its reason ends in the figure that was not copied: named, not «a figure it is computed from»
        if missed := MISSING_MEASURE.search(str((cell or {}).get("reason") or "")):
            add(label, None, _not_copied(key, missed[1], discount.get("not_recorded") or []))
        elif broken := BROKEN_PICTURE.search(str((cell or {}).get("reason") or "")):
            add(label, None, _explained(broken[0], GAP_TEXT))
        else:
            read(label, None, cell)
    for name, windows in analysis.get("averages", {}).items():
        for window, cell in windows.items():
            read(f"{name.upper()} medio ({WINDOW_NOMINAL.get(window, window)})", None, cell)
    for key, label in STABILITY_ROWS:
        for part, part_label in STABILITY_PARTS:
            read(f"{label} ({part_label})", None, (analysis.get("stability", {}).get(key) or {}).get(part))
    last = (analysis.get("latest_balance") or {}).get("fiscal_year")
    market = analysis.get("market")
    funds = has_client_funds(analysis)
    whole = WHOLE_CASH if funds else ""  # as the market table
    if market:
        read("Precio", None, market.get("price"))
        read("Capitalización", None, market.get("market_cap"))
        read("Acciones", None, market.get("shares"))
        for key, cell in (market.get("ev") or {}).items():
            read(f"VE {EV_ES[key]}{whole}", None, cell)
        for key, label in (("per", "PER"), ("ev_ebit", f"VE / EBIT{whole}"),
                           ("price_book", "Precio / valor contable tangible" if analysis.get(BANK_BLOCK)
                            else "Precio / valor contable")):
            read(label, None, (market.get("ratios") or {}).get(key))
        _read_yields(market.get("yields") or {}, last, whole, read)
        own = market.get("own_cash") or {}
        read("Caja propia", None, own.get("cash"))
        for key, cell in (own.get("ev") or {}).items():
            read(f"VE {EV_ES[key]}{OWN_CASH_ONLY}", None, cell)
        read(f"VE / EBIT{OWN_CASH_ONLY}", None, (own.get("ratios") or {}).get("ev_ebit"))
        _read_yields(own.get("yields") or {}, last, OWN_CASH_ONLY, read)
    if latest and latest.get("available"):
        for name, title in (("quarter", "Trimestre"), ("year_to_date", "Acumulado")):
            for key, label, _ in LATEST_ROWS:
                for column in ("current", "prior", "change"):
                    read(f"{title}: {label}", None, ((latest.get(name) or {}).get("lines", {}).get(key)
                                                    or {}).get(column))
        for key, label, _ in LATEST_ROWS[:LTM_ROWS]:
            read(f"Últimos doce meses: {label}", None, latest["ltm"]["lines"].get(key))
        balance = latest.get("balance_sheet") or {}
        for key, label, _ in BALANCE_ROWS:
            label = _latest_label(label, key, funds, BALANCE_WHOLE)
            read(f"Balance intermedio: {label}", None,
                 balance.get(key) or (_gap(str(balance["reason"])) if balance.get("reason") else None))
        for key, label, _ in LATEST_MARKET_ROWS:
            label = _latest_label(label, key, funds, EV_BASED_LATEST)
            read(label if "últimos doce meses" in label else f"Últimos doce meses: {label}", None,
                 (latest.get("market") or {}).get(key))
    for criterion in (graham or {}).get("criteria", ()):
        if criterion["verdict"] != "unknown":
            continue
        label = f"Graham: {clean(criterion['label'])}"
        if (criterion.get("figures") or {}).get("holds_in_available_years") is True:
            text = COVERED_TEXT
        else:
            text = _explained(str(criterion.get("why") or "not_computed"), GAP_TEXT) or "sin valor"
        add(label, None, text)
        for year in criterion["years"]:
            add(label, str(year), text)
    if not found:
        return {}
    # one row per explanation and years: the figures that share both are named together
    grouped: dict[tuple[str, str], list[str]] = {}
    for (label, text), years in found.items():
        grouped.setdefault((text, year_ranges([int(y) for y in years])), []).append(label)
    rows: list[Row] = [
        lambda notes, text=text, years=years, labels=labels: [
            cell_text(text), cell_text("; ".join(labels)), years]
        for (text, years), labels in grouped.items()]
    extra = ["Lo que el motor no sabe o decidió por regla; lo que el análisis no sabe y lo que el "
             "interrogatorio rebajó van en las secciones 10 y 11 de la nota"]
    return paged("unknowns", "Lo que no sé: el motor", ["Por qué", "Cifras", "Años"], rows, extra,
                 text_columns=range(1, 3), wrap=UNKNOWNS_WRAP)
