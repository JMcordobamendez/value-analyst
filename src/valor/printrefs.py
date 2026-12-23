"""The names the printed page gives to the sources of a note, and the tags of the note it prints small.

A note cites a source by its id (a file hash, an accession, ``web-...``) and marks a judgement with a tag
(``[juicio: foso=ninguno; fuentes: ...]``): exact, checkable and unreadable. The page prints the same
places in words: ``[Informe anual 2025, p. 58]`` with a link to the source, and the judgement as «Juicio:
ninguno. Fuentes: ...». Nothing here changes the note.

The name of a source is the one the analyst gave it (``valor name-source``, kept in the run as
``source_names``) or, without one, what the run knows: its kind, its site and its date.

``segments`` is the only reading of these tags. The printer writes its HTML from it and ``check-note``
counts the numbers of ``plain`` (the same segments, joined), so ``check-pdf`` still finds every number of
the page among those of the note: an id that is not printed is not counted, and the year in a name is.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlsplit

from valor.citations import CITA, PAGE, split_cita
from valor.judgements import MARKER
from valor.runfile import web_address

NAME_MIN, NAME_MAX = 3, 60
FORBIDDEN = re.compile(r"[\[\]«»<>|⟦⟧{}`*_\\\x00-\x1f]")
ESEF_ID = re.compile(r"[0-9A-Z]{20}-(\d{4})-\d{2}-\d{2}-(?:ESEF|UKSEF)\b")
VALUES = {"no_lo_se": "no lo sé", "si": "sí", "no_material": "no material"}


@dataclass(frozen=True)
class Label:
    text: str
    url: str | None = None
    pages: bool = False  # the address is a PDF: a page can be opened in it


@dataclass(frozen=True)
class Segment:
    kind: str  # "text" | "cite" | "judgement" | "source"
    text: str
    url: str | None = None


def _host(url: str | None) -> str:
    try:
        host = (urlsplit(url or "").hostname or "").lower()
    except ValueError:
        host = ""
    return host.removeprefix("www.")


def _default_name(entry: Mapping[str, Any], address: str | None) -> str:
    """What the run alone says of a source: a report by its year, any other by its kind or site and date."""
    if period := ESEF_ID.match(entry["id"]):
        return f"Cuentas {period[1]} (ESEF)"
    if entry["id"].startswith("web-"):
        return ", ".join(p for p in (_host(address) or "web", entry.get("published") or "sin fecha") if p)
    if entry.get("kind") == "pdf_report":
        return ", ".join(p for p in ("Informe PDF", entry.get("filed")) if p)
    return " de ".join(p for p in (str(entry.get("kind") or "documento"), entry.get("filed")) if p)


def labels_of(run: Mapping[str, Any]) -> dict[str, Label]:
    """``id -> Label`` for every source of the run. Two sources that would print the same name keep a
    tail of their ids, so that no name stands for two sources."""
    names = run.get("source_names") or {}
    found: dict[str, Label] = {}
    for entry in (*run.get("documents", ()), *run.get("snapshots", ())):
        address = web_address(entry.get("address") or entry.get("url"))
        pdf = entry.get("kind") in ("pdf", "pdf_report")
        found[entry["id"]] = Label(names.get(entry["id"]) or _default_name(entry, address), address, pdf)
    texts = [label.text for label in found.values()]
    return {key: label if texts.count(label.text) == 1
            else Label(f"{label.text} ({key[-6:]})", label.url, label.pages)
            for key, label in found.items()}


def _address(label: Label, locator: str) -> str | None:
    if label.url is None:
        return None
    page = PAGE.search(locator) if label.pages else None
    return label.url.partition("#")[0] + f"#page={page[1]}" if page else label.url


def _cite(inner: str, labels: Mapping[str, Label]) -> Segment | None:
    document, locator = split_cita(inner)
    label = labels.get(document)
    if label is None:
        return None
    said = f"{label.text}, {locator}" if locator and locator != document else label.text
    return Segment("cite", f"[{said}]", _address(label, locator))


def _judgement(inner: str, labels: Mapping[str, Label]) -> Segment | None:
    """A judgement in words: its value, its sources and what qualifies them. One with no source and no
    qualifier says nothing its paragraph does not: it prints nothing."""
    parts = [p.strip() for p in inner.split(";")]
    _, _, value = parts[0].partition("=")
    value = value.strip()
    if not value:
        return None
    said = []
    for part in parts[1:]:
        if part.startswith("fuentes:"):
            ids = [i.strip() for i in part.removeprefix("fuentes:").split(",")]
            names = dict.fromkeys(labels[i].text if i in labels else i for i in ids if i)
            said.append("Fuentes: " + "; ".join(names))
        elif part:
            said.append(part[:1].upper() + part[1:])
    if not said:
        return Segment("judgement", "")
    return Segment("judgement", ". ".join([f"Juicio: {VALUES.get(value, value.replace('_', ' '))}", *said]))


def segments(text: str, labels: Mapping[str, Label]) -> list[Segment]:
    """``text`` cut into what the page prints as it is and what it prints in words. A citation or a
    judgement that cannot be read, or that names no source of the run, stays as it was typed."""
    if not labels:
        return [Segment("text", text)]
    ids = "|".join(re.escape(i) for i in sorted(labels, key=len, reverse=True))
    pattern = re.compile(rf"(?P<cite>{CITA.pattern})|(?P<judgement>{MARKER.pattern})"
                         rf"|(?<![\w-])(?P<source>{ids})(?![\w-])")
    out, last = [], 0
    for m in pattern.finditer(text):
        if m["cite"]:
            found = _cite(CITA.fullmatch(m["cite"])[1], labels)
        elif m["judgement"]:
            found = _judgement(MARKER.fullmatch(m["judgement"])[1], labels)
        else:
            found = Segment("source", labels[m["source"]].text, labels[m["source"]].url)
        if found is None:
            continue
        before = text[last:m.start()]
        out += [Segment("text", before if found.text else before.rstrip(" ")), found]
        last = m.end()
    return [s for s in (*out, Segment("text", text[last:])) if s.text]


def plain(text: str, labels: Mapping[str, Label]) -> str:
    """The text of the page: what ``segments`` prints, as one string."""
    return "".join(s.text for s in segments(text, labels))


def safe_href(url: str) -> str:
    """The address of a link with nothing in it that could close its attribute."""
    return quote(url, safe=":/?#[]@!$&()*+,;=%-._~")


def name_problem(name: str, source_text: str) -> str | None:
    """Why ``name`` cannot name a source, or ``None``. ``source_text``: its address and its stored text;
    a number of the name has to be in it, because nobody checks a name against anything else."""
    from valor.tokens import numeric_tokens

    if not NAME_MIN <= len(name) <= NAME_MAX:
        return f"a name has {NAME_MIN} to {NAME_MAX} characters, not {len(name)}"
    if FORBIDDEN.search(name) or name != " ".join(name.split()):
        return "a name is plain words: no brackets, quotes, Markdown marks, line ends or doubled spaces"
    for token in numeric_tokens(name):
        if not re.search(rf"(?<!\d){re.escape(token.text)}(?!\d)", source_text):
            return f"the source does not say {token.text}, neither in its address nor in its text"
    return None
