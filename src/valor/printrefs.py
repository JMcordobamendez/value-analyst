"""The names the printed page gives to the sources of a note, and the tags of the note it prints small.

A note cites a source by its id (a file hash, an accession, ``web-...``) and marks a judgement with a tag
(``[juicio: foso=ninguno; fuentes: ...]``): exact, checkable and unreadable. The page prints the same
places in words: ``[Informe anual 2025, p. 58]`` with a link to the source, and the judgement as «Foso:
ninguno. Fuentes: ...», on a line of its own. Nothing here changes the note, and no tag is left out.

The name of a source is the one the analyst gave it (``valor name-source``, kept in the run as
``source_names``) or, without one, what the run knows: its kind, its site and its date.

``segments`` is the only reading of these tags. The printer writes its HTML from it and ``check-note``
counts the numbers of ``plain`` (the same segments, joined), so ``check-pdf`` still finds every number of
the page among those of the note: an id that is not printed is not counted, and the year in a name is.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Any
from urllib.parse import quote, urlsplit

from valor.citations import CITA, PAGE, split_cita
from valor.esef.report import fiscal_year_label
from valor.judgements import MARKER
from valor.report import SOURCE_KIND
from valor.runfile import web_address

NAME_MIN, NAME_MAX = 3, 60
MARK = r"(?:✓!?|Q!?(?:P[½¹]?)?|P[½¹]?)[EJIRGSNMC]*(?![\w½¹])"  # the marks the engine puts after a figure
FORBIDDEN = re.compile(r"[\[\]«»<>|⟦⟧{}`*_\\✓½¹]")
# «45 M EUR P», «3,5 P»: a figure (it has decimals, thousands or a unit) with a mark right behind it, which
# would pass for a checked one. A bare whole number does not: «Cuentas 2025 PGC» is a name.
_UNIT = r"\s?(?:%|x|M|[A-Z]{3})(?:\s[A-Z]{3})?"
MARKED = re.compile(rf"(?:(?<![\d.,])(?:\d{{1,3}}(?:\.\d{{3}})+(?:,\d+)?|\d+,\d+)(?:{_UNIT})?|\d{_UNIT})"
                    rf"\s{MARK}(?=\s|$)")
GOES_ON = re.compile(r" ?[,.;:)](?!\S)| +[a-záéíóúñü]")  # the sentence is not over after a judgement
# A passage marker without its passage, as the printer is given it (``passages.inline``).
# The printer gives it as HTML text: «&amp;» holds a semicolon that is not one of the marker.
PASSAGE = re.compile(r"\[dato:((?:&#?\w+;|[^\[\]\n;«»])*)\]")
# The blanks before a marker that prints nothing go with it, unless a word follows it.
SILENT = re.compile(r"(?:[ \t]+(?=\[dato:\](?:[ \t\n.,;:)!?…]|$)))?\[dato:\]")
ONE_LINE = re.compile(r"[ \t]*\n?[ \t]*")
COUNTS = ("dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
          "trece", "catorce", "quince")
ESEF_ID = re.compile(r"[0-9A-Z]{20}-(\d{4}-\d{2}-\d{2})-(ESEF|UKSEF)\b")
# What each judgement is about, in the words of a reader, and its values where the key's own are a code.
SUBJECTS = {
    "foso": "Foso", "foso.confianza": "Confianza en el foso", "foso.intangibles": "Intangibles",
    "foso.costes_de_cambio": "Costes de cambio", "foso.efecto_red": "Efecto red",
    "foso.ventaja_en_costes": "Ventaja en costes", "foso.escala_eficiente": "Escala eficiente",
    "lynch": "Categoría de Lynch", **{f"fisher.p{n:02d}": "Respuesta" for n in range(1, 16)},
    "direccion.historial": "Trayectoria de la dirección", "direccion.dichos_y_hechos": "Dichos y hechos",
    "direccion.vision": "Visión", "direccion.alineamiento": "Alineamiento con el accionista",
    "direccion.capital": "Asignación de capital", "inmuebles.valoracion": "Valoración de los inmuebles",
    "inmuebles.deuda": "Deuda de los inmuebles", "inmuebles.reparto": "Reparto al accionista",
    "banca.provisiones": "Provisiones", "banca.depositos": "Depósitos",
    "promotora.ciclo": "Ciclo", "promotora.suelo": "Suelo", "promotora.caja": "Caja de la promoción",
    "seguros.reservas": "Reservas",
    "propiedad": "Propiedad", "virtud.sabiduria": "Sabiduría", "virtud.justicia": "Justicia",
    "virtud.valor": "Valor", "virtud.templanza": "Templanza", "promesa": "Promesa",
    "voz.clientes": "Voz de los clientes", "voz.empleados": "Voz de los empleados",
    "limite.financiera_cautiva": "Financiera cautiva",
    "partes.valoracion": "Fiabilidad de los valores de las partes"}
VALUES = {"volatiles": "volátiles", "no_lo_se": "no lo sé", "si": "sí", "no_material": "no material",
          "slow_grower": "crecimiento lento", "stalwart": "crecimiento estable",
          "fast_grower": "crecimiento rápido", "cyclical": "cíclica",
          "turnaround": "en recuperación", "asset_play": "activos ocultos"}
# A judgement whose scale would read otherwise under its subject: «favorable» beside the parts and their price
# reads as a verdict on the price, and what it judges is how far the outside values can be relied on.
KEY_VALUES = {"partes.valoracion": {"favorable": "alta", "desfavorable": "baja", "mixta": "desigual"}}


@dataclass(frozen=True)
class Label:
    text: str
    url: str | None = None
    pages: bool = False  # the address is a PDF: a page can be opened in it


@dataclass(frozen=True)
class Segment:
    kind: str  # "text" | "cite" | "judgement" | "aside" (a judgement inside a sentence) | "source"
    text: str
    url: str | None = None


def _host(url: str | None) -> str:
    try:
        host = (urlsplit(url or "").hostname or "").lower()
    except ValueError:
        host = ""
    return host.removeprefix("www.")


def _default_name(entry: Mapping[str, Any], address: str | None) -> str:
    """What the run alone says of a source: a report by its fiscal year, the one of the tables (decision
    0002), any other by its kind or site and its date."""
    if period := ESEF_ID.match(entry["id"]):
        return f"Cuentas {fiscal_year_label(date.fromisoformat(period[1]))} ({period[2]})"
    if entry["id"].startswith("web-"):
        return ", ".join(p for p in (_host(address) or "web", entry.get("published") or "sin fecha") if p)
    kind = SOURCE_KIND.get(entry.get("kind"), str(entry.get("kind") or "documento"))
    return ", ".join(p for p in (kind[:1].upper() + kind[1:], entry.get("filed")) if p)


def _apart(found: dict[str, Label], given: Collection[str]) -> dict[str, Label]:
    """``found`` with no name printed for two sources: the ones the engine made that are repeated say their
    closing date, and if that is not enough their whole id. A name the analyst gave stays as it is."""
    for more in (lambda key: (m := ESEF_ID.match(key)) and f", cierre {m[1]}", lambda key: f" ({key})"):
        count = Counter(label.text for label in found.values())
        found = {key: replace(label, text=label.text + (more(key) or ""))
                 if count[label.text] > 1 and key not in given else label for key, label in found.items()}
    return found


def labels_of(run: Mapping[str, Any]) -> dict[str, Label]:
    """``id -> Label`` for every source of the run, no two with the same name."""
    names = run.get("source_names") or {}
    found: dict[str, Label] = {}
    for entry in (*run.get("documents", ()), *run.get("snapshots", ())):
        address = web_address(entry.get("address") or entry.get("url"))
        pdf = entry.get("kind") in ("pdf", "pdf_report")
        found[entry["id"]] = Label(names.get(entry["id"]) or _default_name(entry, address), address, pdf)
    return _apart(found, names)


def _address(label: Label, locator: str) -> str | None:
    if label.url is None:
        return None
    page = PAGE.search(locator) if label.pages else None
    return label.url.partition("#")[0] + f"#page={page[1]}" if page else label.url


def cite(inner: str, labels: Mapping[str, Label]) -> Segment | None:
    document, locator = split_cita(inner)
    label = labels.get(document)
    if label is None:
        return None
    said = f"{label.text}, {locator}" if locator and locator != document else label.text
    return Segment("cite", f"[{said}]", _address(label, locator))


def _judgement(inner: str, labels: Mapping[str, Label]) -> Segment | None:
    """A judgement in words: what it is about, its value, its sources and what qualifies them. It is always
    printed: nobody checks that its paragraph says the same."""
    parts = [p.strip() for p in inner.split(";")]
    key, _, value = (p.strip() for p in parts[0].partition("="))
    if not value or key not in SUBJECTS:
        return None
    word = KEY_VALUES.get(key, {}).get(value) or VALUES.get(value, value.replace("_", " "))
    said = [f"{SUBJECTS[key]}: {word}"]
    for part in parts[1:]:
        if part.startswith("fuentes:"):
            ids = [i.strip() for i in part.removeprefix("fuentes:").split(",")]
            said.append("Fuentes: " + "; ".join(labels[i].text if i in labels else i
                                                for i in dict.fromkeys(ids) if i))
        elif part:
            said.append((part[:1].upper() + part[1:]).replace("=", ": "))
    return Segment("judgement", ". ".join(said))


def _counted(found: list[Segment]) -> list[Segment]:
    """Equal answers in a row (blanks and one line end at most between them) printed once, with their count
    in words: nine «Respuesta: no lo sé» say no more than one. The count keeps every one of them on the
    page (decision 0019). Other judgements are all printed. An «aside» still has no brackets here."""
    out: list[Segment] = []
    times: list[int] = []  # how many answers each segment of ``out`` stands for
    for segment in found:
        if segment.kind in ("judgement", "aside") and segment.text.startswith("Respuesta: ") \
                and len(out) >= 2 and out[-1].kind == "text" and ONE_LINE.fullmatch(out[-1].text) \
                and out[-2].kind == "judgement" and out[-2].text == segment.text \
                and times[-2] <= len(COUNTS):
            del out[-1], times[-1]
            out[-1] = segment
            times[-1] += 1
            continue
        out.append(segment)
        times.append(1)
    done = []
    for segment, count in zip(out, times, strict=True):
        said = f"{segment.text} ({COUNTS[count - 2]} puntos)" if count > 1 else segment.text
        done.append(Segment(segment.kind, f"({said})" if segment.kind == "aside" else said, segment.url))
    return done


def segments(text: str, labels: Mapping[str, Label]) -> list[Segment]:
    """``text`` cut into what the page prints as it is and what it prints in words. A citation or a
    judgement that cannot be read, or that names no source of the run, stays as it was typed. So does an id
    inside an address, or joined to digits that its name could run into."""
    if not labels:
        return [Segment("text", SILENT.sub("", text))] if text else []
    ids = "|".join(re.escape(i) for i in sorted(labels, key=len, reverse=True))
    source = rf"|(?<![\w/-])(?<!\d[.,:])(?P<source>{ids})(?![\w/-]|[.,:]\d)"
    pattern = re.compile(rf"(?P<silent>{SILENT.pattern})|(?P<passage>{PASSAGE.pattern})"
                         rf"|(?P<cite>{CITA.pattern})|(?P<judgement>{MARKER.pattern}){source}")
    out, last = [], 0
    for m in pattern.finditer(text):
        if m["silent"]:  # a passage whose label the next one prints
            out.append(Segment("text", text[last:m.start()]))
            last = m.end()
            continue
        if m["passage"]:
            found = cite(PASSAGE.fullmatch(m["passage"])[1], labels)
        elif m["cite"]:
            found = cite(CITA.fullmatch(m["cite"])[1], labels)
        elif m["judgement"]:
            found = _judgement(MARKER.fullmatch(m["judgement"])[1], labels)
            if found and GOES_ON.match(text, m.end()):
                found = Segment("aside", found.text)
        else:
            found = Segment("source", labels[m["source"]].text, labels[m["source"]].url)
        if found is None:
            continue
        out += [Segment("text", text[last:m.start()]), found]
        last = m.end()
    return _counted([s for s in (*out, Segment("text", text[last:])) if s.text])


def plain(text: str, labels: Mapping[str, Label]) -> str:
    """The text of the page: what ``segments`` prints, as one string. A judgement is a line of its own there,
    or stands in brackets inside its sentence, so nothing beside it joins it, nor what it parts."""
    return "".join(f"\n{s.text}\n" if s.kind == "judgement" else s.text for s in segments(text, labels))


def safe_href(url: str) -> str:
    """The address of a link with nothing in it that could close its attribute."""
    return quote(url, safe=":/?#[]@!$&()*+,;=%-._~")


def same_name(one: str, other: str) -> bool:
    """Whether two names read the same: compatible letters and capitals do not tell two sources apart."""
    return unicodedata.normalize("NFKC", one).casefold() == unicodedata.normalize("NFKC", other).casefold()


def name_problem(name: str, source_text: str | None) -> str | None:
    """Why ``name`` cannot name a source, or ``None``. ``source_text``: its address, its dates and its stored
    text; a number of the name has to be in it, because nobody checks a name against anything else. ``None``
    when they are not at hand (a run being loaded): the other rules hold."""
    from valor.notecheck import RTL, figures_in_words  # it imports this module
    from valor.tokens import numeric_tokens

    if not NAME_MIN <= len(name) <= NAME_MAX:
        return f"a name has {NAME_MIN} to {NAME_MAX} characters, not {len(name)}"
    if FORBIDDEN.search(name) or name != " ".join(name.split()) \
            or any(unicodedata.category(c)[0] == "C" for c in name):
        return ("a name is plain words: no brackets, quotes, Markdown marks, marks of the engine, hidden "
                "characters, line ends or doubled spaces")
    if marked := MARKED.search(name):
        return f"{marked[0]!r} would pass for a figure with a mark of the engine"
    if any(unicodedata.bidirectional(c) in RTL for c in name):
        return "a name has no right-to-left letters: they change the order of the figures beside them"
    if words := figures_in_words(name):
        return f"{words[0]!r} is a figure written in words: a name states none"
    for token in numeric_tokens(name) if source_text is not None else ():
        if not re.search(rf"(?<!\d)(?<!\d[.,]){re.escape(token.text)}(?!\d|[.,]\d)", source_text):
            return f"the source does not say {token.text}, neither in its address nor in its text"
    return None
