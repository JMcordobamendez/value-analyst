"""The extension taxonomy of an ESEF report package: each extension's own label and definition, and
the IFRS element it is anchored to.

ESEF requires every extension of the primary statements to be anchored to a wider or narrower element
of the IFRS taxonomy (arcrole ``wider-narrower`` in the definition linkbase). The anchor is EVIDENCE
for an override the skill may propose, shown beside the gap; it is never applied by the engine. The
package is a zip: only its schemas (``.xsd``) and linkbases (``.xml``) are read, with entities and the
network off, and a package that would unpack beyond the limits is refused, never read in part.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from posixpath import basename

from lxml import etree

WIDER_NARROWER = "http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
LABEL_ROLE = "http://www.xbrl.org/2003/role/label"
DOCUMENTATION_ROLE = "http://www.xbrl.org/2003/role/documentation"
XLINK = "http://www.w3.org/1999/xlink"
LINK = "http://www.xbrl.org/2003/linkbase"
XSD = "http://www.w3.org/2001/XMLSchema"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
MAX_ENTRIES = 5000
MAX_UNPACKED = 300_000_000  # bytes, all the files read together
MAX_FILE = 50_000_000
MAX_RELATIONSHIPS = 1_000_000  # locator-to-target pairs its arcs expand to, all the linkbases together


class PackageError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class PackageInfo:
    labels: dict[str, str] = field(default_factory=dict)  # concept -> its standard label (English first)
    definitions: dict[str, str] = field(default_factory=dict)  # concept -> its documentation
    # extension concept -> [{"concept": the IFRS element, "relation": "narrower_than" | "wider_than"}]
    anchors: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    reports: list[str] = field(default_factory=list)  # the XHTML files under reports/

    def evidence(self, concept: str) -> dict[str, object]:
        """What the gap of an unmapped extension shows: its label, its definition and its anchors."""
        return {"label": self.labels.get(concept), "definition": self.definitions.get(concept),
                "anchors": self.anchors.get(concept, [])}


def _x(name: str) -> str:
    return f"{{{XLINK}}}{name}"


def _parse(data: bytes, name: str) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        return etree.fromstring(data, parser=parser)
    except etree.XMLSyntaxError as exc:
        raise PackageError("package_unreadable", f"{name}: not well-formed XML ({exc})") from exc


def _files(body: bytes) -> tuple[dict[str, bytes], list[str]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
        entries = archive.infolist()
    except (zipfile.BadZipFile, OSError) as exc:
        raise PackageError("package_unreadable", f"not a zip archive ({exc})") from exc
    if len(entries) > MAX_ENTRIES:
        raise PackageError("package_too_large", f"{len(entries)} files in the package")
    wanted = [e for e in entries if e.filename.lower().endswith((".xsd", ".xml"))]
    if sum(e.file_size for e in wanted) > MAX_UNPACKED or any(e.file_size > MAX_FILE for e in wanted):
        raise PackageError("package_too_large", "its taxonomy would unpack beyond the limits")
    files: dict[str, bytes] = {}
    for entry in wanted:
        with archive.open(entry) as handle:
            data = handle.read(MAX_FILE + 1)
        if len(data) > MAX_FILE or len(data) != entry.file_size:
            raise PackageError("package_too_large", f"{entry.filename}: not the size it declares")
        files[entry.filename] = data
    reports = sorted(e.filename for e in entries if "/reports/" in f"/{e.filename}"
                     and e.filename.lower().endswith((".xhtml", ".html", ".htm")))
    return files, reports


def _within_the_cap(pairs: int) -> None:
    if pairs > MAX_RELATIONSHIPS:
        raise PackageError("package_too_large",
                           f"its arcs expand to more than {MAX_RELATIONSHIPS} relationships")


def read_package(body: bytes, extensions: dict[str, str]) -> PackageInfo:
    """``extensions``: prefix -> namespace of the report's own taxonomy (``EsefReport.prefixes``)."""
    files, reports = _files(body)
    prefix_of = {uri: prefix for prefix, uri in extensions.items()}
    ids: dict[str, str] = {}  # "<schema file>#<id>" and "#<id>" -> concept
    trees = {name: _parse(data, name) for name, data in files.items()}
    for name, root in trees.items():
        if root.tag != f"{{{XSD}}}schema":
            continue
        prefix = prefix_of.get(root.get("targetNamespace", ""))
        if prefix is None:
            continue
        for el in root.iter(f"{{{XSD}}}element"):
            if el.get("id") and el.get("name"):
                ids[f"{basename(name)}#{el.get('id')}"] = f"{prefix}:{el.get('name')}"

    def concept(href: str) -> str | None:
        target, _, fragment = href.partition("#")
        if fragment.startswith("ifrs-full_"):
            return "ifrs-full:" + fragment.removeprefix("ifrs-full_")
        return ids.get(f"{basename(target)}#{fragment}")

    info = PackageInfo(reports=reports)
    labels: dict[str, list[tuple[int, str]]] = {}
    definitions: dict[str, list[tuple[int, int, str]]] = {}  # (language rank, order of appearance, text)
    pairs = 0
    for root in trees.values():
        if root.tag != f"{{{LINK}}}linkbase":
            continue
        for link in root:
            if not isinstance(link.tag, str):
                continue
            # a label may name several locators, and several resources; one insertion-ordered set per label
            locs: dict[str | None, dict[str, None]] = {}
            for loc in link.iter(f"{{{LINK}}}loc"):
                target = concept(loc.get(_x("href"), ""))
                if target:
                    locs.setdefault(loc.get(_x("label")), {})[target] = None
            if link.tag == f"{{{LINK}}}definitionLink":
                for arc in link.iter(f"{{{LINK}}}definitionArc"):
                    if arc.get(_x("arcrole")) != WIDER_NARROWER:
                        continue
                    wides, narrows = locs.get(arc.get(_x("from")), {}), locs.get(arc.get(_x("to")), {})
                    pairs += len(wides) * len(narrows)
                    _within_the_cap(pairs)
                    for wide in wides:
                        for narrow in narrows:
                            if narrow.split(":")[0] in extensions and wide.startswith("ifrs-full:"):
                                info.anchors.setdefault(narrow, []).append(
                                    {"concept": wide, "relation": "narrower_than"})
                            elif wide.split(":")[0] in extensions and narrow.startswith("ifrs-full:"):
                                info.anchors.setdefault(wide, []).append(
                                    {"concept": narrow, "relation": "wider_than"})
            elif link.tag == f"{{{LINK}}}labelLink":
                resources: dict[str | None, list[tuple[str | None, int, str]]] = {}
                for lab in link.iter(f"{{{LINK}}}label"):  # role, language rank and text, once each
                    rank = 0 if (lab.get(XML_LANG) or "").lower().startswith("en") else 1
                    resources.setdefault(lab.get(_x("label")), []).append(
                        (lab.get(_x("role")), rank, " ".join("".join(lab.itertext()).split())))
                for arc in link.iter(f"{{{LINK}}}labelArc"):
                    owners, found = locs.get(arc.get(_x("from")), {}), resources.get(arc.get(_x("to")), [])
                    pairs += len(owners) * len(found)
                    _within_the_cap(pairs)
                    for owner in owners:
                        for role, rank, text in found:
                            if role == DOCUMENTATION_ROLE:
                                known = definitions.setdefault(owner, [])
                                known.append((rank, len(known), text))
                            elif role == LABEL_ROLE:
                                labels.setdefault(owner, []).append((rank, text))
    info.definitions = {c: min(found)[2] for c, found in definitions.items()}
    info.labels = {c: min(found)[1] for c, found in labels.items()}
    for found in info.anchors.values():
        found.sort(key=lambda a: (a["relation"], a["concept"]))
    return info
