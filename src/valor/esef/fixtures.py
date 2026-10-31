"""Frozen ESEF fixtures: trim what filings.xbrl.org and GLEIF serve to what the engine may read.

Used by ``tools/capture_esef.py`` (live network, once, by a person) and by the golden tests (offline,
forever after). As for the SEC (``valor.fixtures``), the cut is by kind, never by today's mapping: every
numeric fact stays (dimensional ones too: they tell a parent-only report and the fiscal year), only the
text facts go (the block-tagged notes are most of the bytes); the package keeps its taxonomy (the
labels, definitions and anchors) and loses its report and images; the report keeps its text, the very
text ``store_document`` would keep, and nothing else.
"""

from __future__ import annotations

import io
import json
import zipfile
from html import escape

from valor.documents import html_to_text

FIXED_TIME = (1980, 1, 1, 0, 0, 0)  # a zip of the same files is the same bytes on every capture


def trim_xbrl_json(body: bytes) -> bytes:
    data = json.loads(body)
    info = data["documentInfo"]
    kept = {k: info[k] for k in ("documentType", "namespaces", "taxonomy") if k in info}
    facts = {k: v for k, v in data["facts"].items()
             if isinstance(v, dict) and "unit" in v.get("dimensions", {})}
    return json.dumps({"documentInfo": kept, "facts": facts}, separators=(",", ":"), sort_keys=True,
                      ensure_ascii=False).encode("utf-8")


def trim_package(body: bytes) -> bytes:
    """The schemas and linkbases of the package, re-zipped in a fixed order with a fixed date."""
    source = zipfile.ZipFile(io.BytesIO(body))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name in sorted(source.namelist()):
            if name.lower().endswith((".xsd", ".xml")) and "/reports/" not in f"/{name}":
                target.writestr(zipfile.ZipInfo(name, FIXED_TIME), source.read(name),
                                zipfile.ZIP_DEFLATED)
    return out.getvalue()


def trim_report(body: bytes) -> bytes:
    """The report as one paragraph per line of the text the engine stores: the same text, a few
    hundred KB instead of tens of MB of layout and embedded images."""
    lines = html_to_text(body).splitlines()
    return ("<html><body>\n" + "".join(f"<p>{escape(line)}</p>\n" for line in lines)
            + "</body></html>\n").encode("utf-8")


def trim_filings(items: list[dict], as_of: str) -> bytes:
    """The filings of the company added on or before ``as_of`` (a later one must not change what the
    golden tests mean), as one JSON:API page without a next link."""
    kept = [i for i in items if str(i["attributes"]["date_added"])[:10] <= as_of]
    return json.dumps({"data": kept, "links": {}, "meta": {"count": len(kept)}}, separators=(",", ":"),
                      sort_keys=True, ensure_ascii=False).encode("utf-8")
