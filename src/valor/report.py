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
from collections.abc import Collection, Iterable, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

MILLION = Decimal(1_000_000)
PERCENT = Decimal("0.01")  # a fraction is shown as a percentage by dividing by it
NO_VALUE = "—"

# ``restatements``, ``latest_*`` and ``compare`` exist only when there is something to show.
TABLE_ORDER = (
    "summary_figures", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
    "metrics_stability", "market", "latest_quarter", "latest_ytd", "latest_ltm", "graham",
    "compare")

ASC606_YEAR = 2018
ASC606_NOTE = ("ASC 606 (ingresos de contratos con clientes, 2018): los años cruzan esa adopción; "
               "las cifras de ingresos, y las que se calculan con ellas, pueden no ser comparables "
               "entre antes y después")
STDEV_NOTE = ("Desviación típica muestral (n − 1), no poblacional: de 3 a 10 ejercicios son una "
              "muestra de la historia de la empresa")
YEAR_IN_INPUT = re.compile(r"@(\d{4})")
# An enterprise value at or below zero: ``denominator<=0:<name of the EV>`` (or the same reason
# carried by a figure computed from it). The name of an EV has ``ev`` as a whole word of its own.
EV_NOT_POSITIVE = re.compile(r"denominator<=0:(?:[a-z]+_)*ev(?:_[a-z]+)*(?![a-z])")
# Reasons that say a year is not there, not why a whole line is: left out of the omitted-line note.
PLAIN_ABSENCE = ("not_tagged", "no_filing_for_year")


def spanish(value: Decimal, places: int) -> str:
    """1234567.891 with one place is ``1.234.567,9``: decimal comma, dot for thousands, ties up."""
    rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    sign = "-" if rounded < 0 else ""
    text = f"{abs(rounded):,.{places}f}"
    return sign + text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def crosses_asc606(years: Iterable[int]) -> bool:
    """True if the years start before ASC 606 (2018) and reach it; a window that starts in 2018
    is already all on the new basis. Only the visible warning: whether a company adjusted its
    figures is for the accounting-policy reading (Plan 4)."""
    found = list(years)
    return bool(found) and min(found) < ASC606_YEAR <= max(found)


def asc606_extra(years: Iterable[int]) -> list[str]:
    return [ASC606_NOTE] if crosses_asc606(years) else []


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
    "plain": (Decimal(1), 2, ""), "int": (Decimal(1), 0, "")}
UNIT_KIND = {"currency": "millions", "per_share": "plain", "shares": "millions"}


class Notes:
    """The numbered footnotes of one table: one per distinct reason, in order of appearance."""

    def __init__(self) -> None:
        self.items: list[str] = []

    def ref(self, reason: str | None) -> int:
        text = reason or "no_reason"
        if EV_NOT_POSITIVE.search(text):
            text += " (EV <= 0)"
        if text not in self.items:
            self.items.append(text)
        return self.items.index(text) + 1


def figure(cell: dict[str, Any] | None, kind: str, notes: Notes) -> str:
    """One cell: the number in Spanish format and its mark, or ``—`` and a footnote."""
    if cell is None or cell.get("value") is None:
        return f"{NO_VALUE} [{notes.ref(cell.get('reason') if cell else 'not_computed')}]"
    scale, places, suffix = KINDS[kind]
    return f"{spanish(Decimal(str(cell['value'])) / scale, places)}{suffix} {cell['mark']}"


def table(name: str, caption: str, header: Sequence[str], rows: Iterable[Sequence[str]],
          notes: Notes, extra: Sequence[str] = (), text_columns: Collection[int] = ()) -> str:
    """The first column and the ``text_columns`` (by index) are left-aligned (``---``); every
    other column holds figures and is right-aligned (``---:``)."""
    aligns = ["---" if i == 0 or i in text_columns else "---:" for i in range(len(header))]
    out = [f"<!-- valor-table:{name} -->", f"**{caption}**", "",
           "| " + " | ".join(header) + " |", "|" + "|".join(aligns) + "|"]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    if notes.items or extra:
        out.append("")
        out += [f"- [{i}] {text}" for i, text in enumerate(notes.items, start=1)]
        out += [f"- {text}" for text in extra]
    out.append(f"<!-- /valor-table:{name} -->")
    return "\n".join(out)


# ---- the summary figures ---------------------------------------------------------------------


