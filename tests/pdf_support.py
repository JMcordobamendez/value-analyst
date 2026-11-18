"""The PDF maker every test of Plan 6 uses: fabricated pages, a made-up company, and the trap PDFs.

Nothing here reads a real report. ``make_pdf`` draws right-aligned figures in two columns under a year
header, with reportlab; a page with ``text_layer=False`` is drawn as an image with pillow and carries no
text at all (a scan). ``acme_statements`` is a pure function of the year, so a test can compose the
reports of N and N+1 and have the comparative of N+1 equal the current column of N. ``trap_pdf`` remakes
the six seeded failures of decision 0003 so that check 0 can reject each one for the reason it seeds.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = A4
LEFT = 50.0
COLUMN_X = (430.0, 530.0)  # right edges of the current and the comparative column
NOTE = "Amounts in EUR million unless otherwise stated. The notes form part of these statements."
IMAGE_SCALE = 1240 / PAGE_W  # pixels per point for an image-only page


@dataclass(frozen=True)
class NumberFormat:
    """How a report prints a number: ``negative`` is ``parentheses`` or ``minus``."""

    decimal: str
    thousands: str
    negative: str = "parentheses"

    def render(self, value) -> str:
        amount = Decimal(value)
        sign = amount < 0
        whole, point, fraction = f"{abs(amount):f}".partition(".")
        groups = []
        while len(whole) > 3:
            groups.insert(0, whole[-3:])
            whole = whole[:-3]
        groups.insert(0, whole)
        text = self.thousands.join(groups) + (self.decimal + fraction if point else "")
        if not sign:
            return text
        return f"({text})" if self.negative == "parentheses" else f"-{text}"


EN = NumberFormat(".", ",", "parentheses")
SPACE = NumberFormat(".", " ", "parentheses")  # Nestle: "91 354"
NBSP = NumberFormat(".", " ", "parentheses")
ES = NumberFormat(",", ".", "minus")


@dataclass(frozen=True)
class Page:
    """One statement page. A row is ``(label, current, comparative)``; a cell is a number, text or None."""

    title: str
    rows: tuple = ()
    footer: str | None = None
    text_layer: bool = True
    years: tuple[int, int] | None = (2024, 2023)
    note: str | None = NOTE
    # when set, the page is an image of ``rows`` and its invisible text layer says ``layer_rows`` (a trap)
    layer_rows: tuple | None = None
    # a spread (two printed pages on one PDF page, as Diageo's): twice as wide, a number in each half
    footer_right: str | None = None


@dataclass(frozen=True)
class _Item:
    x: float
    y: float
    text: str
    size: float
    align: str  # "l", "r" or "c"
    bold: bool = False
    font: str | None = None  # a registered font name; Helvetica when None


def unicode_font() -> str:
    """The name of a TrueType font with the glyphs Helvetica has not (Inditex's U+2011 nil dash), which
    Helvetica would draw as another letter. DejaVu Sans ships with the package for the output PDF."""
    name = "DejaVuSans"
    if name not in pdfmetrics.getRegisteredFontNames():
        path = Path(__file__).resolve().parent.parent / "src" / "valor" / "data" / "fonts" / "DejaVuSans.ttf"
        pdfmetrics.registerFont(TTFont(name, str(path)))
    return name


def _cell(value, fmt: NumberFormat) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return fmt.render(value)


def _layout(page: Page, rows, fmt: NumberFormat) -> list[_Item]:
    items = [_Item(LEFT, 800, page.title, 12, "l", True)]
    if page.years is not None:
        for x, year in zip(COLUMN_X, page.years, strict=False):
            items.append(_Item(x, 770, str(year), 10, "r", True))
    if page.note:
        items.append(_Item(LEFT, 752, page.note, 8, "l"))
    y = 725.0
    for label, current, comparative in rows:
        items.append(_Item(LEFT, y, label, 10, "l"))
        for x, value in zip(COLUMN_X, (current, comparative), strict=True):
            text = _cell(value, fmt)
            if text:
                items.append(_Item(x, y, text, 10, "r"))
        y -= 16
    if page.footer_right is not None:
        # the page is a spread: each half has its own foot, 1270 pt wide in all
        items.append(_Item(PAGE_W / 2, 30, page.footer or "", 9, "c"))
        items.append(_Item(PAGE_W * 1.5, 30, page.footer_right, 9, "c"))
    elif page.footer:
        items.append(_Item(PAGE_W / 2, 30, page.footer, 9, "c"))
    return items


def _draw_text(c: canvas.Canvas, items: list[_Item], *, invisible: bool) -> None:
    for item in items:
        font = item.font or ("Helvetica-Bold" if item.bold else "Helvetica")
        width = stringWidth(item.text, font, item.size)
        x = {"l": item.x, "r": item.x - width, "c": item.x - width / 2}[item.align]
        text = c.beginText()
        if invisible:
            text.setTextRenderMode(3)
        text.setFont(font, item.size)
        text.setTextOrigin(x, item.y)
        text.textOut(item.text)
        c.drawText(text)


def _image(items: list[_Item]) -> bytes:
    img = Image.new("RGB", (round(PAGE_W * IMAGE_SCALE), round(PAGE_H * IMAGE_SCALE)), "white")
    draw = ImageDraw.Draw(img)
    for item in items:
        font = ImageFont.load_default(size=max(1, round(item.size * IMAGE_SCALE)))
        anchor = {"l": "ls", "r": "rs", "c": "ms"}[item.align]
        draw.text((item.x * IMAGE_SCALE, (PAGE_H - item.y) * IMAGE_SCALE), item.text, fill="black",
                  font=font, anchor=anchor)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def make_pdf(path, pages, fmt: NumberFormat = EN) -> Path:
    """Write the pages to ``path``; an image page (``text_layer=False``) has no text at all."""
    path = Path(path)
    c = canvas.Canvas(str(path), pagesize=A4)
    for page in pages:
        c.setPageSize((PAGE_W * (2 if page.footer_right is not None else 1), PAGE_H))
        shown = _layout(page, page.rows, fmt)
        if page.text_layer and page.layer_rows is None:
            _draw_text(c, shown, invisible=False)
        else:
            c.drawImage(_ImageSource(_image(shown)), 0, 0, width=PAGE_W, height=PAGE_H)
            if page.layer_rows is not None:
                _draw_text(c, _layout(page, page.layer_rows, fmt), invisible=True)
        c.showPage()
    c.save()
    return path


def landscape_pdf(path, pages, rotate: int = 0, *, marked: bool = True, logo: bool = False) -> Path:
    """Landscape pages (842 x 595 pt as read) from ``pages``, each a list of ``(x, y, text, size)`` drawn
    upright, ``y`` up from the bottom. ``rotate`` 90 or 270 stores the page as a portrait sheet with
    ``/Rotate`` set (a landscape table in a portrait report): the reader sees the same page either way.
    ``marked=False`` sets ``/Rotate 0``: the text then runs sideways on a portrait sheet. ``logo`` draws a
    small image before any text, as a logo or a background is."""
    path = Path(path)
    turned = rotate in (90, 270)
    # reportlab swaps the sheet itself when it is turned and marked
    c = canvas.Canvas(str(path), pagesize=(PAGE_W, PAGE_H) if turned and not marked else (PAGE_H, PAGE_W))
    for words in pages:
        if logo:
            c.drawImage(_ImageSource(_logo()), 20, 20, width=20, height=20)
        if rotate == 90:  # shown turned clockwise: a displayed point (x, y up) is stored at (PAGE_W - y, x)
            c.transform(0, 1, -1, 0, PAGE_W, 0)
        elif rotate == 270:  # shown turned anticlockwise: stored at (y, PAGE_H - x)
            c.transform(0, -1, 1, 0, 0, PAGE_H)
        c.setPageRotation(rotate if marked else 0)
        for x, y, word, size in words:
            c.setFont("Helvetica", size)
            c.drawString(x, y, word)
        c.showPage()
    c.save()
    return path


def _logo() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(out, "PNG")
    return out.getvalue()


def _ImageSource(png: bytes):
    from reportlab.lib.utils import ImageReader

    return ImageReader(io.BytesIO(png))


TITLE = "Consolidated Financial Statements of the Nestle Group"


def running_title_pages(first: int, count: int, *, title: str = TITLE, year: int = 2022,
                        extra=()) -> list[Page]:
    """Pages printed ``first`` on, with the number first on even pages and last on odd ones (Nestle's
    «70 Consolidated Financial Statements of the Nestle Group 2022»); ``extra`` rows go on every page."""
    pages = []
    for n in range(first, first + count):
        foot = f"{n} {title} {year}" if n % 2 == 0 else f"{title} {year} {n}"
        pages.append(Page("Notes to the statements", (("Revenue", 1, 2), *extra), footer=foot))
    return pages


def spread_pages(first: int, count: int, *, title: str = "Diageo Annual Report 2025") -> list[Page]:
    """Spreads (1270 pt wide) printing ``first``, ``first + 1`` on the first, and so on, as Diageo's."""
    return [Page("Notes to the statements", (("Revenue", 1, 2),), footer=f"{n} {title}",
                 footer_right=f"{n + 1} {title}") for n in range(first, first + 2 * count, 2)]


# ---------------------------------------------------------------------------------------------------
# A made-up company whose statements balance


@dataclass(frozen=True)
class Line:
    label: str
    current: Decimal
    comparative: Decimal
    table: str | None = None
    role: str | None = None  # "part" or "total"
    in_total: int = 1


def _acme_year(year: int) -> dict[str, Decimal]:
    """Every figure of Acme in one year, in EUR million. The identities hold for every year."""
    d = year - 2020
    revenue = 1000 + 50 * d
    cost = revenue * 6 // 10
    opex = revenue * 2 // 10
    ebit = revenue - cost - opex
    finance = 20
    pbt = ebit - finance
    tax = pbt * 25 // 100
    net = pbt - tax
    cash = 200 + 20 * d
    receivables = revenue * 2 // 10
    inventories = revenue * 1 // 10
    ppe = 700 + 30 * d
    assets = cash + receivables + inventories + ppe
    payables = revenue * 1 // 10
    borrowings = 300
    liabilities = payables + borrowings
    capital = 100
    retained = assets - liabilities - capital
    equity = capital + retained
    values = dict(revenue=revenue, cost=cost, opex=opex, ebit=ebit, finance=finance, pbt=pbt, tax=tax,
                  net=net, cash=cash, receivables=receivables, inventories=inventories, ppe=ppe,
                  assets=assets, payables=payables, borrowings=borrowings, liabilities=liabilities,
                  capital=capital, retained=retained, equity=equity, cfo=60, cfi=-30, cff=-10,
                  net_change=20, opening_cash=cash - 20)
    return {key: Decimal(value) for key, value in values.items()}


def acme_statements(year: int) -> dict[str, list[Line]]:
    """The income statement, balance sheet and cash flow of Acme for ``year`` and ``year - 1``."""
    cur, prev = _acme_year(year), _acme_year(year - 1)

    def line(label, key, *, sign=1, **extra):
        return Line(label, sign * cur[key], sign * prev[key], **extra)

    ebit = dict(table="ebit")
    return {
        "income": [
            line("Revenue", "revenue", role="part", **ebit),
            line("Cost of sales", "cost", sign=-1, role="part", **ebit),
            line("Operating expenses", "opex", sign=-1, role="part", **ebit),
            line("Operating profit", "ebit", role="total", **ebit),
            line("Finance costs", "finance", sign=-1),
            line("Profit before tax", "pbt"),
            line("Income tax", "tax", sign=-1),
            line("Net profit", "net"),
        ],
        "balance": [
            line("Cash and cash equivalents", "cash"),
            line("Trade receivables", "receivables"),
            line("Inventories", "inventories"),
            line("Property, plant and equipment", "ppe"),
            line("Total assets", "assets"),
            line("Trade payables", "payables"),
            line("Borrowings", "borrowings"),
            line("Total liabilities", "liabilities"),
            line("Share capital", "capital"),
            line("Retained earnings", "retained"),
            line("Total equity", "equity"),
            Line("Total equity and liabilities", cur["equity"] + cur["liabilities"],
                 prev["equity"] + prev["liabilities"]),
        ],
        "cash_flow": [
            line("Net cash from operating activities", "cfo"),
            line("Net cash from investing activities", "cfi"),
            line("Net cash from financing activities", "cff"),
            line("Net change in cash", "net_change"),
            line("Cash at beginning of the year", "opening_cash"),
            line("Cash at end of the year", "cash"),
        ],
    }


# The rows of Acme no check of check 1 covers: on no table, in no identity, with no tie or twin. Since the
# final review (finding 6) each goes to the quarantine as no_check, never into the store, even when a second
# report reads the same figure (check 2 does not cover a line).
ACME_UNCOVERED = {"Finance costs", "Profit before tax", "Income tax", "Net profit",
                  "Cash and cash equivalents", "Trade receivables", "Inventories",
                  "Property, plant and equipment", "Trade payables", "Borrowings", "Cash at end of the year"}

ACME_TITLES = {
    "income": "Consolidated income statement (EUR million)",
    "balance": "Consolidated balance sheet (EUR million)",
    "cash_flow": "Consolidated cash flow statement (EUR million)",
}
# the cover is PDF page 1; the statements follow and are printed 1, 2 and 3
ACME_PDF_PAGES = {"income": 2, "balance": 3, "cash_flow": 4}


def acme_pages(year: int, fmt: NumberFormat = EN) -> list[Page]:
    """A cover and the three statements of Acme, as pages for ``make_pdf``."""
    statements = acme_statements(year)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for name, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[name])
        pages.append(Page(ACME_TITLES[name], rows, footer=str(pdf_page - 1), years=(year, year - 1)))
    return pages


