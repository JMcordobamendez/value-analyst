"""A figure a company prints and no tag gives, read by the skill on a page of a filed document and recorded
with ``valor printed-measure``. The catalogue of what can be recorded is closed
(``data/printed_measures.toml``) and it, not whoever records, fixes the unit.

The engine checks what it can, all of it literal, as for an own cash: the year is stored, the page has a text
layer, the quotations are whole passages of it and each figure is printed in one as a whole number. A figure
may be the sum of parts, each with its page. That the figure is of this company, this year and this measure is
a judgement."""

from __future__ import annotations

import json
import re
import sqlite3
import tomllib
from bisect import bisect_right
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from typing import Any

from valor import banktags, docmarks
from valor.breaks import crossed_by
from valor.calc import Grid
from valor.calc import signed as signed  # its callers import it from here
from valor.citations import _whole_words
from valor.documents import normalise_for_match
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.kinds import spec as kind_spec
from valor.metrics.blocks import (
    FAIR_VALUE_TAG,
    LEASE_LINES,
    REPLACES_TAG,
    UNQUALIFIED,
    against_tag,
    off_scale_of,
    tagged_debt,
)
from valor.model import Fact, Source
from valor.owncash import SCALES, _pointed_at
from valor.pagequote import (
    MAX_QUOTES,
    OTHER_MINUSES,
    RUN,
    PageQuoteError,
    check_on_page,
    check_quoted,
    check_quotes,
    check_typed,
    figure_runs,
    fold,
    grouped_row,
    parted_columns,
    printed_values,
)
from valor.pdf import text as pdf_text
from valor.runfile import sha256_file
from valor.sharecount import (
    DILUTED_BASIS,
    MARKS,
    ShareCountError,
    _document,
    _stored_document,
    active_share_count,
    quoted_marks,
    why_unproven,
)
from valor.store import Company, Store

CATALOGUE = Path(__file__).parent / "data" / "printed_measures.toml"
EFFECTS = ("raises", "lowers", "absent")
BASES = ("nta", "nrv", "ndv", "assets_less_debt")
HOLDERS = ("parent", "all")
NAV = ("nav", "nav_per_share")
MIN_PARTS, MAX_PARTS = 2, 8
BACKS = "a printed figure"
# a measure and the one that is a part of its capital: what both say of themselves has to agree
SAME_CAPITAL = {"scr_deferred_tax_adjustment": "solvency_requirement",
                "solvency_requirement": "scr_deferred_tax_adjustment"}
AT_LEAST = "al menos"
# digits, or groups of three marked by commas as ``--part 42,462@70`` writes them; a decimal point
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
FIGURE = re.compile(NUMBER)
# <figure>@<page>[:<scale>][/<place>]
PLACED = re.compile(rf"({NUMBER})@(\d{{1,6}})(?::([a-z]+))?(?:/([a-z_]+))?")
TREASURY = "treasury"  # the place of a part that is subtracted, with whatever sign it is printed
# the minus of a figure: a dash glued before a digit that follows nothing, a space or an opening bracket
MINUS = re.compile(rf"(?<![^\s(\[])[-\u2010-\u2015\u2212{OTHER_MINUSES}](?=\d)")
# what a folded quotation prints around a negative figure: a minus glued before it, or its parentheses
SIGNED = re.compile(r"(?<![^\s(\[])-[€$£]?$")
OPENED, CLOSED = re.compile(r"\(\s?[€$£]?\s?$"), re.compile(r"\s?%?\s?\)")
# A part of ``signed_parts`` is added or subtracted as it is printed, so its sign is read only from the forms
# that leave no doubt, on a folded quotation (every dash is "-" there): a dash stuck to it (or to its
# currency), or brackets round it with its unit or currency. A dash with a space after it may only separate
# the figure from its words: it and any other dash or bracket next to the figure are refused.
CURRENCY = r"(?:€|\$|£|EUR|USD|GBP|CHF)"
UNIT = (rf"(?:(?:millones|millón|miles|mil|millions?|thousands?|billions?|mn|bn|[mMk]€?|[mMk]{CURRENCY}|%)"
        rf"(?: (?:de )?(?:euros|{CURRENCY}))?|(?:de )?euros|{CURRENCY}m?)")
DASHED = re.compile(rf"(?<![^\s(€$£])-{CURRENCY}?$")
# what a measure with no signed parts takes as no sign and may be one: a dash with a space after it, or behind
LOOSE = re.compile(rf"(?<![^\s(€$£])-(?: (?:{CURRENCY} ?)?|{CURRENCY} ?)$"), re.compile(r"-(?!\w)")
PLUSSED = re.compile(rf"\+ ?(?:{CURRENCY} ?)?$")  # a plus printed before a figure
BRACKETED = re.compile(rf"(?<!\S)\( ?(?:{CURRENCY} ?)?$"), re.compile(rf" ?(?:{UNIT})? ?\)")
NEAR = re.compile(rf"[-(\[] ?(?:{CURRENCY} ?)?$"), re.compile(rf" ?(?:{UNIT})? ?[-)\]]")


@dataclass(frozen=True)
class MeasureDef:
    id: str
    label_es: str
    unit: str  # "money" | "fraction" | "shares" | "per_share"
    group: str  # one of the groups of a kind (``valor.kinds``)
    needs_definition: bool
    effect: bool
    read_by: str
    negative: bool = False  # a loss or a net cash can be recorded, with --negative
    scope: str = ""  # what the figure holds and leaves out, where it could be read two ways
    zero: bool = False  # "there is none" can be recorded: value 0, with its passage and no figure
    at_most: bool = False  # --at-most: the line that holds it, when the report prints no amount of its own
    maximum: int = 100  # of a percentage, as typed
    places: tuple[str, ...] = ()  # where a part was booked, or what it is; one part alone is then enough
    place_required: bool = False  # every figure says its place, so --value is refused
    signed_parts: bool = False  # parts of opposite sign add up, each with the sign it is printed with
    sign_asked: bool = False  # where the page prints no sign, each figure's is typed; one --part is enough
    magnitudes: bool = False  # parts add up whatever sign each is printed with: they are all charges
    unquantified: bool = False  # --unquantified: a place that holds some of it and prints no amount
    place_labels: dict[str, str] = field(default_factory=dict)  # a place as the table says it
    charge: bool = False  # +<figure>: a charge the page prints in parentheses; --negative: a release
    absent: bool = False  # --absent: there is none in that year, with the page and the passage that show it
    qualifiers: tuple[str, ...] = ()  # compulsory
    optional_qualifiers: tuple[str, ...] = ()
    choices: dict[str, dict[str, str]] = field(default_factory=dict)  # of a qualifier, in place of its own
    solo: bool = False  # the parent company's figure is accepted: --perimeter solo
    as_of_close: bool = False  # --as-of is the close of the fiscal year
    groups: dict[str, str] = field(default_factory=dict)  # the group of a kind of company, in place of group
    image: bool = False  # it may be read in a picture (``imagemeasure``)
    # read in a picture, the arithmetic proves that a cell exists, never that it is the figure: its words do
    image_needs: tuple[tuple[str, ...], ...] = ()  # one of each group in the row or the column of the cell
    image_refuses: tuple[str, ...] = ()  # words of a row, column or heading that make it another figure
    image_title_refuses: tuple[str, ...] = ()  # words of the title or the unit that do
    image_siblings: tuple[str, ...] = ()  # other figures a title may list beside this one, not in its stead

    def __post_init__(self) -> None:
        if self.image and not (self.image_needs and all(self.image_needs)):
            raise ValueError(f"measure {self.id}: image = true needs image_needs, the words of its cell")


@dataclass(frozen=True)
class Qualifier:
    """What a figure has to say of itself: the option ``--<id>`` of ``valor printed-measure``."""

    id: str
    help: str
    kind: str  # "choice" | "date" | "text"
    label_es: str  # how it is printed, with {value}
    choices: dict[str, str] = field(default_factory=dict)  # what is typed -> what is printed

    @property
    def option(self) -> str:
        return f"--{self.id.replace('_', '-')}"


@lru_cache(maxsize=1)
def qualifier_defs() -> dict[str, Qualifier]:
    data = tomllib.loads(CATALOGUE.read_text(encoding="utf-8"))
    return {row["id"]: Qualifier(**row) for row in data.get("qualifier", [])}


def group_of(definition: MeasureDef, kind: str) -> str:
    """The group a measure is asked in for a company of ``kind``: one of that kind's groups (the last one for
    a measure that says none of them)."""
    own = [group for group, _ in kind_spec(kind).groups]
    group = definition.groups.get(kind, definition.group)
    return group if group in own else own[-1]


def qualifiers_es(entry: Mapping[str, Any]) -> str:
    """The qualifiers of a record as they are printed; "" when it has none."""
    given = entry.get("qualifiers") or {}
    if not given:
        return ""
    definition = catalogue()[entry["measure"]]
    said = []
    for ident, qualifier in qualifier_defs().items():
        if ident in given:
            choices = definition.choices.get(ident, qualifier.choices)
            said.append(qualifier.label_es.format(value=choices.get(given[ident], given[ident])))
    return "; ".join(said)


