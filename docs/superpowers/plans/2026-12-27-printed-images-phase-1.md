# Figures printed as images, phase 1: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (one implementer
> and one reviewer per task) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for
> tracking.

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

## Where the code stands

Tasks 0 to 5 are written in the `claude/images-*` branches; **where a branch and the text of a task differ,
the branch rules**. Task 8 is written against `claude/images-record`. For Tasks 6 and 7, what to know of
that branch beside the text below:

- `Returned.stored()` keeps `png_sha256` since `ad8626c`, as Task 7 expects.
- `blocks.recorded` now gives its value `bases=g.bases(measure, y, entry.get("pdf_sha256"))`: keep it beside
  the `IMAGE` flag of Task 6. In `report.py`, `typed_signs_es` stays beside `image_note`.
- `claude/images-record` does not hold `claude/images-mark` (Task 5), which Task 6 needs. When
  `fix/colonial-small` is merged, `add_image_measure` calls
  `printed._check_not_a_row(pdf, definition, definition_page, [part])` after `check_on_page`.

## Before the first task

- **Base.** Tasks 0, 1, 2, 3 and 5 were written against `a77d038` (`feat/ffo` joined with `feat/sotp`), and
  their diffs apply on `origin/claude/sotp-fixes` and on `origin/claude/base` (the one exception: on
  `claude/base`, `tools/report_baseline.py` already freezes a property company as `INSUR`; keep its row and
  add to it the `printed` field and records of Task 0, then write its baseline). Tasks 4, 6, 7 and 8 are
  written against `origin/claude/base` (schema 13, banks and insurers, qualifiers of a record) with
  the `printed.py` of `fix/colonial-small` (`4454b02`) in it. The diffs of this plan carry no `index` lines:
  apply them by hand and resolve by meaning.
- Work on branch `feat/printed-images` (it holds the spec and this plan) with the base merged into it.
- `tests/golden/pdf` is not in the repository (decision 0011). A cloud session has none of it.
- The venv of the main checkout is an editable install of **that** checkout: run every command of this plan
  from your worktree with `PYTHONPATH=$PWD/src`. Below, `PY` stands for
  `PYTHONPATH=$PWD/src <main checkout>/.venv/bin/python` and `RUFF` for `<main checkout>/.venv/bin/ruff`
  (a cloud session uses the venv it has).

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
- Tests run one process at a time on a shared machine: `nice`, with `TMPDIR` and `--basetemp` in a
  temporary folder. A task closes with its own tests, the files it names as affected and ruff; the
  whole suite runs once, at the close of the plan.
- Code, comments and commit messages in English; what the reader of the note sees, in Spanish.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com
  commit`, with the trailers of the session that implements.

## Look-alike figures: what stops each one

| Trap | What stops it | Where | What is left |
|---|---|---|---|
| Similar digits (896, 968, 966 for 986) | the typed value must be the cell; both readings must give the same cell; the sum must close within rounding; the sum's range must be within 1 % | `imageread.compare`, `imagecheck.judge` | both readers repair the same digit to a value inside the range (985): the auditors read the PNG (§11) |
| Sign | signs are the printed ones inside the sum (`(986)` subtracts) and no term can be turned; a negative percentage is refused; `minority_property` is stored without sign, as today | `imagecheck._sum`, `imagemeasure.judge` | a sum the table does not draw but that closes: auditors |
| Thousands and decimals | the marks every cell of the table admits; if the sum closes both ways and no anchor decides: `image_figure_two_ways` | `imageread.table_marks`, `imagecheck.judge` | none known |
| Units | `--scale` is proved by the anchor against the tagged figure; a yield's cell must be a percentage and an amount's must not; currency as today | `imagecheck._anchor`, `imagemeasure.judge` | a percentage has no anchor: the note says so |
| Column of another year or period | the year is said by the column (in a sum across columns, by its total; see T3) and nothing used names another year, a half, a quarter, a forecast, another date than the close, or «previous», «prior», «comparative», «N-1», «current»; change columns refused; an anchor that equals the year before too is refused | `imagecheck.check_year`, `_anchor` | an earlier column named with other words: auditors |
| A sum that closes by choice of cells | the terms are one block with the total at an end, none zero; a ratio's operands are other rows and no percentages; the anchor is in a column of the check | `imagecheck.check_blocks`, `_divide`, `_anchor` | two blocks of the same table that add to the same: auditors |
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
  (join them as the Closing says). T6 and T7 both add to `tests/test_report_image.py`: T6 creates it, T7 appends, so if
  they run at once T7 leaves its test for the merge.
- **Cloud session (no `tests/golden/pdf`):** T0 to T8. Every fixture is drawn by the tests themselves or is
  in the repository (`tests/golden/esef/INSUR` is tracked). T4 and later start from `origin/claude/base`,
  with `fix/colonial-small` in it if it has been merged.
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
| T7 | | `imagemeasure.py`, `delivery.py`, `auditcopy.py`, `cli.py`, `contract.toml` |
| T8 | `agents/value-image-reader.md` | three auditors, judge, `printed-measures.md` |

## Where `fix/colonial-small` can collide

It is being fixed at the same time (seen at `4454b02`; `claude/base` does not hold it yet). Merge it into the
base before T4 if it is ready: on its own it conflicts with the base in the three auditors, `contract.toml`,
`cli.py`, `interrogation.py` and `tools/mutations.toml`, none of it from this plan. The diffs of T1 to T8
applied without conflicts on a trial merge of an earlier state of both.

- **Table rows:** it adds `printed._check_not_a_row(pdf, definition, page, parts)` (a definition that is a row
  of a table is refused). `add_image_measure` calls it too (T4), with `[part]`.
- **Page of the sources:** `auditcopy.py` numbers the pages of every file of `sources/` that holds a form
  feed, and a PNG holds many: today the pictures are copied **after** that pass, with the page sources, so
  they are left alone. If that order ever changes, the pass must take `texts.glob("*.txt")`.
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

### Task 2: The two returns (`imageread`, `valor image-return`)

**Files:**
- Create: `src/valor/imageread.py`, `src/valor/imagereturn.py`, `tests/test_image_read.py`,
  `tests/test_image_return.py`
- Modify: `src/valor/cli.py`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`

**Interfaces:**
- Consumes: `imagetable.ImageError`, `TABLE`; `pagequote.RUN`, `_run_values`, `fold`; `runfile.write_text`.
- Produces: `Reading(title, unit_text, columns, rows: tuple[Row(label, cells)], notes)`,
  `parse_reading(data) -> Reading`, `reading_sha256(data) -> str`, `fold_name(name) -> (folded, mark)`,
  `split_cell(text)`, `figure(text) -> Figure(text, run, negative, percent, blank).under(decimal) /
  .meanings()`, `table_marks(reading) -> list[str]`, `place(reading, row, column) -> (r, c) | None`,
  `cell_at(...) -> str`, `compare(a, b, cells)`; `imagereturn.RETURNED = "returned.json"`,
  `MODELS = ("sonnet", "opus")`, `save_return(folder, data: bytes, model) -> dict`.

- [ ] **Step 1: Write the failing tests**

`tests/test_image_read.py`:

```python
from decimal import Decimal

import pytest

from valor.imageread import (
    cell_at,
    compare,
    figure,
    fold_name,
    parse_reading,
    split_cell,
    table_marks,
)
from valor.imagetable import ImageError


def reading(cells=("(986)", "10,793"), label="Investment properties", columns=("NCI", "Combined"), **more):
    return parse_reading({"title": "Balance December 2025", "unit_text": "In million euros",
                          "columns": list(columns), "rows": [{"label": label, "cells": list(cells)}],
                          "notes": [], **more})


@pytest.mark.parametrize("text, run, negative, percent", [
    ("3.75%", "3.75", False, True), ("(3.2%)", "3.2", True, True), ("(986)", "986", True, False),
    ("−986", "986", True, False), ("11 392", "11\u00a0392", False, False), ("€ 986", "986", False, False),
    ("43.1% [1]", "43.1", False, True),
])
def test_a_cell_is_read_as_printed(text, run, negative, percent):
    found = figure(text)
    assert (found.run, found.negative, found.percent) == (run, negative, percent)


@pytest.mark.parametrize("text", ["-", "–", "—", "na", "n/a", ""])
def test_a_dash_or_na_is_blank(text):
    assert figure(text).blank and figure(text).run is None


@pytest.mark.parametrize("text", ["?", "98?", "see note", "31.12.2025"])
def test_what_is_no_number_is_no_figure(text):
    found = figure(text)
    assert found.under(".") is None and found.under(",") is None


def test_a_mark_is_apart_and_never_a_digit():
    assert split_cell("43.1% [1]") == ("43.1%", "1")
    assert split_cell("43.1% (1)") == ("43.1%", "1")
    assert split_cell("(986) [(2)]") == ("(986)", "2")
    assert split_cell("(1)") == ("(1)", None)  # minus one
    assert fold_name("Non-controlling interest (1)") == ("non controlling interest", "1")
    assert fold_name("EPRA Net Initial Yield²") == ("epra net initial yield", "2")


@pytest.mark.parametrize("text, point, comma", [
    ("1,384", "1384", "1.384"), ("3.75", "3.75", None), ("3,75", None, "3.75"),
    ("1.234.567", None, "1234567"), ("11,938.4", "11938.4", None),
])
def test_each_decimal_mark_gives_its_number(text, point, comma):
    found = figure(text)
    assert found.under(".") == (None if point is None else Decimal(point))
    assert found.under(",") == (None if comma is None else Decimal(comma))


def test_one_unmistakable_cell_settles_the_mark_of_the_table():
    assert table_marks(reading(("3.75%", "1,384"))) == ["."]
    assert table_marks(reading(("3,75%", "1.384"))) == [","]
    assert table_marks(reading(("1,384", "986"))) == [".", ","]
    assert table_marks(reading(("3.75", "3,75"))) == []


@pytest.mark.parametrize("data", [
    None, [], {"title": "t"}, {"title": "t", "unit_text": "", "columns": ["a"], "notes": [],
                               "rows": [{"label": "x", "cells": ["1", "2"]}]},
    {"title": "t", "unit_text": "", "columns": ["a"], "notes": [], "rows": [{"label": "x", "cells": [1]}]},
])
def test_a_return_of_another_shape_is_refused(data):
    with pytest.raises(ImageError) as refused:
        parse_reading(data)
    assert refused.value.code == "image_reading_invalid"


def test_names_are_compared_without_case_blanks_or_dashes():
    compare(reading(), reading(label="Investment  Properties", columns=("nci", "Combined")),
            [("investment properties", "NCI")])
    compare(reading(("-", "1")), reading(("–", "1")), [("Investment properties", "NCI")])


@pytest.mark.parametrize("other", [
    dict(cells=("(985)", "10,793")), dict(cells=("986", "10,793")), dict(cells=("(98?)", "10,793")),
    dict(cells=("(986) [1]", "10,793")), dict(cells=("(986)", "10.793")), dict(label="Properties"),
    dict(label="Investment properties (1)"), dict(columns=("Minorities", "Combined")),
])
def test_any_difference_in_a_cell_that_counts_records_nothing(other):
    cells = [("Investment properties", "NCI"), ("Investment properties", "Combined")]
    with pytest.raises(ImageError) as refused:
        compare(reading(), reading(**other), cells)
    assert refused.value.code == "image_readings_differ"


def test_two_readers_who_could_not_read_the_same_cell_do_not_agree():
    with pytest.raises(ImageError) as refused:
        compare(reading(("(98?)", "1")), reading(("(98?)", "1")), [("Investment properties", "NCI")])
    assert refused.value.code == "image_readings_differ"


def test_a_cell_neither_reading_has_is_not_a_difference():
    with pytest.raises(ImageError) as refused:
        compare(reading(), reading(), [("Cash", "NCI")])
    assert refused.value.code == "image_cell_not_found"


def test_two_rows_of_one_name_are_no_address():
    twice = parse_reading({"title": "t", "unit_text": "", "columns": ["a"], "notes": [],
                           "rows": [{"label": "Total", "cells": ["1"]}, {"label": "Total", "cells": ["2"]}]})
    with pytest.raises(ImageError) as refused:
        cell_at(twice, "Total", "a")
    assert refused.value.code == "image_cell_ambiguous"
```

`tests/test_image_return.py`:

````python
import io
import json
import sys

import pytest

from valor.cli import main

GOOD = {"title": "Yields 2025", "unit_text": "", "columns": ["2025"],
        "rows": [{"label": "Net initial yield", "cells": ["3.75%"]}], "notes": []}


@pytest.fixture
def folder(tmp_path):
    found = tmp_path / "reader"
    found.mkdir()
    (found / "table.png").write_bytes(b"\x89PNG not read here")
    return found


def give(monkeypatch, capsys, folder, text, model="opus"):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode()), encoding="utf-8"))
    code = main(["image-return", "--copy", str(folder), "--model", model],
                env={"VALOR_DATA_DIR": str(folder.parent / "data"), "VALOR_OFFLINE": "1"})
    return code, json.loads(capsys.readouterr().out)


def test_a_return_is_saved_once_with_its_model(monkeypatch, capsys, folder):
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD))
    assert code == 0 and said["model"] == "opus"
    saved = json.loads((folder / "returned.json").read_text(encoding="utf-8"))
    assert saved["reading"] == GOOD and saved["model"] == "opus"
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_already_returned"


@pytest.mark.parametrize("text", ["not json", "{}", json.dumps({**GOOD, "extra": 1}),
                                  f"```json\n{json.dumps(GOOD)}\n```"])
def test_a_return_of_another_shape_is_not_saved(monkeypatch, capsys, folder, text):
    code, said = give(monkeypatch, capsys, folder, text)
    assert code == 1 and said["error"] == "image_reading_invalid"
    assert not (folder / "returned.json").exists()


