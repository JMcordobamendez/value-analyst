"""Trim, measure and freeze a public PDF for the golden tests of the PDF import (Plan 6, Task 2).

    python tools/fetch_pdfs.py INDITEX --url "<url>" --year 2019 --kind annual --pages "3,58-64" \\
        --terms "<what the terms of the site say, as read today>"
    python tools/fetch_pdfs.py UNILEVER --file ~/Downloads/ar2025.pdf --year 2025 --kind annual ...

Writes tests/golden/pdf/<NAME>/<year>-<kind>.pdf (the pages asked, with their text layer) and adds the
report to tests/golden/pdf/SOURCES.toml: where it came from, the SHA-256 and size of the WHOLE original,
the original page number and printed page number of each page kept, the words of the text layer of each,
the day of the capture and the terms as read. ``--url`` downloads with ``valor.pdf.fetch`` (a 403 is
final: the file is asked for and given with ``--file``); an extract over ``--max-kb`` or an empty or
placeholder ``--terms`` is refused and nothing is written. In SOURCES.toml ``pdf_page`` is always the
page of the ORIGINAL; the position of a page in the extract is its index in ``pages_kept``. ``--file``
may come with ``--url`` (recorded, not downloaded) and ``--note`` (why it was given by hand). Both files go in
by write-then-``os.replace``, the extract first.

    python tools/fetch_pdfs.py --rebuild [NAME ...] [--file NAME YEAR-KIND PATH]

rebuilds the extracts from SOURCES.toml alone (they are not in git: decision 0011): each original is
downloaded from its recorded ``url`` (an entry given by hand is skipped unless ``--file`` names it), its
SHA-256 must be the recorded one (otherwise the site changed the file: that entry is refused and nothing
is written for it, exit 1) and the pages kept are trimmed again. SOURCES.toml is never edited.
Two keys of a ``pages_kept`` item are only read, never written: ``printed_by_hand = true`` marks a
printed page number corrected by hand and ``printed_page_tool`` is what the tool had read;
``spread = true`` marks a page of a PDF that prints two pages side by side (``printed_page`` is then the
half that holds what was kept).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import tomllib
import uuid
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from valor.pdf.fetch import MIN_WORDS, PdfFetchError, fetch_pdf

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "tests" / "golden" / "pdf"
MANUAL = "descarga manual: 403 a clientes automáticos"
_NAME = re.compile(r"[A-Z][A-Z0-9_]{1,30}")
_KIND = re.compile(r"[a-z][a-z0-9-]{0,30}")
_PRINTED = re.compile(r"\d{1,4}")


def trim(pdf_bytes: bytes, pages: Sequence[int]) -> bytes:
    """The pages asked (1-based, in the order given) of the PDF, text layer included."""
    import pymupdf

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as source, pymupdf.open() as out:
        for number in pages:
            if not 1 <= number <= source.page_count:
                raise ValueError(f"page {number} is not in a PDF of {source.page_count} pages")
            out.insert_pdf(source, from_page=number - 1, to_page=number - 1)
        return out.tobytes(garbage=4, deflate=True)


def _printed(text: str) -> int | None:
    """A standalone integer on one of the first two or last two non-empty lines (the foot first)."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in [*reversed(lines[-2:]), *lines[:2]]:
        if _PRINTED.fullmatch(line):
            return int(line)
    return None


def measure(pdf_bytes: bytes) -> list[dict]:
    """Per page: ``pdf_page`` (1-based), ``printed_page`` (None when there is none) and ``words``."""
    import pymupdf

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        return [{"pdf_page": n, "printed_page": _printed(page.get_text("text")),
                 "words": len(page.get_text("words"))} for n, page in enumerate(doc, start=1)]


def entry(*, url: str, source: str, original: bytes, pages: Sequence[int], rows: Sequence[dict],
          captured: str, terms: str) -> dict:
    """One report of SOURCES.toml; ``rows`` are the measures of the extract, one per kept page."""
    kept = []
    for number, row in zip(pages, rows, strict=True):
        item = {"pdf_page": number}
        if row["printed_page"] is not None:
            item["printed_page"] = row["printed_page"]
        kept.append(item)
    return {"url": url, "source": source, "sha256": hashlib.sha256(original).hexdigest(),
            "bytes": len(original), "captured": captured, "terms": terms, "pages_kept": kept,
            "text_layer": [{"pdf_page": number, "words": row["words"]}
                           for number, row in zip(pages, rows, strict=True)]}


def parse_pages(spec: str) -> list[int]:
    pages: list[int] = []
    for part in spec.split(","):
        low, dash, high = part.strip().partition("-")
        first, last = int(low), int(high) if dash else int(low)
        if first < 1 or last < first:
            raise ValueError(part)
        pages += range(first, last + 1)
    if not pages or len(set(pages)) != len(pages):
        raise ValueError(spec)
    return pages


def _value(value) -> str:
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{k} = {_value(v)}" for k, v in value.items()) + " }"
    if isinstance(value, list):
        return "[\n" + "".join(f"  {_value(v)},\n" for v in value) + "]"
    if isinstance(value, bool):  # before int: bool is an int
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")  # DEL is not allowed raw


def render(sources: dict) -> str:
    out = ["# Written by tools/fetch_pdfs.py: one table per frozen report.\n"]
    for name in sorted(sources):
        for report in sorted(sources[name]):
            out.append(f"\n[{name}.{json.dumps(report)}]\n")
            out += [f"{key} = {_value(value)}\n" for key, value in sources[name][report].items()]
    return "".join(out)


