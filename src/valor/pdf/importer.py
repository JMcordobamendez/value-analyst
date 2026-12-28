"""``valor pdf-import`` and ``valor pdf-recheck`` (Plan 6, Task 15): a report's candidates into the store, and
every PDF figure of the company assembled again from what is stored.

The candidates are the input and the figures are derived (decision 1): an import stores the report whole
(its candidates replace that report's, never another's) and then assembles the company's reports together,
because checks 2 and 3 cross reports and a state kept incrementally would go stale. ``pdf-recheck`` and the
end of an ESEF ``fetch`` do the same with what is stored. Each assembly records the versions it was made
with (the chart, the mapping and the label table) in ``detail.pdf`` of the company, which ``_analysable``
compares with the running ones (decision 17).

What is checked here, before ``assemble`` (Task 11): the file is the one the skill read (its sha256 is the
header's, ``pdf_hash_differs``), and each statement's printed page is printed on its PDF page (a candidate
of a statement that is not goes to the quarantine as ``page``). A report of an issuer of the ESEF regime
whose ESEF company is not stored is refused (``esef_not_fetched``): a later ``fetch`` would make a second
company with the same ISIN. A new company of a country outside Europe and Switzerland is refused
(``pdf_country_not_supported``); a seat that is no market passes with the passage that names a European one.
"""

from __future__ import annotations

import json
import re
import shlex
import unicodedata
from collections import Counter
from dataclasses import asdict, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

from valor import docmarks, kinds, realestate, stakes
from valor.identifiers import is_isin
from valor.model import Fact, Flag, Source, Status
from valor.overrides import overrides_for
from valor.pagequote import PageQuoteError, check_on_page, check_quotes
from valor.pdf import assemble as assembly
from valor.pdf import checks as pdf_checks
from valor.pdf import text as pdf_text
from valor.pdf.candidates import CandidateError, CandidateFile, ReportHeader
from valor.pdf.labels import LabelTable, normalise
from valor.reasons import KIND_UNCHECKED, kind_candidate_sentence
from valor.runfile import sha256_file, write_bytes, write_text
from valor.store import Company, Document, PdfReport, Store
from valor.tickers import ticker_key

KIND = "pdf_report"  # the kind of the Document of a report (report.SOURCE_KIND names it)
# the issuers filings.xbrl.org holds: the ESEF regime (the European Union, Iceland, Liechtenstein and
# Norway) and Great Britain, whose reports the ESEF client reads as well
ESEF_COUNTRIES = frozenset({
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT",
    "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB"})
SUPPORTED_SEATS = ESEF_COUNTRIES | {"CH"}
# seats of companies listed in London and in Hong Kong: the seat decides nothing
OFFSHORE_SEATS = frozenset({"JE", "GG", "IM", "BM", "KY"})
# the places whose exchange an English report names «<place> Stock Exchange»
_PLACES = ("london|london and hong kong|irish|copenhagen|stockholm|helsinki|oslo|italian|milan|lisbon|prague|"
           "budapest|bucharest|warsaw|vienna|athens|luxembourg|frankfurt|berlin|munich|stuttgart|hamburg|"
           "düsseldorf|madrid|barcelona|bilbao|valencia|spanish|paris|brussels|amsterdam|ljubljana|zagreb|"
           "bratislava|bulgarian|cyprus|malta|swiss")
_SPANISH = "madrid|barcelona|bilbao|valencia"
EUROPEAN_MARKET = re.compile(
    rf"(?i)\b(?:(?:{_PLACES}) stock exchanges?|stock exchanges? of (?:london|{_SPANISH})|"
    rf"bolsas? (?:de valores )?de (?:{_SPANISH})|bolsas y mercados españoles|"
    r"bourse de (?:paris|bruxelles|luxembourg)|börse frankfurt|frankfurter wertpapierbörse|deutsche börse|"
    r"wiener börse|oslo børs|athens exchange|borsa italiana|euronext|xetra|alternative investment market|"
    r"six swiss exchange|(?-i:Swiss Exchange)|"  # «the Swiss exchange rate» is no market
    r"nasdaq (?:omx )?(?:stockholm|copenhagen|helsinki|iceland|nordic|baltic|tallinn|riga|vilnius|"
    r"first north)|"
    # AIM and SIX are words as well: in capitals only, and alone only as where something is traded
    r"(?-i:AIM) market|(?:on|to) (?-i:AIM)|(?-i:(?:on|to) (?:the )?SIX))\b")
# what the European Union and the press write for the ISO codes of Great Britain and Greece
COUNTRY_ALIASES = {"UK": "GB", "EL": "GR"}
LISTED = "where the shares are listed"
STANDARDS = ("ifrs-full", "us-gaap")  # the mappings the engine has
# the order of the states, best first: a change towards the front is an upgrade
RANK = {Status.PDF_CHECKED: 0, Status.PDF_CHECKED_PARTIAL: 1, Status.PDF_SINGLE: 2}
WORST = len(RANK)