def _is_date(text: str) -> bool:
    """YYYY-MM-DD and no other of the forms ISO 8601 allows, so two records of one date read the same."""
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _check_reinsurers_part(given: Mapping[str, str]) -> None:
    """A figure before reinsurance says why it is not after it; a net one has nothing to explain."""
    basis, why = given.get("reinsurance"), given.get("reinsurers_part")
    if basis == "gross" and why is None:
        raise PrintedMeasureError("printed_measure_no_qualifier",
                                  "past_claims_estimate needs --reinsurers-part not_given|sign_unproved "
                                  "with --reinsurance gross")
    if basis != "gross" and why is not None:
        raise _usage("--reinsurers-part goes with --reinsurance gross")


def _qualified(definition: MeasureDef, kind: str, given: Mapping[str, str], *,
               absent: bool = False) -> dict[str, str]:
    """The qualifiers of a record, checked, in the order of the catalogue. A record that says there is no
    figure needs none of the measure's: there is nothing to qualify; the ones of the kind of company are
    asked all the same, and the ones it gives are checked. A figure that only one kind of company has is
    refused first in a company of another."""
    if len(definition.groups) == 1 and kind not in definition.groups:  # only one kind has this figure
        only = next(iter(definition.groups))
        raise PrintedMeasureError("printed_measure_of_another_kind",
                                  f"{definition.id} is a figure of {'an' if only[0] in 'aeiou' else 'a'} "
                                  f"{only}: this company is recorded as {kind.replace('_', ' ')}")
    of_kind = set(kind_spec(kind).qualifiers)
    taken = {*definition.qualifiers, *of_kind}
    needed = of_kind if absent else taken
    # a record of an absence is only held to not contradicting itself
    if definition.id == "past_claims_estimate" and (not absent or "reinsurers_part" in given):
        _check_reinsurers_part(given)
    if stray := sorted(given.keys() - taken - set(definition.optional_qualifiers)):
        raise _usage(f"{qualifier_defs()[stray[0]].option} is not of {definition.id}")
    out = {}
    for ident, qualifier in qualifier_defs().items():
        value = given.get(ident)
        choices = definition.choices.get(ident, qualifier.choices)
        if value is None:
            if ident in needed:
                wanted = "|".join(choices) if qualifier.kind == "choice" else f"<{qualifier.kind}>"
                raise PrintedMeasureError("printed_measure_no_qualifier",
                                          f"{definition.id} needs {qualifier.option} {wanted}")
            continue
        if qualifier.kind == "choice" and value not in choices:
            raise _usage(f"{qualifier.option} is one of {', '.join(choices)}, not {value!r}")
        if ident == "perimeter" and value == "solo" and not definition.solo:
            raise PrintedMeasureError("perimeter_not_group",
                                      f"{definition.id} is a figure of the group: the parent company's is "
                                      "not recorded")
        if qualifier.kind == "date" and not _is_date(value):
            raise _usage(f"{qualifier.option} is a date, YYYY-MM-DD, not {value!r}")
        if qualifier.kind == "text":
            _check_typed_text(qualifier.option, value)
            value = " ".join(value.split())
            if not value:
                raise _usage(f"{qualifier.option} is empty")
        out[ident] = value
    return out


@lru_cache(maxsize=1)
def catalogue() -> dict[str, MeasureDef]:
    """The measures that can be recorded, in the order of the file."""
    data = tomllib.loads(CATALOGUE.read_text(encoding="utf-8"))
    return {row["id"]: MeasureDef(**{k: tuple(v) if isinstance(v, list) else v for k, v in row.items()})
            for row in data["measure"]}


class PrintedMeasureError(ValueError):
    """A printed measure that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Part:
    figure: str | None  # as the command was given, in the scale; None when the effect is "absent"
    page: int
    scale: str | None  # None for a percentage, a figure per share and "absent"
    place: str | None = None  # one of the measure's ``places``
    subtracted: bool = False  # the value holds it with a minus: the treasury shares, a part of the other sign
    typed_sign: str | None = None  # "+" or "-" when whoever recorded it said the sign, over the page

    def as_dict(self) -> dict[str, Any]:
        """As stored and listed: a part says its place, and that it is subtracted, only when it has one and
        when it is."""
        unsaid = {"place": None, "subtracted": False, "typed_sign": None}
        return {k: v for k, v in asdict(self).items() if k not in unsaid or v != unsaid[k]}


@dataclass(frozen=True)
class Later:
    """What happened to some of the debt due after the close: how much, and the event that moved it."""

    amount: Decimal  # in currency units
    figure: str
    page: int
    scale: str
    quote: str  # the passage of the event
    quote_page: int
    until: int  # the year the debt now falls due


@dataclass(frozen=True)
class PrintedMeasure:
    id: int
    company_id: str
    measure: str
    fiscal_year: int
    value: Decimal | None  # in units of the currency, a fraction or whole shares; None when "absent"
    effect: str | None
    currency: str | None
    printed: tuple[Part, ...]
    quotes: tuple[str, ...]
    definition: str | None
    definition_page: int | None
    basis: str | None
    appraiser: str | None
    holders: str | None
    later: Later | None
    pdf_sha256: str
    pdf_path: str
    reason: str
    created_at: str
    removed_at: str | None = None
    at_most: Decimal | None = None  # in units of the currency; the value is then 0
    qualifiers: dict[str, str] | None = None
    marks: tuple[str, ...] = ()  # of its document (``docmarks``), read with the record
    group_page: int | None = None  # of the passage that says a figure in a parent's document is the group's
    image: dict[str, Any] | None = None  # how it was read in a picture; None: from the text

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def as_entry(self) -> dict[str, Any]:
        later = None
        if self.later is not None:
            later = {**asdict(self.later), "amount": format(self.later.amount, "f")}
        return {"id": self.id, "measure": self.measure, "fiscal_year": self.fiscal_year,
                "value": None if self.value is None else format(self.value, "f"), "effect": self.effect,
                "currency": self.currency, "printed": [p.as_dict() for p in self.printed],
                "quotes": list(self.quotes), "definition": self.definition,
                "definition_page": self.definition_page, "basis": self.basis, "appraiser": self.appraiser,
                "holders": self.holders, "later": later, "pdf_sha256": self.pdf_sha256,
                "pdf_path": self.pdf_path, "reason": self.reason,
                **({} if self.at_most is None else {"at_most": format(self.at_most, "f")}),
                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {}),
                **({"marks": list(self.marks)} if self.marks else {}),
                **({} if self.group_page is None else {"group_page": self.group_page}),
                # only when there is one: an entry from the text keeps every byte
                **({} if self.image is None else {"image": self.image})}


def _figure_amounts(entry: Mapping[str, Any]) -> list[tuple[str | None, Decimal, Decimal]]:
    """(place, amount, half a unit of its last printed decimal) of each quantified figure of a record. A part
    the value subtracts has its amount below zero."""
    out = []
    for part in entry["printed"]:
        if part.get("figure") is None:
            continue
        typed = Decimal(part["figure"].replace(",", ""))
        if part.get("scale"):
            scale = SCALES[part["scale"]]
        else:  # typed as printed: a percentage, or a figure per share
            found = catalogue().get(entry.get("measure", ""))
            scale = Decimal(1) if found is not None and found.unit == "per_share" else Decimal("0.01")
        half = Decimal(5).scaleb(typed.as_tuple().exponent - 1)
        amount = -typed * scale if part.get("subtracted") else typed * scale
        out.append((part.get("place"), amount, half * scale))
    return out


def half_unit(entry: Mapping[str, Any]) -> Decimal:
    """How far the figure of a record can be from its value by the rounding of what is printed, in the units
    of the value."""
    return sum((half for _, _, half in _figure_amounts(entry)), Decimal(0))


def place_amounts(entry: Mapping[str, Any]) -> dict[str, Decimal]:
    """The amounts of a record with places, added up by place. Empty for ``--absent``."""
    out: dict[str, Decimal] = {}
    for place, amount, _ in _figure_amounts(entry):
        out[place] = out.get(place, Decimal(0)) + amount
    return out


def unquantified_places(entry: Mapping[str, Any]) -> frozenset[str]:
    """The places a record names with no amount of its own (``--unquantified``)."""
    if entry["effect"] == "absent":
        return frozenset()
    return frozenset(p["place"] for p in entry["printed"] if p.get("figure") is None and p.get("place"))


def bound_of(entry: Mapping[str, Any]) -> str | None:
    """The words a figure of this record is never quoted without: it is a floor when an amount is missing."""
    return AT_LEAST if unquantified_places(entry) else None


CHECK_TOLERANCE = Decimal("0.005")
LEASE_TAG_TOLERANCE = Decimal("0.01")


# the words both refusals offer, and no other: a parent's accounts speak of its subsidiaries too
GROUP_WORDS = ("grupo, consolidado, group, consolidated, groupe, consolidé, Konzern, consolidato, gruppo")
_CONSOLIDATED = r"(?:consolidad[oa]s?|consolidated|consolidée?s?|consolidat[oaie])"
_GROUP = r"(?:grupos?|gruppo|groupes?|groups?)"
_GROUP_SAID = re.compile(rf"\b{_GROUP}\b", re.IGNORECASE)
# what is consolidated is a perimeter by itself; a group named has to be said of accounts or figures
_OF_ITSELF = re.compile(rf"\b(?:{_CONSOLIDATED}|konzern-?\w+)\b", re.IGNORECASE)
_SUBJECT = re.compile(r"\b(?:cuentas?|cifras?|datos|estados?|balances?|resultados?|beneficios?|dividendos?"
                      r"|per[ií]metro|importes?|accounts?|figures?|statements?|results?|profits?|dividends?"
                      r"|perimeter|data|amounts?|comptes?|chiffres|résultats?|dividendes?|bilancio|conti|dati"
                      r"|risultat[oi]|dividendi|income|revenue|ingresos|margen)\b", re.IGNORECASE)
# between the denial and what it denies, only words that lead to it: «not audited» denies no group
_LEADS = (r"(?:(?:es|son|the|those|of|for|to|a|al|de|del|la|las|los|el|lo|corresponden?|se|refieren?|its|are"
          r"|is|cifras|cuentas|figures|accounts|entire|whole|todo|conjunto|incluyen?|include[sd]?)\s+){0,6}")
_GROUP_DENIED = re.compile(
    rf"\b(?:no|non|not)[\s\u00ad\u2010\u2011-]*consolid[aé]|\bunconsolidated\b"
    rf"|\bindividu(?:al|ales|ale|ali|el|els|elle|elles)\b"
    rf"|\b(?:no|not|ni|nor|neither|excepto|salvo|sin|excluid[oa]s?|excluding|except|rather\s+than|instead\s+of"
    rf"|en\s+(?:lugar|vez))\s+{_LEADS}(?:{_GROUP}|{_CONSOLIDATED})\b", re.IGNORECASE)


def says_group(quote: str) -> bool:
    """Whether a passage says that accounts or figures are the group's, and does not deny it."""
    named = _OF_ITSELF.search(quote) or (_GROUP_SAID.search(quote) and _SUBJECT.search(quote))
    return bool(named) and not _GROUP_DENIED.search(quote)