def test_a_folder_without_a_picture_takes_no_return(monkeypatch, capsys, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    code, said = give(monkeypatch, capsys, empty, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_return_not_a_folder"
````

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_read.py tests/test_image_return.py`
Expected: the collection fails: `ModuleNotFoundError: No module named 'valor.imageread'`.

- [ ] **Step 3: Write the modules**

`src/valor/imageread.py`:

```python
"""What a blind reader returned of a picture, and how two returns are compared (spec, printed images §3 and
§5). Rows and columns are found by their names, never by position; anything that differs in a cell that
counts records nothing. Pure: no store, no PDF."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.imagetable import ImageError
from valor.pagequote import RUN, _run_values, fold

UNREADABLE = "?"
# the ways a table prints no figure
BLANK = {"", "-", "--", "na", "n/a", "n.a.", "n.a", "nm", "n.m.", "n.m"}
# a note mark after a name or a figure: [1], [(1)], (1) or a superscript digit
_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
NAME_MARK = re.compile(r"\s*(?:\[\(?(\d{1,2})\)?\]|\((\d{1,2})\)|([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2}))$")
# in a cell a mark follows a figure: ``(1)`` alone is minus one
CELL_MARK = re.compile(r"(?<=[\d%)])\s*(?:\[\(?(\d{1,2})\)?\]|([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2}))$"
                       r"|(?<=[\d%)])\s+\((\d{1,2})\)$")
CURRENCY = "€$£"
DIGIT_GROUPS = re.compile(r"(?<=\d) (?=\d{3}(?!\d))")  # inside one cell a space only groups thousands


@dataclass(frozen=True)
class Row:
    label: str
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Reading:
    title: str
    unit_text: str
    columns: tuple[str, ...]
    rows: tuple[Row, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class Figure:
    """A cell as printed: ``run`` is None when it holds no number; ``blank`` a dash or the like."""

    text: str
    run: str | None
    negative: bool
    percent: bool
    blank: bool

    def under(self, decimal: str) -> Decimal | None:
        """The number, signed, if ``decimal`` is the table's decimal mark; None if it cannot be read so."""
        if self.run is None:
            return None
        head, mark, tail = self.run.rpartition(decimal) if decimal in self.run else (self.run, "", "")
        if decimal in head or not tail.isdigit() and mark:
            return None
        separators = set(re.findall(r"\D", head))
        if separators:
            groups = re.split(r"\D", head)
            if len(separators) > 1 or len(groups[0]) > 3 or groups[0].startswith("0") \
                    or any(len(g) != 3 for g in groups[1:]):
                return None
        value = Decimal("".join(re.findall(r"\d", head)) + ("." + tail if mark else ""))
        return -value if self.negative else value

    def meanings(self) -> set[Decimal]:
        """Every number the cell can be, without its sign (``pagequote``)."""
        return set() if self.run is None else _run_values(self.run)


def _text(value: object, what: str) -> str:
    if not isinstance(value, str) or len(value) > 500:
        raise ImageError("image_reading_invalid", f"{what} is a short string")
    return " ".join(value.split())


def _list(value: object, what: str, limit: int) -> list:
    if not isinstance(value, list) or len(value) > limit:
        raise ImageError("image_reading_invalid", f"{what} is a list of at most {limit}")
    return value


def parse_reading(data: object) -> Reading:
    keys = {"title", "unit_text", "columns", "rows", "notes"}
    if not isinstance(data, dict) or set(data) != keys:
        raise ImageError("image_reading_invalid", f"a return has exactly {', '.join(sorted(keys))}")
    columns = tuple(_text(c, "a column heading") for c in _list(data["columns"], "columns", 30))
    rows = []
    for row in _list(data["rows"], "rows", 200):
        if not isinstance(row, dict) or set(row) != {"label", "cells"}:
            raise ImageError("image_reading_invalid", "a row has a label and cells")
        cells = tuple(_text(c, "a cell") for c in _list(row["cells"], "cells", 30))
        if len(cells) != len(columns):
            raise ImageError("image_reading_invalid",
                             f"row {row['label']!r} has {len(cells)} cells for {len(columns)} columns")
        rows.append(Row(_text(row["label"], "a row label"), cells))
    return Reading(_text(data["title"], "title"), _text(data["unit_text"], "unit_text"), columns, tuple(rows),
                   tuple(_text(n, "a note") for n in _list(data["notes"], "notes", 40)))


def reading_sha256(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def fold_name(name: str) -> tuple[str, str | None]:
    """A row label or a column heading as two readers are compared on it (case, blanks and punctuation
    apart), and its note mark, apart."""
    said = fold(name).strip()
    mark = NAME_MARK.search(said)
    if mark and mark.start():
        said, found = said[:mark.start()], next(g for g in mark.groups() if g).translate(_SUPER)
    else:
        found = None
    words = "".join(c if c.isalnum() or c == "%" else " " for c in said.casefold())
    return " ".join(words.split()), found


def split_cell(text: str) -> tuple[str, str | None]:
    """A cell without its note mark, and the mark: ``43.1% [1]`` is 43.1% with note 1, never a digit."""
    said = fold(text).strip()
    mark = CELL_MARK.search(said)
    if mark is None:
        return said, None
    return said[:mark.start()].strip(), next(g for g in mark.groups() if g).translate(_SUPER)


def figure(text: str) -> Figure:
    said, _ = split_cell(text)
    if said.casefold() in BLANK:
        return Figure(said, None, False, False, True)
    body = said.strip(CURRENCY).strip()
    negative = percent = False
    if body.endswith("%"):
        percent, body = True, body[:-1].strip()
    if body.startswith("(") and body.endswith(")"):
        negative, body = True, body[1:-1].strip()
    elif body.startswith("-"):
        negative, body = True, body[1:].strip()
    if body.endswith("%"):
        percent, body = True, body[:-1].strip()
    body = DIGIT_GROUPS.sub("\u00a0", body.strip(CURRENCY).strip())
    return Figure(said, body if RUN.fullmatch(body) else None, negative, percent, False)


def table_marks(reading: Reading) -> list[str]:
    """The decimal marks every number cell of the table can be read with: ``3.75%`` leaves only the
    point. Two cells that each demand the other mark leave none."""
    found = [f for row in reading.rows for c in row.cells if (f := figure(c)).run is not None]
    marks = [".", ","]
    for one, other in ((".", ","), (",", ".")):
        if any(f.under(one) is not None and f.under(other) is None for f in found) and other in marks:
            marks.remove(other)
    return marks


def _only(found: Sequence[int], name: str) -> int | None:
    if len(found) > 1:
        raise ImageError("image_cell_ambiguous", f"two rows or columns are named {name!r}")
    return found[0] if found else None


def place(reading: Reading, row: str, column: str) -> tuple[int, int] | None:
    """Where the cell of these names is, or None."""
    r = _only([n for n, x in enumerate(reading.rows) if fold_name(x.label)[0] == fold_name(row)[0]], row)
    c = _only([n for n, x in enumerate(reading.columns) if fold_name(x)[0] == fold_name(column)[0]], column)
    return None if r is None or c is None else (r, c)


def cell_at(reading: Reading, row: str, column: str) -> str:
    at = place(reading, row, column)
    if at is None:
        raise ImageError("image_cell_not_found", f"the readings have no cell {row!r} | {column!r}")
    return reading.rows[at[0]].cells[at[1]]


def _seen(reading: Reading, row: str, column: str) -> tuple | None:
    """What two readers must agree on about a cell: its names, their note marks and what it prints."""
    at = place(reading, row, column)
    if at is None:
        return None
    text = reading.rows[at[0]].cells[at[1]]
    found = figure(text)
    said, mark = split_cell(text)
    exact = "" if found.blank else said.replace(" ", "").replace("\u00a0", "")
    return (fold_name(reading.rows[at[0]].label), fold_name(reading.columns[at[1]]), exact, mark)


def compare(a: Reading, b: Reading, cells: Sequence[tuple[str, str]]) -> None:
    """``image_readings_differ`` unless both readings have every cell, the same: no third vote."""
    for row, column in cells:
        one, two = _seen(a, row, column), _seen(b, row, column)
        if one is None and two is None:
            raise ImageError("image_cell_not_found", f"the readings have no cell {row!r} | {column!r}")
        if one != two or UNREADABLE in one[2]:
            raise ImageError("image_readings_differ",
                             f"the two readings do not give the same cell {row!r} | {column!r}: "
                             "nothing is recorded")
```

`src/valor/imagereturn.py`:

```python
"""What a blind reader answered of a picture (spec, printed images §3), saved as it came beside the picture
it was given. The session writes no return."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from valor import imageread
from valor.imagetable import TABLE, ImageError
from valor.runfile import write_text

RETURNED = "returned.json"
MODELS = ("sonnet", "opus")


def save_return(folder: Path, data: bytes, model: str) -> dict[str, Any]:
    """What a reader answered, in its own folder, as it came. The session writes none."""
    if model not in MODELS:
        raise ImageError("usage", f"--model is one of {', '.join(MODELS)}, not {model!r}")
    if not (folder / TABLE).is_file() or {p.name for p in folder.iterdir()} - {TABLE, RETURNED}:
        raise ImageError("image_return_not_a_folder", f"{folder} is not a folder `valor image-table` made")
    if (folder / RETURNED).exists():
        raise ImageError("image_already_returned", f"{folder} has a return: a reader answers once")
    try:
        answer = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ImageError("image_reading_invalid", f"the return is not JSON: {exc}") from None
    reading = imageread.parse_reading(answer)
    write_text(folder / RETURNED, json.dumps({"model": model, "reading": answer}, ensure_ascii=False,
                                             indent=1) + "\n")
    return {"folder": str(folder), "model": model, "rows": len(reading.rows),
            "columns": len(reading.columns)}
```

- [ ] **Step 4: The command and its contract**

```diff
--- a/src/valor/cli.py
+++ b/src/valor/cli.py
@@ -46,6 +46,7 @@ from valor.ffochecks import entry_warnings
 from valor.gleif import GleifClient, GleifError
 from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
 from valor.identifiers import is_isin, is_lei
+from valor.imagereturn import save_return
 from valor.imagetable import ImageError, page_pictures, scratch
 from valor.interrogation import (
     RecordError,
@@ -1202,6 +1203,14 @@ def cmd_image_table(ctx: Context, args: argparse.Namespace) -> None:
         raise CliError(exc.code, str(exc)) from exc
 
 
+def cmd_image_return(ctx: Context, args: argparse.Namespace) -> None:
+    """A blind reader's answer (stdin), saved as it came in its own folder."""
+    try:
+        _emit(save_return(Path(args.copy), sys.stdin.buffer.read(), args.model))
+    except ImageError as exc:
+        raise CliError(exc.code, str(exc)) from exc
+
+
 def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
     """Write command: record a figure a company prints and no tag gives, read on a page of a filed document
     (every figure and quotation is checked against the PDF), or remove one."""
@@ -2681,6 +2690,10 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--image", type=int, help="the number of the picture on the page")
     s.add_argument("--out", help="a new or empty folder: it will hold table.png alone")
     s.set_defaults(func=cmd_image_table, on_files=True, no_config=True)
+    s = sub.add_parser("image-return", help="a blind reader saves its JSON object (stdin) in its folder")
+    s.add_argument("--copy", required=True, help="the folder the reader was given")
+    s.add_argument("--model", required=True, help="the model that read: sonnet or opus")
+    s.set_defaults(func=cmd_image_return, on_files=True, no_config=True)
     s = sub.add_parser("group-part", help="record a part of the sum of the parts, read on a page")
     s.add_argument("rest", nargs="+",
                    help="<company> | <company> lender none|material|unknown | <company> remove <id>")
```

```diff
--- a/plugin/skills/value-analyst/contract.toml
+++ b/plugin/skills/value-analyst/contract.toml
@@ -76,6 +76,11 @@ errors = ["usage", "image_not_found", "image_has_text", "image_size_out_of_range
           "pdf_unreadable", "page_out_of_range"]
 modules = ["imagetable.py", "pdf/text.py"]
 
+[commands.image-return]
+reads = ["folder", "rows", "columns"]
+errors = ["usage", "image_return_not_a_folder", "image_already_returned", "image_reading_invalid"]
+modules = ["imagereturn.py"]
+
 [commands.group-part]
 reads = ["id", "fiscal_year", "name", "value", "amounts", "next"]
 errors = ["usage", "lender_not_answered", "financial_part_consolidated", "parts_not_for_kind",
```

```diff
--- a/tests/test_skill_contract.py
+++ b/tests/test_skill_contract.py
@@ -435,10 +435,11 @@ def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
     # ``own-cash`` needs a PDF and a company with client funds: test_own_cash_cli runs it;
     # ``printed-measure`` needs a PDF page and a property company: test_printed_cli runs it
     # ``group-part`` needs a PDF page: test_parts_record runs it
-    # ``image-table`` needs a PDF with a picture: test_image_table runs it
+    # ``image-table`` and ``image-return`` need a PDF with a picture: test_image_table and
+    # test_image_return run them
     untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                 "pdf-recheck",
-                "share-count", "own-cash", "printed-measure", "group-part", "image-table"}
+                "share-count", "own-cash", "printed-measure", "group-part", "image-table", "image-return"}
     for name, entry in CONTRACT["commands"].items():
         if name in untested:
             assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
```

- [ ] **Step 5: See them pass**

Run: `PY -m pytest -q tests/test_image_read.py tests/test_image_return.py tests/test_skill_contract.py && RUFF check src tests`
Expected: 71 passed

- [ ] **Step 6: Mutation rows**

```toml
[[mutation]]
task = "img-2"
file = "src/valor/imageread.py"
old = "if len(cells) != len(columns):"
new = "if False:"
tests = ["tests/test_image_read.py"]
note = "a return with a cell missing is taken"

[[mutation]]
task = "img-2"
file = "src/valor/imageread.py"
old = "if one != two or UNREADABLE in one[2]:"
new = "if one != two:"
tests = ["tests/test_image_read.py"]
note = "two readers who both write ? agree"

[[mutation]]
task = "img-2"
file = "src/valor/imageread.py"
old = "return (fold_name(reading.rows[at[0]].label), fold_name(reading.columns[at[1]]), exact, mark)"
new = "return (fold_name(reading.rows[at[0]].label), fold_name(reading.columns[at[1]]), exact)"
tests = ["tests/test_image_read.py"]
note = "a note mark on one reading only goes unseen"

[[mutation]]
task = "img-2"
file = "src/valor/imageread.py"
old = "if len(found) > 1:"
new = "if len(found) > 2:"
tests = ["tests/test_image_read.py"]
note = "one of two rows of the same name is taken"

[[mutation]]
task = "img-2"
file = "src/valor/imagereturn.py"
old = "if (folder / RETURNED).exists():"
new = "if False:"
tests = ["tests/test_image_return.py"]
note = "a reader answers twice"
```

Run: `PY tools/mutate.py --task img-2`
Expected: every row killed.

- [ ] **Step 7: Commit**

```bash
git add src/valor/imageread.py src/valor/imagereturn.py src/valor/cli.py \
  plugin/skills/value-analyst/contract.toml tests/test_image_read.py tests/test_image_return.py \
  tests/test_skill_contract.py tools/mutations.toml
git commit -m "feat: save and compare what two blind readers return"
```

---

### Task 3: The arithmetic and the anchor (`imagecheck`)

**Files:**
- Create: `src/valor/imagecheck.py`, `tests/test_image_check.py`

**Interfaces:**
- Consumes: `imageread.Reading`, `Figure`, `cell_at`, `figure`, `fold_name`, `place`.
- Produces: `Check(kind: "row"|"column"|"ratio", spec)`, `Asked(cell: (row, column), checks, anchor:
  (row, column, line) | None)`, `Verdict(decimal, value, low, high, equations, left_out, anchor_value)`,
  `parse_cell_name(text, option)`, `parse_anchor(text)`, `cells_of(asked)`,
  `check_year(readings, asked, fiscal_year, close: date)`, `check_blocks(readings, asked)`,
  `spanish_printed(Decimal) -> str`,
  `judge(reading, asked, *, marks, typed, scale: int, fiscal_year, tagged: (line, year) -> Decimal | None)
  -> Verdict`.

**Rules from the review of this task.** They prevail over the spec where it says otherwise (§4 writes a
leading minus, §5 lets the title give the year of any column), and if the branch that writes this task
(`claude/images-check`) differs from the code below, its names and codes prevail.

- **Year.** In a sum across columns the total's heading names it, or the title if the total names none; the
  title names no other. In a sum of rows the column of the figure names it itself. Otherwise the column of
  the figure names it, or an anchor in that same column proves it. No column of a check, and no row used
  (with years by rows), names another year.
- **Refused outright:** «previous», «prior», «comparative», «N-1» and, in a heading, «current»; halves,
  quarters and forecasts; a date that is not the close of the year.
- **Ratio:** its operands are other rows than the figure's, and no percentages.
- **Sum:** the terms are one block with the total at one end, each with the sign the table prints (no leading
  minus), all different, none zero. A cell that prints no number (a dash, «na», a blank, a zero) is left out,
  and must print none in **both** readings.
- **Anchor:** in a column of a check.
- **Changes:** `∆`, `YoY`, `Diff.`, `Delta`, `Evol.`, «variación» besides those of the spec.

The second table of the case is the good example, as the report prints it (a dash sits between two terms and
the column of the figure names no year), beside the same table stepping over a number and with a column of
2024 (`test_the_real_shape_of_the_minorities_passes` and the two after it).

How the range is found: a sum of n printed numbers closes if it is off by no more than half a unit of the
last printed digit of each one; the figure may then be anything, at its own precision, that keeps it closed.
The range stored is that set (the intersection, if there are several checks), and it must lie within 1 % of
the figure.

- [ ] **Step 1: Write the failing tests**

```python
from datetime import date
from decimal import Decimal

import pytest

from valor.imagecheck import (
    Asked,
    Check,
    check_blocks,
    check_year,
    judge,
    parse_anchor,
    parse_cell_name,
    years_in,
)
from valor.imageread import parse_reading, table_marks
from valor.imagetable import ImageError

COLUMNS = ["Group as reported 2025", "Share of associates", "Non controlling interest", "Combined 2025"]
ROWS = [("Investment properties", ["11,392", "387", "(986)", "10,793"]),
        ("Cash", ["150", "12", "(8)", "154"]),
        ("Net debt", ["(4,000)", "(100)", "8", "(4,092)"])]
SUM = Check("row", "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025")
CELL = ("Investment properties", "Non controlling interest")
ANCHOR = ("Cash", "Group as reported 2025", "cash")
TAGGED = {("cash", 2025): Decimal("150391000"), ("cash", 2024): Decimal("542717000")}
YIELDS = [("Net rents", ["377", "330"]), ("Property", ["10,056", "9,500"]), ("Yield", ["3.75%", "3.28%"])]
RATIO = Check("ratio", "Net rents / Property")
CLOSE = date(2025, 12, 31)
# the second table of the case, as the picture has it: a dash in a column the sum does not name
REAL_COLUMNS = ["Group as reported 2025", "Share of joint venture", "Share of material associates",
                "Non controlling interest", "Combined 2025"]
REAL_ROWS = [("Investment properties", ["11,392", "-", "387", "(986)", "10,793"]),
             ("Cash", ["150", "-", "11", "(23)", "138"])]
REAL_SUM = "Group as reported 2025; Share of material associates; Non controlling interest = Combined 2025"


def reading(rows=ROWS, columns=COLUMNS, title="Balance sheet, December 2025", unit="In million euros"):
    return parse_reading({"title": title, "unit_text": unit, "columns": list(columns), "notes": [],
                          "rows": [{"label": label, "cells": cells} for label, cells in rows]})


def judged(table=None, cell=CELL, checks=(SUM,), anchor=ANCHOR, typed="986", scale=10**6, year=2025,
           tagged=TAGGED):
    table = table or reading()
    want = Asked(cell, tuple(checks), anchor)
    check_year((table, table), want, year, date(year, 12, 31))
    check_blocks((table, table), want)
    return judge(table, want, marks=table_marks(table), typed=Decimal(typed), scale=scale, fiscal_year=year,
                 tagged=lambda line, y: tagged.get((line, y)))


def code(**kwargs) -> str:
    with pytest.raises(ImageError) as refused:
        judged(**kwargs)
    return refused.value.code


def test_the_sum_holds_the_figure_and_says_what_else_it_would_let_through():
    found = judged()
    assert (found.low, found.high) == (Decimal(984), Decimal(988))
    assert found.equations == ("11.392 + 387 − 986 = 10.793",)
    assert found.anchor_value == Decimal("150391000") and found.left_out == ()


def test_a_column_sum_is_one_block_with_the_printed_signs():
    rows = [("Own use", ["11,392"]), ("Include:", [""]), ("Land", ["458"]), ("Works", ["(89)"]),
            ("Gross", ["11,761"])]
    table = reading(rows, ["2025"])
    found = judged(table=table, cell=("Own use", "2025"), typed="11392", anchor=None,
                   checks=[Check("column", "Own use; Land; Works = Gross")])
    assert found.low <= 11392 <= found.high and found.equations == ("11.392 + 458 − 89 = 11.761",)
    assert code(table=table, cell=("Own use", "2025"), typed="11392", anchor=None,
                checks=[Check("column", "Own use; Land; -Works = Gross")]) == "image_check_invalid"


@pytest.mark.parametrize("typed", ["896", "968", "966"])
def test_a_figure_that_is_not_the_cell_is_refused(typed):
    assert code(typed=typed) == "image_value_not_cell"


def test_numbers_that_do_not_add_up_are_refused():
    bad = [(ROWS[0][0], ["11,392", "387", "(986)", "10,800"]), *ROWS[1:]]
    assert code(table=reading(bad)) == "image_check_fails"


def test_rounding_of_the_printed_digits_is_the_only_slack():
    off = [(ROWS[0][0], ["11,392", "387", "(986)", "10,795"]), *ROWS[1:]]  # 2 units: (3 + 1) / 2
    assert judged(table=reading(off)).high == Decimal(986)  # still within, and bounds it from one side
    far = [(ROWS[0][0], ["11,392", "387", "(986)", "10,796"]), *ROWS[1:]]
    assert code(table=reading(far)) == "image_check_fails"


def test_a_check_that_lets_through_more_than_one_per_cent_is_too_weak():
    assert code(cell=("Net debt", "Non controlling interest"), typed="8") == "image_check_too_weak"


def test_the_ratio_bounds_a_percentage():
    table = reading(YIELDS, ["2025", "2024"], "Yields", "")
    found = judged(table=table, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.75", scale=1)
    assert (found.low, found.high) == (Decimal("3.74"), Decimal("3.75"))
    assert found.equations == ("377 / 10.056 = 3,749 %",) and found.anchor_value is None
    assert code(table=table, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.94",
                scale=1) == "image_value_not_cell"
    wrong = reading([YIELDS[0], ("Property", ["9,000", "9,500"]), YIELDS[2]], ["2025", "2024"], "Yields", "")
    assert code(table=wrong, cell=("Yield", "2025"), checks=[RATIO], anchor=None, typed="3.75",
                scale=1) == "image_check_fails"


def test_every_check_must_hold():
    two = [SUM, Check("column", "Investment properties; Cash = Net debt")]
    assert code(checks=two, cell=("Investment properties", "Combined 2025"), typed="10793") \
        == "image_check_fails"


@pytest.mark.parametrize("checks, found", [
    ((), "image_needs_check"),
    ((Check("row", "Non controlling interest = Combined 2025"),), "image_check_invalid"),
    ((Check("row", "Non controlling interest; Non controlling interest = Combined 2025"),),
     "image_check_invalid"),
    ((Check("row", "Share of associates; Non controlling interest = Non controlling interest"),),
     "image_check_invalid"),
    ((Check("row", "Group as reported 2025; Share of associates = Combined 2025"),),
     "image_check_invalid"),  # it steps over the figure
    ((Check("ratio", "Cash / Cash"),), "image_check_invalid"),
])
def test_a_check_must_be_a_check_of_the_figure(checks, found):
    assert code(checks=checks, cell=CELL if checks else ("Investment properties", "Combined 2025")) == found


def test_a_sum_without_the_figure_is_no_check_of_it():
    table = reading([("A", ["500"]), ("B", ["600"]), ("C", ["1,100"]), ("Figure", ["986"])], ["2025"])
    assert code(table=table, cell=("Figure", "2025"), anchor=None,
                checks=[Check("column", "A; B = C")]) == "image_check_not_about_figure"


def test_a_dash_is_no_term():
    rows = [(ROWS[0][0], ["11,392", "-", "(986)", "10,793"]), *ROWS[1:]]
    assert code(table=reading(rows)) == "image_check_term_blank"


def test_a_unit_or_a_mark_glued_to_the_number_never_gives_another_number():
    def nci(cell):
        return reading([(ROWS[0][0], ["11,392", "387", cell, "10,793"]), *ROWS[1:]])

    assert code(table=nci("(986) M€")) == "image_check_term_blank"  # no number: nothing is stripped out
    assert judged(table=nci("(986)²")).value == 986  # a raised mark is a mark, never a digit of 9 862


@pytest.mark.parametrize("change, found", [
    (dict(scale=1000), "image_anchor_differs"),
    (dict(anchor=(CELL[0], CELL[1], "cash")), "image_anchor_is_figure"),
    (dict(anchor=("Cash", "Share of associates", "cash")), "image_anchor_too_short"),
    (dict(tagged={}), "image_anchor_not_tagged"),
    (dict(tagged={("cash", 2025): Decimal("150391000"), ("cash", 2024): Decimal("150000000")}),
     "image_anchor_ambiguous_year"),
])
def test_the_anchor_is_another_cell_that_is_this_year_of_the_accounts(change, found):
    assert code(**change) == found


@pytest.mark.parametrize("heading, title, found", [
    ("2025", "Yields", None), ("FY25", "Yields", None), ("Dec-25", "Yields", None),
    ("31/12/2025", "Yields", None), ("Amount", "Balance at December 2025", "image_year_not_named"),
    ("31 December 2025", "Yields", None), ("December 31, 2025", "Yields", None), ("12/2025", "Yields", None),
    ("2024", "Yields 2025", "image_year_mismatch"), ("FY24", "Yields 2025", "image_year_mismatch"),
    ("Change 2025", "Yields", "image_column_is_change"), ("Amount", "Yields", "image_year_not_named"),
    ("Amount", "December 2025 and 2024", "image_year_not_named"),
    ("2025 vs 2024", "Yields", "image_year_mismatch"), ("31/12/24", "Yields 2025", "image_year_mismatch"),
    ("2025", "Half-year results", "image_year_mismatch"),
])
def test_the_column_is_of_the_year(heading, title, found):
    table = reading([("Yield", ["3.75%"])], [heading], title, "")
    want = Asked(("Yield", heading), (), None)
    if found is None:
        check_year((table, table), want, 2025, CLOSE)
        return
    with pytest.raises(ImageError) as refused:
        check_year((table, table), want, 2025, CLOSE)
    assert refused.value.code == found


@pytest.mark.parametrize("heading", [
    "H1 2025", "2025 H2", "1H25", "Q4 2025", "9M 2025", "6M25", "Half-year 2025", "1S 2025", "2025E",
    "Budget 2025", "Forecast 2025", "30/06/2025", "June 2025", "30 June 2025", "Sep-25", "2025-06-30",
    "Previous", "Prior year 2025", "Comparative", "N-1", "Current",
])
def test_a_part_of_a_year_a_forecast_or_another_date_is_not_the_year(heading):
    table = reading([("Yield", ["3.75%"])], [heading], "Yields 2025", "")
    with pytest.raises(ImageError) as refused:
        check_year((table, table), Asked(("Yield", heading), (), None), 2025, CLOSE)
    assert refused.value.code == "image_year_mismatch"


@pytest.mark.parametrize("heading", ["∆ 2025", "YoY", "Diff. 2025", "Delta", "Evol. 2025", "Variación"])
def test_a_column_of_changes_is_no_figure(heading):
    table = reading([("Yield", ["3.75%"])], [heading], "Yields 2025", "")
    with pytest.raises(ImageError) as refused:
        check_year((table, table), Asked(("Yield", heading), (), None), 2025, CLOSE)
    assert refused.value.code == "image_column_is_change"


def test_without_a_year_in_its_heading_the_anchor_of_that_column_says_it():
    table = reading([("Yield", ["3.75%"]), ("Cash", ["150"])], ["Amount"], "Yields", "")
    anchored = Asked(("Yield", "Amount"), (RATIO,), ("Cash", "Amount", "cash"))
    check_year((table, table), anchored, 2025, CLOSE)


def test_a_year_by_rows_is_looked_at_too():
    table = reading([("Yield 2024", ["3.75%"])], ["2025"], "Yields", "")
    assert code(table=table, cell=("Yield 2024", "2025"), anchor=None, typed="3.75",
                checks=[RATIO]) == "image_year_mismatch"


def test_a_sum_across_columns_of_another_year_is_refused():
    columns = ["Group 2024", "Share", "Non controlling interest", "Combined 2025"]
    want = dict(checks=[Check("row", "Group 2024; Share; Non controlling interest = Combined 2025")],
                anchor=None)
    assert code(table=reading(columns=columns), **want) == "image_year_mismatch"


def real(columns=REAL_COLUMNS, rows=REAL_ROWS, title="December 2025"):
    return reading(rows, columns, title)


def test_the_real_shape_of_the_minorities_passes():
    found = judged(table=real(), checks=[Check("row", REAL_SUM)])
    assert (found.low, found.high) == (Decimal(984), Decimal(988))
    assert found.equations == ("11.392 + 387 − 986 = 10.793",) and found.anchor_value is not None


def test_the_same_table_stepping_over_a_number_is_refused():
    skip = Check("row", "Group as reported 2025; Non controlling interest = Combined 2025")
    assert code(table=real(), checks=[skip]) == "image_check_invalid"


def test_the_same_table_with_a_column_of_2024_is_refused():
    columns = [*REAL_COLUMNS[:2], "Share of material associates 2024", *REAL_COLUMNS[3:]]
    check = Check("row", REAL_SUM.replace("associates", "associates 2024"))
    assert code(table=real(columns), checks=[check]) == "image_year_mismatch"


def test_a_cell_without_a_number_has_none_in_either_reading():
    other = real(rows=[("Investment properties", ["11,392", "5", "387", "(986)", "10,793"]), REAL_ROWS[1]])
    want = Asked(CELL, (Check("row", REAL_SUM),), ANCHOR)
    with pytest.raises(ImageError) as refused:
        check_blocks((real(), other), want)
    assert refused.value.code == "image_check_invalid"


def test_in_a_sum_across_columns_the_total_or_the_title_names_the_year():
    columns = [*REAL_COLUMNS[:4], "Combined"]
    check = Check("row", REAL_SUM.replace("Combined 2025", "Combined"))
    assert judged(table=real(columns), checks=[check]).value == 986
    assert code(table=real(columns, title="Balance sheet"), checks=[check]) == "image_year_not_named"
    assert code(table=real(title="December 2025 against December 2024"),
                checks=[Check("row", REAL_SUM)]) == "image_year_not_named"


def test_in_a_sum_of_rows_the_column_of_the_figure_names_the_year_itself():
    rows = [("Own use", ["986"]), ("Land", ["514"]), ("Gross", ["1,500"]), ("Cash", ["150"])]
    table = reading(rows, ["Amount"])
    assert code(table=table, cell=("Own use", "Amount"), anchor=("Cash", "Amount", "cash"),
                checks=[Check("column", "Own use; Land = Gross")]) == "image_year_not_named"


@pytest.mark.parametrize("check, found", [
    ("Property; Net rents = Total", "image_check_invalid"),  # the total is in the middle
    ("Net rents; Nothing = Total", "image_check_invalid"),  # a term of zero
])
def test_the_total_is_at_an_end_and_no_term_is_zero(check, found):
    rows = [("Net rents", ["377"]), ("Nothing", ["0"]), ("Total", ["377"]), ("Property", ["1"])]
    table = reading(rows, ["2025"])
    assert code(table=table, cell=("Net rents", "2025"), anchor=None, typed="377",
                checks=[Check("column", check)]) == found


@pytest.mark.parametrize("rows, ratio, found", [
    ([("Yield", ["3.75%"]), ("Property", ["10,056"])], "Yield / Property", "image_check_not_about_figure"),
    ([("Yield", ["3.75%"]), ("Rents", ["377%"]), ("Property", ["10,056"])], "Rents / Property",
     "image_check_invalid"),
])
def test_the_operands_of_a_ratio_are_other_rows_and_no_percentages(rows, ratio, found):
    table = reading(rows, ["2025"], "Yields", "")
    assert code(table=table, cell=("Yield", "2025"), checks=[Check("ratio", ratio)], anchor=None,
                typed="3.75", scale=1) == found


def test_the_anchor_is_in_a_column_of_the_check():
    columns = [*REAL_COLUMNS, "Memo"]
    rows = [(label, [*cells, "150"]) for label, cells in REAL_ROWS]
    assert code(table=real(columns, rows), checks=[Check("row", REAL_SUM)],
                anchor=("Cash", "Memo", "cash")) == "image_check_not_about_figure"


def test_years_of_two_digits_are_years_and_days_are_not():
    assert years_in("H1 25") == {2025} and years_in("31.12.25") == {2025}
    assert years_in("December 31, 2025") == {2025} and years_in("10,056") == set()


def test_a_figure_with_two_meanings_needs_the_accounts():
    rows = [("Property", ["1,384"]), ("Land", ["1,000"]), ("Total", ["2,384"])]
    table = reading(rows, ["2025"])
    found = code(table=table, cell=("Property", "2025"), anchor=None, typed="1384",
                 checks=[Check("column", "Property; Land = Total")])
    assert found == "image_figure_two_ways"


def test_the_names_of_the_command_are_two_parts_and_a_line():
    assert parse_cell_name(" a | b ", "--cell") == ("a", "b")
    assert parse_anchor("a|b=cash") == ("a", "b", "cash")
    for text in ("a", "a|b|c", "|b"):
        with pytest.raises(ImageError):
            parse_cell_name(text, "--cell")
    with pytest.raises(ImageError):
        parse_anchor("a|b")
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_check.py`
Expected: the collection fails: `ModuleNotFoundError: No module named 'valor.imagecheck'`.

- [ ] **Step 3: Write the module**

```python
"""The arithmetic that lets a figure read in a picture in (spec, printed images §4 and §5): the table's own
printed numbers must bound it within 1 %, an amount must also be tied to the accounts, and it must be the
figure of the close of the year. Pure: a reading, what the command names, and the tagged accounts."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from valor.imageread import Figure, Reading, cell_at, figure, fold_name, place
from valor.imagetable import ImageError
from valor.pagequote import fold

LIMIT = Decimal("0.01")  # the farthest value the checks let through, over the figure
ANCHOR_DIGITS = 3
HUNDRED = Decimal(100)
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
# a year of two digits: FY25, H1 25, Dec-25, Dec'25, 31/12/25, 31.12.25
SHORT_YEAR = re.compile(
    r"(?i)(?:\bFY\s*'?|\b[HQ][1-4]\s*'?|\b[1-4][HQ]\s*'?|\b\d{1,2}/\d{1,2}/|\b\d{1,2}\.\d{1,2}\."
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|ene|abr|ago|dic)[a-z]*\.?\s*[-'])(\d{2})(?!\d)")
CHANGE = re.compile(r"(?i)[Δ∆]|\b(?:change|chg|var|variation|variance|variación|variacion|vs|versus|yoy|diff"
                    r"|delta|evol|evolution|evolución)\b")
# words that say "not this year" without naming one
EARLIER = re.compile(r"(?i)\b(?:previous|prior|comparative|comparativo|anterior|n\s*-\s*1)\b")
CURRENT = re.compile(r"(?i)\bcurrent\b")  # of a heading only: «Current accounts» is a row
PART_YEAR = re.compile(r"(?i)\b(?:[hqst][1-4]|[1-4][hqst])(?=\b|\d{2}(?!\d))"
                       r"|\b(?:hy|ytd|half|semester|semestre|quarter|trimestre)\b"
                       r"|(?-i:\b[369]M(?=\b|\d{2}))")
FORECAST = re.compile(r"(?i)\b(?:forecast|budget|target|estimate[ds]?|expected|guidance|outlook|previsión|"
                      r"prevision|previsiones|presupuesto|objetivo|estimado|estimada)\b"
                      r"|(?<![\d.,])(?:FY\s*)?(?:20)?\d{2}[EF]\b")
_MONTHS = {"jan": 1, "january": 1, "ene": 1, "enero": 1, "feb": 2, "february": 2, "febrero": 2, "mar": 3,
           "march": 3, "marzo": 3, "apr": 4, "april": 4, "abr": 4, "abril": 4, "may": 5, "mayo": 5, "jun": 6,
           "june": 6, "junio": 6, "jul": 7, "july": 7, "julio": 7, "aug": 8, "august": 8, "ago": 8,
           "agosto": 8, "sep": 9, "sept": 9, "september": 9, "septiembre": 9, "setiembre": 9, "oct": 10,
           "october": 10, "octubre": 10, "nov": 11, "november": 11, "noviembre": 11, "dec": 12,
           "december": 12, "dic": 12, "diciembre": 12}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
# 30 June, 30 de junio
DAY_MONTH = re.compile(rf"(?i)(?<![\d.,])(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+|de\s+)?({_MONTH})\b")
# June 2025, Jun-25, June 30, 2025; a month alone is a word («may»)
MONTH_AFTER = re.compile(rf"(?i)\b({_MONTH})\b\.?(?:\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,|(?=\s+\d{{4}})))?"
                         r"\s*[-'’]?\s*(?:de\s+)?(?:\d{4}|\d{2})\b")
NUMERIC_DAY = re.compile(r"(?<![\d.,/])(\d{1,2})[/.](\d{1,2})[/.](?:\d{4}|\d{2})(?![\d/])")
ISO_DAY = re.compile(r"(?<!\d)\d{4}-(\d{2})-(\d{2})(?!\d)")
NUMERIC_MONTH = re.compile(r"(?<![\d/.])(0?[1-9]|1[0-2])/(?:19|20)\d{2}(?!\d)")


@dataclass(frozen=True)
class Check:
    """``row``: columns of the figure's row add up; ``column``: rows of its column; ``ratio``: two rows of
    its column divide."""

    kind: str
    spec: str


@dataclass(frozen=True)
class Asked:
    """What the command says about the picture: which cell, what checks it, what ties it to the accounts."""

    cell: tuple[str, str]
    checks: tuple[Check, ...]
    anchor: tuple[str, str, str] | None  # row, column, chart line


@dataclass(frozen=True)
class Verdict:
    decimal: str
    value: Decimal  # what the cell prints, without sign
    low: Decimal  # the values of the cell the checks also let through, without sign
    high: Decimal
    equations: tuple[str, ...]  # in Spanish figures, for the footnote
    left_out: tuple[str, ...]  # number cells of the checked row or column that no check uses
    anchor_value: Decimal | None  # the tagged figure the anchor equals


def parse_cell_name(text: str, option: str) -> tuple[str, str]:
    parts = [p.strip() for p in text.split("|")]
    if len(parts) != 2 or not all(parts):
        raise ImageError("usage", f"{option} is '<row label>|<column heading>', not {text!r}")
    return parts[0], parts[1]


def parse_anchor(text: str) -> tuple[str, str, str]:
    name, equals, line = text.rpartition("=")
    if not equals or not line.strip():
        raise ImageError("usage", f"--anchor is '<row>|<column>=<chart line>', not {text!r}")
    return (*parse_cell_name(name, "--anchor"), line.strip())


def _terms(spec: str) -> tuple[list[str], str]:
    sides = spec.split("=")
    if len(sides) != 2 or not all(s.strip() for s in sides):
        raise ImageError("image_check_invalid", f"a sum is '<a>; <b> = <total>', not {spec!r}")
    terms = [part.strip() for part in sides[0].split(";")]
    total = sides[1].strip()
    if any(name.startswith("-") for name in [*terms, total]):
        raise ImageError("image_check_invalid", f"a term enters with the sign the table prints: no leading "
                         f"minus, in {spec!r}")
    names = [fold_name(n)[0] for n in [*terms, total]]
    if len(terms) < 2 or not all(names) or len(set(names)) != len(names):
        raise ImageError("image_check_invalid",
                         f"a sum has at least two terms and a total, all different, not {spec!r}")
    return terms, total


def _ratio(spec: str) -> tuple[str, str]:
    parts = [p.strip() for p in spec.split(" / ")]
    if len(parts) != 2 or not all(parts) or fold_name(parts[0])[0] == fold_name(parts[1])[0]:
        raise ImageError("image_check_invalid", f"a ratio is '<row> / <row>', two rows, not {spec!r}")
    return parts[0], parts[1]


def cells_of(asked: Asked) -> list[tuple[str, str]]:
    """Every cell that counts: the figure, each check and the anchor, as (row, column)."""
    row, column = asked.cell
    out = [asked.cell]
    for check in asked.checks:
        if check.kind == "ratio":
            out += [(name, column) for name in _ratio(check.spec)]
        else:
            terms, total = _terms(check.spec)
            out += [(row, n) if check.kind == "row" else (n, column) for n in [*terms, total]]
    if asked.anchor is not None:
        out.append(asked.anchor[:2])
    return out


def years_in(text: str) -> set[int]:
    said = fold(text)
    return ({int(y) for y in YEAR.findall(said)}
            | {2000 + int(y) for y in SHORT_YEAR.findall(said)})


def _heading(reading: Reading, name: str) -> str:
    """The column as the reading writes it, or the command's own name if the reading has none."""
    return next((c for c in reading.columns if fold_name(c)[0] == fold_name(name)[0]), name)


def _not_the_close(text: str, close: date) -> bool:
    """Whether ``text`` writes a date of another month, or another day, than the close."""
    said = fold(text)
    found = [(_MONTHS[m.lower()], int(d)) for d, m in DAY_MONTH.findall(said)]
    found += [(_MONTHS[m.lower()], int(d) if d else None) for m, d in MONTH_AFTER.findall(said)]
    for one, two in NUMERIC_DAY.findall(said):
        day, month = int(one), int(two)
        found.append((day, month) if month > 12 else (month, day))  # 12/31/2025
    found += [(int(month), int(day)) for month, day in ISO_DAY.findall(said)]
    found += [(int(month), None) for month in NUMERIC_MONTH.findall(said)]
    return any(month != close.month or day not in (None, close.day) for month, day in found)


def _not_of_the_year(text: str, fiscal_year: int, close: date) -> str | None:
    """Why ``text`` cannot head, or name, a figure of the close of ``fiscal_year``."""
    if years_in(text) - {fiscal_year}:
        return "names another year"
    if EARLIER.search(fold(text)):
        return "names an earlier year without saying it"
    if PART_YEAR.search(fold(text)):
        return "names a part of a year"
    if _not_the_close(text, close):
        return f"names another date than the close, {close}"
    return None


def check_year(readings: Sequence[Reading], asked: Asked, fiscal_year: int, close: date) -> None:
    """The figure is of the close of ``fiscal_year``. Its column says which year; in a sum across columns the
    total, or the title if the total names none; in a ratio, or a figure alone, the anchor of that same
    column may say it. No column or row used may name another year, part of a year or date."""
    row, column = asked.cell
    columns, rows, totals, ups = [column], [row], [], False
    for check in asked.checks:
        if check.kind == "row":
            terms, total = _terms(check.spec)
            columns += [*terms, total]
            totals.append(total)
        elif check.kind == "column":
            terms, total = _terms(check.spec)
            rows += [*terms, total]
            ups = True
        else:
            rows += _ratio(check.spec)
    anchored = asked.anchor is not None and fold_name(asked.anchor[1])[0] == fold_name(column)[0]
    if asked.anchor is not None:
        columns.append(asked.anchor[1])
        rows.append(asked.anchor[0])
    for reading in readings:
        heads = {name: _heading(reading, name) for name in columns}
        for heading in heads.values():
            why = _not_of_the_year(heading, fiscal_year, close)
            if why is None and (CURRENT.search(heading) or FORECAST.search(heading)):
                why = "is not the year reported"
            if why is not None:
                raise ImageError("image_year_mismatch", f"the column {heading!r} {why}: the figure is of "
                                 f"fiscal {fiscal_year}")
        for name in rows:
            why = _not_of_the_year(name, fiscal_year, close)
            if why is not None:
                raise ImageError("image_year_mismatch", f"the row {name!r} {why}: the figure is of fiscal "
                                 f"{fiscal_year}")
        heading = heads[column]
        if CHANGE.search(heading):
            raise ImageError("image_column_is_change", f"the column {heading!r} is a change, not a figure")
        if PART_YEAR.search(fold(reading.title)) or FORECAST.search(reading.title) \
                or _not_the_close(reading.title, close):
            raise ImageError("image_year_mismatch", f"the title {reading.title!r} is not of the close of "
                             f"fiscal {fiscal_year}")
        if totals:  # a sum across columns: the total says the year, or the title does
            said = [heads[total] for total in totals]
            named = all(years_in(t) == {fiscal_year} or not years_in(t)
                        and years_in(reading.title) == {fiscal_year} for t in said)
            if years_in(reading.title) - {fiscal_year}:
                named = False
        else:  # a sum of rows leaves the column to say it: the anchor proves only its own cell
            named = years_in(heading) == {fiscal_year} or anchored
        if ups and years_in(heading) != {fiscal_year}:  # a sum of rows: its own column says the year
            named = False
        if not named:
            raise ImageError("image_year_not_named", f"nothing that may says the column {heading!r} is of "
                             f"{fiscal_year}: its own heading, the total of its row or an anchor in it")


def check_blocks(readings: Sequence[Reading], asked: Asked) -> None:
    """The terms of a sum are one block with the total at an end: no cell that prints a number is left out
    between them, in either reading."""
    row, column = asked.cell
    for check in asked.checks:
        if check.kind == "ratio":
            continue
        terms, total = _terms(check.spec)
        across = check.kind == "row"
        for reading in readings:
            at = []
            for name in [*terms, total]:
                found = place(reading, *((row, name) if across else (name, column)))
                if found is None:
                    raise ImageError("image_cell_not_found", f"the readings have no cell for {name!r}")
                at.append(found[1] if across else found[0])
            r, c = place(reading, row, column)
            if at[-1] not in (min(at), max(at)):
                raise ImageError("image_check_invalid", f"the total of {check.spec!r} is at one end of its "
                                 "terms")
            for n in range(min(at), max(at) + 1):
                cell = reading.rows[r].cells[n] if across else reading.rows[n].cells[c]
                if n not in at and not _nothing(cell):
                    name = reading.columns[n] if across else reading.rows[n].label
                    raise ImageError("image_check_invalid", f"the check {check.spec!r} skips {name!r}, which "
                                     "prints a number: the terms are one block")


def _nothing(text: str) -> bool:
    """A cell that adds nothing: a dash, «na», a blank or a zero. ``?`` is a number nobody read."""
    found = figure(text)
    return found.blank or (found.run is not None and not set(found.run) & set("123456789"))


def _half(value: Decimal) -> Decimal:
    """Half a unit of the last printed digit: what rounding may have moved the number."""
    return Decimal(5).scaleb(value.as_tuple().exponent - 1)


def _number(reading: Reading, row: str, column: str, decimal: str) -> tuple[Decimal, Figure]:
    found = figure(cell_at(reading, row, column))
    if found.blank or found.run is None:
        raise ImageError("image_check_term_blank",
                         f"the cell {row!r} | {column!r} prints no number: it is no term of a check")
    value = found.under(decimal)
    if value is None:
        raise ImageError("image_figure_two_ways", f"{found.text!r} is no number with {decimal!r} as the "
                         "decimal mark")
    return value, found


def _round_in(low: Decimal, high: Decimal, unit: Decimal) -> tuple[Decimal, Decimal]:
    """The multiples of ``unit`` in the interval."""
    return ((low / unit).to_integral_value(ROUND_CEILING) * unit,
            (high / unit).to_integral_value(ROUND_FLOOR) * unit)


def spanish_printed(value: Decimal) -> str:
    """A cell as the note writes it: thousands with a point, decimals with a comma, the digits printed."""
    places = max(0, -value.as_tuple().exponent)
    return f"{abs(value):,.{places}f}".translate(str.maketrans(",.", ".,"))


def _sum(reading: Reading, asked: Asked, check: Check, decimal: str) -> tuple[Decimal, Decimal, str]:
    row, column = asked.cell
    terms, total = _terms(check.spec)
    named = [*((1, name) for name in terms), (-1, total)]
    own = fold_name(column if check.kind == "row" else row)[0]
    mine = [n for n, (_, name) in enumerate(named) if fold_name(name)[0] == own]
    if not mine:
        raise ImageError("image_check_not_about_figure",
                         f"the check {check.spec!r} does not use the cell of the figure")
    values = [_number(reading, *((row, name) if check.kind == "row" else (name, column)), decimal)[0]
              for _, name in named]
    if not all(values):
        raise ImageError("image_check_invalid", f"a term that is zero holds nothing, in {check.spec!r}")
    k = mine[0]
    c, target = named[k][0], values[k]
    others = sum(s * v for n, ((s, _), v) in enumerate(zip(named, values, strict=True)) if n != k)
    slack = sum(_half(v) for v in values)
    text = _equation(named, values)
    if abs(others + c * target) > slack:
        raise ImageError("image_check_fails", f"the printed numbers do not add up: {text}")
    centre = -others * c  # c is 1 or -1
    sign = -1 if target < 0 else 1
    low, high = sorted((sign * (centre - slack), sign * (centre + slack)))
    low, high = _round_in(max(low, Decimal(0)), high, _unit(target))
    return low, high, text


def _equation(named: Sequence[tuple[int, str]], values: Sequence[Decimal]) -> str:
    out = ""
    for n, ((sign, _), value) in enumerate(zip(named[:-1], values[:-1], strict=True)):
        below = (sign < 0) != (value < 0)
        if n == 0:
            out = ("−" if below else "") + spanish_printed(value)
        else:
            out += (" − " if below else " + ") + spanish_printed(value)
    return f"{out} = {'−' if values[-1] < 0 else ''}{spanish_printed(values[-1])}"


def _unit(value: Decimal) -> Decimal:
    """One unit of the last printed digit."""
    return Decimal(1).scaleb(value.as_tuple().exponent)


def _divide(reading: Reading, asked: Asked, check: Check, decimal: str) -> tuple[Decimal, Decimal, str]:
    row, column = asked.cell
    names = _ratio(check.spec)
    result, printed = _number(reading, row, column, decimal)
    if not printed.percent and "%" not in f"{row} {column} {reading.unit_text}":
        raise ImageError("image_check_not_about_figure",
                         "a ratio checks a percentage, the cell of the figure")
    if fold_name(row)[0] in [fold_name(name)[0] for name in names]:
        raise ImageError("image_check_not_about_figure", f"the operands of {check.spec!r} are other rows "
                         "than the figure's")
    operands = [_number(reading, name, column, decimal) for name in names]
    if any(found.percent for _, found in operands):
        raise ImageError("image_check_invalid",
                         f"the operands of a ratio are not percentages: {check.spec!r}")
    above, below = (value for value, _ in operands)
    top, bottom = abs(above), abs(below)
    if bottom <= _half(below):
        raise ImageError("image_check_invalid", "a ratio over zero checks nothing")
    least = (top - _half(above)) / (bottom + _half(below)) * HUNDRED
    most = (top + _half(above)) / (bottom - _half(below)) * HUNDRED
    text = (f"{spanish_printed(above)} / {spanish_printed(below)} = "
            f"{spanish_printed((top / bottom * HUNDRED).quantize(_half(result) * 2))} %")
    half = _half(result)
    if least > abs(result) + half or most < abs(result) - half:
        raise ImageError("image_check_fails", f"the printed numbers do not divide to it: {text}")
    low, high = _round_in(least - half, most + half, _unit(result))
    return low, high, text


def _left_out(reading: Reading, asked: Asked) -> tuple[str, ...]:
    used = {(fold_name(r)[0], fold_name(c)[0]) for r, c in cells_of(asked)}
    r, c = place(reading, *asked.cell)
    out = []
    kinds = {check.kind for check in asked.checks}
    if "row" in kinds:
        out += [reading.columns[n] for n, text in enumerate(reading.rows[r].cells)
                if figure(text).run is not None
                and (fold_name(asked.cell[0])[0], fold_name(reading.columns[n])[0]) not in used]
    if kinds - {"row"}:
        out += [x.label for x in reading.rows if figure(x.cells[c]).run is not None
                and (fold_name(x.label)[0], fold_name(asked.cell[1])[0]) not in used]
    return tuple(out)


def _anchor(reading: Reading, asked: Asked, decimal: str, scale: int, fiscal_year: int,
            tagged: Callable[[str, int], Decimal | None]) -> Decimal:
    row, column, line = asked.anchor
    if (fold_name(row)[0], fold_name(column)[0]) == tuple(fold_name(n)[0] for n in asked.cell):
        raise ImageError("image_anchor_is_figure", "the anchor is another cell than the figure's")
    checked = [asked.cell[1]]
    for check in asked.checks:
        if check.kind == "row":
            terms, total = _terms(check.spec)
            checked += [*terms, total]
    if fold_name(column)[0] not in [fold_name(name)[0] for name in checked]:
        raise ImageError("image_check_not_about_figure", f"the anchor is in a column of the check, not in "
                         f"{column!r}")
    value, found = _number(reading, row, column, decimal)
    if found.percent:
        raise ImageError("image_anchor_differs", "the anchor is an amount, not a percentage")
    if len(value.as_tuple().digits) < ANCHOR_DIGITS:
        raise ImageError("image_anchor_too_short", f"the anchor has at least {ANCHOR_DIGITS} digits: a "
                         f"shorter number ({found.text}) equals too many things")
    fact = tagged(line, fiscal_year)
    if fact is None:
        raise ImageError("image_anchor_not_tagged", f"the accounts have no {line} for {fiscal_year}")
    slack = _half(value) * scale
    if abs(abs(value) * scale - abs(fact)) > slack:
        raise ImageError("image_anchor_differs", f"{found.text} at that scale is not the {line} of "
                         f"{fiscal_year} in the accounts ({fact})")
    before = tagged(line, fiscal_year - 1)
    if before is not None and abs(abs(value) * scale - abs(before)) <= slack:
        raise ImageError("image_anchor_ambiguous_year", f"{found.text} is also the {line} of "
                         f"{fiscal_year - 1}: it does not say which year the column is")
    return fact


def _holds(reading: Reading, asked: Asked, decimal: str, scale: int, fiscal_year: int,
           tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """What the checks and the accounts say under one decimal mark, without looking at what was typed."""
    value = abs(_number(reading, *asked.cell, decimal)[0])
    lows, highs, equations = [], [], []
    for check in asked.checks:
        low, high, text = (_divide if check.kind == "ratio" else _sum)(reading, asked, check, decimal)
        lows.append(low)
        highs.append(high)
        equations.append(text)
    low, high = max(lows), min(highs)  # each check that passed holds the value, so they overlap
    anchored = None if asked.anchor is None else _anchor(reading, asked, decimal, scale, fiscal_year, tagged)
    return Verdict(decimal, value, low, high, tuple(equations), _left_out(reading, asked), anchored)


def judge(reading: Reading, asked: Asked, *, marks: Sequence[str], typed: Decimal, scale: int,
          fiscal_year: int, tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """The verdict under the one decimal mark that holds, and why none does otherwise. What was typed never
    chooses between two meanings. ``typed`` is without sign; ``marks`` as ``imageread.table_marks`` of
    both readings."""
    if not asked.checks:
        raise ImageError("image_needs_check", "a figure of a picture needs a check of its table "
                         "(--sum-row, --sum-column or --ratio)")
    if not marks:
        raise ImageError("image_figure_two_ways", "the table prints both marks as the decimal one")
    found, failed = [], []
    for mark in marks:
        try:
            found.append(_holds(reading, asked, mark, scale, fiscal_year, tagged))
        except ImageError as exc:
            failed.append(exc)
    if not found:
        raise failed[0]
    if len({v.value for v in found}) > 1:
        raise ImageError("image_figure_two_ways", "the checks hold with the comma and with the point as the "
                         "decimal mark: tie the figure to the accounts (--anchor)")
    verdict = found[0]
    if typed != verdict.value:
        raise ImageError("image_value_not_cell", f"the cell {asked.cell[0]!r} | {asked.cell[1]!r} prints "
                         f"{cell_at(reading, *asked.cell)!r}, not {typed}")
    if max(typed - verdict.low, verdict.high - typed) > LIMIT * typed:
        raise ImageError("image_check_too_weak", f"the checks also pass with anything from {verdict.low} to "
                         f"{verdict.high}: they must hold the figure within 1 %")
    return verdict
```

- [ ] **Step 4: See them pass**

Run: `PY -m pytest -q tests/test_image_check.py && RUFF check src tests`
Expected: 84 passed, ruff clean.

- [ ] **Step 5: Mutation rows**

```toml
[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if abs(others + c * target) > slack:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "numbers that do not add up pass"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if least > abs(result) + half or most < abs(result) - half:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a percentage that its operands do not give passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "slack = sum(_half(v) for v in values)"
new = "slack = 2 * sum(_half(v) for v in values)"
tests = ["tests/test_image_check.py"]
note = "the tolerance is wider than the rounding"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if max(typed - verdict.low, verdict.high - typed) > LIMIT * typed:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a check that fixes nothing passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if typed != verdict.value:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a figure that is not the cell is recorded"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if len({v.value for v in found}) > 1:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "the typed figure chooses between comma and point"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if not mine:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a sum of other cells checks the figure"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if years_in(text) - {fiscal_year}:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a column of another year is read"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if PART_YEAR.search(fold(text)):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a half or a quarter is read as the year"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if EARLIER.search(fold(text)):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "the previous column is read as the year"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if _not_the_close(text, close):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a figure of another date than the close passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if why is None and (CURRENT.search(heading) or FORECAST.search(heading)):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a forecast column is read"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if PART_YEAR.search(fold(reading.title)) or FORECAST.search(reading.title) \\\n                or _not_the_close(reading.title, close):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a table of a half year passes by its columns"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if years_in(reading.title) - {fiscal_year}:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a sum across columns under a title of two years passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if ups and years_in(heading) != {fiscal_year}:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a sum of rows takes its year from an anchor"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "named = years_in(heading) == {fiscal_year} or anchored"
new = "named = years_in(heading) == {fiscal_year}"
tests = ["tests/test_image_check.py"]
note = "the anchor of the column no longer says the year"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if n not in at and not _nothing(cell):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a sum steps over a number"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "        for reading in readings:\n            at = []"
new = "        for reading in readings[:1]:\n            at = []"
tests = ["tests/test_image_check.py"]
note = "a cell only one reader left blank is stepped over"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if at[-1] not in (min(at), max(at)):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a total in the middle of its terms passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if not all(values):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a term of zero passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if any(name.startswith(\"-\") for name in [*terms, total]):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a term turns its printed sign"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if fold_name(row)[0] in [fold_name(name)[0] for name in names]:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "the figure is an operand of its own ratio"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if any(found.percent for _, found in operands):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a ratio of percentages checks a percentage"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if fold_name(column)[0] not in [fold_name(name)[0] for name in checked]:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "an anchor outside the checked columns ties the figure"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if CHANGE.search(heading):"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a column of changes is read as a figure"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if before is not None and abs(abs(value) * scale - abs(before)) <= slack:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "an anchor that equals both years passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if len(value.as_tuple().digits) < ANCHOR_DIGITS:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "a two-digit anchor passes"

[[mutation]]
task = "img-3"
file = "src/valor/imagecheck.py"
old = "if abs(abs(value) * scale - abs(fact)) > slack:"
new = "if False:"
tests = ["tests/test_image_check.py"]
note = "the scale is never proved"
```

Run: `PY tools/mutate.py --task img-3`
Expected: every row killed.

- [ ] **Step 6: Commit**

```bash
git add src/valor/imagecheck.py tests/test_image_check.py tools/mutations.toml
git commit -m "feat: the arithmetic and the anchor a figure of a picture must pass"
```

---

### Task 4: Record it (`valor printed-measure --readings`)

**Files:**
- Create: `src/valor/imagemeasure.py`, `tests/test_image_measure.py`
- Modify: `src/valor/store.py`, `src/valor/printed.py`, `src/valor/data/printed_measures.toml`,
  `src/valor/cli.py`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`,
  `tests/test_store.py`, `tests/test_parts_record.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: T1 to T3; `printed` (`catalogue`, `Part`, `_value`, `_number`, `_as_printed`, `_write`,
  `check_quotes`, `_check_definition`, `check_on_page`, `BACKS`, `sha256_file`).
- Produces: `MeasureDef.image`, `MeasureDef.image_refuses`; `PrintedMeasure.image: dict | None` (in
  `as_entry()` only when set, without `path` in `company.detail`); migration V14 (column `image`, table
  `image_refusal`);
  `imagemeasure.figure_in_text(pdf, values, label) -> list[int]`, `tagged_in(facts, basis_events,
  currency)`, `asked(cell, sum_rows, sum_columns, ratios, anchor) -> Asked`,
  `judge(measure, one, two, want, *, typed, scale, fiscal_year, close, tagged) -> Verdict` (it calls
  `check_year` and `check_blocks` with both readings; `close` is
  `Grid(facts, basis_events).period_end(fiscal_year)`),
  `add_image_measure(store, *, ..., kind="general", qualifiers=None) -> PrintedMeasure`.
- A record of a bank says `--perimeter` here as it does from the text (`printed._qualified`), and a row of a
  table defines nothing here either (`printed._check_not_a_row`, from `fix/colonial-small`: since `4454b02`
  it takes the parts, `[part]`; if the base does not hold it yet, leave out that line, its test and its
  mutation row).
- The `image` JSON: `page, image, box, pixels_sha256, png_sha256, page_text_sha256, path, readings[{model,
  sha256, reading}], cell, checks[{kind, spec}], anchor{cell, line, fiscal_year, value}|null, close, typed,
  scale, decimal, range, equations, left_out, notes, also_in_text`.
- `--absent`, `--at-most`, `--part`, `--effect`, `--negative` and the `--later*` options do not go with
  `--readings`.

- [ ] **Step 1: Write the failing tests**

```python
import io
import json
from contextlib import redirect_stdout
from decimal import Decimal
from types import SimpleNamespace

import pytest
from image_support import BALANCE, DEFINITION, YIELDS, Sheet, Table, image_pdf, reader
from test_printed import LEI, facts

from valor import cli
from valor.chart import load_ifrs, load_us_gaap
from valor.cli import main
from valor.imagemeasure import figure_in_text
from valor.imagetable import ImageError
from valor.model import Fact, Source, Status
from valor.store import Company, Store

FILLER = "Every figure of this report is made up and stands for no company at all"
PAGES = [Sheet(lines=(DEFINITION, FILLER)), Sheet(lines=("Our yields",), table=YIELDS),
         Sheet(lines=("Balance sheet by scope",), table=BALANCE)]


def cash(year, value):
    return Fact(LEI, "cash", year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(value),
                unit="EUR", currency="EUR")


@pytest.fixture
def world(tmp_path):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    s.upsert_company(Company(company_id=LEI, name="Merlin", ticker="MRL", currency="EUR",
                             accounting_standard="ifrs-full",
                             detail={"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
                                     "mapping_version": load_ifrs(chart)[1].version}))
    s.replace_facts(LEI, Source.ESEF_XBRL, [*facts(), cash(2025, "150391000"), cash(2024, "542717000")])
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, image_pdf(tmp_path / "annual.pdf", PAGES)


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def readers(tmp_path, env, pdf, page, table, one=None, two=None, tag="r"):
    return [str(reader(tmp_path, run, env, pdf, page, f"{tag}-{model}", model, answer or table.reading()))
            for model, answer in (("sonnet", one), ("opus", two))]


SUM = "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025"
CELL = "Investment properties at fair value|Non controlling interest"
ANCHOR = "Cash and cash equivalents|Group as reported 2025=cash"


def minority(pdf, folders, value="986", scale="millions", anchor=ANCHOR, cell=CELL, check=SUM):
    return ["printed-measure", "MRL", "--measure", "minority_property", "--fiscal-year", "2025", "--value",
            value, "--scale", scale, "--pdf", str(pdf), "--page", "3", "--readings", *folders, "--cell", cell,
            "--sum-row", check, *(["--anchor", anchor] if anchor else []), "--reason", "the minorities"]


def niy(pdf, folders, value="3.75", year="2025", cell="Net initial yield|2025"):
    return ["printed-measure", "MRL", "--measure", "net_initial_yield", "--fiscal-year", year, "--value",
            value, "--pdf", str(pdf), "--page", "2", "--readings", *folders, "--cell", cell, "--ratio",
            "Annualised net rents / Grossed up property", "--definition", DEFINITION, "--definition-page",
            "1", "--reason", "the yield, not the topped-up one"]


def test_the_two_figures_are_recorded(world, tmp_path):
    env, pdf = world
    code, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert code == 0, out
    assert out["value"] == "986000000" and out["image"]["range"] == ["984", "988"]
    assert out["image"]["close"] == "2025-12-31"
    assert out["image"]["equations"] == ["11.392 + 387 − 986 = 10.793"]
    code, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS, tag="y")))
    assert code == 0, out
    assert out["value"] == "0.0375" and out["image"]["anchor"] is None
    assert out["image"]["range"] == ["3.74", "3.75"]


@pytest.mark.parametrize("argv, code", [
    (dict(value="896"), "image_value_not_cell"),
    (dict(value="968"), "image_value_not_cell"),
    (dict(value="966"), "image_value_not_cell"),
    (dict(scale="thousands"), "image_anchor_differs"),
    (dict(anchor=None), "image_needs_anchor"),
    (dict(value="8", cell="Net debt|Non controlling interest"), "image_check_too_weak"),
])
def test_refused_for_the_minorities(world, tmp_path, argv, code):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 3, BALANCE)
    status, out = run(env, *minority(pdf, folders, **argv))
    assert (status, out["error"]) == (1, code), out


@pytest.mark.parametrize("argv, code", [
    (dict(value="3.94"), "image_value_not_cell"),
    (dict(value="3.28", cell="Net initial yield|2024"), "image_year_mismatch"),
    (dict(value="3.94", cell="Topped up net initial yield|2025"), "image_row_refused"),
])
def test_refused_for_the_yield(world, tmp_path, argv, code):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 2, YIELDS)
    status, out = run(env, *niy(pdf, folders, **argv))
    assert (status, out["error"]) == (1, code), out


@pytest.mark.parametrize("cell", ["(985)", "(98?)", "986", "(986) [1]"])
def test_one_return_that_differs_records_nothing_and_has_no_second_try(world, tmp_path, cell):
    env, pdf = world
    other = BALANCE.reading(**{"Investment properties at fair value|Non controlling interest": cell})
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, two=other)))
    assert out["error"] == "image_readings_differ", out
    again = readers(tmp_path, env, pdf, 3, BALANCE, tag="again")
    status, out = run(env, *minority(pdf, again))
    assert out["error"] == "image_already_refused", out
    assert run(env, "gaps", "MRL")[1].get("printed_measures") is None