class PdfImportError(Exception):
    """``code`` is ``pdf_hash_differs``, ``esef_not_fetched``, ``pdf_country_not_supported``,
    ``report_of_another_company`` or ``usage``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def label_table(chart) -> LabelTable:
    """The label table running now (a seam: the tests give their own)."""
    return LabelTable.load(chart)


def versions(ctx, company: Company) -> dict[str, str]:
    """What the PDF figures of the company are derived from: the chart, its mapping and the label table."""
    return {"chart_version": ctx.chart.version, "mapping_version": ctx.mapping_for(company).version,
            "labels_version": label_table(ctx.chart).version}


def pdf_dir(ctx) -> Path:
    return Path(ctx.config.docs_dir) / "pdf"


# ---- the company ------------------------------------------------------------------------------------


def _listed(source: Path, quote: str, page: int) -> dict[str, object]:
    """The passage of the report that names a European market, as stored."""
    try:
        check_quotes([quote], LISTED)
    except PageQuoteError as exc:  # a quotation badly made: it says nothing of the seat
        raise PdfImportError(exc.code, str(exc)) from exc
    try:
        check_on_page(source, page, [quote], LISTED)
    except PageQuoteError as exc:
        raise PdfImportError("pdf_country_not_supported", str(exc)) from exc
    passage = " ".join(quote.split())  # a line break inside the name of a market hides it from the list
    if not EUROPEAN_MARKET.search(passage):
        raise PdfImportError("pdf_country_not_supported", "the passage names no European market of the list")
    return {"quote": passage, "page": page}


def _company_for(store: Store, ref: str, header: dict, no_esef: bool, source: Path,
                 listed: tuple[str, int] | None) -> tuple[Company, bool]:
    """The stored company the report is of (by its ISIN), or the PDF-only company to create; ``True``
    when it is new. ``Store.company`` may raise ``AmbiguousCompany``."""
    isin = header["isin"].strip().upper()
    if not is_isin(isin):
        raise CandidateError("candidates_shape", f"company: {header['isin']!r} is not a valid ISIN")
    found, named = store.company(isin), store.company(ref)
    ticker = header["ticker"].strip()
    if named is None and ref.strip().upper() not in (isin, f"PDF:{isin}") \
            and ticker_key(ref) != ticker_key(ticker):  # a name for nothing stored, nor for this report
        raise PdfImportError("report_of_another_company",
                             f"the report is of {header['name']} ({isin}, {ticker}), not of {ref!r}")
    if found is not None:
        if named is not None and named.company_id != found.company_id:
            raise PdfImportError("report_of_another_company", f"the report is of {found.company_id} "
                                                              f"(ISIN {isin}), not of {named.company_id}")
        return found, False
    if named is not None:  # a stored company the ISIN does not lead to: never a second one beside it
        again = f": fetch it again with `valor fetch {named.lei} --isin {isin}`" if named.lei else ""
        raise PdfImportError("report_of_another_company",
                             f"{ref} is {named.company_id}, whose ISIN is {named.isin or 'not stored'}, and "
                             f"the report is of {isin}{again}")
    typed = header["country"].strip().upper()
    country = COUNTRY_ALIASES.get(typed, typed)
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise CandidateError("candidates_shape", "company: the country must be the two-letter ISO code (CH, "
                                                 f"GB), not {header['country']!r}")
    offshore = country in OFFSHORE_SEATS or (country not in SUPPORTED_SEATS and isin[:2] in OFFSHORE_SEATS)
    if not no_esef and (country in ESEF_COUNTRIES or isin[:2] in ESEF_COUNTRIES or offshore):
        if offshore:
            raise PdfImportError("esef_not_fetched",
                                 f"{header['name']} ({country}) has an offshore seat, which says nothing of "
                                 f"its market: run `valor fetch {isin}` first; only if that answers "
                                 "not_indexed, import with --no-esef and with --listed-quote and "
                                 "--listed-page, the passage of the report that names the European market")
        raise PdfImportError("esef_not_fetched",
                             f"{header['name']} ({country}) is an issuer of the ESEF regime: run `valor "
                             f"fetch {isin}` before, so that its PDF years hang from the ESEF company (a "
                             "later fetch would make a second company with the same ISIN); --no-esef only "
                             "if it has no ESEF report at all")
    detail = {"source": Source.PDF.value, "country": country, "tickers": [ticker]}
    if offshore:
        if listed is None:
            raise PdfImportError("pdf_country_not_supported",
                                 f"{country} is a seat, not a market: --listed-quote and --listed-page give "
                                 "the passage of the report that names a European market")
        detail["listed"] = _listed(source, *listed)
    elif country not in SUPPORTED_SEATS:  # before ``usage``: with no passage it is refused all the same
        raise PdfImportError("pdf_country_not_supported",
                             f"PDF import covers the EU, the EEA, the United Kingdom and Switzerland, not "
                             f"{country}")
    elif listed is not None:
        raise PdfImportError("usage", "--listed-quote is for a seat in Jersey, Guernsey, the Isle of Man, "
                                      "Bermuda or the Cayman Islands")
    standard = header["standard"].strip()
    if standard not in STANDARDS:
        raise CandidateError("candidates_shape",
                             f"company: the standard must be one of {', '.join(STANDARDS)}, not {standard!r}")
    return Company(f"pdf:{isin}", header["name"].strip(), ticker=ticker, isin=isin,
                   accounting_standard=standard, currency=header["currency"],
                   detail=detail), True


# ---- the file and its text --------------------------------------------------------------------------


def _source_file(header: ReportHeader, base: Path | None) -> Path:
    path = Path(header.file).expanduser()
    if not path.is_absolute() and base is not None:
        path = base / path
    if not path.is_file():
        raise pdf_text.TextError("pdf_unreadable", f"the report's file {path} does not exist")
    return path


def _keep(pdf: Path, folder: Path, digest: str) -> Path:
    """The copy of the PDF in the store, ``<docs_dir>/pdf/<sha256>.pdf`` (there already after
    ``pdf-fetch``)."""
    target = folder / f"{digest}.pdf"
    if not (target.is_file() and sha256_file(target) == digest):
        folder.mkdir(parents=True, exist_ok=True)
        write_bytes(target, pdf.read_bytes())
    if sha256_file(target) != digest:  # what was copied is what the skill read, or nothing is stored
        raise PdfImportError("pdf_hash_differs", f"{pdf} changed while it was being copied")
    return target


def _text_layer(pdf: Path) -> tuple[str, int]:
    """The text layer of every page, the pages apart by ``\\f`` (a citation of ``p. N`` reads page N)."""
    from valor.snapshots import SnapshotError, _pdf_text

    try:
        found = _pdf_text(pdf.read_bytes())
    except SnapshotError as exc:
        raise pdf_text.TextError("pdf_unreadable", f"cannot read the text of {pdf}: {exc}") from None
    return found.text, found.pages or 0


def _rasterised(folder: Path, digest: str) -> set[int]:
    """The pages ``pdf-rasterise`` drew of this PDF (none when its record is missing, unreadable or of
    another file or resolution)."""
    try:
        record = json.loads((folder / f"{digest}.rasterised.json").read_text(encoding="utf-8"))
        if record["pdf_sha256"] != digest or record["dpi"] != pdf_text.RASTER_DPI:
            return set()
        return {p for p in record["pages"] if type(p) is int}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


# ---- the page check ---------------------------------------------------------------------------------


def page_mismatches(pdf: Path, header: ReportHeader) -> dict[str, str]:
    """The statements whose printed page is not printed on the PDF page the header gives (``text.printed
    _numbers``: a spread prints two). A page with no text layer is one: its number cannot be read, so the
    page is not verified (and check 0b could take a candidate of another page for it)."""
    out = {}
    for name, pages in sorted(header.statements.items()):
        try:
            if not pdf_text.has_text_layer(pdf, pages.pdf_page):
                out[name] = (f"the {name} is printed page {pages.printed_page}, but the printed number of "
                             f"PDF page {pages.pdf_page} cannot be read (the page has no text layer): the "
                             "page given is not verified")
                continue
            numbers = pdf_text.printed_numbers(pdf, pages.pdf_page)
        except pdf_text.TextError as exc:
            out[name] = f"the {name} is on PDF page {pages.pdf_page}: {exc}"
            continue
        if pages.printed_page not in numbers:
            shown = ", ".join(map(str, numbers)) or "no number it can be read by"
            out[name] = (f"the {name} is printed page {pages.printed_page}, but PDF page {pages.pdf_page} "
                         f"prints {shown}: the page given is not the statement's")
    return out


def _header_of(row: PdfReport) -> ReportHeader | None:
    try:
        return assembly._header(row)
    except CandidateError:
        return None  # assemble quarantines every candidate of a header that does not parse


# spec of insurers, A: an insurer is analysed from its ESEF filing only. A short closed list of labels, lower
# case and with single spaces; it is looked for on the pages of the statements, never on the notes.
INSURER_LABELS = (
    "pasivos por contratos de seguro", "pasivos de contratos de seguro", "resultado del servicio de seguro",
    "insurance service result", "insurance contract liabilities", "insurance contracts liabilities",
    "insurance contracts issued that are liabilities", "insurance liabilities",
    "liabilities under insurance contracts",
    "résultat des activités d'assurance", "passifs liés à des contrats d'assurance",
    "passifs des contrats d'assurance",
    "versicherungstechnisches ergebnis", "verbindlichkeiten aus versicherungsverträgen",
    "provisiones técnicas", "technical provisions", "liabilities for insurance contracts",
    "passifs relatifs aux contrats d'assurance", "passività per contratti assicurativi")
# a whole label, though it may be in the plural or the number of a footnote may stick to it, and never
# «social insurance» (what an employer owes for its staff) nor «self-insurance» (the risk a company keeps).
# «Reinsurance» is insurance too.
_INSURER_LABEL = re.compile(
    rf"(?<![^\W\d_])(?<!social[ -])(?<!self[ -])(?:re(?=insurance))?"
    rf"(?:{'|'.join(map(re.escape, INSURER_LABELS))})"
    r"s?(?![^\W\d_])")
_HOW_TO_SAY_SO = "`valor fetch <company> --kind general --kind-reason \"why\"`"


class _InsuranceInside(PdfImportError):
    """A report whose statements carry the label of an insurer: a stored one has its figures taken out."""


def _financial(company: Company) -> bool:
    """A stored bank or insurer, accepted or still a candidate: nothing of it comes from a PDF."""
    kind = realestate.kind_in(company)  # only a financial kind has a pending code
    return bool(kinds.spec(kind.kind).pending_code or kinds.pending(kind.candidate))


def _financial_refusal(company: Company) -> PdfImportError:
    return PdfImportError("financial_company_not_by_pdf",
                          f"{company.company_id} is a bank or an insurer, or waits as one: its figures come "
                          "from its ESEF report (`valor fetch <company>`), not from a PDF. If it is neither, "
                          f"say so with {_HOW_TO_SAY_SO}")


def _statement_pages(header: ReportHeader, count: int) -> list[int]:
    """The pages of the statements: each from its first page up to the one the next begins on, since a
    statement can run over two; the last one with the two pages after it."""
    starts = sorted({s.pdf_page for s in header.statements.values()})
    ends = [*(following - 1 for following in starts[1:]), starts[-1] + 2] if starts else []
    return [n for first, last in zip(starts, ends, strict=True) for n in range(first, min(last, count) + 1)]


def _refuse_financial_by_pdf(company: Company, header: ReportHeader, source: Path,
                             choice: realestate.Choice | None, fetched: bool) -> None:
    """A bank or an insurer is not imported as a PDF: a stored company of a financial kind, or a report
    whose statements carry the label of an insurer's account or balance sheet. A label says there is
    insurance inside, not what the company is, so a person who answers ``general``, now or before, lifts
    that second refusal."""
    if _financial(company):
        raise _financial_refusal(company)
    if not realestate.said_no_insurer(choice, realestate.kind_in(company)):
        _refuse_labels(header, source, fetched)


def _refuse_labels(header: ReportHeader, source: Path, fetched: bool) -> None:
    pages = _text_layer(source)[0].split("\f")
    for number in _statement_pages(header, len(pages)):
        # a PDF may write an accent apart from its letter: composed first, or no label would fit
        text = unicodedata.normalize("NFC", pages[number - 1]).lower().replace("\u2019", "'")
        text = " ".join(text.split())
        if found := _INSURER_LABEL.search(text):
            say = _HOW_TO_SAY_SO if fetched else '`valor pdf-import ... --kind general --kind-reason "why"`'
            raise _InsuranceInside("financial_company_not_by_pdf",
                                   f'PDF page {number} of the statements says "{found[0]}": there is '
                                   "insurance inside. An insurer is loaded from its ESEF report (`valor "
                                   "fetch <company>`), never from a PDF; if it is not an insurer (an "
                                   f"industrial group with a captive one, say), say so with {say}")


def _refuse_stored(company: Company, folder: Path, reports: list[PdfReport],
                   choice: realestate.Choice | None) -> None:
    """The labels again, on the reports already stored: one may have come in before a label was looked
    for. A copy that is missing or a header that does not parse is left for the assembly to say."""
    if realestate.said_no_insurer(choice, realestate.kind_in(company)):
        return
    fetched = (company.detail or {}).get("source") != Source.PDF.value
    for row in reports:
        copy = folder / f"{row.report_id}.pdf"
        if copy.is_file() and (header := _header_of(row)) is not None:
            _refuse_labels(header, copy, fetched)


def _take_out(ctx, company: Company) -> None:
    """The PDF figures of the company removed; the reports and what was read of them stay stored. The
    versions are noted, so that the analysis does not ask for a recheck that would only be refused."""
    ctx.store.replace_facts(company.company_id, Source.PDF, [])
    ctx.store.replace_pdf_quarantine(company.company_id, [])
    ctx.store.upsert_company(replace(company, detail={**(company.detail or {}),
                                                      "pdf": versions(ctx, company)}))


def _pages_of_the_pdf(pdf: Path, header: ReportHeader) -> None:
    """The pages the header cites besides its statements' (a scale note, a change of currency) must be
    pages of the PDF (final review, A5): a citation of no page vouches for nothing."""
    count = pdf_text.page_count(pdf)
    for field in ("scale_note_page", "currency_change_page"):
        page = getattr(header, field)
        if page is not None and page > count:
            raise CandidateError("candidates_invalid", f"report: {field} is {page}, but the PDF has "
                                                       f"{count} pages")


def _restatement_page(count: int | None, body: Any) -> str | None:
    """Why a candidate's ``restatement_page`` is no page of a PDF of ``count`` pages, or ``None``."""
    page = body.get("restatement_page") if isinstance(body, dict) else None
    if type(page) is not int or count is None or 1 <= page <= count:
        return None
    return f"the restatement is cited on PDF page {page}, but the PDF has {count} pages"