def cross_checks(entry: Mapping[str, Any], g: Grid) -> list[str]:
    """What a recorded measure says against what the filing tags (spec of real estate, C8), as codes; none
    blocks. Silent where the filing tags nothing to compare with."""
    year, found = entry["fiscal_year"], []
    if entry["measure"] == "total_debt":
        tagged = tagged_debt(g, year)
        if tagged is not None and signed(entry) < tagged * (1 - CHECK_TOLERANCE):
            found.append("total_debt_below_tags")
    if entry["measure"] == "total_leases" and "at_most" not in entry:
        tagged = [v for line in LEASE_LINES if (v := g.v(line, year).value) is not None]
        if tagged and abs(signed(entry) - sum(tagged)) > sum(tagged) * LEASE_TAG_TOLERANCE:
            found.append("total_leases_differ_from_tags")
    if entry["measure"] == "fair_value_change" and (raw := g.raw.get(year, {}).get(FAIR_VALUE_TAG)):
        tag, value = Decimal(raw), signed(entry)
        if tag * value < 0:
            found.append("tag_sign_differs")
        if abs(abs(value) - abs(tag)) > abs(tag) * CHECK_TOLERANCE:
            found.append("tag_amount_differs")
    if opposite := against_tag(g, entry):
        found.append(opposite)
    if scaled := off_scale_of(g, entry):
        found.append(scaled)
    if entry["measure"] == "dividends_paid" and (paid := g.v("dividends_paid", year).value) is not None:
        if abs(signed(entry) + paid) > abs(paid) * CHECK_TOLERANCE:  # the tag is negative: cash out
            found.append(f"dividends_paid_differ_from_tag:{signed(entry)}:{-paid}:{entry['currency']}")
    if key := REPLACES_TAG.get(entry["measure"]):
        figures = g.raw.get(year, {})
        tags = [Decimal(value) for concept in banktags.TAGS[key]
                if (value := figures.get(concept)) not in (None, banktags.CONFLICT)]
        if tags and all(abs(signed(entry) - tag) > abs(tag) * CHECK_TOLERANCE for tag in tags):
            found.append("record_differs_from_tag")
    if entry["measure"] == "operating_costs":  # it stands in for two tags added up
        figures = g.raw.get(year, {})
        # each as the formula reads it: the first concept there is, and in conflict it is no figure
        read = [next((figures[c] for c in banktags.TAGS[key] if c in figures), banktags.CONFLICT)
                for key in ("administrative_expense", "depreciation")]
        if banktags.CONFLICT not in read:
            total = sum(Decimal(value) for value in read)
            if abs(signed(entry) - total) > abs(total) * CHECK_TOLERANCE:
                found.append("record_differs_from_tag")
    return found


NOT_COMPARABLE = "cifra que calcula el propio banco; puede no ser comparable con años anteriores porque "
IFRS17_SAID = ("la norma de contratos de seguro cambió entre medias (NIIF 17, que rige desde 2022 y aparece "
               "por primera vez en las cuentas de 2023)")
INSURER_INSIDE = NOT_COMPARABLE + IFRS17_SAID + " y el banco tiene una aseguradora dentro"
INSURER_UNKNOWN = (NOT_COMPARABLE + IFRS17_SAID + ": no se sabe si el banco tiene una aseguradora dentro, y "
                   "solo en ese caso le afecta")
IFRS18_SAID = (NOT_COMPARABLE + "la norma de presentación de las cuentas (NIIF 18, desde 2026) cambia las "
               "líneas con las que se calcula")


def _insurer_inside(recorded: Mapping[str, Any], years: Collection[int]) -> bool | None:
    """Whether the bank has an insurer inside, by what it recorded: any liability of insurance says yes; only
    "there is none" in every one of ``years`` says no; anything else is not known."""
    held = {int(y): c["entry"] for y, c in (recorded.get("insurance_liabilities") or {}).items()
            if not str(c.get("reason") or "").startswith(UNQUALIFIED)}
    if any(entry["effect"] != "absent" for entry in held.values()):
        return True
    return False if set(years) <= held.keys() else None


def crossing_notes(measure: str, recorded: Mapping[str, Any]) -> dict[str, list[str]]:
    """Year -> what the row of a ratio the bank prints says of the changes of the accounts it may cross."""
    years = [int(y) for y in recorded.get(measure) or {}]
    out: dict[str, list[str]] = {}
    for year, changes in crossed_by(measure, years).items():
        for change in changes:
            if change.condition is None:
                said = IFRS18_SAID
            else:
                inside = _insurer_inside(recorded, [y for y in years if y <= year])
                if inside is False:
                    continue
                said = INSURER_INSIDE if inside else INSURER_UNKNOWN
            out.setdefault(str(year), []).append(said)
    return out


def with_printed(company: Company, rows: Sequence[PrintedMeasure]) -> Company:
    """The company with its printed measures in ``detail.printed_measures[year][measure]`` (nothing when
    there is none). The path of the PDF on this machine stays out."""
    if not rows:
        return company
    years: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = row.as_entry()
        del entry["pdf_path"]
        if image := entry.get("image"):
            entry["image"] = {k: v for k, v in image.items() if k != "path"}
        years.setdefault(str(row.fiscal_year), {})[row.measure] = entry
    return replace(company, detail={**(company.detail or {}), "printed_measures": years})


# The codes of the helpers this module reuses (share count, page and quotations), under its own prefix.
MIN_DEFINITION_WORDS = 5
MAX_TYPED = {"--reason": 1000, "--appraiser": 120, "--definition": 1000, "--name": 120,
             "--adjusted-name": 120}
MAX_QUALIFIER = 200  # a text qualifier
TRANSLATED = {"share_count_no_folder": "printed_measure_no_folder",
              "share_count_pdf_of_another_company": "printed_measure_pdf_of_another_company",
              "share_count_document_conflict": "printed_measure_document_conflict",
              "share_count_pdf_unreadable": "printed_measure_pdf_unreadable",
              "page_unreadable": "printed_measure_pdf_unreadable",
              "page_no_text_layer": "printed_measure_no_text_layer",
              "page_quote_not_on_page": "printed_measure_quote_not_on_page",
              "page_figure_not_quoted": "printed_measure_figure_not_quoted"}


@contextmanager
def _as_printed() -> Iterator[None]:
    """The errors of the helpers this module reuses, under this module's codes."""
    from valor.pdf.importer import PdfImportError

    try:
        yield
    except (ShareCountError, PageQuoteError) as exc:
        raise PrintedMeasureError(TRANSLATED.get(exc.code, exc.code), str(exc)) from exc
    except PdfImportError as exc:  # the copy changed while it was made
        raise PrintedMeasureError("printed_measure_pdf_unreadable", str(exc)) from exc


def _usage(message: str) -> PrintedMeasureError:
    return PrintedMeasureError("usage", message)


def _check_typed_text(option: str, text: str | None) -> None:
    """Free text of a record is printed back in the tables: one line, and not longer than its use."""
    if text is None:
        return
    if len(text.strip().splitlines()) > 1:
        raise _usage(f"{option} is one line: no line breaks")
    at_most = MAX_TYPED.get(option, MAX_QUALIFIER)
    if len(text) > at_most:
        raise _usage(f"{option} has {len(text)} characters: {at_most} at most")


def _sign_hint(definition: MeasureDef) -> str:
    """What says the sign of a figure of this measure, for a typed one that carries it."""
    if definition.effect:
        return "; a minus or parentheses are not the sign: --effect is"
    if definition.negative:
        return "; a minus or parentheses are not typed: --negative says it is below zero"
    return ""


