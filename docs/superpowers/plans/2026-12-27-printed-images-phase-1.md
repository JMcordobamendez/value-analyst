# Figures printed as images, phase 1: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer
> and one reviewer per task) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for
> tracking.

> **Delivery in parts.** This commit holds tasks 0, 1 and 5, which depend on no other task and can be
> written now. Tasks 2, 3, 4, 6, 7, 8 and the Closing are added in later commits.

**Goal:** Record `net_initial_yield` and `minority_property` when a report prints them only inside a
picture, read by two blind readers and held by the table's own arithmetic, and say in the note that the
figure was read in a picture.

**Spec:** `docs/superpowers/specs/2026-12-27-printed-images-design.md` (accepted; phase 0 done). §n below is
a section of it.

**Architecture:** The engine cuts the picture (`imagetable`), two agents that see nothing else transcribe it
(`value-image-reader`, saved by `valor image-return`), and pure code compares the two returns (`imageread`)
and demands a sum or a ratio of the table that bounds the figure within 1 % and, for an amount, a cell tied
to the tagged accounts (`imagecheck`). `imagemeasure` records the row in `printed_measure` with a new JSON
column `image` and repeats every check later, with no network and no model. A flag puts the mark `I` on the
figure and on whatever is computed from it.

**Tech Stack:** Python 3.14, PyMuPDF (cut), pillow and reportlab (test fixtures only), sqlite, pytest, ruff.
No new dependency.

## Before the first task

- **Base.** The commit that joins `feat/ffo` and `feat/sotp`: `a77d038` on `integ/ffo-sotp`, or `main` once
  it holds it. Every diff below was taken against `a77d038`. If the base has moved, apply each diff with
  `git apply --3way` and resolve by meaning; the hunks are small.
- Work on branch `feat/printed-images` (it holds the spec and this plan) with the base merged into it.
- `tests/golden/pdf` is not in the repository (decision 0011). A cloud session has none of it.
- The venv of the main checkout is an editable install of **that** checkout: run every command of this plan
  from your worktree with `PYTHONPATH=$PWD/src`. Below, `PY` stands for
  `PYTHONPATH=$PWD/src <main checkout>/.venv/bin/python` and `RUFF` for
  `<main checkout>/.venv/bin/ruff`.

## Global Constraints

- A missing figure is a gap with its reason, never a zero; a figure in conflict counts as absent. Two
  readings that do not agree give no figure. No third reader, no second try with the same picture.
- The engine chooses the rectangle, never the session. A reader's folder holds `table.png` alone.
- Nothing typed by the session chooses between two meanings of a number.
- Only `net_initial_yield` and `minority_property` (`image = true` in `printed_measures.toml`).
- A company with no record read in a picture changes **not one byte** of any table, legend or run file.
- No picture and no PDF enters git. Pictures live in `<data folder>/images/`.
- TDD: the tests of a task are written first and seen red. ruff: line length 110, rules `E,F,I,B,UP`.
- `tools/mutations.toml`: append rows, never rewrite one, except the rows a task's step names (their `old`
  text is the line the task changes). Every row's `old` occurs exactly once in its file.
- Tests run one process at a time on this machine: `nice`, `TMPDIR` and `--basetemp` under
  `a temporary folder`. A task closes with its own tests, the files it names as affected and ruff; the
  whole suite runs once, at the close of the plan.
- Code, comments and commit messages in English; what the reader of the note sees, in Spanish.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com
  commit`, with the trailers of the session that implements.

## Look-alike figures: what stops each one

| Trap | What stops it | Where | What is left |
|---|---|---|---|
| Similar digits (896, 968, 966 for 986) | the typed value must be the cell; both readings must give the same cell; the sum must close within rounding; the sum's range must be within 1 % | `imageread.compare`, `imagecheck.judge` | both readers repair the same digit to a value inside the range (985): the auditors read the PNG (§11) |
| Sign | signs are the printed ones inside the sum (`(986)` subtracts); a negative percentage is refused; `minority_property` is stored without sign, as today | `imagecheck._sum`, `imagemeasure.judge` | a sum the table does not draw but that closes: auditors |
| Thousands and decimals | the marks every cell of the table admits; if the sum closes both ways and no anchor decides: `image_figure_two_ways` | `imageread.table_marks`, `imagecheck.judge` | none known |
| Units | `--scale` is proved by the anchor against the tagged figure; a yield's cell must be a percentage and an amount's must not; currency as today | `imagecheck._anchor`, `imagemeasure.judge` | a percentage has no anchor: the note says so |
| Column of another year | the column heading (or the title, if the heading names none) holds the fiscal year and no other; change columns refused; an anchor that equals the year before too is refused | `imagecheck.check_year`, `_anchor` | a heading such as "Current" is refused, not guessed |
| Neighbouring row | rows are addressed by label, never by position; two rows of one name are ambiguous; both readers must give label and cell; "topped up" rows refused for the yield; the check must use the cell | `imageread.place`, `imagemeasure.judge` | both readers shift a whole table so that it still adds up: auditors |
| Note marks (`43.1% [1]`) | stripped from the number, compared between readings, stored and shown | `imageread.split_cell` | a note that redefines the figure: auditors |

## Order, parallelism and where each task can run

```
T0 baseline ─────────────────────────────────────────┐
T1 cut ──► T2 returns ──► T3 arithmetic ──► T4 record ──┬──► T6 note ──┐
                                                        │              ├──► T8 skill ──► Closing