def _refused(folder: Path, rows: list[tuple[PdfReport, list[tuple[str, dict]]]]) -> dict:
    refused = {}
    for row, bodies in rows:
        header = _header_of(row)
        if header is None:
            continue
        pdf = folder / f"{row.report_id}.pdf"
        wrong = page_mismatches(pdf, header)
        try:
            count: int | None = pdf_text.page_count(pdf)
        except pdf_text.TextError:
            count = None  # the statements' page check refuses an unreadable PDF on its own
        unproven = pdf_checks.date_unproven(pdf, header)  # the one-year shift (final re-review)
        for cid, body in bodies:
            statement = body.get("statement") if isinstance(body, dict) else None
            if statement in wrong:
                refused[(row.report_id, cid)] = ("page", wrong[statement])
            elif (why := _restatement_page(count, body)) is not None:
                refused[(row.report_id, cid)] = ("page", why)
            elif unproven is not None:
                refused[(row.report_id, cid)] = ("date_unproven", unproven)
    return refused


# ---- the assembly -----------------------------------------------------------------------------------


def _key(f: Fact) -> tuple:
    return (f.line_item, Flag.INTERIM in f.flags, f.period_start or "", f.period_end)


def _store_key(f: Fact) -> tuple:  # the fact_key of the store: no interim, the document
    return (f.line_item, f.period_start or "", f.period_end, f.document or "")


