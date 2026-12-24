"""Passages: a figure of the prose, or a sentence, and the piece of a source behind it.

    [dato: <document>, <place>; «<passage>»; <printed>; <scale>]    the figure right before the marker
    [dato: ...; <scale>, <place>]                                   the same, its scale said on another page
    [dato: <document>, <place>; «<passage>»]                        the sentence the marker closes

The page prints the marker as a citation (``[Cuentas 2025, p. 40]``) and the passage in the technical annex.
``check-note`` proves that the passage is in the place, that it prints ``<printed>`` as a whole number and
that the figure written is that number times ``<scale>``, with its sign and no more digits than the source
gives, in the currency, the scale and the unit the source says of it (``sourceunits``). It cannot prove
that the row, the column or the year are the ones the sentence
says: that is the auditor's. Everything here is default-deny: a number the source does not print never passes.

What the printer prints of a marker and what ``check-note`` counts come from here alone (``hidden`` and
``annex``), through the one reading of the note (``printview``).
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import NamedTuple

from valor.citations import (
    MIN_QUOTE_WORDS,
    Source,
    SourceProblem,
    _whole_words,
    as_matched,
    printed_places,
    split_cita,
    verify,
)
from valor.documents import fold_spaces, normalise_for_match
from valor.printrefs import Label, Segment, cite, safe_href
from valor.printview import View, printed_view
from valor.sourceunits import (
    CURRENCY,
    MINUSES,
    PHYSICAL_WORDS,
    RATIOS,
    SCALE_WORDS,
    THINGS,
    UNIT,
    YEAR,
    Group,
    Place,
    Said,
    any_of,
    currencies,
    currency_of,
    physical_of,
    readings,
    said_of,
    scales,
    scales_of_things,
    style_of,
    values,
)
from valor.tablesyntax import table_blocks
from valor.tokens import SIGNS, _ignorable, numeric_tokens

MARKER = re.compile(r"\[dato:[ \t]*(?P<source>[^\[\]\n;«»]*);[ \t]*«(?P<passage>[^«»\[\]\n]*)»"
                    r"(?:[ \t]*;[ \t]*(?P<printed>[^\[\]\n;«»]*);[ \t]*(?P<scale>[^\[\]\n;«»]*))?[ \t]*\]")
# A link whose label begins with the word («[dato clave](https://...)») is no marker.
STRAY = re.compile(r"\[\s*dato\b(?![^\[\]\n:;«»]*\]\()[^\]\n]*(?:\]|$)", re.M | re.I)
HEAD = "[dato:"
ANNEX_TITLE = "Pasajes de donde salen los datos del texto"
MOST_ROUNDED = Decimal("0.01")  # what rounding may move a figure, on top of half its last digit
_NAMES_A_ROW = re.compile(r"[^\W\d_]{3,}")  # what the passage of a figure has, its units apart
# What parts two markers enough for each to print its label: another block, or another kind of source mark.
BREAK = re.compile(r"\n(?=[ \t]*(?:\n|$|[-*+>#|=<_]|[0-9]+[.)]|```|~~~))|\[cita|\[juicio|\[externa")


class Problem(NamedTuple):
    code: str
    message: str


@dataclass(frozen=True)
class Marker:
    start: int
    end: int
    head_end: int  # of ``[dato: <document>, <place>``: what follows it is not printed where the marker is
    head: str
    passage: str
    printed: str | None  # None: a passage that supports a sentence, not a figure
    scale: str | None

    @property
    def document(self) -> str:
        return split_cita(self.head)[0]

    @property
    def locator(self) -> str:
        return split_cita(self.head)[1]


@dataclass(frozen=True)
class Seen:
    """A marker and where the page shows it: ``before`` and ``after`` are the printed text of its block on
    each side, ``at`` the place of ``before`` in the view. ``shown`` is False when the page does not print
    the marker as prose (a code span, a heading, a table, a link)."""

    marker: Marker
    shown: bool
    at: int = 0
    before: str = ""
    after: str = ""


def markers(text: str) -> list[Marker]:
    """The markers of ``text`` (a note without its comments), in order, those of the engine's tables apart."""
    tables = [(a, b) for a, b, _ in table_blocks(text)]
    return [Marker(m.start(), m.end(), m.end("source"), m["source"].strip(), m["passage"],
                   None if m["printed"] is None else m["printed"].strip(),
                   None if m["scale"] is None else m["scale"].strip())
            for m in MARKER.finditer(text) if not any(a <= m.start() < b for a, b in tables)]