def test_one_model_reading_twice_is_one_reader(world, tmp_path):
    env, pdf = world
    folders = [str(reader(tmp_path, run, env, pdf, 3, f"same-{n}", "sonnet", BALANCE.reading()))
               for n in (1, 2)]
    status, out = run(env, *minority(pdf, folders))
    assert (status, out["error"]) == (1, "image_same_reader"), out


def test_a_negative_percentage_is_no_yield(world, tmp_path):
    env, _ = world
    loss = Table(YIELDS.title, YIELDS.columns,
                 (("Annualised net rents", ("(377)", "330")), *YIELDS.rows[1:2],
                  ("Net initial yield", ("(3.75%)", "3.28%"))))
    pdf = image_pdf(tmp_path / "loss.pdf", [PAGES[0], Sheet(lines=("Our yields",), table=loss)])
    status, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, loss)))
    assert (status, out["error"]) == (1, "image_figure_zero"), out


def test_a_picture_and_a_quotation_exclude_each_other(world, tmp_path):
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)), "--quote", "986")
    assert (status, out["error"]) == (1, "usage"), out


def test_the_figure_printed_as_text_is_taken_from_the_text(world, tmp_path):
    env, _ = world
    printed = "Investment properties of the non controlling interest 986"
    for name, sheet in (("visible", Sheet(lines=(printed,))),
                        ("other", Sheet(lines=("Employees at the year end 986",)))):
        pdf = image_pdf(tmp_path / f"{name}.pdf", [*PAGES, sheet])
        status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, tag=name)))
        if name == "visible":
            assert out["error"] == "figure_in_text", out
        else:
            assert status == 0 and out["image"]["also_in_text"] == [4], out