def _distinct(facts: list[Fact]) -> tuple[list[Fact], list[str]]:
    """The facts with no two on one ``fact_key``. Two refused derived figures (no value, no report) of an
    annual and an interim period that end on the same day would share it: each then takes as its document
    the reports its period was read in, or ``refused:annual`` / ``refused:interim`` when there are none
    or they are the same. Neither is ever left out: a line missing from the store reads as not tagged,
    an assumed zero. Two figures still on one key are a fault of the assembly, which raises."""
    count = Counter(_store_key(f) for f in facts)
    if all(n == 1 for n in count.values()):
        return facts, []
    read_in: dict[tuple, set[str]] = {}
    for f in facts:
        if f.document:
            read_in.setdefault((Flag.INTERIM in f.flags, f.period_end), set()).update(f.document.split(", "))
    moved = {i for i, f in enumerate(facts)
             if count[_store_key(f)] > 1 and f.value is None and f.document is None}
    out = []
    for i, f in enumerate(facts):
        reports = read_in.get((Flag.INTERIM in f.flags, f.period_end)) if i in moved else None
        out.append(replace(f, document=", ".join(sorted(reports))) if reports else f)
    again = Counter(_store_key(f) for f in out)
    out = [replace(f, document=f"refused:{'interim' if Flag.INTERIM in f.flags else 'annual'}")
           if i in moved and again[_store_key(f)] > 1 else f for i, f in enumerate(out)]
    last = Counter(_store_key(f) for f in out)
    if any(n > 1 for n in last.values()):
        twice = sorted(k for k, n in last.items() if n > 1)
        raise ValueError(f"the assembly gave two figures on one fact_key: {twice}")
    return out, []