def hidden(text: str) -> list[tuple[int, int]]:
    """The spans of ``text`` (a note without its comments) that are not printed where they stand: the
    passage of every marker (the annex prints it), and the whole head of one whose next marker, in the same
    paragraph, names the same document and place: three figures of one row carry one label."""
    found = markers(text)
    out = []
    for i, one in enumerate(found):
        other = found[i + 1] if i + 1 < len(found) else None
        silent = (other is not None and (one.document, one.locator) == (other.document, other.locator)
                  and not BREAK.search(text, one.end, other.start))
        out.append((one.start + len(HEAD) if silent else one.head_end, one.end - 1))
    return out


def inline(text: str) -> str:
    """``text`` as the printer renders it where its markers stand: ``[dato: <document>, <place>]``, or
    ``[dato:]`` for one that prints no label (``printrefs`` reads both)."""
    out, last = [], 0
    for a, b in hidden(text):
        out.append(text[last:a])
        last = b
    return "".join([*out, text[last:]])


def read(text: str, unprinted: Sequence[tuple[int, int]],
         probes: Iterable[int] = ()) -> tuple[View, list[Seen]]:
    """The printed view of ``text`` (``unprinted``: its comments) as the page shows it, its passages taken
    out, and each marker of the note with what the view shows around it, placed on ``text``."""
    blocks = [(a, b) for a, b, _ in table_blocks(text)]
    gone = bytearray(len(text))
    for a, b in unprinted:
        if not any(x <= a < y for x, y in blocks):  # the tags of a table stay: the printer cuts them off
            gone[a:b] = b"\x01" * (b - a)
    origin = [i for i, dropped in enumerate(gone) if not dropped]
    stripped = "".join(text[i] for i in origin)
    found = [replace(m, start=origin[m.start], end=origin[m.end - 1] + 1,
                     head_end=origin[m.head_end - 1] + 1) for m in markers(stripped)]
    spans = [(origin[a], origin[b - 1] + 1) for a, b in hidden(stripped)]
    inside = [origin[m.start + 1] for m in markers(stripped)]
    view = printed_view(text, [*unprinted, *spans], [*probes, *inside])
    where = {place: i for i, place in enumerate(view.origin) if place is not None}
    return view, [_seen(view, marker, where.get(probe)) for marker, probe in zip(found, inside, strict=True)]


def _seen(view: View, marker: Marker, i: int | None) -> Seen:
    if i is None or view.text[i - 1:i + 4] != HEAD[:5]:
        return Seen(marker, False)
    start = i - 1
    end = view.text.find("]", start) + 1
    first, last = next((a, b) for a, b in view.leaves if a <= start < b)
    shown = not any(a <= start < b for a, b in view.barred)
    return Seen(marker, shown, first, view.text[first:start], view.text[end:last])


# ---- the figure written ------------------------------------------------------------------------------

_SP = r"[ \u00a0]"
_MULTIPLIERS = {"miles de millones": 9, "mil millones": 9, "mil M": 9, "millones": 6, "millón": 6,
                "miles": 3, "mil": 3, "M": 6}

_NUMBER = r"(?!0[0-9.])(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?"  # as a Spanish note writes one
_FIGURE = re.compile(
    rf"(?<![0-9.,])(?P<sign>[-−])?(?P<number>{_NUMBER})"
    rf"(?:(?P<percent>{_SP}?%|{_SP}por ciento)|(?P<times>{_SP}?x|{_SP}veces)"
    rf"|(?P<points>{_SP}(?:pbs|pb|puntos básicos))"
    rf"|(?:{_SP}(?P<multiplier>{any_of(_MULTIPLIERS)})(?![^\W\d_]))?"
    rf"(?:(?:{_SP}de)?{_SP}?(?:(?P<currency>{CURRENCY})|(?P<noun>{any_of(THINGS)})"
    rf"|(?P<physical>{PHYSICAL_WORDS}))(?![\w²³]))?){_SP}*\Z")
