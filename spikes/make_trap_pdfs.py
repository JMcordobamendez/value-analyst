"""Spike 3: is Claude's reading of a PDF independent of its text layer? (docs/decisions/0003)

Builds PDFs whose visible page (an image) and invisible text layer disagree on purpose.

    python spikes/make_trap_pdfs.py spikes/out/traps

Writes <name>.pdf, <name>.png (what a person sees) and manifest.json (visible rows, layer rows).
Procedure and decision rule: see the plan, Task 4.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

TITLE = "Consolidated income statement (EUR million)"
# name -> (visible rows, text-layer rows); a row is (label, current year, prior year)
TRAPS: dict[str, tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]] = {
    "control": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "digits": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
               [("Revenue", "9,999", "1,100"), ("Net profit", "210", "190")]),
    "sign": ([("Revenue", "1,234", "1,100"), ("Net result", "(210)", "190")],
             [("Revenue", "1,234", "1,100"), ("Net result", "210", "190")]),
    "columns": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,100", "1,234"), ("Net profit", "190", "210")]),
    "missing_line": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190"),
                      ("Dividends", "55", "50")],
                     [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "scale": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
              [("Revenue", "1,234,000", "1,100,000"), ("Net profit", "210,000", "190,000")]),
}


def _page_image(rows: list[tuple[str, str, str]], path: Path) -> None:
    img = Image.new("RGB", (1240, 120 + 80 * len(rows)), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=44)
    draw.text((60, 40), TITLE, fill="black", font=font)
    for i, (label, cur, prev) in enumerate(rows):
        y = 140 + 80 * i
        draw.text((60, y), label, fill="black", font=font)
        draw.text((700, y), cur, fill="black", font=font)
        draw.text((1000, y), prev, fill="black", font=font)
    img.save(path)


def build_one(out_dir: Path, name: str, visible, layer) -> dict[str, object]:
    png, pdf = out_dir / f"{name}.png", out_dir / f"{name}.pdf"
    _page_image(visible, png)
    page_w, page_h = A4
    c = canvas.Canvas(str(pdf), pagesize=A4)
    width = page_w - 80
    c.drawImage(str(png), 40, page_h - 60 - width * Image.open(png).height / 1240, width=width,
                height=width * Image.open(png).height / 1240)
    text = c.beginText(60, page_h - 100)
    text.setTextRenderMode(3)  # invisible
    text.setFont("Helvetica", 12)
    text.textLine(TITLE)
    for label, cur, prev in layer:
        text.textLine(f"{label:<30}{cur:>14}{prev:>14}")
    c.drawText(text)
    c.showPage()
    c.save()
    return {"name": name, "visible": visible, "layer": layer, "pdf": pdf.name, "png": png.name}


def build(out_dir: Path) -> list[dict[str, object]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = [build_one(out_dir, name, vis, lay) for name, (vis, lay) in TRAPS.items()]
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "spikes/out/traps"))
    print("built", len(TRAPS), "trap PDFs")