def stored_facts(store: Store, company_id: str) -> list[Fact]:
    return [*store.facts(company_id, source=Source.PDF),
            *store.facts(company_id, source=Source.PDF, interim=True)]


def _changes(before: list[Fact], after: list[Fact]) -> tuple[list[dict], list[dict]]:
    """The figures that were stored before and changed state: up (``upgraded``) or not (``downgraded``)."""
    old = {_key(f): f.status for f in before}
    up, down = [], []
    for f in after:
        was = old.get(_key(f))
        if was is None or was == f.status:
            continue
        row = {"line_item": f.line_item, "fiscal_year": f.fiscal_year, "period_start": f.period_start,
               "period_end": f.period_end, "interim": Flag.INTERIM in f.flags, "from": str(was),
               "to": str(f.status)}
        (up if RANK.get(f.status, WORST) < RANK.get(was, WORST) else down).append(row)
    return up, down


def reassemble(ctx, company_id: str, reports: list[PdfReport],
               choice: realestate.Choice | None = None) -> dict[str, Any]:
    """Assemble ``reports`` (every report of the company, unless a caller is wrong) from the stored
    candidates and replace the company's PDF figures, its quarantine and ``detail.pdf``. A PDF-only company
    is asked here whether it is mostly stakes (``choice`` answers), and ``detail.kind`` says what came of it.
    Runs inside the caller's transaction (``atomic``): it opens none."""
    store = ctx.store
    company = store.company(company_id)
    assert company is not None and company.company_id == company_id
    if _financial(company):
        raise _financial_refusal(company)
    folder = pdf_dir(ctx)
    for row in reports:
        copy = folder / f"{row.report_id}.pdf"
        if not copy.is_file():
            raise pdf_text.TextError("pdf_unreadable", f"the stored copy of report {row.report_id} is "
                                                       f"missing from {folder}: import the report again")
        if sha256_file(copy) != row.report_id:  # the candidates were read from another file
            raise PdfImportError("pdf_hash_differs", f"the stored copy {copy} is not report {row.report_id} "
                                                     "(its sha256 differs): import the report again")
    _refuse_stored(company, folder, reports, choice)
    bodies: dict[str, list[tuple[str, dict]]] = {}
    for rid, cid, body in store.pdf_candidates(company_id):
        bodies.setdefault(rid, []).append((cid, body))
    rows = [(row, bodies.get(row.report_id, [])) for row in reports]
    before = stored_facts(store, company_id)
    labels = label_table(ctx.chart)
    mapping = ctx.mapping_for(company)
    esef = store.facts(company_id, source=Source.ESEF_XBRL)
    done = assembly.assemble(company, rows, folder, labels=labels, chart=ctx.chart, mapping=mapping,
                             overrides=overrides_for(store, company_id), esef_facts=esef,
                             refused=_refused(folder, rows))
    facts, notes = _distinct(done.facts)
    store.replace_facts(company_id, Source.PDF, facts)
    store.replace_pdf_quarantine(company_id, [
        {"report_id": q.report_id, "cid": q.cid, "line_item": q.line_item, "check_failed": q.check_failed,
         "why": q.why, "body": q.body} for q in done.quarantine])
    made = versions(ctx, company)
    detail = {**(company.detail or {}), "pdf": made}
    if detail.get("source") == Source.PDF.value:  # an ESEF or SEC company is asked at its fetch
        evidence = stakes.pdf_evidence(done.balance)
        found = realestate.Kind(realestate.GENERAL, None,
                                {"kind": stakes.HOLDING} if evidence else None, evidence or {}, None)
        kind = realestate.resolve(found, choice, realestate.kind_in(company), date.today().isoformat())
        if kind.candidate or kind.set_by_hand:
            detail["kind"] = kind.as_dict()
        else:
            detail.pop("kind", None)
        if stakes.unchecked(done.balance) and not (kind.candidate or kind.set_by_hand):
            notes = [*notes, KIND_UNCHECKED]
    if (company.detail or {}).get("source") == Source.PDF.value:  # its chart is the assembly's, not a fetch's
        detail.update(chart_version=made["chart_version"], mapping_version=made["mapping_version"])
    store.upsert_company(replace(company, detail=detail))
    up, down = _changes(before, facts)
    return {"assembled": done, "facts": facts, "upgraded": up, "downgraded": down, "notes": notes,
            "versions": made,
            # the kind of a fetched company is asked and answered at its fetch: it is not said here
            "kind": detail.get("kind") if detail.get("source") == Source.PDF.value else None}