def summary_figures(analysis: dict[str, Any]) -> str:
    last = str(analysis["latest_balance"]["fiscal_year"])
    series, market, avg = analysis["series"], analysis["market"], analysis["averages"]
    picks: list[tuple[str, str, dict[str, Any] | None]] = [
        ("ROCE medio (5 años)", "pct", avg["roce"]["last5"]),
        ("ROIC medio (5 años)", "pct", avg["roic"]["last5"]),
        ("Rentabilidad FCF sobre VE ajustado (5 años)", "pct",
         market["yields"].get("fcf_yield_adjusted_last5")),
        ("Rentabilidad FCF sobre VE conservador (5 años)", "pct",
         market["yields"].get("fcf_yield_conservative_last5")),
        ("Deuda financiera neta / EBIT", "times", series["solidity"]["net_debt_ebit"][last]),
        ("Cobertura de intereses", "times", series["solidity"]["interest_cover"][last]),
        ("Ventas, CAGR 10 años", "pct", series["growth"]["revenue_cagr10"][last]),
        ("BPA diluido, CAGR 10 años", "pct", series["growth"]["eps_diluted_cagr10"][last])]
    notes = Notes()
    rows = [[label, figure(cell, kind, notes)] for label, kind, cell in picks]
    years = set().union(*(cell_years(cell) for _, _, cell in picks))
    return table("summary_figures", f"Cifras clave (ejercicio {last})", ["Cifra", "Valor"], rows,
                 notes, asc606_extra(years))


# ---- the accounts and the metrics, line by years ---------------------------------------------

STATEMENTS = (("accounts_is", "is", "Cuenta de resultados"), ("accounts_bs", "bs", "Balance"),
              ("accounts_cf", "cf", "Flujo de caja"))


def _omitted_name(item: str, cells: Sequence[dict[str, Any] | None]) -> str:
    """The line named in the note of omitted lines; when the engine gave a reason other than a plain
    absence (an ambiguous concept, say) the reason goes with it, so the gap is not silent."""
    reasons = dict.fromkeys(c["reason"] for c in cells
                            if c and c.get("reason") and c["reason"] not in PLAIN_ABSENCE)
    return f"{item} ({'; '.join(reasons)})" if reasons else item


def accounts_tables(accounts: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in accounts["fiscal_years"]]
    unit = f"millones de {accounts['currency']}, salvo por acción"
    out = {}
    for name, statement, title in STATEMENTS:
        notes, rows, omitted = Notes(), [], []
        for line in accounts["lines"]:
            if line["statement"] != statement:
                continue
            cells = [line["values"].get(y) for y in years]
            if all(c is None or c["value"] is None for c in cells):
                omitted.append(_omitted_name(line["line_item"], cells))
                continue
            kind = UNIT_KIND[line["unit"]]
            rows.append([line["label"], *(figure(c, kind, notes) for c in cells)])
        extra = [f"Sin dato en ningún año: {', '.join(omitted)}"] if omitted else []
        if statement == "is":  # the balance and the cash flow do not measure revenue
            extra += asc606_extra(int(y) for y in years)
        out[name] = table(name, f"{title} ({unit})", ["Línea", *years], rows, notes, extra)
    return out


def restatements_table(accounts: dict[str, Any]) -> str | None:
    """One row per restated figure, with the original value and the two reports; ``None`` if no
    figure was restated."""
    rows = []
    for line in accounts["lines"]:
        kind = UNIT_KIND[line["unit"]]
        scale, places, _ = KINDS[kind]
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" not in (cell.get("flags") or ()) or cell.get("value") is None:
                continue
            detail = cell.get("detail") or {}
            original = detail.get("original_value")
            rows.append([
                line["label"], year,
                NO_VALUE if original is None else spanish(Decimal(str(original)) / scale, places),
                figure(cell, kind, Notes()), detail.get("original_document") or NO_VALUE,
                detail.get("restated_in") or NO_VALUE])
    if not rows:
        return None
    extra = ["Original: el valor del primer informe en que aparece; vigente: el del informe más "
             "reciente, con su marca"]
    return table("restatements",
                 f"Cifras reexpresadas (millones de {accounts['currency']}, salvo por acción)",
                 ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"],
                 rows, Notes(), extra, text_columns=(4, 5))