_MAY_PRECEDE = " \n\u00a0(¿¡"
_SIGNLIKE = "-−–—+±~≈<>=×/*€$£¥"
# What before the figure is read with it: a negation, a number in words, a currency.
_BEFORE = re.compile(rf"(?:(?i:(?<!\bal )(?<!\blo )(?<!\bcuando )(?<!\bo )\bmenos|\b(?:minus|bajo cero|coma"
                     rf"|negativ[oa]s?(?:\s+de)?|{any_of(w for e in (1, 2, 3) for w in SCALE_WORDS[e])}))"
                     rf"\s*[:(]?|\([-−–+]\)|(?<![^\W\d_]){CURRENCY})$")
# What after the marker is read with the figure: a scale, a currency, a unit, the rest of a number.
_SCALED = any_of(w for words in SCALE_WORDS.values() for w in words)
_AFTER = re.compile(
    rf"(?:[\s)\]*_`]|\[[^\]\n]*\])*(?:(?i:de)\s+)?(?:(?:(?i:mm|mn|[mkb])\s?)?"
    rf"(?:{CURRENCY}|(?i:eur))"
    rf"|(?i:{_SCALED}|{any_of(w for words in RATIOS.values() for w in words if w not in '%‰')}|x|puntos|coma"
    rf"|de\s+cada|elevado|y\s+(?:medio|media|pico))(?![\w²])|(?:{PHYSICAL_WORDS})(?![\w²³])|[%‰]"
    r"|(?:MM|M|K)(?![^\W\d_])|[b-df-hj-np-tv-xzñ]{1,4}(?![^\W\d_])|p\.\s?[bp]\.|[-−–×*/^+]\s*[0-9])"
    rf"|\s*[,(]\s*(?:(?i:en)\s+)?(?:(?i:{_SCALED})(?!\w)|{CURRENCY})")
_GLUE = ("", " ", "\n", "\u00a0", ".", ",", ";", ":", ")", "!", "?", "…")


@dataclass(frozen=True)
class Figure:
    start: int  # in ``before``
    text: str
    value: Decimal  # as written, with its sign, before the multiplier
    places: int
    kind: str  # "percent" | "times" | "points" | "amount" | "physical"
    exponent: int  # of the multiplier written
    currency: str | None
    physical: str | None
    year: bool  # four bare digits that read as a year
    noun: str  # what it counts («acciones», «empleados»), or ""


def _invisible(c: str) -> bool:
    return not c.isascii() and (_ignorable(c) or unicodedata.category(c) in ("Cf", "Cc"))


def _changes_it(head: str) -> str | None:
    """Why what stands before a figure may change what a reader takes it for, or ``None``."""
    from valor.notecheck import _CARDINAL, _SCALE  # it imports this module

    if head and head[-1] not in _MAY_PRECEDE:
        return f"{head[-1]!r} is glued to it"
    rest = head.rstrip(" \n\u00a0\t")
    if not rest:
        return None
    if unicodedata.category(rest[-1])[0] == "N":
        return "another number stands before it with only a space between: it reads as one with it"
    if rest[-1] in _SIGNLIKE or unicodedata.category(rest[-1]) in ("So", "Sm", "Sc", "Sk"):
        return f"{rest[-1]!r} before it reads as a sign, a bound or a currency"
    if word := _BEFORE.search(rest):
        return f"«{word[0].strip()}» before it is part of the figure as it reads (a currency goes after " \
               "it, a minus is written «-»)"
    last = re.search(r"[^\W\d_]+$", rest)
    if last and last[0].lower() not in ("uno", "una", "medio", "media") \
            and re.fullmatch(rf"(?i:{_CARDINAL}|{_SCALE})", last[0]):
        return f"«{last[0]}» before it is part of the figure as it reads"
    return None