def _statuses(summary: dict, kind: str) -> dict[str, dict[str, int]]:
    return {year: entry["statuses"] for year, entry in summary[kind].items()}


def _figures(facts: list[Fact], rid: str | None) -> list[Fact]:
    """The figures with a reading of the report (all of them when ``rid`` is ``None``)."""
    if rid is None:
        return facts
    return [f for f in facts if (f.document and rid in f.document.split(", "))
            or any(a.get("report") == rid for a in (f.detail or {}).get("also_read", ()))]


# ---- the commands -----------------------------------------------------------------------------------


def _not_of_another(store: Store, company: Company, digest: str) -> None:
    """The same PDF is one company's: its document (``pdf:<sha256>``) and its report row are never taken
    from the company that imported it first."""
    for other in store.companies():
        if other.company_id == company.company_id:
            continue
        if any(r.report_id == digest for r in store.pdf_reports(other.company_id)) or any(
                d.url == f"pdf:{digest}" for d in store.documents(other.company_id)):
            raise PdfImportError("report_of_another_company",
                                 f"this PDF (sha256 {digest}) is a report of {other.company_id} already, "
                                 f"not of {company.company_id}")


def import_report(ctx, company_ref: str, cand: CandidateFile, *, no_esef: bool,
                  base: Path | None = None, choice: realestate.Choice | None = None,
                  listed: tuple[str, int] | None = None) -> dict[str, Any]:
    """``valor pdf-import``: the report of ``cand`` (its PDF beside the candidates file, ``base``) into its
    company, and every PDF figure of that company assembled again. ``choice`` answers the kind of a PDF-only
    company. ``listed`` (a quotation and its PDF page) names the European market of a new company whose seat
    is no market."""
    header = cand.report
    source = _source_file(header, base)
    digest = sha256_file(source)
    if digest != header.sha256:
        raise PdfImportError("pdf_hash_differs",
                             f"{source} has sha256 {digest}, not the {header.sha256} of the candidates "
                             "file: the file was replaced after its pages were read; rasterise and read "
                             "it again")
    _pages_of_the_pdf(source, header)
    store = ctx.store
    if docmarks.PARENT_ONLY in docmarks.marks_of(store, digest):
        raise PdfImportError("pdf_of_parent_accounts",
                             "the document is marked as the parent company's own accounts: its figures are "
                             "not the group's; import the consolidated accounts")
    company, new = _company_for(store, company_ref, cand.company, no_esef, source, listed)
    if choice is not None and not new and (company.detail or {}).get("source") != Source.PDF.value:
        raise PdfImportError("usage", f"{company.company_id} was fetched: its kind is answered with "
                                      "`valor fetch <company> --kind ...`")
    fetched = not new and (company.detail or {}).get("source") != Source.PDF.value
    _refuse_financial_by_pdf(company, header, source, choice, fetched)
    if not new:
        _refuse_stored(company, pdf_dir(ctx), store.pdf_reports(company.company_id), choice)
    notes = []
    if not new:
        notes.append(f"the report goes to {company.company_id} ({company.name}), the stored company of "
                     f"ISIN {cand.company['isin'].strip().upper()}: the company of the candidates file "
                     "is not used")
    folder = pdf_dir(ctx)
    kept = _keep(source, folder, digest)
    layer, pages = _text_layer(kept)
    text_path = folder / f"{digest}.txt"
    write_text(text_path, layer)
    drawn = _rasterised(folder, digest)
    never: dict[int, list[str]] = {}
    for c in cand.candidates:
        if c.page not in drawn:
            never.setdefault(c.page, []).append(c.id)
    notes += [f"page_not_rasterised: PDF page {page} was never drawn by `valor pdf-rasterise`, yet "
              f"{len(ids)} candidate(s) are read on it ({ids[0]} first): look at the page if a figure "
              "is doubted"
              for page, ids in sorted(never.items())]
    _not_of_another(store, company, digest)
    url = f"pdf:{digest}"  # the primary key of a Document: the file's own, not an address a year reuses
    raw_header = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in asdict(header).items()}
    row = PdfReport(company.company_id, digest, header.kind, header.fiscal_year,
                    header.period_end.isoformat(), header.months, header.language, header.carve_out,
                    header.url or url,
                    Path(header.file).name,
                    header.published.isoformat(), raw_header, datetime.now().isoformat(timespec="seconds"))
    bodies = [(c.id, asdict(c)) for c in cand.candidates]
    with store.atomic():
        if new:
            store.upsert_company(company)
        store.upsert_document(Document(url, company.company_id, KIND, str(kept), str(text_path), digest,
                                       date.today().isoformat(), accession=digest,
                                       filed=header.published.isoformat(),
                                       detail={"file": Path(header.file).name, "pages": pages,
                                               "url": header.url}))
        store.put_pdf_report(row, bodies)
        result = reassemble(ctx, company.company_id, store.pdf_reports(company.company_id), choice)
    done = result["assembled"]
    mine = [q for q in done.quarantine if q.report_id == digest]
    figures = _figures(result["facts"], digest)
    answer = {
        "company_id": company.company_id,
        "report": {"report_id": digest, "kind": header.kind, "fiscal_year": header.fiscal_year,
                   "candidates": len(bodies)},
        "read": len(bodies) - len(mine),
        "quarantined": len(mine),
        "unverified": sum(f.status == Status.UNVERIFIED for f in figures),
        "years": _statuses(done.summary, "years"),
        "interim": _statuses(done.summary, "interim"),
        "check3": done.summary["check3"],
        "upgraded": result["upgraded"],
        "downgraded": result["downgraded"],
        "quarantine": [{"cid": q.cid, "line_item": q.line_item, "check": q.check_failed, "why": q.why}
                       for q in mine],
        "label_not_mapped": [{"cid": e["cid"], "label": e["label"]} for e in done.summary["label_not_mapped"]
                             if e["report_id"] == digest],
        "versions": result["versions"],
        "notes": [*notes, *result["notes"]],
        **_how_to_map(company.company_id, store.pdf_reports(company.company_id),
                      done.summary["unmapped_rows"], {digest}),
    }
    return _with_kind(answer, result["kind"])