@pytest.mark.parametrize("hidden", [False, True])
def test_a_picture_with_text_over_it_is_refused(world, tmp_path, hidden):
    env, _ = world
    over = Sheet(table=BALANCE, over=("986 of the minorities",), hidden=hidden)
    pdf = image_pdf(tmp_path / "over.pdf", [over])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == ["image_has_text"]
    status, out = run(env, "image-table", str(pdf), "--page", "1", "--image", "1", "--out",
                      str(tmp_path / "f"))
    assert out["error"] == "image_has_text"


@pytest.mark.parametrize("width, refused", [(90, "image_size_out_of_range"), (500, None)])
def test_only_a_picture_of_a_table_size_is_cut(world, tmp_path, width, refused):
    env, _ = world
    pdf = image_pdf(tmp_path / "size.pdf", [Sheet(table=BALANCE, width=width)])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == [refused], out


@pytest.mark.parametrize("rotate", [0, 90])
def test_the_box_is_the_one_the_reader_sees(world, tmp_path, rotate):
    env, _ = world
    pdf = image_pdf(tmp_path / "rot.pdf", [Sheet(table=BALANCE, over=("986",), rotate=rotate)])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == ["image_has_text"], out
    turned = Sheet(lines=("A heading far from it",), table=BALANCE, rotate=rotate)
    pdf = image_pdf(tmp_path / "rot2.pdf", [turned])
    folder = tmp_path / "f"
    status, out = run(env, "image-table", str(pdf), "--page", "1", "--image", "1", "--out", str(folder))
    assert status == 0, out
    assert [p.name for p in folder.iterdir()] == ["table.png"]
    import pymupdf

    pix = pymupdf.Pixmap(str(folder / "table.png"))
    assert any(pix.samples[i] < 100 for i in range(0, len(pix.samples), pix.n)), "the cut is blank"


def test_a_figure_printed_as_text_elsewhere_is_taken_from_the_text(tmp_path):
    words = ["Investment properties of the minorities: 986 million euros at the close"]
    report = image_pdf(tmp_path / "r.pdf", [Sheet(table=BALANCE), Sheet(lines=words)])
    with pytest.raises(ImageError) as found:
        figure_in_text(report, [Decimal(986)], "Investment properties at fair value")
    assert found.value.code == "figure_in_text"
    other = image_pdf(tmp_path / "o.pdf", [Sheet(table=BALANCE),
                                           Sheet(lines=["We opened 986 parking places this spring"])])
    assert figure_in_text(other, [Decimal(986)], "Investment properties at fair value") == [2]
    assert figure_in_text(other, [Decimal(98)], "Investment properties at fair value") == []  # whole numbers


YIELDS_ES = Table("Rentabilidades EPRA", ("2025", "2024"),
                  (("Rentas netas anualizadas", ("377", "330")), ("Patrimonio bruto", ("10.056", "9.500")),
                   ("Rentabilidad inicial neta", ("3,75%", "3,28%"))))


def test_a_spanish_edition_prints_a_decimal_comma_and_the_value_is_typed_with_a_point(world, tmp_path):
    env, _ = world
    pdf = image_pdf(tmp_path / "es.pdf", [PAGES[0], Sheet(lines=("Our yields",), table=YIELDS_ES)])
    command = niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS_ES), cell="Rentabilidad inicial neta|2025")
    command[command.index("--ratio") + 1] = "Rentas netas anualizadas / Patrimonio bruto"
    status, out = run(env, *command)
    assert status == 0, out
    assert out["value"] == "0.0375" and out["image"]["decimal"] == ","
    assert out["image"]["equations"] == ["377 / 10.056 = 3,749 %"]


def test_a_picture_saved_again_after_a_difference_gets_no_second_try(world, tmp_path):
    env, pdf = world
    other = BALANCE.reading(**{CELL: "(985)"})
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, two=other)))
    assert out["error"] == "image_readings_differ", out
    again = image_pdf(tmp_path / "again.pdf", [*PAGES, Sheet(lines=("One page more",))])
    assert again.read_bytes() != pdf.read_bytes()
    status, out = run(env, *minority(again, readers(tmp_path, env, again, 3, BALANCE, tag="again")))
    assert out["error"] == "image_already_refused", out


def test_a_figure_already_recorded_from_text_leaves_no_picture_behind(world, tmp_path):
    env, pdf = world
    row = "Net initial yield 3.75%"
    text = image_pdf(tmp_path / "text.pdf", [Sheet(lines=(DEFINITION, FILLER, row))])
    status, out = run(env, "printed-measure", "MRL", "--measure", "net_initial_yield", "--fiscal-year",
                      "2025", "--value", "3.75", "--pdf", str(text), "--page", "1", "--quote", row,
                      "--definition", DEFINITION, "--definition-page", "1", "--reason", "the yield")
    assert status == 0, out
    status, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS)))
    assert out["error"] == "printed_measure_exists", out
    assert not list((tmp_path / "data").rglob("*.png"))


def test_a_row_of_a_table_is_no_definition_for_a_picture_either(world, tmp_path):
    env, _ = world
    row = "Net initial yield 4.10 3.90"
    pdf = image_pdf(tmp_path / "row.pdf", [Sheet(lines=(row, FILLER)), *PAGES[1:]])
    command = niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS))
    command[command.index("--definition") + 1] = row
    status, out = run(env, *command)
    assert (status, out["error"]) == (1, "printed_measure_definition_not_text"), out


def test_a_bank_says_its_perimeter_of_a_figure_of_a_picture_too(world, tmp_path, monkeypatch):
    env, pdf = world
    monkeypatch.setattr(cli, "kind_in", lambda company: SimpleNamespace(kind="bank", candidate=None))
    command = minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE))
    status, out = run(env, *command)
    assert (status, out["error"]) == (1, "printed_measure_no_qualifier"), out
    status, out = run(env, *command, "--perimeter", "group")
    assert status == 0, out
    assert out["qualifiers"] == {"perimeter": "group"} and out["image"]["typed"] == "986"
```

```diff
--- a/tests/test_store.py
+++ b/tests/test_store.py
@@ -427,7 +427,7 @@ def test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact
     redefined = {"basis_reading", "basis_reading_event"}  # V13: the name of a perimeter and its index
     assert {n: s for n, s in after_sql.items() if n in before_sql and n not in redefined} == {
         n: s for n, s in before_sql.items() if n not in redefined}  # no other object redefined
-    added = {"group_lender", "group_part", "own_cash", "printed_measure", "share_count"}
+    added = {"group_lender", "group_part", "image_refusal", "own_cash", "printed_measure", "share_count"}
     assert set(after_rows) - set(before_rows) == added  # the only additions
     assert after_rows["share_count"] == []
     assert sorted(f.line_item for f in new.facts("sec:0000320193")) == ["net_income", "revenue"]
```

```diff
--- a/tests/test_skill_contract.py
+++ b/tests/test_skill_contract.py
@@ -630,7 +630,11 @@ def test_the_errors_of_printed_measure_are_the_codes_the_command_can_give():
     from valor.printed import TRANSLATED
 
     raised = set(re.findall(r'PrintedMeasureError\(\s*"([a-z_]+)"', module_text("printed.py")))
-    given = raised | set(TRANSLATED.values()) | {"ambiguous", "not_fetched"}
+    # a figure read in a picture: the codes of its gates, two of them chosen by a variable
+    picture = {c for m in ("imagemeasure.py", "imagecheck.py", "imageread.py")
+               for c in re.findall(r'ImageError\(\s*"([a-z_]+)"', module_text(m))}
+    picture |= {"image_cell_not_percent", "image_cell_not_amount"}
+    given = raised | picture | set(TRANSLATED.values()) | {"ambiguous", "not_fetched"}
     assert set(CONTRACT["commands"]["printed-measure"]["errors"]) == given
 
 
```

```diff
--- a/tests/test_parts_record.py
+++ b/tests/test_parts_record.py
@@ -339,14 +339,15 @@ def test_a_database_at_schema_10_gets_the_two_tables_and_loses_nothing(tmp_path,
     assert new.schema_version == len(store_module.MIGRATIONS)
     after_rows, after_sql = _dump(new.conn)
     assert rows["company"] and rows["fact"] and rows["printed_measure"]
-    # V12 adds printed_measure.qualifiers, NULL on what was there; V13 the name of a perimeter
+    # V12 adds printed_measure.qualifiers and V14 .image, NULL on what was there; V13 the name of a
+    # perimeter
     redefined = {"printed_measure", "basis_reading", "basis_reading_event"}
-    assert after_rows["printed_measure"] == [(*r, None) for r in rows["printed_measure"]]
+    assert after_rows["printed_measure"] == [(*r, None, None) for r in rows["printed_measure"]]
     assert {n: r for n, r in after_rows.items() if n in rows and n not in redefined} == {
         n: r for n, r in rows.items() if n not in redefined}
     assert {n: s for n, s in after_sql.items() if n in sql and n not in redefined} == {
         n: s for n, s in sql.items() if n not in redefined}
-    assert set(after_rows) - set(rows) == {"group_lender", "group_part"}
+    assert set(after_rows) - set(rows) == {"group_lender", "group_part", "image_refusal"}
     assert after_rows["group_part"] == [] and after_rows["group_lender"] == []
     new.close()
 
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_measure.py`
Expected: the collection fails: `ModuleNotFoundError: No module named 'valor.imagemeasure'`.

- [ ] **Step 3: Migration, catalogue and `printed.py`**

```diff
--- a/src/valor/store.py
+++ b/src/valor/store.py
@@ -319,8 +319,18 @@ CREATE UNIQUE INDEX basis_reading_event ON basis_reading (company_id, event,
     WHERE removed_at IS NULL;
 """
 
+# Figures printed as images: what a recorded figure was read from, and the pictures whose two readings
+# disagreed (no second try).
+SCHEMA_V14 = """
+ALTER TABLE printed_measure ADD COLUMN image TEXT;
+CREATE TABLE IF NOT EXISTS image_refusal (
+    company_id TEXT NOT NULL REFERENCES company(company_id), pixels_sha256 TEXT NOT NULL,
+    pdf_sha256 TEXT NOT NULL, page INTEGER NOT NULL, created_at TEXT NOT NULL,
+    PRIMARY KEY (company_id, pixels_sha256));
+"""
+
 MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7,
-                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13]
+                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13, SCHEMA_V14]
 
 
 def _code(value: str | None) -> str | None:
```

```diff
--- a/src/valor/data/printed_measures.toml
+++ b/src/valor/data/printed_measures.toml
@@ -306,6 +306,7 @@ needs_definition = false
 effect = false
 read_by = "table price_discount"
 scope = "investment property at fair value of the non-controlling interests, as printed"
+image = true
 
 [[measure]]
 id = "net_initial_yield"
@@ -316,6 +317,8 @@ needs_definition = true
 effect = false
 read_by = "table price_discount"
 scope = "EPRA net initial yield when there is one; never the topped-up figure"
+image = true
+image_refuses = ["topped up"]
 
 [[measure]]
 id = "diluted_shares"
```

```diff
--- a/src/valor/printed.py
+++ b/src/valor/printed.py
@@ -114,6 +114,8 @@ class MeasureDef:
     choices: dict[str, dict[str, str]] = field(default_factory=dict)  # of a qualifier, in place of its own
     solo: bool = False  # the parent company's figure is accepted: --perimeter solo
     as_of_close: bool = False  # --as-of is the close of the fiscal year
+    image: bool = False  # it may be read in a picture (``imagemeasure``)
+    image_refuses: tuple[str, ...] = ()  # words of a row label that make it another figure
 
 
 @dataclass(frozen=True)
@@ -259,6 +261,7 @@ class PrintedMeasure:
     removed_at: str | None = None
     at_most: Decimal | None = None  # in units of the currency; the value is then 0
     qualifiers: dict[str, str] | None = None
+    image: dict | None = None  # how it was read in a picture; None: from the text
 
     @property
     def active(self) -> bool:
@@ -276,7 +279,9 @@ class PrintedMeasure:
                 "holders": self.holders, "later": later, "pdf_sha256": self.pdf_sha256,
                 "pdf_path": self.pdf_path, "reason": self.reason,
                 **({} if self.at_most is None else {"at_most": format(self.at_most, "f")}),
-                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {})}
+                **({"qualifiers": dict(self.qualifiers)} if self.qualifiers else {}),
+                # only when there is one: an entry from the text keeps every byte
+                **({} if self.image is None else {"image": self.image})}
 
 
 CHECK_TOLERANCE = Decimal("0.005")
@@ -314,6 +319,8 @@ def with_printed(company: Company, rows: Sequence[PrintedMeasure]) -> Company:
     for row in rows:
         entry = row.as_entry()
         del entry["pdf_path"]
+        if image := entry.get("image"):
+            entry["image"] = {k: v for k, v in image.items() if k != "path"}
         years.setdefault(str(row.fiscal_year), {})[row.measure] = entry
     return replace(company, detail={**(company.detail or {}), "printed_measures": years})
 
@@ -883,7 +890,7 @@ def _check_store(store: Store, company_id: str, measure: str, fiscal_year: int,
 
 def _write(store: Store, row: tuple, tail: tuple[str, str], *, pdf: Path, today: date, url: str | None,
            published: str | None, folder: Path | None, companies: set[str],
-           report: dict[str, str] | None) -> PrintedMeasure:
+           report: dict[str, str] | None, image: str | None = None) -> PrintedMeasure:
     """The row and, with ``url``, the PDF as a document; on a refusal no file this call wrote remains."""
     company_id, measure, fiscal_year, value = row[:4]
     digest = sha256_file(pdf)
@@ -905,9 +912,10 @@ def _write(store: Store, row: tuple, tail: tuple[str, str], *, pdf: Path, today:
                 cur = db.execute(
                     """INSERT INTO printed_measure (company_id, measure, fiscal_year, value, effect,
                            currency, printed, quotes, definition, definition_page, basis, appraiser,
-                           holders, later, at_most, qualifiers, pdf_sha256, pdf_path, reason, created_at)
-                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
-                    (*row, digest, str(pdf.resolve()), *tail))
+                           holders, later, at_most, qualifiers, pdf_sha256, pdf_path, reason, created_at,
+                           image)
+                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
+                    (*row, digest, str(pdf.resolve()), *tail, image))
         except sqlite3.IntegrityError as exc:
             raise PrintedMeasureError("printed_measure_exists",
                                       f"there is already a {measure} in force for {fiscal_year}") from exc
@@ -935,7 +943,8 @@ def _row(row: sqlite3.Row) -> PrintedMeasure:
         "printed": tuple(Part(**p) for p in json.loads(data["printed"])),
         "quotes": tuple(json.loads(data["quotes"])), "later": later,
         "at_most": None if data.get("at_most") is None else Decimal(data["at_most"]),
-        "qualifiers": None if data.get("qualifiers") is None else json.loads(data["qualifiers"])})
+        "qualifiers": None if data.get("qualifiers") is None else json.loads(data["qualifiers"]),
+        "image": None if data.get("image") is None else json.loads(data["image"])})
 
 
 def _get(store: Store, ident: int) -> PrintedMeasure:
