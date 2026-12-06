"""The Spanish label of every line of the chart, as the report prints it."""

from __future__ import annotations

import functools
import tomllib
from importlib import resources


@functools.cache
def labels_es() -> dict[str, str]:
    """The Spanish label of every line of the chart (``data/labels_es.toml``): the report is in
    Spanish, the chart and ``valor accounts`` keep their English labels."""
    data = tomllib.loads(resources.files("valor.data").joinpath("labels_es.toml").read_text(encoding="utf-8"))
    return dict(data["labels"])


def label_es(line_item: str, label: str) -> str:
    """The Spanish label of a line of the chart; a line the table does not know keeps ``label``."""
    return labels_es().get(line_item, label)