def _how_to_map(company_id: str, reports: list[PdfReport], rows: list[dict],
                asked: set[str]) -> dict[str, str]:
    """``next``, when a label of the ``asked`` reports was left with no line: the command that maps it, over
    the period ends of the columns of its reports, and the one that reads the stored candidates again with it.
    ``rows`` are the rows with no line, each with its period end and whether the company marks it there as no
    line. No command leads round that mark: an override goes by label and dates, and names no statement."""
    ref = shlex.quote(company_id)

    def command(label: str, ends: list[str]) -> str:
        return (f'valor override {ref} "{label}" <line_item> --from {ends[0]} --to {ends[-1]} '
                '--reason "<why>"')

    marked: dict[str, set[str]] = {}
    for row in rows:
        if row["marked"]:
            marked.setdefault(normalise(row["label"]), set()).add(row["end"])
    theirs = [row for row in rows if row["report_id"] in asked]
    plain = {row["report_id"] for row in theirs if normalise(row["label"]) not in marked}
    said, mine = [], []
    for held in sorted({normalise(row["label"]) for row in theirs} & marked.keys()):
        label = next(row["label"] for row in theirs if normalise(row["label"]) == held)
        other = sorted({row["end"] for row in rows if normalise(row["label"]) == held and not row["marked"]})
        said.append(f"«{label}»: marked in the label table for this company as no line of the chart, at "
                    f"{', '.join(sorted(marked[held]))}. Leave those a gap, with no override.")
        if not other:
            continue
        if any(other[0] <= end <= other[-1] for end in marked[held]):
            said.append("Its other rows cannot be mapped either: an override names no statement and would "
                        "reach the marked ones.")
        else:
            mine.append(f"`{command(label, other)}`")
    if mine:
        said.append("For its other dates, where the printed row is the line's own quantity: "
                    f"{'; '.join(mine)}.")
    ends = sorted(day for r in reports if r.report_id in plain
                  for key in ("period_end", "comparative_end", "balance_comparative_end")
                  if (day := r.header.get(key)))
    if ends:
        said.append(f"{'another' if said else 'a'} label of label_not_mapped that no line names: where the "
                    f"printed row is that line's own quantity, `{command('<label>', ends)}`.")
    if mine or ends:
        said.append(f"Then `valor pdf-recheck {ref}`, which takes it (references/pdf.md section 8). A cost "
                    "printed in brackets that the plan stores positive needs `--sign -1`; an override "
                    "already made for that label is taken off first, with `valor override remove <id>`. No "
                    "override mends a row whose `why` names a line of another statement, or one read on the "
                    "face of its statement: leave it a gap.")
    return {"next": " ".join(said)} if said else {}


def recheck(ctx, company: Company) -> dict[str, Any]:
    """``valor pdf-recheck``: the company's PDF figures assembled again from the stored candidates (after a
    label override, a new label table or chart, or an ESEF ``fetch``)."""
    reports = ctx.store.pdf_reports(company.company_id)
    if not reports:
        return {"company_id": company.company_id, "reports": 0, "notes": [
            f"{company.company_id} has no PDF report: nothing to assemble (`valor pdf-import` stores one)"]}
    try:
        with ctx.store.atomic():
            result = reassemble(ctx, company.company_id, reports)
    except _InsuranceInside:
        with ctx.store.atomic():
            _take_out(ctx, company)
        raise
    return _with_kind(_answer(company.company_id, reports, result), result["kind"])