def _number(figure: str, definition: MeasureDef) -> Decimal:
    with _as_printed():
        check_typed(figure, "the figure")
    if not (figure.isascii() and FIGURE.fullmatch(figure)):
        raise _usage(f"{figure!r} is digits with at most a decimal point (548, 1.2)"
                     f"{_sign_hint(definition)}")
    return typed_value(figure)


def typed_value(figure: str) -> Decimal:
    """The number of a figure as it was typed and is kept: its commas mark thousands."""
    return Decimal(figure.replace(",", ""))


def _placed(text: str, scale: str | None, option: str,
            places: Sequence[str] = ()) -> tuple[Part, str]:
    """``<N>@<page>[:<scale>][/<place>]`` as a part; the scale is the command's when the part has none, and
    the place one of ``places``."""
    found = PLACED.fullmatch(text) if text.isascii() else None
    if found is None:
        raise _usage(f"{option} is <figure>@<page> or <figure>@<page>:<scale>, not {text!r}")
    figure, page, own, place = found.groups()
    if place is not None and place not in places:
        raise _usage(f"{option} {text!r}: " + (f"the place is one of {', '.join(places)}" if places
                                               else "it takes no place"))
    chosen = own or scale
    if chosen not in SCALES:
        raise _usage(f"{option} {text!r} needs a scale, its own or --scale: one of {', '.join(SCALES)}")
    if int(page) < 1:
        raise _usage("the page is 1 or more")
    return Part(figure, int(page), chosen, place), chosen


def _units(figure: str, scale: str, definition: MeasureDef) -> Decimal:
    """A figure of money or shares in whole units, exactly and more than 0."""
    with localcontext(Context(prec=len(figure) + 20)):
        units = _number(figure, definition) * SCALES[scale]
    if units <= 0:
        raise _usage("a figure is more than 0; what is not there is --effect absent")
    if units != units.to_integral_value():
        raise _usage(f"{figure} {scale} is not a whole number")
    return units.to_integral_value()


def _blank(item: str, definition: MeasureDef) -> Part:
    """``<place>@<page>`` of ``--unquantified``: the place is kept as it was said."""
    place, at, page = item.partition("@")
    if not definition.unquantified:
        raise _usage(f"--unquantified is not of {definition.id}")
    if not at or place not in definition.places or not (page.isascii() and page.isdecimal()):
        raise _usage(f"--unquantified is <place>@<page>, the place one of {', '.join(definition.places)}")
    return Part(None, int(page), None, place)


def _value(definition: MeasureDef, parts: Sequence[Part], below: Sequence[bool] = ()) -> Decimal:
    """``below`` says, part by part, which are printed as negative: it is given for ``signed_parts`` only."""
    if definition.unit in ("money", "shares"):
        amounts = [_units(p.figure, p.scale, definition) for p in parts]
        less = [p.place == TREASURY or negative
                for p, negative in zip(parts, below or [False] * len(parts), strict=True)]
        with localcontext(Context(prec=max(len(format(a, "f")) for a in amounts) + 5)):
            return sum((-a if n else a for a, n in zip(amounts, less, strict=True)), Decimal(0))
    typed = _number(parts[0].figure, definition)
    if typed <= 0:
        raise _usage("a figure is more than 0")
    if definition.unit == "per_share":
        return typed
    if typed > definition.maximum:
        raise PrintedMeasureError("printed_measure_out_of_range",
                                  f"{definition.id} is a percentage typed as printed (2.69 for 2.69 %): "
                                  f"{parts[0].figure} is over {definition.maximum}")
    with localcontext(Context(prec=len(parts[0].figure) + 10)):
        return typed / 100


def _check_definition(definition: str, quotes: Sequence[str], figures: Sequence[str]) -> None:
    """A definition is text: a row of figures and the sentence of the figure itself tell nothing of what
    the figure counts."""
    def said(text: str) -> str:
        return re.sub(r"\s+(?=%)", "", normalise_for_match(text)).rstrip(".,;: ")

    words = sum(1 for word in definition.split() if re.search(r"[^\W\d_]", word))
    # the sentence of the figure cut short is that sentence still: it holds the figure and is part of it
    holds = {Decimal(f.replace(",", "")) for f in figures} & printed_values(definition, MARKS)
    cut_short = holds and any(said(definition) in said(quote) for quote in quotes)
    if words < MIN_DEFINITION_WORDS or cut_short or said(definition) in {said(quote) for quote in quotes}:
        raise PrintedMeasureError("printed_measure_definition_not_text",
                                  "--definition is the passage of the report that tells what is counted and "
                                  f"what is not: {MIN_DEFINITION_WORDS} words or more, and not one of the "
                                  "--quote of the figure")


# 31.12.2025 is a date, not the figure of a column
DOTTED_DATE = re.compile(r"\d{1,2}\.\d{1,2}\.(?:\d{2}|\d{4})")


def _columns(tokens: Sequence[str]) -> Iterator[set[Decimal] | None]:
    """Each token of a text as a table reads it: the values of a figure of a column (marked, or of three
    digits or more, and no year), ``None`` for a word. A lone sign or a short note number is nothing."""
    for token in tokens:
        core = token.strip("()[]%€$£+-*")
        if not core:
            continue
        if not RUN.fullmatch(core) or DOTTED_DATE.fullmatch(core):
            yield None
        elif core.isdigit() and len(core) == 4 and 1900 <= int(core) <= 2100:
            yield None
        elif not core.isdigit() or len(core) >= 3:
            yield printed_values(core, MARKS)


def _recorded(figures: Sequence[Part]) -> set[Decimal]:
    """The figures the row of the measure may print: those recorded and, by parts, their sum."""
    values = [Decimal(p.figure.replace(",", "")) for p in figures if p.figure]
    if len(values) > 1 and len({p.scale for p in figures}) == 1:
        return {*values, sum(values)}
    return set(values)


MIN_SENTENCE_WORDS = 8  # a shorter line with a full stop may be a label that ends in an abbreviation
# what a short definition has and such a label has not: a colon, or a verb that tells what is counted
TELLS = re.compile(r":|(?<!\w)(?:es|son|incluyen?|excluyen?|recogen?|comprenden?|miden?|reflejan?|"
                   r"representan?|corresponden?|consisten?|calculan?|definen?|deducen?|is|are|includes?|"
                   r"excludes?|means|comprises?|represents|reflects|deducts|equals|consists)(?!\w)")
DOT_LEADERS = re.compile(r"(?:\s*[.…]){2,}|…")  # the points that lead the eye from a label to its figures


def _check_not_a_row(pdf: Path, definition: str, page: int, figures: Sequence[Part]) -> None:
    """A row of a table defines nothing: not one typed so that it ends in two figures, nor the label of one
    whose line goes on with figures, two or more, none of them the one recorded. A sentence the page ends
    with its full stop is no label (``MIN_SENTENCE_WORDS`` long, or with what ``TELLS``): the figures beside
    it are those of another column of the page."""
    said = normalise_for_match(definition)
    found = list(_columns(said.rstrip(".").split()))
    row = len(found) > 1 and found[-1] is not None and found[-2] is not None
    if not row:
        # each line as it is sought in, and with the words of a figure of spaced thousands held together
        # by an apostrophe, which is as long as the space: 4 500 is one column, not a 4 and a 500
        words = [[fold for word in DOT_LEADERS.sub(" ", grouped_row(line)).split(" ")
                  if (fold := normalise_for_match(word))] for line in pdf_text.rows(pdf, page)]
        lines = [" ".join(line) for line in words if line]
        text = " ".join(lines)
        marked = " ".join(word.replace(" ", "'") for line in words for word in line)
        ends = list(accumulate(len(line) + 1 for line in lines))  # past the space that follows each line
        beside = []
        for match in _whole_words(said).finditer(text):
            stop = ends[bisect_right(ends, match.end())] - 1
            columns: list[set[Decimal]] = []
            sentence = ((said.endswith(".") or text.startswith(".", match.end()))
                        and (len(said.split()) >= MIN_SENTENCE_WORDS or TELLS.search(said) is not None))
            for values in _columns([] if sentence else marked[match.end():stop].split()):
                if values is None:
                    break
                columns.append(values)
            beside.append(columns)
        wanted = _recorded(figures)
        row = bool(beside) and all(len(c) >= 2 and not wanted & set().union(*c) for c in beside)
    if row:
        raise PrintedMeasureError("printed_measure_definition_not_text",
                                  "--definition is a row of a table, not the text that tells what is counted "
                                  "and what is not: quote the sentence or the note that defines the measure, "
                                  "with its full stop")


def _quoted_on(pdf: Path, quotes: Sequence[str], pages: Sequence[int]) -> dict[int, list[str]]:
    """The quotations each page holds. Every quotation is on one of the pages of the figures."""
    held: dict[int, list[str]] = {page: [] for page in pages}
    for quote in quotes:
        refusals: list[PageQuoteError] = []
        found = False
        for page in held:
            try:
                check_on_page(pdf, page, [quote], BACKS)
            except PageQuoteError as exc:
                if exc.code not in ("page_quote_not_on_page", "page_figure_not_quoted"):
                    raise
                refusals.append(exc)
            else:
                held[page].append(parted_columns(pdf, page, quote))
                found = True
        if not found and refusals:
            # a page that holds the words but cuts a figure says more than the pages that do not
            cut = [r for r in refusals if r.code == "page_figure_not_quoted"]
            if cut or len(held) == 1:
                raise (cut or refusals)[0]
            raise PageQuoteError("page_quote_not_on_page",
                                 f"{quote!r} is on none of the pages {', '.join(map(str, held))} of "
                                 f"{pdf.name}: {pdf_text.quote_as_printed(pdf, *held)}")
    return held


