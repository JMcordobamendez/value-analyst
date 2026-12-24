"""Passages: a figure of the prose, or a sentence, and the piece of a source behind it.

    [dato: <document>, <place>; «<passage>»; <printed>; <scale>]    the figure right before the marker
    [dato: <document>, <place>; «<passage>»]                        the sentence the marker closes

The page prints the marker as a citation (``[Cuentas 2025, p. 40]``) and the passage in the technical annex.
``check-note`` proves that the passage is in the place, that it prints ``<printed>`` as a whole number and
that the figure written is that number times ``<scale>``, with its sign, in units that fit, and with no more
digits than the source gives. It cannot prove that the row, the column or the year are the ones the sentence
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
    places,
    split_cita,
    verify,
)
from valor.documents import normalise_for_match
from valor.printrefs import Label, Segment, cite, safe_href
from valor.printview import View, printed_view
from valor.tablesyntax import table_blocks
from valor.tokens import SIGNS, _ignorable, numeric_tokens

MARKER = re.compile(r"\[dato:[ \t]*(?P<source>[^\[\]\n;«»]*);[ \t]*«(?P<passage>[^«»\[\]\n]*)»"
                    r"(?:[ \t]*;[ \t]*(?P<printed>[^\[\]\n;«»]*);[ \t]*(?P<scale>[^\[\]\n;«»]*))?[ \t]*\]")
STRAY = re.compile(r"\[\s*dato\b[^\]\n]*(?:\]|$)", re.M | re.I)
HEAD = "[dato:"
ANNEX_TITLE = "Pasajes de donde salen los datos del texto"
MIN_FIGURE_WORDS = 2  # words with a letter of the passage of a figure: the row has to name itself
# What parts two markers enough for each to print its label: another block, or another kind of source mark.
BREAK = re.compile(r"\n(?=[ \t]*(?:\n|$|[-*+>#|=<]|[0-9]+[.)]|```|~~~))|\[cita|\[juicio|\[externa")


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
_CURRENCIES = {"€": "EUR", "EUR": "EUR", "euro": "EUR", "euros": "EUR", "$": "USD", "US$": "USD",
               "USD": "USD", "dólar": "USD", "dólares": "USD", "£": "GBP", "GBP": "GBP", "libra": "GBP",
               "libras": "GBP", "¥": "JPY", "JPY": "JPY", "yen": "JPY", "yenes": "JPY", "CHF": "CHF",
               "francos suizos": "CHF", **{c: c for c in ("SEK", "NOK", "DKK", "PLN", "CNY", "HKD", "BRL",
                                                          "MXN", "CAD", "AUD", "INR", "KRW", "ZAR", "TRY",
                                                          "SGD", "GBX")}}
_NOUNS = ("acciones", "títulos", "empleados", "unidades", "tiendas", "clientes", "viviendas")
# A physical unit, and how a source may write it: it has to be in the passage.
_PHYSICAL = {"MW": ("mw",), "MWp": ("mwp",), "MWh": ("mwh",), "GW": ("gw",), "GWh": ("gwh",), "kW": ("kw",),
             "kWh": ("kwh",), "TWh": ("twh",), "ha": ("ha", "hectares", "hectáreas"), "km": ("km",),
             "km²": ("km²", "km2", "sq km"),
             "m²": ("m²", "m2", "sqm", "sq m", "sq.m", "sq. m", "square metres", "square meters"),
             "m2": ("m²", "m2", "sqm", "sq m", "sq.m", "sq. m", "square metres", "square meters")}


def _any(words) -> str:
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


_NUMBER = r"(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?"  # as a Spanish note writes one
_FIGURE = re.compile(
    rf"(?<![0-9.,])(?P<sign>[-−])?(?P<number>{_NUMBER})"
    rf"(?:(?P<percent>{_SP}?%|{_SP}por ciento)|(?P<times>{_SP}?x|{_SP}veces)"
    rf"|(?P<points>{_SP}(?:pbs|pb|puntos básicos))"
    rf"|(?:{_SP}(?P<multiplier>{_any(_MULTIPLIERS)})(?![^\W\d_]))?"
    rf"(?:(?:{_SP}de)?{_SP}?(?:(?P<currency>{_any(_CURRENCIES)})|(?P<noun>{_any(_NOUNS)})"
    rf"|(?P<physical>{_any(_PHYSICAL)}))(?![\w²]))?){_SP}*\Z")
_MAY_PRECEDE = " \n\u00a0(¿¡"
_SIGNLIKE = "-−–—+±~≈<>=×/*€$£¥"
_MINUS_WORD = re.compile(r"(?i)(?<!\bal )(?<!\blo )(?<!\bcuando )(?<!\bo )\bmenos$")
_AFTER_WORDS = (
    "miles|mil|millones|millón|millardos?|billones|billón|trillones|trillón|euros?|dólar(?:es)?|libras?"
    "|yen(?:es)?|francos|coronas?|yuan(?:es)?|pesos?|reales|zlotys?|veces|pbs?|bps?|pp|puntos|x"
    "|por\\s+cien(?:to)?|y\\s+(?:medio|media|pico)|EUR|USD|GBP|CHF|JPY|SEK|NOK|DKK|PLN|CNY|HKD|BRL|MXN|CAD"
    "|AUD|INR|KRW|ZAR|TRY|SGD|GBX|MWp|MWh|MW|GWh|GW|kWh|kW|TWh|km²|km|m²|m2|ha")
_AFTER = re.compile(rf"(?:[\s)\]*_`]|\[[^\]\n]*\])*(?i:de\s+)?(?:(?i:{_AFTER_WORDS})(?![\w²])"
                    r"|(?:M|K|k|bn|mm)(?![^\W\d_])|US\$|[%‰€$£¥])")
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
    noun: bool  # it counts things («acciones», «empleados»)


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
    if rest[-1] in _SIGNLIKE:
        return f"{rest[-1]!r} before it reads as a sign, a bound or a currency"
    if re.search(r"(?:EUR|USD|GBP|CHF|JPY)$", rest):
        return "a currency goes after the figure"
    if _MINUS_WORD.search(rest):
        return "«menos» reads as a minus sign"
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
                  kind, _MULTIPLIERS.get(m["multiplier"], 0), _CURRENCIES.get(m["currency"]),
                  m["physical"], year, bool(m["noun"])), ""


# ---- what the source prints --------------------------------------------------------------------------

SCALES = {"unidades": ("amount", 0), "miles": ("amount", 3), "millones": ("amount", 6),
          "miles de millones": ("amount", 9), "%": ("percent", 0), "veces": ("times", 0),
          "puntos básicos": ("points", 0)}
# How a passage says its number is a ratio, when the unit is not beside the number (a column heading).
_RATIOS = {"percent": r"%|(?<![a-z])(?:per ?cent|por ciento)(?![a-z])",
           "times": r"(?<![a-z])(?:x|times|veces|multiple)(?![a-z])",
           "points": r"(?<![a-z])(?:bps?|pbs?)(?![a-z])|basis points|puntos básicos"}
_PRINTED = re.compile(r"(?P<open>\()?(?P<minus>[-−])?(?P<body>[0-9]+(?:[.,][0-9]+)*)\)?%?")
_CUR = r"(?:us\$|€|\$|£|¥|eur(?![a-z])|usd|gbp|chf|jpy)"
_FAMILY = {"us$": "USD", "$": "USD", "usd": "USD", "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP",
           "¥": "JPY", "jpy": "JPY", "chf": "CHF"}
_WORD_SCALES = ((r"billones|billón|trillones|trillón|trillions?|tn", 12),
                (r"miles de millones|mil millones|millardos?|billions?|bn", 9),
                (r"millions?|millones|millón|mill\.?|mln|mio|mn|mm", 6), (r"thousands?|miles|mil|k", 3))


def readings(body: str) -> list[tuple[Decimal, int, str, str]]:
    """``(value, decimals, thousands mark, decimal mark)`` of each way ``body`` reads: the comma parts
    thousands and the point is the decimal mark, or the other way round (a mark the reading does not use
    is ``""``)."""
    out: list[tuple[Decimal, int, str, str]] = []
    for thousands, decimal in ((",", "."), (".", ",")):
        t, d = re.escape(thousands), re.escape(decimal)
        if not re.fullmatch(rf"(?:[1-9][0-9]{{0,2}}(?:{t}[0-9]{{3}})+|[0-9]+)(?:{d}[0-9]+)?", body):
            continue
        plain = body.replace(thousands, "").replace(decimal, ".")
        value = Decimal(plain)
        if value not in [o[0] for o in out]:
            out.append((value, len(plain.partition(".")[2]), thousands if thousands in body else "",
                        decimal if decimal in body else ""))
    return out


def _possible(body: str, marks: set[str]) -> list[tuple[Decimal, int]]:
    """The readings of ``body`` the cited place allows. Of a number that reads two ways, the mark is a
    decimal one only where the place shows it is, and never a thousands one where it shows the opposite:
    stricter than the design, because a figure a thousand times off would otherwise match one reading."""
    found = readings(body)
    if len(found) > 1:
        found = [r for r in found if (not r[3] or r[3] in marks) and (not r[2] or marks != {r[2]})]
    return [(value, places) for value, places, _, _ in found]


def decimal_marks(text: str) -> set[str]:
    """The separators ``text`` (a cited place) shows as the decimal mark, on evidence a heading number or a
    footnote cannot give: a number with both marks or two groups of thousands, or decimals before a unit."""
    out = set()
    for decimal, thousands in ((".", ","), (",", ".")):
        d, t = re.escape(decimal), re.escape(thousands)
        if re.search(rf"[0-9](?:{t}[0-9]{{3}})+{d}[0-9]|[0-9](?:{t}[0-9]{{3}}){{2}}"
                     rf"|(?<![0-9.,])[0-9]+{d}(?:[0-9]{{1,2}}|[0-9]{{4,}})\s?"
                     r"(?:%|x(?![a-z])|million|millones|bn(?![a-z]))", text):
            out.add(decimal)
    return out


def _sign(hay: str, x: int, y: int) -> bool | None:
    """Whether the number at ``hay[x:y]`` is printed negative: in brackets, or with a minus stuck to it.
    ``None`` when it cannot be told (a lone dash may be an empty cell, a bracket may open an aside)."""
    left, right = hay[max(0, x - 24):x], hay[y:y + 24]
    bare = re.sub(rf"(?:\s*{_CUR})*\s*$", "", left)
    if bare.endswith(("<", ">", "~", "≤", "≥", "±")):  # a bound: it would be lost
        return None
    tail = re.sub(rf"^(?:\s*(?:%|x(?![a-z])|bps?(?![a-z])|{_CUR}))*\s*", "", right)
    if bare.endswith("("):
        return True if tail.startswith(")") else None
    if bare.endswith(("-", "−", "–")):
        glued = re.search(rf"[-−–](?:{_CUR})?$", left)
        return True if glued and (len(bare) == 1 or bare[-2] in " (") else None
    if re.match(r"[-−–](?![a-z])", right):
        return None
    return False


def _beside(hay: str, x: int, y: int) -> tuple[str | int | None, str | None]:
    """``(unit, currency)`` the source prints beside the number at ``hay[x:y]``: "percent", "times",
    "points", the power of ten of a scale word, or ``None``."""
    before = re.search(rf"({_CUR})\s*[(\-−]?\s*$", hay[max(0, x - 12):x])
    currency = _FAMILY[before[1]] if before else None
    rest = hay[y:y + 40].lstrip()
    rest = rest.removeprefix(")").lstrip()
    if re.match(r"m(?![a-z²23])", hay[y:y + 2]):  # «290.0m»: stuck to the number, millions and not metres
        return 6, currency
    if short := re.match(rf"(mm|mn|m|k)\s*({_CUR})(?![a-z])", rest):  # «290 M€», «290 MEUR»
        return (3 if short[1] == "k" else 6), _FAMILY[short[2]]
    if found := re.match(rf"({_CUR}|euros?(?![a-z])|dollars?(?![a-z]))\s*", rest):
        word = found[1]
        currency = _FAMILY.get(word) or ("EUR" if word.startswith("euro") else "USD")
        rest = rest[found.end():]
    for pattern, unit in ((r"%|(?:per ?cent|por ciento)(?![a-z])", "percent"),
                          (r"(?:x|times|veces)(?![a-z])", "times"),
                          (r"(?:bps?|basis points|pbs?)(?![a-z])", "points"),
                          (r"pp(?![a-z])|p\.p\.|percentage points?|puntos porcentuales", "pp")):
        if re.match(pattern, rest):
            return unit, currency
    for pattern, exponent in _WORD_SCALES:
        if re.match(rf"(?:{pattern})(?![a-z])", rest):
            return exponent, currency
    if currency and (short := re.match(r"(m|k)(?![a-z²23])", rest)):
        return (6 if short[1] == "m" else 3), currency
    return None, currency


def _numbers(hay: str, start: int, end: int, body: str) -> list[tuple[int, int]]:
    """Where ``body`` stands within ``hay[start:end]`` as a whole number of ``hay``: no piece of a longer
    one, nor half of a number that parts its thousands with a space."""
    out = []
    for m in re.compile(rf"(?<![\w.,'’]){re.escape(body)}(?![0-9]|[.,'’][0-9])").finditer(hay, start):
        if m.end() > end:
            break
        left, right = hay[:m.start()][-8:], hay[m.end():m.end() + 8]
        if re.match(r"[0-9]{3}(?![0-9])", body) and re.search(r"(?<![0-9.,])[0-9]{1,3} $", left):
            continue
        if re.fullmatch(r"[0-9]{1,3}", body) and re.match(r" [0-9]{3}(?![0-9.,])", right):
            continue
        out.append(m.span())
    return out


def _occurrences(passage: str, hay: str):
    pattern, at = _whole_words(passage), 0
    while m := pattern.search(hay, at):
        yield m
        at = m.start() + 1


def _passage_problem(marker: Marker) -> Problem | None:
    passage = marker.passage
    if any(_invisible(c) or unicodedata.bidirectional(c) in ("R", "AL", "AN") for c in passage) \
            or any(mark in passage for mark in ("<!--", "-->", "{{")):
        return Problem("passage_characters", "the passage holds a hidden or a right-to-left character, or "
                       "the marks of a comment or a reference: copy plain text of the source")
    if "..." in passage or "…" in passage:
        return Problem("passage_ellipsis", "the passage of a [dato] is one piece of the source, with no "
                       "ellipsis: quote a shorter stretch that holds the number")
    words = sum(1 for word in passage.split() if re.search(r"[^\W\d_]", word))
    if marker.printed is not None and words < MIN_FIGURE_WORDS:
        return Problem("passage_too_short", f"the passage of a figure has {MIN_FIGURE_WORDS} words with a "
                       "letter at least: quote the name of the row with its numbers")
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


def _figure_problem(seen: Seen, source: Source, cache: dict) -> tuple[Problem | None, Figure | None]:
    marker = seen.marker
    printed = _PRINTED.fullmatch(marker.printed)
    missing = Problem("passage_number_missing", f"the passage does not print {marker.printed!r} as a whole "
                      "number: copy the number from the passage as the source writes it, all its digits")
    if not printed or not readings(printed["body"]):
        return missing, None
    body = printed["body"]
    try:
        spans = places(source, marker.locator, cache)
    except SourceProblem as exc:
        return Problem(exc.code, str(exc)), None
    wanted = normalise_for_match(marker.passage)
    signs, beside = set(), set()
    for hay in spans:
        for m in _occurrences(wanted, hay):
            for a, b in _numbers(hay, m.start(), m.end(), body):
                signs.add(_sign(hay, a, b))
                beside.add(_beside(hay, a, b))
    if not signs:
        return missing, None
    if marker.scale not in SCALES:
        return Problem("passage_scale",
                       f"the scale is one of {', '.join(SCALES)}, not {marker.scale!r}"), None
    figure, why = figure_in(seen.before)
    if figure is None:
        return Problem("passage_no_figure", why), None
    if figure.year or re.fullmatch(r"199[0-9]|20[0-9][0-9]|2100", body):
        return Problem("passage_year", "four bare digits between 1990 and 2100 read as a year, and a year "
                       "is no figure of a passage: leave the year in the prose without a marker figure"), None
    kind, exponent = SCALES[marker.scale]
    written = figure.kind
    if written == "physical":
        fits = marker.scale == "unidades" and any(
            re.search(rf"(?<![^\W\d_]){re.escape(normalise_for_match(a))}(?![\w²])", wanted)
            for a in _PHYSICAL[figure.physical])
    else:
        fits = written == kind
    if not fits:
        return Problem("passage_unit", f"{figure.text!r} does not fit the scale «{marker.scale}»: % goes "
                       "with %, x with veces, pb with puntos básicos, an amount with a scale of amounts, a "
                       "physical unit with unidades and only if the passage writes it"), figure
    if len(beside) > 1:
        return Problem("passage_source_unit", "the source prints that number with different units where "
                       "this passage occurs: quote a longer stretch that occurs once"), figure
    unit, currency = next(iter(beside))
    said = (unit, 0) if isinstance(unit, str) else None
    if isinstance(unit, int):
        said = ("amount", unit)
    if said and said != (kind, exponent) or currency and kind != "amount":
        return Problem("passage_source_unit", "beside that number the source prints another unit or scale "
                       f"than «{marker.scale}»: declare the one it prints"), figure
    if currency and figure.currency and currency != figure.currency:
        return Problem("passage_currency", f"the source prints that number in {currency}, the note writes "
                       f"{figure.currency}"), figure
    if unit is None and kind in _RATIOS and not re.search(_RATIOS[kind], wanted):
        return Problem("passage_source_unit", f"neither beside that number nor anywhere in the passage does "
                       f"the source say it is a «{marker.scale}»: quote the stretch that says so"), figure
    if currency and figure.noun:
        return Problem("passage_unit", f"the source prints money, and {figure.text!r} counts things"), figure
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
    step = Decimal(1).scaleb(figure.exponent - figure.places)
    written_value = abs(figure.value).scaleb(figure.exponent)
    matches = [places_ for value, places_ in _possible(body, decimal_marks(" ".join(spans)))
               if abs(written_value - value.scaleb(exponent)) <= step / 2 and (figure.value or not value)]
    if len(matches) != 1:
        return Problem("passage_value", f"{figure.text!r} is not {body!r} in «{marker.scale}» within the "
                       "rounding of the digits written: write the figure the source prints"), figure
    if step < Decimal(1).scaleb(exponent - matches[0]):
        return Problem("passage_precision", f"{figure.text!r} shows more digits than the source gives: "
                       "round it to the source's or fewer"), figure
    return None, figure


# ---- the annex ---------------------------------------------------------------------------------------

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
            if figure and figure.text not in figures:
                figures.append(figure.text)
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
