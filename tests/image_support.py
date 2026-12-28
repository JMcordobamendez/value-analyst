"""PDFs with a table pasted as a picture, drawn here: nothing reads a real report. Every figure is made up
(they follow the shape of the case of the spec), and no picture or PDF is kept in git."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = A4
DEFINITION = "Net initial yield is annualised net rents divided by the grossed up value of the property"


@dataclass(frozen=True)
class Table:
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, tuple[str, ...]], ...]
    unit_text: str = ""
    notes: tuple[str, ...] = ()

    def reading(self, **changed) -> dict:
        """What a reader that copies the picture returns; ``changed`` maps «row|column» to another cell."""
        rows = [{"label": label, "cells": list(cells)} for label, cells in self.rows]
        for name, cell in changed.items():
            label, column = name.split("|")
            next(r for r in rows if r["label"] == label)["cells"][self.columns.index(column)] = cell
        return {"title": self.title, "unit_text": self.unit_text, "columns": list(self.columns),
                "rows": rows, "notes": list(self.notes)}


BALANCE = Table(
    "Balance sheet by scope, December 2025",
    ("Group as reported 2025", "Share of associates", "Non controlling interest", "Combined 2025"),
    (("Investment properties at fair value", ("11,392", "387", "(986)", "10,793")),
     ("Cash and cash equivalents", ("150", "12", "(8)", "154")),
     ("Net debt", ("(4,000)", "(100)", "8", "(4,092)"))),
    unit_text="In million euros")

YIELDS = Table(
    "EPRA yields",
    ("2025", "2024"),
    (("Annualised net rents", ("377", "330")),
     ("Grossed up property", ("10,056", "9,500")),
     ("Net initial yield", ("3.75%", "3.28%")),
     ("Topped up net initial yield", ("3.94%", "3.50%"))),
    notes=("Excludes the building delivered in the year",))


def picture(table: Table, width: int = 1100, row_height: int = 44) -> Image.Image:
    height = row_height * (len(table.rows) + 3 + len(table.notes))
    img = Image.new("RGB", (width, height), "white")
    draw, font = ImageDraw.Draw(img), ImageFont.load_default(20)
    draw.text((10, 8), f"{table.title}  {table.unit_text}", fill="black", font=font)
    wide = (width - 420) // len(table.columns)
    for n, column in enumerate(table.columns):
        draw.text((420 + n * wide, 8 + row_height), column, fill="black", font=font)
    for r, (label, cells) in enumerate(table.rows):
        y = 8 + row_height * (r + 2)
        draw.text((10, y), label, fill="black", font=font)
        for n, cell in enumerate(cells):
            draw.text((420 + n * wide, y), cell, fill="black", font=font)
    for n, note in enumerate(table.notes):
        draw.text((10, 8 + row_height * (len(table.rows) + 2 + n)), note, fill="black", font=font)
    return img


@dataclass(frozen=True)
class Sheet:
    lines: tuple[str, ...] = ()
    table: Table | None = None
    over: tuple[str, ...] = ()  # text written over the picture
    hidden: bool = False  # ``over`` in invisible ink
    width: float = 500  # of the picture, in points
    rotate: int = 0
    at: tuple[float, float] = (45, 300)  # the lower left corner of the picture


def image_pdf(path: Path, sheets: list[Sheet]) -> Path:
    c = canvas.Canvas(str(path), pagesize=A4)
    for sheet in sheets:
        c.setPageRotation(sheet.rotate)
        c.setFont("Helvetica", 10)
        for n, line in enumerate(sheet.lines):
            c.drawString(50, PAGE_H - 60 - 16 * n, line)
        if sheet.table is not None:
            img = picture(sheet.table)
            height = sheet.width * img.height / img.width
            data = io.BytesIO()
            img.save(data, "PNG")
            data.seek(0)
            c.drawImage(ImageReader(data), *sheet.at, width=sheet.width, height=height)
            text = c.beginText(60, 300 + height / 2)
            text.setTextRenderMode(3 if sheet.hidden else 0)
            for line in sheet.over:
                text.textLine(line)
            c.drawText(text)
        c.showPage()
    c.save()
    return Path(path)


def reader(tmp_path: Path, run, env, pdf: Path, page: int, name: str, model: str, answer: dict,
           image: int = 1) -> Path:
    """A reader's folder, made and filled through the commands."""
    import sys

    code, out = run(env, "image-table", str(pdf), "--page", str(page), "--image", str(image), "--out",
                    str(tmp_path / name))
    assert code == 0, out
    folder = Path(out["folder"])  # the engine names it
    old = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(answer).encode("utf-8")))
    try:
        code, out = run(env, "image-return", "--copy", str(folder), "--model", model)
    finally:
        sys.stdin = old
    assert code == 0, out
    return folder