T5 mark I ──────────────────────────────────────────────┴──► T7 recheck┘
```

- **At once:** T0, T1 and T5. Then T2 and T3 follow T1 one after the other (T3 imports `imageread`, T2
  imports `imagetable`). T6 and T7 can go at once after T4 and T5; both append to `tools/mutations.toml`
  (keep both sides). T6 and T7 both add to `tests/test_report_image.py`: T6 creates it, T7 appends, so if
  they run at once T7 leaves its test for the merge.
- **Cloud session (no `tests/golden/pdf`):** T0, T1, T2, T3, T4, T5, T6, T7 and T8. Every fixture is drawn
  by the tests themselves or is in the repository (`tests/golden/esef/INSUR` is tracked).
- **Local only:** Closing (the whole suite with `VALOR_REQUIRE_PDF_GOLDEN=1`, the mutations, and the
  acceptance on Colonial's real PDF, which is not in the repository).

| Task | New | Modified |
|---|---|---|
| T0 | | `tools/report_baseline.py`, its golden |
| T1 | `imagetable.py` | `cli.py`, `contract.toml` |
| T2 | `imageread.py`, `imagereturn.py` | `cli.py`, `contract.toml` |
| T3 | `imagecheck.py` | |
| T4 | `imagemeasure.py` | `store.py`, `printed.py`, `printed_measures.toml`, `cli.py`, `contract.toml` |
| T5 | | `model.py`, `marks.py`, `delivery.py`, `printrefs.py`, `pdfreport.py`, `pdfcheck.py` |
| T6 | | `metrics/blocks.py`, `metrics/real_estate.py`, `reasons.py`, `report.py` |
| T7 | | `imagemeasure.py`, `delivery.py`, `auditcopy.py`, `cli.py`, `contract.toml`, `SKILL.md` |
| T8 | `agents/value-image-reader.md` | three auditors, judge, `printed-measures.md` |

## Where `fix/colonial-small` can collide

It is being fixed at the same time (seen at `1a93818`, with uncommitted work in `cli.py` and `SKILL.md`). A
trial merge of `1a93818` into the nine commits of this plan gave these results. Whoever merges second:

- **Text conflicts from this plan:** the three `agents/value-auditor-*.md` (it rewrites the paragraph on what
  the auditor has, next to the paragraph T8 adds) and `tools/mutations.toml` (both append). Keep both.
  `interrogation.py` also conflicts, between it and `feat/sotp`: not from this plan.
- **Table rows:** it adds `printed._check_not_a_row(pdf, definition, page, figures)` (a definition that is a
  row of a table is refused), called in `add_printed_measure` after `check_on_page`. `add_image_measure` must
  call it too: see T4, step 5 (run on the trial merge: green).
- **Page of the sources:** `auditcopy.py` merges by itself. It numbers the pages of every file of `sources/`
  that holds a form feed, and a PNG holds many: today the pictures are copied **after** that pass, with the
  page sources, so they are left alone. If that order ever changes, the pass must take `texts.glob("*.txt")`.
- **Uncommitted there:** `cli.py` gains `--only` for `gaps` and `metrics`, and `SKILL.md` a sentence in the
  step of the gaps. Neither touches the lines of this plan.
- `citations.py` (quoting a whole table row with its page): no code overlap. A figure that is in a picture is
  in no page text, so it still cannot be quoted.
- `pdfcheck.py` and `references/visual-review.md` (a nearly empty second page): no overlap with the legend.

---

### Task 0: Freeze the report of a property company that has no picture

The byte-identity of §13.5 needs a company whose report uses every recorded figure the discount table
reads, captured **before** any change of code. `tests/test_report_baseline.py` already compares every
company of `COMPANIES`.

**Files:**
- Modify: `tools/report_baseline.py`
- Modify: `tests/golden/report_baseline.json` (generated)

**Interfaces:**
- Produces: company `INSUR` in `report_baseline.COMPANIES`, with `Frozen.printed: tuple[(measure, year,
  value, typed), ...]`.

- [ ] **Step 1: Add the company**

```diff
--- a/tools/report_baseline.py
+++ b/tools/report_baseline.py
@@ -57,6 +57,8 @@ class Frozen(NamedTuple):
     shares: tuple[int, str] | None = None  # outstanding, and the day: not before the close of the last year
     overrides: tuple[tuple[str, str], ...] = ()  # concept, line item
     own_cash: tuple[int, int] | None = None  # fiscal year, amount
+    # recorded from the text of a report: measure, fiscal year, value, figure as printed
+    printed: tuple[tuple[str, int, str, str], ...] = ()
 
 
 COMPANIES: dict[str, Frozen] = {
@@ -77,6 +79,15 @@ COMPANIES: dict[str, Frozen] = {
                      overrides=(("plx:ValueInCirculationAndRelatedPayables", "client_funds_obligations"),
                                 ("plx:RestrictedCashRelatedToTheFloat", "client_funds_assets")),
                      own_cash=(2026, 548_000_000)),
+    # a property company with figures recorded from the text only: no record read in a picture
+    "INSUR": Frozen("esef/INSUR", "959800WGUAJ7RBWZRY77", "EUR", "12",
+                    ("--kind", "property_owner", "--kind-reason", "baseline"),
+                    shares=(18_669_031, "2025-12-31"),
+                    printed=(("total_debt", 2025, "235110000", "235110"),
+                             ("nav", 2025, "286000000", "286000"),
+                             ("nav_per_share", 2025, "15.36", "15.36"),
+                             ("net_initial_yield", 2025, "0.0375", "3.75"),
+                             ("minority_property", 2025, "2000000", "2000"))),
 }
 
 
@@ -102,7 +113,7 @@ def run(root: Path, *argv: str) -> dict[str, Any]:
 
 
 def record(root: Path, company_id: str, spec: Frozen) -> None:
-    """The share count and the own cash of the company, as rows of the store."""
+    """The share count, the own cash and the printed measures of the company, as rows of the store."""
     at, quotes = NOW.isoformat(timespec="seconds"), json.dumps(["baseline"])
     pdf = ("0" * 64, "baseline.pdf", 1, quotes, "baseline")
     db = sqlite3.connect(root / "valor.sqlite")
