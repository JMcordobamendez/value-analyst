"""The figures a note may quote: every one has an id, a year (or none) and the text the engine writes.

A note never types an engine figure: it writes ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a
figure of today, such as a price ratio) and ``valor render-note`` puts in the text kept here, with
its mark. ``valor check-note`` reads the same entries back to see that a number is the one the
engine gave for that line and that year. Pure: it only reads the answers of ``analyse``,
``graham``, ``latest`` and the accounts, the same ones ``report_tables`` reads.

Ids have a namespace (``line.revenue``, ``metric.roce``, ``avg.roce.last5``, ``stability.roic.stdev``,
``market.per``, ``printed.total_debt``, ``graham.passed``, ``latest.quarter.revenue.current``). The spec
writes the id without it; a name that is unique without its namespace (``{{valor:revenue:2023}}``) also works.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from valor.kinds import unquoted_reasons
from valor.metrics.blocks import UNQUALIFIED
from valor.metrics.real_estate import DISCOUNT_FIGURES, ITEMS
from valor.printed import MeasureDef, bound_of, catalogue, crossing_notes, qualifiers_es
from valor.report import (
    BALANCE_ROWS,
    DISCOUNT_ROWS,
    FFO_MULTIPLES,
    KINDS,
    LATEST_MARKET_ROWS,
    LATEST_ROWS,
    NET_CASH,
    PRINTED_KINDS,
    PROPERTY_MARKET_ROWS,
    STABILITY_ROWS,
    UNIT_KIND,
    Notes,
    clean,
    ffo_rows,
    figure,
    metric_groups,
    note_yields,
    own_cash_rows,
    spanish,
    with_backup,
    with_basis,
)

CURRENT = "current"  # the key of the only value of a figure that has no year
SHARES_UNIT = " M acc."
LATEST_KIND = {key: kind for key, _, kind in LATEST_ROWS}
LATEST_BLOCKS = (("quarter", "latest.quarter"), ("year_to_date", "latest.ytd"))


class RefError(Exception):
    """A reference that cannot be resolved; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def unit_text(kind: str, unit: str, currency: str) -> str:
    """What follows the number: ``%`` and ``x`` come with the kind; an amount says its currency."""
    suffix = KINDS[kind][2]
    if suffix:
        return suffix
    if unit == "shares":
        return SHARES_UNIT
    if kind in ("millions", "net_millions"):
        return f" M {currency}"
    if kind == "plain":
        return f" {currency}"
    return ""


def inline_text(cell: dict[str, Any] | None, kind: str, unit: str, currency: str) -> str | None:
    """The figure as it reads inside a sentence: number, unit and mark. ``None`` when there is no
    value. What the engine had to say about it (a zero it assumed, a figure it computed) is in
    ``caveats``, for whoever writes the sentence; the mark says there is something to read."""
    if cell is None or cell.get("value") is None:
        return None
    scale, places, _ = KINDS[kind]
    value = Decimal(str(cell["value"])) / scale
    prefix = ""
    if kind.startswith("net_") and value < 0:
        value, prefix = -value, f"{NET_CASH} "
    text = f"{prefix}{spanish(value, places)}{unit_text(kind, unit, currency)}"
    if cell.get("bound"):
        text = f"{cell['bound']} {text}"
    if cell.get("mark"):
        text += f" {cell['mark']}"
    return text


def caveats(cell: dict[str, Any] | None, kind: str) -> list[str]:
    """What the tables would footnote beside this figure, worded as they word it."""
    if cell is None or cell.get("value") is None:
        return []
    notes = Notes()
    figure(cell, kind, notes)
    return notes.items


# The figures of the sum of the parts an answer or the note may quote, as ``parts.<name>``: the row of the
# block each one is, its words, its kind and its unit.
PARTS_FIGURES = {
    "paid_rest": ("paid", "Lo que el precio paga por el resto", "millions", "currency"),
    "book_rest": ("book_rest", "Libros del resto", "millions", "currency"),
    "sum": ("sum", "Suma de las partes", "millions", "currency"),
    "discount": ("discount", "Descuento o prima de la suma de las partes", "pct", ""),
    "times": ("times", "Veces el resultado del resto", "times", ""),
}


def _entry(label: str, kind: str, unit: str, currency: str, cells: dict[str, dict[str, Any] | None],
           *, series: bool) -> dict[str, Any]:
    values: dict[str, dict[str, Any]] = {}
    for key, cell in cells.items():
        has = cell is not None and cell.get("value") is not None
        values[key] = {
            "value": format(Decimal(str(cell["value"])), "f") if has else None,
            "mark": cell["mark"] if has and cell.get("mark") else None,
            "text": inline_text(cell, kind, unit, currency), "caveats": caveats(cell, kind),
            "reason": None if has else (cell or {}).get("reason") or "not_computed",
            **({"bound": cell["bound"]} if has and cell.get("bound") else {})}
    return {"label": label, "kind": kind, "unit": unit_text(kind, unit, currency).strip(),
            "scale": format(KINDS[kind][0], "f"), "series": series, "values": values}


