"""A reader's folder and what the data folder remembers of it: the record of the cut that made it, the one
try of each model, and whether the picture and the answer in it are still as the engine left them."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from valor.imagetable import TABLE, ImageError, cut_record

RETURNED = "returned.json"
MODELS = ("sonnet", "opus")


def cut_of(folder: Path, data_dir: Path) -> dict[str, Any]:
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


def tries_of(data_dir: Path, record: dict[str, Any], model: str) -> list[Path]:
    """Where the one try of ``model`` at this picture is remembered, under each of its two fingerprints."""
    where = data_dir / "images" / "tries"
    return [where / f"{kind}-{record[kind + '_sha256']}.{model}.json" for kind in ("pixels", "picture")]
