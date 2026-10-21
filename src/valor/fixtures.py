"""Frozen real-data fixtures: trim SEC payloads to what the engine reads, then seed a cache.

Used by ``tools/capture_golden.py`` (live network, once, by a person with a SEC User-Agent) and
by the golden tests (offline, forever after).
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from lxml import etree
from lxml import html as lxml_html

from valor.http import seed_cache
from valor.interim import INTERIM_FORMS
from valor.sec.client import (
    ANNUAL_FORMS,
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    pad_cik,
)
from valor.sec.facts import TAXONOMIES
from valor.sec.instance import IX_NAMESPACES


def trim_companyfacts(body: bytes, *, min_end_year: int, filed_through: str | None = None) -> bytes:
    """Keep what the engine may read, NOT only what today's mapping reads.

    Trimming by the mapping would make the golden rule ("fix the mapping, never the table")
    circular: a concept the mapping lacks would already be gone from the frozen data. So the cut
    is by taxonomy (``us-gaap``, ``ifrs-full``, ``dei``, which carries the cover-page share
    count the split check reads) and by form: every annual-form row whose period ends in
    ``min_end_year`` or later, and the rows of the quarterly forms (10-Q, 10-QT and their
    amendments; not 8-K and the like) filed since the second most recent annual report. Those
    repeat year-end balances as comparatives and must not change a figure, so a golden test can
    prove it on real data.

    ``filed_through`` (an ISO date) drops every row filed after it, so that the frozen data is a
    snapshot as of that day: SEC data keeps growing, and a golden test that depends on "the 10-Qs
    after the last 10-K" must not change meaning when a new 10-K lands the day after a capture.
    """
    data = json.loads(body)
    annual_filed = sorted({r["filed"] for spec in _all_specs(data) for rows in
                           spec.get("units", {}).values() for r in rows
                           if _annual(r) and _through(r["filed"], filed_through)})
    cutoff = annual_filed[-2] if len(annual_filed) >= 2 else (annual_filed or ["0000"])[0]
    facts: dict[str, dict] = {}
    for taxonomy, concepts in data.get("facts", {}).items():
        if taxonomy not in TAXONOMIES:
            continue
        for name, spec in concepts.items():
            units = {}
            for unit, rows in spec.get("units", {}).items():
                kept = [r for r in rows if _through(r["filed"], filed_through)
                        and _keep(r, min_end_year, cutoff)]
                if kept:
                    units[unit] = kept
            if units:
                facts.setdefault(taxonomy, {})[name] = {**spec, "units": units}
    return json.dumps({"cik": data["cik"], "entityName": data["entityName"], "facts": facts},
                      separators=(",", ":")).encode()


def _all_specs(data: dict):
    for concepts in data.get("facts", {}).values():
        yield from concepts.values()


def _through(filed: str, filed_through: str | None) -> bool:
    return filed_through is None or filed <= filed_through


def _annual(row: dict) -> bool:
    return row["form"].removesuffix("/A") in ANNUAL_FORMS


def _keep(row: dict, min_end_year: int, cutoff: str) -> bool:
    if _annual(row):
        return int(row["end"][:4]) >= min_end_year
    return row["form"].removesuffix("/A") in INTERIM_FORMS and row["filed"] >= cutoff


def trim_submissions(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                     ) -> bytes:
    """Keep the identity block and the annual filings filed in ``min_filed_year`` or later (and
    not after ``filed_through``, as in ``trim_companyfacts``).

    The archive pages (``filings.files``) that can hold such filings stay listed, and
    ``wanted_pages`` names them so the capture can freeze them too: the SEC's ``recent`` block
    only covers the latest ~1000 filings and moves with every new 8-K, so without the pages the
    window would depend on the day of the capture.
    """
    data = json.loads(body)
    keep = {k: data[k] for k in ("cik", "name", "tickers", "sic", "sicDescription") if k in data}
    files = [f for f in data["filings"].get("files", [])
             if _page_wanted(f, min_filed_year, filed_through)]
    return json.dumps({**keep, "filings": {
        "recent": _trim_columns(data["filings"]["recent"], min_filed_year, filed_through),
        "files": files}}, separators=(",", ":")).encode()


def trim_submissions_page(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                          ) -> bytes:
    """One archive page of ``submissions``, cut like the ``recent`` block."""
    return json.dumps(_trim_columns(json.loads(body), min_filed_year, filed_through),
                      separators=(",", ":")).encode()


def wanted_pages(body: bytes, *, min_filed_year: int, filed_through: str | None = None
                 ) -> list[str]:
    """Names of the archive pages a capture must fetch and freeze."""
    files = json.loads(body)["filings"].get("files", [])
    return [f["name"] for f in files if _page_wanted(f, min_filed_year, filed_through)]


def _page_wanted(entry: dict, min_filed_year: int, filed_through: str | None) -> bool:
    last, first = entry.get("filingTo"), entry.get("filingFrom")
    if last and int(last[:4]) < min_filed_year:
        return False
    return not (first and filed_through and first > filed_through)


def _trim_columns(block: dict, min_filed_year: int, filed_through: str | None) -> dict:
    rows = [i for i, form in enumerate(block["form"])
            if form in ANNUAL_FORMS and int(block["filingDate"][i][:4]) >= min_filed_year
            and _through(block["filingDate"][i], filed_through)]
    return {k: [v[i] for i in rows] for k, v in block.items() if isinstance(v, list)}


def trim_tickers(body: bytes, cik: int) -> bytes:
    data = json.loads(body)
    kept = {k: v for k, v in data.items() if int(v["cik_str"]) == int(cik)}
    return json.dumps(kept, separators=(",", ":")).encode()


def trim_inline_document(html: bytes) -> bytes:
    """Keep only what the inline XBRL parser reads: the ``ix:header`` (contexts and units) and
    every outermost ``ix:nonFraction``, each in its own paragraph. A 1.5 MB annual report comes
    down to a few hundred KB; the narrative is dropped, so this is a parser fixture, not a copy
    of the report.

    The document is parsed as strictly as ``scan_inline`` parses it (no recovery, no entity
    expansion, no network): a filing the real parser would refuse is an error here, never a
    repaired extract that hides it (see ``strict_parse``)."""
    root = strict_parse(html)
    out = etree.Element(root.tag, nsmap=root.nsmap)
    body = etree.SubElement(out, "body")
    found = 0
    for ns in IX_NAMESPACES:
        for header in root.iter(f"{{{ns}}}header"):
            body.append(copy.deepcopy(header))
        for node in root.iter(f"{{{ns}}}nonFraction"):
            if node.getparent() is not None and node.getparent().tag == node.tag:
                continue  # a nested fact travels inside its parent
            item = copy.deepcopy(node)
            item.tail = None
            etree.SubElement(body, "p").append(item)
            found += 1
    if not found:
        raise ValueError("the document has no inline XBRL facts to keep")
    return etree.tostring(out, xml_declaration=True, encoding="utf-8")


def strict_parse(html: bytes) -> etree._Element:
    """The parse ``scan_inline`` does: no recovery, no entity expansion, no network."""
    try:
        return etree.fromstring(html, etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"xml_error:{exc}"[:300]) from exc


def seed_golden(cache_dir: Path, *, cik: int, tickers: bytes, submissions: bytes,
                facts: bytes, fetched_on: str, documents: dict[str, bytes] | None = None,
                pages: dict[str, bytes] | None = None) -> None:
    """``documents`` maps a filing's URL to its (trimmed) body; ``pages`` maps the name of a
    ``submissions`` archive page to its (trimmed) body."""
    for url, body in (documents or {}).items():
        seed_cache(cache_dir, url, body, fetched_on)
    for name, body in (pages or {}).items():
        seed_cache(cache_dir, URL_SUBMISSIONS_PAGE.format(name=name), body, fetched_on)
    seed_cache(cache_dir, URL_TICKERS, tickers, fetched_on)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=pad_cik(cik)), submissions, fetched_on)
    seed_cache(cache_dir, URL_FACTS.format(cik=pad_cik(cik)), facts, fetched_on)


_STATEMENT = re.compile(r"CONSOLIDATED\s+(STATEMENTS?\s+OF\s+[A-Z ]+|BALANCE\s+SHEETS?)", re.I)


def find_statement_row(
    document: bytes, printed: str, *, label: str | None = None, column: int | None = None,
) -> tuple[str, str] | None:
    """Where a printed figure sits in a filing: (statement heading, row label), or None.

    Only the table right under a heading such as "CONSOLIDATED BALANCE SHEETS" counts, so a
    figure that merely appears in a note or in the narrative is not found. ``printed`` is the
    figure as the statement prints it, without sign: ``10,959`` or ``6.13``. ``label`` (a regex
    on the row's label) and ``column`` (0 is the latest year) pin it to the right row and year:
    without them a figure would be "found" in any row that prints the same number.
    """
    heading = ""
    for el in lxml_html.fromstring(document).iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag == "table" and heading:
            statement, heading = heading, ""  # only the table right under the heading
            for tr in el.iter("tr"):
                cells = [re.sub(r"\s+", " ", "".join(td.itertext())).strip() for td in tr.iter("td")]
                cells = [c for c in cells if c and c not in ("$", ")", "%")]
                if len(cells) < 2 or (label and not re.search(label, cells[0], re.I)):
                    continue
                values = [c.strip("($)") for c in cells[1:]]
                if column is not None:
                    values = values[column:column + 1]
                if printed in values:
                    return statement, cells[0]
        elif el.tag in ("p", "div", "span") and el.text:
            text = el.text.strip()
            if len(text) < 90 and _STATEMENT.search(text):
                heading = re.sub(r"\s+", " ", text)
    return None