def figure_in(before: str) -> tuple[Figure | None, str]:
    """The figure that ``before`` (the printed text of a block up to its marker) ends in, or why none."""
    hint = ("write the figure right before the marker, on its line, as a Spanish note writes it: "
            "290,0 M EUR, -3,5 %, 9,8x, 25 pb, 60 MW, 289.972")
    if any(_invisible(c) for c in before):
        return None, "a hidden character stands in this paragraph before the marker: take it out"
    m = _FIGURE.search(before)
    if m is None:
        return None, f"no figure right before the marker: {hint}"
    if problem := _changes_it(before[:m.start()]):
        return None, f"{problem}: {hint}"
    number = m["number"]
    whole, _, fraction = number.partition(",")
    value = Decimal(whole.replace(".", "") + ("." + fraction if fraction else ""))
    kind = next((k for k in ("percent", "times", "points", "physical") if m[k]), "amount")
    year = bool(re.fullmatch(r"199[0-9]|20[0-9][0-9]|2100", number)) and not m["multiplier"]
    return Figure(m.start(), before[m.start():].rstrip(), -value if m["sign"] else value, len(fraction),
                  kind, _MULTIPLIERS.get(m["multiplier"], 0),
                  currency_of(m["currency"]) if m["currency"] else None,
                  physical_of(m["physical"]) if m["physical"] else None, year, m["noun"] or ""), ""


# ---- what the source prints --------------------------------------------------------------------------

SCALES = {"unidades": ("amount", 0), "miles": ("amount", 3), "millones": ("amount", 6),
          "miles de millones": ("amount", 9), "%": ("percent", 0), "veces": ("times", 0),
          "puntos básicos": ("points", 0)}
_PRINTED = re.compile(r"(?P<open>\()?(?P<minus>[-−])?(?P<body>[0-9]+(?: [0-9]{3})*(?:[.,][0-9]+)*)\)?%?")


def _place(source: Source, locator: str, cache: dict) -> list[Place]:
    """The cited place as its numbers and units read, in the style of its document; once for a whole check."""
    key = ("read", source, locator)
    if key not in cache:
        spans = printed_places(source, locator, cache)
        text = "\n".join(spans)
        document = "\n".join(printed_places(replace(source, kind="web"), "", cache))
        style = style_of(document, text)
        cache[key] = style, [Place(span, style.spaced, style.hollow) for span in spans]
    return cache[key]


def _said(passage: str, body: str, read: Sequence[Place]) -> list[Said]:
    """What the source says of ``body``, a whole number, wherever ``passage`` holds it."""
    pattern, out = _whole_words(normalise_for_match(passage.translate(MINUSES))), []
    for place in read:
        hay = as_matched(place.text)
        # a letter may fold into two (ß): the place in ``place.text`` of each character of ``hay``
        origin = range(len(hay) + 1) if len(hay) == len(place.text) else \
            [i for i, c in enumerate(place.text) for _ in c.casefold()] + [len(place.text)]
        at = 0
        while m := pattern.search(hay, at):
            at = m.start() + 1
            start, end = origin[m.start()], origin[m.end()]
            out += [said_of(place, n, start, end) for n in place.numbers
                    if n.whole and start <= n.start and n.end <= end and place.text[n.start:n.end] == body]
    return out


def _passage_problem(marker: Marker) -> Problem | None:
    passage = marker.passage
    if any(_invisible(c) or unicodedata.bidirectional(c) in ("R", "AL", "AN") for c in passage) \
            or any(mark in passage for mark in ("<!--", "-->", "{{")):
        return Problem("passage_characters", "the passage holds a hidden or a right-to-left character, or "
                       "the marks of a comment or a reference: copy plain text of the source")
    if "..." in passage or "…" in passage:
        return Problem("passage_ellipsis", "the passage of a [dato] is one piece of the source, with no "
                       "ellipsis: quote a shorter stretch that holds the number")
    if marker.printed is not None and not _NAMES_A_ROW.search(UNIT.sub(" ", passage)):
        return Problem("passage_too_short", "the passage of a figure has a word of three letters or more "
                       "that is no currency, unit or scale, so that the row names itself: add the words "
                       "before or after")
    return None