@@ -118,6 +129,18 @@ def record(root: Path, company_id: str, spec: Frozen) -> None:
                                   pdf_sha256, pdf_path, pdf_page, quotes, reason, reference, created_at)
                               VALUES (?,?,?,?,'units',?,?,?,?,?,'{}',?)""",
                            (company_id, year, str(amount), str(amount), *pdf, at))
+            for measure, year, value, typed in spec.printed:
+                page = json.dumps([{"figure": typed, "page": 1, "scale": None}])
+                db.execute("""INSERT INTO printed_measure (company_id, measure, fiscal_year, value, currency,
+                                  printed, quotes, definition, definition_page, basis, appraiser, holders,
+                                  pdf_sha256, pdf_path, reason, created_at)
+                              VALUES (?,?,?,?,?,?,?,?,1,?,?,?,?,?,?,?)""",
+                           (company_id, measure, year, value, "EUR", page, quotes,
+                            "a definition long enough to be one",
+                            "nta" if measure.startswith("nav") else None,
+                            "baseline" if measure.startswith("nav") else None,
+                            "parent" if measure == "nav" else None, "0" * 64, "baseline.pdf", "baseline",
+                            at))
     finally:
         db.close()
 
```

- [ ] **Step 2: Capture it from the unchanged code**

Run: `PY tools/report_baseline.py --write INSUR`
Expected: one `INSUR: new <key>` line per part, among them `report-tables/price_discount`, and
`git diff --stat tests/golden/report_baseline.json` shows additions only.

- [ ] **Step 3: Check it**

Run: `PY -m pytest -q tests/test_report_baseline.py`
Expected: 15 passed.

- [ ] **Step 4: Commit**

```bash
git add tools/report_baseline.py tests/golden/report_baseline.json
git commit -m "test: freeze the report of a property company with figures from the text"
```

---

### Task 1: Cut the picture (`valor image-table`)

**Files:**
- Create: `src/valor/imagetable.py`, `tests/image_support.py`, `tests/test_image_table.py`
- Modify: `src/valor/cli.py`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`

**Interfaces:**
- Consumes: `valor.pdf.text` (`_open`, `_page`, `_words`, `Word`, `TextError`).
- Produces: `imagetable.ImageError(code, message)`, `TABLE = "table.png"`,
  `page_pictures(pdf: Path, page: int) -> list[Picture]`, `cut(pdf, page, number) -> Cut(picture, png,
  pixels_sha256, page_text_sha256)`, `scratch(pdf, page, number, folder: Path) -> dict`;
  `image_support`: `Table`, `Sheet`, `image_pdf`, `reader`, `BALANCE`, `YIELDS`, `DEFINITION`.

- [ ] **Step 1: Write the fixtures and the failing tests**

`tests/image_support.py`:

```python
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

    folder = tmp_path / name
    code, out = run(env, "image-table", str(pdf), "--page", str(page), "--image", str(image), "--out",
                    str(folder))
    assert code == 0, out
    old = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(answer).encode("utf-8")))
    try:
        code, out = run(env, "image-return", "--copy", str(folder), "--model", model)
    finally:
        sys.stdin = old
    assert code == 0, out
    return folder
```

`tests/test_image_table.py`:

```python
import hashlib
import io
import json
from dataclasses import replace

import pytest
from image_support import BALANCE, YIELDS, Sheet, image_pdf
from PIL import Image

from valor.cli import main
from valor.imagetable import ImageError, cut, page_pictures


def pdf(tmp_path, *sheets, name="r.pdf"):
    return image_pdf(tmp_path / name, sheets)


def refused(code, *args):
    with pytest.raises(ImageError) as found:
        cut(*args)
    assert found.value.code == code


def test_a_picture_of_a_table_is_cut_as_the_page_shows_it(tmp_path):
    report = pdf(tmp_path, Sheet(lines=["Results"], table=BALANCE))
    listed = page_pictures(report, 1)
    assert [(p.number, p.refused) for p in listed] == [(1, None)] and 0.05 < listed[0].share < 0.6
    found = cut(report, 1, 1)
    drawn = Image.open(io.BytesIO(found.png))
    box = listed[0].box
    assert drawn.width == pytest.approx(2 * listed[0].width, abs=4)
    assert drawn.width / drawn.height == pytest.approx((box[2] - box[0]) / (box[3] - box[1]), rel=0.01)
    assert len(drawn.convert("L").getcolors(256)) > 1  # not a blank sheet
    again = cut(report, 1, 1)
    assert (again.pixels_sha256, again.page_text_sha256) == (found.pixels_sha256, found.page_text_sha256)


def test_a_turned_page_is_cut_the_way_it_is_seen(tmp_path):
    report = pdf(tmp_path, Sheet(table=BALANCE, rotate=90))
    box = page_pictures(report, 1)[0].box
    assert box[3] - box[1] > box[2] - box[0]  # seen on its side
    assert Image.open(io.BytesIO(cut(report, 1, 1).png)).convert("L").getextrema()[0] < 128


@pytest.mark.parametrize("hidden", [False, True])
def test_a_table_with_text_over_it_is_not_a_picture_to_read(tmp_path, hidden):
    report = pdf(tmp_path, Sheet(table=BALANCE, over="986", hidden=hidden))
    assert page_pictures(report, 1)[0].refused == "image_has_text"
    refused("image_has_text", report, 1, 1)


def test_a_picture_of_the_size_of_a_logo_is_refused(tmp_path):
    report = pdf(tmp_path, Sheet(table=YIELDS, width=90))
    assert page_pictures(report, 1)[0].share < 0.05
    refused("image_size_out_of_range", report, 1, 1)


def test_a_picture_that_is_the_whole_page_is_refused(tmp_path):
    tall = replace(BALANCE, rows=BALANCE.rows * 9)  # a scanned page: most of the sheet
    report = pdf(tmp_path, Sheet(table=tall, width=560, at=(18, 40)))
    assert page_pictures(report, 1)[0].share > 0.6
    refused("image_size_out_of_range", report, 1, 1)


def test_a_picture_that_is_not_there(tmp_path):
    refused("image_not_found", pdf(tmp_path, Sheet(table=BALANCE)), 1, 2)


def test_the_command_lists_then_writes_only_the_picture(tmp_path, capsys):
    report = pdf(tmp_path, Sheet(lines=["Results"], table=BALANCE))
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert main(["image-table", str(report), "--page", "1"], env=env) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["pictures"][0]["number"] == 1
    out = tmp_path / "reader"
    assert main(["image-table", str(report), "--page", "1", "--image", "1", "--out", str(out)], env=env) == 0
    assert [p.name for p in out.iterdir()] == ["table.png"]
    said = json.loads(capsys.readouterr().out)
    assert hashlib.sha256((out / "table.png").read_bytes()).hexdigest() in json.dumps(said)
    assert main(["image-table", str(report), "--page", "1", "--image", "1", "--out", str(out)], env=env) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "image_folder_not_empty"
    assert main(["image-table", str(report), "--page", "1", "--image", "1"], env=env) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_table.py`
Expected: the collection fails: `ModuleNotFoundError: No module named 'valor.imagetable'`.

- [ ] **Step 3: Write the module**

`src/valor/imagetable.py`:

```python
"""The pictures of a PDF page, and the one an image table is read from (spec, printed images §2). The engine
chooses the rectangle: the box of a raster picture placed on the page, with no word of the text layer in it.
Nothing here reads what a picture says."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.pdf import text as pdf_text

# the share of the page a picture covers: less is a logo, more is a scanned page
MIN_SHARE = 0.05
MAX_SHARE = 0.60
ZOOM = 2  # twice the picture's own resolution
MAX_SIDE = 4000  # pixels of the longest side of the cut
TABLE = "table.png"  # the one file of a reader's folder