def _check_figure(pdf: Path, part: Part, held: Mapping[int, Sequence[str]], marks: Collection[str]) -> None:
    printed, quotes = part.figure.replace(",", ""), [MINUS.sub("(", q) for q in held[part.page]]
    check_quoted(printed, quotes, part.page, marks, lambda: why_unproven(pdf, part.page, printed, quotes))


def _only_negative(figure: str, quotes: Sequence[str], marks: Collection[str]) -> bool:
    """Every printing of the figure in the quotations has a minus before it or is in parentheses."""
    return _printed_signs(figure, quotes, marks) == {True}


def typed_above_its_print(part: Part, quotes: Sequence[str]) -> bool:
    """A figure added as it is that some quotation prints with a minus or in parentheses."""
    return (not part.subtracted and part.figure is not None
            and True in _printed_signs(part.figure, quotes, ()))


def _printed_signs(figure: str, quotes: Sequence[str], marks: Collection[str]) -> set[bool]:
    """How the figure is printed in the quotations: ``True`` for a printing with a minus before it or in
    parentheses, ``False`` for one without."""
    printings = []
    for folded, start, end in _printings(figure, quotes, marks):
        before = folded[:start]
        opened, closed = OPENED.search(before), CLOSED.match(folded, end)
        # a quotation that starts or ends between a figure and its bracket does not hide it
        starts, ends = not before.strip(" €$£"), not folded[end:].strip(" %")
        printings.append(bool(SIGNED.search(before) or (opened and (closed or ends)) or (closed and starts)))
    return set(printings)


def _printings(figure: str, quotes: Sequence[str], marks: Collection[str]) -> Iterator[tuple[str, int, int]]:
    """Where the quotations print the figure: the folded quotation, and where the figure starts and ends."""
    wanted = Decimal(figure.replace(",", ""))
    for quote in quotes:
        folded = fold(quote)
        for start, end, values in figure_runs(MINUS.sub("(", folded), marks):  # as long as the folded one
            if wanted in values:
                yield folded, start, end


def _certain_signs(figure: str, quotes: Sequence[str], marks: Collection[str]) -> set[bool | None]:
    """As ``_printed_signs``, for a part that is added with its sign: ``None`` for a printing whose sign
    cannot be told."""
    signs: set[bool | None] = set()
    for folded, start, end in _printings(figure, quotes, marks):
        before = folded[:start]
        opened, closed = BRACKETED[0].search(before), BRACKETED[1].match(folded, end)
        dash = DASHED.search(before)
        # after a number a dash may be a minus, a subtraction, a range or the next column
        if dash and _after_number(before[:dash.start()]):
            dash = None
        if opened and closed and not before[:opened.start()].rstrip().endswith("-"):
            signs.add(True)
        elif dash and not NEAR[1].match(folded, end):
            signs.add(True)
        elif NEAR[0].search(before) or NEAR[1].match(folded, end):
            signs.add(None)
        else:
            signs.add(False)
    return signs


def _typed_against_page(sign: str, figure: str, quotes: Sequence[str], marks: Collection[str], *,
                        signed: bool, brackets_either: bool = False) -> bool:
    """The one rule of a typed sign: a sign the page prints always wins. One is typed only for a figure
    printed with none (or with what cannot be told), or in brackets where the brackets may mean either.
    ``signed``: the measure adds parts of both signs, where a dash after a number may be no minus."""
    for folded, start, end in _printings(figure, quotes, marks):
        before = folded[:start]
        plus = PLUSSED.search(before)
        if plus and not _after_number(before[:plus.start()]):  # the plus of a sum is no sign
            if sign == "-":
                return True
        elif sign == "+":
            dash = DASHED.search(before)
            minus = (dash is not None and not (signed and _after_number(before[:dash.start()]))
                     and (before[:dash.start()].endswith("(") or not NEAR[1].match(folded, end)))
            bracketed = BRACKETED[0].search(before) and BRACKETED[1].match(folded, end)
            if minus or (bracketed and not brackets_either):
                return True
    return False


def _in_brackets(figure: str, quotes: Sequence[str], marks: Collection[str]) -> bool:
    """Every printing is in brackets, with or without their unit (``(500 MEUR)``)."""
    found = [bool(BRACKETED[0].search(folded[:start]) and BRACKETED[1].match(folded, end))
             for folded, start, end in _printings(figure, quotes, marks)]
    return bool(found) and all(found)


def _after_number(before: str) -> bool:
    """After a number a mark may be a minus, a plus, an operation, a range or the next column."""
    return before.rstrip().endswith(tuple("0123456789%)"))


def _ask_signs(definition: MeasureDef, figures: Sequence[Part], given: Sequence[tuple[str, str]] | None,
               negative: bool | None, held: Mapping[int, Sequence[str]],
               marks: Mapping[int, Collection[str]]) -> None:
    """Where the page prints no sign next to any figure, the order of the account says nothing of which adds
    and which takes: each one is typed, with --part, or --negative for one --value. ``given`` is each part as
    typed, and its sign."""
    for f in figures:
        quotes, seen = held[f.page], marks[f.page]
        if (True in _certain_signs(f.figure, quotes, seen)
                or _typed_against_page("-", f.figure, quotes, seen, signed=True)):
            return
    if given is None:
        missing = [] if negative else [f"{figures[0].figure}@{figures[0].page}"]
    else:
        missing = [text for text, sign in given if not sign]
    if missing:
        ways = "; ".join(f"--part=+{text} or --part=-{text}" for text in missing)
        raise PrintedMeasureError("printed_measure_negative",
                                  f"the page prints no sign next to any figure of {definition.id}, so each "
                                  "one's is typed (+ adds to the result, - takes from it): say it for "
                                  f"{ways}")


def _minus_unread(figure: str, quotes: Sequence[str], marks: Collection[str]) -> bool:
    """A figure that is taken as positive and is printed with what may be a minus."""
    if _only_negative(figure, quotes, marks):  # read as negative: its own refusals and options say so
        return False
    return any(LOOSE[0].search(folded[:start]) or LOOSE[1].match(folded, end)
               or (BRACKETED[0].search(folded[:start]) and BRACKETED[1].match(folded, end))
               for folded, start, end in _printings(figure, quotes, marks))


def _check_group_passage(passage: str, quotes: Sequence[str]) -> None:
    """The passage is one that says the figures are the group's: not the figure's own quotation."""
    own = " ".join(passage.split()).casefold()
    figures = [" ".join(q.split()).casefold() for q in quotes]
    if any(own in q or q in own for q in figures) or not says_group(passage):
        raise PrintedMeasureError("printed_measure_no_group_passage",
                                  "--group-quote is the passage that says the accounts or the "
                                  "figures are the group's: not the quotation of the figure, saying what "
                                  "is consolidated or naming the group "
                                  f"({GROUP_WORDS}), and not denying it")


# the loans are recorded without debt securities: a line that names them holds them, unless it leaves them out
DEBT_SECURITIES = re.compile(
    r"\b(?:debt securities|debt instruments?|bonds?|titoli|schuldverschreibungen|anleihen?|"
    r"titres? de créances?|(?:valores|instrumentos)(?: representativos)? de(?: la)? deuda|renta fija|"
    # «obligations» as a security: not what somebody is bound to
    r"(?<!credit )(?<!performance )(?<!contractual )(?<!lease )(?<!payment )"
    r"obligations(?! (?:of|under|to)\b))"
    r"\b", re.I)
# what else a line of loans says it leaves out, before the securities
_ALSO_OUT = (r"(?:reverse repos?|reverse repurchase agreements?|repos|credit institutions|central banks|"
             r"banks|money market (?:loans|assets)|adquisiciones temporales(?: de activos)?|"
             r"entidades de crédito|bancos centrales)")
LEFT_OUT = re.compile(
    r"\b(?:net of|al netto (?:dei|degli|delle)|excluding|excl\.?|without|other than|not including|"
    r"exclusive of|no incluy(?:e|en|endo)|sin(?: incluir)?|excluid[oa]s?|excepto|esclus[oi]|ohne|hors|sans)"
    r"\s+(?:(?:the|los|las)\s+)?(?:" + _ALSO_OUT + r"(?:\s*,\s*|\s+(?:and|or|y|ni)\s+))*$", re.I)
# bonds the bank has issued are owed by it: no line of what it holds
ISSUED = re.compile(r"\s+(?:issued|emitidos|emitted|emessi|émises)\b(?!\s+by\b)", re.I)


def names_debt_securities(words: Sequence[str]) -> bool:
    """Whether a line of loans, by what is quoted of it, holds debt securities too."""
    said = [" ".join(text.split()) for text in words]
    return any(not LEFT_OUT.search(text[:found.start()]) and not ISSUED.match(text, found.end())
               for text in said for found in DEBT_SECURITIES.finditer(text))