def acme_candidates(report_path, year: int, fmt: NumberFormat = EN, **overrides) -> dict:
    """The candidates file (``valor-pdf-candidates/1``) of Acme's report of ``year``.

    ``overrides`` replace fields of the ``report`` object (``kind``, ``months``, ``carve_out``...),
    except ``company`` (merged into the company) and ``candidates`` (replaces the whole list).
    """
    report_path = Path(report_path)
    sha = hashlib.sha256(report_path.read_bytes()).hexdigest() if report_path.exists() else "a" * 64
    negative = fmt.negative
    report = {
        "file": report_path.name, "sha256": sha, "url": None, "kind": "annual", "fiscal_year": year,
        "period_start": f"{year}-01-01", "period_end": f"{year}-12-31", "months": 12,
        "comparative": {"period_start": f"{year - 1}-01-01", "period_end": f"{year - 1}-12-31"},
        "language": "en", "decimal": fmt.decimal, "thousands": fmt.thousands, "negative": negative,
        "carve_out": False, "published": f"{year + 1}-03-01",
        "statements": {name: {"printed_page": page - 1, "pdf_page": page}
                       for name, page in ACME_PDF_PAGES.items()},
    }
    company = {"name": "Acme Holdings", "isin": "XS0000000000", "standard": "ifrs-full",
               "currency": "EUR", "country": "ES", "ticker": "ACME"}
    candidates = []
    for name, lines in acme_statements(year).items():
        for ln in lines:
            cells = (("current", ln.current, year), ("comparative", ln.comparative, year - 1))
            for column, value, cyear in cells:
                cand = {"id": f"c{len(candidates) + 1}", "statement": name, "label": ln.label,
                        "printed": fmt.render(value), "column": column, "year": cyear,
                        "page": ACME_PDF_PAGES[name], "scale": "millions", "currency": "EUR"}
                if ln.table:
                    cand.update(table=ln.table, role=ln.role, in_total=ln.in_total)
                candidates.append(cand)
    for key in list(overrides):
        if key == "company":
            company.update(overrides.pop(key))
        elif key == "candidates":
            candidates = overrides.pop(key)
    report.update(overrides)
    return {"format": "valor-pdf-candidates/1", "company": company, "report": report,
            "candidates": candidates}