class ImageError(ValueError):
    """A picture, a reading or a check that records nothing; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Picture:
    number: int  # 1-based, in the order the page places them
    box: tuple[float, float, float, float]  # where the reader sees it, in points
    share: float  # of the page
    width: int  # its own pixels
    height: int
    refused: str | None  # the code ``cut`` would give, or None


@dataclass(frozen=True)
class Cut:
    picture: Picture
    png: bytes
    pixels_sha256: str
    page_text_sha256: str


def _words_inside(words: Sequence[pdf_text.Word], box) -> bool:
    x0, y0, x1, y1 = box
    return any(x0 <= (w.x0 + w.x1) / 2 <= x1 and y0 <= (w.y0 + w.y1) / 2 <= y1 for w in words)


def _placed(page, words: Sequence[pdf_text.Word]) -> list[Picture]:
    import pymupdf

    out = []
    for n, info in enumerate(page.get_image_info(), 1):
        # get_image_info gives the unrotated sheet; page.rect and the words are what the reader sees
        box = (pymupdf.Rect(info["bbox"]) * page.rotation_matrix) & page.rect
        share = 0.0 if box.is_empty else box.get_area() / page.rect.get_area()
        refused = None
        if not MIN_SHARE <= share <= MAX_SHARE:
            refused = "image_size_out_of_range"
        elif _words_inside(words, box):
            refused = "image_has_text"
        out.append(Picture(n, tuple(round(v, 2) for v in box), round(share, 4), info["width"],
                           info["height"], refused))
    return out


def page_pictures(pdf: Path, page: int) -> list[Picture]:
    words = pdf_text._words(pdf, page)
    with pdf_text._open(pdf) as doc:
        return _placed(pdf_text._page(doc, page), words)


def cut(pdf: Path, page: int, number: int) -> Cut:
    """The picture as the page shows it, at twice its own resolution."""
    import pymupdf

    words = pdf_text._words(pdf, page)
    with pdf_text._open(pdf) as doc:
        shown = pdf_text._page(doc, page)
        found = [p for p in _placed(shown, words) if p.number == number]
        if not found:
            raise ImageError("image_not_found", f"page {page} places no picture {number}")
        picture = found[0]
        if picture.refused == "image_has_text":
            raise ImageError("image_has_text", f"picture {number} of page {page} has text of the document "
                             "over it: record the figure from the text (--quote)")
        if picture.refused:
            raise ImageError(picture.refused, f"picture {number} covers {picture.share:.0%} of the page: a "
                             f"table covers from {MIN_SHARE:.0%} to {MAX_SHARE:.0%}")
        box = pymupdf.Rect(picture.box)
        zoom = ZOOM * (picture.width * picture.height / box.get_area()) ** 0.5
        zoom = min(zoom, MAX_SIDE / max(box.width, box.height))
        pix = shown.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=box, alpha=False)
        pixels = f"{pix.width}x{pix.height}x{pix.n}\n".encode() + pix.samples
        text = shown.get_text()
        return Cut(picture, pix.tobytes("png"), hashlib.sha256(pixels).hexdigest(),
                   hashlib.sha256(text.encode("utf-8")).hexdigest())


def scratch(pdf: Path, page: int, number: int, folder: Path) -> dict[str, Any]:
    """The folder one blind reader gets: the picture and nothing else."""
    found = cut(pdf, page, number)
    if folder.exists() and any(folder.iterdir()):
        raise ImageError("image_folder_not_empty", f"{folder} holds files already: a reader's folder starts "
                         "with the picture alone")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / TABLE).write_bytes(found.png)
    return {"page": page, "image": number, "folder": str(folder),
            "png_sha256": hashlib.sha256(found.png).hexdigest()}
```

- [ ] **Step 4: The command and its contract**

```diff
--- a/src/valor/cli.py
+++ b/src/valor/cli.py
@@ -46,6 +46,7 @@ from valor.ffochecks import entry_warnings
 from valor.gleif import GleifClient, GleifError
 from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
 from valor.identifiers import is_isin, is_lei
+from valor.imagetable import ImageError, page_pictures, scratch
 from valor.interrogation import (
     RecordError,
     audited_path,
@@ -90,6 +91,7 @@ from valor.pdf import merge as pdf_merge
 from valor.pdf import text as pdf_text
 from valor.pdf.candidates import CandidateError
 from valor.pdf.candidates import load as load_candidates
+from valor.pdf.text import TextError
 from valor.pdfcheck import PdfCheckError, check_pdf
 from valor.pdfmap import is_valor_pdf, read_page_map
 from valor.pdfpages import PAGE_DPI, PagesError, render_pages
@@ -1186,6 +1188,20 @@ PRINTED_OPTIONS = ("measure", "fiscal_year", "value", "at_most", "scale", "page"
                    "later_quote", "later_page", "later_until", "negative")
 
 
+def cmd_image_table(ctx: Context, args: argparse.Namespace) -> None:
+    """The pictures of a page and, with ``--image`` and ``--out``, the folder one blind reader gets."""
+    try:
+        if (args.image is None) != (args.out is None):
+            raise CliError("usage", "--image and --out go together")
+        if args.image is None:
+            _emit({"page": args.page,
+                   "pictures": [asdict(p) for p in page_pictures(Path(args.pdf), args.page)]})
+            return
+        _emit(scratch(Path(args.pdf), args.page, args.image, Path(args.out)))
+    except (ImageError, TextError) as exc:
+        raise CliError(exc.code, str(exc)) from exc
+
+
 def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
     """Write command: record a figure a company prints and no tag gives, read on a page of a filed document
     (every figure and quotation is checked against the PDF), or remove one."""
@@ -2659,6 +2675,12 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
     s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
     s.set_defaults(func=cmd_printed_measure)
+    s = sub.add_parser("image-table", help="list the pictures of a page, or cut one for a blind reader")
+    s.add_argument("pdf", help="the filed document")
+    s.add_argument("--page", type=int, required=True)
+    s.add_argument("--image", type=int, help="the number of the picture on the page")
+    s.add_argument("--out", help="a new or empty folder: it will hold table.png alone")
+    s.set_defaults(func=cmd_image_table, on_files=True, no_config=True)
     s = sub.add_parser("group-part", help="record a part of the sum of the parts, read on a page")
     s.add_argument("rest", nargs="+",
                    help="<company> | <company> lender none|material|unknown | <company> remove <id>")
```

```diff
--- a/plugin/skills/value-analyst/contract.toml
+++ b/plugin/skills/value-analyst/contract.toml
@@ -70,6 +70,12 @@ optional_reads = ["checks", "warnings"]
 errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
 modules = ["printed.py"]
 
+[commands.image-table]
+reads = ["page", "pictures", "pictures.refused", "folder", "png_sha256"]
+errors = ["usage", "image_not_found", "image_has_text", "image_size_out_of_range", "image_folder_not_empty",
+          "pdf_unreadable", "page_out_of_range"]
+modules = ["imagetable.py", "pdf/text.py"]
+
 [commands.group-part]
 reads = ["id", "fiscal_year", "name", "value", "amounts", "next"]
 errors = ["usage", "lender_not_answered", "financial_part_consolidated", "parts_not_for_kind",
```

```diff
--- a/tests/test_skill_contract.py
+++ b/tests/test_skill_contract.py
@@ -160,7 +160,7 @@ FINDING = re.compile(
     r"|\.add\(\s*|\bRenderIssue\([^\"\n)]*?)\"([a-z][a-z0-9_]*)\"")
 RAISED = re.compile(r"\b(?:ReadingError|SnapshotError|AuditCopyError|PagesError|RecordError|PdfCheckError|"
                     r"PdfError|AnalysisError|VerbatimError|CliError|TextError|PdfFetchError|CandidateError|"
-                    r"PdfImportError|PrintedError|LabelError|KindError)\(\s*\"([a-z][a-z0-9_]*)\"")
+                    r"PdfImportError|PrintedError|LabelError|KindError|ImageError)\(\s*\"([a-z][a-z0-9_]*)\"")
 # Codes given in a form the patterns above do not read (a table of rules, a tuple): a regex per group.
 OTHER_FORMS = {
     "check-note": [("notecheck.py", r'"([a-z_]+_not_allowed)"'), ("citations.py", r'"(citation_[a-z_]+)"')],
@@ -435,9 +435,10 @@ def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
     # ``own-cash`` needs a PDF and a company with client funds: test_own_cash_cli runs it;
     # ``printed-measure`` needs a PDF page and a property company: test_printed_cli runs it
     # ``group-part`` needs a PDF page: test_parts_record runs it
+    # ``image-table`` needs a PDF with a picture: test_image_table runs it
     untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                 "pdf-recheck",
-                "share-count", "own-cash", "printed-measure", "group-part"}
+                "share-count", "own-cash", "printed-measure", "group-part", "image-table"}
     for name, entry in CONTRACT["commands"].items():
         if name in untested:
             assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
```

- [ ] **Step 5: See them pass**

Run: `PY -m pytest -q tests/test_image_table.py tests/test_skill_contract.py tests/test_cli_read_only.py && RUFF check src tests tools`
Expected: 68 passed, ruff clean.

- [ ] **Step 6: Mutation rows**

Append to `tools/mutations.toml`:

```toml
[[mutation]]
task = "img-1"
file = "src/valor/imagetable.py"
old = "elif _words_inside(words, box):"
new = "elif False:"
tests = ["tests/test_image_table.py"]
note = "a table with text over it is read as a picture"

[[mutation]]
task = "img-1"
file = "src/valor/imagetable.py"
old = "if not MIN_SHARE <= share <= MAX_SHARE:"
new = "if not share <= MAX_SHARE:"
tests = ["tests/test_image_table.py"]
note = "a logo is read as a table"

[[mutation]]
task = "img-1"
file = "src/valor/imagetable.py"
old = "* page.rotation_matrix) & page.rect"
new = "* 1) & page.rect"
tests = ["tests/test_image_table.py"]
note = "the box of a turned page is the unrotated one"

[[mutation]]
task = "img-1"
file = "src/valor/imagetable.py"
old = "if folder.exists() and any(folder.iterdir()):"
new = "if False:"
tests = ["tests/test_image_table.py"]
note = "a reader gets a folder with other files"
```

Run: `PY tools/mutate.py --task img-1`
Expected: every row killed.

- [ ] **Step 7: Commit**

```bash
git add src/valor/imagetable.py src/valor/cli.py plugin/skills/value-analyst/contract.toml \
  tests/image_support.py tests/test_image_table.py tests/test_skill_contract.py tools/mutations.toml
git commit -m "feat: cut a picture of a table for a blind reader"
```

---

### Task 5: The mark `I`

**Files:**
- Create: `tests/test_image_marks.py`
- Modify: `src/valor/model.py`, `src/valor/marks.py`, `src/valor/delivery.py`, `src/valor/printrefs.py`,
  `src/valor/pdfreport.py`, `src/valor/pdfcheck.py`, `tests/test_labels.py`, `tests/test_marks.py`,
  `tools/mutations.toml`

**Interfaces:**
- Produces: `Flag.IMAGE = "image"`, letter `I` after `J`; `marks.LEGEND_ES_V1` (the legend a version-1 run
  prints: without `I`).

`pdfreport.legend_html()` with no argument and `pdfcheck.LEGEND_LINE` print the **whole** legend for
version-1 runs: without `LEGEND_ES_V1` every such PDF would change.

- [ ] **Step 1: Write the failing tests**

```python
"""The mark of a figure read in a picture, and that no earlier run changes for it (spec §7)."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from valor.delivery import _MARK
from valor.marks import CELL_MARK, LEGEND, LEGEND_ES, LEGEND_ES_V1, LEGEND_ES_V2, mark_of, split_mark
from valor.model import Flag, Status
from valor.pdfcheck import LEGEND_LINE
from valor.pdfreport import legend_html
from valor.printrefs import MARK