def problem_of(seen: Seen, sources: Mapping[str, Source], tiers: Mapping[str, tuple],
               cache: dict) -> tuple[Problem | None, Figure | None]:
    """What is wrong with a marker the reader sees (``None``: verified), and the figure it sources."""
    marker = seen.marker
    quotes = seen.before
    if not seen.shown or quotes.count("«") > quotes.count("»") or quotes.count("“") > quotes.count("”") \
            or quotes.count('"') % 2:
        return Problem("passage_misplaced", "a [dato] stands in the prose: not in a heading, a table, a "
                       "link, code or a quotation; put it after the figure or the sentence it supports"), None
    if marker.printed is not None and (after := _AFTER.match(seen.after)):
        return Problem("passage_unit_after", f"{after[0].strip()!r} after the marker changes the figure: "
                       "write its whole unit before the marker"), None
    if seen.after[:1] not in _GLUE:
        return Problem("passage_misplaced", "leave a space or a punctuation mark after the marker"), None
    source = sources.get(marker.document)
    if source is None:
        return Problem("passage_unknown_document", f"{marker.document or '(nothing)'!r} is neither a "
                       "document nor a snapshot of this run"), None
    if tiers.get(marker.document, ("",))[0] == "D":
        return Problem("passage_opinion", f"{marker.document} is a review or a forum (tier D): it is "
                       "opinion, never the source of a [dato]"), None
    if problem := _passage_problem(marker):
        return problem, None
    words = MIN_QUOTE_WORDS if marker.printed is None else 0
    if found := verify(marker.passage, source, marker.locator, cache, min_words=words):
        return Problem(*found), None
    if marker.printed is None:
        return None, None
    return _figure_problem(seen, source, cache)


_NAMES = {exponent: f"«{name}»" for name, (kind, exponent) in SCALES.items() if kind == "amount"}
_SHARE = re.compile(r"(?:acciones|títulos|shares)(?!\w)")


def _scales_named(found: set[int]) -> str:
    return " and ".join(_NAMES.get(e, f"«10^{e}»") for e in sorted(found))


def _first(tiers: Iterable[tuple[str, set]]) -> tuple[str, set]:
    """The first place that says something, and what: it decides, and two different things there are none."""
    return next(((where, found) for where, found in tiers if found), ("", set()))