# (id in the answer of ``analyse``, label, how it is shown)
METRIC_GROUPS: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    "metrics_returns": ("Rentabilidad", "returns", [
        ("roe", "ROE", "pct"), ("roce", "ROCE", "pct"), ("roic", "ROIC", "pct"),
        ("roic_with_leases", "ROIC con arrendamientos", "pct"), ("tax_rate", "Tasa impositiva", "pct"),
        ("gross_margin", "Margen bruto", "pct"), ("ebit_margin", "Margen EBIT", "pct"),
        ("net_margin", "Margen neto", "pct")]),
    "metrics_cash": ("Caja", "cash", [
        ("capex", "Capex", "millions"), ("maintenance_capex", "Capex de mantenimiento", "millions"),
        ("fcf", "FCF", "millions"), ("fcf_before_leases", "FCF antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"), ("fcf_minus_sbc", "FCF menos SBC", "millions"),
        ("cash_conversion", "Conversión en caja", "pct"), ("accruals", "Devengos", "millions"),
        ("capex_revenue", "Capex / ventas", "pct"), ("sbc_revenue", "SBC / ventas", "pct")]),
    "metrics_solidity": ("Solidez", "solidity", [
        ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
        ("net_debt", "Deuda financiera neta", "millions"), ("leases", "Arrendamientos", "millions"),
        ("net_debt_ebit", "Deuda neta / EBIT", "times"),
        ("net_debt_leases_ebit", "(Deuda neta + arrendamientos) / EBIT", "times"),
        ("interest_cover", "Cobertura de intereses", "times"),
        ("current_ratio", "Ratio corriente", "times"),
        ("goodwill_equity", "Fondo de comercio / patrimonio", "pct"),
        ("goodwill_assets", "Fondo de comercio / activos", "pct")]),
    "metrics_growth": ("Crecimiento", "growth", [
        ("revenue_yoy", "Ventas, variación anual", "pct"), ("ebit_yoy", "EBIT, variación anual", "pct"),
        ("eps_diluted_yoy", "BPA, variación anual", "pct"), ("fcf_yoy", "FCF, variación anual", "pct"),
        ("revenue_cagr5", "Ventas, CAGR 5 años", "pct"), ("revenue_cagr10", "Ventas, CAGR 10 años", "pct"),
        ("eps_diluted_cagr5", "BPA, CAGR 5 años", "pct"),
        ("eps_diluted_cagr10", "BPA, CAGR 10 años", "pct")]),
    "metrics_per_share": ("Por acción", "per_share", [
        ("eps_diluted", "BPA diluido", "plain"), ("shares_diluted", "Acciones diluidas (M)", "millions"),
        ("shares_change", "Variación de acciones", "pct"), ("dps", "Dividendo por acción", "plain"),
        ("payout", "Payout", "pct"), ("dps_over_eps", "Dividendo / BPA", "pct")]),
}


def metrics_tables(analysis: dict[str, Any]) -> dict[str, str]:
    years = [str(y) for y in analysis["fiscal_years"]]
    unit = f"millones de {analysis['currency']}, salvo ratios y por acción"
    out = {}
    for name, (title, group, rows_def) in METRIC_GROUPS.items():
        notes = Notes()
        rows = [[label, *(figure(analysis["series"][group][key].get(y), kind, notes)
                          for y in years)] for key, label, kind in rows_def]
        out[name] = table(name, f"{title} ({unit})", ["Métrica", *years], rows, notes,
                          asc606_extra(int(y) for y in years))
    return out


STABILITY_ROWS = (("revenue_growth", "Crecimiento de ventas"), ("ebit_margin", "Margen EBIT"),
                  ("roic", "ROIC"))


def stability_table(analysis: dict[str, Any]) -> str:
    notes, rows, cells = Notes(), [], []
    for key, label in STABILITY_ROWS:
        parts = analysis["stability"][key]
        cells += parts.values()
        rows.append([label, *(figure(parts[part], "pct", notes) for part in ("stdev", "min", "max"))])
    years = set().union(*(cell_years(c) for c in cells))
    return table("metrics_stability", "Estabilidad (sobre los años que se muestran)",
                 ["Métrica", "Desviación típica", "Mínimo", "Máximo"], rows, notes,
                 [STDEV_NOTE, *asc606_extra(years)])


EV_ES = {"adjusted": "ajustado", "with_leases": "con arrendamientos",
         "pension_associates": "con pensiones y asociadas", "conservative": "conservador"}
YIELD_KIND_ES = {"adjusted": "ajustado", "adjusted_with_leases": "ajustado con arrendamientos",
                 "conservative": "conservador"}
YIELD_WINDOW_ES = {"last5": "5 años", "full": "periodo completo", "judgement": "ventana por criterio"}


def _yield_label(key: str) -> str:
    kind, window = key.removeprefix("fcf_yield_").rsplit("_", 1)
    return f"Rentabilidad FCF sobre VE {YIELD_KIND_ES[kind]} ({YIELD_WINDOW_ES[window]})"


def market_table(analysis: dict[str, Any]) -> str:
    market, notes = analysis["market"], Notes()
    last = analysis["latest_balance"]["fiscal_year"]
    rows = [["Precio", figure(market["price"], "plain", notes)],
            ["Capitalización (M)", figure(market["market_cap"], "millions", notes)],
            *[[f"VE {EV_ES[key]} (M)", figure(cell, "millions", notes)]
              for key, cell in market["ev"].items()],
            [f"PER (BPA {last})", figure(market["ratios"]["per"], "times", notes)],
            [f"VE / EBIT ({last})", figure(market["ratios"]["ev_ebit"], "times", notes)],
            [f"Precio / valor contable ({last})", figure(market["ratios"]["price_book"], "times",
                                                          notes)],
            *[[_yield_label(key), figure(cell, "pct", notes)]
              for key, cell in market["yields"].items()]]
    cells = [market["price"], market["market_cap"], *market["ev"].values(),
             *market["ratios"].values(), *market["yields"].values()]
    years = set().union(*(cell_years(c) for c in cells))
    return table("market", f"Ratios a precio de hoy ({analysis['currency']})", ["Ratio", "Valor"],
                 rows, notes, asc606_extra(years))