def test_a_figure_read_in_a_picture_carries_its_letter_after_the_judgement():
    flags = {Flag.JUDGEMENT, Flag.IMAGE}
    assert mark_of(Decimal(1), Status.PDF_CHECKED_PARTIAL, flags) == "P½JI"
    assert split_mark("P½JI") == ["P½", "J", "I"]


@pytest.mark.parametrize("mark", ["P½JI", "QP½JI"])
def test_every_reader_of_marks_takes_the_new_letter(mark):
    assert CELL_MARK.fullmatch(mark) and re.fullmatch(MARK, mark)


def test_a_figure_and_its_mark_are_one_amount_for_the_notes_checker():
    assert re.fullmatch(_MARK, "PJI")


def test_the_new_mark_is_explained_where_it_can_appear_and_nowhere_else():
    assert "imagen" in LEGEND_ES["I"] == LEGEND_ES_V2["I"] and "picture" in LEGEND["I"]
    assert list(LEGEND_ES_V1) == [k for k in LEGEND_ES if k != "I"]
    # the fixed legend of a version-1 run, and the line check-pdf looks for, keep every byte
    assert "imagen del informe" not in legend_html() + LEGEND_LINE
```

```diff
--- a/tests/test_labels.py
+++ b/tests/test_labels.py
@@ -73,7 +73,7 @@ def test_the_spanish_legend_explains_every_mark_the_engine_prints():
     from valor.marks import MARKET, NO_VALUE, legend, mark_of, split_mark
     from valor.model import Flag, Status
 