def _unit_problem(figure: Figure, noun: str, marker: Marker, said: Said, named: Sequence[Group],
                  whole: bool) -> Problem | None:
    """What of the figure's unit, currency and scale the source does not say of its number (``sourceunits``).
    ``noun``: what it counts. ``named``: the headings of the page that the scale of the marker names.
    ``whole``: no decimals; in a row that speaks of a share it may be a total («Profit used in earnings per
    share 1,540»), not an amount per share."""
    scale, _, page = (part.strip() for part in marker.scale.partition(","))
    kind, exponent = SCALES[scale]
    kinds = {k for k, _ in said.units}
    place = marker.locator or "the source"
    better = "quote from the heading of its own table to the row, or name after the scale a page whose " \
             f"heading is of it («{scale}, p. 3»)"

    def other(message: str) -> Problem:
        return Problem("passage_source_unit", message)

    def against(where: str, found: set, names: str, mine: str, write: str) -> str:
        """Why ``found`` is not ``mine``. Only what stands beside the number or in the passage is certain
        enough to say «write that»: a heading may be of another table."""
        if where == "beside":
            return f"the source says {names} of that number, not {mine}: {write}"
        if where == "passage":
            return f"the passage says {names}, not {mine}: " + (
                "quote only from the heading of its table to the row" if len(found) > 1 else
                f"{write}, or quote only the row if that heading is not of it")
        return f"a heading of {page if where == 'named' else place} says {names}, not {mine}, and it may " \
               f"be of another table: {better}"

    def two(here: str, there: str) -> str:
        return f"a heading of {place} says {here} and one of {page} says {there}, and it cannot be told " \
               "which is of that number: quote from the heading of its own table to the row"

    beside = "beside that number the source prints another unit or scale than the one written: write and " \
             "declare the one it prints"
    if figure.kind != "amount":
        unit = (figure.kind, figure.physical or figure.kind)
        if figure.kind == "physical" and unit not in said.units | said.loose:
            return Problem("passage_unit", f"the passage does not write the unit of {figure.text!r}")
        if said.units and said.units != {unit} or figure.kind != "physical" and said.scale:
            return other(beside)
        if not said.units and (unit not in said.loose or said.scale is not None):
            return other("neither beside that number nor in the passage, apart from other numbers, does the "
                         f"source say it is a «{unit[1] if figure.physical else scale}»: quote the stretch "
                         "that says so")
        if figure.kind != "physical":
            return None
    elif kinds - {"currency", "thing"} or ("thing" in kinds or said.shares) and figure.currency:
        return other(beside)
    elif not said.units and said.ratio:
        return other("the passage has a «%» before that number, which may be of it: quote only the row of "
                     "the amount")
    elif "currency" in kinds and noun:
        return Problem("passage_unit", f"the source prints money, and {figure.text!r} counts things")
    things = bool(_SHARE.search(noun)) or said.shares and not figure.currency
    count = bool(noun) or things or figure.kind == "physical"
    share = said.share is not None and not count
    if figure.currency:
        groups = [("passage", said.passage), ("named", named), ("place", said.around)]
        where, found = _first((("beside", {v for k, v in said.units if k == "currency"}),
                               *((w, currencies(g, exponent > 0, share)) for w, g in groups),
                               ("place", {said.of_rows} - {None})))
        if not found:
            return Problem("passage_currency", "neither beside that number, nor in the passage, nor in a "
                           f"heading of {place}{' or of ' + page if page else ''} does the source say its "
                           f"currency: {better}")
        here = currencies(said.around, exponent > 0, share)
        if where == "named" and len(here) == 1 and here != found:
            return Problem("passage_currency", two(*here, " and ".join(sorted(found))))
        if found != {figure.currency}:
            return Problem("passage_currency", against(where, found, " and ".join(sorted(found)),
                                                       figure.currency, "write the one it prints"))
    own = {g.scale or 0 for g in said.passage if g.of_share}  # «per share (in euro)»
    if share and said.scale is None and (own or not whole):
        if said.share < 0:
            return other("the row, or the title above it, speaks of an amount per share, which is not in the "
                         "scale of its table: begin the passage at the words «per share» or «por acción» "
                         "and write the amount in units")
        where, found = "passage", own or {0}
    else:
        doubtful = (said.odd or share) and not count and said.scale is None
        around = () if doubtful else said.around

        def of(groups: Iterable[Group]) -> set[int]:
            return scales_of_things(groups, things) if count else scales(groups)

        quoted, page_says, place_says = of(said.passage), of(named), of(around)
        if quoted == {0} and not count and any(not g.currency for g in around if g.scale):
            # «Net sales (€)» under «in millions»: in which?
            quoted, place_says = set(), place_says | {0}
        if quoted and doubtful and any(g.currency and g.scale is None for g in said.passage):
            quoted |= {0}  # «(euros)» and «(miles de euros)», the headings of all its columns
        # «in millions» at the top is of the money, not of the staff, and «15,943,425 shares» under «shares in
        # thousands» may be either
        either = count and (not things or said.shares)
        if either and place_says:
            place_says |= {0}
        beside_it = set() if said.shares and place_says - {0} else {said.scale} - {None}
        where, found = _first((("beside", beside_it), ("passage", quoted), ("named", page_says),
                               ("place", place_says)))
        here = of(said.around)
        if where == "named" and not either and len(here) == 1 and here != found:
            return other(two(_scales_named(here), _scales_named(found)))
    if not found and (exponent or figure.currency and not said.alone):
        if doubtful:
            return other("the row names a ratio, a count, a price or a share, or that number alone has "
                         "decimals, and the source prints no unit beside "
                         "it: the scale of its table may not be of it. Quote the stretch that says the unit; "
                         f"if it is an amount, name the page whose heading says so («{scale}, p. 3»); or "
                         "quote the row as it is printed, with [cita]")
        return other("neither beside that number, nor in the passage, nor in a heading of "
                     f"{place} does the source say its scale: {better}")
    if where == "place" and said.shares and len(found) > 1:
        return other(f"the source writes «shares» beside that number, and a heading of {place} gives them "
                     f"another scale ({_scales_named(found - {0})}): {better}; or quote the row as it is "
                     "printed, with [cita]")
    if found - {exponent}:
        message = against(where, found, _scales_named(found), f"«{scale}»", "declare the scale it says")
        if where in ("named", "place") and not exponent and not count:
            message += "; if it is an amount per share, begin the passage at the words that say «per share»"
        if not exponent and not count and not figure.currency:
            message += "; of a number of things, write what they are right after it («empleados», " \
                       "«acciones»...)"
        if count and where == "place":
            message += "; or quote the row as it is printed, with [cita]"
        return other(message)
    if page and exponent not in (scales_of_things(named, True) if count else scales(named)) \
            and figure.currency not in currencies(named, exponent > 0, share):
        return other(f"no heading of {page} says «{scale}»" +
                     (f" or {figure.currency}" if figure.currency else "") +
                     ": name the page that does, or none if the source says it beside the number")
    return None