```

`claude/base` holds V12 and V13. If another branch has taken V14 by then, this is the next number.

- [ ] **Step 4: Write `imagemeasure.py`** (T7 adds `recheck` to it)

```python
"""A measure read in a picture of the report (spec, printed images §6): the picture the engine cuts, the two
blind returns, the gate (``imagecheck``), the row of ``printed_measure`` and the same checks again, later,
with no network and no model. The engine never reads what the picture says."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor import imagecheck, imageread, imagetable, printed
from valor.calc import Grid
from valor.imagecheck import Asked, Check, Verdict
from valor.imagereturn import MODELS, RETURNED
from valor.imagetable import TABLE, Cut, ImageError
from valor.model import Fact
from valor.owncash import SCALES
from valor.pagequote import figure_runs, fold, grouped_row
from valor.pdf import text as pdf_text
from valor.store import Store

LABEL_LETTERS = 4  # a word of the label this long ties a row of text to it


def label_words(label: str) -> set[str]:
    words = "".join(c if c.isalnum() else " " for c in fold(label).casefold()).split()
    return {w for w in words if len(w) >= LABEL_LETTERS and not w.isdigit()}


def figure_in_text(pdf: Path, values: Iterable[Decimal], label: str) -> list[int]:
    """The pages whose text prints one of ``values`` as a whole number. A row that also shares a word of
    the label is the figure itself, printed as text: it refuses, and the normal command takes it."""
    wanted, words = set(values), label_words(label)
    also: list[int] = []
    for page in range(1, pdf_text.page_count(pdf) + 1):
        for row in pdf_text.rows(pdf, page):
            said = fold(grouped_row(row))
            if not any(wanted & found for _, _, found in figure_runs(said)):
                continue
            if words & label_words(said):
                raise ImageError("figure_in_text",
                                 f"page {page} prints the figure as text ({row.text!r}): record it from "
                                 "the text (--quote)")
            if page not in also:
                also.append(page)
    return also


@dataclass(frozen=True)
class Returned:
    model: str
    answer: dict[str, Any]  # as the reader gave it
    reading: imageread.Reading
    png_sha256: str

    def stored(self) -> dict[str, Any]:
        return {"model": self.model, "sha256": imageread.reading_sha256(self.answer), "reading": self.answer}


def _returned(folder: Path) -> Returned:
    try:
        png = (folder / TABLE).read_bytes()
        saved = json.loads((folder / RETURNED).read_text(encoding="utf-8"))
        model, answer = saved["model"], saved["reading"]
    except (OSError, ValueError, KeyError, TypeError):
        raise ImageError("image_return_not_a_folder",
                         f"{folder} holds no picture and return (`valor image-return`)") from None
    return Returned(model, answer, imageread.parse_reading(answer), hashlib.sha256(png).hexdigest())


def _which(pdf: Path, page: int, digest: str) -> Cut:
    """The picture of the page whose cut is the one the readers had."""
    for picture in imagetable.page_pictures(pdf, page):
        if picture.refused is None:
            found = imagetable.cut(pdf, page, picture.number)
            if hashlib.sha256(found.png).hexdigest() == digest:
                return found
    raise ImageError("image_not_of_this_page",
                     f"the readers' picture is none that page {page} of this PDF gives now: cut it again")


def tagged_in(facts: Sequence[Fact], basis_events: Sequence[Any],
              currency: str | None) -> Callable[[str, int], Decimal | None]:
    grid = Grid(list(facts), basis_events)

    def tagged(line: str, year: int) -> Decimal | None:
        try:
            found = grid.v(line, year)
        except KeyError:
            raise ImageError("image_anchor_line_unknown", f"no chart line {line!r}") from None
        return found.value

    return tagged


def asked(cell: str, sum_rows: Sequence[str], sum_columns: Sequence[str], ratios: Sequence[str],
          anchor: str | None) -> Asked:
    checks = (*(Check("row", s) for s in sum_rows), *(Check("column", s) for s in sum_columns),
              *(Check("ratio", s) for s in ratios))
    return Asked(imagecheck.parse_cell_name(cell, "--cell"), checks,
                 None if anchor is None else imagecheck.parse_anchor(anchor))


def judge(measure: printed.MeasureDef, one: imageread.Reading, two: imageread.Reading, want: Asked, *,
          typed: Decimal, scale: int, fiscal_year: int,
          close: date, tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """Every gate that needs only the two readings, the names and the accounts: the one the record passes
    and the one it is checked against again."""
    imageread.compare(one, two, imagecheck.cells_of(want))
    row = imageread.fold_name(want.cell[0])[0]
    for word in measure.image_refuses:
        if imageread.fold_name(word)[0] in row:
            raise ImageError("image_row_refused", f"{measure.id} is never the row {want.cell[0]!r}")
    text = imageread.cell_at(one, *want.cell)
    if measure.unit == "fraction" and imageread.figure(text).negative:
        raise ImageError("image_figure_zero", "a zero or negative figure is not read in a picture")
    percent = imageread.figure(text).percent or any(
        "%" in said for said in (*want.cell, one.unit_text))
    if (measure.unit == "fraction") != percent:
        code = "image_cell_not_percent" if measure.unit == "fraction" else "image_cell_not_amount"
        raise ImageError(code, f"{measure.id} and the cell {text!r} are not the same kind of figure")
    imagecheck.check_year((one, two), want, fiscal_year, close)
    imagecheck.check_blocks((one, two), want)
    if measure.unit == "money" and want.anchor is None:
        raise ImageError("image_needs_anchor", "an amount needs --anchor: a cell of the same picture that "
                         "is a tagged figure of the year, which proves the scale")
    marks = [m for m in imageread.table_marks(one) if m in imageread.table_marks(two)]
    return imagecheck.judge(one, want, marks=marks, typed=typed, scale=scale, fiscal_year=fiscal_year,
                            tagged=tagged)


def _refused(store: Store, company_id: str, pixels: str) -> bool:
    """These pixels were read twice and the readings differed: the same picture, however the PDF was saved."""
    return store.conn.execute("SELECT 1 FROM image_refusal WHERE company_id = ? AND pixels_sha256 = ?",
                              (company_id, pixels)).fetchone() is not None


def add_image_measure(
        store: Store, *, company_id: str, measure: str, fiscal_year: int, pdf: Path, page: int,
        value: str, scale: str | None, readings: Sequence[Path], cell: str, sum_rows: Sequence[str],
        sum_columns: Sequence[str], ratios: Sequence[str], anchor: str | None, reason: str,
        facts: Sequence[Fact], today: date, reporting_currency: str | None, images: Path,
        definition: str | None = None, definition_page: int | None = None, currency: str | None = None,
        basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
        published: str | None = None, folder: Path | None = None, own_companies: Sequence[str] = (),
        report: dict[str, str] | None = None, kind: str = "general",
        qualifiers: Mapping[str, str] | None = None) -> printed.PrintedMeasure:
    """Record a figure read in a picture, after every gate; nothing is written if one fails, but that the
    two readings of a picture differed."""
    found = printed.catalogue().get(measure)
    if found is None or not found.image:
        allowed = ", ".join(m.id for m in printed.catalogue().values() if m.image)
        raise ImageError("image_measure_not_open", f"a picture is read only for {allowed}")
    if not reason.strip():
        raise ImageError("usage", "a printed measure needs a justification (--reason)")
    printed._check_typed_text("--reason", reason)
    printed._check_typed_text("--definition", definition)
    money = found.unit == "money"
    if money and scale not in SCALES:
        raise ImageError("usage", f"--scale is one of {', '.join(SCALES)}, not {scale!r}")
    if not money and scale not in (None, "units"):
        raise ImageError("usage", f"{measure} is typed as printed: it takes no --scale")
    if (definition is None) != (definition_page is None):
        raise ImageError("usage", "--definition and --definition-page go together")
    if found.needs_definition and definition is None:
        raise printed.PrintedMeasureError("printed_measure_no_definition",
                                          f"{measure} needs the definition the company prints in its text "
                                          "(--definition, --definition-page)")
    stored_currency = None
    if money:
        stored_currency = currency or reporting_currency
        if reporting_currency is None or stored_currency != reporting_currency:
            raise printed.PrintedMeasureError("printed_measure_currency",
                                              f"the company reports in {reporting_currency}, not "
                                              f"{stored_currency}")
    elif currency is not None:
        raise ImageError("usage", "--currency is of money")
    if len(readings) != 2 or readings[0].resolve() == readings[1].resolve():
        raise ImageError("image_same_reader", "--readings takes the folders of two readers")
    one, two = (_returned(f) for f in readings)
    if {one.model, two.model} != set(MODELS):
        raise ImageError("image_same_reader", f"one reader is {MODELS[0]} and the other {MODELS[1]}")
    if one.png_sha256 != two.png_sha256:
        raise ImageError("image_not_of_this_page", "the two readers did not have the same picture")
    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise printed.PrintedMeasureError("printed_measure_unknown_company", f"no company {company_id!r}")
    grid = Grid(list(facts), basis_events)
    if fiscal_year not in grid.years:
        raise printed.PrintedMeasureError("printed_measure_year_not_stored",
                                          f"fiscal year {fiscal_year} is not stored for this company")
    close = date.fromisoformat(grid.period_end(fiscal_year))  # the filer's own balance sheet date
    said = printed._qualified(found, kind, qualifiers or {})
    want = asked(cell, sum_rows, sum_columns, ratios, anchor)
    part = printed.Part(value, page, scale if money else None)
    with printed._as_printed():
        total = printed._value(found, [part])
        typed = printed._number(value, found)
    if total <= 0:
        raise ImageError("image_figure_zero", "a zero or negative figure is not read in a picture")
    taken = _which(pdf, page, one.png_sha256)
    digest = printed.sha256_file(pdf)
    if _refused(store, company_id, taken.pixels_sha256):
        raise ImageError("image_already_refused", "the two readings of this picture differed before: no "
                         "second try (the figure goes to «Lo que no sé»)")
    try:
        verdict = judge(found, one.reading, two.reading, want, typed=typed,
                        scale=SCALES[scale] if money else 1, fiscal_year=fiscal_year, close=close,
                        tagged=tagged_in(facts, basis_events, reporting_currency))
    except ImageError as exc:
        if exc.code == "image_readings_differ":
            with store.transaction() as db:
                db.execute("INSERT OR IGNORE INTO image_refusal VALUES (?,?,?,?,?)",
                           (company_id, taken.pixels_sha256, digest, page,
                            (now or datetime.now()).isoformat(timespec="seconds")))
        raise
    text = imageread.cell_at(one.reading, *want.cell)
    also = figure_in_text(pdf, imageread.figure(text).meanings(), want.cell[0])
    if definition is not None:
        with printed._as_printed():
            printed.check_quotes([definition], printed.BACKS)
            printed._check_definition(definition, [], [value])
            printed.check_on_page(pdf, definition_page, [definition], printed.BACKS)
            printed._check_not_a_row(pdf, definition, definition_page, [part])

    target = images / f"{hashlib.sha256(taken.png).hexdigest()}.png"
    notes = list(one.reading.notes)
    notes += [n for n in two.reading.notes
              if imageread.fold_name(n)[0] not in {imageread.fold_name(x)[0] for x in notes}]
    image = {
        "page": page, "image": taken.picture.number, "box": list(taken.picture.box),
        "pixels_sha256": taken.pixels_sha256, "png_sha256": one.png_sha256,
        "page_text_sha256": taken.page_text_sha256, "path": str(target.resolve()),
        "readings": [one.stored(), two.stored()], "cell": list(want.cell),
        "checks": [{"kind": c.kind, "spec": c.spec} for c in want.checks],
        "anchor": None if want.anchor is None else {
            "cell": list(want.anchor[:2]), "line": want.anchor[2], "fiscal_year": fiscal_year,
            "value": format(verdict.anchor_value, "f")},
        "close": close.isoformat(), "typed": value, "scale": scale if money else None,
        "decimal": verdict.decimal,
        "range": [format(verdict.low, "f"), format(verdict.high, "f")],
        "equations": list(verdict.equations), "left_out": list(verdict.left_out), "notes": notes,
        "also_in_text": also}
    row = (company_id, measure, fiscal_year, format(total, "f"), None, stored_currency,
           json.dumps([asdict(part)]), "[]",
           None if definition is None else " ".join(definition.split()), definition_page, None, None, None,
           None, None, json.dumps(said, ensure_ascii=False) if said else None)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    fresh = not target.exists()
    images.mkdir(parents=True, exist_ok=True)
    if fresh:
        part_file = target.with_suffix(".tmp")
        part_file.write_bytes(taken.png)
        os.replace(part_file, target)
    try:
        return printed._write(store, row, (reason.strip(), stamp), pdf=pdf, today=today, url=url,
                              published=published, folder=folder,
                              companies={company_id, *own_companies}, report=report,
                              image=json.dumps(image, ensure_ascii=False))
    except BaseException:
        if fresh:
            target.unlink(missing_ok=True)
        raise
```

- [ ] **Step 5: The command and its contract**

```diff
--- a/src/valor/cli.py
+++ b/src/valor/cli.py
@@ -47,6 +47,7 @@ from valor.ffochecks import entry_warnings
 from valor.gleif import GleifClient, GleifError
 from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
 from valor.identifiers import is_isin, is_lei
+from valor.imagemeasure import add_image_measure
 from valor.imagereturn import save_return
 from valor.imagetable import ImageError, page_pictures, scratch
 from valor.interrogation import (
@@ -1232,6 +1233,14 @@ PRINTED_OPTIONS = ("measure", "fiscal_year", "value", "at_most", "scale", "page"
                    "reason", "definition", "definition_page", "basis", "appraiser", "holders", "later",
                    "later_quote", "later_page", "later_until", "negative", "absent")
 
+# the options of ``printed-measure`` that only a figure read in a picture takes
+IMAGE_OPTIONS = ("readings", "cell", "sum_row", "sum_column", "ratio", "anchor")
+IMAGE_SHARED = ("measure", "fiscal_year", "value", "scale", "page", "currency", "reason", "definition",
+                "definition_page")
+# what a figure read in a picture cannot take
+NOT_OF_AN_IMAGE = ("at_most", "effect", "basis", "appraiser", "holders", "later", "later_quote",
+                   "later_page", "later_until", "negative", "absent")
+
 
 def cmd_image_table(ctx: Context, args: argparse.Namespace) -> None:
     """The pictures of a page and, with ``--image`` and ``--out``, the folder one blind reader gets."""
@@ -1274,8 +1283,14 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
             _emit({**removed.as_entry(), "removed_at": removed.removed_at,
                    "next": "removed; the next `valor metrics` or `valor report-tables` no longer uses it"})
             return
-        needed = (args.measure, args.fiscal_year, args.pdf, args.quote, args.reason)
-        if len(rest) != 1 or any(v is None for v in needed):
+        image = {name: getattr(args, name) for name in IMAGE_OPTIONS}
+        read = args.readings is not None
+        # a figure of a picture has --readings in place of --quote, and none of what only the text gives
+        wanted = (args.cell,) if read else (args.quote,)
+        refused = ((args.quote, args.part, *(given[n] for n in NOT_OF_AN_IMAGE)) if read
+                   else image.values())
+        needed = (args.measure, args.fiscal_year, args.pdf, args.reason, *wanted)
+        if len(rest) != 1 or any(v is None for v in needed) or any(v is not None for v in refused):
             raise CliError("usage", PRINTED_USAGE)
         company = _resolve_stored(ctx, rest[0])
         today = market.now().astimezone(market.EXCHANGE_TZ).date()
@@ -1287,14 +1302,26 @@ def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
             currency = other.currency or currency  # the analysis reads the other source: its currency
         report: dict[str, str] = {}
         kind = kind_in(company)
-        created = add_printed_measure(
-            ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
-            parts=args.part or (), facts=_facts(ctx, company), today=today, reporting_currency=currency,
-            basis_events=detail.get("basis_events", ()), url=url, published=published,
-            own_companies=[other.company_id] if other is not None else [],
-            folder=ctx.config.docs_dir / "pdf", report=report,
-            kind=kinds.record_kind(kind.kind, kind.candidate), qualifiers=answers, **given)
-    except PrintedMeasureError as exc:
+        if read:
+            record = kinds.record_kind(kind.kind, kind.candidate)
+            created = add_image_measure(
+                ctx.store, company_id=company.company_id, pdf=Path(args.pdf), facts=_facts(ctx, company),
+                today=today, reporting_currency=currency, url=url, published=published,
+                basis_events=detail.get("basis_events", ()), folder=ctx.config.docs_dir / "pdf",
+                own_companies=[other.company_id] if other is not None else [], report=report,
+                images=ctx.config.data_dir / "images", readings=[Path(p) for p in args.readings],
+                cell=args.cell, sum_rows=args.sum_row or (), sum_columns=args.sum_column or (),
+                ratios=args.ratio or (), anchor=args.anchor, kind=record, qualifiers=answers,
+                **{n: given[n] for n in IMAGE_SHARED})
+        else:
+            created = add_printed_measure(
+                ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
+                parts=args.part or (), facts=_facts(ctx, company), today=today, reporting_currency=currency,
+                basis_events=detail.get("basis_events", ()), url=url, published=published,
+                own_companies=[other.company_id] if other is not None else [],
+                folder=ctx.config.docs_dir / "pdf", report=report,
+                kind=kinds.record_kind(kind.kind, kind.candidate), qualifiers=answers, **given)
+    except (PrintedMeasureError, ImageError, TextError) as exc:
         raise CliError(exc.code, str(exc)) from exc
     name = company.ticker or company.company_id
     g = Grid(_facts(ctx, company), raw=detail.get("real_estate"))
@@ -2803,6 +2830,15 @@ def build_parser() -> argparse.ArgumentParser:
     s.add_argument("--later-until", type=int, help="the year it now falls due")
     s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
     s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
+    s.add_argument("--readings", nargs=2, help="the folders of the two blind readers of a picture, in place "
+                                               "of --quote")
+    s.add_argument("--cell", help="'<row label>|<column heading>' of the figure in the picture")
+    s.add_argument("--sum-row", action="append", help="'<column>; <column> = <column>' of the figure's row; "
+                                                      "a leading - subtracts")
+    s.add_argument("--sum-column", action="append", help="'<row>; <row> = <row>' of the figure's column")
+    s.add_argument("--ratio", action="append", help="'<row> / <row>' of the figure's column")
+    s.add_argument("--anchor", help="'<row>|<column>=<chart line>': a cell that is a tagged figure of the "
+                                    "year")
     s.set_defaults(func=cmd_printed_measure)
     s = sub.add_parser("image-table", help="list the pictures of a page, or cut one for a blind reader")
     s.add_argument("pdf", help="the filed document")
```

```diff
--- a/plugin/skills/value-analyst/contract.toml
+++ b/plugin/skills/value-analyst/contract.toml
@@ -67,8 +67,9 @@ modules = ["owncash.py"]
 reads = ["id", "next"]
 # only when the page and the tagged accounts disagree, a term of the FFO looks wrong or a minus was not read
 optional_reads = ["checks", "warnings"]
-errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_no_qualifier", "perimeter_not_group", "printed_measure_as_of_not_close", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched"]
-modules = ["printed.py"]
+errors = ["printed_measure_unknown", "printed_measure_unknown_company", "printed_measure_year_not_stored", "printed_measure_year_not_quoted", "printed_measure_out_of_range", "printed_measure_negative", "printed_measure_currency", "per_share_currency_later", "printed_measure_later_exceeds", "printed_measure_later_too_soon", "printed_measure_no_definition", "printed_measure_no_qualifier", "perimeter_not_group", "printed_measure_as_of_not_close", "printed_measure_definition_not_text", "due_exceeds_total", "printed_measure_exists", "printed_measure_not_found", "printed_measure_backs_share_count", "printed_measure_no_folder", "printed_measure_pdf_of_another_company", "printed_measure_document_conflict", "printed_measure_pdf_unreadable", "printed_measure_no_text_layer", "printed_measure_quote_not_on_page", "printed_measure_figure_not_quoted", "usage", "ambiguous", "not_fetched",
+          "image_measure_not_open", "image_same_reader", "image_not_of_this_page", "image_figure_zero", "image_already_refused", "image_readings_differ", "image_cell_not_found", "image_cell_ambiguous", "image_row_refused", "image_cell_not_percent", "image_cell_not_amount", "image_year_mismatch", "image_column_is_change", "image_year_not_named", "image_needs_anchor", "image_needs_check", "image_check_invalid", "image_check_term_blank", "image_check_not_about_figure", "image_check_fails", "image_check_too_weak", "image_figure_two_ways", "image_value_not_cell", "image_anchor_is_figure", "image_anchor_differs", "image_anchor_too_short", "image_anchor_not_tagged", "image_anchor_ambiguous_year", "image_anchor_line_unknown", "image_reading_invalid", "image_return_not_a_folder", "figure_in_text"]
+modules = ["printed.py", "imagemeasure.py", "imagecheck.py", "imageread.py"]
 
 [commands.image-table]
 reads = ["page", "pictures", "pictures.refused", "folder", "png_sha256"]
```

- [ ] **Step 6: Point the row the migration moved**

In `tools/mutations.toml`, row `sotp-5` of `src/valor/store.py`: replace

```toml
old = "SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13]"
new = "SCHEMA_V10, SCHEMA_V12, SCHEMA_V13]"
```

with

```toml
old = "SCHEMA_V10, SCHEMA_V11, SCHEMA_V12, SCHEMA_V13,"
new = "SCHEMA_V10, SCHEMA_V12, SCHEMA_V13,"
```

- [ ] **Step 7: See them pass**

Run: `PY -m pytest -q tests/test_image_measure.py tests/test_parts_record.py tests/test_skill_contract.py tests/test_store*.py tests/test_printed.py tests/test_printed_cli.py && RUFF check src tests`
Expected: 750 passed, ruff clean.

- [ ] **Step 8: Mutation rows**

```toml
[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "fiscal_year=fiscal_year, close=close,"
new = "fiscal_year=fiscal_year, close=date(fiscal_year, 6, 30),"
tests = ["tests/test_image_measure.py"]
note = "the close is not the one of the accounts"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if imageread.fold_name(word)[0] in row:"
new = "if False:"
tests = ["tests/test_image_measure.py"]
note = "the topped-up row is recorded as the plain yield"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if measure.unit == \"money\" and want.anchor is None:"
new = "if False:"
tests = ["tests/test_image_measure.py"]
note = "an amount with no anchor is recorded"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if _refused(store, company_id, taken.pixels_sha256):"
new = "if False:"
tests = ["tests/test_image_measure.py"]
note = "a second try after two readings differed"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if {one.model, two.model} != set(MODELS):"
new = "if False:"
tests = ["tests/test_image_measure.py"]
note = "one model reads twice"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if words & label_words(said):"
new = "if False:"
tests = ["tests/test_image_measure.py", "tests/test_image_table.py"]
note = "a figure printed as text is read from the picture"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "if measure.unit == \"fraction\" and imageread.figure(text).negative:"
new = "if False:"
tests = ["tests/test_image_measure.py"]
note = "a negative percentage is recorded as a yield"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "        if fresh:\n            target.unlink(missing_ok=True)"
new = "        if False:\n            target.unlink(missing_ok=True)"
tests = ["tests/test_image_measure.py"]
note = "a refused record leaves its picture in the data folder"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "said = printed._qualified(found, kind, qualifiers or {})"
new = "said = {}"
tests = ["tests/test_image_measure.py"]
note = "a bank records a picture without its perimeter"

[[mutation]]
task = "img-4"
file = "src/valor/imagemeasure.py"
old = "            printed._check_not_a_row(pdf, definition, definition_page, [part])"
new = "            pass"
tests = ["tests/test_image_measure.py"]
note = "a row of a table defines a figure of a picture"
```

Run: `PY tools/mutate.py --task img-4 && PY tools/mutate.py --task sotp-5`
Expected: every row killed.

- [ ] **Step 9: Commit**

```bash
git add src/valor/imagemeasure.py src/valor/store.py src/valor/printed.py \
  src/valor/data/printed_measures.toml src/valor/cli.py plugin/skills/value-analyst/contract.toml \
  tests/test_image_measure.py tests/test_skill_contract.py tests/test_store.py tests/test_parts_record.py \
  tools/mutations.toml
git commit -m "feat: record a figure read in a picture"
```

---

### Task 5: The mark `I`

**Files:**
- Create: `tests/test_image_marks.py`
- Modify: `src/valor/model.py`, `src/valor/marks.py`, `src/valor/delivery.py`, `src/valor/printrefs.py`,
  `src/valor/pdfreport.py`, `src/valor/pdfcheck.py`, `tests/test_labels.py`, `tests/test_marks.py`,
  `tests/test_model.py`, `tools/mutations.toml`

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

```diff
--- a/tests/test_model.py
+++ b/tests/test_model.py
@@ -10,7 +10,7 @@ from valor.model import INSUFFICIENT_HISTORY, NULL_STATUSES, Fact, Flag, Source,
 def test_flags_are_the_ones_the_spec_names():
     assert {str(f) for f in Flag} == {
         "estimate", "judgement", "carve_out", "interim", "restated", "basis_break",
-        "not_in_latest_presentation"}
+        "not_in_latest_presentation", "image"}
 
 
 def _fact(**kw):
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_marks.py tests/test_labels.py tests/test_marks.py tests/test_model.py`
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

Run: `PY -m pytest -q tests/test_image_marks.py tests/test_labels.py tests/test_marks.py tests/test_model.py tests/test_legend_marks.py tests/test_pdfreport.py tests/test_pdfcheck.py tests/test_printrefs.py tests/test_check_delivery.py tests/test_report.py && RUFF check src tests`
Expected: 650 passed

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
  tests/test_marks.py tests/test_model.py tools/mutations.toml
git commit -m "feat: the mark I of a figure read in a picture"
```

---

### Task 6: What the note says

**Files:**
- Create: `tests/test_report_image.py`
- Modify: `src/valor/metrics/blocks.py`, `src/valor/metrics/real_estate.py`, `src/valor/reasons.py`,
  `src/valor/report.py`

**Interfaces:**
- Consumes: `entry["image"]` (T4), `Flag.IMAGE` (T5), `imagecheck.spanish_printed` (T3).
- Produces: `report.image_note(entry, label=None) -> str`; metric gap
  `image_anchor_broken:<measure>`.

- [ ] **Step 1: Write the failing tests**

```python
import shutil
import sqlite3

import pytest
from image_support import DEFINITION, Sheet, Table, image_pdf, reader
from test_report_real_estate import INSUR_LEI, block, done, insur_store, report_run, run

BALANCE = Table(
    "Balance sheet by scope, December 2025",
    ("Group as reported 2025", "Share of associates", "Non controlling interest", "Combined 2025"),
    (("Investment properties at fair value", ("250,000", "1,000", "(2,000)", "249,000")),
     ("Cash and cash equivalents", ("83,795", "500", "(300)", "83,995"))), unit_text="In thousand euros")
YIELDS = Table("EPRA yields", ("2025", "2024"),
               (("Annualised net rents", ("377", "330")), ("Grossed up property", ("10,056", "9,500")),
                ("Net initial yield", ("3.75%", "3.28%"))), notes=("Excludes the building delivered",))
FILLER = "Every figure of this report is made up and stands for no company that there is at all"


def folders(root, pdf, page, table, tag):
    def command(env, *argv):
        return run(root, *argv)

    return [str(reader(root, command, None, pdf, page, f"{tag}-{model}", model, table.reading()))
            for model in ("sonnet", "opus")]


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    root = tmp_path_factory.mktemp("images")
    insur_store(root, "--kind", "property_owner", "--kind-reason", "it rents")
    text = ("Net asset value per share 15.36 as appraised by the valuer of the group",
            "Net asset value of the parent 286,000 as appraised by the valuer of the group",
            "The share capital is 18,669,031 ordinary shares at 31 December 2025",
            "The company held 0 treasury shares at 31 December 2025",
            "Weighted average diluted shares of 2025 18,669,031")
    pdf = image_pdf(root / "results.pdf", [Sheet(lines=(DEFINITION, FILLER, *text)), Sheet(table=YIELDS),
                                           Sheet(table=BALANCE)])
    shared = ("--fiscal-year", "2025", "--pdf", str(pdf), "--reason", "the results")
    done(root, "printed-measure", INSUR_LEI, "--measure", "nav_per_share", "--value", "15.36", "--page",
         "1", "--quote", text[0], "--basis", "nta", "--appraiser", "the valuer", "--definition", DEFINITION,
         "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "nav", "--value", "286000", "--scale",
         "thousands", "--page", "1", "--quote", text[1], "--basis", "nta", "--appraiser", "the valuer",
         "--holders", "parent", "--definition", DEFINITION, "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "diluted_shares", "--value", "18669031",
         "--scale", "units", "--page", "1", "--quote", text[4], *shared)
    done(root, "share-count", INSUR_LEI, "--pdf", str(pdf), "--page", "1", "--ordinary", "18669031",
         "--treasury", "0", "--as-of", "2025-12-31", "--quote", text[2], "--quote", text[3], "--reason",
         "the capital")
    done(root, "printed-measure", INSUR_LEI, "--measure", "net_initial_yield", "--value", "3.75", "--page",
         "2", "--readings", *folders(root, pdf, 2, YIELDS, "y"), "--cell", "Net initial yield|2025",
         "--ratio", "Annualised net rents / Grossed up property", "--definition", DEFINITION,
         "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "minority_property", "--value", "2000", "--scale",
         "thousands", "--page", "3", "--readings", *folders(root, pdf, 3, BALANCE, "b"), "--cell",
         "Investment properties at fair value|Non controlling interest", "--sum-row",
         "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025", "--anchor",
         "Cash and cash equivalents|Group as reported 2025=cash", *shared)
    done(root, "quote", INSUR_LEI, "--price", "12.00", "--date", "2026-12-23", "--currency", "EUR",
         "--source", "a broker")
    return root


def test_the_tables_say_the_figure_was_read_in_a_picture(recorded):
    made = report_run(recorded)
    printed = block(made["tables"], "printed_measures")
    assert "PJI" in printed.replace("½", "") or "P½JI" in printed
    assert "Leída en una imagen (p. 3). Cuadra con su tabla: 250.000 + 1.000 − 2.000 = 249.000." in printed
    assert "Sin contraste con las cuentas" in printed
    assert "«Excludes the building delivered»" in printed
    discount = block(made["tables"], "price_discount")
    assert "Inmuebles que corresponden a los socios minoritarios: leída en una imagen (p. 3)" in discount
    assert "I" in {entry["mark"] for entry in made["legend"]}


def test_restated_cash_takes_the_figure_away_and_the_report_still_runs(recorded, tmp_path):
    root = tmp_path / "restated"
    shutil.copytree(recorded, root)
    with sqlite3.connect(root / "valor.sqlite") as db:
        changed = db.execute("UPDATE fact SET value = '90000000' WHERE line_item = 'cash' "
                             "AND fiscal_year = 2025").rowcount
    assert changed >= 1
    made = report_run(root)
    broken = "la cifra leída en una imagen ya no cuadra con las cuentas"
    assert broken in block(made["tables"], "unknowns")  # the table of the discount is gone with its figures
    assert broken in block(made["tables"], "printed_measures")
    assert "leída en una imagen (p. 3)" not in block(made["tables"], "price_discount")
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_report_image.py`
Expected: 2 failed (no footnote, and no gap after the restatement).

- [ ] **Step 3: The changes**

A restated accounts figure that no longer equals the anchor takes the figure away (a gap, never the old
value). The table of recorded figures then shows it without amount, with the reason as its footnote; «Lo que
no sé» names the same reason for the discount rows that stood on it. The discount block must also stand
without the figure (the `real_estate.py` line: without it `report-tables` crashes).

```diff
--- a/src/valor/metrics/blocks.py
+++ b/src/valor/metrics/blocks.py
@@ -229,7 +229,14 @@ def recorded(g: Grid, measure: str, y: int, reason: str) -> Val:
         return missing(name, reason)
     if why := unqualified(g, entry):
         return missing(name, why)
-    return Val(name, signed(entry), Status.PDF_CHECKED_PARTIAL, flags=frozenset({Flag.JUDGEMENT}),
+    flags = {Flag.JUDGEMENT}
+    if image := entry.get("image"):
+        anchor = image["anchor"]
+        # a later filing may have restated the figure the picture was tied to: then the tie is gone
+        if anchor is not None and g.v(anchor["line"], y).value != Decimal(anchor["value"]):
+            return missing(name, f"image_anchor_broken:{measure}")
+        flags.add(Flag.IMAGE)
+    return Val(name, signed(entry), Status.PDF_CHECKED_PARTIAL, flags=frozenset(flags),
                notes=(PRINTED_NOTE,), inputs=(name,), detail={"printed_measure_id": entry["id"]})
 
 
```

```diff
--- a/src/valor/metrics/real_estate.py
+++ b/src/valor/metrics/real_estate.py
@@ -405,7 +405,7 @@ def price_discount(g: Grid, y: int, m: mk.Market) -> dict[str, Any] | None:
         found_block["scale_unchecked"] = True
     if not refused and recorded:
         taken, whole = _measure(g, "minority_property", y).value, _investment_property(g, y).value
-        if whole:
+        if whole and taken is not None:  # a broken anchor takes the figure away, not the table
             found_block["minorities_removed"] = {"amount": str(taken), "share": str(taken / whole)}
     if not refused and not recorded and (minorities is None or minorities[0]):
         # computed with their property inside: the table says so, with what is known of them
```

```diff
--- a/src/valor/reasons.py
+++ b/src/valor/reasons.py
@@ -359,6 +359,8 @@ FAMILIES: tuple[Family, ...] = (
     _gap("record_without_qualifier:", "registrada sin decir su perímetro, antes de que la empresa fuese un "
          "banco: no se usa hasta quitarla y registrarla de nuevo"),
     _gap("recorded_as_absent", "el informe muestra que no la hay: no es una cifra que se pueda citar"),
+    _gap("image_anchor_broken:", "la cifra leída en una imagen ya no cuadra con las cuentas: hay que "
+          "anotarla de nuevo"),
     _gap("other_distributions_tagged:", "la empresa etiqueta además otro reparto a los accionistas: sin la "
          "cifra copiada del informe, los dividendos pagados se quedarían cortos"),
     _gap("dividends_may_hold_minorities", "los dividendos pagados pueden incluir los de los socios "
```

```diff
--- a/src/valor/report.py
+++ b/src/valor/report.py
@@ -21,6 +21,7 @@ from valor.breaks import PERIMETER, between
 from valor.calc import ASSUMED_ZERO, DERIVED_IDENTITY, DERIVED_SUM, derived_note, signed
 from valor.chart import load_chart
 from valor.debtsigns import TAGGED_DEBT
+from valor.imagecheck import spanish_printed
 from valor.keyfigures import (  # noqa: F401  (re-exported)
     AMOUNT_KIND,
     BASIS_NAMES,
@@ -622,6 +623,27 @@ def _typed(figure: str) -> str:
     return spanish(value, max(0, -value.as_tuple().exponent))
 
 
+# A figure read in a picture: the note says so, shows the sum that holds it and what the sum lets through
+IMAGE_NOTE = ("Leída en una imagen (p. {page}). Cuadra con su tabla: {equations}. "
+              "La cuenta admite de {low} a {high}")
+IMAGE_NO_ANCHOR = "Sin contraste con las cuentas"
+IMAGE_NOTES = "Notas de la imagen: {notes}"
+
+
+def image_note(entry: Mapping[str, Any], label: str | None = None) -> str:
+    """The footnote of a record read in a picture: ``label`` names the figure where no row of its own does."""
+    image = entry["image"]
+    fraction = catalogue()[entry["measure"]].unit == "fraction"
+    low, high = (spanish_printed(Decimal(v)) for v in image["range"])
+    said = IMAGE_NOTE.format(page=image["page"], equations="; ".join(image["equations"]), low=low,
+                             high=high + (" %" if fraction else ""))
+    if image["anchor"] is None:
+        said += f". {IMAGE_NO_ANCHOR}"
+    if image["notes"]:
+        said += ". " + IMAGE_NOTES.format(notes="; ".join(f"«{cell_text(n)}»" for n in image["notes"]))
+    return said if label is None else f"{label}: {said[0].lower()}{said[1:]}"
+
+
 def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
                  cell: Mapping[str, Any]) -> Row:
     entry, currency = cell["entry"], analysis["currency"]
@@ -653,6 +675,9 @@ def _printed_row(analysis: Mapping[str, Any], definition: MeasureDef, year: str,
     said = f"«{cell_text(definition_said)}» (p. {entry['definition_page']})" if definition_said else NO_VALUE
 
     footnotes = [reasons.cell_sentence(cell["reason"])] if left_out else []
+    if entry.get("image") and not left_out:  # how it was read, or why it no longer counts
+        footnotes = [image_note(entry) if cell["value"] is not None
+                     else _explained(str(cell.get("reason")), GAP_TEXT)]
     if later := entry.get("later"):
         footnotes.append(LATER_NOTE.format(amount=_million_text(Decimal(later["amount"]), currency),
                                            until=later["until"], page=later["page"]))
@@ -845,6 +870,19 @@ def _discount_checks(found: Mapping[str, Any], currency: str) -> list[str]:
     return said
 
 
+def _discount_images(analysis: Mapping[str, Any]) -> list[str]:
+    """What the table took from a picture: the yield and the property of the minorities of the balance's
+    year, this one in no row of its own."""
+    recorded = analysis.get("recorded") or {}
+    last = str(analysis["latest_balance"]["fiscal_year"])  # the year of the table
+    out = []
+    for measure in ("net_initial_yield", "minority_property"):
+        cell = (recorded.get(measure) or {}).get(last)
+        if cell and cell["value"] is not None and cell["entry"].get("image"):
+            out.append(image_note(cell["entry"], catalogue()[measure].label_es))
+    return out
+
+
 def price_discount_tables(analysis: dict[str, Any]) -> dict[str, str]:
     """«Qué descuenta el precio», for an owner that does not develop. No table when not one of its computed
     figures exists: each gap is then in «Lo que no sé»."""
@@ -860,6 +898,7 @@ def price_discount_tables(analysis: dict[str, Any]) -> dict[str, str]:
             text += f" [{notes.ref(DISCOUNT_ALL_GONE)}]"
         rows.append([label, text])
     extra = [DISCOUNT_ARITHMETIC, DISCOUNT_ASSUMPTIONS, _discount_dates(analysis, found["balance_date"]),
+             *_discount_images(analysis),
              *_discount_minorities(found, analysis["currency"]),
              *_discount_checks(found, analysis["currency"])]
     title = f"Qué descuenta el precio (importes por acción en {analysis['currency']})"
@@ -3109,6 +3148,7 @@ LEFT_OUT_YEAR = re.compile(r"^left_out:(\d{4})$")
 MISSING_MEASURE = re.compile(r"measure_not_recorded:([a-z0-9_]+)")
 MISSING_MEASURE_ES = "falta «{name}», sin copiar del informe anual"
 MISSING_MEASURES_ES = "faltan {names}, sin copiar del informe anual"
+BROKEN_PICTURE = re.compile(r"image_anchor_broken:[a-z0-9_]+")
 
 
 def _not_copied(key: str, named: str, not_recorded: Sequence[str]) -> str:
@@ -3199,6 +3239,8 @@ def unknowns_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham:
         # its reason ends in the figure that was not copied: named, not «a figure it is computed from»
         if missed := MISSING_MEASURE.search(str((cell or {}).get("reason") or "")):
             add(label, None, _not_copied(key, missed[1], discount.get("not_recorded") or []))
+        elif broken := BROKEN_PICTURE.search(str((cell or {}).get("reason") or "")):
+            add(label, None, _explained(broken[0], GAP_TEXT))
         else:
             read(label, None, cell)
     for name, windows in analysis.get("averages", {}).items():
```

- [ ] **Step 4: See them pass, and nothing else move**

Run: `PY -m pytest -q tests/test_report_image.py tests/test_report_baseline.py tests/test_report.py tests/test_report_real_estate.py tests/test_real_estate_metrics.py tests/test_reasons.py && RUFF check src tests`
Expected: 438 passed, ruff clean.

`tests/test_report_baseline.py` is the test that holds «not one byte» (§13.5): frozen companies, one of them
a property company with both measures recorded from text.

- [ ] **Step 5: Mutation rows**

```toml
[[mutation]]
task = "img-6"
file = "src/valor/metrics/blocks.py"
old = "if anchor is not None and g.v(anchor[\"line\"], y).value != Decimal(anchor[\"value\"]):"
new = "if False:"
tests = ["tests/test_report_image.py"]
note = "a restated anchor keeps the figure"

[[mutation]]
task = "img-6"
file = "src/valor/metrics/real_estate.py"
old = "if whole and taken is not None:  # a broken anchor"
new = "if whole:  # a broken anchor"
tests = ["tests/test_report_image.py"]
note = "a broken anchor crashes the report"

[[mutation]]
task = "img-6"
file = "src/valor/report.py"
old = "if entry.get(\"image\") and not left_out:"
new = "if False:"
tests = ["tests/test_report_image.py"]
note = "the note does not say the figure was read in a picture"

[[mutation]]
task = "img-6"
file = "src/valor/report.py"
old = "elif broken := BROKEN_PICTURE.search(str((cell or {}).get(\"reason\") or \"\")):"
new = "elif False:"
tests = ["tests/test_report_image.py"]
note = "nothing says why the discount figures went"
```

Run: `PY tools/mutate.py --task img-6`
Expected: every row killed.

- [ ] **Step 6: Commit**

```bash
git add src/valor/metrics/blocks.py src/valor/metrics/real_estate.py src/valor/reasons.py \
  src/valor/report.py tests/test_report_image.py tools/mutations.toml
git commit -m "feat: say in the note that a figure was read in a picture"
```

---

### Task 7: Check it again, and give the auditors the picture

**Files:**
- Create: `tests/test_image_recheck.py`
- Modify: `src/valor/imagemeasure.py`, `src/valor/delivery.py`, `src/valor/auditcopy.py`,
  `src/valor/cli.py`, `plugin/skills/value-analyst/contract.toml`, `tests/test_report_image.py`,
  `tools/mutations.toml`

**Interfaces:**
- Produces: `imagemeasure.recheck(entry, tagged=None, picture=None) -> list[(code, message)]`;
  `delivery.check_delivery(note, text, run_path, run, tagged=None)`;
  `auditcopy.audit_copy(..., tagged=None)`; finding `image_anchor_not_checked`; error `audit_copy_picture_failed`.

From the review of T1 and T2: each return is stored with the digest of the `table.png` its reader had and with
its own, and both are checked again here. T4 keeps them as `readings[{model, png_sha256, sha256, reading}]`;
if it landed without `png_sha256`, the diff below adds it in `Returned.stored()`. `recheck` runs `judge`
again, with the `close` the record stored (T4; add the key if it landed without it), so what the reviews add
to `judge` (the title and the unit of the two readings, the year, the blocks of a sum) is checked again too.

Without the accounts there is nothing to compare the anchor with but the value stored the day it was
recorded. `check-delivery` already opens the database (`args.db_path`, what `_named_since` asks): it reads
the accounts of today from it, with no new option, and says `image_anchor_not_checked` when a record had an
anchor and there is no database. `audit-copy` compares with its `--store`; the judge's copy is made without
one and checks the files and the arithmetic.

- [ ] **Step 1: Write the failing tests**

```python
import argparse
import json
import sqlite3
from pathlib import Path

import pytest
from image_support import BALANCE
from test_audit_copy import checked_note, copy
from test_image_measure import minority, readers, run, world  # noqa: F401  (fixture)
from test_printed import LEI

from valor import auditcopy, cli
from valor.auditcopy import AuditCopyError
from valor.cli import _picture_tags, _tagged_of_run, build_context
from valor.config import load_config
from valor.delivery import Delivery, check_delivery
from valor.imagemeasure import recheck
from valor.printed import printed_measures_for


@pytest.fixture
def recorded(world, tmp_path):  # noqa: F811
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert status == 0, out
    ctx = build_context(load_config(env))
    try:
        entry = printed_measures_for(ctx.store, LEI)[0].as_entry()
    finally:
        ctx.store.close()
    return env, pdf, entry


def codes(entry, **kwargs):
    return [code for code, _ in recheck(entry, **kwargs)]


def change(path: str) -> None:
    data = bytearray(Path(path).read_bytes())
    data[-20] ^= 1
    Path(path).write_bytes(data)


def test_nothing_is_found_in_a_record_left_alone(recorded):
    assert codes(recorded[2]) == []


@pytest.mark.parametrize("which, code", [("pdf_path", "image_source_changed"),
                                         ("path", "image_picture_changed")])
def test_one_byte_of_the_pdf_or_the_picture_is_seen(recorded, which, code):
    entry = recorded[2]
    change(entry.get(which) or entry["image"][which])
    assert codes(entry) == [code]


def test_a_changed_return_is_seen(recorded):
    entry = recorded[2]
    entry["image"]["readings"][0]["reading"]["rows"][0]["cells"][2] = "(985)"
    assert "image_reading_changed" in codes(entry)


def test_a_return_of_another_picture_is_seen(recorded):
    entry = recorded[2]
    entry["image"]["readings"][1]["png_sha256"] = "0" * 64
    assert codes(entry) == ["image_reading_changed"]


def test_a_restated_cash_is_seen(recorded):
    entry = recorded[2]
    assert codes(entry, tagged=lambda line, year: 149000000 if year == 2025 else None) == [
        "image_anchor_differs"]


def test_a_changed_value_is_seen(recorded):
    entry = {**recorded[2], "value": "985000000"}
    assert codes(entry) == ["image_value_not_cell"]


def test_check_delivery_looks_again(recorded, tmp_path):
    entry = recorded[2]
    change(entry["image"]["path"])
    note = tmp_path / "Merlin (MRL) 2026-12-27.md"
    note.write_text("x\n", encoding="utf-8")
    run_path = tmp_path / "run.json"
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    run_path.write_text(json.dumps(made), encoding="utf-8")
    found = check_delivery(note, "x\n", run_path, made)
    assert "image_picture_changed" in [f["code"] for f in found.findings]


@pytest.mark.parametrize("cash, found", [
    (None, ["image_anchor_not_checked"]), (150391000, []), (149000000, ["image_anchor_differs"])])
def test_check_delivery_ties_the_figure_to_the_accounts_of_today(recorded, tmp_path, cash, found):
    entry = recorded[2]
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    tagged = None if cash is None else (lambda line, year: cash if year == 2025 else None)
    result = check_delivery(tmp_path / "n.md", "x\n", tmp_path / "run.json", made, tagged)
    assert [f["code"] for f in result.findings if f["code"].startswith("image_")] == found


def test_the_auditors_get_the_picture_and_what_was_read(recorded, tmp_path):
    entry = recorded[2]
    folder = tmp_path / "sources"
    folder.mkdir()
    auditcopy._copy_count_page(entry, folder, set(), "printed_measures")
    name = f"printed-measure-{entry['id']}"
    assert (folder / f"{name}.png").read_bytes() == Path(entry["image"]["path"]).read_bytes()
    said = (folder / f"{name}.txt").read_text(encoding="utf-8")
    assert "Leído en una imagen, no es texto del informe" in said and "(986)" in said
    assert "11.392 + 387 − 986 = 10.793" in said
    made = {"judgements": {"printed_measures": [entry]}, "documents": [], "snapshots": []}
    pointed = auditcopy._pointing_at(made, tmp_path, {name: "x"})["judgements"]["printed_measures"][0]
    assert pointed["image"]["path"] == str(folder / f"{name}.png") and "pdf_path" not in pointed


def test_a_changed_picture_stops_the_copy(recorded, tmp_path):
    entry = recorded[2]
    change(entry["image"]["path"])
    with pytest.raises(AuditCopyError) as failed:
        auditcopy._copy_count_page(entry, tmp_path, set(), "printed_measures")
    assert failed.value.code == "audit_copy_picture_failed" and "image_picture_changed" in str(failed.value)


def test_the_copied_store_holds_no_path_of_this_machine(recorded, tmp_path):
    env = recorded[0]
    copied = tmp_path / "copy.sqlite"
    with sqlite3.connect(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite") as source, \
            sqlite3.connect(copied) as target:
        source.backup(target)
    auditcopy._forget_paths(copied, tmp_path / "out", {})
    assert str(Path(env["VALOR_DATA_DIR"]).parent).encode() not in copied.read_bytes()
    with sqlite3.connect(copied) as db:
        image = json.loads(db.execute("SELECT image FROM printed_measure").fetchone()[0])
    assert image["path"].startswith("sources/printed-measure-")


def test_the_accounts_of_today_are_read_from_the_store(world):  # noqa: F811
    env = world[0]
    database = Path(env["VALOR_DATA_DIR"]) / "valor.sqlite"
    today = _tagged_of_run(database, {"company_id": LEI})
    assert today("cash", 2025) == 150391000 and today("cash", 1990) is None


def test_only_a_run_with_a_picture_opens_the_store(world):  # noqa: F811
    database = str(Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite")
    assert _picture_tags(database, {"company_id": LEI}) is None
    made = {"company_id": LEI, "judgements": {"printed_measures": [{"image": {"anchor": None}}]}}
    assert _picture_tags(database, made)("cash", 2025) == 150391000
    assert _picture_tags(None, made) is None
    assert _picture_tags(database + ".none", made) is None


def test_check_delivery_gives_the_accounts_of_its_database(world, tmp_path, monkeypatch):  # noqa: F811
    made = {"company_id": LEI, "judgements": {"printed_measures": [{"image": {"anchor": None}}]}}
    seen = []
    monkeypatch.setattr(cli, "load_run", lambda path: made)
    monkeypatch.setattr(cli, "_known_template", lambda run: run)
    monkeypatch.setattr(cli, "_named_since", lambda database, run: None)
    monkeypatch.setattr(cli, "check_delivery", lambda *given: seen.append(given[4]) or Delivery())
    note = tmp_path / "n.md"
    note.write_text("x\n", encoding="utf-8")
    database = Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite"
    cli.cmd_check_delivery(None, argparse.Namespace(note=str(note), run=str(tmp_path / "run.json"),
                                                    db_path=database))
    assert seen[0]("cash", 2025) == 150391000


def test_the_whole_copy_holds_the_picture_and_no_path_of_this_machine(recorded, aapl_world, tmp_path,
                                                                      capsys):
    env, pdf, entry = recorded
    note, run_path, _ = checked_note(aapl_world, tmp_path / "a", capsys, "Texto sin cifras.\n",
                                     printed=[entry])
    out = tmp_path / "copy"
    code, made = copy(note, run_path, out, capsys)
    assert code == 0, made
    assert (out / "sources" / f"printed-measure-{entry['id']}.png").is_file()
    for path in out.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert env["VALOR_DATA_DIR"].encode() not in data and str(pdf).encode() not in data, path
    # with a store, the anchor is compared with its accounts: another company's say otherwise
    code, made = copy(note, run_path, tmp_path / "again", capsys, "--store",
                      str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 1 and made["error"] == "audit_copy_picture_failed" and "image_anchor" in made["message"]
```

Append to `tests/test_report_image.py` (the import goes with the others):

```python
from valor.imagemeasure import recheck


def test_the_entries_of_the_run_still_hold(recorded):
    entries = [e for e in report_run(recorded)["judgements"]["printed_measures"] if e.get("image")]
    assert [recheck(e) for e in entries] == [[], []]  # what check-delivery reads
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_image_recheck.py`
Expected: the collection fails: `cannot import name '_picture_tags' from 'valor.cli'`.

- [ ] **Step 3: `recheck`**, at the end of `src/valor/imagemeasure.py`

```python
def recheck(entry: dict[str, Any], tagged: Callable[[str, int], Decimal | None] | None = None,
            picture: Path | None = None) -> list[tuple[str, str]]:
    """What no longer holds of a stored record read in a picture, as (code, message): the PDF, the picture,
    the returns, the arithmetic and, with ``tagged``, the anchor. No network and no model."""
    image = entry["image"]
    pdf, png = Path(entry["pdf_path"]), picture or Path(image["path"])
    out: list[tuple[str, str]] = []
    ident = entry["id"]

    def failed(code: str, why: str) -> None:
        out.append((code, f"printed measure {ident}: {why}"))

    if not png.is_file() or hashlib.sha256(png.read_bytes()).hexdigest() != image["png_sha256"]:
        failed("image_picture_changed", "the picture is not the one the readers had")
    for one in image["readings"]:
        if (one["png_sha256"] != image["png_sha256"]
                or imageread.reading_sha256(one["reading"]) != one["sha256"]):
            failed("image_reading_changed", "a return is not the one recorded, or not of this picture")
    if not pdf.is_file() or printed.sha256_file(pdf) != entry["pdf_sha256"]:
        failed("image_source_changed", "the PDF is missing or not the one recorded")
        return out
    try:
        now = imagetable.cut(pdf, image["page"], image["image"])
    except (ImageError, pdf_text.TextError) as exc:
        failed("image_picture_gone", str(exc))
    else:
        if list(now.picture.box) != image["box"]:
            failed("image_picture_gone", "the page places the picture elsewhere")
        if now.page_text_sha256 != image["page_text_sha256"]:
            failed("image_page_text_changed", "the page's text outside the picture reads differently")
    if out:
        return out
    found = printed.catalogue()[entry["measure"]]
    want = asked(" | ".join(image["cell"]),
                 [c["spec"] for c in image["checks"] if c["kind"] == "row"],
                 [c["spec"] for c in image["checks"] if c["kind"] == "column"],
                 [c["spec"] for c in image["checks"] if c["kind"] == "ratio"],
                 None if image["anchor"] is None else
                 f"{' | '.join(image['anchor']['cell'])}={image['anchor']['line']}")
    stored = None if image["anchor"] is None else Decimal(image["anchor"]["value"])
    one, two = (imageread.parse_reading(r["reading"]) for r in image["readings"])
    try:
        typed = printed._number(image["typed"], found)
        judge(found, one, two, want, typed=typed, scale=SCALES[image["scale"]] if image["scale"] else 1,
              fiscal_year=entry["fiscal_year"], close=date.fromisoformat(image["close"]),
              tagged=tagged or (lambda line, year: stored if year == entry["fiscal_year"] else None))
    except ImageError as exc:
        failed(exc.code, str(exc))
        return out
    with printed._as_printed():
        total = printed._value(found, [printed.Part(image["typed"], image["page"], image["scale"])])
    if entry["value"] is None or Decimal(entry["value"]) != total:
        failed("image_value_not_cell", "the stored value is not the cell's")
    return out
```

- [ ] **Step 4: Delivery, the copy and the command**

```diff
--- a/src/valor/delivery.py
+++ b/src/valor/delivery.py
@@ -15,11 +15,14 @@ import hashlib
 import json
 import re
 from bisect import bisect_left, bisect_right
+from collections.abc import Callable
 from dataclasses import dataclass, field
+from decimal import Decimal
 from pathlib import Path
 from typing import Any
 
 from valor.citations import CITA, split_cita
+from valor.imagemeasure import recheck
 from valor.interrogation import RecordError, audited_path, check_record, load_record, record_path
 from valor.judgements import (
     FISHER_POINTS,
@@ -382,9 +385,11 @@ def _interrogation_holds(note: Path, text: str, run: dict[str, Any], record_file
             result.add("interrogation_not_held", f"{p.where}: {p.message}", cause=p.code)
 
 
-def check_delivery(note: Path, text: str, run_path: Path, run: dict[str, Any]) -> Delivery:
+def check_delivery(note: Path, text: str, run_path: Path, run: dict[str, Any],
+                   tagged: Callable[[str, int], Decimal | None] | None = None) -> Delivery:
     """Everything a delivered analysis needs, from what the steps left beside the note (``text``: the
-    note, read by the command with LF line ends)."""
+    note, read by the command with LF line ends). ``tagged``: the accounts of the store today, which a
+    figure read in a picture is tied to."""
     from valor.pdfmap import is_valor_pdf, note_hash_of
 
     result = Delivery()