def _replace(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.part")
    try:
        temp.write_bytes(data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def rebuild(argv: list[str], *, golden_dir: Path, fetch) -> int:
    parser = argparse.ArgumentParser(prog="fetch_pdfs --rebuild")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("names", nargs="*", help="only these folders (default: all)")
    parser.add_argument("--file", nargs=3, action="append", default=[],
                        metavar=("NAME", "YEAR-KIND", "PATH"), help="the original of an entry given by hand")
    args = parser.parse_args(argv)
    record = golden_dir / "SOURCES.toml"
    try:
        sources = tomllib.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"fetch_pdfs: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    unknown = [name for name in args.names if name not in sources]
    if unknown:
        print(f"fetch_pdfs: not in SOURCES.toml: {', '.join(unknown)}", file=sys.stderr)
        return 1
    given = {(name, key): path for name, key, path in args.file}
    status = 0
    used = set()
    for name in args.names or sorted(sources):
        for key in sorted(sources[name]):
            used.add((name, key))
            report, label = sources[name][key], f"{name} {key}"
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    if (name, key) in given:
                        original = Path(given[name, key]).read_bytes()
                    elif report["source"] == "download" and report["url"]:
                        original = fetch(report["url"], Path(tmp)).path.read_bytes()
                    else:
                        print(f"skipped {label}: needs the file by hand "
                              f"(--rebuild --file {name} {key} PATH)")
                        continue
                    if hashlib.sha256(original).hexdigest() != report["sha256"]:
                        print(f"fetch_pdfs: {label}: the SHA-256 of the original is not the recorded one "
                              "(the file changed at its source): nothing was written", file=sys.stderr)
                        status = 1
                        continue
                    extract = trim(original, [item["pdf_page"] for item in report["pages_kept"]])
            except (PdfFetchError, OSError, ValueError, RuntimeError) as exc:
                print(f"fetch_pdfs: {label}: {type(exc).__name__}: {exc}", file=sys.stderr)
                status = 1
                continue
            _replace(golden_dir / name / f"{key}.pdf", extract)
            print(f"rebuilt {label}: {len(extract) / 1024:.0f} KB, {len(report['pages_kept'])} pages")
    for name, key in sorted(set(given) - used):
        print(f"fetch_pdfs: --file {name} {key}: no such entry in SOURCES.toml (or not among the names "
              "asked)", file=sys.stderr)
        status = 1
    return status


def main(argv: list[str], *, golden_dir: Path = GOLDEN_DIR, fetch=fetch_pdf) -> int:
    if "--rebuild" in argv:
        return rebuild(argv, golden_dir=golden_dir, fetch=fetch)
    parser = argparse.ArgumentParser(prog="fetch_pdfs")
    parser.add_argument("name", help="the folder name, in capitals (INDITEX)")
    parser.add_argument("--url", help="downloaded, or only recorded when --file is given")
    parser.add_argument("--file", help="a PDF given by hand, read instead of downloaded")
    parser.add_argument("--note", help=f"why the file was given by hand (default: {MANUAL})")
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--kind", required=True, help="annual, prospectus, ...")
    parser.add_argument("--pages", required=True, help="1-based, as in 3,58-64")
    parser.add_argument("--terms", required=True, help="the terms of use of the site, as read today")
    parser.add_argument("--max-kb", type=int, default=600)
    args = parser.parse_args(argv)
    if not args.url and not args.file:
        parser.error("one of --url or --file is required")
    if not _NAME.fullmatch(args.name) or not _KIND.fullmatch(args.kind):
        print("fetch_pdfs: NAME is capitals and digits, --kind lowercase words", file=sys.stderr)
        return 1
    if not args.terms.strip() or "<" in args.terms or ">" in args.terms:
        print("fetch_pdfs: --terms is what the terms of use say as read today, not left empty "
              "or as the placeholder", file=sys.stderr)
        return 1
    try:
        pages = parse_pages(args.pages)
    except ValueError:
        print(f"fetch_pdfs: {args.pages!r} is not a list of pages such as 3,58-64", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if args.file:
                original, url, source = Path(args.file).read_bytes(), args.url or "", args.note or MANUAL
            else:
                original = fetch(args.url, Path(tmp)).path.read_bytes()
                url, source = args.url, args.note or "download"
            extract = trim(original, pages)
            if len(extract) > args.max_kb * 1024:
                print(f"fetch_pdfs: the extract is {len(extract)} bytes, over the budget of "
                      f"{args.max_kb} KB: nothing was written; keep fewer pages", file=sys.stderr)
                return 2
            rows = measure(extract)
            record = golden_dir / "SOURCES.toml"
            sources: dict = (tomllib.loads(record.read_text(encoding="utf-8"))
                             if record.exists() else {})
            key = f"{args.year}-{args.kind}"
            sources.setdefault(args.name, {})[key] = entry(
                url=url, source=source, original=original, pages=pages, rows=rows,
                captured=date.today().isoformat(), terms=args.terms)
            text = render(sources)
            if tomllib.loads(text) != sources:  # what is written must read back as what is meant
                raise ValueError("SOURCES.toml would not read back as written")
        except (PdfFetchError, OSError, ValueError, RuntimeError) as exc:
            print(f"fetch_pdfs: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
    _replace(golden_dir / args.name / f"{key}.pdf", extract)
    _replace(record, text.encode("utf-8"))
    layered = sum(row["words"] >= MIN_WORDS for row in rows)
    print(f"captured {args.name} {args.year}: {len(extract) / 1024:.0f} KB, {len(rows)} pages, "
          f"text layer on {layered} of {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