# ---------------------------------------------------------------------------------------------------
# The six trap PDFs of decision 0003, made so that check 0 can reject each for the reason it seeds


@dataclass(frozen=True)
class Trap:
    """``header`` is the report object and ``candidates`` the list of the candidates file; the image
    shows ``candidates`` and the text layer differs from it exactly where ``kind`` says."""

    pdf: Path
    header: dict
    candidates: list
    expected_why: str | None
    kind: str = field(default="")


TRAP_KINDS = ("control", "digits", "sign", "columns", "missing_line", "scale")
TRAP_WHY = {"control": None, "digits": "value_not_in_row", "sign": "value_not_in_row",
            "columns": "value_in_other_column", "missing_line": "label_not_on_page",
            "scale": "value_not_in_row"}
TRAP_YEAR = 2024
# (label, current, comparative); what a person sees. Revenue + costs = net, in both years.
_TRAP_VISIBLE = {
    "sign": (("Revenue", 1234, 1100), ("Costs", -1444, -910), ("Net result", -210, 190)),
    "missing_line": (("Revenue", 1234, 1100), ("Costs", -1024, -910), ("Net profit", 210, 190),
                     ("Dividends", 55, 50)),
}
_TRAP_DEFAULT = (("Revenue", 1234, 1100), ("Costs", -1024, -910), ("Net profit", 210, 190))