def add_printed_measure(
        store: Store, *, company_id: str, measure: str, fiscal_year: int, pdf: Path, quotes: Sequence[str],
        reason: str, facts: Sequence[Fact], today: date, reporting_currency: str | None,
        value: str | None = None, scale: str | None = None, page: int | None = None,
        parts: Sequence[str] = (), effect: str | None = None, currency: str | None = None,
        definition: str | None = None, definition_page: int | None = None, basis: str | None = None,
        appraiser: str | None = None, holders: str | None = None, later: str | None = None,
        later_quote: str | None = None, later_page: int | None = None, later_until: int | None = None,
        basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
        published: str | None = None, folder: Path | None = None, own_companies: Sequence[str] = (),
        negative: bool | None = None, report: dict[str, str] | None = None,
        at_most: str | None = None, absent: bool | None = None, kind: str = "general",
        qualifiers: Mapping[str, str] | None = None,
        unquantified: Sequence[str] = (), group_quote: str | None = None,
        group_page: int | None = None) -> PrintedMeasure:
    """Record a measure after every check; nothing is written if one fails (a refused command leaves no
    row, no document and no file)."""
    found = catalogue().get(measure)
    if found is None:
        raise PrintedMeasureError("printed_measure_unknown", f"unknown measure {measure!r}: one of "
                                                             f"{', '.join(catalogue())}")
    if fiscal_year < 1900:
        raise _usage("the fiscal year is a year")
    if not reason.strip():
        raise _usage("a printed measure needs a justification (--reason)")
    for option, text in (("--reason", reason), ("--appraiser", appraiser), ("--definition", definition)):
        _check_typed_text(option, text)

    # what the measure is, and what it asks for
    if absent:  # an answer, not an effect: it is stored as the effect "absent", which counts as 0
        if not found.absent:
            takes = ", ".join(m.id for m in catalogue().values() if m.absent)
            raise _usage(f"--absent is of {takes} only" if takes
                         else "no measure of the catalogue takes --absent")
        if effect not in (None, "absent"):
            raise _usage(f"--absent says there is none: it goes with no --effect {effect}")
        if negative:
            raise _usage("--absent says there is none: it goes with no --negative")
        if currency is not None:
            raise _usage("--absent says there is none: it goes with no --currency")
        effect = "absent"
    elif found.effect != (effect is not None) or effect not in (None, *EFFECTS):
        raise _usage(f"--effect {'|'.join(EFFECTS)} is compulsory for the measures that have one and for "
                     f"no other; {measure} {'has' if found.effect else 'has not'} one")
    if measure in NAV:
        if basis not in BASES or not (appraiser or "").strip():
            raise _usage(f"{measure} needs --basis {'|'.join(BASES)} and --appraiser")
    elif basis is not None or appraiser is not None:
        raise _usage(f"--basis and --appraiser are of {' and '.join(NAV)} only")
    if (measure == "nav") != (holders is not None) or holders not in (None, *HOLDERS):
        raise _usage(f"--holders {'|'.join(HOLDERS)} is compulsory for nav and for nothing else")
    if negative and not found.negative:
        raise _usage(f"--negative is of {', '.join(m.id for m in catalogue().values() if m.negative)} only")
    given_later = (later, later_quote, later_page, later_until)
    if any(v is not None for v in given_later):
        if measure != "debt_due_3y" or effect is not None or any(v is None for v in given_later):
            raise _usage("--later, --later-quote, --later-page and --later-until go together, with "
                         "debt_due_3y only")

    if measure == "total_leases" and any(f.source == Source.SEC_XBRL for f in facts):
        raise _usage("total_leases is not recorded for an SEC filer: its debt concepts can hold the leases")
    zero = (found.zero and at_most is None and not parts and value is not None
            and _number(value, found) == 0)
    if at_most is not None:
        if not found.at_most or value is not None or parts or effect is not None or page is None:
            raise _usage("--at-most is of total_leases, with --page and --scale, in place of --value")
        value = at_most

    said = _qualified(found, kind, qualifiers or {}, absent=effect == "absent")
    if measure == "customer_loans" and names_debt_securities(
            [*quotes, *([definition] if definition else [])]):
        raise PrintedMeasureError("printed_measure_loans_with_bonds",
                                  "the line quoted holds debt securities: record the loans of the line "
                                  "without bonds (the note of loans to customers has it)")
    digest = sha256_file(pdf)
    if url is None and folder is not None:  # a page we printed: the address it was printed from
        url = docmarks.address_of(store, digest)
    parent_only = docmarks.PARENT_ONLY in docmarks.marks_of(store, digest)
    if (group_quote is None) != (group_page is None):
        raise _usage("--group-quote and --group-page go together")
    if parent_only and group_quote is None:
        raise PrintedMeasureError("printed_measure_no_group_passage",
                                  "the document holds the parent company's accounts: a figure read in it "
                                  "needs the passage that says it is the group's (--group-quote, "
                                  "--group-page)")

    plus: set[int] = set()  # the figures said to be a charge: +<figure>
    if found.charge:
        if value is not None and value.startswith("+"):
            value, plus = value[1:], {0}
        plus |= {i for i, p in enumerate(parts) if p.startswith("+")}
        parts = [p.removeprefix("+") for p in parts]
        if plus and negative:
            raise _usage("+<figure> says it is a charge and --negative that it is a release: give one")

    # the figure and its pages
    scaled = found.unit in ("money", "shares")
    if effect == "absent":
        if value is not None or parts or page is None or scale not in (None, "units"):
            raise _usage("--effect absent takes --page and a passage, and no figure")
        figures = [Part(None, page, None)]
    elif parts:
        if not scaled or value is not None or page is not None:
            raise _usage("--part is for money and shares, in place of --value and --page")
        least = 1 if found.places or found.sign_asked else MIN_PARTS
        if not least <= len(parts) <= MAX_PARTS:
            raise _usage(f"give from {least} to {MAX_PARTS} parts, not {len(parts)}")
        # with signed parts, +<figure> or -<figure> says the sign the quotation does not settle
        given_parts = [(p[1:], p[0]) if found.signed_parts and p[:1] in ("+", "-") else (p, "")
                       for p in parts]
        if found.magnitudes:  # a refund of a charge is -<figure>
            given_parts = [(p[1:], p[0]) if p[:1] in ("+", "-") else (p, "") for p in parts]
        figures = [replace(_placed(p, scale, "--part", found.places)[0], typed_sign=sign or None)
                   for p, sign in given_parts]
        if any(sign and f.place == TREASURY for f, (_, sign) in zip(figures, given_parts, strict=True)):
            raise _usage(f"a /{TREASURY} part is subtracted: it takes no sign")
        if found.place_required and any(f.place is None for f in figures):
            raise _usage(f"every part of {measure} says its place: /{'|'.join(found.places)}")
        if found.signed_parts and negative:
            raise _usage("a part takes the sign it is printed with: no --negative with --part")
        if found.unit == "shares" and TREASURY in found.places:
            held = sum(f.place == TREASURY for f in figures)
            if not held or len(figures) - held != 1:  # two issued ones would be added up in silence
                raise _usage(f"the parts of {measure} are one figure of the shares issued (no place) and "
                             f"the /{TREASURY} ones; the number outstanding alone is --value")
    else:
        if found.place_required:
            raise _usage(f"{measure} says where each figure was booked: --part, not --value")
        if value is None or page is None:
            raise _usage("give --value and --page, or --part")
        if scaled and scale not in SCALES:
            raise _usage(f"--scale is one of {', '.join(SCALES)}, not {scale!r}")
        if not scaled and scale not in (None, "units"):
            raise _usage(f"{measure} is typed as printed: it takes no --scale")
        figures = [Part(value, page, scale if scaled else None)]
    blanks = [_blank(item, found) for item in unquantified]
    if blanks and not parts:
        raise _usage("--unquantified goes with the amounts that are printed, each in a --part: a year with "
                     "no amount at all is not recorded")
    if any(f.page < 1 for f in (*figures, *blanks)):
        raise _usage("the page is 1 or more")

    total = None
    signs: list[bool] = []  # figure by figure, printed only as negative
    unread = ""  # a figure taken as positive next to what may be a minus
    mixed = False  # charges printed some with a minus and some without, and none typed as a refund
    stored_currency = None
    if currency is not None and found.unit not in ("money", "per_share"):
        raise _usage("--currency is of money and figures per share")
    if found.unit in ("money", "per_share") and effect != "absent":
        stored_currency = currency or reporting_currency
        if found.unit == "per_share" and (stored_currency != "EUR" or reporting_currency != "EUR"):
            raise PrintedMeasureError("per_share_currency_later",
                                      "a figure per share is accepted in euros only in this phase")
        if reporting_currency is None:
            raise PrintedMeasureError("printed_measure_currency",
                                      "the company has no reporting currency stored: fetch it again "
                                      "(valor fetch)")
        if stored_currency != reporting_currency:
            raise PrintedMeasureError("printed_measure_currency",
                                      f"the company reports in {reporting_currency}, not {stored_currency}: "
                                      "record the figure in the reporting currency")
    if effect != "absent":
        total = Decimal(0) if zero else _value(found, figures)
    if zero:  # the page says there are none and prints no figure
        figures = [Part(None, page, None)]

    after = None
    if later is not None:
        part, chosen = _placed(later, scale, "--later")
        amount = _units(part.figure, chosen, found)
        if amount > total:
            raise PrintedMeasureError("printed_measure_later_exceeds",
                                      "--later is part of the debt due: it cannot be larger")
        if not later_until > fiscal_year + 3:
            raise PrintedMeasureError("printed_measure_later_too_soon",
                                      f"debt moved to {later_until} still falls due within the three years "
                                      f"after {fiscal_year}")
        after = Later(amount, part.figure, part.page, chosen, " ".join(later_quote.split()), later_page,
                      later_until)

    if (definition is None) != (definition_page is None):
        raise _usage("--definition and --definition-page go together")
    if found.needs_definition and definition is None and effect != "absent":
        raise PrintedMeasureError("printed_measure_no_definition",
                                  f"{measure} needs the definition the company prints (--definition, "
                                  "--definition-page)")

    # the pages: the quotations, each figure, the event and the definition
    placed = [*figures, *blanks,
              *([] if after is None else [Part(after.figure, after.page, after.scale)])]
    with _as_printed():
        check_quotes(quotes, BACKS, max(MAX_QUOTES, len(placed)))
        held = _quoted_on(pdf, quotes, [f.page for f in placed])
        for blank in blanks:  # no figure is looked for on its page, so a passage of it has to be quoted
            if not held[blank.page]:
                said_of = f"--unquantified {blank.place}@{blank.page}"
                raise PrintedMeasureError("printed_measure_quote_not_on_page",
                                          f"{said_of} needs a --quote of page {blank.page}: the passage that "
                                          "names what has no amount")
        marks = {page: quoted_marks(pdf, page, held[page]) for page in held}
        if effect != "absent" and not zero:
            for part in placed:
                if part.figure is not None:
                    _check_figure(pdf, part, held, marks[part.page])
            signs = [_only_negative(f.figure, held[f.page], marks[f.page]) for f in figures]
            said_by_hand = (["+" if i in plus else "" for i in range(len(figures))] if found.charge
                            else [sign for _, sign in given_parts] if parts and found.magnitudes else [])
            for part, sign in zip(figures, said_by_hand, strict=False):
                if sign and _typed_against_page(sign, part.figure, held[part.page], marks[part.page],
                                                signed=False, brackets_either=True):
                    raise PrintedMeasureError("printed_measure_negative",
                                              f"{sign}{part.figure}: the quotation prints {part.figure} the "
                                              "other way, and a printed sign stands")
            if found.charge:  # keep what was said over the page, and only that
                signs = [below or _in_brackets(f.figure, held[f.page], marks[f.page])
                         for f, below in zip(figures, signs, strict=True)]
                said_sign = ["+" if below and i in plus else "-" if negative and not below else None
                             for i, below in enumerate(signs)]
                figures = [replace(f, typed_sign=s) for f, s in zip(figures, said_sign, strict=True)]
                signs = [below and i not in plus for i, below in enumerate(signs)]
            added = [below for f, below in zip(figures, signs, strict=True)
                     if f.place != TREASURY and not found.magnitudes]  # charges add up with either sign
            if found.sign_asked:
                _ask_signs(found, figures, given_parts if parts else None, negative, held, marks)
            if parts and found.magnitudes:  # the page may bracket every charge: a refund is said, not read
                if len(set(signs)) > 1 and not any(sign == "-" for _, sign in given_parts):
                    mixed = True
                refunds = [sign == "-" for _, sign in given_parts]
                if negative and not any(refunds):  # as with a release: with no refund typed, all of it is one
                    if any(sign == "+" for _, sign in given_parts):
                        raise _usage("+<figure> says it is a charge and --negative that the year is a net "
                                     "refund: give one")
                    figures = [replace(f, typed_sign=None if below else "-")
                               for f, below in zip(figures, signs, strict=True)]
                    refunds = [True] * len(figures)
                signs = refunds
                total = _value(found, figures, signs)
            if parts and found.signed_parts:
                signs = []
                for part, (text, sign) in zip(figures, given_parts, strict=True):
                    read = ({False} if part.place == TREASURY
                            else _certain_signs(part.figure, held[part.page], marks[part.page]))
                    if sign and _typed_against_page(sign, part.figure, held[part.page], marks[part.page],
                                                   signed=True):
                        raise PrintedMeasureError(
                            "printed_measure_negative",
                            f"--part={sign}{text}: the quotation prints {part.figure} the other way")
                    if not sign and (len(read) != 1 or None in read):
                        why, way = (
                            ("is quoted both with and without a minus",
                             "quote a narrower passage, one that prints it once") if read == {True, False}
                            else ("has next to it a dash or a bracket that may or may not be a minus",
                                  f"say it in the part, --part=-{text} to subtract it or --part=+{text} to "
                                  "add it"))
                        raise PrintedMeasureError("printed_measure_negative",
                                                  f"{part.figure} {why}, so its sign cannot be told: {way}")
                    signs.append(sign == "-" if sign else True in read)
                total = _value(found, figures, signs)
            elif parts and any(added) and not all(added):
                raise PrintedMeasureError("printed_measure_negative",
                                          "some parts are printed with a minus or in parentheses and others "
                                          "are not: they cannot be added; record the total the document "
                                          "prints (--value), or leave it out")
            own_signs = found.magnitudes or (parts and found.signed_parts)  # the sign is not the page's alone
            if found.negative and not negative and not own_signs:
                lone = [f for f, below in zip(figures, signs, strict=True)
                        if below and f.place != TREASURY]
                if lone and found.charge and _typed_against_page(
                        "+", lone[0].figure, held[lone[0].page], marks[lone[0].page], signed=False,
                        brackets_either=True):
                    raise PrintedMeasureError(
                        "printed_measure_negative",
                        f"{lone[0].figure} is printed with a minus: if it is a net release, add --negative; "
                        "if the page prints its charges that way, quote where this one is printed without a "
                        "minus or in brackets")
                if lone and found.charge:
                    way = "--part=+" if parts else "--value=+"
                    raise PrintedMeasureError(
                        "printed_measure_negative",
                        f"{lone[0].figure} is printed only with a minus or in parentheses: if it is a net "
                        f"release, add --negative; if it is a charge that the page prints that way, say "
                        f"{way}{lone[0].figure}")
                if lone:
                    raise PrintedMeasureError("printed_measure_negative",
                                              f"{lone[0].figure} is printed only with a minus or in "
                                              "parentheses: if it is a loss or a net cash, add --negative; "
                                              "if not, quote where it is printed without")
            if negative and (plussed := next((f.figure for f in figures if f.place != TREASURY
                    and _typed_against_page("-", f.figure, held[f.page], marks[f.page],
                                            signed=found.signed_parts)), None)):
                raise PrintedMeasureError("printed_measure_negative",
                                          f"--negative: the quotation prints {plussed} with a plus, and a "
                                          "printed sign stands")
            # a loss said of a figure of either sign that the page does not print as one is a typed sign
            if negative and found.signed_parts and not parts and not signs[0]:
                figures = [replace(figures[0], typed_sign="-")]
        said_apart = found.signed_parts and (parts or found.effect)  # each part's sign, or --effect, says it
        if not (said_apart or negative or zero or effect == "absent"):
            unread = "" if found.magnitudes else next((f.figure for f in figures if f.place != TREASURY
                           and _minus_unread(f.figure, held[f.page], marks[f.page])), "")
        if after is not None:
            check_quotes([after.quote], BACKS)
            check_on_page(pdf, after.quote_page, [after.quote], BACKS)
            if Decimal(after.until) not in printed_values(MINUS.sub("(", after.quote)):
                raise PrintedMeasureError("printed_measure_year_not_quoted",
                                          f"the passage of the event does not print {after.until}")
        if group_quote is not None:
            check_quotes([group_quote], BACKS)
            _check_group_passage(group_quote, quotes)
            check_on_page(pdf, group_page, [group_quote], BACKS)
        if definition is not None:
            check_quotes([definition], BACKS)
            _check_definition(definition, quotes, [f.figure for f in figures if f.figure is not None])
            check_on_page(pdf, definition_page, [definition], BACKS)
            _check_not_a_row(pdf, definition, definition_page, figures)

    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise PrintedMeasureError("printed_measure_unknown_company", f"no company {company_id!r}")
    years = Grid(list(facts), basis_events).years
    if fiscal_year not in years:
        raise PrintedMeasureError("printed_measure_year_not_stored",
                                  f"fiscal year {fiscal_year} is not stored for this company (stored: "
                                  f"{', '.join(map(str, years))})")

    # parts that are subtracted can leave nothing, or less than nothing (shares have their own words below)
    summed = bool(parts) and found.unit != "shares" and (
        found.signed_parts or any(f.place == TREASURY for f in figures)
        or (found.magnitudes and any(signs)))
    turns = found.signed_parts and found.effect  # the size is kept, and --effect says which way it goes
    if found.magnitudes and negative and total >= 0:
        raise _usage("--negative is of a year that ends in a net refund: the parts do not add up to less "
                     "than zero")
    if summed and found.magnitudes and total < 0 and not negative:
        raise PrintedMeasureError("printed_measure_negative",
                                  "the parts add up to less than zero: if the year ends in a net refund, add "
                                  "--negative")
    if summed and total < 0 and not (found.negative or turns):
        raise PrintedMeasureError("printed_measure_negative",
                                  f"the parts add up to less than zero and {measure} cannot be below zero")
    if summed and total == 0 and found.effect:
        raise _usage("the parts add up to nothing: that is --effect absent")
    if summed and total == 0 and found.magnitudes:  # a year of charges and refunds that cancel is none
        raise _usage("the parts add up to nothing: a figure is more than 0")
    if summed and total == 0 and not (found.zero or found.negative):
        raise _usage("the parts add up to nothing: a figure is more than 0")
    if parts:  # as the value holds each one; the size kept with an effect turns a sum below zero round
        turned = found.signed_parts and found.effect is True and total < 0
        figures = [replace(f, subtracted=(f.place == TREASURY or (found.signed_parts and below)) != turned
                           or (found.magnitudes and below))  # a refund
                   for f, below in zip(figures, signs, strict=True)]
    if parts and turns:
        total = total.copy_abs()  # --effect says which way it goes
    if found.unit == "shares" and total is not None and total <= 0:
        raise _usage("the treasury shares are not fewer than the shares issued")
    grid = Grid(list(facts), basis_events)
    if "as_of" in said:
        first = grid.period_start(years[0]) or f"{years[0]}-01-01"
        if not first <= said["as_of"] <= today.isoformat():
            raise _usage(f"--as-of is from {first}, the first year of the report, to today, {today}: not "
                         f"{said['as_of']}")
    close = grid.period_end(fiscal_year)
    if found.as_of_close and "as_of" in said and said["as_of"] != close:
        raise PrintedMeasureError("printed_measure_as_of_not_close",
                                  f"--as-of of {measure} is the close of fiscal {fiscal_year}, {close}")

    if negative and total is not None and not found.magnitudes:  # charges are added up with their signs
        total = total.copy_negate()

    bound = None
    if at_most is not None:  # the figure is the ceiling; what counts is zero
        bound, total = total, Decimal(0)

    row = (company_id, measure, fiscal_year, None if total is None else format(total, "f"), effect,
           stored_currency, json.dumps([f.as_dict() for f in (*figures, *blanks)]),
           json.dumps([" ".join(q.split()) for q in (*quotes, *([group_quote] if group_quote else []))],
                      ensure_ascii=False),
           None if definition is None else " ".join(definition.split()), definition_page, basis,
           None if appraiser is None else appraiser.strip(), holders,
           None if after is None else json.dumps({**asdict(after), "amount": format(after.amount, "f")},
                                                 ensure_ascii=False),
           None if bound is None else format(bound, "f"),
           json.dumps(said, ensure_ascii=False) if said else None, group_page)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    created = _write(store, row, (reason.strip(), stamp), pdf=pdf, today=today, url=url, published=published,
                     folder=folder, companies={company_id, *own_companies}, report=report, said=said)
    if docmarks.printed_from_register(pdf):
        docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE)
    if unread and report is not None:  # recorded as before: the answer asks to look
        report["minus"] = (f"the page prints a minus sign, or what may be one, next to {unread}, and it "
                           "was recorded as positive: check it; if it is below zero, remove the record and "
                           "say so with --negative or --effect")
    if mixed and report is not None:
        report["minus"] = ("some parts are printed with a minus or in parentheses and others are not, and "
                           "all were added: if one is a refund, remove the record and type it "
                           "--part=-<figure>@<page>/<place>")
    return replace(created, marks=docmarks.marks_of(store, digest))


