"""What a blind reader answered of a picture (spec, printed images §3), saved as it came beside the picture
it was given. The session writes no return."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from valor import imageread
from valor.imagetable import TABLE, ImageError

RETURNED = "returned.json"
MODELS = ("sonnet", "opus")


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """A key given twice is two answers: ``json`` would keep the second without a word."""
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("a key is given twice")
    return out


def _write_once(path: Path, text: str) -> None:
    """Create the return: never over one that is there, and never through a link. A reader answers once."""
    try:
        handle = path.open("x", encoding="utf-8", newline="")
    except FileExistsError:
        raise ImageError("image_already_returned",
                         f"{path.parent} has a return: a reader answers once") from None
    try:
        with handle:
            handle.write(text)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def save_return(folder: Path, data: bytes, model: str) -> dict[str, Any]:
    """What a reader answered, in its own folder, as it came. The session writes none."""
    if model not in MODELS:
        raise ImageError("usage", f"--model is one of {', '.join(MODELS)}, not {model!r}")
    if not (folder / TABLE).is_file() or {p.name for p in folder.iterdir()} - {TABLE, RETURNED}:
        raise ImageError("image_return_not_a_folder", f"{folder} is not a folder `valor image-table` made")
    try:
        answer = json.loads(data.decode("utf-8"), object_pairs_hook=_once)
        json.dumps(answer, ensure_ascii=False).encode("utf-8")  # half a character cannot be kept as it came
    except (ValueError, RecursionError) as exc:  # the Unicode errors are ValueErrors
        raise ImageError("image_reading_invalid", f"the return is not JSON: {exc}") from None
    reading = imageread.parse_reading(answer)
    _write_once(folder / RETURNED, json.dumps({"model": model, "reading": answer}, ensure_ascii=False,
                                              indent=1) + "\n")
    return {"folder": str(folder), "model": model, "rows": len(reading.rows),
            "columns": len(reading.columns)}
