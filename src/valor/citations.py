"""Citations: a quotation in a note, the document it says it comes from, and whether it is there.

A quotation is written ``«text» [cita: <document>, <locator>]`` (curly or straight double quotes
work too). ``<document>`` is the id of a filing in the run (``documents``: its accession number) or
of a web snapshot (``snapshots``: ``web-...``). ``<locator>`` is ``p. N`` (or ``pp. N-M``) for a
text with pages, a section for a filing (``Item 1A``, or the text of its heading), or, for a web
source, the snapshot id again or nothing at all. ``check-note`` calls ``verify`` for each one: the
quoted words must occur, in order, in the text the engine stored, inside the cited page or section.
Both sides go through ``normalise_for_match`` (case, quotes, dashes, spaces), so a typographic
difference is not a difference; a missing word is. An ellipsis (``...``, ``…``, ``[...]``) inside a
quotation lets its pieces be apart, in order; each piece has at least ``MIN_PIECE_WORDS`` words, so
that the ellipsis joins sentences and not words picked out of them. A piece is found as whole words:
``8`` is not in ``8.5 %`` and ``GAAP`` is not in ``non-GAAP``.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.documents import normalise_for_match

CITA = re.compile(r"\[cita:([^\]\n]*)\]")
_PARAGRAPH = r"(?:(?!\n[ \t]*\n)[^%s])+"
QUOTE = re.compile(rf'«{_PARAGRAPH % "»"}»|“{_PARAGRAPH % "”"}”|"[^"\n]+"')
QUOTED = re.compile(rf"(?P<quote>{QUOTE.pattern})[ \t]*[.,;]?[ \t]*(?P<cita>{CITA.pattern})")
STRAY_CITA = re.compile(r"\[cita\b[^\]\n]*(?:\]|$)", re.M)
QUOTE_WORDS = 5  # a quotation of this many words or more must carry its citation
MIN_PIECE_WORDS = 3  # the pieces of a quotation with an ellipsis
SECTION_CHARS = 40_000  # a section named by a heading of its own runs this far at most
PAGE = re.compile(r"(?:pp?|págs?)\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?", re.I)
FAMILY = re.compile(r"(item|part|section|chapter|note|article|parte|sección|capítulo|nota|artículo)"
                    r"\s+([0-9]+[a-z]?|[ivxlc]+)\b")
ELLIPSIS = re.compile(r"\[?\s*(?:\.\.\.|…)\s*\]?")


def split_cita(inner: str) -> tuple[str, str]:
    """``(document, locator)`` of what is inside ``[cita: ...]``; the locator may be empty."""
    document, _, locator = inner.partition(",")
    return document.strip(), locator.strip()


@dataclass(frozen=True)
class Source:
    id: str
    kind: str  # the kind of document, or "web"
    path: str | None
    sha256: str | None


class SourceProblem(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sources_of(run: dict[str, Any]) -> dict[str, Source]:
    found = {d["id"]: Source(d["id"], d.get("kind", "document"), d.get("text_path"), d.get("text_sha256"))
             for d in run.get("documents", [])}
    for s in run.get("snapshots", []):
        found[s["id"]] = Source(s["id"], "web", s.get("text_path"), s.get("text_sha256"))
    return found


def load_text(source: Source) -> str:
    """The stored text, or the reason it cannot be trusted: it is gone, or it is not the text the run
    was made with."""
    if not source.path or not source.sha256:
        raise SourceProblem("citation_text_missing", f"{source.id} has no stored text in this run")
    try:
        data = Path(source.path).read_bytes()
    except OSError as exc:
        raise SourceProblem("citation_text_missing",
                            f"{source.id}: the stored text cannot be read ({exc.strerror or exc})") from exc
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise SourceProblem("citation_text_changed", f"{source.id}: the stored text is not the one the run "
                            "recorded (its hash differs); fetch the document again and rerun report-tables")
    return data.decode("utf-8")


def _pieces(quote: str) -> list[str]:
    return [p for p in (normalise_for_match(part) for part in ELLIPSIS.split(quote)) if p]


def occurs(pieces: list[str], haystack: str) -> bool:
    """Every piece in ``haystack`` (already normalised), each after the end of the one before. A piece
    does not start inside a word or a number and does not end inside one (``8`` is not in ``8.5``)."""
    position = 0
    for piece in pieces:
        found = re.compile(r"(?<![\w.,-])" + re.escape(piece) + r"(?!\w|[.,]\d)").search(haystack, position)
        if found is None:
            return False
        position = found.end()
    return True


def _pages(text: str, locator: str) -> str | None:
    """The normalised text of the cited pages; ``None`` if the locator is not a page."""
    m = PAGE.fullmatch(locator)
    if not m:
        return None
    pages = text.split("\f")
    if len(pages) == 1:
        raise SourceProblem("citation_locator_unsupported",
                            "this text has no page breaks: cite the section instead of a page")
    first, last = int(m[1]), int(m[2] or m[1])
    if not 1 <= first <= last <= len(pages):
        raise SourceProblem("citation_page_missing", f"{locator}: the text has {len(pages)} pages")
    return normalise_for_match(" ".join(pages[first - 1:last]))


def _section(text: str, locator: str) -> str:
    """The normalised text of the cited section. ``Item 1A`` (or ``Part``, ``Nota``...) is the line that
    starts so; a heading (``Risk Factors``) is a short line that holds those words. A section that
    starts at ``Item 1A`` runs to the next ``Item`` of another number; one that starts at a line with
    no such number runs to the next line with the same words, or ``SECTION_CHARS`` at most. When the
    heading is also in the table of contents, every occurrence counts: the one of the contents is a
    line long and holds no quotation."""
    wanted = normalise_for_match(locator)
    flat = text.replace("\f", "\n")
    family = FAMILY.fullmatch(wanted)
    found: list[tuple[int, Any]] = []  # (offset, the family match of that line, if any)
    others: list[tuple[int, Any]] = []
    offset = 0
    for line in flat.split("\n"):
        norm = normalise_for_match(line)
        own = FAMILY.match(norm)
        if family:
            if own and own[1] == family[1]:
                (found if own[2] == family[2] else others).append((offset, own))
        elif norm and wanted in norm and len(norm) <= len(wanted) + 15:
            found.append((offset, own))
        elif own:
            others.append((offset, own))
        offset += len(line) + 1
    if not found:
        raise SourceProblem("citation_section_missing",
                            f"{locator!r} is not the start of a line of this text")
    spans = []
    for start, own in found:
        if own:  # the line says "Item 1A": the section is the item
            stops = [o for o, m in [*others, *found] if o > start and m and m[1] == own[1] and m[2] != own[2]]
            limit = len(flat)
        else:
            stops = [o for o, _ in found if o > start]
            limit = min(len(flat), start + SECTION_CHARS)
        spans.append(flat[start:min([*stops, limit])])
    return normalise_for_match("\n".join(spans))


def verify(quote: str, source: Source, locator: str) -> tuple[str, str] | None:
    """``None`` if the quotation is in the cited place; otherwise ``(code, message)``."""
    pieces = _pieces(quote)
    if not pieces:
        return "citation_malformed", "the quotation has no words"
    short = [p for p in pieces if len(p.split()) < MIN_PIECE_WORDS]
    if len(pieces) > 1 and short:
        return "citation_malformed", (f"each piece around an ellipsis needs {MIN_PIECE_WORDS} words at "
                                      f"least ({short[0]!r} has fewer): quote the sentence, not words "
                                      "picked out of it")
    try:
        text = load_text(source)
        whole = normalise_for_match(text.replace("\f", " "))
        if not locator or locator == source.id:
            if source.kind != "web":
                return "citation_malformed", f"{source.id}: a filing is cited with a page or a section"
            place = whole
        else:
            place = _pages(text, locator)
            if place is None:
                place = _section(text, locator)
    except SourceProblem as exc:
        return exc.code, str(exc)
    if occurs(pieces, place):
        return None
    if occurs(pieces, whole):
        return ("citation_quote_elsewhere",
                f"the quotation is in {source.id}, but not in {locator}: cite where it is")
    return "citation_quote_not_found", f"the quotation does not occur in {source.id}"