@@ -405,6 +410,13 @@ def check_delivery(note: Path, text: str, run_path: Path, run: dict[str, Any]) -
             first = checked["external_unregistered"][0]
             result.add("external_without_tier", "an external figure cites a URL no snapshot of the run "
                        f"holds, so it has no tier: {first} (`valor snapshot` it)")
+    for entry in (run.get("judgements") or {}).get("printed_measures", []):
+        if entry.get("image"):  # the PDF, the picture, the returns and the arithmetic, again
+            for code, message in recheck(entry, tagged):
+                result.add(code, message)
+            if tagged is None and entry["image"]["anchor"] is not None:
+                result.add("image_anchor_not_checked", f"printed measure {entry['id']} was tied to the "
+                           "accounts and there is no database to check the tie against them as they are now")
     written = run.get("interrogation") or {}
     record = record_path(note)
     if written and (not record.is_file() or written.get("record_sha256") != sha256_file(record)):
```

```diff
--- a/src/valor/auditcopy.py
+++ b/src/valor/auditcopy.py
@@ -22,9 +22,12 @@ import shlex
 import shutil
 import sqlite3
 import tempfile
+from collections.abc import Callable
+from decimal import Decimal
 from pathlib import Path
 from typing import Any
 
+from valor.imagemeasure import recheck
 from valor.interrogation import OTHER_PDFS, audited_path, cited_pages, page_source_text
 from valor.notecheck import check_note, note_hash
 from valor.pdf import text as pdf_text