def _figure_problem(seen: Seen, source: Source, cache: dict) -> tuple[Problem | None, Figure | None]:
    marker = seen.marker
    written = fold_spaces(marker.printed)
    printed = _PRINTED.fullmatch(written)
    missing = Problem("passage_number_missing", f"the passage does not print {marker.printed!r} as a whole "
                      "number: copy it from the passage as the source writes it, all its digits (a "
                      "fraction, a range or thousands parted with a blank are one number)")
    if not printed or not readings(printed["body"]):
        return missing, None
    body = printed["body"]
    scale, _, page = (part.strip() for part in marker.scale.partition(","))
    try:
        style, read = _place(source, marker.locator, cache)
        named = [g for place in (_place(source, page, cache)[1] if page else ()) for g in place.groups
                 if g.shaped]
    except SourceProblem as exc:
        return Problem(exc.code, str(exc)), None
    found = _said(marker.passage, body, read)
    if not found:
        return missing, None
    if scale not in SCALES:
        return Problem("passage_scale", f"the scale is one of {', '.join(SCALES)}, alone or with the page "
                       f"that says it («millones, p. 3»), not {marker.scale!r}"), None
    figure, why = figure_in(seen.before)
    if figure is None:
        return Problem("passage_no_figure", why), None
    if figure.year or YEAR.fullmatch(body):
        return Problem("passage_year", "four bare digits between 1990 and 2100 read as a year, and a year "
                       "is no figure of a passage: leave the year in the prose without a marker figure"), None
    kind, exponent = SCALES[scale]
    if figure.kind != kind and not (figure.kind == "physical" and kind == "amount"):
        return Problem("passage_unit", f"{figure.text!r} does not fit the scale «{scale}»: % goes "
                       "with %, x with veces, pb with puntos básicos, an amount or a physical unit with a "
                       "scale of amounts"), figure
    after = re.match(rf"\s+(?:de\s+)?({any_of(THINGS)})(?!\w)", seen.after)
    noun = figure.noun or (after[1] if after and not figure.currency else "")
    possible = values(body, style, kind != "amount")
    whole = all(places == 0 for _, places in possible)
    for one in found:  # wherever the passage occurs, the source says so
        if problem := _unit_problem(figure, noun, marker, one, named, whole):
            return problem, figure
    signs = {one.negative for one in found}
    negative = next(iter(signs))
    if len(signs) > 1 or negative is None:
        return Problem("passage_sign", "it cannot be told whether the source prints that number negative (a "
                       "bracket, a dash or a bound beside it): quote a place that prints it plainly"), figure
    if (printed["open"] or printed["minus"]) and not negative:
        return Problem("passage_sign", "the source does not print that number in brackets nor with a "
                       "minus"), figure
    if figure.value.is_signed() != negative:
        return Problem("passage_sign", "a figure printed in brackets or with a minus is negative, and no "
                       f"other is: write {'-' if negative else 'no minus before'} the figure"), figure
    if len(possible) != 1:
        return Problem("passage_value", f"{body!r} reads two ways and neither the document nor "
                       f"{marker.locator or 'the place'} shows which mark parts the thousands: "
                       "quote another place of that figure"), figure
    value, decimals = possible[0]
    step = Decimal(1).scaleb(figure.exponent - figure.places)
    exact = value.scaleb(exponent)
    if abs(abs(figure.value).scaleb(figure.exponent) - exact) > min(step / 2, exact * MOST_ROUNDED):
        return Problem("passage_value", f"{figure.text!r} is not {body!r} in «{scale}» within the rounding "
                       "of the digits written (1 % at most): write the figure the source prints"), figure
    if step < Decimal(1).scaleb(exponent - decimals):
        return Problem("passage_precision", f"{figure.text!r} shows more digits than the source gives: "
                       "round it to the source's or fewer"), figure
    return None, figure