def recorded_reference(measure: str, definition: MeasureDef, cells: dict[str, dict[str, Any]],
                       currency: str, recorded: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """What was read on a page, to quote. An absence is no figure, never a zero (and one of an item outside
    the operating result says so); a figure says its qualifiers after it, and before it that it is only a
    floor when an amount of it is missing. ``recorded``: every recorded figure, for what a change of the
    accounts says of this one."""
    why = ("change_not_in_operating_result" if measure == "fair_value_change"
           else "item_not_in_operating_result" if measure in ITEMS else "recorded_as_absent")
    quotable = {y: {"value": None, "reason": why}
                if c["entry"]["effect"] == "absent" and not str(c.get("reason") or "").startswith(UNQUALIFIED)
                else {**c, "bound": bound_of(c["entry"])} for y, c in cells.items()}
    kind, unit = PRINTED_KINDS[definition.unit]
    out = _entry(definition.label_es, kind, unit, currency, quotable, series=True)
    crossed = crossing_notes(measure, {**(recorded or {}), measure: cells})
    for year, value in out["values"].items():
        if value["text"] is not None:
            value["caveats"] += crossed.get(year, [])
        if value["text"] is not None and (said := qualifiers_es(cells[year]["entry"])):
            value["text"] += f" ({clean(said)})"
    return out


def _count(value: int) -> dict[str, Any]:
    return {"value": Decimal(value), "mark": ""}


def build_references(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                     latest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every figure of the run a note can quote, by id. Sorted by id, so the same stored data
    always gives the same file."""
    refs: dict[str, dict[str, Any]] = {}
    currency = accounts["currency"]
    years = [str(y) for y in accounts["fiscal_years"]]
    for line in accounts["lines"]:
        refs[f"line.{line['line_item']}"] = _entry(
            line["label"], UNIT_KIND[line["unit"]], line["unit"], currency,
            {y: line["values"].get(y) for y in years}, series=True)
    metric_years = [str(y) for y in analysis["fiscal_years"]]
    for name, _, group, rows, series in metric_groups(analysis):
        for key, label, kind in with_backup(analysis, name, group, metric_years,
                                            with_basis(analysis, group, rows)):
            # a share count is the one "millions" row of the metrics that is not money
            unit = ("shares" if key.startswith("shares_") and kind == "millions"
                    else "per_share" if kind == "plain" else "currency")
            refs[f"metric.{key}"] = _entry(
                label, kind, unit, analysis["currency"],
                {y: series[key].get(y) for y in metric_years}, series=True)
    ffo = (analysis.get("real_estate") or {}).get("ffo")
    if ffo:  # the engine's figures of the table; the recorded ones are quoted as ``printed.``
        for key, (label, kind) in ffo_rows(analysis["real_estate"]["mixed"]).items():
            if key not in ("epra_earnings", "company_ffo"):
                refs[f"metric.{key}"] = _entry(
                    label, kind, "per_share" if kind == "plain" else "currency", analysis["currency"],
                    {y: ffo["series"][key].get(y) for y in metric_years}, series=True)
    for measure, definition in catalogue().items():  # what was read on a page, by the years recorded
        if cells := (analysis.get("recorded") or {}).get(measure):
            refs[f"printed.{measure}"] = recorded_reference(measure, definition, cells, analysis["currency"],
                                                            analysis["recorded"])
    for name, windows in analysis["averages"].items():
        for window, cell in windows.items():
            refs[f"avg.{name}.{window}"] = _entry(
                f"{name.upper()} medio ({window})", "pct", "", currency, {CURRENT: cell}, series=False)
    for key, label in STABILITY_ROWS:
        for part, cell in analysis["stability"][key].items():
            refs[f"stability.{key}.{part}"] = _entry(
                f"{label}, {part}", "pct", "", currency, {CURRENT: cell}, series=False)
    market = analysis["market"]
    market_rows = [("price", "Precio", "plain", "per_share", market["price"]),
                   ("market_cap", "Capitalización", "millions", "currency", market["market_cap"]),
                   *[(f"ev_{k}", f"VE {k}", "millions", "currency", c) for k, c in market["ev"].items()],
                   *[(k, k, "times", "", c) for k, c in market["ratios"].items()],
                   *[(k, k, "pct", "", c) for k, c in note_yields(market["yields"]).items()]]
    own = market.get("own_cash") or {}
    if own:  # the second basis, quotable by its own ids
        market_rows += own_cash_rows(own)
    for key, label, kind in PROPERTY_MARKET_ROWS if analysis.get("real_estate") else ():
        market_rows.append((key, label, kind, "", analysis["real_estate"]["market"][key]))
    for key, label, kind in FFO_MULTIPLES if ffo else ():
        if key in ffo["market"]:
            market_rows.append((key, label, kind, "", ffo["market"][key]))
    discount = (analysis.get("real_estate") or {}).get("discount")
    for key, label, kind in DISCOUNT_ROWS if discount else ():
        if key in DISCOUNT_FIGURES:  # the other rows are quoted as the price and the recorded figures
            market_rows.append((key, label, kind, "per_share" if kind == "plain" else "",
                                discount["cells"][key]))
    for key, label, kind, unit, cell in market_rows:
        refs[f"market.{key}"] = _entry(label, kind, unit, analysis["currency"], {CURRENT: cell},
                                       series=False)
    if parts_block := analysis.get("parts"):
        quoted = ["paid_rest", "book_rest"]
        # what the table prints and no more: over a large rest the sum and the discount are no figures
        if parts_block["shows_discount"]:
            quoted += ["sum", "discount"]
        else:
            quoted.append("times")
        for name in quoted:
            key, label, kind, unit = PARTS_FIGURES[name]
            refs[f"parts.{name}"] = _entry(label, kind, unit, analysis["currency"],
                                           {CURRENT: parts_block["rows"][key]}, series=False)
    for key in ("passed", "covered", "failed", "unknown", "of",
                *(["not_applicable"] if "not_applicable" in graham else [])):
        refs[f"graham.{key}"] = _entry(f"Graham: {key}", "int", "", currency,
                                       {CURRENT: _count(graham[key])}, series=False)
    if latest.get("available"):
        unquoted = unquoted_reasons()
        for block, prefix in LATEST_BLOCKS:
            if latest.get(block):
                for key, cells in latest[block]["lines"].items():
                    for side in ("current", "prior", "change"):
                        if cells.get(side) is not None and cells[side].get("reason") not in unquoted:
                            kind = "pct" if side == "change" else LATEST_KIND.get(key, "millions")
                            refs[f"{prefix}.{key}.{side}"] = _entry(
                                f"{key} ({prefix}, {side})", kind, "currency", latest["currency"],
                                {CURRENT: cells[side]}, series=False)
        for key, cell in latest["ltm"]["lines"].items():
            if cell.get("reason") in unquoted:
                continue
            refs[f"latest.ltm.{key}"] = _entry(
                f"{key} (últimos doce meses)", LATEST_KIND.get(key, "millions"), "currency",
                latest["currency"], {CURRENT: cell}, series=False)
        balance = latest["balance_sheet"]
        for key, label, kind in BALANCE_ROWS:
            if (balance.get(key) or {}).get("reason") in unquoted:
                continue
            refs[f"latest.balance.{key}"] = _entry(
                f"{label} (balance intermedio)", kind, "currency", latest["currency"],
                {CURRENT: balance.get(key) or {"value": None,
                                               "reason": balance.get("reason", "not_computed")}},
                series=False)
        for key, label, kind in LATEST_MARKET_ROWS:
            if latest["market"][key].get("reason") in unquoted:
                continue
            refs[f"latest.market.{key}"] = _entry(
                f"{label} (últimos doce meses)", kind, "shares" if key == "shares" else "currency",
                latest["currency"], {CURRENT: latest["market"][key]}, series=False)
    return dict(sorted(refs.items()))


def candidates(references: dict[str, dict[str, Any]], name: str) -> list[str]:
    """The ids a name stands for: the id itself, or the ids that are ``name`` once the namespace
    is taken off."""
    if name in references:
        return [name]
    return [i for i in references if i.partition(".")[2] == name]


def resolve(references: dict[str, dict[str, Any]], name: str, year: str | None) -> tuple[str, dict[str, Any]]:
    """``(id, cell)`` of ``{{valor:name:year}}``. Every refusal is a ``RefError`` with a code
    a caller can branch on; one that cannot be told apart from another is a bug of the caller."""
    found = candidates(references, name)
    if not found:
        raise RefError("unknown_reference", f"{name!r} is not a figure of this run")
    if len(found) > 1:
        raise RefError("ambiguous_reference",
                              f"{name!r} could be {', '.join(found)}: write the namespace")
    entry = references[found[0]]
    if entry["series"] and year is None:
        raise RefError("year_required", f"{found[0]} is a figure per year: "
                                               f"write {{{{valor:{found[0]}:<FY>}}}}")
    if not entry["series"] and year is not None:
        raise RefError("year_not_applicable", f"{found[0]} has no year: write "
                                                     f"{{{{valor:{found[0]}}}}}")
    key = year if entry["series"] else CURRENT
    cell = entry["values"].get(str(key))
    if cell is None:
        raise RefError("year_not_available", f"{found[0]} has no column for {year}: "
                                                    f"{', '.join(entry['values'])}")
    if cell["value"] is None:
        raise RefError("reference_without_value", f"{found[0]} has no value"
                              f"{f' for {year}' if year else ''} ({cell['reason']}): say it is "
                              "missing in the text instead")
    return found[0], cell