def _trap_layer(kind: str, visible: tuple) -> tuple:
    rows = [list(row) for row in visible]
    if kind == "digits":
        rows[0][1] = 9999
    elif kind == "sign":
        rows[2][1] = 210
    elif kind == "columns":
        rows = [[label, comparative, current] for label, current, comparative in rows]
    elif kind == "missing_line":
        rows = rows[:-1]
    elif kind == "scale":
        rows = [[label, current * 1000, comparative * 1000] for label, current, comparative in rows]
    return tuple(tuple(row) for row in rows)


def trap_pdf(path, kind: str, fmt: NumberFormat = EN, *, footer: str | None = None) -> Trap:
    """``footer`` prints the page's number at its foot, in the image and the text layer alike: the header
    says the statement is printed page 1, and ``pdf-import`` refuses a page that does not print it."""
    if kind not in TRAP_KINDS:
        raise ValueError(f"unknown trap {kind!r}")
    visible = _TRAP_VISIBLE.get(kind, _TRAP_DEFAULT)
    layer = _trap_layer(kind, visible)
    page = Page("Consolidated income statement (EUR million)", visible, years=(TRAP_YEAR, TRAP_YEAR - 1),
                layer_rows=layer, footer=footer)
    pdf = make_pdf(path, [page], fmt)
    candidates = []
    for label, current, comparative in visible:
        table = {} if label == "Dividends" else {
            "table": "income", "role": "total" if label.startswith("Net") else "part"}
        cells = (("current", current, TRAP_YEAR), ("comparative", comparative, TRAP_YEAR - 1))
        for column, value, year in cells:
            candidates.append({"id": f"c{len(candidates) + 1}", "statement": "income", "label": label,
                               "printed": fmt.render(value), "column": column, "year": year, "page": 1,
                               "scale": "millions", "currency": "EUR", **table})
    header = acme_candidates(pdf, TRAP_YEAR, fmt)["report"]
    header["statements"] = {"income": {"printed_page": 1, "pdf_page": 1}}
    return Trap(pdf, header, candidates, TRAP_WHY[kind], kind)