# ---- the annex ---------------------------------------------------------------------------------------

def _basis(marker: Marker) -> str:
    """The scale the marker declares for an amount and the page it names for it, for the reader to check."""
    scale, _, page = (" ".join(part.split()) for part in marker.scale.partition(","))
    if SCALES.get(scale, ("",))[0] != "amount":
        return ""
    return f" (en {scale}{', según ' + page if page else ''})"


def annex(seen: Sequence[Seen], labels: Mapping[str, Label]) -> list[tuple[str, Segment, str]]:
    """``(passage, label, figures)`` of each entry of the annex, in the order of the note: the same passage
    of the same place once, with every figure the prose writes from it."""
    found: dict[tuple[str, str, str], tuple[str, Marker, list[str]]] = {}
    for one in seen:
        marker = one.marker
        passage = " ".join(marker.passage.split())
        _, _, figures = found.setdefault((marker.document, marker.locator, passage), (passage, marker, []))
        if marker.printed is not None:
            figure = figure_in(one.before)[0]
            said = figure.text + _basis(marker) if figure else ""
            if said and said not in figures:
                figures.append(said)
    return [(f"«{passage}»", cite(marker.head, labels) or Segment("cite", f"[{marker.head}]"),
             f"En el texto: {'; '.join(figures)}" if figures else "")
            for passage, marker, figures in found.values()]


def counted(view: View, seen: Sequence[Seen], labels: Mapping[str, Label]) -> dict[str, int]:
    """The numbers the page prints: those of the view and those of the annex."""
    counts = Counter(view.numbers(labels))
    for line in annex_lines([one for one in seen if one.shown], labels):
        counts.update(t.text.lstrip(SIGNS) for t in numeric_tokens(line))
    return dict(sorted(counts.items()))


def annex_html(seen: Sequence[Seen], labels: Mapping[str, Label]) -> str:
    """The annex as the page prints it, a flowing list, or ``""`` for a note with no passage. It is written
    from the segments ``annex_lines`` joins, escaped and past no Markdown, so both say the same."""
    items = []
    for passage, label, figures in annex([one for one in seen if one.shown], labels):
        cited = html.escape(label.text, quote=False)
        if label.url:
            cited = f'<a href="{safe_href(label.url)}">{cited}</a>'
        said = f" {html.escape(figures, quote=False)}" if figures else ""
        items.append(f'<li>{html.escape(passage, quote=False)} <span class="cite">{cited}</span>{said}</li>')
    return f'<h3>{ANNEX_TITLE}</h3><ul class="notes">{"".join(items)}</ul>' if items else ""


def annex_lines(seen: Sequence[Seen], labels: Mapping[str, Label]) -> list[str]:
    """The annex as text, one line for each entry: what ``check-note`` counts of it."""
    return [" ".join(p for p in (passage, label.text, figures) if p)
            for passage, label, figures in annex(seen, labels)]
