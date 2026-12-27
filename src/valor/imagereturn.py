"""What a blind reader answered of a picture (spec, printed images §3), saved as it came beside the picture
it was given. The session writes no return. A picture is read once by each model: the data folder
remembers it, by the pixels of the cut and by the picture the document holds, so no other folder, no other
placing of it and no file deleted gives a second try."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from valor import imageread
from valor.imagetable import TABLE, ImageError, cut_record

RETURNED = "returned.json"
MODELS = ("sonnet", "opus")


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A key given twice is two answers: ``json`` would keep the second without a word."""
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a key is given twice")
    return out


def _cut_of(folder: Path, data_dir: Path) -> dict[str, Any]:
    """The record of the cut that made ``folder``, if the folder still is as it was made."""
    refused = ImageError("image_return_not_a_folder", f"{folder} is not a folder `valor image-table` made")
    try:
        record = json.loads(cut_record(data_dir, folder.name).read_text(encoding="utf-8"))
        if record["folder"] != str(folder.resolve()) or not (folder / TABLE).is_file() \
                or {p.name for p in folder.iterdir()} - {TABLE, RETURNED}:
            raise refused
        png = (folder / TABLE).read_bytes()
    except (OSError, ValueError, KeyError) as exc:
        raise refused from exc
    if hashlib.sha256(png).hexdigest() != record["png_sha256"]:
        raise ImageError("image_picture_changed", f"{folder / TABLE} is not the picture that was cut")
    return record


def _tries(data_dir: Path, record: dict[str, Any], model: str) -> list[Path]:
    """Where the one try of ``model`` at this picture is remembered, under each of its two fingerprints."""
    where = data_dir / "images" / "tries"
    return [where / f"{kind}-{record[kind + '_sha256']}.{model}.json" for kind in ("pixels", "picture")]


def _used(folder: Path) -> ImageError:
    return ImageError("image_already_returned", f"the picture of {folder} has had its answer of this model: "
                      "a reader answers once")


def save_return(folder: Path, data: bytes, model: str, data_dir: Path) -> dict[str, Any]:
    """What a reader answered, in its own folder, as it came. What is no JSON at all may be sent again;
    anything that is read, kept or refused, was the try."""
    if model not in MODELS:
        raise ImageError("usage", f"--model is one of {', '.join(MODELS)}, not {model!r}")
    record = _cut_of(folder, data_dir)
    tries = _tries(data_dir, record, model)
    if any(t.exists() for t in tries):
        raise _used(folder)
    try:
        text = data.decode("utf-8")
        json.loads(text)
    except (ValueError, RecursionError) as exc:  # a UnicodeDecodeError is a ValueError
        raise ImageError("image_reading_invalid", f"the return is not JSON: {exc}") from None
    refused = None
    try:
        answer = json.loads(text, object_pairs_hook=_once)
        json.dumps(answer, ensure_ascii=False).encode("utf-8")  # half a character cannot be kept as it came
        reading = imageread.parse_reading(answer)
    except ImageError as exc:
        refused = exc
    except ValueError as exc:
        refused = ImageError("image_reading_invalid", f"the return cannot be kept as it came: {exc}")
    if refused is None:
        saved = json.dumps({"model": model, "png_sha256": record["png_sha256"], "reading": answer},
                           ensure_ascii=False, indent=1) + "\n"
        returned = hashlib.sha256(saved.encode("utf-8")).hexdigest()
        outcome = {"folder": record["folder"], "returned_sha256": returned}
    else:
        outcome = {"folder": record["folder"], "refused": str(refused)}
    try:
        for marker in tries:  # "x": of two commands that run together, one takes the try
            marker.parent.mkdir(parents=True, exist_ok=True)
            with marker.open("x", encoding="utf-8") as handle:
                json.dump(outcome, handle)
        if refused is not None:
            raise refused
        with (folder / RETURNED).open("x", encoding="utf-8", newline="") as handle:  # never over, no link
            handle.write(saved)
    except FileExistsError:
        raise _used(folder) from None
    return {"folder": str(folder), "model": model, "rows": len(reading.rows),
            "columns": len(reading.columns), "png_sha256": record["png_sha256"], "returned_sha256": returned}