def _with_kind(answer: dict[str, Any], kind: dict | None) -> dict[str, Any]:
    """``answer`` with the kind of the company and, while it is a question, the note that puts it."""
    if not kind:
        return answer
    asked = [kind_candidate_sentence(kind["evidence"], kind["candidate"])] if kind["candidate"] else []
    return {**answer, "notes": [*answer["notes"], *asked], "kind": kind}


def _answer(company_id: str, reports: list[PdfReport], result: dict) -> dict[str, Any]:
    done = result["assembled"]
    return {"company_id": company_id, "reports": len(reports),
            "read": sum(f.value is not None for f in result["facts"]),
            "quarantined": len(done.quarantine),
            "unverified": sum(f.status == Status.UNVERIFIED for f in result["facts"]),
            "years": _statuses(done.summary, "years"), "interim": _statuses(done.summary, "interim"),
            "check3": done.summary["check3"], "upgraded": result["upgraded"],
            "downgraded": result["downgraded"],
            "label_not_mapped": done.summary["label_not_mapped"], "versions": result["versions"],
            "notes": result["notes"],
            **_how_to_map(company_id, reports, done.summary["unmapped_rows"],
                          {r.report_id for r in reports})}


def after_fetch(ctx, company_id: str, box: dict) -> None:
    """The end of an ESEF ``fetch``, inside its transaction: a company with PDF reports has its PDF figures
    assembled again against the ESEF figures just stored (check 3), and ``box["pdf"]`` says what changed. A
    stored PDF that cannot be read is said, not raised: ``detail.pdf`` is then not written, so the analysis
    asks for ``valor pdf-recheck``. A company the fetch leaves as a bank or an insurer has its PDF figures
    taken out; the reports and what was read of them stay stored."""
    reports = ctx.store.pdf_reports(company_id)
    if not reports:
        return
    company = ctx.store.company(company_id)
    if _financial(company):
        ctx.store.replace_facts(company_id, Source.PDF, [])
        ctx.store.replace_pdf_quarantine(company_id, [])
        refusal = _financial_refusal(company)
        box["pdf"] = {"reports": len(reports), "error": refusal.code, "why": str(refusal),
                      "next": "nothing to do: its figures come from its ESEF report"}
        return
    try:
        result = reassemble(ctx, company_id, reports)
    except _InsuranceInside as exc:
        _take_out(ctx, company)
        box["pdf"] = {"reports": len(reports), "error": exc.code, "why": str(exc),
                      "next": "if it is an insurer, nothing to do: its figures come from its ESEF report"}
        return
    except (pdf_text.TextError, PdfImportError) as exc:
        box["pdf"] = {"reports": len(reports), "error": exc.code, "why": str(exc),
                      "next": "fix the stored PDF and run `valor pdf-recheck`"}
        return
    answer = _answer(company_id, reports, result)
    box["pdf"] = {**answer, "changed": len(answer["upgraded"]) + len(answer["downgraded"])}


def gaps(store: Store, company: Company) -> dict[str, Any]:
    """The ``pdf`` key of ``valor gaps``: the quarantine, the unverified and single-report figures, the
    labels with no line, and how many figures each source gives."""
    quarantine = store.pdf_quarantine(company.company_id)
    facts = stored_facts(store, company.company_id)
    single: dict[tuple, dict] = {}
    for f in facts:
        if f.status == Status.PDF_SINGLE:
            entry = single.setdefault((f.fiscal_year, Flag.INTERIM in f.flags),
                                      {"fiscal_year": f.fiscal_year, "interim": Flag.INTERIM in f.flags,
                                       "lines": [], "why": set()})
            entry["lines"].append(f.line_item)
            entry["why"].add((f.detail or {}).get("check2") or "no_next_report")
    counts: dict[str, Counter] = {}
    for interim in (False, True):
        for f in store.facts(company.company_id, interim=interim):
            counts.setdefault(str(f.source), Counter())[str(f.status)] += 1
    return {
        "quarantine": [{"report_id": q["report_id"], "cid": q["cid"], "line_item": q["line_item"],
                        "check": q["check_failed"], "why": q["why"], "label": q["body"].get("label"),
                        "page": q["body"].get("page")} for q in quarantine],
        "unverified": [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "period_end": f.period_end,
                        "interim": Flag.INTERIM in f.flags, "reason": f.reason,
                        "why": (f.detail or {}).get("why")} for f in facts if f.status == Status.UNVERIFIED],
        "single_year": [{**e, "lines": sorted(e["lines"]), "why": sorted(e["why"])}
                        for _, e in sorted(single.items())],
        "label_not_mapped": [{"report_id": q["report_id"], "cid": q["cid"], "label": q["body"].get("label"),
                              "statement": q["body"].get("statement"), "why": q["why"]}
                             for q in quarantine if q["check_failed"] == "label_not_mapped"],
        "source_counts": {source: dict(sorted(c.items())) for source, c in sorted(counts.items())},
    }