@@ -110,7 +113,8 @@ def _count_name(entry: dict[str, Any], key: str = "share_counts") -> str:
     return f"{prefix}-{ident}"
 
 
-def _copy_count_page(entry: dict[str, Any], folder: Path, seen: set[str], key: str) -> str:
+def _copy_count_page(entry: dict[str, Any], folder: Path, seen: set[str], key: str,
+                     tagged: Callable[[str, int], Decimal | None] | None = None) -> str:
     """The text of the pages a share count, an own cash, a printed measure or a part cites, copied as a
     source: the auditor and the judge can only read the copy, and the judgement stands on those pages. A PDF
     that is gone, unreadable or no longer the one the run recorded is no copy."""
@@ -133,11 +137,39 @@ def _copy_count_page(entry: dict[str, Any], folder: Path, seen: set[str], key: s
         raise AuditCopyError("audit_copy_source_missing", f"{label}: the cited page cannot be read "
                              f"({getattr(exc, 'strerror', None) or exc}): the PDF is gone "
                              "or unreadable") from exc
+    if entry.get("image"):
+        text += _copy_picture(entry, folder, name, label, tagged)
     data = text.encode("utf-8")
     (folder / f"{name}.txt").write_bytes(data)
     return _sha(data)
 
 
+IMAGE_HEADING = "Leído en una imagen, no es texto del informe"
+
+
+def _copy_picture(entry: dict[str, Any], folder: Path, name: str, label: str,
+                  tagged: Callable[[str, int], Decimal | None] | None) -> str:
+    """The picture a figure was read from, copied beside the text of its page after every check of the
+    record again, and what the auditor's source says of it: the two returns and the check."""
+    if problems := recheck(entry, tagged):
+        raise AuditCopyError("audit_copy_picture_failed", "; ".join(f"{c}: {m}" for c, m in problems))
+    image = entry["image"]
+    try:
+        (folder / f"{name}.png").write_bytes(Path(image["path"]).read_bytes())
+    except OSError as gone:
+        raise AuditCopyError("audit_copy_source_missing", f"{label}: the picture cannot be read "
+                             f"({gone.strerror or gone})") from gone
+    anchor = image["anchor"]
+    said = [f"\n\n{IMAGE_HEADING}", f"Imagen: {name}.png (p. {image['page']})"]
+    said += [f"Lectura de {r['model']}: {json.dumps(r['reading'], ensure_ascii=False)}"
+             for r in image["readings"]]
+    said.append(f"Comprobación: {'; '.join(image['equations'])}; admite de {image['range'][0]} a "
+                f"{image['range'][1]}")
+    said.append("Sin contraste con las cuentas" if anchor is None else
+                f"Contraste con las cuentas: {anchor['line']} {anchor['fiscal_year']} = {anchor['value']}")
+    return "\n".join(said) + "\n"
+
+
 def _pointing_at(run: dict[str, Any], folder: Path, hashes: dict[str, str]) -> dict[str, Any]:
     """The run with every stored text read from ``folder/sources``, and every judgement that cites a page
     reading its text there (its ``pdf_path`` is a path of the analyst's machine and does not travel)."""
@@ -150,6 +182,9 @@ def _pointing_at(run: dict[str, Any], folder: Path, hashes: dict[str, str]) -> d
             if kept.get(other):
                 kept[other] = {k: v for k, v in kept[other].items() if k != "pdf_path"}
         name = _count_name(entry, key)
+        if image := kept.get("image"):  # its picture is read in the copy, or nowhere
+            there = str(folder / "sources" / f"{name}.png") if name in hashes else None
+            kept["image"] = {**image, "path": there}
         if name not in hashes:  # a removed record whose page could not be copied
             return kept
         return {**kept, "text_path": str(folder / "sources" / f"{name}.txt"), "text_sha256": hashes[name]}
@@ -190,6 +225,9 @@ def _forget_paths(copied: Path, out: Path, documents: dict[str, str]) -> None:
             db.execute("UPDATE group_part SET settled_by = json_set(settled_by, '$.pdf_path', '') "
                        "WHERE settled_by IS NOT NULL")
             db.execute("UPDATE group_lender SET pdf_path = ''")
+        if "image" in {row[1] for row in db.execute("PRAGMA table_info(printed_measure)")}:
+            db.execute("UPDATE printed_measure SET image = json_set(image, '$.path', "
+                       "'sources/printed-measure-' || id || '.png') WHERE image IS NOT NULL")
         db.execute("COMMIT")
         db.execute("VACUUM")
     finally:
@@ -197,7 +235,8 @@ def _forget_paths(copied: Path, out: Path, documents: dict[str, str]) -> None:
 
 
 def audit_copy(note: Path, run_path: Path, out: Path, store: Path | None = None,
-               follow_up: bool = False) -> dict[str, Any]:
+               follow_up: bool = False,
+               tagged: Callable[[str, int], Decimal | None] | None = None) -> dict[str, Any]:
     """Make the copy in ``out``; the manifest of what is in it. It is built in a temporary folder beside
     ``out`` and renamed at the end: whatever fails, nothing is left where the copy was to go. A
     ``follow_up`` copy, for what was recorded or answered after the panel, holds the note the auditors read,
@@ -241,12 +280,12 @@ def audit_copy(note: Path, run_path: Path, out: Path, store: Path | None = None,
             _copy_text(entry, texts, seen)
         hashes = {}
         for key, entry in _cited(run):
-            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key)
+            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key, tagged)
         for gone, key in REMOVED.items():
             for entry in run.get(gone, []):  # an answer already judged may stand on one
                 try:
                     name = _count_name(entry, key)
-                    hashes[name] = _copy_count_page(entry, texts, seen, key)
+                    hashes[name] = _copy_count_page(entry, texts, seen, key, tagged)
                 except AuditCopyError:
                     pass  # its PDF is gone or odd: nothing of it travels
         (work / note.name).write_bytes((audited_path(note) if follow_up else note).read_bytes())
```

```diff
--- a/src/valor/cli.py
+++ b/src/valor/cli.py
@@ -47,7 +47,7 @@ from valor.ffochecks import entry_warnings
 from valor.gleif import GleifClient, GleifError
 from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
 from valor.identifiers import is_isin, is_lei
-from valor.imagemeasure import add_image_measure
+from valor.imagemeasure import add_image_measure, tagged_in
 from valor.imagereturn import save_return
 from valor.imagetable import ImageError, page_pictures, scratch
 from valor.interrogation import (
@@ -2358,8 +2358,9 @@ def cmd_audit_copy(config: Config | None, args: argparse.Namespace) -> None:
     """The copy of the run the auditors work on: the note, the run with its stored texts, the check
     result and, with ``--store``, a copy of the database. Never the configuration."""
     try:
+        tagged = _picture_tags(args.store, load_run(Path(args.run))) if args.store else None
         made = audit_copy(Path(args.note), Path(args.run), Path(args.out),
-                          Path(args.store) if args.store else None, args.follow_up)
+                          Path(args.store) if args.store else None, args.follow_up, tagged)
     except AuditCopyError as exc:
         raise CliError(exc.code, str(exc)) from exc
     _emit(made)
@@ -2551,13 +2552,35 @@ def _remember_rasterised(path: Path, record: dict[str, Any], count: int) -> None
         write_json(path, {**record, "pages": sorted({*known, *record["pages"]})})
 
 
+def _tagged_of_run(store_path: Path, run: Mapping[str, Any]) -> Callable[[str, int], Decimal | None]:
+    """The accounts of the run's company as the store at ``store_path`` holds them today, opened read-only."""
+    store = Store(store_path, read_only=True)
+    try:
+        company = store.company(str(run.get("company_id")))
+        if company is None:
+            raise CliError("not_fetched", f"{store_path} does not hold the company of the run")
+        facts = _facts(Context(None, store, None, None, None, None), company)
+    finally:
+        store.close()
+    return tagged_in(facts, (company.detail or {}).get("basis_events", ()), None)
+
+
+def _picture_tags(store: str | Path | None,
+                  run: Mapping[str, Any]) -> Callable[[str, int], Decimal | None] | None:
+    """``_tagged_of_run``, only for a run that has a figure read in a picture and a database that exists."""
+    entries = (run.get("judgements") or {}).get("printed_measures", [])
+    if store is None or not any(e.get("image") for e in entries) or not Path(store).exists():
+        return None
+    return _tagged_of_run(Path(store), run)
+
+
 def cmd_check_delivery(config: Config | None, args: argparse.Namespace) -> None:
     """Whether the analysis can be delivered: what each step left, read back; every gap by code."""
     note, run_path = Path(args.note), Path(args.run)
     text = _read_text(note, "the note")
     run = _known_template(load_run(run_path))
     _named_since(args.db_path, run)
-    result = check_delivery(note, text, run_path, run)
+    result = check_delivery(note, text, run_path, run, _picture_tags(args.db_path, run))
     if not result.ok:
         raise CliError("not_deliverable", f"{len(result.findings)} thing(s) missing before delivery; the "
                        f"first: {result.findings[0]['message']}", findings=result.findings)
```

```diff
--- a/plugin/skills/value-analyst/contract.toml
+++ b/plugin/skills/value-analyst/contract.toml
@@ -157,7 +157,7 @@ errors = ["note_check_failed", "run_file", "template_version_unknown", "io"]
 
 [commands.audit-copy]
 reads = ["folder", "files", "read_only_commands"]
-errors = ["audit_copy_not_empty", "audit_copy_inside_analysis", "audit_copy_source_changed", "audit_copy_source_missing", "audit_copy_check_failed", "note_not_checked", "note_changed_since_check", "audit_copy_bad_id", "run_changed_since_check", "audit_copy_no_audited"]
+errors = ["audit_copy_not_empty", "audit_copy_inside_analysis", "audit_copy_source_changed", "audit_copy_source_missing", "audit_copy_check_failed", "note_not_checked", "note_changed_since_check", "audit_copy_bad_id", "run_changed_since_check", "audit_copy_no_audited", "audit_copy_picture_failed", "not_fetched"]
 modules = ["auditcopy.py"]
 
 [commands.audit-return]
@@ -233,7 +233,7 @@ modules = ["pdf/text.py"]
 [commands.check-delivery]
 reads = ["ok", "notes", "findings", "findings.code", "findings.message"]
 optional_reads = ["findings.cause"]  # only on interrogation_not_held: the code of the record's rule
-errors = ["bank_check_pending", "insurer_check_pending", "not_deliverable", "io", "run_file", "internal", "template_version_unknown"]
+errors = ["bank_check_pending", "insurer_check_pending", "not_deliverable", "io", "run_file", "internal", "template_version_unknown", "not_fetched"]
 
 # The codes of the findings and problems the skill branches on, by the command that reports them (each in
 # the `findings[].code`, `issues[].code` or `problems[].code` of that command's answer), and the modules that
@@ -257,8 +257,8 @@ modules = ["pdfcheck.py"]
 codes = ["table_split", "summary_too_long", "heading_ends_page", "text_outside_margins", "wide_table_in_portrait", "pdf_number_unowned", "passages_annex_missing", "pdf_without_note_hash", "note_not_checked", "note_hash_differs", "run_changed_since_check", "blank_page", "fonts_not_embedded", "footer_wrong", "legend_missing", "pdf_image_found", "report_missing", "report_not_on_fresh_page", "summary_missing", "summary_not_first_page", "table_anchor_missing"]
 
 [findings.check-delivery]
-modules = ["delivery.py", "pdfpages.py"]
-codes = ["section_missing", "section_order", "table_missing", "judgement_missing", "template_placeholder", "hand_table", "bare_url", "no_verdict_line_missing", "restatement_not_cited", "external_without_tier", "interrogation_not_written", "interrogation_changed", "note_not_checked", "note_changed_since_check", "run_changed_since_check", "pdf_missing", "pdf_not_checked", "pdf_of_another_note", "review_missing", "review_pages", "review_open_defects", "review_contact_sheet", "review_of_another_pdf", "file_name", "review_shape", "verdict_in_note", "audited_note_missing", "audited_note_changed", "interrogation_not_held"]
+modules = ["delivery.py", "pdfpages.py", "imagemeasure.py", "imagecheck.py"]
+codes = ["section_missing", "section_order", "table_missing", "judgement_missing", "template_placeholder", "hand_table", "bare_url", "no_verdict_line_missing", "restatement_not_cited", "external_without_tier", "interrogation_not_written", "interrogation_changed", "note_not_checked", "note_changed_since_check", "run_changed_since_check", "pdf_missing", "pdf_not_checked", "pdf_of_another_note", "review_missing", "review_pages", "review_open_defects", "review_contact_sheet", "review_of_another_pdf", "file_name", "review_shape", "verdict_in_note", "audited_note_missing", "audited_note_changed", "interrogation_not_held", "image_picture_changed", "image_reading_changed", "image_source_changed", "image_picture_gone", "image_page_text_changed", "image_value_not_cell", "image_anchor_differs", "image_anchor_not_tagged", "image_anchor_ambiguous_year", "image_anchor_not_checked"]
 
 # What `valor pdf-import` (and `pdf-recheck`) quarantine a candidate for: its `quarantine[].check`, and the same
 # in the `pdf.quarantine[].check` of `valor gaps`. The reasons a check gives (`why`) are words of the vocabulary.
```

- [ ] **Step 5: Point the rows the change moved**

In `tools/mutations.toml`:

- row `p8-11` (`auditcopy.py`):
  `old = "            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key, tagged)"`,
  `new = "            hashes[_count_name(entry, key)] = \"0\" * 64"`;
- rows `p8-12` (two) and `fin-4g` (`cli.py`): in each `old` and `new` that has it, the line
  `result = check_delivery(note, text, run_path, run)` becomes
  `result = check_delivery(note, text, run_path, run, _picture_tags(args.db_path, run))`; where only `old`
  has it (`fin-4g`, whose `new` drops the line above), both still change. Each `old` then occurs once.

- [ ] **Step 6: See them pass**

Run: `PY -m pytest -q tests/test_image_recheck.py tests/test_report_image.py tests/test_check_delivery.py tests/test_audit_copy.py tests/test_skill_contract.py tests/test_template_version.py tests/test_interrogation_printed.py && RUFF check src tests`
Expected: 448 passed, ruff clean.

- [ ] **Step 7: Mutation rows**

```toml
[[mutation]]
task = "img-7"
file = "src/valor/imagemeasure.py"
old = "or imageread.reading_sha256(one[\"reading\"]) != one[\"sha256\"]):"
new = "or False):"
tests = ["tests/test_image_recheck.py"]
note = "a changed return goes unseen"

[[mutation]]
task = "img-7"
file = "src/valor/imagemeasure.py"
old = "if not pdf.is_file() or printed.sha256_file(pdf) != entry[\"pdf_sha256\"]:"
new = "if not pdf.is_file():"
tests = ["tests/test_image_recheck.py"]
note = "a changed PDF goes unseen"

[[mutation]]
task = "img-7"
file = "src/valor/delivery.py"
old = "for code, message in recheck(entry, tagged):"
new = "for code, message in []:"
tests = ["tests/test_image_recheck.py"]
note = "check-delivery does not look again"

[[mutation]]
task = "img-7"
file = "src/valor/delivery.py"
old = "if tagged is None and entry[\"image\"][\"anchor\"] is not None:"
new = "if False:"
tests = ["tests/test_image_recheck.py"]
note = "an anchor nobody looked at is delivered"

[[mutation]]
task = "img-7"
file = "src/valor/auditcopy.py"
old = "        text += _copy_picture(entry, folder, name, label, tagged)"
new = "        pass"
tests = ["tests/test_image_recheck.py"]
note = "the auditors get no picture"

[[mutation]]
task = "img-7"
file = "src/valor/auditcopy.py"
old = "|| id || '.png') WHERE image IS NOT NULL"
new = "|| id || '.png') WHERE 0"
tests = ["tests/test_image_recheck.py"]
note = "the copied database keeps the path of this machine"

[[mutation]]
task = "img-7"
file = "src/valor/cli.py"
old = "any(e.get(\"image\") for e in entries)"
new = "any(e.get(\"none\") for e in entries)"
tests = ["tests/test_image_recheck.py"]
note = "--store is never compared"

[[mutation]]
task = "img-7"
file = "src/valor/imagemeasure.py"
old = "(one[\"png_sha256\"] != image[\"png_sha256\"]"
new = "(False"
tests = ["tests/test_image_recheck.py"]
note = "a return of another picture is taken"

[[mutation]]
task = "img-7"
file = "src/valor/cli.py"
old = "_picture_tags(args.db_path, run))"
new = "None)"
tests = ["tests/test_image_recheck.py"]
note = "check-delivery does not open the accounts of today"

[[mutation]]
task = "img-7"
file = "src/valor/cli.py"
old = " or not Path(store).exists():"
new = ":"
tests = ["tests/test_image_recheck.py"]
note = "a database that is not there is opened"
```

Run: `PY tools/mutate.py --task img-7 && PY tools/mutate.py --task p8-11 && PY tools/mutate.py --task p8-12 && PY tools/mutate.py --task fin-4g`
Expected: every row killed.

- [ ] **Step 8: Commit**

```bash
git add src/valor/imagemeasure.py src/valor/delivery.py src/valor/auditcopy.py src/valor/cli.py \
  plugin/skills/value-analyst/contract.toml tests/test_image_recheck.py tests/test_report_image.py tools/mutations.toml
