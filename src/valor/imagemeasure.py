"""A measure read in a picture of the report (spec, printed images §6): the picture the engine cuts, the two
blind returns, the gate (``imagecheck``), the row of ``printed_measure`` and the same checks again, later,
with no network and no model. The engine never reads what the picture says."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor import docmarks, imagecheck, imageread, imagetable, printed
from valor.calc import Grid
from valor.imagecheck import Asked, Check, Verdict
from valor.imagefolder import MODELS, RETURNED, cut_of, tries_of
from valor.imagetable import Cut, ImageError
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
        return {"model": self.model, "png_sha256": self.png_sha256,
                "sha256": imageread.reading_sha256(self.answer), "reading": self.answer}


def _as_saved(folder: Path, data_dir: Path) -> tuple[dict[str, Any], str, Any]:
    """The record of the cut, the model and the answer of a reader's folder, if the folder, its picture and
    the answer are still as the engine left them."""
    record = cut_of(folder, data_dir)
    try:
        data = (folder / RETURNED).read_bytes()
        saved = json.loads(data)
        model, answer = saved["model"], saved["reading"]
    except (OSError, ValueError, KeyError, TypeError):
        raise ImageError("image_return_not_a_folder",
                         f"{folder} holds no return (`valor image-return`)") from None
    changed = ImageError("image_return_changed", f"{folder / RETURNED} is not the answer the engine saved")
    if model not in MODELS:
        raise changed
    for marker in tries_of(data_dir, record, model):
        try:
            outcome = json.loads(marker.read_text(encoding="utf-8"))
            same = (outcome["folder"] == record["folder"]
                    and outcome["returned_sha256"] == hashlib.sha256(data).hexdigest())
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise changed from exc
        if not same:
            raise changed
    return record, model, answer


def _returned(folder: Path, data_dir: Path) -> Returned:
    record, model, answer = _as_saved(folder, data_dir)
    return Returned(model, answer, imageread.parse_reading(answer), record["png_sha256"])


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
          typed: Decimal, scale: int, fiscal_year: int, close: date,
          tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """Every gate that needs only the two readings, the names and the accounts: the one the record passes
    and the one it is checked against again."""
    imageread.compare(one, two, imagecheck.cells_of(want))
    imagecheck.check_names((one, two), want, measure.id, measure.image_needs,
                           measure.image_refuses, measure.image_title_refuses, measure.image_siblings)
    text = imageread.cell_at(one, *want.cell)
    if measure.unit == "fraction" and imageread.figure(text).negative:
        raise ImageError("image_figure_zero", "a zero or negative figure is not read in a picture")
    percent = imageread.figure(text).percent or any(
        "%" in said for said in (*want.cell, one.unit_text))
    if (measure.unit == "fraction") != percent:
        code = "image_cell_not_percent" if measure.unit == "fraction" else "image_cell_not_amount"
        raise ImageError(code, f"{measure.id} and the cell {text!r} are not the same kind of figure")
    if measure.unit == "money" and want.anchor is None:
        raise ImageError("image_needs_anchor", "an amount needs --anchor: a cell of the same picture that "
                         "is a tagged figure of the year, which proves the scale")
    imagecheck.check_year((one, two), want, fiscal_year, close)
    imagecheck.check_blocks((one, two), want)
    marks = [m for m in imageread.table_marks(one) if m in imageread.table_marks(two)]
    first, second = (imagecheck.judge(reading, want, marks=marks, typed=typed, scale=scale,
                                      fiscal_year=fiscal_year, tagged=tagged) for reading in (one, two))
    # after every other gate, so each wrong figure keeps its own code
    imagecheck.check_needs((one, two), want, measure.id, measure.image_needs)
    # a number one reader saw beside the sum and the other did not is left out all the same
    return replace(first, left_out=tuple(dict.fromkeys((*first.left_out, *second.left_out))))


def _notes(one: imageread.Reading, two: imageread.Reading) -> list[str]:
    """The notes the picture prints, as either reader copied them, each once."""
    notes = list(one.notes)
    said = {imageread.fold_name(n)[0] for n in notes}
    return notes + [n for n in two.notes if imageread.fold_name(n)[0] not in said]


def _refused(store: Store, company_id: str, taken: Cut) -> bool:
    """The two readings of this picture differed before: the same pixels however the PDF was saved, or the
    same picture of the document however it is shown."""
    return store.conn.execute("SELECT 1 FROM image_refusal WHERE company_id = ? AND "
                              "(pixels_sha256 = ? OR picture_sha256 = ?)",
                              (company_id, taken.pixels_sha256, taken.picture_sha256)).fetchone() is not None


def _notes(one: imageread.Reading, two: imageread.Reading) -> list[str]:
    """The notes printed in the picture, from both readings, each once."""
    notes = list(one.notes)
    notes += [n for n in two.notes
              if imageread.fold_name(n)[0] not in {imageread.fold_name(x)[0] for x in notes}]
    return notes


def add_image_measure(
        store: Store, *, company_id: str, measure: str, fiscal_year: int, pdf: Path, page: int,
        value: str, scale: str | None, readings: Sequence[Path], cell: str, sum_rows: Sequence[str],
        sum_columns: Sequence[str], ratios: Sequence[str], anchor: str | None, reason: str,
        facts: Sequence[Fact], today: date, reporting_currency: str | None, data_dir: Path,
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
    one, two = (_returned(f, data_dir) for f in readings)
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
    marks = docmarks.marks_of(store, printed.sha256_file(pdf))
    if docmarks.PARENT_ONLY in marks and "perimeter" in said:
        raise printed.PrintedMeasureError("printed_measure_no_group_passage",
                                          "the document holds the parent company's accounts: a group figure "
                                          "of one of its pictures is not recorded")
    want = asked(cell, sum_rows, sum_columns, ratios, anchor)
    part = printed.Part(value, page, scale if money else None)
    with printed._as_printed():
        total = printed._value(found, [part])
        typed = printed._number(value, found)
    if total <= 0:
        raise ImageError("image_figure_zero", "a zero or negative figure is not read in a picture")
    taken = _which(pdf, page, one.png_sha256)
    digest = printed.sha256_file(pdf)
    if _refused(store, company_id, taken):
        raise ImageError("image_already_refused", "the two readings of this picture differed before: no "
                         "second try (the figure goes to «Lo que no sé»)")
    try:
        verdict = judge(found, one.reading, two.reading, want, typed=typed,
                        scale=SCALES[scale] if money else 1, fiscal_year=fiscal_year, close=close,
                        tagged=tagged_in(facts, basis_events, reporting_currency))
    except ImageError as exc:
        if exc.code == "image_readings_differ":
            with store.transaction() as db:
                db.execute("INSERT OR IGNORE INTO image_refusal VALUES (?,?,?,?,?,?)",
                           (company_id, taken.pixels_sha256, taken.picture_sha256, digest, page,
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

    target = data_dir / "images" / f"{hashlib.sha256(taken.png).hexdigest()}.png"
    notes = _notes(one.reading, two.reading)
    image = {
        "page": page, "image": taken.picture.number, "box": list(taken.picture.box),
        "pixels_sha256": taken.pixels_sha256, "picture_sha256": taken.picture_sha256,
        "png_sha256": one.png_sha256, "close": close.isoformat(),
        "page_text_sha256": taken.page_text_sha256, "path": str(target.resolve()),
        "readings": [one.stored(), two.stored()],
        "heading_differs": imageread.compare(one.reading, two.reading, imagecheck.cells_of(want)),
        "cell": list(want.cell),
        "checks": [{"kind": c.kind, "spec": c.spec} for c in want.checks],
        "anchor": None if want.anchor is None else {
            "cell": list(want.anchor[:2]), "line": want.anchor[2], "fiscal_year": fiscal_year,
            "value": format(verdict.anchor_value, "f")},
        "typed": value, "scale": scale if money else None, "decimal": verdict.decimal,
        "range": [format(verdict.low, "f"), format(verdict.high, "f")],
        "equations": list(verdict.equations), "left_out": list(verdict.left_out), "notes": notes,
        "also_in_text": also}
    row = (company_id, measure, fiscal_year, format(total, "f"), None, stored_currency,
           json.dumps([asdict(part)]), "[]",
           None if definition is None else " ".join(definition.split()), definition_page, None, None, None,
           None, None, json.dumps(said, ensure_ascii=False) if said else None, None)  # no group passage
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    fresh = not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    if fresh or target.read_bytes() != taken.png:  # a stored copy that was altered is put right
        part_file = target.with_suffix(".tmp")
        part_file.write_bytes(taken.png)
        os.replace(part_file, target)
    try:
        created = printed._write(store, row, (reason.strip(), stamp), pdf=pdf, today=today, url=url,
                                 published=published, folder=folder,
                                 companies={company_id, *own_companies}, report=report, said=said,
                                 image=json.dumps(image, ensure_ascii=False))
        return replace(created, marks=marks)
    except BaseException:
        if fresh:
            target.unlink(missing_ok=True)
        raise


def picture_of(image: Mapping[str, Any], data_dir: Path | None = None) -> Path | None:
    """Where the picture the readers had is: the path of the record, or, when the data folder has moved, its
    place in the data folder of today."""
    places = [Path(image["path"] or "")]
    if data_dir is not None:
        places.append(data_dir / "images" / f"{image['png_sha256']}.png")
    return next((p for p in places
                 if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == image["png_sha256"]), None)


# the record no longer matches what the accounts say: no new record of the same picture can
ANCHOR_CODES = ("image_anchor_differs", "image_anchor_not_tagged", "image_anchor_ambiguous_year",
                "image_anchor_line_unknown")
AGAIN_AFTER_ANCHOR = ("It can be recorded again only when a report gives the figure the accounts have "
                      "today: from its text (--quote) or from another picture with its own two readers; this "
                      "picture is not read again")
AGAIN = ("Once what this says is mended it can be recorded again from the same PDF with the same two "
         "reading folders, if they are still there; without them only from its text or from another "
         "picture: this one is not read again")


def recheck(entry: dict[str, Any], tagged: Callable[[str, int], Decimal | None] | None = None,
            data_dir: Path | None = None, company: str = "<company>") -> list[tuple[str, str]]:
    """What no longer holds of a stored record read in a picture, as (code, message), each with what to do:
    the PDF, the picture, the returns, the arithmetic and, with ``tagged``, the anchor. No network and no
    model."""
    remove = f"remove it (`valor printed-measure {company} remove {entry['id']}`)"
    return [(code, f"{why}; {remove}. {AGAIN_AFTER_ANCHOR if code in ANCHOR_CODES else AGAIN}")
            for code, why in _problems(entry, tagged, data_dir)]


def _problems(entry: dict[str, Any], tagged: Callable[[str, int], Decimal | None] | None,
              data_dir: Path | None) -> list[tuple[str, str]]:
    image = entry["image"]
    pdf = Path(entry.get("pdf_path") or "")
    out: list[tuple[str, str]] = []
    ident = entry["id"]

    def failed(code: str, why: str) -> None:
        out.append((code, f"printed measure {ident}: {why}"))

    if picture_of(image, data_dir) is None:
        failed("image_picture_changed", "the picture is missing or is not the one the readers had")
    changed = sorted(r["model"] for r in image["readings"]) != sorted(MODELS) or any(
        r["png_sha256"] != image["png_sha256"] or imageread.reading_sha256(r["reading"]) != r["sha256"]
        for r in image["readings"])
    if changed:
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
    anchor = image["anchor"]

    def recorded(line: str, year: int) -> Decimal | None:  # without the accounts: the value of that day
        return Decimal(anchor["value"]) if anchor is not None and year == entry["fiscal_year"] else None

    try:
        want = asked(" | ".join(image["cell"]),
                     [c["spec"] for c in image["checks"] if c["kind"] == "row"],
                     [c["spec"] for c in image["checks"] if c["kind"] == "column"],
                     [c["spec"] for c in image["checks"] if c["kind"] == "ratio"],
                     None if anchor is None else f"{' | '.join(anchor['cell'])}={anchor['line']}")
        one, two = (imageread.parse_reading(r["reading"]) for r in image["readings"])
        typed = printed._number(image["typed"], found)
        verdict = judge(found, one, two, want, typed=typed,
                        scale=SCALES[image["scale"]] if image["scale"] else 1,
                        fiscal_year=entry["fiscal_year"], close=date.fromisoformat(image["close"]),
                        tagged=tagged or recorded)
    except ImageError as exc:  # «usage»: a stored name that no command would have taken
        failed("image_record_changed" if exc.code == "usage" else exc.code, str(exc))
        return out
    except printed.PrintedMeasureError as exc:
        failed(exc.code, str(exc))
        return out
    # the report drops the figure as soon as the tag is another, even one the cell's rounding still admits
    if anchor is not None and verdict.anchor_value != Decimal(anchor["value"]):
        failed("image_anchor_differs", f"{anchor['line']} of {entry['fiscal_year']} is no longer the figure "
               "the picture was tied to: record it again")
    with printed._as_printed():
        total = printed._value(found, [printed.Part(image["typed"], image["page"], image["scale"])])
    if entry["value"] is None or Decimal(entry["value"]) != total:
        failed("image_value_not_cell", "the stored value is not the cell's")
    # what the footnote and the auditors' source repeat of the check is what the check says
    said = {"equations": list(verdict.equations), "left_out": list(verdict.left_out),
            "range": [format(verdict.low, "f"), format(verdict.high, "f")], "decimal": verdict.decimal,
            "notes": _notes(one, two),
            "heading_differs": imageread.compare(one, two, imagecheck.cells_of(want))}
    if other := [key for key, value in said.items() if image[key] != value]:
        failed("image_record_changed", f"the record's {', '.join(other)} are not what its returns give")
    return out