def _check_store(store: Store, company_id: str, measure: str, fiscal_year: int,
                 value: str | None, qualifiers: Mapping[str, str]) -> None:
    """Against what is in force: one entry per measure and year, no more debt due than debt, and a part of
    a capital said of the same perimeter, model and date as the capital."""
    held = {r.measure: r for r in printed_measures_for(store, company_id) if r.fiscal_year == fiscal_year}
    if measure in held:
        raise PrintedMeasureError("printed_measure_exists",
                                  f"there is already a {measure} in force for fiscal {fiscal_year}: remove "
                                  "it first (`valor printed-measure <company> remove <id>`)")
    capital = held.get(SAME_CAPITAL.get(measure, ""))
    if capital is not None:
        theirs = capital.qualifiers or {}
        for ident in (q for q in qualifiers if q in theirs and qualifiers[q] != theirs[q]):
            raise PrintedMeasureError("printed_measure_qualifiers_differ",
                                      f"{qualifier_defs()[ident].option} of {measure} is "
                                      f"{qualifiers[ident]} and that of the {capital.measure} of fiscal "
                                      f"{fiscal_year} is {theirs[ident]}: the deferred taxes are those of "
                                      "that capital")
    pair = {"debt_due_3y": "total_debt", "total_debt": "debt_due_3y"}
    other = held.get(pair.get(measure, ""))
    if value is None or other is None or other.value is None:
        return
    due, total = (Decimal(value), other.value) if measure == "debt_due_3y" else (other.value, Decimal(value))
    if due > total:
        raise PrintedMeasureError("due_exceeds_total",
                                  f"the debt due in three years ({due}) would exceed the total debt "
                                  f"({total}) of fiscal {fiscal_year}: check scales and parts")