git commit -m "feat: check again a figure read in a picture, and give the auditors the picture"
```

---

### Task 8: The reader, the auditors, the judge and the guide

**Files:**
- Create: `plugin/agents/value-image-reader.md`, `tests/test_skill_images.py`
- Modify: `plugin/agents/value-auditor-sonnet.md`, `value-auditor-opus.md`, `value-auditor-fable.md`,
  `value-judge.md`, `plugin/skills/value-analyst/references/printed-measures.md`, `README.md`,
  `docs/engine.md`, `tools/mutations.toml`

**Base:** `claude/images-record` (`31afbc1`): the texts below were applied to it and its tests run there.

**Interfaces:**
- Consumes, as that branch has them: `valor image-table <pdf> --page <n> [--image <k> --out <folder>]`
  (`--out` is a parent folder; the engine names the reader's folder in it and answers `folder`),
  `valor image-return --copy <folder> --model sonnet|opus` with the JSON on stdin, and
  `valor printed-measure ... --readings <a> <b> --cell --sum-row|--sum-column|--ratio [--anchor]`.
- The auditors' paragraph names `sources/printed-measure-<id>.png` and `.txt`, which Task 7 writes.

The texts say what the reviewed code does, which in places is stricter than the sketches of Tasks 2 to 4
above: a picture is read once by each model (`image_already_returned`); a column that names no year needs
sums along its row and the anchor, so a percentage's column must name the year itself; the anchor is not the
same figure the year before; a sum takes no minus. The «look elsewhere first» rule of §2 is the second
sentence of the new section; the engine enforces its hard half (`figure_in_text`).

§3 wants the reader to save its own return, as the auditors do: the reader therefore has `Bash` besides
`Read`, for one `echo ... | valor image-return` and nothing else. As with the auditors, the confinement is a
rule of its brief that the traces show, not a sandbox.

- [ ] **Step 1: Write the failing tests**

```python
"""The blind reader of a picture and what the skill says of it (spec, printed images §3 and §8)."""

from __future__ import annotations

import json
import re

from test_skill_agents import SKILL, agent

from valor.imageread import parse_reading

BRIEF = "Copy. Do not add, correct or complete. If the table does not add up, copy it as it is."


def test_the_reader_reads_one_picture_and_nothing_else():
    head, body = agent("value-image-reader")
    assert head["tools"] == "Read, Bash" and head["model"] == "sonnet"  # a shell to save its return only
    flat = " ".join(body.split())
    assert BRIEF in flat and "table.png" in body and "`?`" in body
    assert "`echo '<the object>' | valor image-return --copy <your folder> --model <your model>`" in flat
    assert "It is the only command you run" in flat
    assert "Any other refusal is the end" in flat and "not JSON" in flat
    # blind: nothing in the brief says which figure is wanted
    assert not re.search(r"(?i)yield|minorit|non.controlling|net initial|company|value-analyst", body)


def test_the_example_of_the_brief_has_the_shape_the_engine_takes():
    _, body = agent("value-image-reader")
    example = body.strip().splitlines()[-1]
    assert parse_reading(json.loads(example)).columns == ("...",)


def test_the_guide_dispatches_two_models_and_the_auditors_open_the_picture():
    guide = (SKILL / "references" / "printed-measures.md").read_text(encoding="utf-8")
    flat = " ".join(guide.split())
    assert "one with the model sonnet and one with opus" in flat and "**No second try**" in flat
    assert "you never run that command, write a return or edit one" in flat
    assert "no company, no measure, no figure, no page" in flat
    assert "A return that was read and refused counts as the try" in flat
    assert "**A sum is one block**" in flat and "The figure's column names the year itself" in flat
    assert "The command takes no minus" in flat and "-<row>" not in flat
    assert "not the same figure the year before" in flat and "`image_already_returned`" in flat
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        assert "sources/printed-measure-<id>.png" in agent(name)[1], name
```

- [ ] **Step 2: See them fail**

Run: `PY -m pytest -q tests/test_skill_images.py`
Expected: 3 failed (there is no reader and the guide says nothing).

- [ ] **Step 3: The reader**

`plugin/agents/value-image-reader.md`:

```markdown
---
name: value-image-reader
description: Blind reader of one picture of a table, for a figure a report prints only as an image. Dispatched twice (sonnet and opus) by the value-analyst skill with a folder that holds table.png alone; saves the table it copied in that folder and returns it as JSON.
tools: Read, Bash
model: sonnet
---

You are given the path of a folder and the name of your model. The folder holds one file, `table.png`: a
picture of a table. Read that file and nothing else, and copy what it prints.

Copy. Do not add, correct or complete. If the table does not add up, copy it as it is.

- A cell you cannot read, or a character of it you cannot tell, is `?`. Never guess.
- A cell is written as printed: its digits, separators, brackets, minus sign, percent sign and note mark
  (`43.1% [1]`). A dash is `-`; an empty cell is an empty string.
- Every row has one cell for each column heading, in order, the empty ones too. The label column is not one
  of the columns.
- A heading of two lines is one string, its lines joined with a space.
- The key title is the title over the table and unit_text the words that give the unit, each copied as
  printed; each is an empty string if the picture has none. The key notes holds the notes printed in the
  picture, one string each.

**Save your answer yourself.** Run one command, with your JSON object on its standard input from a
single-quoted echo: `echo '<the object>' | valor image-return --copy <your folder> --model <your model>`,
writing each `'` inside the object as `'\''`. Never use a heredoc. It is the only command you run: you have
a shell for it and for nothing else, and you open no other file or folder. If it says that what it got is
not JSON, mend the quoting or the commas, never a cell, and run it again. Any other refusal is the end: you
answer once, so say the code it gave and stop.

Then answer with the same object and nothing else, no code fence:

{"title": "...", "unit_text": "...", "columns": ["..."], "rows": [{"label": "...", "cells": ["..."]}], "notes": []}
```

- [ ] **Step 4: The guide, the auditors and the judge**

```diff
--- a/plugin/skills/value-analyst/references/printed-measures.md
+++ b/plugin/skills/value-analyst/references/printed-measures.md
@@ -107,6 +107,55 @@ debt where step 3 of the workflow says or `total_leases` below asks for it, the
 
 **Do not override the debt lines** of these companies: an override replaces a line and leaves the rest of the debt out.
 
+## A figure printed as a picture
+
+Some reports paste a table as an image: the page shows the figure and `valor pdf-text` does not. Only
+`net_initial_yield` and `minority_property` can be read so, and only when the report prints them nowhere as text.
+
+1. `valor image-table <pdf> --page <n>` lists the pictures of the page. One with `refused` `image_has_text`
+   is read from the text; `image_size_out_of_range` is a logo or a whole page. A table that comes as
+   `image_in_pieces` or `image_off_page` is not read: the figure goes to «Lo que no sé».
+2. Run `valor image-table <pdf> --page <n> --image <k> --out <folder>` **twice**, `<folder>` a temporary folder
+   whose name says nothing of the company or the figure. Each run makes the folder of one reader inside it,
+   named by the engine: the `folder` of its answer.
+3. Dispatch the agent `value-image-reader` once per folder, one with the model sonnet and one with opus, giving
+   each the `folder` of its answer, the name of its model and **nothing else**: no company, no measure, no
+   figure, no page. You never open the picture before the record is made.
+4. Each reader saves its own return (`valor image-return`), as an auditor does: you never run that command,
+   write a return or edit one, and a return is never replaced. A return that was read and refused counts as
+   the try, and so does `image_already_returned`: the figure goes to «Lo que no sé». Only a reader whose answer
+   never reached the command as JSON is dispatched again, same folder, same words.
+5. Record it, naming the cell by its row label and column heading as the returns write them:
+
+       valor printed-measure <TICKER> --measure minority_property --fiscal-year 2025 --value 986 \
+         --scale millions --pdf <pdf> --page 38 --readings <folder-a> <folder-b> \
+         --cell "Investment properties at fair value|Non controlling interest" \
+         --sum-row "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025" \
+         --anchor "Cash and cash equivalents|Group as reported 2025=cash" --reason "..."
+
+- **The check is compulsory.** `--sum-row "<column>; <column> = <column>"` (the figure's row),
+  `--sum-column "<row>; <row> = <row>"` (its column) or `--ratio "<row> / <row>"` (a percentage). The figure
+  must be a cell of the check. Choose the sum the table itself draws.
+- **A sum is one block** of two terms or more, with the total at one end: every cell between them that prints a
+  number is a term (a dash or a zero is left out and is never named). The command takes no minus: each term
+  enters with the sign the table prints it with.
+- **A ratio** divides two amounts of the figure's column, neither of them the figure's row nor a percentage.
+- **The year** is the one that closes on the balance sheet date. No column, row or heading over the rows that
+  the command names may be of another year, a part of a year, a forecast or another date, nor say «previous»,
+  «prior», «comparative» or «N-1», and no column may say «current». The figure's column names the year itself.
+  One exception: a column that names no year («Non controlling interest»), checked only by sums along its row
+  and with its anchor; then the total of each sum, or the title, names it.
+- **An amount needs `--anchor`**: another cell of the same picture, in a column of the check, an amount of at
+  least three digits that is at that scale the figure of a chart line that year (cash, equity and the like) and
+  not the same figure the year before. A percentage takes none and the note says so.
+- **The definition** of the yield is quoted from the text (`--definition`, `--definition-page`), as ever.
+- `image_readings_differ` or `image_already_refused`: the figure goes to «Lo que no sé». **No second try**,
+  no third reader, no typing it from your own reading.
+- Any other `image_*` code: read it, and mend only what you typed (the cell, the check, the anchor, the scale).
+  Never try figures or checks until one passes.
+- In the note the figure is `{{valor:printed.<id>:<year>}}`; its mark carries `I`. No `[cita]` or `[dato]`
+  quotes a picture.
+
 ## Which figure
 
 Often more than one page prints something that could be taken.
```

The same paragraph in the three auditors:

```diff
--- a/plugin/agents/value-auditor-sonnet.md
+++ b/plugin/agents/value-auditor-sonnet.md
@@ -182,6 +182,13 @@ of whole premises that nobody recorded? Whether the report prints another value
 answered with the text of the whole report: when it is not in `sources/` of your copy, say in your question
 that you could not check it, without naming the folder; do not guess.
 
+An entry with the key image was read in a picture: there is no text to check it with. Open
+`sources/printed-measure-<id>.png` and read the cell yourself **before** you open the `.txt`, where the two
+automatic readings are. Is it that row, that column and that year? Is it the plain figure and not the topped-up
+one? Does a note of the picture change what it is? Does the report print it as text elsewhere? If you read
+something else, ask it: a `dato` whose answer cannot stand removes the record. What follows «Leído en una
+imagen, no es texto del informe» is not the report: never quote it.
+
 The parts of a sum (`group_parts`) are three questions, each for one auditor, on all the entries of
 `judgements.group_parts`; the number you were given says which one is yours.
 1: is each part what its name says, on that date, and not in another line too? Open the pages of every part and
```

```diff
--- a/plugin/agents/value-judge.md
+++ b/plugin/agents/value-judge.md
@@ -45,7 +45,8 @@ measure it lists (`sources/printed-measure-<id>.txt`), whether the answer cites
 is `no_respaldada`, and only then, add `falls`: the ids, taken from that section, of the measures that do
 not stand, because their page does not show them or because the evidence in the brief disproves it; never a
 measure only because the answer does not cite it. `[]` when none fails and it is the answer that does not
-do. A brief with a section «Kind asked» asks whether the company is of that kind: rule on that kind,
+do. A measure with the key image was read in a picture: open `sources/printed-measure-<id>.png` and read the cell
+before you read the `.txt`. A brief with a section «Kind asked» asks whether the company is of that kind: rule on that kind,
 whatever the note calls the company.
 
 A brief with a section «Parts asked» is a question on the parts of a sum. Open the pages of every part it
```

- [ ] **Step 5: The README and the engine notes**

`README.md` gets one row in the table of marks, and `docs/engine.md` the sentence of the mark. Task 5
(`claude/images-mark`) wrote its sentence in the old `README.md`, from before `main` moved the marks to
`docs/engine.md`: when the two meet, keep `main`'s `README.md` with the row below and drop the old paragraph.

```diff
--- a/README.md
+++ b/README.md
@@ -131,6 +131,7 @@ Las más frecuentes; cada PDF trae la leyenda de las que usa.
 | P, P½, P¹ | Leída de un PDF: comprobada, comprobada en parte, o leída una sola vez |
 | Q | Usa un precio o un tipo de cambio |
 | J | Lleva un juicio: una partida clasificada a mano o un criterio aplicado |
+| I | Leída en una imagen del informe: no hay texto con que comprobarla |
 | R | Un informe posterior la cambió |
 | — | No hay valor; el motivo está en la nota al pie |
 
```

```diff
--- a/docs/engine.md
+++ b/docs/engine.md
@@ -106,7 +106,8 @@ second command that writes while another one is writing gets "another valor comm
 try again in a moment" (exit 1): run it again.
 
 Marks, as printed beside each figure (`--table` prints a legend of the ones it used):
-`✓` official XBRL, `✓!` official but its statement fails an accounting identity, `Q` market data (a quote, a rate, or a figure computed with one; it reads Q! when its statement also fails an identity), `P` a PDF figure that passed every check, `P½` a PDF figure one check could not look at (no overlap with ESEF to compare, or an interim report), `P¹` a PDF figure read once (no later report confirms it yet; after a Q the state stays: QP½), `E` estimate
+`✓` official XBRL, `✓!` official but its statement fails an accounting identity, `Q` market data (a quote, a rate, or a figure computed with one; it reads Q! when its statement also fails an identity), `P` a PDF figure that passed every check, `P½` a PDF figure one check could not look at (no overlap with ESEF to compare, or an interim report), `P¹` a PDF figure read once (no later report confirms it yet; after a Q the state stays: QP½), `I` a figure read in a picture of a report by two blind readers, with no text to check it against,
+`E` estimate
 (reserved for later plans: nothing in plan 1 sets it),
 `J` judgement (an override, or a judged mapping), `R` restated by a later filing, `G` minorities
 gate not checked for the year, `S` per-share basis of a restatement unknown, `N` not re-reported
```

- [ ] **Step 6: See them pass**

Run: `PY -m pytest -q tests/test_skill_images.py tests/test_skill_contract.py tests/test_skill_agents.py tests/test_skill_real_estate.py && RUFF check src tests`
Expected: 78 passed, ruff clean.

- [ ] **Step 7: Mutation rows**

```toml
[[mutation]]
task = "img-8"
file = "plugin/agents/value-image-reader.md"
old = "tools: Read, Bash\n"
new = "tools: Read, Grep, Glob, Bash\n"
tests = ["tests/test_skill_images.py"]
note = "a blind reader can look around"

[[mutation]]
task = "img-8"
file = "plugin/agents/value-image-reader.md"
old = "Any other refusal is the end"
new = "Any other refusal may be mended"
tests = ["tests/test_skill_images.py"]
note = "a reader mends a cell until the engine takes it"

[[mutation]]
task = "img-8"
file = "plugin/skills/value-analyst/references/printed-measures.md"
old = "no company, no measure, no\n"
new = "the company and the measure, no\n"
tests = ["tests/test_skill_images.py"]
note = "the reader is told what is wanted"

[[mutation]]
task = "img-8"
file = "plugin/skills/value-analyst/references/printed-measures.md"
old = "**No second try**"
new = "A second try is allowed"
tests = ["tests/test_skill_images.py"]
note = "the session reads again until the readings agree"

[[mutation]]
task = "img-8"
file = "plugin/skills/value-analyst/references/printed-measures.md"
old = "write a return or edit one"
new = "may mend a return"
tests = ["tests/test_skill_images.py"]
note = "the session edits what a reader said"

[[mutation]]
task = "img-8"
file = "plugin/agents/value-judge.md"
old = "open `sources/printed-measure-<id>.png`"
new = "open the picture's `.txt`"
tests = ["tests/test_skill_images.py"]
note = "the judge takes the readings for the page"
```

Run: `PY tools/mutate.py --task img-8`
Expected: every row killed.

- [ ] **Step 8: Commit**

```bash
git add plugin/agents plugin/skills/value-analyst/references/printed-measures.md \
  tests/test_skill_images.py README.md docs/engine.md tools/mutations.toml
git commit -m "docs: tell the skill how a figure printed as a picture is read"
```

---

### Closing (local only)

For the session that joins the branches. It needs the machine with `tests/golden/pdf` and the real PDF. The
joining below was tried on 2026-12-27 in a scratch copy with `claude/base` (`31f83e0`),
`claude/images-record` (`ad8626c`, which holds `images-cut` and `images-check`), `claude/images-mark`
(`73104e0`) and Task 8. Tasks 6 and 7 did not exist yet, and `fix/colonial-small` was tried separately on an
earlier base. On that joined tree `ruff` was clean, `tests/test_image_*.py`, `tests/test_skill_*.py` and
`tests/test_report_baseline.py` gave 602 passed, and the frozen report did not move.

- [ ] **Join**, one branch at a time, running `RUFF check src tests tools` after each: `claude/base`,
  `claude/images-record`, `claude/images-mark`, `claude/images-note`, `claude/images-recheck`, Task 8,
  `fix/colonial-small` if it is not in the base by then, and `main`. What clashed, and how it is resolved:
  - `tools/mutations.toml`, nearly every time. Do not «keep both sides» of the hunks: a hunk can cut a row in
    half. With the file in conflict, run this from the root of the checkout:

```python
import subprocess, tomllib

def rows(stage):
    text = subprocess.run(["git", "show", f":{stage}:tools/mutations.toml"], capture_output=True, text=True,
                          check=True).stdout
    head, *blocks = text.split("[[mutation]]\n")
    return head, [b.rstrip() for b in blocks]

(_, base), (head, ours), (_, theirs) = rows(1), rows(2), rows(3)
gone = set(base) - set(theirs)  # what the other side removed or changed
kept = [b for b in ours if b not in gone]
kept += [b for b in theirs if b not in base and b not in ours]
text = head + "".join(f"[[mutation]]\n{b}\n\n" for b in kept).rstrip() + "\n"
tomllib.loads(text)
open("tools/mutations.toml", "w", encoding="utf-8").write(text)
print(len(ours), len(theirs), "->", len(kept))
```

  - `README.md` (`images-mark`): keep the README of `main` with its row `I`; the old paragraph of marks goes.
  - `tools/report_baseline.py` (`images-mark`): keep the base's rows `MERLIN` and `INSUR`, and add to `INSUR`
    the `printed=(...)` of Task 0 (and the field `Frozen.printed`).
  - `tests/golden/report_baseline.json`: take either side; the next step writes it.
  - `fix/colonial-small`: `printed.py` (keep both imports of `pagequote`), and add the
    `printed._check_not_a_row` call of «Where the code stands».
- [ ] **Not one byte (§13).** The frozen report is captured on the base **without** any code of images, and
  the joined tree must give the same. Never write the baseline from a tree that has `src/valor/image*.py`.

```bash
git worktree add <a new folder> origin/claude/base
cp tools/report_baseline.py <a new folder>/tools/
(cd <a new folder> && PYTHONPATH=$PWD/src <main checkout>/.venv/bin/python tools/report_baseline.py --write)
cp <a new folder>/tests/golden/report_baseline.json tests/golden/
PY tools/report_baseline.py
git worktree remove --force <a new folder>
```

  Expected: the last `report_baseline.py` prints nothing and exits 0 (it did, in the trial). Commit the json.
- [ ] **Stale rows.** Every row of `tools/mutations.toml` whose file these branches touched has its `old`
  exactly once. The base has stale rows of its own: compare with it.

```bash
PY - <<'EOF'
import subprocess, tomllib
from pathlib import Path
base = "origin/claude/base"
touched = set(subprocess.run(["git", "diff", "--name-only", base], capture_output=True, text=True).stdout.split())
for r in tomllib.loads(Path("tools/mutations.toml").read_text(encoding="utf-8"))["mutation"]:
    if r["file"] in touched and Path(r["file"]).read_text(encoding="utf-8").count(r["old"]) != 1:
        was = subprocess.run(["git", "show", f"{base}:{r['file']}"], capture_output=True, text=True).stdout
        if was.count(r["old"]) == 1:
            print(r["task"], r["file"], repr(r["old"]))
EOF
```

  Expected: no line.
- [ ] **Whole suite**, in the background:
  `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1 PY -m pytest -q --basetemp=<a temporary folder>`
  Expected: all pass, but for what `origin/claude/base` of that day fails by itself (the commit of
  `images-record` reports 15 such tests in `test_parts_record.py` and `test_printed_cli.py` at `3301fe2`).
  Run the same files on the base before blaming the join.
- [ ] **Mutations:** every row whose `file` this work touched, the branches' own labels included. List the
  labels with `grep -o 'task = "img-[0-9]*"' tools/mutations.toml | sort -u`, then run
  `PY tools/mutate.py --task <label>` for each. Expected: all killed. Run them one at a time: the tool edits
  the files in place.
- [ ] **Acceptance on the real PDF** (§13; `Annual Results 2025_3.pdf`, SHA-256 `631824be…efc2a`, not in the
  repository: it is the company's public download; ask Josemi for his copy). Already seen with the reviewed
  cut: the yield's table is picture 2 of page 36 and the balance is picture 2 of page 38, both with `refused`
  null and whole; neither 3.75 nor 986 is printed as text where it would refuse them. With the skill
  installed from the joined branch:
  1. Record the yield (3.75) and the minority property (986 millions) by T8's steps, with two readers that
     see the picture and nothing else.
  2. Refusals by code: 3.94 typed for the plain row; 3.28 for 2025; 896, 968 and 966 for 986; 986 in
     thousands; 8 of net debt; a return edited after `image-return`; one with `?`; 986 without `--anchor`;
     the sum of page 38 leaving out «Share of material associates».
  3. `report-tables`: `price_discount` gives its figures with `I` and the footnote; `render-pdf` and
     `check-pdf` pass; look at the page with the legend.
  4. `audit-copy`: the PNG is in `sources/`, no path of the machine in any file.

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
6. **Columns of changes are refused** (`change`, `var`, `Δ`, `∆`, `vs`, `YoY`, `Diff.`, `Delta`, `Evol.`, `variación`); two-digit years (`FY25`, `Dec-25`) count
   as years.
7. **«Never the topped-up figure»** is a list of words refused in the row label (`image_refuses =
   ["topped up"]`). A topped-up row labelled otherwise is left to the auditors.
8. **Zero or negative** (a negative percentage too) is not read in a picture; `--absent`, `--at-most`,
   `--part`, `--effect`, `--negative` and the `--later*` options do not go with `--readings`.
9. **A percentage cell must show it is one** (the cell, the row or column name, or the unit text has `%`).
10. **The pixel digest is stored but does not fail a recheck**: another PyMuPDF may decode differently; the
    PDF hash, the PNG, the box and the page text are what must hold (§11: it asks to cut again).
11. **`check-delivery` needs no `--store`** (see T7): the base already opens the database in that command, so
    the accounts of today are read from it. A broken anchor is also a gap (`image_anchor_broken`) in the
    metrics: the table of recorded figures shows it without amount and says why, and the discount figures go.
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
21. **A bank says the perimeter of a figure of a picture too** (`--perimeter`), as of any figure of its text.
22. **A definition that is a row of a table is refused** for a figure of a picture too.
23. **«The sign the table prints»** is taken to mean that no term can be turned: a leading minus is refused,
    and a table that prints its deductions without sign cannot be checked (a gap).
24. **A printed zero is left out of a sum like a dash**: it can be no term, and it does not break the block.
25. **«Current» is refused in a column heading only**: «Current accounts» is a row of the second table.
26. **The year and the period are refused with the codes there already are** (`image_year_mismatch`,
    `image_year_not_named`; blocks, operands and an anchor outside the check `image_check_invalid`): no new
    code in the contract for any of them.
27. **A column that names no year takes it only from sums along its row, with the anchor** (the total of each
    sum, or the title, names it); a percentage's column names the year itself.

## Review Focus

Five inputs the spec implies and that are likely to bite. Each has its test in the task that owns the code.

1. **A Spanish edition** (`3,75%`, `10.056`), with `--value 3.75`: recorded with the comma as the table's mark
   (`test_a_spanish_edition_prints_a_decimal_comma_and_the_value_is_typed_with_a_point`, T4).
2. **A column headed by a date:** `31/12/2025` is the year; `31/12/24` is another and `30/06/2025` is not the
   close: both refused (`test_the_column_is_of_the_year`,
   `test_a_part_of_a_year_a_forecast_or_another_date_is_not_the_year`, T3).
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