-    flags = [Flag.ESTIMATE, Flag.JUDGEMENT, Flag.RESTATED, "gate_unchecked", "basis_unknown",
+    flags = [Flag.ESTIMATE, Flag.JUDGEMENT, Flag.IMAGE, Flag.RESTATED, "gate_unchecked", "basis_unknown",
              Flag.NOT_IN_LATEST_PRESENTATION, Flag.BASIS_BREAK, Flag.CARVE_OUT]
     printed = {mark_of(Decimal(1), status, [*extra, flag])
                for status in (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT, Status.PDF_CHECKED,
@@ -90,6 +90,6 @@ def test_the_spanish_legend_explains_every_mark_the_engine_prints():
 
 def test_legend_and_legend_es_keep_the_same_keys_in_the_same_order_with_the_new_marks():
     assert list(LEGEND_ES) == list(LEGEND) == [
-        "✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "R", "G", "S", "N", "M", "C", "—"]
+        "✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "I", "R", "G", "S", "N", "M", "C", "—"]
     for key in ("P", "P½", "P¹", "C"):
         assert LEGEND[key] and LEGEND_ES[key] and LEGEND_ES[key] != LEGEND[key]
```

```diff
--- a/tests/test_marks.py
+++ b/tests/test_marks.py
@@ -145,4 +145,4 @@ def test_legend_explains_only_the_pdf_marks_that_appear(marks, keys):
 
 
 def test_the_legend_keeps_the_order_of_the_marks():
-    assert list(LEGEND) == ["✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "R", "G", "S", "N", "M", "C", "—"]
+    assert list(LEGEND) == ["✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "I", "R", "G", "S", "N", "M", "C", "—"]
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_marks.py tests/test_labels.py tests/test_marks.py`
Expected: the collection fails: `cannot import name 'LEGEND_ES_V1' from 'valor.marks'`.

- [ ] **Step 3: The changes**

```diff
--- a/src/valor/model.py
+++ b/src/valor/model.py
@@ -36,6 +36,7 @@ class Flag(StrEnum):
     INTERIM = "interim"  # unaudited, from a quarterly or half-year report: never in the 10 years
     RESTATED = "restated"
     BASIS_BREAK = "basis_break"
+    IMAGE = "image"  # read in a picture of a report: there is no text to check it with
     # The newest annual filing that presents this year no longer reports the line (it may now sit
     # inside another line): the value stays, as that older filing printed it. Mark N.
     NOT_IN_LATEST_PRESENTATION = "not_in_latest_presentation"
```

```diff
--- a/src/valor/marks.py
+++ b/src/valor/marks.py
@@ -22,7 +22,9 @@ LEGEND = {
           "compare, or an interim report)",
     "P¹": "PDF figure read once: no later report confirms it yet",
     "E": "estimate",
-    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
+    "J": "judgement (override or judged mapping)",
+    "I": "read in a picture of the report by two blind automatic readers: there is no text to check it with",
+    "R": "restated by a later filing",
     "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
     "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
          "it may now sit inside another line, or be tagged under another concept",
@@ -42,6 +44,7 @@ LEGEND_ES = {
           "o informe intermedio)",
     "P¹": "cifra de PDF leída una sola vez: ningún informe posterior la confirma todavía",
     "E": "estimación", "J": "juicio (override o mapeo por criterio)",
+    "I": "leída en una imagen del informe por dos lectores automáticos; no hay texto con que comprobarla",
     "R": "reexpresada por un informe posterior", "G": "puerta de minoritarios sin comprobar",
     "S": "base por acción de una reexpresión desconocida",
     "N": "no vuelta a informar, con los conceptos de esta línea, por el último informe que presenta "
@@ -52,6 +55,9 @@ LEGEND_ES = {
     NO_VALUE: "sin valor (el motivo, en la nota al pie)",
 }
 
+# The whole legend a version-1 run prints: the marks there were then. No such run has a later one.
+LEGEND_ES_V1 = {k: v for k, v in LEGEND_ES.items() if k != "I"}
+
 # The legend of a version-2 run (Plan 8): the same, with the hand-given figure in the mark of a figure
 # checked in part. The old legend stays as it was: the PDFs already printed are checked against it.
 LEGEND_ES_V2 = {**LEGEND_ES, "P½": LEGEND_ES["P½"]
@@ -84,13 +90,13 @@ def caveats(fact: Fact) -> frozenset[str]:
 PDF_MARK = {Status.PDF_CHECKED: "P", Status.PDF_CHECKED_PARTIAL: "P½", Status.PDF_SINGLE: "P¹"}
 
 # The letters after the base, in this order (the order the legend prints them): E estimate · J
-# judgement · R restated · G minorities gate not checked · S per-share basis unknown · N not in the
-# latest presentation · M average across a basis break · C carve-out.
-_SUFFIX = ((Flag.ESTIMATE, "E"), (Flag.JUDGEMENT, "J"), (Flag.RESTATED, "R"),
+# judgement · I read in a picture · R restated · G minorities gate not checked · S per-share basis
+# unknown · N not in the latest presentation · M average across a basis break · C carve-out.
+_SUFFIX = ((Flag.ESTIMATE, "E"), (Flag.JUDGEMENT, "J"), (Flag.IMAGE, "I"), (Flag.RESTATED, "R"),
            (GATE_UNCHECKED, "G"), (BASIS_UNKNOWN, "S"), (Flag.NOT_IN_LATEST_PRESENTATION, "N"),
            (Flag.BASIS_BREAK, "M"), (Flag.CARVE_OUT, "C"))
 # One mark apart: ``Q!`` and ``✓!`` carry their bang, ``P½`` and ``P¹`` their second character.
-_MARK_PART = re.compile(r"Q!?|✓!?|P[½¹]?|—|[EJRGSNMC]")
+_MARK_PART = re.compile(r"Q!?|✓!?|P[½¹]?|—|[EJIRGSNMC]")
 
 
 def mark_of(value: Decimal | None, status: Status, flags: Collection[str]) -> str:
@@ -133,7 +139,7 @@ def legend(marks: Iterable[str]) -> str:
 
 # A word of a table row that is a mark whole: a base (✓ · ✓! · P · P½ · P¹ · Q · Q! and, after a Q, the state
 # of a PDF figure) and then the letters of its flags, or the dash of no value. A lone letter is no mark.
-CELL_MARK = re.compile(r"(?:Q!?(?:P[½¹]?)?|✓!?|P[½¹]?)[EJRGSNMC]*|—")
+CELL_MARK = re.compile(r"(?:Q!?(?:P[½¹]?)?|✓!?|P[½¹]?)[EJIRGSNMC]*|—")
 _CELL_WORDS = re.compile(r"[|\s]+")
 _FOOTNOTE_REF = re.compile(r"\[\d+\]")
 # The line under the key figures that keeps the marks their cells do not print: «labels, mark; labels, mark»
```

```diff
--- a/src/valor/delivery.py
+++ b/src/valor/delivery.py
@@ -72,7 +72,7 @@ _MONEY = (r"(?:€|\$|£|(?:EUR|USD|GBP|CHF|SEK|NOK|DKK|HKD|JPY|PLN)\b|euros?\b|
           r"|peniques\b|coronas?\b(?:\s+(?:suecas|noruegas|danesas)\b)?|francos?\b(?:\s+suizos\b)?"
           r"|c[ée]ntimos?\b)")
 _AMOUNT = rf"(?:[€$£] ?)?{_NUM}"
-_MARK = r"(?:✓!?|(?-i:[QPEJRGSNMC]{1,3}[½¹]?!?)(?![A-Za-zÁÉÍÓÚáéíóú]))"  # what the engine puts after it
+_MARK = r"(?:✓!?|(?-i:[QPEJIRGSNMC]{1,3}[½¹]?!?)(?![A-Za-zÁÉÍÓÚáéíóú]))"  # what the engine puts after it
 _SHARE = r"(?:acci[óo]n|t[íi]tulo)"
 _AFTER = rf"(?: ?(?:{_MONEY}|{_MARK}|netos?\b|brutos?\b|de\s+valor\b|y\s+pico\b|o\s+m[áa]s\b)){{0,4}}"
 _PER = (rf"(?:(?:\s{{0,4}}/\s{{0,4}}|\s+(?:por|cada|en\s+cada)\s+(?:cada\s+)?){_SHARE}\b"
```

```diff
--- a/src/valor/printrefs.py
+++ b/src/valor/printrefs.py
@@ -31,7 +31,7 @@ from valor.report import SOURCE_KIND
 from valor.runfile import web_address
 
 NAME_MIN, NAME_MAX = 3, 60
-MARK = r"(?:✓!?|Q!?(?:P[½¹]?)?|P[½¹]?)[EJRGSNMC]*(?![\w½¹])"  # the marks the engine puts after a figure
+MARK = r"(?:✓!?|Q!?(?:P[½¹]?)?|P[½¹]?)[EJIRGSNMC]*(?![\w½¹])"  # the marks the engine puts after a figure
 FORBIDDEN = re.compile(r"[\[\]«»<>|⟦⟧{}`*_\\✓½¹]")
 # «45 M EUR P», «3,5 P»: a figure (it has decimals, thousands or a unit) with a mark right behind it, which
 # would pass for a checked one. A bare whole number does not: «Cuentas 2025 PGC» is a name.
```

```diff
--- a/src/valor/pdfreport.py
+++ b/src/valor/pdfreport.py
@@ -29,7 +29,7 @@ from pathlib import Path
 from typing import TYPE_CHECKING, Any
 
 from valor import __version__
-from valor.marks import LEGEND_ES
+from valor.marks import LEGEND_ES_V1
 from valor.notecheck import comment_spans, note_hash
 from valor.passages import annex_html, inline, read
 from valor.printchart import ANCHOR, GAP_PT, charts_html
@@ -527,7 +527,7 @@ def split_summary(text: str) -> tuple[str, str]:
 
 def legend_html(marks: Iterable[tuple[str, str]] | None = None) -> str:
     """The legend of the summary: the marks given, as ``(mark, text)``, or the whole fixed one (version 1)."""
-    pairs = LEGEND_ES.items() if marks is None else marks
+    pairs = LEGEND_ES_V1.items() if marks is None else marks
     items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in pairs)
     return f'<div class="legend"><b>{LEGEND_TITLE}</b> {items}</div>'
 
```

```diff
--- a/src/valor/pdfcheck.py
+++ b/src/valor/pdfcheck.py
@@ -42,7 +42,7 @@ from collections import Counter
 from dataclasses import dataclass, field
 from typing import Any
 
-from valor.marks import LEGEND_ES
+from valor.marks import LEGEND_ES_V1
 from valor.passages import ANNEX_TITLE
 from valor.pdfmap import Line, PageMap, read_lines, read_page_map
 from valor.pdfreport import (
@@ -67,7 +67,7 @@ MM = 72 / 25.4
 TOLERANCE_PT = 1.0  # rounding of the layout engine, not a licence to overflow
 
 # The legend as the renderer writes it (``pdfreport.legend_html``): a line that only says «Marcas.» is not it.
-LEGEND_LINE = legend_text(LEGEND_ES.items())
+LEGEND_LINE = legend_text(LEGEND_ES_V1.items())
 
 
 def legend_line(run: dict[str, Any]) -> str:
```

- [ ] **Step 4: Point the rows the change moved**

In `tools/mutations.toml`:

- row `p4-2` (`pdfreport.py`): `old = "from valor.marks import LEGEND_ES_V1\n"`,
  `new = "from valor.marks import LEGEND as LEGEND_ES_V1\n"`;
- the four rows `p8-13` of `marks.py`: in each `old` and `new`, the class `[EJRGSNMC]` becomes
  `[EJIRGSNMC]`, and the letter each `new` drops stays dropped (`[EJIRSNMC]`, `[EJIRGNMC]`, `[EJIRGSNM]`;
  the lone-letter row becomes `P[½¹]?|[EJIRGSNMC])[EJIRGSNMC]*`).

- [ ] **Step 5: See them pass**

Run: `PY -m pytest -q tests/test_image_marks.py tests/test_labels.py tests/test_marks.py tests/test_legend_marks.py tests/test_pdfreport.py tests/test_pdfcheck.py tests/test_printrefs.py tests/test_check_delivery.py tests/test_report.py && RUFF check src tests`
Expected: 640 passed, ruff clean.

- [ ] **Step 6: Mutation rows**

```toml
[[mutation]]
task = "img-5"
file = "src/valor/marks.py"
old = "(Flag.IMAGE, \"I\"), "
new = ""
tests = ["tests/test_image_marks.py"]
note = "a picture figure prints no letter"

[[mutation]]
task = "img-5"
file = "src/valor/marks.py"
old = "if k != \"I\"}"
new = "if k}"
tests = ["tests/test_image_marks.py"]
note = "the legend of every version-1 PDF changes"

[[mutation]]
task = "img-5"
file = "src/valor/delivery.py"
old = "[QPEJIRGSNMC]{1,3}"
new = "[QPEJRGSNMC]{1,3}"
tests = ["tests/test_image_marks.py"]
note = "the notes checker does not read the mark I"
```

Run: `PY tools/mutate.py --task img-5 && PY tools/mutate.py --task p4-2 && PY tools/mutate.py --task p8-13`
Expected: every row killed.

- [ ] **Step 7: Commit**

```bash
git add src/valor/model.py src/valor/marks.py src/valor/delivery.py src/valor/printrefs.py \
  src/valor/pdfreport.py src/valor/pdfcheck.py tests/test_image_marks.py tests/test_labels.py \
  tests/test_marks.py tools/mutations.toml
git commit -m "feat: the mark I of a figure read in a picture"
```

---

## Acceptance (§13) and the test that holds each

| §13 | Held by |
|---|---|
| 1. both figures recorded, table with `I` and footnote | `test_image_measure::test_the_two_figures_are_recorded`, `test_report_image`; real PDF: Closing |
| 2. refusals by code | `test_image_measure`, `test_image_check`; real PDF: Closing |
| 3. a table as text is refused | `test_image_table::test_a_table_with_text_over_it_is_not_a_picture_to_read` |
| 4. one byte or a restated cash seen by `audit-copy` and `check-delivery` | `test_image_recheck` |
| 5. copy with PNG and no path; nothing in git; not one byte; mutations | `test_image_recheck` (whole copy), `test_report_baseline`, `test_image_marks`, Closing |

## Rulings needed

Each is something the spec does not close. The plan's code already takes the prudent option.

1. **Where «no second try» is remembered.** A table `image_refusal` keyed by company and pixel digest, written
   when the two readings differ; a re-saved PDF with the same pixels stays refused. Alternative: nothing
   persistent (§3 would be a rule of the skill only).
2. **Which two models.** Exactly one `sonnet` and one `opus`, declared with `image-return --model`. The
   engine cannot verify the model: it is the skill's word.
3. **No `--image` in `printed-measure`.** The engine finds the picture of the page whose cut equals the
   readers' `table.png`.
4. **A sum has at least two different terms and a total.** One term would be a copy, not a check.
5. **Anchor:** equal in magnitude to the tagged figure (signs of the chart differ), three printed digits or
   more, and not also equal to the year before.
6. **Columns of changes are refused** (`change`, `var`, `Δ`, `vs`); two-digit years (`FY25`, `Dec-25`) count
   as years.
7. **«Never the topped-up figure»** is a list of words refused in the row label (`image_refuses =
   ["topped up"]`). A topped-up row labelled otherwise is left to the auditors.
8. **Zero or negative** (a negative percentage too) is not read in a picture; `--at-most`, `--part`,
   `--effect`, `--negative` and the `--later*` options do not go with `--readings`.
9. **A percentage cell must show it is one** (the cell, the row or column name, or the unit text has `%`).
10. **The pixel digest is stored but does not fail a recheck**: another PyMuPDF may decode differently; the
    PDF hash, the PNG, the box and the page text are what must hold (§11: it asks to cut again).
11. **`check-delivery --store`** (see T7). Without it the spec's «a restated tag that breaks the anchor is
    seen» cannot hold in that command. A broken anchor is also a gap (`image_anchor_broken`) in the metrics:
    the table of recorded figures shows it without amount and says why, and the discount figures go.
12. **`LEGEND_ES_V1`** keeps every version-1 PDF as it was.
13. **The minority property has no row of its own**: its footnote goes under `price_discount`, with its
    label. The notes printed in the picture, from both readings, are stored and shown.
14. **The `image` key exists only when there is one**, in entries and run files.
15. **A percentage without an anchor is accepted and the note says so** (§5, §7). §14 leaves it open to
    Josemi; refusing it would leave the yield out.
16. **«Both readings of «In million euros» are stored and printed»** (§5): both `unit_text` are in the stored
    returns, which the auditors' `.txt` prints whole. The footnote of the note does not repeat them.
17. **`figure_in_text` compares whole numbers and needs a shared word of four letters or more** between the
    row of text and the label of the picture's row (§2). Other hits are only listed (`also_in_text`).
18. **The reader has a shell** (§3: it saves its own return). Blindness then rests on its brief and on the
    traces, as for the auditors. The alternative (no shell, the session pipes the answer in) is a stronger
    sandbox and breaks §3's «the session never writes one»: Josemi's call.
19. **`image-return --model`**: the dispatch tells each reader the name of its model, nothing else. The
    command has no `--append`: an object so long that the permission check refuses the command cannot be
    saved (the two real tables are far below). Add `--append` only on a real case.
20. **Code layout:** the codes of each command live in the module its contract entry names (`imagetable`,
    `imagereturn`, `imagecheck` pure, `imagemeasure` with the store).

## Review Focus

Five inputs the spec implies and that are likely to bite. Each has its test in the task that owns the code.

1. **A Spanish edition** (`3,75%`, `10.056`), with `--value 3.75`: recorded with the comma as the table's mark
   (`test_a_spanish_edition_prints_a_decimal_comma_and_the_value_is_typed_with_a_point`, T4).
2. **A column headed by a date:** `31/12/2025` is the year, `31/12/24` is another and is refused; the day is
   never read as a year (`test_the_column_is_of_the_year`, T3).
3. **A unit or a mark glued to the number** (`986 M€`, `(986)²`): the first is no number and is refused, the
   second is 986 with a mark, never 9862
   (`test_a_unit_or_a_mark_glued_to_the_number_never_gives_another_number`, T3).
4. **The same pixels in a PDF saved again** after two readings differed: still no second try
   (`test_a_picture_saved_again_after_a_difference_gets_no_second_try`, T4).
5. **A refusal at the very end** (the measure is already recorded from text): `printed_measure_exists` and no
   picture left in the data folder (`test_a_figure_already_recorded_from_text_leaves_no_picture_behind`, T4).

For the reviewer of each task, beyond its own tests: any path that records a figure without a check that uses
its own cell (`imagecheck._sum`, `_divide`, `_round_in`, negative terms); any typed option that steers a
meaning; a record edited by hand that `recheck` still passes; any path of the analyst's machine in the audit
copy, removed records included.

## Later phases

Out of this plan (§9, §12): share count and own cash, override, total debt, `pdf-import`, a strip of the
picture in the annex (phase 2, open to Josemi), tables drawn as vectors, charts and scanned pages.