def _write(store: Store, row: tuple, tail: tuple[str, str], *, pdf: Path, today: date, url: str | None,
           published: str | None, folder: Path | None, companies: set[str],
           report: dict[str, str] | None, said: Mapping[str, str],
           image: str | None = None) -> PrintedMeasure:
    """The row and, with ``url``, the PDF as a document; on a refusal no file this call wrote remains."""
    company_id, measure, fiscal_year, value = row[:4]
    digest = sha256_file(pdf)
    address = redact_url_secrets(url, allow=BENIGN_PARAMETERS) if url else None
    ours = [] if folder is None else [folder / f"{digest}.pdf", folder / f"{digest}.txt"]
    before = {path for path in ours if path.exists()}
    committed = False
    try:
        _check_store(store, company_id, measure, fiscal_year, value, said)  # before any file is written
        with _as_printed():
            kept = (_stored_document(store, digest, address, published, companies) if url else None)
            document = (_document(pdf, digest, company_id, address, published, folder, today)
                        if address and not kept else None)
        try:
            with store.atomic() as db:
                _check_store(store, company_id, measure, fiscal_year, value, said)  # under the write lock
                if document is not None:
                    store.upsert_document(document)
                cur = db.execute(
                    """INSERT INTO printed_measure (company_id, measure, fiscal_year, value, effect,
                           currency, printed, quotes, definition, definition_page, basis, appraiser,
                           holders, later, at_most, qualifiers, group_page, pdf_sha256, pdf_path, reason,
                           created_at, image)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (*row, digest, str(pdf.resolve()), *tail, image))
        except sqlite3.IntegrityError as exc:
            raise PrintedMeasureError("printed_measure_exists",
                                      f"there is already a {measure} in force for {fiscal_year}") from exc
        committed = True
        assert cur.lastrowid is not None
        if report is not None and url:
            report["document"] = "already stored" if kept else "stored"
        return _get(store, cur.lastrowid)
    except BaseException:  # an interrupt too
        if not committed:
            for path in ours:
                if path not in before and not _pointed_at(store, path):
                    path.unlink(missing_ok=True)
        raise


def _row(row: sqlite3.Row) -> PrintedMeasure:
    data = dict(row)
    later = None
    if data["later"] is not None:
        later = json.loads(data["later"])
        later = Later(**{**later, "amount": Decimal(later["amount"])})
    return PrintedMeasure(**{
        **data, "value": None if data["value"] is None else Decimal(data["value"]),
        "printed": tuple(Part(**p) for p in json.loads(data["printed"])),
        "quotes": tuple(json.loads(data["quotes"])), "later": later,
        "at_most": None if data.get("at_most") is None else Decimal(data["at_most"]),
        "qualifiers": None if data.get("qualifiers") is None else json.loads(data["qualifiers"]),
        "image": None if data.get("image") is None else json.loads(data["image"])})


def _get(store: Store, ident: int) -> PrintedMeasure:
    return _row(store.conn.execute("SELECT * FROM printed_measure WHERE id = ?", (ident,)).fetchone())


def remove_printed_measure(store: Store, company_id: str, ident: int, *,
                           now: datetime | None = None) -> PrintedMeasure:
    found = store.conn.execute("SELECT measure, fiscal_year, removed_at FROM printed_measure WHERE id = ? "
                               "AND company_id = ?", (ident, company_id)).fetchone()
    if found is None or found["removed_at"] is not None:
        raise PrintedMeasureError("printed_measure_not_found",
                                  f"no printed measure {ident} in force for this company")
    count = active_share_count(store, company_id)
    if count is not None and found["measure"] == "diluted_shares" \
            and count.reference["basis"] == DILUTED_BASIS \
            and count.reference["fiscal_year"] == found["fiscal_year"]:
        raise PrintedMeasureError("printed_measure_backs_share_count",
                                  f"share count {count.id} was checked against this measure: remove the "
                                  f"count first (`valor share-count remove {count.id}`)")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE printed_measure SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                   (stamp, ident))
    return _get(store, ident)


def printed_measures_for(store: Store, company_id: str, *,
                         include_removed: bool = False) -> list[PrintedMeasure]:
    sql = "SELECT * FROM printed_measure WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    rows = store.conn.execute(sql + " ORDER BY fiscal_year, id", (company_id,)).fetchall()
    return [replace(_row(r), marks=docmarks.marks_of(store, r["pdf_sha256"])) for r in rows]
